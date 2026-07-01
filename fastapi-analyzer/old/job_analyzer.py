import nltk
import re
import csv
import json
import os
import psycopg2
import spacy
import pandas as pd
from pathlib import Path
from langdetect import detect as langdetect_detect
from rapidfuzz import fuzz, process as fuzz_process
from fastapi import FastAPI
from pydantic import BaseModel
from typing import Optional, List
from groq import Groq

# ── NLTK ────────────────────────────────────────────────────────────────────
nltk.download("stopwords", quiet=True)
nltk.download("wordnet", quiet=True)
nltk.download("punkt", quiet=True)
nltk.download("omw-1.4", quiet=True)

from nltk.corpus import stopwords
from nltk.stem import WordNetLemmatizer

# ── spaCy ────────────────────────────────────────────────────────────────────
nlp_spacy = spacy.load("en_core_web_sm")

# ── Stopwords / Lemmatizer ───────────────────────────────────────────────────
STOP_WORDS_EN = set(stopwords.words("english"))
STOP_WORDS_TR = set(stopwords.words("turkish"))
_lemmatizer = WordNetLemmatizer()

# ── Caches ───────────────────────────────────────────────────────────────────
_spell_cache: dict = {}
_DYNAMIC_TECH_CORPUS: set = set()
_NON_TECH_CACHE: set = set()

# ── Groq ─────────────────────────────────────────────────────────────────────
GROQ_API_KEY = os.environ.get("GROQ_API_KEY", "")
_groq_client = Groq(api_key=GROQ_API_KEY) if GROQ_API_KEY else None

# ── DB config ────────────────────────────────────────────────────────────────
DB_CONFIG = {
    "host": "postgres",
    "port": 5432,
    "database": "jobsdb",
    "user": "n8n",
    "password": "n8npassword"
}

app = FastAPI()

