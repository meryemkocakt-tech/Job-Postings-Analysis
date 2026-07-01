"""Guided insight cards — ready-made exploration entry points.

Each card summarises one pattern in the job-posting data (central skills,
strongest co-occurrences, location hotspots, role archetypes) and lets the
user jump directly into a filtered network view for that pattern.

A card click stores a "focus" in ``st.session_state`` which every other tab
(network / heatmap / comparison) then respects, narrowing the visualisations
to the relevant skill subset.
"""

import streamlit as st


# ─────────────────────────────────────────────
# MOCK PATTERNS — location & role
# ─────────────────────────────────────────────
# LOCATION_PATTERNS: DB'den yüklenir, yoksa fallback mock data kullanılır
_LOCATION_FALLBACK = {
    "İstanbul": {
        "tagline": "Fintech & startup scene — heavy on full-stack + data.",
        "skills": ["Python", "JavaScript", "React", "PostgreSQL",
                   "Docker", "AWS", "REST API"],
    },
    "Ankara": {
        "tagline": "Public sector & defense — backend + Linux-heavy stacks.",
        "skills": ["Python", "Django", "PostgreSQL", "Linux",
                   "Git", "SQL", "Docker"],
    },
    "İzmir": {
        "tagline": "Emerging AI & product studios — Python-first, ML-leaning.",
        "skills": ["Python", "Machine Learning", "TensorFlow",
                   "Pandas", "FastAPI", "SQL"],
    },
    "Remote (Global)": {
        "tagline": "Remote-friendly roles — DevOps, cloud and modern web.",
        "skills": ["Docker", "Kubernetes", "AWS", "CI/CD",
                   "React", "JavaScript", "Git"],
    },
}

def build_location_patterns_from_db(location_skills: dict) -> dict:
    """
    DB'deki location_skills verisinden LOCATION_PATTERNS formatına dönüştür.
    Her şehir için top 7 skill alınır.
    Boşsa fallback mock data kullanılır.
    """
    if not location_skills:
        return _LOCATION_FALLBACK

    patterns = {}
    for city, skill_counts in location_skills.items():
        top_skills = sorted(skill_counts, key=skill_counts.get, reverse=True)[:7]
        if top_skills:
            patterns[city] = {
                "tagline": f"Top skills from real job postings in {city}.",
                "skills": top_skills,
            }

    return patterns if patterns else _LOCATION_FALLBACK

# Varsayılan olarak fallback kullan; app_task3.py render sırasında güncelleyecek
LOCATION_PATTERNS = _LOCATION_FALLBACK

ROLE_PATTERNS = {
    "ML Engineer": {
        "tagline": "Train, ship and scale models — Python + ML frameworks + data.",
        "skills": ["Python", "Machine Learning", "TensorFlow", "PyTorch",
                   "Pandas", "Spark", "SQL"],
    },
    "DevOps / SRE": {
        "tagline": "Keep systems humming — containers, pipelines and cloud.",
        "skills": ["Docker", "Kubernetes", "AWS", "CI/CD", "Linux", "Git"],
    },
    "Full-Stack Developer": {
        "tagline": "End-to-end product delivery — UI, API and database.",
        "skills": ["JavaScript", "React", "Python", "FastAPI",
                   "PostgreSQL", "REST API", "Git"],
    },
    "Data Engineer": {
        "tagline": "Move and shape data at scale — pipelines, warehouses, SQL.",
        "skills": ["Python", "SQL", "Spark", "PostgreSQL",
                   "Pandas", "Docker", "AWS"],
    },
}


# ─────────────────────────────────────────────
# STATE HELPERS
# ─────────────────────────────────────────────
def init_state():
    """Ensure focus-related session keys exist."""
    st.session_state.setdefault("focus_skills", None)
    st.session_state.setdefault("focus_label", None)
    st.session_state.setdefault("focus_kind", None)


def _set_focus(skills, label, kind):
    st.session_state["focus_skills"] = list(skills)
    st.session_state["focus_label"] = label
    st.session_state["focus_kind"] = kind
    st.rerun()


def clear_focus():
    st.session_state["focus_skills"] = None
    st.session_state["focus_label"] = None
    st.session_state["focus_kind"] = None
    st.rerun()


def get_focus_skills():
    return st.session_state.get("focus_skills")


# ─────────────────────────────────────────────
# COMPUTATIONS
# ─────────────────────────────────────────────
def compute_central(G_full, top_n=5):
    """Top N most central skills — blended score of degree + frequency."""
    rows = []
    for node in G_full.nodes():
        deg  = G_full.degree(node)
        freq = G_full.nodes[node].get("freq", 0)
        score = deg * 10 + freq
        rows.append((node, deg, freq, score))
    rows.sort(key=lambda r: r[3], reverse=True)
    return rows[:top_n]


def compute_strongest(skill_edges, top_n=3):
    return sorted(skill_edges, key=lambda e: e[2], reverse=True)[:top_n]


# ─────────────────────────────────────────────
# RENDERING HELPERS
# ─────────────────────────────────────────────
def _pill(text, bg="#3a3a3a"):
    return (
        f"<span style='display:inline-block;background:{bg};color:white;"
        f"padding:4px 10px;border-radius:12px;font-size:12px;"
        f"margin:3px 3px 3px 0;white-space:nowrap;'>{text}</span>"
    )


