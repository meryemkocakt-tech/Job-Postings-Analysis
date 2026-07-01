"""
job_analyzer.py
===============
Ana FastAPI uygulaması — sadece endpoint tanımları.
İş mantığı ilgili modüllerde:
  config.py         → sabitler
  ontology.py       → tech term dict + pattern builder
  preprocessor.py   → text temizleme
  extractor.py      → tech stack / category / seniority extraction
  groq_classifier.py→ Groq API sınıflandırma
  db_helpers.py     → DB insert/update yardımcıları
  analytics.py      → analitik tablo hesaplama
"""

import re
import csv
import psycopg2
import pandas as pd
import spacy
from pathlib import Path
from fastapi import FastAPI, UploadFile, File
from pydantic import BaseModel
from typing import Optional, List
from fastapi import UploadFile, File
from config import DB_CONFIG
from ontology import ALIAS_TO_CANONICAL, _rebuild_patterns
from preprocessor import clean_description
from extractor import extract_tech_stack, extract_category, extract_seniority, extract_is_remote
from groq_classifier import (
    _groq_client, _NON_TECH_CACHE,
    classify_terms_with_groq, _is_candidate_for_groq, GroqTokenError,
)
from db_helpers import (
    load_dynamic_terms, _insert_batch,
    _save_dynamic_term, _save_non_tech_term,
)
from analytics import compute_analytics as _compute_analytics

app = FastAPI(title="Job Analyzer API")
nlp_spacy = spacy.load("en_core_web_sm")


# ── Startup ──────────────────────────────────────────────────────────────────
@app.on_event("startup")
def startup_event():
    load_dynamic_terms()


# ── Request / Response modelleri ─────────────────────────────────────────────
class JobInput(BaseModel):
    title: str
    description: Optional[str] = ""
    location: Optional[str] = ""
    work_from_home: Optional[bool] = False
    use_groq: Optional[bool] = False


class JobOutput(BaseModel):
    tech_stack: dict
    job_category: str
    seniority: str
    is_remote: bool


class JobBatchInput(BaseModel):
    jobs: List[JobInput]


class JobBatchOutput(BaseModel):
    results: List[JobOutput]


# ── Endpoints ────────────────────────────────────────────────────────────────
@app.get("/health")
def health():
    from ontology import _DYNAMIC_TECH_CORPUS
    return {
        "status": "ok",
        "seed_terms":    len(ALIAS_TO_CANONICAL),
        "dynamic_terms": len(_DYNAMIC_TECH_CORPUS),
        "non_tech_cache": len(_NON_TECH_CACHE),
        "groq_enabled":  _groq_client is not None,
    }


@app.post("/analyze", response_model=JobOutput)
def analyze(job: JobInput):
    combined = f"{job.title} {clean_description(job.description or '')}"
    tech_stack = extract_tech_stack(combined, use_groq=job.use_groq or False)
    return JobOutput(
        tech_stack=tech_stack,
        job_category=extract_category(job.title),
        seniority=extract_seniority(job.title),
        is_remote=extract_is_remote(job.work_from_home or False, job.location or ""),
    )


@app.post("/analyze-batch", response_model=JobBatchOutput)
def analyze_batch(batch: JobBatchInput):
    results = []
    for job in batch.jobs:
        combined = f"{job.title} {clean_description(job.description or '')}"
        results.append(JobOutput(
            tech_stack=extract_tech_stack(combined, use_groq=False),
            job_category=extract_category(job.title),
            seniority=extract_seniority(job.title),
            is_remote=extract_is_remote(job.work_from_home or False, job.location or ""),
        ))
    return JobBatchOutput(results=results)


