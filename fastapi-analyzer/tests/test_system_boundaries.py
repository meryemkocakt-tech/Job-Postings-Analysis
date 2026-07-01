"""
test_system_boundaries.py
=========================
Sistemin bilinen sınırlarını ve kasıtlı tasarım kararlarını belgeleyen testler.

Bu dosyadaki testler iki kategoriye ayrılır:

  @pytest.mark.xfail  → Sistemin yapamadığı şeyler. Fail etmesi BEKLENEN ve
                         KABUL EDİLEN durumlardır. Bunlar bug değil, tasarım
                         kararı veya bilinen kısıtlardır.

  Normal testler      → Sistemin doğru yaptığı ama hassas olan durumlar.
                         Bunların geçmesi beklenir.

Neden bu dosya var?
  Happy path testleri sistemin ne yapabildiğini gösterir.
  Bu dosya sistemin nerede durduğunu, neyi kasıtlı olarak
  yapmadığını ve hangi trade-off'ların yapıldığını gösterir.
  İyi bir test suite her ikisini de içerir.
"""

import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'fastapi-analyzer'))

import pytest


# ═══════════════════════════════════════════════════════════════════════
# BÖLÜM 1: DİL / ARAÇ TARAMA SINIRLARI
# Groq olmadan (use_groq=False) dictionary dışı teknolojiler bulunamaz.
# Bulk import varsayılan olarak use_groq=False çalışır.
# ═══════════════════════════════════════════════════════════════════════
class TestDictionaryBoundaries:

    @pytest.mark.xfail(
        reason="R dili seed dictionary'de yok. Groq olmadan tespit edilemez. "
               "İstatistik odaklı iş ilanlarında false negative üretir.",
        strict=True
    )
    def test_r_language_not_detected_without_groq(self):
        """
        R programlama dili seed ontology'de tanımlı değil.
        Groq kapalıyken 'R programming' içeren ilanlar bu dili kaçırır.
        Bu, istatistik/veri bilimi ilanlarında coverage eksikliğine yol açar.
        """
        from extractor import extract_tech_stack
        result = extract_tech_stack("R programming and statistical analysis experience required")
        assert "r" in result.get("language", [])

    @pytest.mark.xfail(
        reason="MATLAB seed dictionary'de yok. Groq olmadan tespit edilemez. "
               "Akademik ve mühendislik ilanlarında false negative üretir.",
        strict=True
    )
    def test_matlab_not_detected_without_groq(self):
        """
        MATLAB mühendislik ve akademik iş ilanlarında sık geçer.
        Seed dictionary'de olmadığı için Groq olmadan tespit edilemez.
        """
        from extractor import extract_tech_stack
        result = extract_tech_stack("MATLAB and Simulink experience for signal processing role")
        assert "matlab" in result.get("tool", [])

    @pytest.mark.xfail(
        reason="Salesforce seed dictionary'de yok. Groq olmadan tespit edilemez. "
               "CRM odaklı iş ilanlarında yaygın geçer.",
        strict=True
    )
    def test_salesforce_not_detected_without_groq(self):
        """
        Salesforce kurumsal yazılım ilanlarında çok sık geçer.
        Groq classify ettiğinde dynamic_tech_terms'e eklenir,
        ancak Groq kapalıyken tamamen gözden kaçar.
        """
        from extractor import extract_tech_stack
        result = extract_tech_stack("Salesforce CRM administrator with 3 years experience")
        assert "salesforce" in result.get("tool", [])

    @pytest.mark.xfail(
        reason="PowerShell seed dictionary'de yok. Groq olmadan tespit edilemez. "
               "Windows sistem yönetimi ilanlarında yaygın geçer.",
        strict=True
    )
    def test_powershell_not_detected_without_groq(self):
        """
        PowerShell Windows ortamı ve DevOps ilanlarında sıkça geçer.
        Seed ontology kapsamı dışında kalır.
        """
        from extractor import extract_tech_stack
        result = extract_tech_stack("PowerShell scripting and Windows Server administration required")
        assert "powershell" in result.get("tool", [])

    @pytest.mark.xfail(
        reason="Solidity/Web3 araçları seed dictionary'de yok. "
               "Blockchain iş ilanlarında tamamen gözden kaçar.",
        strict=True
    )
    def test_solidity_not_detected_without_groq(self):
        """
        Blockchain ve Web3 ekosistemi (Solidity, Hardhat, Truffle vb.)
        seed dictionary'de tanımlı değil. Bu alan iş ilanlarında
        büyüyen bir segment olmasına rağmen kapsam dışı kalır.
        """
        from extractor import extract_tech_stack
        result = extract_tech_stack("Solidity smart contract developer for DeFi protocol")
        assert "solidity" in result.get("language", [])

    @pytest.mark.xfail(
        reason="'Go' tek başına çok yaygın bir İngilizce kelime. "
               "False positive önlemek için alias olarak kullanılamıyor. "
               "Sadece 'golang' ve 'go lang' alias'ları çalışıyor. "
               "Bu kasıtlı bir trade-off kararı.",
        strict=True
    )
    def test_go_language_standalone_not_detected(self):
        """
        'Go' tek başına İngilizce'de çok yaygın bir kelime ('go above and beyond',
        'go-to solution' vb.). Bu nedenle 'go' alias'ı false positive üretir.
        Sistem sadece 'golang' ve 'go lang' alias'larını tanır.
        'Go experience' yazan bir ilan bu nedenle kaçırılır.

        Trade-off: Precision > Recall — yanlış pozitif vermemek için
        bazı doğru pozitiflerden vazgeçilmiştir.
        """
        from extractor import extract_tech_stack
        result = extract_tech_stack("We need a developer with Go experience and strong algorithms background")
        assert "go" in result.get("language", [])