def render_focus_banner():
    """Global banner — visible above the tabs when a focus is active."""
    label = st.session_state.get("focus_label")
    if not label:
        return
    skills = st.session_state.get("focus_skills") or []
    col_a, col_b = st.columns([5, 1])
    col_a.success(
        f"🎯 **Active insight focus:** {label}   ·   "
        f"{len(skills)} skills in view"
    )
    if col_b.button("✖  Clear focus", use_container_width=True,
                    key="clear_focus_global"):
        clear_focus()


# ─────────────────────────────────────────────
# THE INSIGHT TAB
# ─────────────────────────────────────────────
def render_insight_tab(G_full, term_freqs, skill_edges,
                       categories, category_colors, location_skills=None):
    global LOCATION_PATTERNS
    if location_skills:
        LOCATION_PATTERNS = build_location_patterns_from_db(location_skills)
    st.subheader("💡 Guided Insight Cards")
    st.markdown(
        "Ready-made exploration paths. Each card summarises a pattern and — "
        "with a single click — narrows every other tab to the relevant skill "
        "subset, so you can jump straight from a question into a focused "
        "network view."
    )
    st.markdown("")

    # ── Row 1 — Central & Strongest ─────────────────────
    row1_a, row1_b = st.columns(2)

    with row1_a:
        with st.container(border=True):
            st.markdown("#### 🎯 Central Skills")
            st.caption(
                "The hubs that hold the skill graph together. Learning these "
                "first unlocks the most adjacent skills."
            )
            central = compute_central(G_full, top_n=5)
            pills = "".join(
                _pill(
                    f"{n} · {d} conn · {f} jobs",
                    category_colors.get(
                        G_full.nodes[n].get("category", "Other"), "#666"
                    ),
                )
                for n, d, f, _ in central
            )
            st.markdown(pills, unsafe_allow_html=True)
            st.markdown("")
            if st.button(
                "🔍  Focus network on central hubs",
                key="btn_central",
                use_container_width=True,
                type="primary",
            ):
                _set_focus(
                    [n for n, *_ in central],
                    "Central hubs of the skill graph",
                    "central",
                )

    with row1_b:
        with st.container(border=True):
            st.markdown("#### ⚡ Strongest Connections")
            st.caption(
                "The skill pairs that appear together most often in postings "
                "— combos where employers usually want both."
            )
            strongest = compute_strongest(skill_edges, top_n=3)
            for a, b, w in strongest:
                st.markdown(
                    f"🔗  **{a}**  ↔  **{b}**   —   _{w}_ co-occurrences"
                )
            st.markdown("")
            if st.button(
                "🔍  Focus network on power duos",
                key="btn_strong",
                use_container_width=True,
                type="primary",
            ):
                focus = []
                for a, b, _ in strongest:
                    if a not in focus:
                        focus.append(a)
                    if b not in focus:
                        focus.append(b)
                _set_focus(
                    focus,
                    "Power duos · " + " / ".join(
                        f"{a}↔{b}" for a, b, _ in strongest
                    ),
                    "strongest",
                )

    st.markdown("")

    # ── Row 2 — Location & Role ─────────────────────────
    row2_a, row2_b = st.columns(2)

    with row2_a:
        with st.container(border=True):
            st.markdown("#### 🌍 Location Hotspot")
            st.caption("How the skill mix shifts by city and working mode.")
            loc = st.selectbox(
                "Pick a city or mode",
                options=list(LOCATION_PATTERNS.keys()),
                key="loc_pick",
                label_visibility="collapsed",
            )
            pattern = LOCATION_PATTERNS[loc]
            st.markdown(f"*{pattern['tagline']}*")
            pills = "".join(
                _pill(s, category_colors.get(categories.get(s, "Other"), "#666"))
                for s in pattern["skills"]
            )
            st.markdown(pills, unsafe_allow_html=True)
            st.markdown("")
            if st.button(
                f"🔍  Focus network on {loc}",
                key="btn_loc",
                use_container_width=True,
                type="primary",
            ):
                _set_focus(
                    pattern["skills"],
                    f"Location · {loc}",
                    "location",
                )

    with row2_b:
        with st.container(border=True):
            st.markdown("#### 👤 Role Archetype")
            st.caption("Typical skill clusters employers request for a given role.")
            role = st.selectbox(
                "Pick a role",
                options=list(ROLE_PATTERNS.keys()),
                key="role_pick",
                label_visibility="collapsed",
            )
            pattern = ROLE_PATTERNS[role]
            st.markdown(f"*{pattern['tagline']}*")
            pills = "".join(
                _pill(s, category_colors.get(categories.get(s, "Other"), "#666"))
                for s in pattern["skills"]
            )
            st.markdown(pills, unsafe_allow_html=True)
            st.markdown("")
            if st.button(
                f"🔍  Focus network on {role}",
                key="btn_role",
                use_container_width=True,
                type="primary",
            ):
                _set_focus(
                    pattern["skills"],
                    f"Role · {role}",
                    "role",
                )

    # ── Hint ────────────────────────────────────────────
    st.markdown("---")
    if st.session_state.get("focus_skills"):
        st.info(
            "✅ A focus is active — open the **🕸️ Network Graph**, "
            "**🔥 Heatmap** or **⚖️ Comparison** tab to see the filtered "
            "view. Use the banner at the top of the page to clear the focus."
        )
    else:
        st.caption(
            "Tip · After clicking a card, switch to the **🕸️ Network Graph** "
            "tab to explore the narrowed network. The focus also applies to "
            "the Heatmap and Comparison tabs."
        )
