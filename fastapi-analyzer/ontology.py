"""
ontology.py
===========
Tech term ontology: seed dict, alias lookup tablosu, compiled regex pattern'ler.
Runtime'da dynamic_tech_terms DB tablosundan genişletilebilir.
"""

import re

# ── Runtime caches ───────────────────────────────────────────────────────────
ALIAS_TO_CANONICAL: dict = {}
CANONICAL_TO_CATEGORY: dict = {}
COMPILED_PATTERNS: list = []
_DYNAMIC_TECH_CORPUS: set = set()

# ── Seed dict ────────────────────────────────────────────────────────────────
TECH_ONTOLOGY = {
    # Languages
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
    # Frameworks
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
    # Cloud
    "aws":           {"category": "cloud",     "aliases": ["aws", "amazon web services", "ec2", "s3", "lambda", "aws lambda"]},
    "azure":         {"category": "cloud",     "aliases": ["azure", "microsoft azure"]},
    "gcp":           {"category": "cloud",     "aliases": ["gcp", "google cloud", "google cloud platform"]},
    "firebase":      {"category": "cloud",     "aliases": ["firebase"]},
    # Databases
    "mongodb":       {"category": "database",  "aliases": ["mongodb", "mongo db", "mongo"]},
    "postgresql":    {"category": "database",  "aliases": ["postgresql", "postgres", "psql"]},
    "mysql":         {"category": "database",  "aliases": ["mysql", "my sql"]},
    "redis":         {"category": "database",  "aliases": ["redis"]},
    "elasticsearch": {"category": "database",  "aliases": ["elasticsearch", "elastic search"]},
    "snowflake":     {"category": "database",  "aliases": ["snowflake"]},
    "bigquery":      {"category": "database",  "aliases": ["bigquery", "big query"]},
    "redshift":      {"category": "database",  "aliases": ["redshift", "amazon redshift"]},
    "sqlserver":     {"category": "database",  "aliases": ["sql server", "sqlserver", "mssql"]},
    "oracle":        {"category": "database",  "aliases": ["oracle", "oracle db"]},
    # Tools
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
    "tableau":       {"category": "tool",      "aliases": ["tableau"]},
    "powerbi":       {"category": "tool",      "aliases": ["power bi", "powerbi"]},
    "sharepoint":    {"category": "tool",      "aliases": ["sharepoint"]},
    # Concepts
    "machine_learning": {"category": "concept", "aliases": ["machine learning", "ml", "machine_learning"]},
    "deep_learning":    {"category": "concept", "aliases": ["deep learning", "dl", "deep_learning"]},
    "nlp":              {"category": "concept", "aliases": ["nlp", "natural language processing"]},
    "computer_vision":  {"category": "concept", "aliases": ["computer vision", "computer_vision", "cv"]},
    "data_science":     {"category": "concept", "aliases": ["data science", "data_science"]},
    "big_data":         {"category": "concept", "aliases": ["big data", "big_data"]},
    "rest_api":         {"category": "concept", "aliases": ["rest api", "restful api", "restful", "rest_api"]},
    "microservices":    {"category": "concept", "aliases": ["microservices", "micro services"]},
    "mlops":            {"category": "concept", "aliases": ["mlops", "ml ops"]},
    "ci_cd":            {"category": "concept", "aliases": ["ci/cd", "cicd", "continuous integration"]},
    "agile":            {"category": "concept", "aliases": ["agile", "scrum"]},
    "etl":              {"category": "concept", "aliases": ["etl", "extract transform load"]},
}


def _rebuild_patterns():
    """ALIAS_TO_CANONICAL'dan compiled regex pattern listesini yeniden oluştur."""
    global COMPILED_PATTERNS
    COMPILED_PATTERNS = []
    sorted_aliases = sorted(ALIAS_TO_CANONICAL.keys(), key=lambda x: -len(x))
    for alias in sorted_aliases:
        pat = r"(?<![a-zA-Z0-9])" + re.escape(alias) + r"(?![a-zA-Z0-9])"
        try:
            COMPILED_PATTERNS.append((alias, re.compile(pat, re.IGNORECASE)))
        except Exception:
            pass


def get_tech_corpus() -> set:
    """Tüm bilinen alias'lar + dynamic corpus."""
    return set(ALIAS_TO_CANONICAL.keys()) | _DYNAMIC_TECH_CORPUS


def add_to_ontology(term: str, canonical: str, category: str):
    """Runtime'da yeni bir term ekle ve pattern'leri yeniden derle."""
    ALIAS_TO_CANONICAL[term.lower()] = canonical
    CANONICAL_TO_CATEGORY[canonical] = category
    _DYNAMIC_TECH_CORPUS.add(term.lower())
    _rebuild_patterns()


# ── Seed dict'ten yükle ──────────────────────────────────────────────────────
for _canonical, _info in TECH_ONTOLOGY.items():
    CANONICAL_TO_CATEGORY[_canonical] = _info["category"]
    for _alias in _info["aliases"]:
        ALIAS_TO_CANONICAL[_alias.lower()] = _canonical

_rebuild_patterns()
