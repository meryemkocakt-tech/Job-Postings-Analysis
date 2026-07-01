"""
db_helpers.py
=============
DB insert/update yardımcı fonksiyonları.
Startup'ta dynamic terms yükleme.
"""

import psycopg2
from config import DB_CONFIG
from ontology import (
    ALIAS_TO_CANONICAL, CANONICAL_TO_CATEGORY,
    _DYNAMIC_TECH_CORPUS, _rebuild_patterns
)
from groq_classifier import _NON_TECH_CACHE


def load_dynamic_terms():
    """
    Server başlarken DB'deki dynamic_tech_terms ve non_tech_terms'i
    runtime cache'e yükler.
    """
    try:
        conn = psycopg2.connect(**DB_CONFIG)
        cur = conn.cursor()

        cur.execute("SELECT term, canonical, category FROM dynamic_tech_terms")
        rows = cur.fetchall()
        for term, canonical, category in rows:
            lower = term.lower()
            canon = canonical or lower.replace(" ", "_")
            ALIAS_TO_CANONICAL[lower] = canon
            if canon not in CANONICAL_TO_CATEGORY:
                CANONICAL_TO_CATEGORY[canon] = category or "tool"
            _DYNAMIC_TECH_CORPUS.add(lower)

        if rows:
            _rebuild_patterns()
            print(f"[startup] Loaded {len(rows)} dynamic tech terms")

        cur.execute("SELECT term FROM non_tech_terms")
        non_rows = cur.fetchall()
        for (term,) in non_rows:
            _NON_TECH_CACHE.add(term.lower())

        if non_rows:
            print(f"[startup] Loaded {len(non_rows)} non-tech terms")

        cur.close()
        conn.close()

    except Exception as e:
        print(f"[startup] Could not load dynamic terms: {e}")


def _save_dynamic_term(cur, term: str, category: str = "tool"):
    """Groq'un 'tech' dediği terimi DB'ye ve runtime'a ekle."""
    canonical = term.lower().replace(" ", "_").replace("-", "_")
    cur.execute(
        """
        INSERT INTO dynamic_tech_terms (term, canonical, category, occurrence_count)
        VALUES (%s, %s, %s, 1)
        ON CONFLICT (term) DO UPDATE SET
            occurrence_count = dynamic_tech_terms.occurrence_count + 1
        """,
        (term, canonical, category),
    )
    ALIAS_TO_CANONICAL[term.lower()] = canonical
    CANONICAL_TO_CATEGORY[canonical] = category
    _DYNAMIC_TECH_CORPUS.add(term.lower())


def _save_non_tech_term(cur, term: str):
    """Groq'un 'tech değil' dediği terimi DB'ye ve cache'e ekle."""
    cur.execute(
        """
        INSERT INTO non_tech_terms (term)
        VALUES (%s)
        ON CONFLICT (term) DO NOTHING
        """,
        (term,),
    )
    _NON_TECH_CACHE.add(term.lower())


def _insert_batch(cur, batch: list) -> int:
    """500'lük batch insert. Duplicate'leri atlar."""
    count = 0
    for row in batch:
        try:
            cur.execute(
                """
                INSERT INTO job_postings (
                    title, company_name, location, description,
                    salary_min, salary_max, pay_period, work_from_home,
                    schedule_type, experience_level, seniority, tech_stack,
                    tech_languages, tech_frameworks, tech_tools, tech_cloud,
                    tech_databases, tech_concepts, job_category, is_remote,
                    posted_at, role_query, source, apply_link
                ) VALUES (
                    %s, %s, %s, %s, %s, %s, %s, %s,
                    %s, %s, %s, %s, %s, %s, %s, %s,
                    %s, %s, %s, %s, %s, %s, %s, %s
                )
                ON CONFLICT (title, company_name, location) DO NOTHING
                """,
                row,
            )
            count += 1
        except Exception:
            continue
    return count
