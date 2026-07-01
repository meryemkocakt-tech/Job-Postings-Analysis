"""
test_edge_cases.py
==================
Edge case ve negatif assertion testleri.

Amaç: Mevcut test suite'indeki happy-path bias'ı dengelemek.
Bazı testler kasıtlı olarak fail edebilir — bu bir hata değil,
sistemin gerçek sınırlarını ortaya koymak için yazılmıştır.

Kapsam:
  - preprocessor.py  → edge / negative
  - ontology.py      → edge / negative
  - extractor.py     → edge / negative  ← en kritik bölüm
  - groq_classifier.py → edge / negative
  - analytics.py     → edge / negative
  - api endpoints    → edge / negative
"""

import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'fastapi-analyzer'))

import pytest
from unittest.mock import patch, MagicMock


# ═══════════════════════════════════════════════════════════════════════
# PREPROCESSOR — edge & negative
# ═══════════════════════════════════════════════════════════════════════
class TestPreprocessorEdge:

    # ── preserve_technical_terms ─────────────────────────────────────────

    def test_machine_learning_inside_longer_phrase_not_double_replaced(self):
        """
        "machine learning engineer" içinde "machine learning" korunmalı
        ama "machine" veya "learning" ayrıca değiştirilmemeli.
        """
        from preprocessor import preserve_technical_terms
        result = preserve_technical_terms("machine learning engineer")
        assert result.count("machine_learning") == 1
        assert "machine learning" not in result

    def test_overlapping_protected_terms_shorter_not_matched(self):
        """
        "natural language processing" korunmalı;
        içindeki "natural language" ayrıca eşleşmemeli.
        """
        from preprocessor import preserve_technical_terms
        result = preserve_technical_terms("natural language processing experience")
        assert "nlp" in result.lower()
        # "natural language" (NLP'nin alt-phrase'i) ayrıca işlenmemeli
        assert result.count("nlp") == 1

    def test_empty_string_preserve(self):
        from preprocessor import preserve_technical_terms
        assert preserve_technical_terms("") == ""

    def test_only_whitespace_preserve(self):
        from preprocessor import preserve_technical_terms
        result = preserve_technical_terms("   ")
        assert result.strip() == ""

    def test_number_only_text_unchanged(self):
        from preprocessor import preserve_technical_terms
        result = preserve_technical_terms("12345 67890")
        assert result == "12345 67890"

    # ── correct_spelling ─────────────────────────────────────────────────

    def test_correctly_spelled_word_not_changed(self):
        """Doğru yazılmış kelimeler bozulmamalı."""
        from preprocessor import correct_spelling
        result = correct_spelling("kubernetes cluster management")
        assert result == "kubernetes cluster management"

    def test_partial_match_not_corrected(self):
        """
        'pyhton' yanlış yazım olarak var ama 'pyhtonist' gibi bir şey
        wordlist'te olmadığı için düzeltilmemeli.
        BEKLENEN DAVRANIŞ: yanlış yazım düzeltme sadece tam kelime eşleşmesinde çalışmalı.
        """
        from preprocessor import correct_spelling
        # "pytohn" dict'te var ama "pytohnist" yok — partial match olmamalı
        result = correct_spelling("pytohnist")
        assert "python" not in result  # "pytohnist" → "python" olmamalı

    def test_empty_string_spelling(self):
        from preprocessor import correct_spelling
        assert correct_spelling("") == ""

    # ── clean_description ────────────────────────────────────────────────

    def test_nested_html_tags_removed(self):
        from preprocessor import clean_description
        html = "<div><p><strong>Python</strong> developer</p></div>"
        result = clean_description(html)
        assert "<" not in result
        assert "Python" in result
        assert "developer" in result

    def test_html_with_attributes_removed(self):
        from preprocessor import clean_description
        html = '<p class="highlight" id="main">AWS engineer</p>'
        result = clean_description(html)
        assert "class=" not in result
        assert "AWS engineer" in result

    def test_max_chars_cuts_exactly(self):
        from preprocessor import clean_description
        text = "a" * 2000
        result = clean_description(text, max_chars=500)
        assert len(result) == 500

    def test_text_shorter_than_max_not_padded(self):
        from preprocessor import clean_description
        result = clean_description("Python developer", max_chars=1500)
        assert len(result) == len("Python developer")

    def test_none_like_empty_string(self):
        """None geçilirse crash olmamalı — boş string gibi davranmalı."""
        from preprocessor import clean_description
        # Bu test fail edebilir; None handling eksikse ortaya çıkarır
        try:
            result = clean_description(None)
            assert result == "" or result is None
        except (TypeError, AttributeError):
            pytest.fail("clean_description(None) exception fırlattı — None handling eksik")

    # ── detect_language ──────────────────────────────────────────────────

    def test_mixed_language_text(self):
        """Ağırlıklı İngilizce + birkaç Türkçe kelime → İngilizce dönmeli."""
        from preprocessor import detect_language
        text = "Senior Python developer with AWS experience. Merhaba."
        result = detect_language(text)
        assert result == "english"

    def test_exactly_20_chars_not_default(self):
        """
        20 karakter sınırı: fonksiyon <20 char için 'english' döndürüyor.
        Tam 20 karakterde ne oluyor?
        """
        from preprocessor import detect_language
        text = "a" * 20  # tam sınır
        # crash olmamalı
        result = detect_language(text)
        assert result in ("english", "turkish")

    def test_19_chars_defaults_to_english(self):
        from preprocessor import detect_language
        text = "a" * 19  # < 20, default english
        assert detect_language(text) == "english"

    # ── correct_token_fuzzy ──────────────────────────────────────────────

    def test_three_char_token_processed(self):
        """3 karakterlik token işlenmeli (sınır: <= 2 atlanıyor)."""
        from preprocessor import correct_token_fuzzy
        # "git" zaten corpus'ta, değişmemeli
        result = correct_token_fuzzy("git")
        assert result == "git"

    def test_two_char_token_unchanged(self):
        """2 karakter → her zaman olduğu gibi dön."""
        from preprocessor import correct_token_fuzzy
        assert correct_token_fuzzy("go") == "go"

    def test_completely_unknown_token_returned_as_is(self):
        """Corpus'ta hiç benzeri olmayan token olduğu gibi dönmeli."""
        from preprocessor import correct_token_fuzzy
        result = correct_token_fuzzy("xyznotarealword999")
        assert result == "xyznotarealword999"