# ── Tech Ontology (seed dict) ────────────────────────────────────────────────
TECH_ONTOLOGY = {
    "python":        {"category": "language",  "aliases": ["python", "python3", "py"]},
    "javascript":    {"category": "language",  "aliases": ["javascript", "js", "ecmascript"]},
    "typescript":    {"category": "language",  "aliases": ["typescript", "ts"]},
    "java":          {"category": "language",  "aliases": ["java"]},
    "cplusplus":     {"category": "language",  "aliases": ["c\\+\\+", "cpp", "cplusplus"]},
    "csharp":        {"category": "language",  "aliases": ["c#", "csharp", "c sharp", ".net", "dotnet"]},
    "go":            {"category": "language",  "aliases": ["golang", "go lang"]},
    "rust":          {"category": "language",  "aliases": ["rust"]},
    "kotlin":        {"category": "language",  "aliases": ["kotlin"]},
    "swift":         {"category": "language",  "aliases": ["swift"]},
    "ruby":          {"category": "language",  "aliases": ["ruby", "ruby on rails", "rails"]},
    "php":           {"category": "language",  "aliases": ["php"]},
    "scala":         {"category": "language",  "aliases": ["scala"]},
    "sql":           {"category": "language",  "aliases": ["sql", "t-sql", "pl/sql", "plsql"]},
    "react":         {"category": "framework", "aliases": ["react", "reactjs", "react\\.js"]},
    "angular":       {"category": "framework", "aliases": ["angular", "angularjs"]},
    "vue":           {"category": "framework", "aliases": ["vue", "vuejs", "vue\\.js"]},
    "nodejs":        {"category": "framework", "aliases": ["node\\.js", "nodejs", "node js"]},
    "django":        {"category": "framework", "aliases": ["django"]},
    "flask":         {"category": "framework", "aliases": ["flask"]},
    "fastapi":       {"category": "framework", "aliases": ["fastapi", "fast api"]},
    "spring":        {"category": "framework", "aliases": ["spring boot", "springboot", "spring framework"]},
    "tensorflow":    {"category": "framework", "aliases": ["tensorflow", "tf"]},
    "pytorch":       {"category": "framework", "aliases": ["pytorch", "py torch"]},
    "keras":         {"category": "framework", "aliases": ["keras"]},
    "sklearn":       {"category": "framework", "aliases": ["scikit-learn", "sklearn", "scikit learn"]},
    "transformers":  {"category": "framework", "aliases": ["transformers", "huggingface"]},
    "pandas":        {"category": "framework", "aliases": ["pandas"]},
    "numpy":         {"category": "framework", "aliases": ["numpy"]},
    "aws":           {"category": "cloud",     "aliases": ["aws", "amazon web services", "ec2", "s3", "lambda", "aws lambda"]},
    "azure":         {"category": "cloud",     "aliases": ["azure", "microsoft azure"]},
    "gcp":           {"category": "cloud",     "aliases": ["gcp", "google cloud", "google cloud platform"]},
    "firebase":      {"category": "cloud",     "aliases": ["firebase"]},
    "mongodb":       {"category": "database",  "aliases": ["mongodb", "mongo db", "mongo"]},
    "postgresql":    {"category": "database",  "aliases": ["postgresql", "postgres", "psql"]},
    "mysql":         {"category": "database",  "aliases": ["mysql", "my sql"]},
    "redis":         {"category": "database",  "aliases": ["redis"]},
    "elasticsearch": {"category": "database",  "aliases": ["elasticsearch", "elastic search"]},
    "snowflake":     {"category": "database",  "aliases": ["snowflake"]},
    "bigquery":      {"category": "database",  "aliases": ["bigquery", "big query"]},
    "redshift":      {"category": "database",  "aliases": ["redshift", "amazon redshift"]},
    "docker":        {"category": "tool",      "aliases": ["docker"]},
    "kubernetes":    {"category": "tool",      "aliases": ["kubernetes", "k8s"]},
    "jenkins":       {"category": "tool",      "aliases": ["jenkins"]},
    "terraform":     {"category": "tool",      "aliases": ["terraform"]},
    "git":           {"category": "tool",      "aliases": ["git"]},
    "github":        {"category": "tool",      "aliases": ["github"]},
    "gitlab":        {"category": "tool",      "aliases": ["gitlab"]},
    "airflow":       {"category": "tool",      "aliases": ["airflow", "apache airflow"]},
    "spark":         {"category": "tool",      "aliases": ["spark", "apache spark", "pyspark"]},
    "kafka":         {"category": "tool",      "aliases": ["kafka", "apache kafka"]},
    "linux":         {"category": "tool",      "aliases": ["linux", "unix"]},
    "jira":          {"category": "tool",      "aliases": ["jira"]},
    "dbt":           {"category": "tool",      "aliases": ["dbt"]},
    "servicenow":    {"category": "tool",      "aliases": ["servicenow", "service now"]},
    "sap":           {"category": "tool",      "aliases": ["sap"]},
    "machine_learning": {"category": "concept", "aliases": ["machine learning", "ml"]},
    "deep_learning":    {"category": "concept", "aliases": ["deep learning", "dl"]},
    "nlp":              {"category": "concept", "aliases": ["nlp", "natural language processing"]},
    "computer_vision":  {"category": "concept", "aliases": ["computer vision", "cv"]},
    "data_science":     {"category": "concept", "aliases": ["data science"]},
    "big_data":         {"category": "concept", "aliases": ["big data"]},
    "rest_api":         {"category": "concept", "aliases": ["rest api", "restful api", "restful"]},
    "microservices":    {"category": "concept", "aliases": ["microservices", "micro services"]},
    "mlops":            {"category": "concept", "aliases": ["mlops", "ml ops"]},
    "ci_cd":            {"category": "concept", "aliases": ["ci/cd", "cicd", "continuous integration"]},
    "agile":            {"category": "concept", "aliases": ["agile", "scrum"]},
    "etl":              {"category": "concept", "aliases": ["etl", "extract transform load"]},
}

# ── Alias lookup tablosu ─────────────────────────────────────────────────────
ALIAS_TO_CANONICAL = {}
CANONICAL_TO_CATEGORY = {}
COMPILED_PATTERNS = []

