"""
extractor.py
============
Tech stack extraction, job category, seniority, remote tespiti.
"""
import ontology
from ontology import CANONICAL_TO_CATEGORY
from config import CATEGORY_RULES, SENIORITY_RULES
from preprocessor import preserve_technical_terms, correct_spelling


def extract_tech_stack(text: str, use_groq: bool = False) -> dict:
    """
    1. Technical term koruma
    2. Spell correction
    3. Dict + Fuzzy regex matching
    4. (Opsiyonel) Groq fallback

    Returns: {category: [canonical, ...], ...}
    """
    from groq_classifier import classify_terms_with_groq, _is_candidate_for_groq, _groq_client
    from db_helpers import _save_dynamic_term, _save_non_tech_term
    from config import DB_CONFIG
    import psycopg2
    import spacy

    text = preserve_technical_terms(text)
    text = correct_spelling(text)
    text_lower = text.lower()

    found = {}
    occupied = []

    for alias, pattern in ontology.COMPILED_PATTERNS:
        for m in pattern.finditer(text_lower):
            s, e = m.start(), m.end()
            if any(not (e <= os or s >= oe) for os, oe in occupied):
                continue
            occupied.append((s, e))
            canonical = ontology.ALIAS_TO_CANONICAL.get(alias)
            if canonical:
                found[canonical] = CANONICAL_TO_CATEGORY.get(canonical, "other")

    if use_groq and _groq_client:
        try:
            nlp_spacy = spacy.load("en_core_web_sm")
            doc = nlp_spacy(text[:500])
            candidates = []
            for ent in doc.ents:
                if ent.label_ in {"PRODUCT", "ORG"}:
                    candidate = ent.text.strip()
                    if _is_candidate_for_groq(candidate) and candidate.lower() not in found:
                        candidates.append(candidate)

            if candidates:
                conn = psycopg2.connect(**DB_CONFIG)
                cur = conn.cursor()
                classifications = classify_terms_with_groq(candidates)
                for term, is_tech in classifications.items():
                    if is_tech:
                        _save_dynamic_term(cur, term)
                        canonical = term.lower().replace(" ", "_")
                        found[canonical] = "tool"
                    else:
                        _save_non_tech_term(cur, term)
                conn.commit()
                cur.close()
                conn.close()
                _rebuild_patterns()
        except Exception as e:
            print(f"[groq fallback] Error: {e}")

    by_category: dict = {}
    for canonical, category in found.items():
        by_category.setdefault(category, []).append(canonical)

    return by_category


def extract_category(title: str) -> str:
    """Title'dan job category çıkar."""
    title = preserve_technical_terms(title.lower())
    for keywords, category in CATEGORY_RULES:
        if any(kw in title for kw in keywords):
            return category
    return "Other"


def extract_seniority(title: str) -> str:
    """Title'dan seniority seviyesi çıkar."""
    title_lower = title.lower()
    for keywords, seniority in SENIORITY_RULES:
        if any(kw in title_lower for kw in keywords):
            return seniority
    return "Mid"


def extract_is_remote(work_from_home: bool, location: str) -> bool:
    """Remote çalışma tespiti."""
    if work_from_home:
        return True
    if location and "remote" in location.lower():
        return True
    return False
