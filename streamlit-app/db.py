import psycopg2
import streamlit as st

DB_CONFIG = {
    "host": "postgres",
    "port": 5432,
    "database": "jobsdb",
    "user": "n8n",
    "password": "n8npassword"
}

import requests

def get_usd_rate():
    try:
        response = requests.get("https://open.er-api.com/v6/latest/USD", timeout=5)
        return response.json()["rates"]["TRY"]
    except:
        return 45.5  # fallback rate



@st.cache_data(ttl=3600)
def get_term_frequencies():
    conn = psycopg2.connect(**DB_CONFIG)
    cur = conn.cursor()
    cur.execute("SELECT skill, count FROM term_frequencies ORDER BY count DESC")
    rows = cur.fetchall()
    cur.close()
    conn.close()
    if not rows:
        return {}
    return {row[0].replace("_", " ").title(): row[1] for row in rows}

@st.cache_data(ttl=3600)
def get_skill_edges():
    conn = psycopg2.connect(**DB_CONFIG)
    cur = conn.cursor()
    cur.execute("SELECT skill_a, skill_b, co_occurrence FROM skill_edges ORDER BY co_occurrence DESC")
    rows = cur.fetchall()
    cur.close()
    conn.close()
    if not rows:
        return []
    return [(r[0].replace("_", " ").title(), r[1].replace("_", " ").title(), r[2]) for r in rows]

@st.cache_data(ttl=3600)
def get_categories():
    conn = psycopg2.connect(**DB_CONFIG)
    cur = conn.cursor()
    cur.execute("SELECT skill, category FROM term_frequencies")
    rows = cur.fetchall()
    cur.close()
    conn.close()
    cat_map = {
        "language": "Language",
        "framework": "Framework",
        "tool": "DevOps",
        "cloud": "Cloud",
        "database": "Database",
        "concept": "Concept"
    }
    if not rows:
        return {}
    return {row[0].replace("_", " ").title(): cat_map.get(row[1], "Other") for row in rows}

@st.cache_data(ttl=3600)
def get_skill_salaries():
    conn = psycopg2.connect(**DB_CONFIG)
    cur = conn.cursor()
    cur.execute("SELECT skill, avg_salary_min, avg_salary_max FROM skill_salaries WHERE avg_salary_min IS NOT NULL")
    rows = cur.fetchall()
    cur.close()
    conn.close()
    result = {}
    if not rows:
        return {}
    
    dollar_rate = get_usd_rate()

    for row in rows:
        skill = row[0].replace("_", " ").title()
        avg = ((row[1] or 0) + (row[2] or 0)) / 2
        result[skill] = {"tr": int(float(avg) * dollar_rate), "global": int(avg)}
    return result

@st.cache_data(ttl=3600)
def get_total_postings():
    conn = psycopg2.connect(**DB_CONFIG)
    cur = conn.cursor()
    cur.execute("SELECT COUNT(DISTINCT id) FROM job_postings")
    count = cur.fetchone()[0]
    cur.close()
    conn.close()
    return count

@st.cache_data(ttl=3600)
def get_location_skills(top_n_cities: int = 6, top_n_skills: int = 10):
    """
    location_skills tablosundan en popüler şehirleri ve
    her şehirdeki en çok istenen skill'leri çeker.
    Returns: {city: {skill: count, ...}, ...}
    """
    conn = psycopg2.connect(**DB_CONFIG)
    cur = conn.cursor()

    # En fazla skill çeşidine / toplam ilana sahip şehirler
    cur.execute("""
        SELECT location, SUM(count) AS total
        FROM location_skills
        WHERE location IS NOT NULL AND location != ''
        GROUP BY location
        ORDER BY total DESC
        LIMIT %s
    """, (top_n_cities,))
    top_cities = [row[0] for row in cur.fetchall()]

    if not top_cities:
        cur.close()
        conn.close()
        return {}

    result = {}
    for city in top_cities:
        cur.execute("""
            SELECT skill, count
            FROM location_skills
            WHERE location = %s
            ORDER BY count DESC
            LIMIT %s
        """, (city, top_n_skills))
        rows = cur.fetchall()
        if rows:
            result[city] = {
                row[0].replace("_", " ").title(): row[1]
                for row in rows
            }

    cur.close()
    conn.close()
    return result