def _rebuild_patterns():
    global COMPILED_PATTERNS
    COMPILED_PATTERNS = []
    sorted_aliases = sorted(ALIAS_TO_CANONICAL.keys(), key=lambda x: -len(x))
    for alias in sorted_aliases:
        pat = r"(?<![a-zA-Z0-9])" + re.escape(alias) + r"(?![a-zA-Z0-9])"
        try:
            COMPILED_PATTERNS.append((alias, re.compile(pat, re.IGNORECASE)))
        except:
            pass

for canonical, info in TECH_ONTOLOGY.items():
    CANONICAL_TO_CATEGORY[canonical] = info["category"]
    for alias in info["aliases"]:
        ALIAS_TO_CANONICAL[alias.lower()] = canonical

_rebuild_patterns()

# ── Multi-word technical term koruma ────────────────────────────────────────
TECHNICAL_TERMS = {
    "machine learning":            "machine_learning",
    "deep learning":               "deep_learning",
    "natural language processing": "nlp",
    "computer vision":             "computer_vision",
    "big data":                    "big_data",
    "node.js":                     "nodejs",
    "asp.net":                     "csharp",
    "rest api":                    "rest_api",
    "restful api":                 "restful_api",
    "github actions":              "github_actions",
    "google cloud":                "google_cloud",
    "apache spark":                "apache_spark",
    "data science":                "data_science",
    "full stack":                  "fullstack",
    "full-stack":                  "fullstack",
    "service now":                 "servicenow",
}

SPELL_CORRECTIONS = {
    "pyyton": "python",     "pytohn": "python",      "pyhton": "python",
    "javascrpit": "javascript",                       "javscript": "javascript",
    "kubernates": "kubernetes",                       "kubernets": "kubernetes",
    "algortihm": "algorithm",
    "depoyment": "deployment",
    "intergration": "integration",
}

CATEGORY_RULES = [
    (["machine_learning", "ml engineer", "ai engineer", "deep_learning", "data_science", "data scientist",
      "makine öğrenmesi", "yapay zeka", "veri bilimi"], "ML/AI"),
    (["data analyst", "business analyst", "data_engineering", "analytics engineer", "data engineer",
      "financial analyst", "business intelligence", "veri analisti", "veri mühendisi", "iş analisti"], "Data"),
    (["frontend", "front-end", "react developer", "vue developer", "angular developer", "ui developer",
      "ui engineer", "arayüz geliştirici", "ön uç"], "Frontend"),
    (["backend", "back-end", "api developer", "django developer", "fastapi developer", "software_engineer",
      "software_developer", "python developer", "java developer", "ruby developer", "php developer",
      "golang developer", "scala developer", "yazılım geliştirici", "yazılım mühendisi", "arka uç"], "Backend"),
    (["fullstack", "full stack developer", "full-stack developer", "tam yığın"], "Fullstack"),
    (["devops", "site reliability", "sre", "platform engineer", "infrastructure engineer", "cloud engineer",
      "network engineer", "system engineer", "systems engineer", "network administrator",
      "altyapı mühendisi", "sistem mühendisi"], "DevOps"),
    (["mobile developer", "android developer", "ios developer", "flutter developer", "react native developer",
      "mobil geliştirici", "android geliştirici"], "Mobile"),
    (["security engineer", "cybersecurity", "penetration", "devsecops", "information security",
      "güvenlik mühendisi", "siber güvenlik"], "Security"),
    (["product manager", "product owner", "scrum master", "agile coach", "program manager",
      "ürün yöneticisi", "proje yöneticisi"], "Product"),
    (["qa engineer", "quality assurance", "test engineer", "sdet", "quality engineer",
      "test mühendisi", "kalite güvence"], "QA"),
    (["embedded", "firmware", "hardware engineer", "electrical engineer", "electronics engineer",
      "gömülü sistem", "donanım mühendisi"], "Hardware"),
]

SENIORITY_RULES = [
    (["intern", "internship", "staj", "stajyer"], "Intern"),
    (["junior", "jr.", "entry level", "entry-level", "yeni mezun"], "Junior"),
    (["senior", "sr.", "experienced", "kıdemli", "uzman"], "Senior"),
    (["lead", "principal", "staff", "architect", "kıdemli uzman", "teknik lider"], "Lead"),
    (["manager", "director", "head of", "vp of", "müdür", "direktör", "yönetici"], "Manager"),
]

