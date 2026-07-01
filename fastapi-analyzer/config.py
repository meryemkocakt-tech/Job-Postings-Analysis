"""
config.py
=========
Sabitler, DB bağlantı bilgileri, kural listeleri.
"""

# ── DB ───────────────────────────────────────────────────────────────────────
DB_CONFIG = {
    "host": "postgres",
    "port": 5432,
    "database": "jobsdb",
    "user": "n8n",
    "password": "n8npassword"
}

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
    "power bi":                    "powerbi",
    "sql server":                  "sqlserver",
}

# ── Spell correction ─────────────────────────────────────────────────────────
SPELL_CORRECTIONS = {
    "pyyton": "python",     "pytohn": "python",      "pyhton": "python",
    "javascrpit": "javascript",                       "javscript": "javascript",
    "kubernates": "kubernetes",                       "kubernets": "kubernetes",
    "algortihm": "algorithm",
    "depoyment": "deployment",
    "intergration": "integration",
}

# ── Job category rules ───────────────────────────────────────────────────────
CATEGORY_RULES = [
    (["machine_learning", "ml engineer", "ai engineer","ai developer","ai team", "deep_learning", "data_science", "data scientist",
      "makine öğrenmesi", "yapay zeka", "veri bilimi"], "ML/AI"),
    (["data analyst", "business analyst", "data_engineering", "analytics engineer", "data engineer",
      "financial analyst", "business intelligence", "veri analisti", "veri mühendisi", "iş analisti"], "Data"),
    (["frontend", "front-end", "react developer", "vue developer", "angular developer", "ui developer",
      "ui engineer", "arayüz geliştirici", "ön uç"], "Frontend"),
    (["backend", "back-end", "api developer", "django developer", "fastapi developer", "software_engineer",
      "software_developer", "python developer", "java developer", "ruby developer", "php developer",
      "golang developer", "scala developer", "yazılım geliştirici", "yazılım mühendisi", "arka uç"], "Backend"),
    (["fullstack", "full stack developer", "full-stack developer", "tam yığın"], "Fullstack"),
    (["embedded", "firmware", "hardware engineer", "electrical engineer", "electronics engineer",
      "gömülü sistem", "donanım mühendisi"], "Hardware"),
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
    
]

# ── Seniority rules ──────────────────────────────────────────────────────────
SENIORITY_RULES = [
    (["intern", "internship", "staj", "stajyer"], "Intern"),
    (["manager", "director", "head of", "vp of", "müdür", "direktör", "yönetici"], "Manager"),
    (["lead", "principal", "staff", "architect", "kıdemli uzman", "teknik lider"], "Lead"),
    (["senior", "sr.", "experienced", "kıdemli", "uzman"], "Senior"),
    (["junior", "jr.", "entry level", "entry-level", "yeni mezun"], "Junior"),

]

# ── Pre-filter: Groq'a gönderilmeyecek kelimeler ────────────────────────────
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