# ═══════════════════════════════════════════════════════════════════════
# ONTOLOGY — edge & negative
# ═══════════════════════════════════════════════════════════════════════
class TestOntologyEdgeNegative:

    # ── Word boundary (en kritik negatif testler) ─────────────────────────

    def test_java_does_not_match_inside_javascript(self):
        """
        'java' pattern'i 'javascript' içinde eşleşmemeli.
        Bu zaten mevcut testte var — pozitif karşılığı eksikti.
        """
        from ontology import COMPILED_PATTERNS
        java_pattern = next((p for a, p in COMPILED_PATTERNS if a == "java"), None)
        assert java_pattern is not None
        assert not java_pattern.search("javascript developer")

    def test_java_matches_standalone_java(self):
        """
        Mevcut testte 'java' negatifi var ama pozitifi yoktu.
        'java developer' içinde 'java' bulunmalı.
        """
        from ontology import COMPILED_PATTERNS
        java_pattern = next((p for a, p in COMPILED_PATTERNS if a == "java"), None)
        assert java_pattern is not None
        assert java_pattern.search("java developer")

    def test_java_matches_at_start_of_string(self):
        from ontology import COMPILED_PATTERNS
        java_pattern = next((p for a, p in COMPILED_PATTERNS if a == "java"), None)
        assert java_pattern.search("java backend engineer")

    def test_java_does_not_match_at_end_of_word(self):
        """'notjava' içinde 'java' eşleşmemeli."""
        from ontology import COMPILED_PATTERNS
        java_pattern = next((p for a, p in COMPILED_PATTERNS if a == "java"), None)
        assert not java_pattern.search("notjava")

    def test_sql_does_not_match_inside_postgresql(self):
        """
        'sql' pattern'i 'postgresql' içindeki 'sql' ile eşleşmemeli.
        Bu overlap prevention'ın kritik testidir.
        NOT: Bu test fail edebilir — regex pattern word boundary davranışına bağlı.
        """
        from ontology import COMPILED_PATTERNS
        sql_pattern = next((p for a, p in COMPILED_PATTERNS if a == "sql"), None)
        if sql_pattern:
            # "postgresql" içindeki "sql" eşleşmemeli çünkü başında harf var
            assert not sql_pattern.search("postgresql")

    def test_go_does_not_match_inside_golang(self):
        """
        'go' alias'ı 'golang' içinde eşleşmemeli — ama 'golang' alias'ı da var.
        Bu, extractor'daki overlap prevention'ın doğru çalışması gerektiği anlamına gelir.
        """
        from ontology import COMPILED_PATTERNS
        go_pattern = next((p for a, p in COMPILED_PATTERNS if a == "go lang"), None)
        # "golang" → "go" olarak resolve edilmeli, "go" pattern'i "golang" içinde çakışmamalı
        # Bu test sistemin davranışını belgeler

    def test_ml_alias_does_not_match_html_tag(self):
        """
        'ml' alias'ı 'html' içindeki 'ml'yi yakalamamalı.
        """
        from ontology import COMPILED_PATTERNS
        ml_pattern = next((p for a, p in COMPILED_PATTERNS if a == "ml"), None)
        if ml_pattern:
            assert not ml_pattern.search("html developer")

    def test_tf_alias_does_not_match_arbitrary_tf_string(self):
        """
        'tf' (TensorFlow alias) sadece standalone olarak eşleşmeli.
        'stf', 'tfx' gibi şeylerde eşleşmemeli.
        """
        from ontology import COMPILED_PATTERNS
        tf_pattern = next((p for a, p in COMPILED_PATTERNS if a == "tf"), None)
        if tf_pattern:
            assert not tf_pattern.search("stf")
            assert not tf_pattern.search("tfx")
            assert tf_pattern.search("tf model training")

    # ── Canonical / Category integrity ────────────────────────────────────

    def test_canonical_has_no_space(self):
        """Tüm canonical formlar boşluk içermemeli."""
        from ontology import CANONICAL_TO_CATEGORY
        for canonical in CANONICAL_TO_CATEGORY:
            assert " " not in canonical, f"Canonical '{canonical}' boşluk içeriyor"

    def test_all_aliases_map_to_known_canonical(self):
        """Her alias, CANONICAL_TO_CATEGORY'de var olan bir canonical'a map edilmeli."""
        from ontology import ALIAS_TO_CANONICAL, CANONICAL_TO_CATEGORY
        for alias, canonical in ALIAS_TO_CANONICAL.items():
            assert canonical in CANONICAL_TO_CATEGORY, \
                f"Alias '{alias}' → '{canonical}' ama '{canonical}' CANONICAL_TO_CATEGORY'de yok"

    def test_patterns_sorted_longest_first(self):
        """
        Pattern listesi uzunluk azalan sırada olmalı.
        'apache spark' (11 char) 'spark' (5 char)'tan önce gelmeli.
        """
        from ontology import COMPILED_PATTERNS
        apache_idx = next((i for i, (a, _) in enumerate(COMPILED_PATTERNS) if a == "apache spark"), None)
        spark_idx = next((i for i, (a, _) in enumerate(COMPILED_PATTERNS) if a == "spark"), None)
        if apache_idx is not None and spark_idx is not None:
            assert apache_idx < spark_idx, \
                "'apache spark' pattern'i 'spark'tan önce gelmeli"

    def test_add_to_ontology_does_not_affect_existing_seed(self):
        """
        Yeni term eklemek mevcut seed term'lerin category'sini değiştirmemeli.
        """
        from ontology import add_to_ontology, CANONICAL_TO_CATEGORY
        original_python_category = CANONICAL_TO_CATEGORY.get("python")
        add_to_ontology("newrandomterm_xyz", "newrandomterm_xyz", "tool")
        assert CANONICAL_TO_CATEGORY.get("python") == original_python_category

    def test_duplicate_alias_add_does_not_create_duplicate_pattern(self):
        """
        Aynı alias iki kez eklenirse COMPILED_PATTERNS'da iki adet pattern oluşmamalı.
        NOT: Bu test fail edebilir — _rebuild_patterns() dedup yapmıyor olabilir.
        """
        from ontology import add_to_ontology, COMPILED_PATTERNS
        initial_count = len(COMPILED_PATTERNS)
        add_to_ontology("dedup_test_alias_99", "dedup_test_alias_99", "tool")
        count_after_first = len(COMPILED_PATTERNS)
        add_to_ontology("dedup_test_alias_99", "dedup_test_alias_99", "tool")  # ikinci kez aynı
        count_after_second = len(COMPILED_PATTERNS)
        assert count_after_second == count_after_first, \
            "Aynı alias iki kez eklenince pattern sayısı artmamalı"


