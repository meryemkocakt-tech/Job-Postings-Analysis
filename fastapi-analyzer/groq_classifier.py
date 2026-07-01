"""
groq_classifier.py
==================
Groq API ile tech term sınıflandırma.
Pre-filter ile token israfı önlenir.
"""

import os
import re
import json
from groq import Groq

from config import SKIP_WORDS
from ontology import ALIAS_TO_CANONICAL

# ── Groq client ──────────────────────────────────────────────────────────────
GROQ_API_KEY = os.environ.get("GROQ_API_KEY", "")
_groq_client = Groq(api_key=GROQ_API_KEY) if GROQ_API_KEY else None

# ── Non-tech cache (DB'den yüklenir, session boyunca büyür) ──────────────────
_NON_TECH_CACHE: set = set()


class GroqTokenError(Exception):
    """Groq token/rate limit aşıldığında fırlatılır."""
    pass


def _is_candidate_for_groq(term: str) -> bool:
    """
    True → Groq'a gönder
    False → atla (token israfı önle)
    """
    from nltk.corpus import stopwords
    lower = term.lower()

    if lower in ALIAS_TO_CANONICAL:
        return False
    if lower in _NON_TECH_CACHE:
        return False
    if len(lower) < 3:
        return False
    if lower.isdigit():
        return False
    if lower in SKIP_WORDS:
        return False
    try:
        if lower in stopwords.words("english"):
            return False
    except Exception:
        pass
    return True


def classify_terms_with_groq(terms: list) -> dict:
    """
    50'lik batch'ler halinde Groq'a sorar.
    Token limit aşılırsa GroqTokenError fırlatır — non_tech_terms'e yanlış yazılmaz.

    Returns: {term: True/False}
    """
    if not _groq_client or not terms:
        return {t: False for t in terms}

    results = {}
    batch_size = 50

    for i in range(0, len(terms), batch_size):
        batch = terms[i:i + batch_size]

        prompt = (
            "You are a tech term classifier. Identify which terms are software technologies, "
            "programming languages, frameworks, tools, cloud platforms, or databases.\n\n"
            "Terms:\n"
            + "\n".join(f"- {t}" for t in batch)
            + "\n\nRespond ONLY with a JSON object. Example:\n"
            '{"ServiceNow": true, "SAP": true, "LPN": false, "Food Lion": false}\n\n'
            "Rules:\n"
            "- true = software technology, programming language, framework, tool, cloud platform, database, dev tool\n"
            "- false = company name, job title, medical term, general English word, person name, location\n"
            "- Respond with ONLY the JSON, no explanation, no markdown"
        )

        try:
            response = _groq_client.chat.completions.create(
                model="llama-3.3-70b-versatile",
                messages=[{"role": "user", "content": prompt}],
                temperature=0,
                max_tokens=2000,
            )
            raw = response.choices[0].message.content.strip()
            raw = re.sub(r"```json|```", "", raw).strip()

            # Kesik JSON'u düzelt
            if not raw.endswith("}"):
                last_comma = raw.rfind(",")
                if last_comma > 0:
                    raw = raw[:last_comma] + "}"

            parsed = json.loads(raw)
            for term, is_tech in parsed.items():
                results[term] = bool(is_tech)

        except Exception as e:
            error_str = str(e)
            # Token/quota hatası → dur, non_tech'e yazma
            if any(code in error_str for code in ["429", "402", "rate_limit", "quota", "insufficient_quota"]):
                print(f"[groq] TOKEN/RATE LIMIT: {error_str}")
                raise GroqTokenError(f"Groq token limit reached: {error_str}")
            # Diğer hatalar → bu batch'i atla
            print(f"[groq] Error: {error_str}")
            for t in batch:
                results[t] = False

    return results
