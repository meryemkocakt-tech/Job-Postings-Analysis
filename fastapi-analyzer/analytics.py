"""
analytics.py
============
DB'deki job_postings tablosundan analitik tablolar hesaplar:
  1. term_frequencies   — skill başına ilan sayısı
  2. skill_edges        — co-occurrence matrix
  3. skill_salaries     — skill başına ortalama maaş
  4. location_skills    — şehir x skill dağılımı
"""

import psycopg2
from config import DB_CONFIG


def compute_analytics() -> dict:
    conn = psycopg2.connect(**DB_CONFIG)
    cur = conn.cursor()

    # ── 1. term_frequencies ──────────────────────────────────────────────────
    print("[1/4] Computing term frequencies...")
    cur.execute(
        "SELECT tech_languages, tech_frameworks, tech_tools, tech_cloud, "
        "tech_databases, tech_concepts FROM job_postings"
    )
    rows = cur.fetchall()

    skill_counts: dict = {}
    for row in rows:
        for col_idx, category in enumerate(
            ["language", "framework", "tool", "cloud", "database", "concept"]
        ):
            arr = row[col_idx]
            if not arr:
                continue
            for skill in arr:
                if skill not in skill_counts:
                    skill_counts[skill] = {"count": 0, "category": category}
                skill_counts[skill]["count"] += 1

    cur.execute("TRUNCATE TABLE term_frequencies")
    for skill, data in skill_counts.items():
        cur.execute(
            """
            INSERT INTO term_frequencies (skill, category, count)
            VALUES (%s, %s, %s)
            ON CONFLICT (skill) DO UPDATE SET count = EXCLUDED.count
            """,
            (skill, data["category"], data["count"]),
        )
    conn.commit()
    print(f"  → {len(skill_counts)} skills")

    # ── 2. skill_edges (co-occurrence) ───────────────────────────────────────
    print("[2/4] Computing co-occurrences...")
    pair_counts: dict = {}
    inserted_edges = 0
    for row in rows:
        all_skills = [
            s for col_idx in range(6) if row[col_idx] for s in row[col_idx]
        ]
        unique_skills = list(set(all_skills))
        for i in range(len(unique_skills)):
            for j in range(i + 1, len(unique_skills)):
                a, b = sorted([unique_skills[i], unique_skills[j]])
                pair_counts[(a, b)] = pair_counts.get((a, b), 0) + 1

    cur.execute("TRUNCATE TABLE skill_edges")
    for (a, b), count in pair_counts.items():
        if count >= 2:
            
            cur.execute(
                """
                INSERT INTO skill_edges (skill_a, skill_b, co_occurrence)
                VALUES (%s, %s, %s)
                ON CONFLICT (skill_a, skill_b) DO UPDATE SET co_occurrence = EXCLUDED.co_occurrence
                """,
                (a, b, count),
            )
            inserted_edges += 1
    conn.commit()
    print(f"  → {len(pair_counts)} pairs")

    # ── 3. skill_salaries ────────────────────────────────────────────────────
    print("[3/4] Computing salary stats...")
    cur.execute(
        """
        SELECT tech_languages, tech_frameworks, tech_tools, tech_cloud,
               tech_databases, tech_concepts, salary_min, salary_max, pay_period
        FROM job_postings
        WHERE salary_min IS NOT NULL OR salary_max IS NOT NULL
        """
    )
    salary_rows = cur.fetchall()

    skill_salary_data: dict = {}
    for row in salary_rows:
        sal_min, sal_max, pay_period = row[6], row[7], row[8]
        if not sal_min and not sal_max:
            continue
        all_skills = [
            s for col_idx in range(6) if row[col_idx] for s in row[col_idx]
        ]
        for skill in set(all_skills):
            if skill not in skill_salary_data:
                skill_salary_data[skill] = {"mins": [], "maxs": [], "period": pay_period}
            if sal_min:
                skill_salary_data[skill]["mins"].append(float(sal_min))
            if sal_max:
                skill_salary_data[skill]["maxs"].append(float(sal_max))

    cur.execute("TRUNCATE TABLE skill_salaries")
    for skill, data in skill_salary_data.items():
        avg_min = sum(data["mins"]) / len(data["mins"]) if data["mins"] else None
        avg_max = sum(data["maxs"]) / len(data["maxs"]) if data["maxs"] else None
        cur.execute(
            """
            INSERT INTO skill_salaries (skill, avg_salary_min, avg_salary_max, pay_period, sample_count)
            VALUES (%s, %s, %s, %s, %s)
            ON CONFLICT (skill) DO UPDATE SET
                avg_salary_min = EXCLUDED.avg_salary_min,
                avg_salary_max = EXCLUDED.avg_salary_max,
                sample_count   = EXCLUDED.sample_count
            """,
            (
                skill, avg_min, avg_max, data["period"],
                max(len(data["mins"]), len(data["maxs"])),
            ),
        )
    conn.commit()
    print(f"  → {len(skill_salary_data)} skills with salary data")

    # ── 4. location_skills ───────────────────────────────────────────────────
    print("[4/4] Computing location skills...")
    cur.execute(
        """
        SELECT location, tech_languages, tech_frameworks, tech_tools,
               tech_cloud, tech_databases, tech_concepts
        FROM job_postings
        WHERE location IS NOT NULL
        """
    )
    loc_rows = cur.fetchall()

    loc_skill_counts: dict = {}
    for row in loc_rows:
        location = str(row[0]).strip()
        if not location or location == "None":
            continue
        city = location.split(",")[0].strip()
        if len(city) < 2:
            continue
        all_skills = [
            s for col_idx in range(1, 7) if row[col_idx] for s in row[col_idx]
        ]
        for skill in set(all_skills):
            key = (city, skill)
            loc_skill_counts[key] = loc_skill_counts.get(key, 0) + 1

    cur.execute("TRUNCATE TABLE location_skills")
    for (city, skill), count in loc_skill_counts.items():
        cur.execute(
            """
            INSERT INTO location_skills (location, skill, count)
            VALUES (%s, %s, %s)
            ON CONFLICT (location, skill) DO UPDATE SET count = EXCLUDED.count
            """,
            (city, skill, count),
        )
    conn.commit()
    print(f"  → {len(loc_skill_counts)} location-skill pairs")

    cur.close()
    conn.close()

    return {
        "term_frequencies": len(skill_counts),
        "skill_edges":      inserted_edges,
        "skill_salaries":   len(skill_salary_data),
        "location_skills":  len(loc_skill_counts),
    }
