"""
test_db_helpers.py
==================
db_helpers.py içindeki fonksiyonlar için test case'ler:
  - _insert_batch()
  - _save_dynamic_term()
  - _save_non_tech_term()
  - load_dynamic_terms()
"""

import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'fastapi-analyzer'))

import pytest
from unittest.mock import MagicMock, patch
from db_helpers import (
    _insert_batch,
    _save_dynamic_term,
    _save_non_tech_term,
    load_dynamic_terms,
)


# ── Örnek batch row ──────────────────────────────────────────────────────────
def make_row(title="Python Developer", company="TechCorp", location="Remote"):
    return (
        title, company, location,
        "Python developer needed",  # description
        50000.0, 80000.0,           # salary_min, salary_max
        "YEARLY",                   # pay_period
        False,                      # work_from_home
        "Full-time",                # schedule_type
        "Mid",                      # experience_level
        "Senior",                   # seniority
        ["python", "aws"],          # tech_stack
        ["python"],                 # tech_languages
        ["django"],                 # tech_frameworks
        ["docker"],                 # tech_tools
        ["aws"],                    # tech_cloud
        ["postgresql"],             # tech_databases
        ["machine_learning"],       # tech_concepts
        "Backend",                  # job_category
        True,                       # is_remote
        "2024-01-15",               # posted_at
        "python developer",         # role_query
        "linkedin",                 # source
        "https://example.com",      # apply_link
    )


# ═══════════════════════════════════════════════════════════════════════
# _insert_batch
# ═══════════════════════════════════════════════════════════════════════
class TestInsertBatch:

    def test_inserts_all_rows(self):
        mock_cur = MagicMock()
        batch = [make_row(f"Job {i}") for i in range(5)]
        count = _insert_batch(mock_cur, batch)
        assert count == 5
        assert mock_cur.execute.call_count == 5

    def test_empty_batch_returns_zero(self):
        mock_cur = MagicMock()
        count = _insert_batch(mock_cur, [])
        assert count == 0

    def test_single_row_inserted(self):
        mock_cur = MagicMock()
        count = _insert_batch(mock_cur, [make_row()])
        assert count == 1

    def test_exception_skipped_continues(self):
        """Bir satır hata verse bile diğerleri insert edilmeli."""
        mock_cur = MagicMock()
        mock_cur.execute.side_effect = [Exception("DB error"), None, None]
        batch = [make_row(f"Job {i}") for i in range(3)]
        count = _insert_batch(mock_cur, batch)
        # Hatalı satır atlandı, 2 başarılı
        assert count == 2

    def test_all_fail_returns_zero(self):
        mock_cur = MagicMock()
        mock_cur.execute.side_effect = Exception("DB error")
        batch = [make_row(f"Job {i}") for i in range(3)]
        count = _insert_batch(mock_cur, batch)
        assert count == 0

    def test_insert_uses_on_conflict_do_nothing(self):
        """ON CONFLICT DO NOTHING kullanılmalı."""
        mock_cur = MagicMock()
        _insert_batch(mock_cur, [make_row()])
        call_sql = str(mock_cur.execute.call_args)
        assert "ON CONFLICT" in call_sql
        assert "DO NOTHING" in call_sql

    def test_correct_number_of_params(self):
        """INSERT 24 kolon için 24 parametre olmalı."""
        mock_cur = MagicMock()
        _insert_batch(mock_cur, [make_row()])
        call_args = mock_cur.execute.call_args
        params = call_args[0][1]  # ikinci pozisyonel arg
        assert len(params) == 24


# ═══════════════════════════════════════════════════════════════════════
# _save_dynamic_term
# ═══════════════════════════════════════════════════════════════════════
class TestSaveDynamicTerm:

    def test_inserts_to_db(self):
        mock_cur = MagicMock()
        _save_dynamic_term(mock_cur, "Tableau", "tool")
        mock_cur.execute.assert_called_once()

    def test_adds_to_alias_canonical(self):
        from ontology import ALIAS_TO_CANONICAL
        mock_cur = MagicMock()
        _save_dynamic_term(mock_cur, "NewToolXYZ", "tool")
        assert "newtoolxyz" in ALIAS_TO_CANONICAL

    def test_adds_to_canonical_category(self):
        from ontology import CANONICAL_TO_CATEGORY
        mock_cur = MagicMock()
        _save_dynamic_term(mock_cur, "NewDBXYZ", "database")
        assert CANONICAL_TO_CATEGORY.get("newdbxyz") == "database"

    def test_adds_to_dynamic_corpus(self):
        from ontology import _DYNAMIC_TECH_CORPUS
        mock_cur = MagicMock()
        _save_dynamic_term(mock_cur, "SpecialFramework999", "framework")
        assert "specialframework999" in _DYNAMIC_TECH_CORPUS

    def test_spaces_replaced_with_underscores_in_canonical(self):
        from ontology import ALIAS_TO_CANONICAL
        mock_cur = MagicMock()
        _save_dynamic_term(mock_cur, "Power BI", "tool")
        assert ALIAS_TO_CANONICAL.get("power bi") == "power_bi"

    def test_default_category_is_tool(self):
        from ontology import CANONICAL_TO_CATEGORY
        mock_cur = MagicMock()
        _save_dynamic_term(mock_cur, "DefaultCatTool123")
        assert CANONICAL_TO_CATEGORY.get("defaultcattool123") == "tool"

    def test_on_conflict_update(self):
        """Aynı term tekrar eklenince occurrence_count artmalı."""
        mock_cur = MagicMock()
        _save_dynamic_term(mock_cur, "Tableau", "tool")
        call_sql = str(mock_cur.execute.call_args)
        assert "ON CONFLICT" in call_sql
        assert "occurrence_count" in call_sql


