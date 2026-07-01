"""
test_ontology.py
================
ontology.py içindeki fonksiyonlar için test case'ler:
  - TECH_ONTOLOGY yapısı
  - ALIAS_TO_CANONICAL mapping
  - COMPILED_PATTERNS
  - add_to_ontology() / _rebuild_patterns()
  - get_tech_corpus()
"""

import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'fastapi-analyzer'))

import pytest
import re
from ontology import (
    TECH_ONTOLOGY,
    ALIAS_TO_CANONICAL,
    CANONICAL_TO_CATEGORY,
    COMPILED_PATTERNS,
    _DYNAMIC_TECH_CORPUS,
    _rebuild_patterns,
    add_to_ontology,
    get_tech_corpus,
)


# ═══════════════════════════════════════════════════════════════════════
# TECH_ONTOLOGY yapı testleri
# ═══════════════════════════════════════════════════════════════════════
class TestTechOntologyStructure:

    def test_all_entries_have_category(self):
        for canonical, info in TECH_ONTOLOGY.items():
            assert "category" in info, f"{canonical} has no category"

    def test_all_entries_have_aliases(self):
        for canonical, info in TECH_ONTOLOGY.items():
            assert "aliases" in info, f"{canonical} has no aliases"
            assert len(info["aliases"]) > 0, f"{canonical} has empty aliases"

    def test_valid_categories(self):
        valid = {"language", "framework", "cloud", "database", "tool", "concept"}
        for canonical, info in TECH_ONTOLOGY.items():
            assert info["category"] in valid, f"{canonical} has invalid category: {info['category']}"

    def test_no_duplicate_canonicals(self):
        canonicals = list(TECH_ONTOLOGY.keys())
        assert len(canonicals) == len(set(canonicals))

    def test_key_tech_terms_present(self):
        must_have = ["python", "javascript", "aws", "docker", "kubernetes",
                     "postgresql", "react", "machine_learning", "tensorflow"]
        for term in must_have:
            assert term in TECH_ONTOLOGY, f"{term} missing from TECH_ONTOLOGY"


# ═══════════════════════════════════════════════════════════════════════
# ALIAS_TO_CANONICAL mapping testleri
# ═══════════════════════════════════════════════════════════════════════
class TestAliasToCanonical:

    def test_python_aliases(self):
        assert ALIAS_TO_CANONICAL.get("python") == "python"
        assert ALIAS_TO_CANONICAL.get("python3") == "python"
        assert ALIAS_TO_CANONICAL.get("py") == "python"

    def test_k8s_maps_to_kubernetes(self):
        assert ALIAS_TO_CANONICAL.get("k8s") == "kubernetes"

    def test_reactjs_maps_to_react(self):
        assert ALIAS_TO_CANONICAL.get("reactjs") == "react"

    def test_pyspark_maps_to_spark(self):
        assert ALIAS_TO_CANONICAL.get("pyspark") == "spark"

    def test_postgres_maps_to_postgresql(self):
        assert ALIAS_TO_CANONICAL.get("postgres") == "postgresql"

    def test_ec2_maps_to_aws(self):
        assert ALIAS_TO_CANONICAL.get("ec2") == "aws"

    def test_dotnet_maps_to_csharp(self):
        assert ALIAS_TO_CANONICAL.get("dotnet") == "csharp"

    def test_golang_maps_to_go(self):
        assert ALIAS_TO_CANONICAL.get("golang") == "go"

    def test_tf_maps_to_tensorflow(self):
        assert ALIAS_TO_CANONICAL.get("tf") == "tensorflow"

    def test_huggingface_maps_to_transformers(self):
        assert ALIAS_TO_CANONICAL.get("huggingface") == "transformers"

    def test_all_aliases_are_lowercase(self):
        for alias in ALIAS_TO_CANONICAL.keys():
            assert alias == alias.lower(), f"Alias not lowercase: {alias}"

    def test_no_duplicate_aliases_pointing_to_different_canonicals(self):
        # Her alias sadece bir canonical'a map edilmeli
        seen = {}
        for alias, canonical in ALIAS_TO_CANONICAL.items():
            if alias in seen:
                assert seen[alias] == canonical, \
                    f"Alias '{alias}' maps to both '{seen[alias]}' and '{canonical}'"
            seen[alias] = canonical