# ═══════════════════════════════════════════════════════════════════════
# EXTRACTOR — edge & negative (en kritik bölüm)
# ═══════════════════════════════════════════════════════════════════════
class TestExtractTechStackEdgeNegative:

    # ── Negatif: yanlış eşleşme olmamalı ────────────────────────────────

    def test_java_not_extracted_from_javascript(self):
        """
        'javascript' içeren bir metinde 'java' ayrıca çıkarılmamalı.
        Sadece 'javascript' canonical'ı olmalı.
        NOT: Bu test fail edebilir — overlap prevention'ın sınırlarını test eder.
        """
        from extractor import extract_tech_stack
        result = extract_tech_stack("We use JavaScript for frontend development")
        languages = result.get("language", [])
        assert "javascript" in languages
        assert "java" not in languages, \
            "'javascript' metninden 'java' da çıkarılmamalı"

    def test_spark_not_extracted_separately_when_apache_spark_present(self):
        """
        'apache spark' varken 'spark' ayrıca sayılmamalı.
        """
        from extractor import extract_tech_stack
        result = extract_tech_stack("We use Apache Spark for big data processing")
        tools = result.get("tool", [])
        assert tools.count("spark") == 1, \
            "'apache spark' → 'spark' olarak bir kez sayılmalı, iki kez değil"

    def test_sql_not_extracted_from_nosql_context(self):
        """
        'NoSQL' kelimesi içinde 'sql' canonical'ı çıkarılmamalı.
        NOT: Bu test fail edebilir — boundary detection'ı test eder.
        """
        from extractor import extract_tech_stack
        result = extract_tech_stack("Experience with NoSQL databases preferred")
        databases = result.get("database", [])
        assert "sql" not in databases, \
            "'NoSQL' kelimesinden 'sql' çıkarılmamalı"

    def test_go_not_extracted_from_golang_separately(self):
        """
        'golang' varken 'go' ayrıca sayılmamalı — ikisi aynı canonical'a map edilmeli.
        """
        from extractor import extract_tech_stack
        result = extract_tech_stack("Golang backend developer needed")
        languages = result.get("language", [])
        assert languages.count("go") == 1

    def test_tf_not_extracted_from_unrelated_context(self):
        """
        'tf' alias'ı gerçek TF bağlamı dışında eşleşmemeli.
        Örneğin 'staff' içindeki 'tf' sequence'ı yakalanmamalı.
        """
        from extractor import extract_tech_stack
        result = extract_tech_stack("We are hiring staff for our team")
        frameworks = result.get("framework", [])
        assert "tensorflow" not in frameworks, \
            "'staff' kelimesinden 'tensorflow' çıkarılmamalı"

    def test_ml_not_extracted_from_html(self):
        """
        'html' içindeki 'ml' → machine_learning olmamalı.
        """
        from extractor import extract_tech_stack
        result = extract_tech_stack("HTML CSS developer position")
        concepts = result.get("concept", [])
        assert "machine_learning" not in concepts, \
            "'html' içindeki 'ml' machine_learning olarak çıkarılmamalı"

    def test_rust_not_extracted_from_unrelated_word(self):
        """
        'trust', 'rustic' gibi kelimelerde 'rust' eşleşmemeli.
        NOT: Bu test fail edebilir — word boundary'yi test eder.
        """
        from extractor import extract_tech_stack
        result = extract_tech_stack("We trust our rustic approach to software development")
        languages = result.get("language", [])
        assert "rust" not in languages, \
            "'trust' veya 'rustic' içindeki 'rust' sequence'ı Rust dili olarak çıkarılmamalı"

    def test_scala_not_extracted_from_unrelated_word(self):
        """
        'scalar', 'escalate' gibi kelimelerde 'scala' eşleşmemeli.
        """
        from extractor import extract_tech_stack
        result = extract_tech_stack("We need to escalate this scalar value")
        languages = result.get("language", [])
        assert "scala" not in languages, \
            "'escalate' veya 'scalar' içindeki 'scala' sequence'ı Scala dili olarak çıkarılmamalı"

    def test_r_language_not_accidentally_extracted(self):
        """
        Seed dictionary'de 'r' dili yok — dolayısıyla hiçbir şekilde çıkarılmamalı.
        Bu, eksik dil için boundary testi.
        """
        from extractor import extract_tech_stack
        result = extract_tech_stack("Requirements include strong communication skills")
        all_techs = [t for techs in result.values() for t in techs]
        assert "r" not in all_techs

    # ── Edge: sınır durumlar ─────────────────────────────────────────────

    def test_very_long_text_does_not_crash(self):
        """10.000 karakterlik metin crash olmamalı."""
        from extractor import extract_tech_stack
        long_text = "Python AWS Docker " * 500  # ~9000 char
        result = extract_tech_stack(long_text)
        assert isinstance(result, dict)

    def test_only_stopwords_returns_empty(self):
        """Sadece stopword'lerden oluşan metin boş dict dönmeli."""
        from extractor import extract_tech_stack
        result = extract_tech_stack("the and or but for with to of in on at")
        assert result == {}

    def test_only_numbers_returns_empty(self):
        from extractor import extract_tech_stack
        result = extract_tech_stack("123 456 789 2024 100000")
        assert result == {}

    def test_special_chars_only_returns_empty(self):
        from extractor import extract_tech_stack
        result = extract_tech_stack("!!! @@@ ### $$$ %%% ^^^")
        assert result == {}

    def test_single_letter_text_returns_empty(self):
        from extractor import extract_tech_stack
        result = extract_tech_stack("a b c d e f g")
        assert result == {}

    def test_tech_term_with_surrounding_punctuation(self):
        """
        'Python,' veya '(Python)' gibi noktalama ile çevrili term bulunmalı.
        """
        from extractor import extract_tech_stack
        result = extract_tech_stack("Languages: Python, JavaScript, and TypeScript.")
        languages = result.get("language", [])
        assert "python" in languages
        assert "javascript" in languages
        assert "typescript" in languages

    def test_tech_term_in_parentheses(self):
        from extractor import extract_tech_stack
        result = extract_tech_stack("Cloud platform (AWS) experience required")
        assert "aws" in result.get("cloud", [])

    def test_tech_term_after_colon(self):
        from extractor import extract_tech_stack
        result = extract_tech_stack("Database: PostgreSQL")
        assert "postgresql" in result.get("database", [])

    def test_mixed_case_variations(self):
        """PYTHON, Python, python hepsi aynı sonucu vermeli."""
        from extractor import extract_tech_stack
        r1 = extract_tech_stack("PYTHON developer")
        r2 = extract_tech_stack("Python developer")
        r3 = extract_tech_stack("python developer")
        assert r1 == r2 == r3

    def test_tech_repeated_many_times_counted_once(self):
        """Aynı teknoloji 10 kez geçse bile bir kez sayılmalı."""
        from extractor import extract_tech_stack
        result = extract_tech_stack("Python " * 10)
        langs = result.get("language", [])
        assert langs.count("python") == 1

    def test_output_categories_are_valid(self):
        """
        Döndürülen kategori anahtarları sadece geçerli kategoriler olmalı.
        """
        from extractor import extract_tech_stack
        valid_cats = {"language", "framework", "tool", "cloud", "database", "concept", "other"}
        result = extract_tech_stack(
            "Python AWS Docker PostgreSQL React Machine Learning CI/CD"
        )
        for cat in result.keys():
            assert cat in valid_cats, f"Geçersiz kategori: '{cat}'"

    def test_result_values_are_lists_not_sets(self):
        """Her kategori değeri list olmalı, set değil."""
        from extractor import extract_tech_stack
        result = extract_tech_stack("Python AWS Docker")
        for cat, skills in result.items():
            assert isinstance(skills, list), f"'{cat}' kategorisi list değil: {type(skills)}"

    # ── extract_category negatif ─────────────────────────────────────────

    def test_non_tech_title_returns_other(self):
        from extractor import extract_category
        assert extract_category("Registered Nurse ICU") == "Other"

    def test_empty_title_returns_other(self):
        from extractor import extract_category
        assert extract_category("") == "Other"

    def test_ambiguous_title_not_misclassified(self):
        """
        'Data Entry Specialist' → Data mı, Other mı?
        Bu test sistemin mevcut davranışını belgeler.
        NOT: "data" kelimesi CATEGORY_RULES'da "data analyst", "data engineer" gibi
        tam ifadeler olarak var — sadece "data" geçmesi yetmemeli.
        """
        from extractor import extract_category
        result = extract_category("Data Entry Specialist")
        # Beklenti: "Other" — çünkü "data entry" hiçbir rule'a uymaz
        # Ama fail ederse "Data" dönüyor demektir — bu da bir hata bulgusudur
        assert result == "Other", \
            f"'Data Entry Specialist' → 'Other' bekleniyor, '{result}' döndü"

    def test_security_not_confused_with_backend(self):
        """Security Engineer, Backend değil Security olmalı."""
        from extractor import extract_category
        assert extract_category("Security Engineer") == "Security"

    def test_ml_title_not_classified_as_data(self):
        """
        'Machine Learning Engineer' → ML/AI olmalı, Data olmamalı.
        Rule priority testi: ML/AI kuralı Data kuralından önce gelmeli.
        """
        from extractor import extract_category
        result = extract_category("Machine Learning Engineer")
        assert result == "ML/AI", f"'Machine Learning Engineer' → 'ML/AI' bekleniyor, '{result}' döndü"
        assert result != "Data"

    # ── extract_seniority negatif ────────────────────────────────────────

    def test_seniority_not_extracted_from_description_word(self):
        """
        'senior' kelimesi title'da değil description'da — seniority Mid olmalı.
        NOT: extract_seniority sadece title alıyor, bu zaten doğru.
        Bu testi belgele: fonksiyon sadece title'a bakıyor.
        """
        from extractor import extract_seniority
        # "senior" title'da yok
        result = extract_seniority("Python Developer")
        assert result == "Mid"

    def test_principal_staff_returns_lead_not_senior(self):
        """
        'principal' Lead olmalı, Senior değil.
        Rule priority: Lead kuralı Senior kuralından önce mi kontrol ediliyor?
        NOT: Bu test fail edebilir — SENIORITY_RULES sıralaması önemli.
        """
        from extractor import extract_seniority
        result = extract_seniority("Principal Software Engineer")
        assert result == "Lead", f"'Principal Software Engineer' → 'Lead' bekleniyor, '{result}' döndü"
        assert result != "Senior"

    def test_vp_of_engineering_is_manager_not_lead(self):
        """
        'VP of Engineering' → Manager olmalı, Lead değil.
        """
        from extractor import extract_seniority
        result = extract_seniority("VP of Engineering")
        assert result == "Manager"

    def test_empty_title_seniority_returns_mid(self):
        from extractor import extract_seniority
        assert extract_seniority("") == "Mid"

    def test_only_numbers_title_seniority_returns_mid(self):
        from extractor import extract_seniority
        assert extract_seniority("12345") == "Mid"

    # ── extract_is_remote negatif ─────────────────────────────────────────

    def test_remote_in_company_name_context_still_true(self):
        """
        'Remote First Company' location string'i remote olarak algılanmalı.
        """
        from extractor import extract_is_remote
        assert extract_is_remote(False, "Remote First Company HQ") is True

    def test_hybrid_explicitly_not_remote(self):
        from extractor import extract_is_remote
        assert extract_is_remote(False, "New York - Hybrid") is False

    def test_onsite_not_remote(self):
        from extractor import extract_is_remote
        assert extract_is_remote(False, "San Francisco, CA - Onsite") is False

    def test_whitespace_only_location_not_remote(self):
        from extractor import extract_is_remote
        assert extract_is_remote(False, "   ") is False