# ── Startup: DB'den dynamic terms yükle ─────────────────────────────────────
@app.on_event("startup")
def load_dynamic_terms():
    try:
        conn = psycopg2.connect(**DB_CONFIG)
        cur = conn.cursor()

        cur.execute("SELECT term, canonical, category FROM dynamic_tech_terms")
        rows = cur.fetchall()
        for term, canonical, category in rows:
            lower = term.lower()
            canon = canonical or lower.replace(" ", "_")
            ALIAS_TO_CANONICAL[lower] = canon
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

# ── Helper fonksiyonlar ──────────────────────────────────────────────────────
def get_tech_corpus() -> set:
    return set(ALIAS_TO_CANONICAL.keys()) | _DYNAMIC_TECH_CORPUS

def preserve_technical_terms(text: str) -> str:
    for original, protected in sorted(TECHNICAL_TERMS.items(), key=lambda kv: -len(kv[0])):
        pattern = r"\b" + re.escape(original) + r"\b"
        text = re.sub(pattern, protected, text, flags=re.IGNORECASE)
    return text

def correct_spelling(text: str) -> str:
    for wrong, correct in SPELL_CORRECTIONS.items():
        text = re.sub(r"\b" + wrong + r"\b", correct, text, flags=re.IGNORECASE)
    return text

def correct_token_fuzzy(token: str) -> str:
    if "_" in token or len(token) <= 2:
        return token
    lower = token.lower()
    if lower in _spell_cache:
        return _spell_cache[lower]
    corpus = get_tech_corpus()
    if corpus:
        result = fuzz_process.extractOne(lower, corpus, scorer=fuzz.ratio, score_cutoff=85)
        if result:
            correction = result[0]
            _spell_cache[lower] = correction
            return correction
    _spell_cache[lower] = lower
    return lower

def detect_language(text: str) -> str:
    try:
        if not text or len(text) < 20:
            return "english"
        lang = langdetect_detect(text[:500])
        return "turkish" if lang == "tr" else "english"
    except:
        return "english"

def clean_description(text: str, max_chars: int = 1500) -> str:
    text = re.sub(r'<[^>]+>', ' ', text)
    text = re.sub(r'\s+', ' ', text).strip()
    return text[:max_chars]

# ── Pre-filter ───────────────────────────────────────────────────────────────
SKIP_WORDS = {
    "inc", "llc", "corp", "ltd", "group", "company", "services", "solutions",
    "healthcare", "medical", "health", "care", "center", "hospital", "clinic",
    "nurse", "nursing", "therapist", "therapy", "patient", "clinical",
    "manager", "director", "officer", "assistant", "associate", "specialist",
    "analyst", "engineer", "developer", "consultant", "coordinator",
    "senior", "junior", "lead", "staff", "principal", "intern",
    "full", "part", "time", "shift", "remote", "hybrid", "onsite",
    "apply", "join", "hiring", "opportunity", "position", "role",
    "team", "work", "working", "experience", "skills", "knowledge",
    "benefits", "salary", "pay", "compensation", "bonus",
    "new", "york", "san", "los", "angeles", "chicago", "houston",
    "america", "united", "states", "national", "federal",
}

def _is_candidate_for_groq(term: str) -> bool:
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
    if lower in STOP_WORDS_EN:
        return False
    return True

# ── Groq classification ──────────────────────────────────────────────────────
class GroqTokenError(Exception):
    pass