# ═══════════════════════════════════════════════════════════════════════
# BÖLÜM 2: BAĞLAM KÖRLÜĞÜ (CONTEXT BLINDNESS)
# Sistem regex tabanlı çalışır, bağlamı anlayamaz.
# Aynı kelime farklı anlamlarda geçtiğinde yanlış sonuç üretir.
# ═══════════════════════════════════════════════════════════════════════
class TestContextBlindness:

    @pytest.mark.xfail(
        reason="'CV' alias'ı bağlamdan bağımsız olarak computer_vision çıkarıyor. "
               "İş ilanlarında 'CV' çoğunlukla özgeçmiş (curriculum vitae) anlamında kullanılır. "
               "Regex tabanlı sistem bu ayrımı yapamaz.",
        strict=True
    )
    def test_cv_in_job_context_not_computer_vision(self):
        """
        'Please send your CV' cümlesinde 'CV' özgeçmiş anlamındadır.
        Ancak sistem 'cv' alias'ını görünce computer_vision çıkarır.
        Bu, HR odaklı metin parçalarında false positive üretir.

        Gerçek örnek: "Send your CV and cover letter to jobs@company.com"
        → Sistem: computer_vision bulundu (YANLIŞ)
        → Beklenen: boş sonuç

        Çözüm yolu: NLP context awareness veya 'CV' alias'ının kaldırılması.
        """
        from extractor import extract_tech_stack
        result = extract_tech_stack("Please send your CV and cover letter to hr@company.com")
        concepts = result.get("concept", [])
        assert "computer_vision" not in concepts

    @pytest.mark.xfail(
        reason="'ML' alias'ı bağlamdan bağımsız machine_learning çıkarıyor. "
               "'ML' bazen 'milliliter', kişi adı baş harfi veya başka kısaltmalar için kullanılır.",
        strict=True
    )
    def test_ml_abbreviation_in_non_tech_context(self):
        """
        'ML' kısaltması iş ilanlarında nadiren de olsa farklı anlamlarda geçer.
        Örneğin tıp, lojistik veya hukuk alanı ilanlarında 'ML' farklı anlam taşır.
        Sistem bağlamı anlayamadığı için her 'ML'yi machine_learning sayar.
        """
        from extractor import extract_tech_stack
        # Tıp alanı ilanı — ML burada "milliliter" veya medikal kısaltma
        result = extract_tech_stack("Administer 5 ML of solution per patient protocol guidelines")
        concepts = result.get("concept", [])
        assert "machine_learning" not in concepts

    @pytest.mark.xfail(
        reason="'Python' kelimesi nadiren de olsa gerçek yılan anlamında geçer. "
               "Sistem bağlamı anlayamaz, her 'python' kelimesini dil olarak işaretler. "
               "Hayvanat bahçesi veya doğa bilimleri ilanlarında false positive üretir.",
        strict=True
    )
    def test_python_in_non_programming_context(self):
        """
        'Python' kelimesi zooloji veya doğa bilimleri bağlamında gerçek yılan anlamında kullanılır.
        Sistem regex ile eşleştiği için her 'python' kelimesini programlama dili sayar.
        Edge case olsa da görmezden gelinemez.
        """
        from extractor import extract_tech_stack
        result = extract_tech_stack(
            "Zookeeper position: experience handling reptiles including python and boa constrictor"
        )
        languages = result.get("language", [])
        assert "python" not in languages

    @pytest.mark.xfail(
        reason="'Rust' kelimesi bağlamdan bağımsız tespit edilir. "
               "'rusty skills', 'rust prevention' gibi ifadelerde false positive riski var. "
               "Word boundary kısmen koruma sağlar ama semantik ayrım yapılamaz.",
        strict=True
    )
    def test_rust_in_non_programming_context(self):
        """
        'Rust' kelimesi madencilik, inşaat veya otomotiv ilanlarında
        gerçek pas/korozyon anlamında kullanılır.
        Sistem word boundary kontrolü yapar ancak semantik bağlamı anlayamaz.
        """
        from extractor import extract_tech_stack
        result = extract_tech_stack(
            "Metal fabrication specialist needed, must prevent rust and corrosion on steel structures"
        )
        languages = result.get("language", [])
        assert "rust" not in languages