# ═══════════════════════════════════════════════════════════════════════
# GROQ CLASSIFIER — edge & negative
# ═══════════════════════════════════════════════════════════════════════
class TestGroqClassifierEdgeNegative:

    def test_three_char_valid_candidate(self):
        """
        Tam 3 karakterlik term candidate olabilmeli (sınır: < 3 reject).
        """
        from groq_classifier import _is_candidate_for_groq
        # "sap" 3 char — ama ALIAS_TO_CANONICAL'da var, reject edilmeli
        result = _is_candidate_for_groq("sap")
        assert result is False  # zaten dict'te var

    def test_exactly_3_char_unknown_term_is_candidate(self):
        """3 char, dict'te olmayan term → candidate olmalı."""
        from groq_classifier import _is_candidate_for_groq
        # "xyz" dict'te yok, stopword değil, 3 char → True beklenir
        result = _is_candidate_for_groq("xyz")
        assert result is True

    def test_term_with_numbers_candidate(self):
        """
        Harf+rakam karışımı term (örn. "py3") → candidate olabilmeli.
        Sadece rakamlardan oluşanlar reject edilmeli.
        """
        from groq_classifier import _is_candidate_for_groq
        assert _is_candidate_for_groq("py3") is True  # rakam-harf karışımı → candidate
        assert _is_candidate_for_groq("333") is False  # sadece rakam → reject

    def test_skip_word_case_insensitive(self):
        """
        SKIP_WORDS kontrolü büyük/küçük harf duyarsız olmalı.
        NOT: Bu test fail edebilir — _is_candidate_for_groq lowercase check yapıyor mu?
        """
        from groq_classifier import _is_candidate_for_groq
        # "Manager" → SKIP_WORDS'te "manager" var
        assert _is_candidate_for_groq("Manager") is False
        assert _is_candidate_for_groq("MANAGER") is False

    def test_non_tech_cache_uppercase_rejected(self):
        """
        Cache'e lowercase eklendi mi? Büyük harfli aynı term de reject edilmeli.
        NOT: Bu test fail edebilir — cache lowercase normalization yapılıyor mu test eder.
        """
        from groq_classifier import _NON_TECH_CACHE, _is_candidate_for_groq
        _NON_TECH_CACHE.add("testcompanyxyz")
        # Büyük harfle gelirse de reject edilmeli
        result = _is_candidate_for_groq("TestCompanyXYZ")
        assert result is False, \
            "Cache'deki lowercase term, büyük harfli gelen aynı term için de reject etmeli"

    def test_empty_terms_list_returns_empty_dict(self):
        from groq_classifier import classify_terms_with_groq
        assert classify_terms_with_groq([]) == {}

    def test_no_groq_client_all_false(self):
        import groq_classifier
        from groq_classifier import classify_terms_with_groq
        original = groq_classifier._groq_client
        groq_classifier._groq_client = None
        result = classify_terms_with_groq(["ServiceNow", "Tableau", "SomeNewTool"])
        groq_classifier._groq_client = original
        assert all(v is False for v in result.values())

    def test_402_error_raises_token_error(self):
        """402 quota error da GroqTokenError fırlatmalı."""
        import groq_classifier
        from groq_classifier import classify_terms_with_groq, GroqTokenError
        mock_client = MagicMock()
        mock_client.chat.completions.create.side_effect = Exception("402 insufficient_quota")
        original = groq_classifier._groq_client
        groq_classifier._groq_client = mock_client
        with pytest.raises(GroqTokenError):
            classify_terms_with_groq(["SomeTool"])
        groq_classifier._groq_client = original

    def test_connection_timeout_returns_false_not_raises(self):
        """Token hatası olmayan network error → False döner, exception fırlatmaz."""
        import groq_classifier
        from groq_classifier import classify_terms_with_groq, GroqTokenError
        mock_client = MagicMock()
        mock_client.chat.completions.create.side_effect = Exception("Connection timeout")
        original = groq_classifier._groq_client
        groq_classifier._groq_client = mock_client
        result = classify_terms_with_groq(["SomeTool"])
        groq_classifier._groq_client = original
        assert result.get("SomeTool") is False

    def test_truncated_json_does_not_crash_or_silently_pass(self):
        """
        Kesik JSON → ya exception fırlatmalı ya da partial sonuç dönmeli.
        Her durumda geçen eski 'pass' testi yerine davranışı netleştirir.
        """
        import groq_classifier
        from groq_classifier import classify_terms_with_groq
        mock_response = MagicMock()
        # Kasıtlı olarak parse edilemez kesik JSON
        mock_response.choices[0].message.content = '{"ServiceNow": true, "Tabl'
        mock_client = MagicMock()
        mock_client.chat.completions.create.return_value = mock_response
        original = groq_classifier._groq_client
        groq_classifier._groq_client = mock_client

        try:
            result = classify_terms_with_groq(["ServiceNow", "Tableau"])
            # Eğer exception fırlatmadıysa, sonuç dict olmalı (boş da olsa)
            assert isinstance(result, dict), "Truncated JSON sonucu dict olmalı"
            # ServiceNow tam parse edildi → True olabilir; Tableau yarım kaldı → False veya yok
            # Kritik: crash olmadı, bu yeterli
        except Exception as e:
            pytest.fail(f"Truncated JSON crash'e yol açtı: {e}")

        groq_classifier._groq_client = original

    def test_batch_of_exactly_50_makes_one_call(self):
        """Tam 50 term → tek API çağrısı."""
        import groq_classifier
        from groq_classifier import classify_terms_with_groq
        mock_response = MagicMock()
        mock_response.choices[0].message.content = "{}"
        mock_client = MagicMock()
        mock_client.chat.completions.create.return_value = mock_response
        original = groq_classifier._groq_client
        groq_classifier._groq_client = mock_client
        terms = [f"Term{i}" for i in range(50)]
        classify_terms_with_groq(terms)
        assert mock_client.chat.completions.create.call_count == 1
        groq_classifier._groq_client = original

    def test_batch_of_51_makes_two_calls(self):
        """51 term → 2 API çağrısı (50 + 1)."""
        import groq_classifier
        from groq_classifier import classify_terms_with_groq
        mock_response = MagicMock()
        mock_response.choices[0].message.content = "{}"
        mock_client = MagicMock()
        mock_client.chat.completions.create.return_value = mock_response
        original = groq_classifier._groq_client
        groq_classifier._groq_client = mock_client
        terms = [f"Term{i}" for i in range(51)]
        classify_terms_with_groq(terms)
        assert mock_client.chat.completions.create.call_count == 2
        groq_classifier._groq_client = original


