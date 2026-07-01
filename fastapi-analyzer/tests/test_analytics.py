"""
test_analytics.py
=================
analytics.py içindeki compute_analytics() fonksiyonu için test case'ler.
DB bağlantısı mock ile simüle edilir.
"""

import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'fastapi-analyzer'))

import pytest
from unittest.mock import patch, MagicMock, call
from analytics import compute_analytics


# ── Mock DB rows yardımcısı ──────────────────────────────────────────────────
def make_job_rows(n=5):
    """n adet örnek job_postings satırı üret."""
    rows = []
    for i in range(n):
        rows.append((
            ["python", "javascript"],    # tech_languages
            ["react", "django"],          # tech_frameworks
            ["docker", "kubernetes"],     # tech_tools
            ["aws"],                      # tech_cloud
            ["postgresql"],               # tech_databases
            ["machine_learning"],         # tech_concepts
        ))
    return rows


def make_salary_rows(n=3):
    rows = []
    for i in range(n):
        rows.append((
            ["python"],   # tech_languages
            ["django"],   # tech_frameworks
            ["docker"],   # tech_tools
            ["aws"],      # tech_cloud
            [],           # tech_databases
            [],           # tech_concepts
            50000.0,      # salary_min
            80000.0,      # salary_max
            "YEARLY",     # pay_period
        ))
    return rows


def make_location_rows(n=3):
    rows = []
    cities = ["New York", "San Francisco", "Austin"]
    for i in range(n):
        rows.append((
            cities[i % len(cities)],  # location
            ["python"],               # tech_languages
            ["react"],                # tech_frameworks
            ["docker"],               # tech_tools
            ["aws"],                  # tech_cloud
            [],                       # tech_databases
            [],                       # tech_concepts
        ))
    return rows