def classify_terms_with_groq(terms: list) -> dict:
    if not _groq_client or not terms:
        return {t: False for t in terms}

    results = {}
    batch_size = 50

    for i in range(0, len(terms), batch_size):
        batch = terms[i:i + batch_size]

        prompt = f"""You are a tech term classifier. Identify which terms are software technologies, programming languages, frameworks, tools, cloud platforms, or databases.

                Terms:
                {chr(10).join(f"- {t}" for t in batch)}

                Respond ONLY with a JSON object. Example:
                {{"ServiceNow": true, "SAP": true, "LPN": false, "Food Lion": false}}

                Rules:
                - true = software technology, programming language, framework, tool, cloud platform, database, dev tool
                - false = company name, job title, medical term, general English word, person name, location
                - Respond with ONLY the JSON, no explanation, no markdown"""

        try:
            response = _groq_client.chat.completions.create(
                model="llama-3.3-70b-versatile",
                messages=[{"role": "user", "content": prompt}],
                temperature=0,
                max_tokens=2000,  # 500'den 2000'e çıkar
            )
            raw = response.choices[0].message.content.strip()
            raw = re.sub(r"```json|```", "", raw).strip()
            if not raw.endswith("}"):
                last_comma = raw.rfind(",")
                if last_comma > 0:
                    raw = raw[:last_comma] + "}"

            parsed = json.loads(raw)
            for term, is_tech in parsed.items():
                results[term] = bool(is_tech)
        except Exception as e:
            error_str = str(e)
            # Token/quota hatası → dur
            if any(code in error_str for code in ["429", "402", "rate_limit", "quota", "insufficient_quota", "tokens"]):
                print(f"[groq] TOKEN/RATE LIMIT: {error_str}")
                raise GroqTokenError(f"Groq token limit reached: {error_str}")
            # Diğer hatalar → sadece bu batch'i atla
            print(f"[groq] Error: {error_str}")
            for t in batch:
                results[t] = False

    return results

# ── DB helpers ───────────────────────────────────────────────────────────────
def _save_dynamic_term(cur, term: str, category: str = "tool"):
    canonical = term.lower().replace(" ", "_").replace("-", "_")
    cur.execute("""
        INSERT INTO dynamic_tech_terms (term, canonical, category, occurrence_count)
        VALUES (%s, %s, %s, 1)
        ON CONFLICT (term) DO UPDATE SET
            occurrence_count = dynamic_tech_terms.occurrence_count + 1
    """, (term, canonical, category))
    ALIAS_TO_CANONICAL[term.lower()] = canonical
    CANONICAL_TO_CATEGORY[canonical] = category
    _DYNAMIC_TECH_CORPUS.add(term.lower())

def _save_non_tech_term(cur, term: str):
    cur.execute("""
        INSERT INTO non_tech_terms (term)
        VALUES (%s)
        ON CONFLICT (term) DO NOTHING
    """, (term,))
    _NON_TECH_CACHE.add(term.lower())

# ── Tech stack extraction ────────────────────────────────────────────────────
def extract_tech_stack(text: str, use_groq: bool = False) -> dict:
    text = preserve_technical_terms(text)
    text = correct_spelling(text)
    text_lower = text.lower()

    found = {}
    occupied = []

    for alias, pattern in COMPILED_PATTERNS:
        for m in pattern.finditer(text_lower):
            s, e = m.start(), m.end()
            if any(not (e <= os or s >= oe) for os, oe in occupied):
                continue
            occupied.append((s, e))
            canonical = ALIAS_TO_CANONICAL.get(alias)
            if canonical:
                found[canonical] = CANONICAL_TO_CATEGORY.get(canonical, "other")

    if use_groq and _groq_client:
        doc = nlp_spacy(text[:500])
        candidates = []
        for ent in doc.ents:
            if ent.label_ in {"PRODUCT", "ORG"}:
                candidate = ent.text.strip()
                if _is_candidate_for_groq(candidate) and candidate.lower() not in found:
                    candidates.append(candidate)

        if candidates:
            try:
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

    by_category = {}
    for canonical, category in found.items():
        by_category.setdefault(category, []).append(canonical)

    return by_category

def extract_category(title: str) -> str:
    title = preserve_technical_terms(title.lower())
    for keywords, category in CATEGORY_RULES:
        if any(kw in title for kw in keywords):
            return category
    return "Other"

def extract_seniority(title: str) -> str:
    title_lower = title.lower()
    for keywords, seniority in SENIORITY_RULES:
        if any(kw in title_lower for kw in keywords):
            return seniority
    return "Mid"