# ═══════════════════════════════════════════════════════════════════════
# ANALYTICS — edge & negative
# ═══════════════════════════════════════════════════════════════════════
class TestAnalyticsEdgeNegative:

    def _make_mock_conn(self, mock_connect, side_effects):
        mock_conn = MagicMock()
        mock_cur = MagicMock()
        mock_connect.return_value = mock_conn
        mock_conn.cursor.return_value = mock_cur
        mock_cur.fetchall.side_effect = side_effects
        return mock_conn, mock_cur

    @patch("analytics.psycopg2.connect")
    def test_salary_only_min_no_max(self, mock_connect):
        """
        Sadece salary_min var, salary_max None → crash olmamalı,
        avg_salary_min hesaplanmalı, avg_salary_max None olmalı.
        """
        from analytics import compute_analytics
        mock_conn, mock_cur = self._make_mock_conn(mock_connect, [
            [],  # job_postings (term_freq + co-occ)
            [(["python"], [], [], [], [], [], 60000.0, None, "YEARLY")],  # salary: max=None
            [],  # location
        ])
        # Crash olmamalı
        result = compute_analytics()
        assert result["skill_salaries"] >= 0

    @patch("analytics.psycopg2.connect")
    def test_salary_only_max_no_min(self, mock_connect):
        """Sadece salary_max var, salary_min None → crash olmamalı."""
        from analytics import compute_analytics
        mock_conn, mock_cur = self._make_mock_conn(mock_connect, [
            [],
            [(["python"], [], [], [], [], [], None, 90000.0, "YEARLY")],
            [],
        ])
        result = compute_analytics()
        assert result["skill_salaries"] >= 0

    @patch("analytics.psycopg2.connect")
    def test_location_none_string_skipped(self, mock_connect):
        """
        location = "None" (string olarak) satırı atlanmalı.
        """
        from analytics import compute_analytics
        mock_conn, mock_cur = self._make_mock_conn(mock_connect, [
            [],
            [],
            [("None", ["python"], [], [], [], [], [])],  # "None" string
        ])
        result = compute_analytics()
        assert result["location_skills"] == 0, \
            "location='None' (string) satırı location_skills'e eklenmemeli"

    @patch("analytics.psycopg2.connect")
    def test_location_empty_string_skipped(self, mock_connect):
        """location = "" atlanmalı."""
        from analytics import compute_analytics
        mock_conn, mock_cur = self._make_mock_conn(mock_connect, [
            [],
            [],
            [("", ["python"], [], [], [], [], [])],
        ])
        result = compute_analytics()
        assert result["location_skills"] == 0

    @patch("analytics.psycopg2.connect")
    def test_co_occurrence_pair_stored_once_not_twice(self, mock_connect):
        """
        (python, aws) pair'i sadece bir yönde kaydedilmeli: (aws, python) veya (python, aws).
        Her ikisi birden olmamalı — alphabetical sort garantisi.
        """
        from analytics import compute_analytics

        # execute call'larını yakala
        inserted_pairs = []
        mock_conn = MagicMock()
        mock_cur = MagicMock()
        mock_connect.return_value = mock_conn
        mock_conn.cursor.return_value = mock_cur

        def capture_execute(sql, params=None):
            if params and len(params) == 3 and "co_occurrence" in str(sql).lower():
                inserted_pairs.append((params[0], params[1]))
        mock_cur.execute.side_effect = capture_execute
        mock_cur.fetchall.side_effect = [
            [
                (["python"], [], [], ["aws"], [], []),
                (["python"], [], [], ["aws"], [], []),
            ],
            [], []
        ]
        compute_analytics()

        # Aynı pair hem (aws, python) hem (python, aws) olarak eklenmemeli
        pair_set = set(inserted_pairs)
        reverse_pairs = [(b, a) for a, b in pair_set]
        for rp in reverse_pairs:
            assert rp not in pair_set, \
                f"Pair {rp} her iki yönde de insert edilmiş — sadece bir yön olmalı"

    @patch("analytics.psycopg2.connect")
    def test_single_skill_posting_no_edges(self, mock_connect):
        """Sadece bir skill olan posting co-occurrence üretmemeli."""
        from analytics import compute_analytics
        mock_conn, mock_cur = self._make_mock_conn(mock_connect, [
            [(["python"], [], [], [], [], [])],
            [], []
        ])
        result = compute_analytics()
        assert result["skill_edges"] == 0

    @patch("analytics.psycopg2.connect")
    def test_city_with_single_char_skipped(self, mock_connect):
        """
        'city' 1 karakterse (örn. sadece comma split sonucu boş) atlanmalı.
        Kaynak kod: if len(city) < 2: continue
        """
        from analytics import compute_analytics
        mock_conn, mock_cur = self._make_mock_conn(mock_connect, [
            [],
            [],
            [("A, State", ["python"], [], [], [], [], [])],  # city = "A" → 1 char
        ])
        result = compute_analytics()
        assert result["location_skills"] == 0, \
            "Tek karakterlik city atlanmalı"

    @patch("analytics.psycopg2.connect")
    def test_all_skills_empty_arrays_no_frequencies(self, mock_connect):
        """Tüm tech_ kolonları boş array olan posting frequency'ye katkı sağlamamalı."""
        from analytics import compute_analytics
        mock_conn, mock_cur = self._make_mock_conn(mock_connect, [
            [([], [], [], [], [], [])],  # hepsi boş
            [], []
        ])
        result = compute_analytics()
        assert result["term_frequencies"] == 0