# ═══════════════════════════════════════════════════════════════════════
# BÖLÜM 2b: PREPROCESSOR / ONTOLOGY SENKRONIZASYON HATASI
# TECHNICAL_TERMS token'a çeviriyor ama ALIAS_TO_CANONICAL boşluklu hali bekliyor.
# Bu sistemin en kapsamlı yapısal bug'ı — birden fazla terimi etkiliyor.
# ═══════════════════════════════════════════════════════════════════════
class TestPreprocessorOntologyMismatch:

    def test_data_science_phrase_detected(self):
        """
        BUG FIX: ontology.py'e 'data_science' underscore alias'ı eklendi.
        Önceden preserve_technical_terms 'data science' → 'data_science' yapıyor,
        ama ALIAS_TO_CANONICAL'da sadece 'data science' (boşluklu) vardı → eşleşme yoktu.
        Fix sonrası 'data_science' alias'ı da tanınıyor.
        """
        from extractor import extract_tech_stack
        result = extract_tech_stack("data science experience required with python and sql")
        assert "data_science" in result.get("concept", [])

    def test_big_data_phrase_detected(self):
        """
        BUG FIX: ontology.py'e 'big_data' underscore alias'ı eklendi.
        Aynı preprocessor/ontology senkronizasyon bug'ının düzeltmesi.
        110.000 ilanın tamamında bu terim artık doğru tespit ediliyor.
        """
        from extractor import extract_tech_stack
        result = extract_tech_stack("big data engineer with hadoop and spark experience")
        assert "big_data" in result.get("concept", [])

    @pytest.mark.xfail(
        reason="'natural language processing' → preserve_technical_terms 'nlp' token'ına çeviriyor. "
               "Bu durumda 'nlp' alias'ı çalışıyor ama 'natural language processing' "
               "tam yazımı da aynı anda geçiyorsa duplicate sayılabilir.",
        strict=True
    )
    def test_nlp_full_phrase_and_alias_both_present(self):
        """
        'natural language processing and nlp' içeren metinde:
        - preserve_technical_terms: 'natural language processing' → 'nlp'
        - Metinde 'nlp' de var
        - Sonuç: 'nlp nlp engineer' gibi bir metin oluşuyor
        - Sistem sadece bir 'nlp' buluyor (doğru)
        ama 'natural language processing' tam yazımı artık metinde yok.
        """
        from preprocessor import preserve_technical_terms
        result = preserve_technical_terms("natural language processing and nlp engineer")
        # "natural language processing" korunmuş olmalıydı, ama "nlp"ye dönüştü
        assert "natural language processing" in result

    def test_rest_api_phrase_detected(self):
        """
        BUG FIX: rest_api zaten 'rest_api' alias'ına sahipti (ontology.py satır 91).
        Ama data_science ve big_data fix'i yapılırken bu da doğrulandı.
        REST API ilanlarında artık doğru tespit ediliyor.
        """
        from extractor import extract_tech_stack
        result = extract_tech_stack("build and maintain REST API endpoints for mobile clients")
        assert "rest_api" in result.get("concept", [])