@app.post("/add-tech-terms")
def add_terms_endpoint(payload: dict):
    terms = payload.get("terms", [])
    category = payload.get("category", "tool")
    try:
        conn = psycopg2.connect(**DB_CONFIG)
        cur = conn.cursor()
        for term in terms:
            _save_dynamic_term(cur, term, category)
        conn.commit()
        cur.close()
        conn.close()
        _rebuild_patterns()
    except Exception as e:
        return {"error": str(e)}
    return {"added": len(terms), "corpus_size": len(ALIAS_TO_CANONICAL)}


@app.post("/process-csv")
def process_csv(payload: dict):
    file_path = payload.get("file_path", "/data/files/unified_jobs.csv")
    use_groq  = payload.get("use_groq", False)

    if not Path(file_path).exists():
        return {"error": f"File not found: {file_path}"}

    conn = psycopg2.connect(**DB_CONFIG)
    cur  = conn.cursor()

    inserted = skipped = errors = 0

    with open(file_path, "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        batch: list = []

        for row in reader:
            try:
                title = str(row.get("title", "") or "").strip()
                if not title:
                    skipped += 1
                    continue

                description = str(row.get("description", "") or "")
                description = re.sub(r"<[^>]+>", " ", description)
                description = re.sub(r"\s+", " ", description).strip()[:1500]

                posted_at = None
                raw_date  = row.get("posted_at", "")
                if raw_date:
                    try:
                        ts = float(raw_date)
                        posted_at = (
                            pd.Timestamp(ts, unit="ms").strftime("%Y-%m-%d")
                            if ts > 1_000_000_000_000
                            else str(raw_date)[:10]
                        )
                    except Exception:
                        posted_at = str(raw_date)[:10]

                wfh_raw = row.get("work_from_home", "")
                wfh     = wfh_raw in [True, "true", "True", "1", 1]

                sal_min = sal_max = None
                try:
                    sal_min = float(row["salary_min"]) if row.get("salary_min") else None
                    sal_max = float(row["salary_max"]) if row.get("salary_max") else None
                except Exception:
                    pass

                combined         = f"{title} {description}"
                tech_by_category = extract_tech_stack(combined, use_groq=use_groq)
                job_category     = extract_category(title)
                seniority        = extract_seniority(title)
                is_remote        = extract_is_remote(wfh, row.get("location", "") or "")
                all_techs        = [s for skills in tech_by_category.values() for s in skills]

                batch.append((
                    title,
                    str(row.get("company_name", "") or "").strip() or None,
                    str(row.get("location", "") or "").strip() or None,
                    description or None,
                    sal_min, sal_max,
                    row.get("pay_period") or None,
                    wfh,
                    row.get("schedule_type") or None,
                    row.get("experience_level") or None,
                    seniority,
                    all_techs or None,
                    tech_by_category.get("language") or None,
                    tech_by_category.get("framework") or None,
                    tech_by_category.get("tool") or None,
                    tech_by_category.get("cloud") or None,
                    tech_by_category.get("database") or None,
                    tech_by_category.get("concept") or None,
                    job_category,
                    is_remote,
                    posted_at,
                    row.get("role_query") or None,
                    row.get("source") or None,
                    row.get("apply_link") or None,
                ))

                if len(batch) >= 500:
                    inserted += _insert_batch(cur, batch)
                    conn.commit()
                    batch = []

            except Exception:
                errors += 1
                continue

        if batch:
            inserted += _insert_batch(cur, batch)
            conn.commit()

    cur.close()
    conn.close()
    return {"inserted": inserted, "skipped": skipped, "errors": errors}




@app.post("/analyze-unknown-terms")
def analyze_unknown_terms(limit: int = 10000):
    """
    DB'deki ilanlardan NER ile potansiyel tech adayları bul,
    pre-filter'dan geçir, Groq ile sınıflandır,
    dynamic_tech_terms / non_tech_terms tablolarına yaz.
    """
    conn = psycopg2.connect(**DB_CONFIG)
    cur  = conn.cursor()

    cur.execute(
        "SELECT title, description FROM job_postings "
        "WHERE description IS NOT NULL LIMIT %s",
        (limit,),
    )
    rows   = cur.fetchall()
    texts  = [f"{r[0]} {(r[1] or '')[:300]}" for r in rows]
    titles = [r[0] for r in rows]

    candidate_counts: dict = {}
    for i, doc in enumerate(nlp_spacy.pipe(texts, batch_size=500)):
        for ent in doc.ents:
            if ent.label_ not in {"PRODUCT", "ORG"}:
                continue
            candidate = ent.text.strip()
            if _is_candidate_for_groq(candidate):
                if candidate not in candidate_counts:
                    candidate_counts[candidate] = {"count": 0, "title": titles[i]}
                candidate_counts[candidate]["count"] += 1

    to_classify = [t for t, d in candidate_counts.items() if d["count"] >= 3]
    print(f"[analyze-unknown-terms] {len(to_classify)} candidates for Groq")

    new_tech: list     = []
    new_non_tech: list = []

    if to_classify and _groq_client:
        try:
            classifications = classify_terms_with_groq(to_classify)
            for term, is_tech in classifications.items():
                if is_tech:
                    _save_dynamic_term(cur, term)
                    new_tech.append({
                        "term":  term,
                        "count": candidate_counts.get(term, {}).get("count", 0),
                    })
                else:
                    _save_non_tech_term(cur, term)
                    new_non_tech.append(term)
            conn.commit()
            _rebuild_patterns()

        except GroqTokenError as e:
            cur.close()
            conn.close()
            return {
                "error":   "GROQ_TOKEN_LIMIT",
                "message": "Groq token limit reached. Process stopped. No data written to non_tech_terms.",
                "processed":        len(rows),
                "candidates_found": len(candidate_counts),
                "sent_to_groq":     len(to_classify),
                "new_tech_terms":   new_tech,
            }

    cur.close()
    conn.close()

    return {
        "processed":        len(rows),
        "candidates_found": len(candidate_counts),
        "sent_to_groq":     len(to_classify),
        "new_tech_terms":   new_tech,
        "new_non_tech_count": len(new_non_tech),
    }


@app.get("/dynamic-terms")
def get_dynamic_terms():
    """DB'deki dinamik olarak öğrenilen tech terimleri listele."""
    conn = psycopg2.connect(**DB_CONFIG)
    cur  = conn.cursor()
    cur.execute(
        "SELECT term, canonical, category, occurrence_count, first_seen "
        "FROM dynamic_tech_terms ORDER BY occurrence_count DESC"
    )
    rows = cur.fetchall()
    cur.close()
    conn.close()
    return {
        "count": len(rows),
        "terms": [
            {"term": r[0], "canonical": r[1], "category": r[2],
             "count": r[3], "first_seen": str(r[4])}
            for r in rows
        ],
    }


@app.get("/unknown-terms")
def get_unknown_terms(min_count: int = 10, limit: int = 50):
    conn = psycopg2.connect(**DB_CONFIG)
    cur  = conn.cursor()
    cur.execute(
        """
        SELECT term, count, example_title, last_seen
        FROM unknown_terms
        WHERE count >= %s
        ORDER BY count DESC
        LIMIT %s
        """,
        (min_count, limit),
    )
    rows = cur.fetchall()
    cur.close()
    conn.close()
    return {
        "terms": [
            {"term": r[0], "count": r[1], "example_title": r[2], "last_seen": str(r[3])}
            for r in rows
        ]
    }


@app.post("/compute-analytics")
def compute_analytics_endpoint():
    return _compute_analytics()


@app.post("/upload-and-process")
async def upload_and_process(file: UploadFile = File(...)):
    # Dosyayı /data/files/ klasörüne kaydet
    save_path = f"/data/files/{file.filename}"
    with open(save_path, "wb") as f:
        content = await file.read()
        f.write(content)
    # Mevcut pipeline'ı çalıştır
    return process_csv({"file_path": save_path})