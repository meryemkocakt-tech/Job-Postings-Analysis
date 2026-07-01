"""
test_preprocessor.py
====================
preprocessor.py içindeki fonksiyonlar için test case'ler:
  - preserve_technical_terms()
  - correct_spelling()
  - detect_language()
  - clean_description()
  - correct_token_fuzzy()
"""

import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'fastapi-analyzer'))

import pytest
from preprocessor import (
    preserve_technical_terms,
    correct_spelling,
    detect_language,
    clean_description,
    correct_token_fuzzy,
)


# ═══════════════════════════════════════════════════════════════════════
# preserve_technical_terms
# ═══════════════════════════════════════════════════════════════════════
class TestPreserveTechnicalTerms:

    def test_machine_learning_protected(self):
        result = preserve_technical_terms("experience with machine learning required")
        assert "machine_learning" in result
        assert "machine learning" not in result

    def test_deep_learning_protected(self):
        result = preserve_technical_terms("deep learning frameworks like PyTorch")
        assert "deep_learning" in result

    def test_node_js_protected(self):
        result = preserve_technical_terms("We use Node.js for backend")
        assert "nodejs" in result.lower()

    def test_rest_api_protected(self):
        result = preserve_technical_terms("Build REST API endpoints")
        assert "rest_api" in result.lower()

    def test_full_stack_protected(self):
        result = preserve_technical_terms("Looking for a full stack developer")
        assert "fullstack" in result.lower()

    def test_google_cloud_protected(self):
        result = preserve_technical_terms("Deploy on Google Cloud platform")
        assert "google_cloud" in result.lower()

    def test_natural_language_processing_protected(self):
        result = preserve_technical_terms("natural language processing experience")
        assert "nlp" in result.lower()

    def test_longer_phrase_takes_priority(self):
        # "apache spark" → "apache_spark" olmalı, sadece "spark" değil
        result = preserve_technical_terms("experience with apache spark")
        assert "apache_spark" in result.lower()

    def test_case_insensitive(self):
        result = preserve_technical_terms("MACHINE LEARNING engineer")
        assert "machine_learning" in result.lower()

    def test_no_change_for_unknown(self):
        text = "experience with blockchain"
        result = preserve_technical_terms(text)
        assert result == text

    def test_multiple_terms_in_same_text(self):
        result = preserve_technical_terms("machine learning and deep learning with REST API")
        assert "machine_learning" in result
        assert "deep_learning" in result
        assert "rest_api" in result.lower()


# ═══════════════════════════════════════════════════════════════════════
# correct_spelling
# ═══════════════════════════════════════════════════════════════════════
class TestCorrectSpelling:

    def test_kubernates_corrected(self):
        result = correct_spelling("experience with kubernates")
        assert "kubernetes" in result.lower()
        assert "kubernates" not in result.lower()

    def test_kubernets_corrected(self):
        result = correct_spelling("kubernets orchestration")
        assert "kubernetes" in result.lower()

    def test_pyyton_corrected(self):
        result = correct_spelling("pyyton developer")
        assert "python" in result.lower()

    def test_pytohn_corrected(self):
        result = correct_spelling("pytohn experience")
        assert "python" in result.lower()

    def test_javascrpit_corrected(self):
        result = correct_spelling("javascrpit developer")
        assert "javascript" in result.lower()

    def test_intergration_corrected(self):
        result = correct_spelling("intergration testing")
        assert "integration" in result.lower()

    def test_no_false_positive(self):
        # "python" doğru yazılmış, değişmemeli
        result = correct_spelling("python developer")
        assert result == "python developer"

    def test_case_insensitive_correction(self):
        result = correct_spelling("KUBERNATES cluster")
        assert "kubernetes" in result.lower()


# ═══════════════════════════════════════════════════════════════════════
# detect_language
# ═══════════════════════════════════════════════════════════════════════
class TestDetectLanguage:

    def test_english_detected(self):
        text = "We are looking for a senior software engineer with Python experience"
        assert detect_language(text) == "english"

    def test_turkish_detected(self):
        text = "Yazılım mühendisi arıyoruz, Python ve Django deneyimi gereklidir"
        assert detect_language(text) == "turkish"

    def test_short_text_defaults_to_english(self):
        assert detect_language("Hi") == "english"
        assert detect_language("") == "english"
        assert detect_language(None) == "english"

    def test_english_tech_jargon(self):
        text = "Senior DevOps Engineer with Kubernetes, Docker and AWS experience required"
        assert detect_language(text) == "english"

    def test_turkish_tech_jargon(self):
        text = "Kıdemli yazılım geliştirici, Python ve React bilgisi olan"
        assert detect_language(text) == "turkish"

    def test_error_defaults_to_english(self):
        # Çok kısa veya garip text → hata vermemeli, english dönmeli
        assert detect_language("123") == "english"


# ═══════════════════════════════════════════════════════════════════════
# clean_description
# ═══════════════════════════════════════════════════════════════════════
class TestCleanDescription:

    def test_html_tags_removed(self):
        result = clean_description("<p>Python developer</p>")
        assert "<p>" not in result
        assert "</p>" not in result
        assert "Python developer" in result

    def test_br_tags_removed(self):
        result = clean_description("Python<br>developer<br/>needed")
        assert "<br>" not in result
        assert "Python" in result
        assert "developer" in result

    def test_multiple_spaces_normalized(self):
        result = clean_description("Python   developer    needed")
        assert "  " not in result

    def test_max_chars_respected(self):
        long_text = "Python " * 500
        result = clean_description(long_text, max_chars=100)
        assert len(result) <= 100

    def test_default_max_chars(self):
        long_text = "a" * 2000
        result = clean_description(long_text)
        assert len(result) <= 1500

    def test_complex_html(self):
        html = "<div class='job'><h2>Python Developer</h2><ul><li>AWS</li><li>Docker</li></ul></div>"
        result = clean_description(html)
        assert "<" not in result
        assert "Python Developer" in result
        assert "AWS" in result
        assert "Docker" in result

    def test_empty_string(self):
        assert clean_description("") == ""

    def test_whitespace_stripped(self):
        result = clean_description("  Python developer  ")
        assert result == "Python developer"


# ═══════════════════════════════════════════════════════════════════════
# correct_token_fuzzy
# ═══════════════════════════════════════════════════════════════════════
class TestCorrectTokenFuzzy:

    def test_short_token_unchanged(self):
        # 2 karakter veya altı değişmemeli
        assert correct_token_fuzzy("py") == "py"
        assert correct_token_fuzzy("go") == "go"

    def test_protected_token_unchanged(self):
        # Underscore içerenleri değiştirme
        assert correct_token_fuzzy("machine_learning") == "machine_learning"
        assert correct_token_fuzzy("deep_learning") == "deep_learning"

    def test_cache_works(self):
        # Aynı token iki kez çağrılınca aynı sonuç
        result1 = correct_token_fuzzy("python")
        result2 = correct_token_fuzzy("python")
        assert result1 == result2