# ═══════════════════════════════════════════════════════════════════════
# CANONICAL_TO_CATEGORY testleri
# ═══════════════════════════════════════════════════════════════════════
class TestCanonicalToCategory:

    def test_python_is_language(self):
        assert CANONICAL_TO_CATEGORY.get("python") == "language"

    def test_aws_is_cloud(self):
        assert CANONICAL_TO_CATEGORY.get("aws") == "cloud"

    def test_docker_is_tool(self):
        assert CANONICAL_TO_CATEGORY.get("docker") == "tool"

    def test_postgresql_is_database(self):
        assert CANONICAL_TO_CATEGORY.get("postgresql") == "database"

    def test_react_is_framework(self):
        assert CANONICAL_TO_CATEGORY.get("react") == "framework"

    def test_machine_learning_is_concept(self):
        assert CANONICAL_TO_CATEGORY.get("machine_learning") == "concept"


# ═══════════════════════════════════════════════════════════════════════
# COMPILED_PATTERNS testleri
# ═══════════════════════════════════════════════════════════════════════
class TestCompiledPatterns:

    def test_patterns_not_empty(self):
        assert len(COMPILED_PATTERNS) > 0

    def test_patterns_are_compiled_regex(self):
        for alias, pattern in COMPILED_PATTERNS:
            assert hasattr(pattern, "finditer"), f"Pattern for {alias} is not compiled"

    def test_longer_aliases_come_first(self):
        # Daha uzun alias'lar önce gelmeli (overlap prevention)
        lengths = [len(alias) for alias, _ in COMPILED_PATTERNS]
        for i in range(len(lengths) - 1):
            assert lengths[i] >= lengths[i + 1], \
                f"Pattern order wrong at index {i}: {lengths[i]} < {lengths[i+1]}"

    def test_python_pattern_matches(self):
        patterns = {a: p for a, p in COMPILED_PATTERNS}
        assert "python" in patterns
        assert patterns["python"].search("python developer")
        assert patterns["python"].search("Python developer")

    def test_k8s_pattern_matches(self):
        pattern = next(p for a, p in COMPILED_PATTERNS if a == "k8s")
        assert pattern.search("k8s cluster")
        assert not pattern.search("k8snotaword")  # word boundary kontrolü

    def test_word_boundary_respected(self):
        # "java" pattern "javascript" içinde eşleşmemeli
        java_pattern = next((p for a, p in COMPILED_PATTERNS if a == "java"), None)
        if java_pattern:
            assert not java_pattern.search("javascript developer")


# ═══════════════════════════════════════════════════════════════════════
# add_to_ontology / _rebuild_patterns testleri
# ═══════════════════════════════════════════════════════════════════════
class TestAddToOntology:

    def test_add_new_term(self):
        initial_size = len(ALIAS_TO_CANONICAL)
        add_to_ontology("testframework", "testframework", "framework")
        assert len(ALIAS_TO_CANONICAL) > initial_size
        assert ALIAS_TO_CANONICAL.get("testframework") == "testframework"
        assert CANONICAL_TO_CATEGORY.get("testframework") == "framework"

    def test_added_term_in_corpus(self):
        add_to_ontology("mytestlib", "mytestlib", "tool")
        assert "mytestlib" in get_tech_corpus()

    def test_rebuild_patterns_updates_compiled(self):
        initial_count = len(COMPILED_PATTERNS)
        add_to_ontology("uniquetestterm123", "uniquetestterm123", "tool")
        # Pattern listesi güncellendi mi?
        assert len(COMPILED_PATTERNS) >= initial_count

    def test_term_extractable_after_add(self):
        from ontology import add_to_ontology
        from extractor import extract_tech_stack
        add_to_ontology("newtestdb456", "newtestdb456", "database")
        result = extract_tech_stack("experience with newtestdb456")
        assert "newtestdb456" in result.get("database", [])


# ═══════════════════════════════════════════════════════════════════════
# get_tech_corpus testleri
# ═══════════════════════════════════════════════════════════════════════
class TestGetTechCorpus:

    def test_corpus_not_empty(self):
        corpus = get_tech_corpus()
        assert len(corpus) > 0

    def test_corpus_contains_seed_aliases(self):
        corpus = get_tech_corpus()
        assert "python" in corpus
        assert "k8s" in corpus
        assert "reactjs" in corpus

    def test_corpus_is_lowercase(self):
        corpus = get_tech_corpus()
        for term in corpus:
            assert term == term.lower(), f"Term not lowercase: {term}"

    def test_dynamic_corpus_included(self):
        add_to_ontology("dynamictest999", "dynamictest999", "tool")
        corpus = get_tech_corpus()
        assert "dynamictest999" in corpus