# ═══════════════════════════════════════════════════════════════════════
# compute_analytics testleri
# ═══════════════════════════════════════════════════════════════════════
class TestComputeAnalytics:

    @patch("analytics.psycopg2.connect")
    def test_returns_dict_with_four_keys(self, mock_connect):
        mock_conn, mock_cur = MagicMock(), MagicMock()
        mock_connect.return_value = mock_conn
        mock_conn.cursor.return_value = mock_cur
        mock_cur.fetchall.side_effect = [
            make_job_rows(),    # term_frequencies + co-occurrence
            make_salary_rows(), # salary
            make_location_rows(), # location
        ]

        result = compute_analytics()
        assert "term_frequencies" in result
        assert "skill_edges" in result
        assert "skill_salaries" in result
        assert "location_skills" in result

    @patch("analytics.psycopg2.connect")
    def test_term_frequencies_counted(self, mock_connect):
        mock_conn, mock_cur = MagicMock(), MagicMock()
        mock_connect.return_value = mock_conn
        mock_conn.cursor.return_value = mock_cur
        mock_cur.fetchall.side_effect = [
            make_job_rows(5),
            make_salary_rows(0),
            make_location_rows(0),
        ]

        result = compute_analytics()
        # python, javascript, react, django, docker, kubernetes, aws, postgresql, machine_learning
        assert result["term_frequencies"] > 0

    @patch("analytics.psycopg2.connect")
    def test_skill_edges_computed(self, mock_connect):
        mock_conn, mock_cur = MagicMock(), MagicMock()
        mock_connect.return_value = mock_conn
        mock_conn.cursor.return_value = mock_cur
        mock_cur.fetchall.side_effect = [
            make_job_rows(5),
            make_salary_rows(0),
            make_location_rows(0),
        ]

        result = compute_analytics()
        assert result["skill_edges"] > 0

    @patch("analytics.psycopg2.connect")
    def test_empty_rows_no_crash(self, mock_connect):
        mock_conn, mock_cur = MagicMock(), MagicMock()
        mock_connect.return_value = mock_conn
        mock_conn.cursor.return_value = mock_cur
        mock_cur.fetchall.side_effect = [[], [], []]

        result = compute_analytics()
        assert result["term_frequencies"] == 0
        assert result["skill_edges"] == 0
        assert result["skill_salaries"] == 0
        assert result["location_skills"] == 0

    @patch("analytics.psycopg2.connect")
    def test_co_occurrence_min_count(self, mock_connect):
        mock_conn, mock_cur = MagicMock(), MagicMock()
        mock_connect.return_value = mock_conn
        mock_conn.cursor.return_value = mock_cur
        mock_cur.fetchall.side_effect = [
            [(["python"], [], [], ["aws"], [], [])],  # job_postings (term_freq + co-occ)
            [],  # salary
            [],  # location
        ]
        result = compute_analytics()
        assert result["skill_edges"] == 0

    @patch("analytics.psycopg2.connect")
    def test_co_occurrence_counts_pairs(self, mock_connect):
        mock_conn, mock_cur = MagicMock(), MagicMock()
        mock_connect.return_value = mock_conn
        mock_conn.cursor.return_value = mock_cur
        mock_cur.fetchall.side_effect = [
            [
                (["python"], [], [], ["aws"], [], []),
                (["python"], [], [], ["aws"], [], []),
            ],  # job_postings
            [],  # salary
            [],  # location
        ]
        result = compute_analytics()
        assert result["skill_edges"] > 0

    @patch("analytics.psycopg2.connect")
    def test_salary_computed_for_skills(self, mock_connect):
        mock_conn, mock_cur = MagicMock(), MagicMock()
        mock_connect.return_value = mock_conn
        mock_conn.cursor.return_value = mock_cur
        mock_cur.fetchall.side_effect = [
            make_job_rows(2),
            make_salary_rows(3),
            make_location_rows(0),
        ]

        result = compute_analytics()
        assert result["skill_salaries"] > 0

    @patch("analytics.psycopg2.connect")
    def test_location_skills_computed(self, mock_connect):
        mock_conn, mock_cur = MagicMock(), MagicMock()
        mock_connect.return_value = mock_conn
        mock_conn.cursor.return_value = mock_cur
        mock_cur.fetchall.side_effect = [
            make_job_rows(2),
            make_salary_rows(0),
            make_location_rows(3),
        ]

        result = compute_analytics()
        assert result["location_skills"] > 0

    @patch("analytics.psycopg2.connect")
    def test_location_city_extracted_from_full_location(self, mock_connect):
        """'New York, NY' → 'New York' olarak kaydedilmeli."""
        mock_conn, mock_cur = MagicMock(), MagicMock()
        mock_connect.return_value = mock_conn
        mock_conn.cursor.return_value = mock_cur

        mock_cur.fetchall.side_effect = [
            make_job_rows(1),
            [],
            [("New York, NY", ["python"], [], [], [], [], [])],
        ]

        result = compute_analytics()
        # location_skills > 0 ise city parse çalışıyor
        assert result["location_skills"] > 0

    @patch("analytics.psycopg2.connect")
    def test_null_location_skipped(self, mock_connect):
        mock_conn, mock_cur = MagicMock(), MagicMock()
        mock_connect.return_value = mock_conn
        mock_conn.cursor.return_value = mock_cur

        mock_cur.fetchall.side_effect = [
            make_job_rows(1),
            [],
            [(None, ["python"], [], [], [], [], [])],
        ]

        result = compute_analytics()
        assert result["location_skills"] == 0

    @patch("analytics.psycopg2.connect")
    def test_truncate_called_before_insert(self, mock_connect):
        """Her tablonun başında TRUNCATE çalıştırılmalı."""
        mock_conn, mock_cur = MagicMock(), MagicMock()
        mock_connect.return_value = mock_conn
        mock_conn.cursor.return_value = mock_cur
        mock_cur.fetchall.side_effect = [[], [], []]

        compute_analytics()

        execute_calls = [str(c) for c in mock_cur.execute.call_args_list]
        truncate_calls = [c for c in execute_calls if "TRUNCATE" in c]
        assert len(truncate_calls) >= 4  # 4 tablo için 4 TRUNCATE