# ═══════════════════════════════════════════════════════════════════════
# BÖLÜM 2c: DICTIONARY KAPSAM BOŞLUKLARI
# Seed dictionary'de olmayan ama yaygın teknolojiler.
# ═══════════════════════════════════════════════════════════════════════
class TestDictionaryCoverageGaps:

    @pytest.mark.xfail(
        reason="Unity ve Unreal Engine seed dictionary'de yok. "
               "Oyun geliştirme ilanları tamamen kapsam dışı.",
        strict=True
    )
    def test_unity_not_detected(self):
        """
        Oyun geliştirme sektörü (Unity, Unreal Engine, Godot) seed dictionary'de yok.
        Bu alandaki iş ilanları tech stack boş dönüyor.
        """
        from extractor import extract_tech_stack
        result = extract_tech_stack("Unity game developer with Unreal Engine experience")
        assert "unity" in result.get("tool", [])

    @pytest.mark.xfail(
        reason="Xamarin ve Ionic seed dictionary'de yok. "
               "Cross-platform mobile ilanları kapsam dışı.",
        strict=True
    )
    def test_xamarin_ionic_not_detected(self):
        """
        Cross-platform mobile framework'leri (Xamarin, Ionic, Cordova)
        seed dictionary'de yok. Flutter ve React Native de eksik.
        """
        from extractor import extract_tech_stack
        result = extract_tech_stack("Xamarin and Ionic mobile developer for iOS and Android")
        assert "xamarin" in result.get("framework", [])

    @pytest.mark.xfail(
        reason="Hadoop ve Hive seed dictionary'de yok. "
               "Big data processing araçları eksik — Spark var ama ekosistem tamamlanmamış.",
        strict=True
    )
    def test_hadoop_hive_not_detected(self):
        """
        Hadoop ekosistemi (Hadoop, Hive, HBase, Pig, Oozie) seed dictionary'de yok.
        Apache Spark var ama aynı big data kategorisindeki diğer araçlar eksik.
        Bu tutarsızlık veri mühendisliği ilanlarında eksik kapsama yol açıyor.
        """
        from extractor import extract_tech_stack
        result = extract_tech_stack("Hadoop MapReduce and Hive data engineer position")
        assert "hadoop" in result.get("tool", [])

    @pytest.mark.xfail(
        reason="SAS ve SPSS seed dictionary'de yok. "
               "İstatistik yazılımları eksik — akademik ve araştırma ilanları kapsam dışı.",
        strict=True
    )
    def test_sas_spss_not_detected(self):
        """
        SAS ve SPSS istatistik yazılımları iş ilanlarında sıkça geçer.
        Özellikle finans, sigorta ve araştırma sektörü ilanlarında yaygın.
        Seed dictionary'de tanımlı değil.
        """
        from extractor import extract_tech_stack
        result = extract_tech_stack("Senior data scientist with SAS and SPSS experience required")
        assert "sas" in result.get("tool", [])

    @pytest.mark.xfail(
        reason="RxJS ve NgRx seed dictionary'de yok. "
               "Angular ekosistemi sadece 'angular' ile temsil ediliyor, "
               "ekosistem kütüphaneleri eksik.",
        strict=True
    )
    def test_rxjs_ngrx_not_detected(self):
        """
        Angular ekosisteminde RxJS ve NgRx çok yaygın.
        Sistem 'angular' bulabilir ama ekosistem kütüphanelerini kaçırır.
        React ekosisteminde de Redux, MobX gibi state management araçları eksik.
        """
        from extractor import extract_tech_stack
        result = extract_tech_stack("Angular developer with RxJS and NgRx state management experience")
        assert "rxjs" in result.get("framework", [])

    @pytest.mark.xfail(
        reason="Objective-C seed dictionary'de yok. "
               "Swift var ama iOS geliştirmenin eski dili kapsam dışı.",
        strict=True
    )
    def test_objective_c_not_detected(self):
        """
        Objective-C legacy iOS ilanlarında hala geçiyor.
        Swift seed dictionary'de var ama Objective-C eksik.
        Bu, eski iOS codebase'i olan şirketlerin ilanlarını eksik analiz ediyor.
        """
        from extractor import extract_tech_stack
        result = extract_tech_stack("Swift and Objective-C iOS developer for legacy app maintenance")
        assert "objective_c" in result.get("language", [])

    @pytest.mark.xfail(
        reason="Istio service mesh seed dictionary'de yok. "
               "Kubernetes var ama etrafındaki ekosistem (Istio, Helm, ArgoCD) eksik.",
        strict=True
    )
    def test_istio_not_detected(self):
        """
        Kubernetes ekosistemi (Istio, Helm, ArgoCD, Prometheus, Grafana)
        seed dictionary'de yok. Kubernetes bulunabiliyor ama
        modern DevOps stack'inin büyük kısmı kapsam dışı kalıyor.
        """
        from extractor import extract_tech_stack
        result = extract_tech_stack("Kubernetes operator pattern and service mesh Istio experience required")
        assert "istio" in result.get("tool", [])

    @pytest.mark.xfail(
        reason="Excel VBA ve Power Query seed dictionary'de yok. "
               "Power BI var ama Microsoft Office ekosistemi tamamlanmamış.",
        strict=True
    )
    def test_excel_vba_not_detected(self):
        """
        Excel VBA ve Power Query iş ilanlarında, özellikle finans ve
        muhasebe sektöründe çok yaygın. Power BI seed dictionary'de var
        ama aynı Microsoft ekosistemindeki VBA ve Power Query eksik.
        Bu tutarsızlık dikkat çekici.
        """
        from extractor import extract_tech_stack
        result = extract_tech_stack("Excel VBA and Power Query automation specialist for finance team")
        assert "vba" in result.get("tool", [])


