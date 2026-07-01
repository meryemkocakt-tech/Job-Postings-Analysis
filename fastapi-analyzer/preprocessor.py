"""
preprocessor.py
===============
Text temizleme, spell correction, dil tespiti.
"""

import re
import nltk
from langdetect import detect as langdetect_detect
from rapidfuzz import fuzz, process as fuzz_process

nltk.download("stopwords", quiet=True)
nltk.download("wordnet", quiet=True)
nltk.download("punkt", quiet=True)
nltk.download("omw-1.4", quiet=True)

from nltk.corpus import stopwords
from nltk.stem import WordNetLemmatizer
 
from config import TECHNICAL_TERMS, SPELL_CORRECTIONS
from ontology import get_tech_corpus

# ── Stopwords / Lemmatizer ───────────────────────────────────────────────────
STOP_WORDS_EN = set(stopwords.words("english"))
STOP_WORDS_TR = set(stopwords.words("turkish"))
_lemmatizer = WordNetLemmatizer()

# ── Spell cache ──────────────────────────────────────────────────────────────
_spell_cache: dict = {}


def preserve_technical_terms(text: str) -> str:
    """Multi-word teknik terimleri underscore'lu token'a dönüştür."""
    for original, protected in sorted(TECHNICAL_TERMS.items(), key=lambda kv: -len(kv[0])):
        pattern = r"\b" + re.escape(original) + r"\b"
        text = re.sub(pattern, protected, text, flags=re.IGNORECASE)
    return text


def correct_spelling(text: str) -> str:
    """Hardcoded yazım hatalarını düzelt."""
    for wrong, correct in SPELL_CORRECTIONS.items():
        text = re.sub(r"\b" + wrong + r"\b", correct, text, flags=re.IGNORECASE)
    return text


def correct_token_fuzzy(token: str) -> str:
    """Tek token için cache'li fuzzy spell correction."""
    if "_" in token or len(token) <= 2:
        return token
    lower = token.lower()
    if lower in _spell_cache:
        return _spell_cache[lower]
    corpus = get_tech_corpus()
    if corpus:
        result = fuzz_process.extractOne(lower, corpus, scorer=fuzz.ratio, score_cutoff=75)
        if result:
            correction = result[0]
            _spell_cache[lower] = correction
            return correction
    _spell_cache[lower] = lower
    return lower


def detect_language(text: str) -> str:
    """Dil tespiti. Hata durumunda 'english' döner."""
    try:
        if not text or len(text) < 20:
            return "english"
        lang = langdetect_detect(text[:500])
        return "turkish" if lang == "tr" else "english"
    except Exception:
        return "english"


def clean_description(text: str, max_chars: int = 1500) -> str:
    """HTML tag temizliği + whitespace normalize + kırpma."""
    if not text:
        return ""
    text = re.sub(r"<[^>]+>", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text[:max_chars]


def lemmatize_token(token: str, language: str = "english") -> str:
    """Token lemmatization (sadece İngilizce)."""
    if language == "english" and "_" not in token:
        return _lemmatizer.lemmatize(token)
    return token
