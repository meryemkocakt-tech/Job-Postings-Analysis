"""
test_extractor.py
=================
extractor.py içindeki fonksiyonlar için test case'ler:
  - extract_tech_stack()
  - extract_category()
  - extract_seniority()
  - extract_is_remote()
"""

import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'fastapi-analyzer'))

import pytest
from extractor import (
    extract_tech_stack,
    extract_category,
    extract_seniority,
    extract_is_remote,
)


# ═══════════════════════════════════════════════════════════════════════
# extract_tech_stack
# ═══════════════════════════════════════════════════════════════════════
class TestExtractTechStack:

    # ── Temel extraction ────────────────────────────────────────────────
    def test_python_detected(self):
        result = extract_tech_stack("Senior Python developer needed")
        assert "python" in result.get("language", [])

    def test_aws_detected(self):
        result = extract_tech_stack("Deploy on AWS cloud platform")
        assert "aws" in result.get("cloud", [])

    def test_docker_detected(self):
        result = extract_tech_stack("Docker and Kubernetes experience required")
        assert "docker" in result.get("tool", [])

    def test_postgresql_detected(self):
        result = extract_tech_stack("PostgreSQL database management")
        assert "postgresql" in result.get("database", [])

    def test_react_detected(self):
        result = extract_tech_stack("Frontend with React and TypeScript")
        assert "react" in result.get("framework", [])

    # ── Alias normalizasyonu ─────────────────────────────────────────────
    def test_k8s_alias(self):
        result = extract_tech_stack("k8s orchestration experience")
        assert "kubernetes" in result.get("tool", [])

    def test_reactjs_alias(self):
        result = extract_tech_stack("ReactJS developer with 3 years experience")
        assert "react" in result.get("framework", [])

    def test_nodejs_alias(self):
        result = extract_tech_stack("Node.js backend development")
        assert "nodejs" in result.get("framework", [])

    def test_pyspark_alias(self):
        result = extract_tech_stack("PySpark data processing")
        assert "spark" in result.get("tool", [])

    def test_postgres_alias(self):
        result = extract_tech_stack("postgres database")
        assert "postgresql" in result.get("database", [])

    def test_tf_alias(self):
        result = extract_tech_stack("TF model training pipeline")
        assert "tensorflow" in result.get("framework", [])

    def test_ec2_alias(self):
        result = extract_tech_stack("EC2 instances on AWS")
        assert "aws" in result.get("cloud", [])

    def test_dotnet_alias(self):
        result = extract_tech_stack(".NET framework experience")
        assert "csharp" in result.get("language", [])

    def test_sklearn_alias(self):
        result = extract_tech_stack("scikit-learn model training")
        assert "sklearn" in result.get("framework", [])

    # ── Multi-word term extraction ────────────────────────────────────────
    def test_machine_learning_extracted(self):
        result = extract_tech_stack("machine learning engineer position")
        assert "machine_learning" in result.get("concept", [])

    def test_deep_learning_extracted(self):
        result = extract_tech_stack("deep learning with PyTorch")
        assert "deep_learning" in result.get("concept", [])

    def test_rest_api_extracted(self):
        result = extract_tech_stack("Build REST API services")
        assert "rest_api" in result.get("concept", [])

    def test_ci_cd_extracted(self):
        result = extract_tech_stack("CI/CD pipeline with Jenkins")
        assert "ci_cd" in result.get("concept", [])

    # ── Kategorize çıktı ─────────────────────────────────────────────────
    def test_output_has_categories(self):
        result = extract_tech_stack("Python AWS Docker PostgreSQL React")
        assert isinstance(result, dict)
        for category, skills in result.items():
            assert isinstance(skills, list)

    def test_multiple_categories(self):
        result = extract_tech_stack("Python developer with AWS, Docker and PostgreSQL")
        categories = set(result.keys())
        assert "language" in categories
        assert "cloud" in categories
        assert "tool" in categories
        assert "database" in categories

    # ── Spell correction entegrasyon ─────────────────────────────────────
    def test_kubernates_typo_corrected(self):
        result = extract_tech_stack("kubernates cluster management")
        assert "kubernetes" in result.get("tool", [])

    def test_case_insensitive(self):
        result1 = extract_tech_stack("PYTHON developer")
        result2 = extract_tech_stack("python developer")
        assert result1 == result2

    # ── Edge cases ───────────────────────────────────────────────────────
    def test_empty_text(self):
        result = extract_tech_stack("")
        assert result == {}

    def test_no_tech_terms(self):
        result = extract_tech_stack("Looking for a motivated team player")
        assert result == {}

    def test_duplicate_not_repeated(self):
        result = extract_tech_stack("Python Python Python developer")
        langs = result.get("language", [])
        assert langs.count("python") == 1

    def test_overlap_prevention(self):
        # "apache spark" ve "spark" aynı anda yakalanmamalı
        result = extract_tech_stack("apache spark data processing")
        tools = result.get("tool", [])
        assert tools.count("spark") == 1


