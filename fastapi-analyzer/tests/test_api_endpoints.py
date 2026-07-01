"""
test_api_endpoints.py
=====================
job_analyzer.py FastAPI endpoint'leri için integration test case'ler.
TestClient ile HTTP request simülasyonu yapılır — gerçek DB bağlantısı gerekmez.

Test edilen endpoint'ler:
  GET  /health
  POST /analyze
  POST /analyze-batch
  POST /add-tech-terms
"""

import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'fastapi-analyzer'))

import pytest
from unittest.mock import patch, MagicMock
from fastapi.testclient import TestClient
from job_analyzer import app

client = TestClient(app)


# ═══════════════════════════════════════════════════════════════════════
# GET /health
# ═══════════════════════════════════════════════════════════════════════
class TestHealthEndpoint:

    def test_health_returns_200(self):
        response = client.get("/health")
        assert response.status_code == 200

    def test_health_has_status_ok(self):
        response = client.get("/health")
        assert response.json()["status"] == "ok"

    def test_health_has_seed_terms(self):
        response = client.get("/health")
        data = response.json()
        assert "seed_terms" in data
        assert data["seed_terms"] > 0

    def test_health_has_groq_enabled_field(self):
        response = client.get("/health")
        assert "groq_enabled" in response.json()

    def test_health_has_dynamic_terms(self):
        response = client.get("/health")
        assert "dynamic_terms" in response.json()


# ═══════════════════════════════════════════════════════════════════════
# POST /analyze
# ═══════════════════════════════════════════════════════════════════════
class TestAnalyzeEndpoint:

    def test_basic_request_returns_200(self):
        response = client.post("/analyze", json={
            "title": "Senior Python Developer",
            "description": "We use Python, AWS and Docker",
            "location": "Remote",
            "work_from_home": False
        })
        assert response.status_code == 200

    def test_response_has_required_fields(self):
        response = client.post("/analyze", json={
            "title": "Python Developer",
            "description": "Python AWS Docker",
        })
        data = response.json()
        assert "tech_stack" in data
        assert "job_category" in data
        assert "seniority" in data
        assert "is_remote" in data

    def test_tech_stack_is_dict(self):
        response = client.post("/analyze", json={
            "title": "Python Developer",
            "description": "Python AWS Docker PostgreSQL",
        })
        assert isinstance(response.json()["tech_stack"], dict)

    def test_python_extracted(self):
        response = client.post("/analyze", json={
            "title": "Python Developer",
            "description": "Senior Python engineer needed",
        })
        tech_stack = response.json()["tech_stack"]
        all_techs = [t for techs in tech_stack.values() for t in techs]
        assert "python" in all_techs

    def test_aws_extracted(self):
        response = client.post("/analyze", json={
            "title": "Cloud Engineer",
            "description": "AWS cloud infrastructure management",
        })
        tech_stack = response.json()["tech_stack"]
        assert "aws" in tech_stack.get("cloud", [])

    def test_k8s_alias_works(self):
        response = client.post("/analyze", json={
            "title": "DevOps Engineer",
            "description": "k8s cluster management",
        })
        tech_stack = response.json()["tech_stack"]
        assert "kubernetes" in tech_stack.get("tool", [])

    def test_senior_seniority(self):
        response = client.post("/analyze", json={
            "title": "Senior Software Engineer",
            "description": "Python development",
        })
        assert response.json()["seniority"] == "Senior"

    def test_junior_seniority(self):
        response = client.post("/analyze", json={
            "title": "Junior Python Developer",
            "description": "Entry level position",
        })
        assert response.json()["seniority"] == "Junior"

    def test_remote_detection_from_location(self):
        response = client.post("/analyze", json={
            "title": "Python Developer",
            "description": "Python development",
            "location": "Remote",
            "work_from_home": False
        })
        assert response.json()["is_remote"] is True

    def test_remote_detection_from_wfh(self):
        response = client.post("/analyze", json={
            "title": "Python Developer",
            "description": "Python development",
            "location": "New York, NY",
            "work_from_home": True
        })
        assert response.json()["is_remote"] is True

    def test_not_remote(self):
        response = client.post("/analyze", json={
            "title": "Python Developer",
            "description": "Python development",
            "location": "New York, NY",
            "work_from_home": False
        })
        assert response.json()["is_remote"] is False

    def test_ml_ai_category(self):
        response = client.post("/analyze", json={
            "title": "Machine Learning Engineer",
            "description": "ML model development",
        })
        assert response.json()["job_category"] == "ML/AI"

    def test_devops_category(self):
        response = client.post("/analyze", json={
            "title": "DevOps Engineer",
            "description": "CI/CD pipeline management",
        })
        assert response.json()["job_category"] == "DevOps"

    def test_empty_description(self):
        response = client.post("/analyze", json={
            "title": "Python Developer",
            "description": "",
        })
        assert response.status_code == 200

    def test_missing_description_defaults(self):
        response = client.post("/analyze", json={
            "title": "Python Developer",
        })
        assert response.status_code == 200

    def test_multiple_tech_categories(self):
        response = client.post("/analyze", json={
            "title": "Full Stack Developer",
            "description": "Python AWS Docker PostgreSQL React TypeScript",
        })
        tech_stack = response.json()["tech_stack"]
        assert len(tech_stack) > 1  # Birden fazla kategori olmalı

    def test_spell_correction_in_description(self):
        response = client.post("/analyze", json={
            "title": "DevOps Engineer",
            "description": "kubernates cluster management",
        })
        tech_stack = response.json()["tech_stack"]
        assert "kubernetes" in tech_stack.get("tool", [])

    def test_turkish_title_category(self):
        response = client.post("/analyze", json={
            "title": "Yazılım Mühendisi",
            "description": "Python development",
        })
        assert response.json()["job_category"] == "Backend"

    def test_turkish_seniority(self):
        response = client.post("/analyze", json={
            "title": "Kıdemli Python Geliştirici",
            "description": "Python development",
        })
        assert response.json()["seniority"] == "Senior"


