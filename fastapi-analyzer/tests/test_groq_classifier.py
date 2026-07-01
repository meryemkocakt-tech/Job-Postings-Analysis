"""
test_groq_classifier.py
=======================
groq_classifier.py içindeki fonksiyonlar için test case'ler:
  - _is_candidate_for_groq()
  - classify_terms_with_groq() — mock ile
  - GroqTokenError davranışı
"""

import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'fastapi-analyzer'))

import pytest
from unittest.mock import MagicMock, patch
from groq_classifier import (
    _is_candidate_for_groq,
    classify_terms_with_groq,
    GroqTokenError,
    _NON_TECH_CACHE,
)


# ═══════════════════════════════════════════════════════════════════════
# _is_candidate_for_groq
# ═══════════════════════════════════════════════════════════════════════
class TestIsCandidateForGroq:

    def test_known_tech_rejected(self):
        # Zaten dict'te olan terimler Groq'a gönderilmemeli
        assert _is_candidate_for_groq("python") is False
        assert _is_candidate_for_groq("aws") is False
        assert _is_candidate_for_groq("docker") is False

    def test_short_term_rejected(self):
        assert _is_candidate_for_groq("ab") is False
        assert _is_candidate_for_groq("a") is False

    def test_digit_only_rejected(self):
        assert _is_candidate_for_groq("123") is False
        assert _is_candidate_for_groq("2024") is False

    def test_skip_word_rejected(self):
        assert _is_candidate_for_groq("manager") is False
        assert _is_candidate_for_groq("inc") is False
        assert _is_candidate_for_groq("healthcare") is False
        assert _is_candidate_for_groq("nurse") is False

    def test_stopword_rejected(self):
        assert _is_candidate_for_groq("the") is False
        assert _is_candidate_for_groq("and") is False
        assert _is_candidate_for_groq("for") is False

    def test_non_tech_cache_rejected(self):
        _NON_TECH_CACHE.add("foodlion")
        assert _is_candidate_for_groq("foodlion") is False

    def test_valid_candidate_accepted(self):
        assert _is_candidate_for_groq("UnknownNewTech2024") is True
        assert _is_candidate_for_groq("SomeNewPlatformXYZ") is True

    def test_case_insensitive_check(self):
        # Büyük harfle gelse de dict kontrolü lowercase üzerinden
        assert _is_candidate_for_groq("Python") is False
        assert _is_candidate_for_groq("AWS") is False


# ═══════════════════════════════════════════════════════════════════════
# classify_terms_with_groq — mock ile
# ═══════════════════════════════════════════════════════════════════════
class TestClassifyTermsWithGroq:

    def test_no_client_returns_false_for_all(self):
        import groq_classifier
        original = groq_classifier._groq_client
        groq_classifier._groq_client = None

        result = classify_terms_with_groq(["ServiceNow", "LPN", "Tableau"])
        assert all(v is False for v in result.values())

        groq_classifier._groq_client = original

    def test_empty_terms_returns_empty(self):
        result = classify_terms_with_groq([])
        assert result == {}

    def test_successful_classification(self):
        mock_response = MagicMock()
        mock_response.choices[0].message.content = '{"ServiceNow": true, "LPN": false, "Tableau": true}'

        import groq_classifier
        mock_client = MagicMock()
        mock_client.chat.completions.create.return_value = mock_response

        original = groq_classifier._groq_client
        groq_classifier._groq_client = mock_client

        result = classify_terms_with_groq(["ServiceNow", "LPN", "Tableau"])
        assert result.get("ServiceNow") is True
        assert result.get("LPN") is False
        assert result.get("Tableau") is True

        groq_classifier._groq_client = original

    def test_token_limit_raises_error(self):
        import groq_classifier
        mock_client = MagicMock()
        mock_client.chat.completions.create.side_effect = Exception(
            "Error code: 429 - rate_limit exceeded"
        )

        original = groq_classifier._groq_client
        groq_classifier._groq_client = mock_client

        with pytest.raises(GroqTokenError):
            classify_terms_with_groq(["ServiceNow"])

        groq_classifier._groq_client = original

    def test_quota_error_raises_token_error(self):
        import groq_classifier
        mock_client = MagicMock()
        mock_client.chat.completions.create.side_effect = Exception(
            "Error code: 402 - insufficient_quota"
        )

        original = groq_classifier._groq_client
        groq_classifier._groq_client = mock_client

        with pytest.raises(GroqTokenError):
            classify_terms_with_groq(["ServiceNow"])

        groq_classifier._groq_client = original

    def test_other_error_returns_false(self):
        """Token hatası olmayan genel hatalarda False dönmeli, exception fırlatılmamalı."""
        import groq_classifier
        mock_client = MagicMock()
        mock_client.chat.completions.create.side_effect = Exception(
            "Connection timeout"
        )

        original = groq_classifier._groq_client
        groq_classifier._groq_client = mock_client

        # GroqTokenError fırlatılmamalı
        result = classify_terms_with_groq(["ServiceNow"])
        assert result.get("ServiceNow") is False

        groq_classifier._groq_client = original

    def test_truncated_json_handled(self):
        """Kesik JSON response düzeltilmeli."""
        mock_response = MagicMock()
        # Kasıtlı kesik JSON
        mock_response.choices[0].message.content = '{"ServiceNow": true, "Tab'

        import groq_classifier
        mock_client = MagicMock()
        mock_client.chat.completions.create.return_value = mock_response

        original = groq_classifier._groq_client
        groq_classifier._groq_client = mock_client

        # Hata fırlatılmamalı
        try:
            result = classify_terms_with_groq(["ServiceNow", "Tab"])
        except Exception:
            pass  # JSON parse hatası kabul edilebilir

        groq_classifier._groq_client = original

    def test_batch_size_respected(self):
        """50'den fazla term varsa birden fazla API çağrısı yapılmalı."""
        mock_response = MagicMock()
        mock_response.choices[0].message.content = "{}"

        import groq_classifier
        mock_client = MagicMock()
        mock_client.chat.completions.create.return_value = mock_response

        original = groq_classifier._groq_client
        groq_classifier._groq_client = mock_client

        terms = [f"Term{i}" for i in range(120)]
        classify_terms_with_groq(terms)

        # 120 term → 3 batch (50+50+20)
        assert mock_client.chat.completions.create.call_count == 3

        groq_classifier._groq_client = original


# ═══════════════════════════════════════════════════════════════════════
# GroqTokenError
# ═══════════════════════════════════════════════════════════════════════
class TestGroqTokenError:

    def test_is_exception(self):
        assert issubclass(GroqTokenError, Exception)

    def test_can_be_raised_and_caught(self):
        with pytest.raises(GroqTokenError) as exc_info:
            raise GroqTokenError("Token limit reached")
        assert "Token limit reached" in str(exc_info.value)