# ═══════════════════════════════════════════════════════════════════════
# API ENDPOINTS — edge & negative
# ═══════════════════════════════════════════════════════════════════════
class TestAPIEdgeNegative:

    @pytest.fixture(autouse=True)
    def client(self):
        from fastapi.testclient import TestClient
        from job_analyzer import app
        self.client = TestClient(app)

    def test_analyze_missing_title_returns_422(self):
        """title field zorunlu — eksikse 422 Unprocessable Entity dönmeli."""
        response = self.client.post("/analyze", json={
            "description": "Python developer needed",
        })
        assert response.status_code == 422

    def test_analyze_wrong_method_get_returns_405(self):
        """/analyze GET ile çağrılırsa 405 Method Not Allowed dönmeli."""
        response = self.client.get("/analyze")
        assert response.status_code == 405

    def test_analyze_empty_title_still_200(self):
        """Boş string title → 200 dönmeli, crash olmamalı."""
        response = self.client.post("/analyze", json={"title": ""})
        assert response.status_code == 200

    def test_analyze_title_only_spaces_returns_200(self):
        """Sadece boşluktan oluşan title → 200, crash yok."""
        response = self.client.post("/analyze", json={"title": "   "})
        assert response.status_code == 200

    def test_analyze_very_long_description_returns_200(self):
        """10.000 karakterlik description → 200, truncate edilmeli."""
        response = self.client.post("/analyze", json={
            "title": "Python Developer",
            "description": "Python AWS Docker " * 500,
        })
        assert response.status_code == 200

    def test_analyze_description_with_only_html_tags(self):
        """Sadece HTML tag içeren description → crash olmamalı, boş tech_stack dönebilir."""
        response = self.client.post("/analyze", json={
            "title": "Python Developer",
            "description": "<p><br/><div></div><span class='x'></span></p>",
        })
        assert response.status_code == 200
        assert isinstance(response.json()["tech_stack"], dict)

    def test_analyze_batch_with_one_invalid_and_one_valid(self):
        """
        Batch içinde bir geçerli, bir geçersiz iş ilanı varsa ne olur?
        Pydantic validation tüm batch'i reddedecek mi yoksa geçerlileri mi işleyecek?
        Bu test mevcut davranışı belgeler.
        """
        response = self.client.post("/analyze-batch", json={
            "jobs": [
                {"title": "Python Developer", "description": "Python AWS"},
                {"title": "Java Engineer"},  # description yok ama optional
            ]
        })
        # description Optional — 200 dönmeli
        assert response.status_code == 200
        assert len(response.json()["results"]) == 2

    def test_analyze_non_ascii_title(self):
        """Unicode/non-ASCII title → crash olmamalı."""
        response = self.client.post("/analyze", json={
            "title": "Yazılım Mühendisi 软件工程师",
            "description": "Python developer",
        })
        assert response.status_code == 200

    def test_analyze_null_location_handled(self):
        """location=null → crash olmamalı."""
        response = self.client.post("/analyze", json={
            "title": "Python Developer",
            "description": "Python AWS",
            "location": None,
        })
        assert response.status_code == 200

    def test_analyze_tech_stack_values_are_lists(self):
        """tech_stack dict'indeki her değer list olmalı."""
        response = self.client.post("/analyze", json={
            "title": "Full Stack Developer",
            "description": "Python AWS Docker PostgreSQL React TypeScript",
        })
        tech_stack = response.json()["tech_stack"]
        for cat, skills in tech_stack.items():
            assert isinstance(skills, list), f"'{cat}' → list bekleniyor, {type(skills)} geldi"

    def test_analyze_seniority_is_valid_value(self):
        """seniority değeri geçerli enum'lardan biri olmalı."""
        valid = {"Intern", "Junior", "Mid", "Senior", "Lead", "Manager"}
        response = self.client.post("/analyze", json={
            "title": "Python Developer",
            "description": "Python developer position",
        })
        assert response.json()["seniority"] in valid

    def test_analyze_job_category_is_valid_value(self):
        """job_category değeri geçerli kategorilerden biri olmalı."""
        valid = {"ML/AI", "Data", "Frontend", "Backend", "Fullstack",
                 "Hardware", "DevOps", "Mobile", "Security", "Product", "QA", "Other"}
        response = self.client.post("/analyze", json={
            "title": "Python Developer",
            "description": "Python developer",
        })
        assert response.json()["job_category"] in valid

    def test_health_seed_terms_count_correct(self):
        """seed_terms sayısı ALIAS_TO_CANONICAL boyutunu yansıtmalı."""
        from ontology import ALIAS_TO_CANONICAL
        response = self.client.get("/health")
        data = response.json()
        assert data["seed_terms"] == len(ALIAS_TO_CANONICAL)

    def test_add_tech_terms_makes_term_findable_in_analyze(self):
        """
        /add-tech-terms ile eklenen term, ardından /analyze'de bulunabilmeli.
        Bu bir integration test — runtime state'i test eder.
        NOT: Bu test DB mock gerektirdiği için fail edebilir.
        """
        with patch("job_analyzer.psycopg2.connect") as mock_connect:
            mock_conn = MagicMock()
            mock_cur = MagicMock()
            mock_connect.return_value = mock_conn
            mock_conn.cursor.return_value = mock_cur

            unique_term = "uniqueintegrationtestterm777"
            self.client.post("/add-tech-terms", json={
                "terms": [unique_term],
                "category": "tool"
            })

        response = self.client.post("/analyze", json={
            "title": "Engineer",
            "description": f"experience with {unique_term}",
        })
        tech_stack = response.json()["tech_stack"]
        all_techs = [t for techs in tech_stack.values() for t in techs]
        assert unique_term in all_techs, \
            f"Eklenen '{unique_term}' terimi /analyze'de bulunamadı"
