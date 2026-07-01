# Test Suite — Job Analyzer Pipeline

## Dosya Yapısı

```
tests/
├── conftest.py              # Shared fixture'lar, pytest config
├── test_preprocessor.py     # preprocessor.py testleri
├── test_ontology.py         # ontology.py testleri
├── test_extractor.py        # extractor.py testleri
├── test_groq_classifier.py  # groq_classifier.py testleri
├── test_db_helpers.py       # db_helpers.py testleri
├── test_analytics.py        # analytics.py testleri
└── test_api_endpoints.py    # FastAPI endpoint integration testleri
```

## Hangi Dosyada Ne Test Ediliyor

| Test Dosyası | Kaynak Dosya | Test Edilen Fonksiyonlar |
|---|---|---|
| `test_preprocessor.py` | `preprocessor.py` | `preserve_technical_terms`, `correct_spelling`, `detect_language`, `clean_description`, `correct_token_fuzzy` |
| `test_ontology.py` | `ontology.py` | `TECH_ONTOLOGY` yapısı, `ALIAS_TO_CANONICAL`, `COMPILED_PATTERNS`, `add_to_ontology`, `get_tech_corpus` |
| `test_extractor.py` | `extractor.py` | `extract_tech_stack`, `extract_category`, `extract_seniority`, `extract_is_remote` |
| `test_groq_classifier.py` | `groq_classifier.py` | `_is_candidate_for_groq`, `classify_terms_with_groq`, `GroqTokenError` |
| `test_db_helpers.py` | `db_helpers.py` | `_insert_batch`, `_save_dynamic_term`, `_save_non_tech_term`, `load_dynamic_terms` |
| `test_analytics.py` | `analytics.py` | `compute_analytics` (4 adım) |
| `test_api_endpoints.py` | `job_analyzer.py` | `/health`, `/analyze`, `/analyze-batch`, `/add-tech-terms` |

## Kurulum

```bash
pip install pytest pytest-cov httpx fastapi
```

## Çalıştırma

```bash
# Tüm testler
pytest tests/ -v

# Tek dosya
pytest tests/test_extractor.py -v

# Coverage raporu
pytest tests/ --cov=fastapi-analyzer --cov-report=html

# Belirli test class
pytest tests/test_extractor.py::TestExtractTechStack -v

# Belirli test
pytest tests/test_extractor.py::TestExtractTechStack::test_k8s_alias -v
```

## Test Sayıları

| Dosya | Test Sayısı |
|---|---|
| test_preprocessor.py | 29 |
| test_ontology.py | 28 |
| test_extractor.py | 42 |
| test_groq_classifier.py | 18 |
| test_db_helpers.py | 22 |
| test_analytics.py | 12 |
| test_api_endpoints.py | 28 |
| **TOPLAM** | **179** |