# ═══════════════════════════════════════════════════════════════════════
# _save_non_tech_term
# ═══════════════════════════════════════════════════════════════════════
class TestSaveNonTechTerm:

    def test_inserts_to_db(self):
        mock_cur = MagicMock()
        _save_non_tech_term(mock_cur, "FoodLion")
        mock_cur.execute.assert_called_once()

    def test_adds_to_non_tech_cache(self):
        from groq_classifier import _NON_TECH_CACHE
        mock_cur = MagicMock()
        _save_non_tech_term(mock_cur, "TestHospital")
        assert "testhospital" in _NON_TECH_CACHE

    def test_lowercase_in_cache(self):
        from groq_classifier import _NON_TECH_CACHE
        mock_cur = MagicMock()
        _save_non_tech_term(mock_cur, "UPPERCASE_COMPANY")
        assert "uppercase_company" in _NON_TECH_CACHE

    def test_on_conflict_do_nothing(self):
        mock_cur = MagicMock()
        _save_non_tech_term(mock_cur, "DuplicateCompany")
        call_sql = str(mock_cur.execute.call_args)
        assert "ON CONFLICT" in call_sql
        assert "DO NOTHING" in call_sql


# ═══════════════════════════════════════════════════════════════════════
# load_dynamic_terms
# ═══════════════════════════════════════════════════════════════════════
class TestLoadDynamicTerms:

    @patch("db_helpers.psycopg2.connect")
    def test_loads_dynamic_terms(self, mock_connect):
        mock_conn, mock_cur = MagicMock(), MagicMock()
        mock_connect.return_value = mock_conn
        mock_conn.cursor.return_value = mock_cur
        mock_cur.fetchall.side_effect = [
            [("Tableau", "tableau", "tool"), ("Power BI", "power_bi", "tool")],
            [],  # non_tech_terms
        ]

        load_dynamic_terms()

        from ontology import ALIAS_TO_CANONICAL
        assert "tableau" in ALIAS_TO_CANONICAL
        assert "power bi" in ALIAS_TO_CANONICAL

    @patch("db_helpers.psycopg2.connect")
    def test_loads_non_tech_terms(self, mock_connect):
        mock_conn, mock_cur = MagicMock(), MagicMock()
        mock_connect.return_value = mock_conn
        mock_conn.cursor.return_value = mock_cur
        mock_cur.fetchall.side_effect = [
            [],  # dynamic_tech_terms
            [("FoodLion",), ("Petco",)],
        ]

        load_dynamic_terms()

        from groq_classifier import _NON_TECH_CACHE
        assert "foodlion" in _NON_TECH_CACHE
        assert "petco" in _NON_TECH_CACHE

    @patch("db_helpers.psycopg2.connect")
    def test_db_error_does_not_crash(self, mock_connect):
        """DB bağlantı hatası server'ı çökerttmemeli."""
        mock_connect.side_effect = Exception("Connection refused")
        # Exception fırlatılmamalı
        load_dynamic_terms()

    @patch("db_helpers.psycopg2.connect")
    def test_empty_db_no_crash(self, mock_connect):
        mock_conn, mock_cur = MagicMock(), MagicMock()
        mock_connect.return_value = mock_conn
        mock_conn.cursor.return_value = mock_cur
        mock_cur.fetchall.side_effect = [[], []]
        load_dynamic_terms()  # Exception olmamalı

    @patch("db_helpers.psycopg2.connect")
    def test_seed_dict_category_preserved(self, mock_connect):
        """DB'deki dynamic term, seed dict'teki canonical'ın category'sini ezmemeli."""
        mock_conn, mock_cur = MagicMock(), MagicMock()
        mock_connect.return_value = mock_conn
        mock_conn.cursor.return_value = mock_cur
        # python seed dict'te language, DB'de tool olarak gelsin
        mock_cur.fetchall.side_effect = [
            [("python", "python", "tool")],
            [],
        ]

        load_dynamic_terms()

        from ontology import CANONICAL_TO_CATEGORY
        # Seed dict'teki "language" korunmalı
        assert CANONICAL_TO_CATEGORY.get("python") == "language"