# ═══════════════════════════════════════════════════════════════════════
# POST /analyze-batch
# ═══════════════════════════════════════════════════════════════════════
class TestAnalyzeBatchEndpoint:

    def test_batch_returns_200(self):
        response = client.post("/analyze-batch", json={
            "jobs": [
                {"title": "Python Developer", "description": "Python AWS"},
                {"title": "Java Engineer", "description": "Java Spring Boot"},
            ]
        })
        assert response.status_code == 200

    def test_batch_returns_correct_count(self):
        response = client.post("/analyze-batch", json={
            "jobs": [
                {"title": "Python Developer", "description": "Python"},
                {"title": "Java Engineer", "description": "Java"},
                {"title": "DevOps Engineer", "description": "Docker Kubernetes"},
            ]
        })
        assert len(response.json()["results"]) == 3

    def test_batch_each_result_has_fields(self):
        response = client.post("/analyze-batch", json={
            "jobs": [
                {"title": "Python Developer", "description": "Python AWS"},
            ]
        })
        result = response.json()["results"][0]
        assert "tech_stack" in result
        assert "job_category" in result
        assert "seniority" in result
        assert "is_remote" in result

    def test_empty_batch(self):
        response = client.post("/analyze-batch", json={"jobs": []})
        assert response.status_code == 200
        assert response.json()["results"] == []

    def test_batch_independent_results(self):
        response = client.post("/analyze-batch", json={
            "jobs": [
                {"title": "Senior Python Developer", "description": "Python AWS"},
                {"title": "Junior Java Engineer", "description": "Java Spring"},
            ]
        })
        results = response.json()["results"]
        assert results[0]["seniority"] == "Senior"
        assert results[1]["seniority"] == "Junior"


# ═══════════════════════════════════════════════════════════════════════
# POST /add-tech-terms
# ═══════════════════════════════════════════════════════════════════════
class TestAddTechTermsEndpoint:

    @patch("job_analyzer.psycopg2.connect")
    def test_add_terms_returns_200(self, mock_connect):
        mock_conn = MagicMock()
        mock_cur = MagicMock()
        mock_connect.return_value = mock_conn
        mock_conn.cursor.return_value = mock_cur

        response = client.post("/add-tech-terms", json={
            "terms": ["NewTechTool"],
            "category": "tool"
        })
        assert response.status_code == 200

    @patch("job_analyzer.psycopg2.connect")
    def test_add_terms_response_has_added_count(self, mock_connect):
        mock_conn = MagicMock()
        mock_cur = MagicMock()
        mock_connect.return_value = mock_conn
        mock_conn.cursor.return_value = mock_cur

        response = client.post("/add-tech-terms", json={
            "terms": ["Tool1", "Tool2", "Tool3"],
            "category": "tool"
        })
        data = response.json()
        assert data.get("added") == 3

    def test_added_term_extractable(self):
        from ontology import add_to_ontology
        add_to_ontology("supertestdb999", "supertestdb999", "database")

        response = client.post("/analyze", json={
            "title": "Database Engineer",
            "description": "experience with supertestdb999",
        })
        tech_stack = response.json()["tech_stack"]
        all_techs = [t for techs in tech_stack.values() for t in techs]
        assert "supertestdb999" in all_techs
