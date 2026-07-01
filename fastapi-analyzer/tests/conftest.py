"""
conftest.py
===========
pytest konfigürasyonu ve shared fixture'lar.
"""

import sys
import os
import pytest

# fastapi-analyzer modüllerini import path'e ekle
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'fastapi-analyzer'))


@pytest.fixture(autouse=True)
def reset_caches():
    """Her test öncesi spell cache'i temizle."""
    from preprocessor import _spell_cache
    _spell_cache.clear()
    yield
    _spell_cache.clear()


@pytest.fixture
def sample_job_input():
    return {
        "title": "Senior Python Developer",
        "description": "We need a Python developer with AWS, Docker and PostgreSQL experience. Machine learning background preferred.",
        "location": "Remote",
        "work_from_home": False,
    }


@pytest.fixture
def sample_turkish_job_input():
    return {
        "title": "Kıdemli Yazılım Mühendisi",
        "description": "Python ve Django ile backend geliştirme yapacak mühendis arıyoruz.",
        "location": "İstanbul",
        "work_from_home": False,
    }


@pytest.fixture
def sample_tech_heavy_description():
    return (
        "We are looking for a full stack developer with expertise in Python, JavaScript, "
        "TypeScript, React, Node.js, Django, FastAPI, AWS, Azure, Docker, Kubernetes k8s, "
        "PostgreSQL, MongoDB, Redis, Kafka, Apache Spark, TensorFlow, PyTorch, "
        "CI/CD pipelines, and Agile methodologies."
    )