# ═══════════════════════════════════════════════════════════════════════
# BÖLÜM 3: SPELL CORRECTION SINIRLARI
# Hardcoded dictionary sadece öngörülen yazım hatalarını düzeltir.
# ═══════════════════════════════════════════════════════════════════════
class TestSpellCorrectionBoundaries:

    def test_novel_typo_corrected_by_fuzzy(self):
        """
        'Pyhton' SPELL_CORRECTIONS dict'inde yok ama rapidfuzz %85 threshold'u
        geçiyor ve doğru düzeltiyor. Bu sistemin beklenenden iyi çalıştığını gösterir.
        Fuzzy matching hardcoded dictionary'nin ötesinde kapsam sağlıyor.
        """
        from extractor import extract_tech_stack
        result = extract_tech_stack("Pyhton developer with 5 years experience")
        assert "python" in result.get("language", [])

    @pytest.mark.xfail(
        reason="'Dockr' yazım hatası SPELL_CORRECTIONS'da tanımlı değil. "
               "Docker için sadece 'docker' exact match çalışır.",
        strict=True
    )
    def test_docker_typo_not_corrected(self):
        """
        'Dockr' veya 'Dokcer' gibi yeni yazım hataları
        hardcoded dictionary'de yok ve fuzzy matching
        threshold'unu geçemeyebilir.
        """
        from extractor import extract_tech_stack
        result = extract_tech_stack("Dockr containerization experience required")
        assert "docker" in result.get("tool", [])


# ═══════════════════════════════════════════════════════════════════════
# BÖLÜM 4: KATEGORİ SINIFLANDIRMA SINIRLARI
# Rule-based kategori tespiti sadece title'a bakar, description'ı görmez.
# ═══════════════════════════════════════════════════════════════════════
class TestCategoryClassificationBoundaries:

    @pytest.mark.xfail(
        reason="extract_category sadece title'a bakar. "
               "Title belirsiz olduğunda description'daki güçlü sinyaller göz ardı edilir. "
               "Bu tasarım kararı — hız için doğruluktan ödün verilmiştir.",
        strict=True
    )
    def test_ambiguous_title_with_clear_description_category(self):
        """
        'Software Engineer' başlığı Backend olarak sınıflandırılır.
        Ama description'da 'machine learning, TensorFlow, PyTorch' geçiyorsa
        gerçekte ML/AI rolü olabilir. Sistem bunu anlayamaz.

        Tasarım kararı: Sadece title → hızlı ama kaba.
        Description'a bakılsa daha doğru olur ama performans maliyeti artar.
        """
        from extractor import extract_category
        # Title belirsiz — ama description ML/AI olduğunu gösteriyor
        # extract_category sadece title alıyor, description parametresi yok
        result = extract_category("Software Engineer - AI Team")
        assert result == "ML/AI"

    @pytest.mark.xfail(
        reason="'Data Entry Specialist' → sistem 'Other' döndürüyor. "
               "Ama bu Data kategorisine de girebilir — kural geniş tutulsa "
               "false positive artardı. Bu kasıtlı bir precision kararı.",
        strict=True
    )
    def test_data_entry_could_be_data_category(self):
        """
        'Data Entry Specialist' veri odaklı bir roldür.
        Ancak sistem 'data analyst', 'data engineer' gibi
        exact keyword eşleşmesi aradığı için 'Other' döner.
        Bu false negative — ama alternatif false positive'den daha az zararlı.
        """
        from extractor import extract_category
        result = extract_category("Data Entry Specialist")
        assert result == "Data"