def extract_is_remote(work_from_home: bool, location: str) -> bool:
    if work_from_home:
        return True
    if location and "remote" in location.lower():
        return True
    return False

# ── Request/Response modelleri ───────────────────────────────────────────────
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
    return {
        "status": "ok",
        "seed_terms": len(ALIAS_TO_CANONICAL),
        "dynamic_terms": len(_DYNAMIC_TECH_CORPUS),
        "non_tech_cache": len(_NON_TECH_CACHE),
        "groq_enabled": _groq_client is not None
    }

@app.post("/analyze", response_model=JobOutput)
def analyze(job: JobInput):
    combined = f"{job.title} {clean_description(job.description or '')}"
    tech_stack = extract_tech_stack(combined, use_groq=job.use_groq or False)
    return JobOutput(
        tech_stack=tech_stack,
        job_category=extract_category(job.title),
        seniority=extract_seniority(job.title),
        is_remote=extract_is_remote(job.work_from_home or False, job.location or "")
    )

@app.post("/analyze-batch", response_model=JobBatchOutput)
def analyze_batch(batch: JobBatchInput):
    results = []
    for job in batch.jobs:
        combined = f"{job.title} {clean_description(job.description or '')}"
        tech_stack = extract_tech_stack(combined, use_groq=False)
        results.append(JobOutput(
            tech_stack=tech_stack,
            job_category=extract_category(job.title),
            seniority=extract_seniority(job.title),
            is_remote=extract_is_remote(job.work_from_home or False, job.location or "")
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
    use_groq = payload.get("use_groq", False)

    if not Path(file_path).exists():
        return {"error": f"File not found: {file_path}"}

    conn = psycopg2.connect(**DB_CONFIG)
    cur = conn.cursor()

    inserted = 0
    skipped = 0
    errors = 0

    with open(file_path, 'r', encoding='utf-8') as f:
        reader = csv.DictReader(f)
        batch = []

        for row in reader:
            try:
                title = str(row.get('title', '') or '').strip()
                if not title:
                    skipped += 1
                    continue

                description = str(row.get('description', '') or '')
                description = re.sub(r'<[^>]+>', ' ', description)
                description = re.sub(r'\s+', ' ', description).strip()[:1500]

                posted_at = None
                raw_date = row.get('posted_at', '')
                if raw_date:
                    try:
                        ts = float(raw_date)
                        if ts > 1000000000000:
                            posted_at = pd.Timestamp(ts, unit='ms').strftime('%Y-%m-%d')
                        else:
                            posted_at = str(raw_date)[:10]
                    except:
                        posted_at = str(raw_date)[:10]

                wfh_raw = row.get('work_from_home', '')
                wfh = wfh_raw in [True, 'true', 'True', '1', 1]

                sal_min = sal_max = None
                try:
                    sal_min = float(row.get('salary_min')) if row.get('salary_min') else None
                    sal_max = float(row.get('salary_max')) if row.get('salary_max') else None
                except:
                    pass

                combined = f"{title} {description}"
                tech_by_category = extract_tech_stack(combined, use_groq=use_groq)
                job_category = extract_category(title)
                seniority = extract_seniority(title)
                is_remote = extract_is_remote(wfh, row.get('location', '') or '')

                all_techs = [skill for skills in tech_by_category.values() for skill in skills]

                batch.append((
                    title,
                    str(row.get('company_name', '') or '').strip() or None,
                    str(row.get('location', '') or '').strip() or None,
                    description or None,
                    sal_min, sal_max,
                    row.get('pay_period') or None,
                    wfh,
                    row.get('schedule_type') or None,
                    row.get('experience_level') or None,
                    seniority,
                    all_techs or None,
                    tech_by_category.get('language') or None,
                    tech_by_category.get('framework') or None,
                    tech_by_category.get('tool') or None,
                    tech_by_category.get('cloud') or None,
                    tech_by_category.get('database') or None,
                    tech_by_category.get('concept') or None,
                    job_category,
                    is_remote,
                    posted_at,
                    row.get('role_query') or None,
                    row.get('source') or None,
                    row.get('apply_link') or None,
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
    conn = psycopg2.connect(**DB_CONFIG)
    cur = conn.cursor()

    cur.execute("SELECT title, description FROM job_postings WHERE description IS NOT NULL LIMIT %s", (limit,))
    rows = cur.fetchall()

    texts = [f"{r[0]} {(r[1] or '')[:300]}" for r in rows]
    titles = [r[0] for r in rows]
    candidate_counts = {}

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

    new_tech = []
    new_non_tech = []

    if to_classify and _groq_client:
        try:
            classifications = classify_terms_with_groq(to_classify)
            for term, is_tech in classifications.items():
                if is_tech:
                    _save_dynamic_term(cur, term)
                    new_tech.append({"term": term, "count": candidate_counts.get(term, {}).get("count", 0)})
                else:
                    _save_non_tech_term(cur, term)
                    new_non_tech.append(term)
            conn.commit()
            _rebuild_patterns()
        except GroqTokenError as e:
            cur.close()
            conn.close()
            return {
                "error": "GROQ_TOKEN_LIMIT",
                "message": "Groq token limit reached. Process stopped. No data written to non_tech_terms.",
                "processed": len(rows),
                "candidates_found": len(candidate_counts),
                "sent_to_groq": len(to_classify),
                "new_tech_terms": new_tech,
            }
        cur.close()
        conn.close()

        return {
            "processed": len(rows),
            "candidates_found": len(candidate_counts),
            "sent_to_groq": len(to_classify),
            "new_tech_terms": new_tech,
            "new_non_tech_count": len(new_non_tech)
        }

@app.get("/dynamic-terms")
def get_dynamic_terms():
    conn = psycopg2.connect(**DB_CONFIG)
    cur = conn.cursor()
    cur.execute("SELECT term, canonical, category, occurrence_count, first_seen FROM dynamic_tech_terms ORDER BY occurrence_count DESC")
    rows = cur.fetchall()
    cur.close()
    conn.close()
    return {
        "count": len(rows),
        "terms": [{"term": r[0], "canonical": r[1], "category": r[2], "count": r[3], "first_seen": str(r[4])} for r in rows]
    }

@app.get("/unknown-terms")
def get_unknown_terms(min_count: int = 10, limit: int = 50):
    conn = psycopg2.connect(**DB_CONFIG)
    cur = conn.cursor()
    cur.execute("""
        SELECT term, count, example_title, last_seen
        FROM unknown_terms
        WHERE count >= %s
        ORDER BY count DESC
        LIMIT %s
    """, (min_count, limit))
    rows = cur.fetchall()
    cur.close()
    conn.close()
    return {
        "terms": [
            {"term": r[0], "count": r[1], "example_title": r[2], "last_seen": str(r[3])}
            for r in rows
        ]
    }

def _insert_batch(cur, batch):
    count = 0
    for row in batch:
        try:
            cur.execute("""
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
            """, row)
            count += 1
        except Exception:
            continue
    return count

@app.post("/compute-analytics")
def compute_analytics():
    conn = psycopg2.connect(**DB_CONFIG)
    cur = conn.cursor()

    print("[1/4] Computing term frequencies...")
    cur.execute("SELECT tech_languages, tech_frameworks, tech_tools, tech_cloud, tech_databases, tech_concepts FROM job_postings")
    rows = cur.fetchall()

    skill_counts = {}
    for row in rows:
        for col_idx, category in enumerate(["language", "framework", "tool", "cloud", "database", "concept"]):
            arr = row[col_idx]
            if not arr:
                continue
            for skill in arr:
                if skill not in skill_counts:
                    skill_counts[skill] = {"count": 0, "category": category}
                skill_counts[skill]["count"] += 1

    cur.execute("TRUNCATE TABLE term_frequencies")
    for skill, data in skill_counts.items():
        cur.execute("""
            INSERT INTO term_frequencies (skill, category, count)
            VALUES (%s, %s, %s)
            ON CONFLICT (skill) DO UPDATE SET count = EXCLUDED.count
        """, (skill, data["category"], data["count"]))
    conn.commit()

    print("[2/4] Computing co-occurrences...")
    pair_counts = {}
    for row in rows:
        all_skills = [s for col_idx in range(6) if row[col_idx] for s in row[col_idx]]
        unique_skills = list(set(all_skills))
        for i in range(len(unique_skills)):
            for j in range(i + 1, len(unique_skills)):
                a, b = sorted([unique_skills[i], unique_skills[j]])
                pair_counts[(a, b)] = pair_counts.get((a, b), 0) + 1

    cur.execute("TRUNCATE TABLE skill_edges")
    for (a, b), count in pair_counts.items():
        if count >= 2:
            cur.execute("""
                INSERT INTO skill_edges (skill_a, skill_b, co_occurrence)
                VALUES (%s, %s, %s)
                ON CONFLICT (skill_a, skill_b) DO UPDATE SET co_occurrence = EXCLUDED.co_occurrence
            """, (a, b, count))
    conn.commit()

    print("[3/4] Computing salary stats...")
    cur.execute("""
        SELECT tech_languages, tech_frameworks, tech_tools, tech_cloud,
               tech_databases, tech_concepts, salary_min, salary_max, pay_period
        FROM job_postings WHERE salary_min IS NOT NULL OR salary_max IS NOT NULL
    """)
    salary_rows = cur.fetchall()

    skill_salary_data = {}
    for row in salary_rows:
        sal_min, sal_max, pay_period = row[6], row[7], row[8]
        if not sal_min and not sal_max:
            continue
        all_skills = [s for col_idx in range(6) if row[col_idx] for s in row[col_idx]]
        for skill in set(all_skills):
            if skill not in skill_salary_data:
                skill_salary_data[skill] = {"mins": [], "maxs": [], "period": pay_period}
            if sal_min:
                skill_salary_data[skill]["mins"].append(float(sal_min))
            if sal_max:
                skill_salary_data[skill]["maxs"].append(float(sal_max))

    cur.execute("TRUNCATE TABLE skill_salaries")
    for skill, data in skill_salary_data.items():
        avg_min = sum(data["mins"]) / len(data["mins"]) if data["mins"] else None
        avg_max = sum(data["maxs"]) / len(data["maxs"]) if data["maxs"] else None
        cur.execute("""
            INSERT INTO skill_salaries (skill, avg_salary_min, avg_salary_max, pay_period, sample_count)
            VALUES (%s, %s, %s, %s, %s)
            ON CONFLICT (skill) DO UPDATE SET
                avg_salary_min = EXCLUDED.avg_salary_min,
                avg_salary_max = EXCLUDED.avg_salary_max,
                sample_count = EXCLUDED.sample_count
        """, (skill, avg_min, avg_max, data["period"], max(len(data["mins"]), len(data["maxs"]))))
    conn.commit()

    print("[4/4] Computing location skills...")
    cur.execute("""
        SELECT location, tech_languages, tech_frameworks, tech_tools,
               tech_cloud, tech_databases, tech_concepts
        FROM job_postings WHERE location IS NOT NULL
    """)
    loc_rows = cur.fetchall()

    loc_skill_counts = {}
    for row in loc_rows:
        location = str(row[0]).strip()
        if not location or location == "None":
            continue
        city = location.split(",")[0].strip()
        if len(city) < 2:
            continue
        all_skills = [s for col_idx in range(1, 7) if row[col_idx] for s in row[col_idx]]
        for skill in set(all_skills):
            key = (city, skill)
            loc_skill_counts[key] = loc_skill_counts.get(key, 0) + 1

    cur.execute("TRUNCATE TABLE location_skills")
    for (city, skill), count in loc_skill_counts.items():
        cur.execute("""
            INSERT INTO location_skills (location, skill, count)
            VALUES (%s, %s, %s)
            ON CONFLICT (location, skill) DO UPDATE SET count = EXCLUDED.count
        """, (city, skill, count))
    conn.commit()

    cur.close()
    conn.close()

    return {
        "term_frequencies": len(skill_counts),
        "skill_edges": len(pair_counts),
        "skill_salaries": len(skill_salary_data),
        "location_skills": len(loc_skill_counts)
    }