# ═══════════════════════════════════════════════════════════════════════
# extract_category
# ═══════════════════════════════════════════════════════════════════════
class TestExtractCategory:

    def test_backend_python_developer(self):
        assert extract_category("Senior Python Developer") == "Backend"

    def test_backend_java_developer(self):
        assert extract_category("Java Backend Engineer") == "Backend"

    def test_frontend_react(self):
        assert extract_category("React Frontend Developer") == "Frontend"

    def test_frontend_ui(self):
        assert extract_category("UI Engineer") == "Frontend"

    def test_fullstack(self):
        assert extract_category("Full Stack Developer") == "Fullstack"

    def test_fullstack_hyphen(self):
        assert extract_category("Full-Stack Engineer") == "Fullstack"

    def test_devops(self):
        assert extract_category("DevOps Engineer") == "DevOps"

    def test_sre(self):
        assert extract_category("Site Reliability Engineer SRE") == "DevOps"

    def test_ml_ai(self):
        assert extract_category("Machine Learning Engineer") == "ML/AI"

    def test_data_scientist(self):
        assert extract_category("Data Scientist") == "ML/AI"

    def test_data_analyst(self):
        assert extract_category("Data Analyst") == "Data"

    def test_data_engineer(self):
        assert extract_category("Data Engineer") == "Data"

    def test_mobile_android(self):
        assert extract_category("Android Developer") == "Mobile"

    def test_mobile_ios(self):
        assert extract_category("iOS Developer") == "Mobile"

    def test_security(self):
        assert extract_category("Cybersecurity Engineer") == "Security"

    def test_qa(self):
        assert extract_category("QA Engineer") == "QA"

    def test_product_manager(self):
        assert extract_category("Product Manager") == "Product"

    def test_hardware(self):
        assert extract_category("Embedded Systems Engineer") == "Hardware"

    def test_other(self):
        assert extract_category("Registered Nurse") == "Other"

    def test_case_insensitive(self):
        assert extract_category("SENIOR PYTHON DEVELOPER") == "Backend"

    # ── Türkçe title'lar ─────────────────────────────────────────────────
    def test_turkish_yazilim_muhendisi(self):
        assert extract_category("Yazılım Mühendisi") == "Backend"

    def test_turkish_veri_analisti(self):
        assert extract_category("Veri Analisti") == "Data"

    def test_turkish_yapay_zeka(self):
        assert extract_category("Yapay Zeka Mühendisi") == "ML/AI"

    def test_turkish_guvenlik(self):
        assert extract_category("Siber Güvenlik Uzmanı") == "Security"


# ═══════════════════════════════════════════════════════════════════════
# extract_seniority
# ═══════════════════════════════════════════════════════════════════════
class TestExtractSeniority:

    def test_senior(self):
        assert extract_seniority("Senior Python Developer") == "Senior"

    def test_senior_sr(self):
        assert extract_seniority("Sr. Software Engineer") == "Senior"

    def test_junior(self):
        assert extract_seniority("Junior Frontend Developer") == "Junior"

    def test_junior_jr(self):
        assert extract_seniority("Jr. Python Developer") == "Junior"

    def test_entry_level(self):
        assert extract_seniority("Entry Level Software Engineer") == "Junior"

    def test_intern(self):
        assert extract_seniority("Software Engineering Intern") == "Intern"

    def test_internship(self):
        assert extract_seniority("Python Internship Position") == "Intern"

    def test_lead(self):
        assert extract_seniority("Lead Software Engineer") == "Lead"

    def test_principal(self):
        assert extract_seniority("Principal Engineer") == "Lead"

    def test_architect(self):
        assert extract_seniority("Solution Architect") == "Lead"

    def test_manager(self):
        assert extract_seniority("Engineering Manager") == "Manager"

    def test_director(self):
        assert extract_seniority("Director of Engineering") == "Manager"

    def test_mid_default(self):
        assert extract_seniority("Python Developer") == "Mid"

    def test_case_insensitive(self):
        assert extract_seniority("SENIOR DEVELOPER") == "Senior"

    # ── Türkçe seniority ─────────────────────────────────────────────────
    def test_turkish_kidemli(self):
        assert extract_seniority("Kıdemli Yazılım Mühendisi") == "Senior"

    def test_turkish_stajyer(self):
        assert extract_seniority("Yazılım Stajyeri") == "Intern"

    def test_turkish_yonetici(self):
        assert extract_seniority("Yazılım Yöneticisi") == "Manager"


# ═══════════════════════════════════════════════════════════════════════
# extract_is_remote
# ═══════════════════════════════════════════════════════════════════════
class TestExtractIsRemote:

    def test_work_from_home_true(self):
        assert extract_is_remote(True, "New York, NY") is True

    def test_work_from_home_false_no_remote(self):
        assert extract_is_remote(False, "New York, NY") is False

    def test_remote_in_location(self):
        assert extract_is_remote(False, "Remote") is True

    def test_remote_lowercase_in_location(self):
        assert extract_is_remote(False, "remote") is True

    def test_remote_mixed_case(self):
        assert extract_is_remote(False, "REMOTE") is True

    def test_remote_in_longer_location(self):
        assert extract_is_remote(False, "Remote - USA") is True

    def test_empty_location(self):
        assert extract_is_remote(False, "") is False

    def test_none_location(self):
        assert extract_is_remote(False, None) is False

    def test_both_true(self):
        assert extract_is_remote(True, "Remote") is True

    def test_hybrid_not_remote(self):
        assert extract_is_remote(False, "New York - Hybrid") is False