# ═══════════════════════════════════════════════════════════════════════
# BÖLÜM 5: DOĞRU ÇALIŞAN SINIR DURUMLAR (xfail değil)
# Bunlar geçmesi beklenen ama hassas olan testler.
# ═══════════════════════════════════════════════════════════════════════
class TestCorrectBehaviorAtBoundaries:

    def test_go_detected_via_golang_alias(self):
        """
        'Go' standalone tespit edilemese de 'Golang' alias'ı çalışır.
        Bu trade-off'un kabul edilebilir kısmı — kullanıcılar genellikle
        'Golang' yazar, 'Go experience' daha az yaygındır iş ilanlarında.
        """
        from extractor import extract_tech_stack
        result = extract_tech_stack("Golang backend developer with microservices experience")
        assert "go" in result.get("language", [])

    def test_go_lang_alias_works(self):
        from extractor import extract_tech_stack
        result = extract_tech_stack("go lang experience required for this position")
        assert "go" in result.get("language", [])

    def test_non_tech_job_returns_empty_stack(self):
        """
        Tamamen non-tech iş ilanı boş tech stack döndürmeli.
        """
        from extractor import extract_tech_stack
        result = extract_tech_stack(
            "Registered nurse needed for ICU ward. Must have 3 years clinical experience. "
            "Patient care and medication administration required."
        )
        assert result == {}

    def test_cv_in_technical_context_detected(self):
        """
        BUG FIX: ontology.py'e 'computer_vision' underscore alias'ı eklendi.

        Eski sorun:
          1. preserve_technical_terms() → 'computer vision' → 'computer_vision'
          2. ALIAS_TO_CANONICAL'da sadece 'computer vision' (boşluklu) vardı
          3. Pattern 'computer vision' arıyordu ama metinde 'computer_vision' vardı
          4. Eşleşme yok → false negative

        Fix: aliases listesine 'computer_vision' eklendi → bug düzeltildi.
        """
        from extractor import extract_tech_stack
        result = extract_tech_stack("Computer vision engineer with OpenCV experience")
        assert "computer_vision" in result.get("concept", [])

    def test_go_not_extracted_from_common_phrases(self):
        """
        'go above and beyond', 'go-to solution' gibi ifadelerde
        Go dili tespit edilmemeli. Word boundary koruması çalışıyor.
        """
        from extractor import extract_tech_stack
        result = extract_tech_stack(
            "You must be willing to go above and beyond. "
            "This is our go-to solution for customer problems."
        )
        languages = result.get("language", [])
        assert "go" not in languages

    def test_known_typos_corrected(self):
        """
        SPELL_CORRECTIONS'daki bilinen yazım hataları düzeltilmeli.
        """
        from extractor import extract_tech_stack
        assert "kubernetes" in extract_tech_stack("kubernates cluster").get("tool", [])
        assert "python" in extract_tech_stack("pyyton developer").get("language", [])
        assert "javascript" in extract_tech_stack("javascrpit engineer").get("language", [])

    def test_salary_only_min_no_crash(self):
        """
        Sadece salary_min olan veri (salary_max=None) analytics'i çökertmemeli.
        """
        from unittest.mock import patch, MagicMock
        from analytics import compute_analytics
        with patch("analytics.psycopg2.connect") as mock_connect:
            mock_conn = MagicMock()
            mock_cur = MagicMock()
            mock_connect.return_value = mock_conn
            mock_conn.cursor.return_value = mock_cur
            mock_cur.fetchall.side_effect = [
                [],
                [(["python"], [], [], [], [], [], 60000.0, None, "YEARLY")],
                [],
            ]
            result = compute_analytics()
            assert result["skill_salaries"] >= 0

    def test_location_with_only_state_abbreviation(self):
        """
        'CA' gibi 2 karakterlik lokasyon city parse'da atlanmalı
        (kod: if len(city) < 2: continue — tam 2 karakter sınırda).
        """
        from unittest.mock import patch, MagicMock
        from analytics import compute_analytics
        with patch("analytics.psycopg2.connect") as mock_connect:
            mock_conn = MagicMock()
            mock_cur = MagicMock()
            mock_connect.return_value = mock_conn
            mock_conn.cursor.return_value = mock_cur
            mock_cur.fetchall.side_effect = [
                [],
                [],
                [("A, CA", ["python"], [], [], [], [], [])],  # city = "A" → 1 char, atlanmalı
            ]
            result = compute_analytics()
            assert result["location_skills"] == 0
