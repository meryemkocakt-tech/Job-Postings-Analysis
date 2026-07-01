from curses import raw

import streamlit as st
import plotly.express as px
import plotly.graph_objects as go
import pandas as pd
import networkx as nx
from pyvis.network import Network
import tempfile
import os

import insight_cards


import db
# ─────────────────────────────────────────────
# PAGE CONFIG
# ─────────────────────────────────────────────
st.set_page_config(
    page_title="Job Market Skill Analyzer",
    page_icon="🔍",
    layout="wide",
)

insight_cards.init_state()

# ── DB'den veri çek ──────────────────────────────────────────────────────
TERM_FREQUENCIES = db.get_term_frequencies()
SKILL_EDGES      = db.get_skill_edges()
CATEGORIES       = db.get_categories()
SKILL_SALARIES   = db.get_skill_salaries()
TOTAL_POSTINGS   = db.get_total_postings()
LOCATION_SKILLS  = db.get_location_skills(top_n_cities=8, top_n_skills=12)

CATEGORY_COLORS = {
    "Language":  "#4C72B0",
    "AI/ML":     "#DD8452",
    "Data":      "#55A868",
    "Database":  "#C44E52",
    "DevOps":    "#8172B2",
    "Cloud":     "#937860",
    "Framework": "#DA8BC3",
    "Concept":   "#8C8C8C",
    "Other":     "#666666",
}
# ─────────────────────────────────────────────
# BUILD FULL GRAPH
# ─────────────────────────────────────────────
G_full = nx.Graph()
for term, freq in TERM_FREQUENCIES.items():
    G_full.add_node(term, freq=freq, category=CATEGORIES.get(term, "Other"))
for a, b, w in SKILL_EDGES:
    G_full.add_edge(a, b, weight=w)

# ─────────────────────────────────────────────
# SIDEBAR
# ─────────────────────────────────────────────
import requests
import io

st.sidebar.header("Upload New Data")
uploaded_file = st.sidebar.file_uploader("Upload CSV", type=["csv"])

REQUIRED_COLUMNS = {
    "title", "company_name", "location", "description",
    "salary_min", "salary_max", "pay_period", "work_from_home",
    "schedule_type", "experience_level", "posted_at", "role_query",
    "source", "apply_link"
}

if uploaded_file is not None:
    try:
        file_bytes = uploaded_file.getvalue()
        df_upload = pd.read_csv(io.BytesIO(file_bytes))

        if len(df_upload) >= 1:
            missing = REQUIRED_COLUMNS - set(df_upload.columns)
            if not missing:
                if st.sidebar.button("🚀 Process & Import"):
                    with st.spinner("Importing data... this may take several minutes."):
                        try:
                            response = requests.post(
                                "http://analyzer:8000/upload-and-process",
                                files={"file": (uploaded_file.name, file_bytes, "text/csv")},
                                timeout=900
                            )
                            result = response.json()
                            requests.post("http://analyzer:8000/compute-analytics", timeout=300)
                            st.cache_data.clear()
                            st.sidebar.success(f"✅ Done! Inserted: {result.get('inserted', 0)} rows, Skipped: {result.get('skipped', 0)}")
                            st.rerun()
                        except Exception as e:
                            st.sidebar.error(f"An error occurred during processing: {str(e)}")
            else:
                st.sidebar.error(f"❌ Missing required columns: {', '.join(sorted(missing))}")
        else:
            st.sidebar.error("❌ CSV is empty or has only headers.")
    except Exception as e:
        st.sidebar.error(f"❌ Could not read CSV: {str(e)}")
st.sidebar.title("⚙️ Controls")
st.sidebar.markdown("---")

st.sidebar.subheader("🔍 Skill Search")
search_term = st.sidebar.text_input(
    label="Search",
    placeholder="e.g. Python, Docker...",
    label_visibility="collapsed",
)

st.sidebar.markdown("---")
st.sidebar.subheader("📂 Filters")

all_categories = sorted(set(CATEGORIES.values()))
selected_categories = st.sidebar.multiselect(
    "Category",
    options=all_categories,
    default=all_categories,
)

top_n = st.sidebar.slider("Top N Terms (Bar Chart)", 5, 20, 15)
max_network_nodes = st.sidebar.slider("Max Network Nodes", 10, 80, 40)
min_edge_weight = st.sidebar.slider("Min Co-occurrence (Network)", 1, 200, 5)

max_freq = int(max(TERM_FREQUENCIES.values()))
freq_range = st.sidebar.slider(
    "Frequency Range",
    min_value=0,
    max_value=max_freq,
    value=(0, max_freq),
    step=max(1, max_freq // 30),
)

# ── Salary filtering — Turkey (TL/yr) and Global (USD/yr) ─────────
st.sidebar.markdown("---")
st.sidebar.subheader("💰 Salary Filter")
st.sidebar.caption("Keep only skills whose average annual salary falls in both ranges.")

_tr_vals     = [v["tr"]     for v in SKILL_SALARIES.values()]
_global_vals = [v["global"] for v in SKILL_SALARIES.values()]
tr_min_all,     tr_max_all     = min(_tr_vals),     max(_tr_vals)
global_min_all, global_max_all = min(_global_vals), max(_global_vals)

tr_salary_range = st.sidebar.slider(
    "🇹🇷 Turkey — annual gross (TL)",
    min_value=int(tr_min_all),
    max_value=int(tr_max_all),
    value=(int(tr_min_all), int(tr_max_all)),
    step=5_000,
    format="%d",
)

global_salary_range = st.sidebar.slider(
    "🌍 Global — annual (USD)",
    min_value=int(global_min_all),
    max_value=int(global_max_all),
    value=(int(global_min_all), int(global_max_all)),
    step=500,
    format="%d",
)

salary_filter_active = (
    tr_salary_range[0] > tr_min_all or tr_salary_range[1] < tr_max_all or
    global_salary_range[0] > global_min_all or global_salary_range[1] < global_max_all
)

st.sidebar.markdown("---")
st.sidebar.caption("Mock data simulating 500 real job postings. Real NLP pipeline output will replace this.")


def _passes_salary(skill):
    sal = SKILL_SALARIES.get(skill)
    if not sal:
        return True  # skills without salary data are kept
    return (tr_salary_range[0]     <= sal["tr"]     <= tr_salary_range[1] and
            global_salary_range[0] <= sal["global"] <= global_salary_range[1])

# ─────────────────────────────────────────────
# FILTER DATA
# ─────────────────────────────────────────────
# When a guided-insight focus is active it overrides the sidebar category /
# frequency filters and narrows every tab to the card's skill subset. The
# sidebar's min-edge-weight slider still applies so the user keeps density
# control.
focus_skills = insight_cards.get_focus_skills()

if focus_skills:
    focus_set = set(focus_skills)
    filtered_terms = {
        term: TERM_FREQUENCIES[term]
        for term in focus_set
        if term in TERM_FREQUENCIES and _passes_salary(term)
    }
    filtered_edges = [
        (a, b, w) for a, b, w in SKILL_EDGES
        if a in filtered_terms and b in filtered_terms
    ]
else:
    filtered_terms = {
        term: freq
        for term, freq in TERM_FREQUENCIES.items()
        if CATEGORIES.get(term) in selected_categories
        and freq_range[0] <= freq <= freq_range[1]
        and _passes_salary(term)
    }

    filtered_edges = [
        (a, b, w) for a, b, w in SKILL_EDGES
        if w >= min_edge_weight
        and a in filtered_terms and b in filtered_terms
    ]

# ─────────────────────────────────────────────
# HEADER
# ─────────────────────────────────────────────
st.title("🔍 Job Market Skill Analyzer")
st.markdown(
    "Interactive analysis of **term frequencies** and **skill co-occurrence networks** "
    "extracted from job postings using NLP techniques."
)

col1, col2, col3, col4 = st.columns(4)
col1.metric("Total Skills Tracked", len(TERM_FREQUENCIES))
col2.metric("Job Postings", TOTAL_POSTINGS)
col3.metric("Skill Connections", len(SKILL_EDGES))
col4.metric("Filtered Skills", len(filtered_terms))

st.markdown("---")

# Active-focus banner (visible across all tabs when an insight card is applied)
insight_cards.render_focus_banner()

# ─────────────────────────────────────────────
# SEARCH RESULTS
# ─────────────────────────────────────────────
if search_term:
    matched = [s for s in TERM_FREQUENCIES if search_term.lower() in s.lower()]
    if matched:
        st.subheader(f"🔎 Search Results for \"{search_term}\"")
        for skill in matched:
            freq      = TERM_FREQUENCIES.get(skill, 0)
            cat       = CATEGORIES.get(skill, "Unknown")
            neighbors = sorted(
                G_full.neighbors(skill),
                key=lambda n: G_full[skill][n]["weight"],
                reverse=True,
            )
            sal = SKILL_SALARIES.get(skill, {})
            with st.container(border=True):
                left, right = st.columns([2, 1])
                with left:
                    st.markdown(f"### {skill}")
                    st.caption(f"Category: **{cat}**  |  Appears in **{freq}** job postings  |  **{len(neighbors)}** connections")
                    if sal:
                        st.caption(
                            f"💰 Turkey: **₺{sal['tr']:,}/yr**   ·   "
                            f"Global: **${sal['global']:,}/yr**"
                        )
                with right:
                    st.metric("Frequency", freq)
                if neighbors:
                    st.markdown("**Connected Skills (by strength):**")
                    st.markdown("   ·   ".join(
                        [f"🔗 **{n}** ({G_full[skill][n]['weight']})" for n in neighbors]
                    ))
                else:
                    st.caption("No connections found.")
        st.markdown("---")
    else:
        st.warning(f"No skill found matching **\"{search_term}\"**. Try Python, Docker, AWS...")
        st.markdown("---")

# ─────────────────────────────────────────────
# TABS
# ─────────────────────────────────────────────
tab0, tab1, tab2, tab3, tab4, tab5 = st.tabs([
    "💡  Insights",
    "📊  Term Frequency",
    "🕸️  Network Graph",
    "🔥  Co-occurrence Heatmap",
    "⚖️  Skill Comparison",
    "📍  Location Analysis",
])

# ══════════════════════════════════════════════
# TAB 0 — GUIDED INSIGHT CARDS
# ══════════════════════════════════════════════
with tab0:
    insight_cards.render_insight_tab(
        G_full,
        TERM_FREQUENCIES,
        SKILL_EDGES,
        CATEGORIES,
        CATEGORY_COLORS,
        location_skills=LOCATION_SKILLS,
    )

# ══════════════════════════════════════════════
# TAB 1 — TERM FREQUENCY
# ══════════════════════════════════════════════
with tab1:
    st.subheader("Term Frequency in Job Postings")
    if focus_skills:
        st.info(
            f"🎯 Narrowed by insight card — "
            f"*{st.session_state.get('focus_label', 'focus')}*."
        )

    if not filtered_terms:
        st.warning("No terms match the current filters.")
    else:
        sorted_terms = sorted(filtered_terms.items(), key=lambda x: x[1], reverse=True)[:top_n]
        df = pd.DataFrame(sorted_terms, columns=["Term", "Frequency"])
        df["Category"] = df["Term"].map(CATEGORIES)

        fig_bar = px.bar(
            df,
            x="Frequency",
            y="Term",
            color="Category",
            color_discrete_map=CATEGORY_COLORS,
            orientation="h",
            text="Frequency",
            title=f"Top {top_n} Most Frequent Skills & Terms",
            labels={"Frequency": "Occurrences in Job Postings", "Term": ""},
            height=540,
        )
        fig_bar.update_traces(textposition="outside")
        fig_bar.update_layout(
            yaxis=dict(categoryorder="total ascending"),
            plot_bgcolor="rgba(0,0,0,0)",
            paper_bgcolor="rgba(0,0,0,0)",
            font=dict(size=13, color="white"),
        )
        st.plotly_chart(fig_bar, use_container_width=True)

        st.subheader("Demand Distribution by Category")
        cat_df = df.groupby("Category")["Frequency"].sum().reset_index()
        fig_pie = px.pie(
            cat_df,
            names="Category",
            values="Frequency",
            color="Category",
            color_discrete_map=CATEGORY_COLORS,
            hole=0.4,
            height=400,
        )
        fig_pie.update_traces(textposition="inside", textinfo="percent+label")
        fig_pie.update_layout(paper_bgcolor="rgba(0,0,0,0)", font=dict(color="white"))
        st.plotly_chart(fig_pie, use_container_width=True)

        # ── Salary landscape — shows the concrete outcome of the salary filter
        st.markdown("---")
        st.subheader("💰 Salary Landscape (filtered skills)")
        if salary_filter_active:
            st.caption(
                f"🇹🇷 ₺{tr_salary_range[0]:,}–₺{tr_salary_range[1]:,}/yr  ·  "
                f"🌍 ${global_salary_range[0]:,}–${global_salary_range[1]:,}/yr "
                f"— {len(filtered_terms)} skills pass the salary filter."
            )
        else:
            st.caption(
                "All salary ranges are at their maximum — every skill passes. "
                "Tighten the sidebar sliders to see filtering in action."
            )

        salary_rows = [
            {
                "Skill":           term,
                "TR (TL/yr)":      SKILL_SALARIES[term]["tr"],
                "Global (USD/yr)": SKILL_SALARIES[term]["global"],
                "Category":        CATEGORIES.get(term, "Other"),
            }
            for term in filtered_terms if term in SKILL_SALARIES
        ]

        if salary_rows:
            sdf = pd.DataFrame(salary_rows)
            chart_n = min(top_n, len(sdf))

            col_tr, col_gl = st.columns(2)
            with col_tr:
                sdf_tr = sdf.sort_values("TR (TL/yr)", ascending=False).head(chart_n)
                fig_tr = px.bar(
                    sdf_tr, x="TR (TL/yr)", y="Skill",
                    color="Category", color_discrete_map=CATEGORY_COLORS,
                    orientation="h", text="TR (TL/yr)",
                    title=f"🇹🇷 Turkey — Top {chart_n} by Salary",
                    height=460,
                )
                fig_tr.update_traces(texttemplate="₺%{text:,}", textposition="outside")
                fig_tr.update_layout(
                    yaxis=dict(categoryorder="total ascending"),
                    plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)",
                    font=dict(color="white"), showlegend=False,
                )
                st.plotly_chart(fig_tr, use_container_width=True)

            with col_gl:
                sdf_gl = sdf.sort_values("Global (USD/yr)", ascending=False).head(chart_n)
                fig_gl = px.bar(
                    sdf_gl, x="Global (USD/yr)", y="Skill",
                    color="Category", color_discrete_map=CATEGORY_COLORS,
                    orientation="h", text="Global (USD/yr)",
                    title=f"🌍 Global — Top {chart_n} by Salary",
                    height=460,
                )
                fig_gl.update_traces(texttemplate="$%{text:,}", textposition="outside")
                fig_gl.update_layout(
                    yaxis=dict(categoryorder="total ascending"),
                    plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)",
                    font=dict(color="white"), showlegend=False,
                )
                st.plotly_chart(fig_gl, use_container_width=True)

            top_tr = sdf.sort_values("TR (TL/yr)",      ascending=False).iloc[0]
            top_gl = sdf.sort_values("Global (USD/yr)", ascending=False).iloc[0]
            med_tr = int(sdf["TR (TL/yr)"].median())
            med_gl = int(sdf["Global (USD/yr)"].median())
            st.info(
                f"💡 **Salary filter outcome** — {len(sdf)} skills shown  ·  "
                f"Highest TR: **{top_tr['Skill']}** (₺{top_tr['TR (TL/yr)']:,})  ·  "
                f"Highest Global: **{top_gl['Skill']}** (${top_gl['Global (USD/yr)']:,})  ·  "
                f"Median TR ₺{med_tr:,} / Global ${med_gl:,}"
            )

            with st.expander("📋 Full salary table for filtered skills"):
                st.dataframe(
                    sdf.sort_values("TR (TL/yr)", ascending=False)
                       .reset_index(drop=True),
                    use_container_width=True, hide_index=True,
                )
        else:
            st.warning(
                "No skill in the current filter has salary data — loosen the "
                "sidebar ranges or clear the active insight focus."
            )

# ══════════════════════════════════════════════
# TAB 2 — NETWORK GRAPH
# ══════════════════════════════════════════════
with tab2:
    st.subheader("Skill Co-occurrence Network")
    st.caption("Node size = frequency  ·  Edge thickness = co-occurrence  ·  Color = category  ·  Drag nodes to explore")
    if focus_skills:
        st.info(
            f"🎯 Narrowed by insight card — showing **{len(filtered_terms)}** "
            f"skills from *{st.session_state.get('focus_label', 'focus')}*."
        )
    if salary_filter_active:
        st.info(
            f"💰 Salary filter active — 🇹🇷 ₺{tr_salary_range[0]:,}–₺{tr_salary_range[1]:,}  ·  "
            f"🌍 ${global_salary_range[0]:,}–${global_salary_range[1]:,}"
        )

    if not filtered_terms:
        st.warning("No data matches the current filters.")
    else:
        # Limit nodes for performance — take top N by frequency
        if len(filtered_terms) > max_network_nodes:
            limited_terms = dict(
                sorted(filtered_terms.items(), key=lambda x: x[1], reverse=True)[:max_network_nodes]
            )
            st.caption(f"⚡ Showing top {max_network_nodes} skills by frequency (of {len(filtered_terms)} filtered). Raise the slider to see more.")
        else:
            limited_terms = filtered_terms

        G = nx.Graph()
        for term, freq in limited_terms.items():
            G.add_node(term, freq=freq, category=CATEGORIES.get(term, "Other"))
        for a, b, w in filtered_edges:
            if a in G.nodes and b in G.nodes:
                G.add_edge(a, b, weight=w)

        net = Network(height="580px", width="100%", bgcolor="#0e1117", font_color="white")
        net.barnes_hut(gravity=-8000, central_gravity=0.3, spring_length=130)

        # Pick the node to auto-center on: first search match present in graph.
        focus_node = None
        if search_term:
            search_lower = search_term.lower()
            for n in G.nodes():
                if search_lower in n.lower():
                    focus_node = n
                    break

        for node_name, node_data in G.nodes(data=True):
            freq  = node_data.get("freq", 20)
            cat   = node_data.get("category", "Other")
            color = CATEGORY_COLORS.get(cat, "#888888")
            size  = 10 + (freq / 142) * 40
            is_match = search_term and search_term.lower() in node_name.lower()
            sal      = SKILL_SALARIES.get(node_name, {})
            salary_line = (
                f"\n💰 TR: ₺{sal['tr']:,}/yr  ·  Global: ${sal['global']:,}/yr"
                if sal else ""
            )

            node_kwargs = dict(
                label=node_name,
                color={
                    "background": color,
                    "border": "#00ff88" if is_match else color,
                    "highlight": {"border": "#ffffff", "background": color},
                },
                size=size * (1.25 if is_match else 1),
                borderWidth=6 if is_match else 1,
                title=(
                    f"Skill: {node_name}\nCategory: {cat}\nFrequency: {freq}\n"
                    f"Connections: {G.degree(node_name)}{salary_line}"
                ),
            )
            if is_match:
                # Neon-green glow around the searched node.
                node_kwargs["shadow"] = {
                    "enabled": True,
                    "color":   "#00ff88",
                    "size":    35,
                    "x":       0,
                    "y":       0,
                }
            net.add_node(node_name, **node_kwargs)

        for a, b, edge_data in G.edges(data=True):
            w = edge_data.get("weight", 1)
            net.add_edge(a, b, value=w, title=f"Co-occurrence: {w}", color="rgba(180,180,180,0.35)")

        with tempfile.NamedTemporaryFile(delete=False, suffix=".html", mode="w", encoding="utf-8") as tmp:
            tmp_path = tmp.name
        net.save_graph(tmp_path)
        with open(tmp_path, "r", encoding="utf-8") as f:
            html_content = f.read()
        os.unlink(tmp_path)

        # ── Auto-center on searched skill ───────────────────────────
        # When a search term matches a node in the graph, inject a small JS
        # snippet that waits for physics stabilisation and then animates the
        # camera to the matched node (and selects it for visual emphasis).
        if focus_node:
            # Safely escape the node name for use in a JS string literal.
            js_node = (focus_node
                       .replace("\\", "\\\\")
                       .replace("'", "\\'")
                       .replace("\n", "\\n"))
            center_js = f"""
<script>
(function() {{
    var targetId = '{js_node}';
    function centerOnNode() {{
        if (typeof network === 'undefined') return false;
        if (!network.body || !network.body.nodes[targetId]) return false;
        network.focus(targetId, {{
            scale: 0.65,
            animation: {{duration: 800, easingFunction: 'easeInOutQuad'}}
        }});
        network.selectNodes([targetId]);
        return true;
    }}
    // Prefer the stabilization event; fall back to timeouts in case it has
    // already fired by the time this script runs.
    if (typeof network !== 'undefined') {{
        try {{ network.once('stabilizationIterationsDone', centerOnNode); }}
        catch (e) {{}}
    }}
    setTimeout(centerOnNode, 800);
    setTimeout(centerOnNode, 1800);
}})();
</script>
"""
            if "</body>" in html_content:
                html_content = html_content.replace("</body>", center_js + "</body>")
            else:
                html_content += center_js

        st.components.v1.html(html_content, height=600, scrolling=False)

        if focus_node:
            st.caption(f"🎯 Auto-centered on **{focus_node}** (matched your search).")

        # Node Detail
        st.markdown("---")
        st.subheader("🔎 Node Detail Explorer")
        st.caption("Select any skill to see its full connection profile.")

        node_list    = ["— select a skill —"] + sorted(G.nodes())
        selected_node = st.selectbox("Skill", options=node_list, label_visibility="collapsed")

        if selected_node != "— select a skill —":
            freq      = TERM_FREQUENCIES.get(selected_node, 0)
            cat       = CATEGORIES.get(selected_node, "Unknown")
            neighbors = sorted(
                G_full.neighbors(selected_node),
                key=lambda n: G_full[selected_node][n]["weight"],
                reverse=True,
            )
            sal = SKILL_SALARIES.get(selected_node, {})
            with st.container(border=True):
                st.markdown(f"### {selected_node}")
                m1, m2, m3 = st.columns(3)
                m1.metric("Category", cat)
                m2.metric("Frequency", freq)
                m3.metric("Connections", len(neighbors))
                if sal:
                    s1, s2 = st.columns(2)
                    s1.metric("🇹🇷 Turkey salary (TL/yr)", f"₺{sal['tr']:,}")
                    s2.metric("🌍 Global salary (USD/yr)", f"${sal['global']:,}")
                if neighbors:
                    st.markdown("**Co-occurring Skills (by strength):**")
                    st.markdown("   ·   ".join(
                        [f"🔗 **{n}** ({G_full[selected_node][n]['weight']})" for n in neighbors]
                    ))
                    nb_df = pd.DataFrame([
                        {"Skill": n, "Co-occurrence": G_full[selected_node][n]["weight"]}
                        for n in neighbors
                    ])
                    fig_nb = px.bar(
                        nb_df, x="Co-occurrence", y="Skill", orientation="h",
                        color="Co-occurrence", color_continuous_scale="Blues",
                        title=f"Connection strengths for {selected_node}",
                        height=max(250, len(neighbors) * 40),
                    )
                    fig_nb.update_layout(
                        plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)",
                        font=dict(color="white"), yaxis=dict(categoryorder="total ascending"),
                        coloraxis_showscale=False,
                    )
                    st.plotly_chart(fig_nb, use_container_width=True)

        # Network Stats
        st.markdown("---")
        st.subheader("📈 Network Statistics")
        s1, s2, s3, s4 = st.columns(4)
        s1.metric("Nodes", G.number_of_nodes())
        s2.metric("Edges", G.number_of_edges())
        avg_deg = sum(dict(G.degree()).values()) / max(G.number_of_nodes(), 1)
        s3.metric("Avg Degree", f"{avg_deg:.1f}")
        if G.number_of_nodes() > 0:
            top_node = max(G.nodes(), key=lambda n: G.degree(n))
            s4.metric("Most Connected", top_node)

        with st.expander("📋 View Full Node Table"):
            deg_df = pd.DataFrame([
                {"Skill": n, "Connections": G.degree(n),
                 "Category": CATEGORIES.get(n, "?"), "Frequency": filtered_terms.get(n, 0)}
                for n in G.nodes()
            ]).sort_values("Connections", ascending=False).reset_index(drop=True)
            st.dataframe(deg_df, use_container_width=True, hide_index=True)

# ══════════════════════════════════════════════
# TAB 3 — CO-OCCURRENCE HEATMAP
# ══════════════════════════════════════════════
with tab3:
    st.subheader("🔥 Skill Co-occurrence Heatmap")
    st.markdown(
        "Each cell shows how often two skills appear together in job postings. "
        "**Brighter = stronger relationship.** Empty cells mean no co-occurrence was detected."
    )

    if focus_skills:
        st.info(
            f"🎯 Narrowed by insight card — heatmap limited to "
            f"*{st.session_state.get('focus_label', 'focus')}*."
        )

    # Get top N skills for heatmap (by frequency). When a focus is active
    # the pool is restricted to the card's skills.
    heatmap_n = st.slider("Number of skills to show", 5, 20, 12)

    if focus_skills:
        pool = [(s, TERM_FREQUENCIES[s]) for s in focus_skills if s in TERM_FREQUENCIES]
    else:
        pool = [(s, f) for s, f in TERM_FREQUENCIES.items()
                if CATEGORIES.get(s) in selected_categories]
    top_skills = [s for s, _ in sorted(pool, key=lambda x: x[1], reverse=True)[:heatmap_n]]

    # Build matrix; diagonal AND zero cells are set to NaN so they render as
    # transparent gaps (clean look, no muddy black boxes on the dark theme).
    import numpy as np
    matrix = pd.DataFrame(np.nan, index=top_skills, columns=top_skills, dtype=float)
    for a, b, w in SKILL_EDGES:
        if a in top_skills and b in top_skills and w > 0:
            matrix.loc[a, b] = float(w)
            matrix.loc[b, a] = float(w)
    # Diagonal stays NaN by construction — no self-pair cells.

    # Label grid: empty strings for NaN so no "0" / "nan" leaks onto the
    # figure; integers otherwise.
    z_vals = matrix.values.astype(float)
    text_grid = np.where(np.isnan(z_vals), "", z_vals.astype(int).astype(str))

    # Custom gradient — deep teal → cyan → warm gold → coral. Looks lively on
    # a dark background and keeps the lowest cells readable (never black).
    warm_scale = [
        [0.00, "#1b4a6b"],
        [0.25, "#2e8bc0"],
        [0.55, "#57c1c9"],
        [0.80, "#f3c969"],
        [1.00, "#f07a4a"],
    ]

    fig_heat = go.Figure(data=go.Heatmap(
        z=z_vals,
        x=matrix.columns.tolist(),
        y=matrix.index.tolist(),
        colorscale=warm_scale,
        text=text_grid,
        texttemplate="%{text}",
        textfont={"size": 12, "color": "white"},
        xgap=3, ygap=3,                                     # breathing room between cells
        hoverongaps=False,
        showscale=True,
        colorbar=dict(
            title=dict(text="Co-occurrence", font=dict(color="white", size=11)),
            tickfont=dict(color="white", size=10),
            thickness=14, outlinewidth=0, len=0.85,
        ),
        hovertemplate="<b>%{y}</b>  +  <b>%{x}</b><br>Co-occurrence: %{z}<extra></extra>",
    ))

    fig_heat.update_layout(
        title=dict(
            text=f"Co-occurrence Matrix — Top {heatmap_n} Skills",
            font=dict(color="white", size=16),
            x=0.02,
        ),
        height=600,
        plot_bgcolor="#0e1117",
        paper_bgcolor="rgba(0,0,0,0)",
        font=dict(color="white", size=12),
        xaxis=dict(
            tickangle=-35, side="bottom",
            showgrid=False, zeroline=False,
            tickfont=dict(size=11, color="#e8e8e8"),
        ),
        yaxis=dict(
            autorange="reversed",                           # upper-left corner = first skill
            showgrid=False, zeroline=False,
            tickfont=dict(size=11, color="#e8e8e8"),
        ),
        margin=dict(l=80, r=40, t=70, b=90),
    )
    # Subtle diagonal marker so the empty band is intentional-looking.
    for i in range(len(top_skills)):
        fig_heat.add_annotation(
            x=i, y=i, text="—", showarrow=False,
            font=dict(color="rgba(255,255,255,0.25)", size=14),
        )

    st.plotly_chart(fig_heat, use_container_width=True)
    st.caption(
        "Boş hücreler ya aynı yeteneğin kesiştiği köşegendir ya da o iki "
        "yetenek hiç birlikte görülmemiştir. Renkli hücrelerde birlikte "
        "görülme sıklığı arttıkça mavi → turkuaz → altın → mercan geçişi "
        "görülür."
    )

    # Insight from heatmap
    strongest = max(SKILL_EDGES, key=lambda x: x[2])
    st.info(
        f"💡 **Strongest pair:** **{strongest[0]}** + **{strongest[1]}** "
        f"with co-occurrence **{strongest[2]}** — these two skills appear together "
        f"more than any other pair in job postings."
    )

# ══════════════════════════════════════════════
# TAB 4 — SKILL COMPARISON
# ══════════════════════════════════════════════
with tab4:
    st.subheader("⚖️ Skill Comparison")
    st.markdown("Select two skills to compare them side by side — frequency, connections, and shared relationships.")

    if focus_skills:
        st.info(
            f"🎯 Narrowed by insight card — picking from "
            f"*{st.session_state.get('focus_label', 'focus')}* only."
        )
        all_skills = sorted(s for s in focus_skills if s in TERM_FREQUENCIES)
    else:
        all_skills = sorted(TERM_FREQUENCIES.keys())

    if len(all_skills) < 2:
        st.warning("Need at least 2 skills in the focus to compare. Clear the focus or pick a broader card.")
        st.stop()

    col_a, col_b = st.columns(2)
    with col_a:
        skill_a = st.selectbox("Skill A", options=all_skills, index=0)
    with col_b:
        skill_b = st.selectbox("Skill B", options=all_skills, index=1)

    if skill_a == skill_b:
        st.warning("Please select two different skills.")
    else:
        freq_a    = TERM_FREQUENCIES.get(skill_a, 0)
        freq_b    = TERM_FREQUENCIES.get(skill_b, 0)
        cat_a     = CATEGORIES.get(skill_a, "Unknown")
        cat_b     = CATEGORIES.get(skill_b, "Unknown")
        neighbors_a = set(G_full.neighbors(skill_a))
        neighbors_b = set(G_full.neighbors(skill_b))
        shared      = neighbors_a & neighbors_b - {skill_a, skill_b}
        only_a      = neighbors_a - neighbors_b - {skill_b}
        only_b      = neighbors_b - neighbors_a - {skill_a}

        # Direct connection?
        direct_weight = G_full[skill_a][skill_b]["weight"] if G_full.has_edge(skill_a, skill_b) else 0

        # ── Metrics row ──────────────────────────────────────────────────
        st.markdown("---")
        left, mid, right = st.columns([2, 1, 2])

        with left:
            with st.container(border=True):
                st.markdown(f"### {skill_a}")
                st.metric("Frequency", freq_a, delta=f"{freq_a - freq_b:+d} vs {skill_b}")
                st.metric("Category", cat_a)
                st.metric("Total Connections", len(neighbors_a))

        with mid:
            st.markdown("<br><br>", unsafe_allow_html=True)
            if direct_weight > 0:
                st.metric("Direct Link", direct_weight, help="Co-occurrence score between these two skills")
                st.caption("✅ These skills appear together")
            else:
                st.metric("Direct Link", "None")
                st.caption("❌ No direct co-occurrence")
            st.metric("Shared Connections", len(shared))

        with right:
            with st.container(border=True):
                st.markdown(f"### {skill_b}")
                st.metric("Frequency", freq_b, delta=f"{freq_b - freq_a:+d} vs {skill_a}")
                st.metric("Category", cat_b)
                st.metric("Total Connections", len(neighbors_b))

        # ── Frequency comparison bar ─────────────────────────────────────
        st.markdown("---")
        st.subheader("Frequency Comparison")
        freq_df = pd.DataFrame({
            "Skill":     [skill_a, skill_b],
            "Frequency": [freq_a, freq_b],
            "Category":  [cat_a, cat_b],
        })
        fig_cmp = px.bar(
            freq_df, x="Skill", y="Frequency",
            color="Skill",
            color_discrete_map={
                skill_a: CATEGORY_COLORS.get(cat_a, "#4C72B0"),
                skill_b: CATEGORY_COLORS.get(cat_b, "#DD8452"),
            },
            text="Frequency",
            height=320,
            title=f"{skill_a} vs {skill_b} — Job Posting Frequency",
        )
        fig_cmp.update_traces(textposition="outside")
        fig_cmp.update_layout(
            plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)",
            font=dict(color="white"), showlegend=False,
        )
        st.plotly_chart(fig_cmp, use_container_width=True)

        # ── Shared / unique connections ──────────────────────────────────
        st.markdown("---")
        st.subheader("Connection Analysis")

        c1, c2, c3 = st.columns(3)

        with c1:
            st.markdown(f"**Only {skill_a}** ({len(only_a)})")
            if only_a:
                for s in sorted(only_a):
                    w = G_full[skill_a][s]["weight"] if G_full.has_edge(skill_a, s) else 0
                    st.markdown(f"🔵 {s} ({w})")
            else:
                st.caption("None")

        with c2:
            st.markdown(f"**Shared** ({len(shared)})")
            if shared:
                for s in sorted(shared):
                    wa = G_full[skill_a][s]["weight"] if G_full.has_edge(skill_a, s) else 0
                    wb = G_full[skill_b][s]["weight"] if G_full.has_edge(skill_b, s) else 0
                    st.markdown(f"🟣 {s} (A:{wa} / B:{wb})")
            else:
                st.caption("No shared connections")

        with c3:
            st.markdown(f"**Only {skill_b}** ({len(only_b)})")
            if only_b:
                for s in sorted(only_b):
                    w = G_full[skill_b][s]["weight"] if G_full.has_edge(skill_b, s) else 0
                    st.markdown(f"🟠 {s} ({w})")
            else:
                st.caption("None")

        # ── Insight ──────────────────────────────────────────────────────
        st.markdown("---")
        winner = skill_a if freq_a > freq_b else skill_b
        diff   = abs(freq_a - freq_b)
        st.info(
            f"💡 **Insight:** **{winner}** is more in-demand by **{diff}** job postings. "
            + (f"These skills also appear **directly together** (co-occurrence: {direct_weight}), "
               f"meaning employers often want both." if direct_weight > 0
               else f"These skills have **no direct co-occurrence**, suggesting they serve different roles.")
            + (f" They share **{len(shared)} common connections**: {', '.join(sorted(shared))}." if shared else "")
        )

# ══════════════════════════════════════════════
# TAB 5 — LOCATION ANALYSIS
# ══════════════════════════════════════════════
with tab5:
    st.subheader("📍 Location Analysis")
    st.markdown(
        "Which skills are most in demand — broken down by city. "
        "Each bar shows how often a skill appears in job postings from that location."
    )

    if not LOCATION_SKILLS:
        st.warning(
            "No location data found. Run **POST /compute-analytics** on the FastAPI "
            "service first to populate the location_skills table."
        )
    else:
        cities = list(LOCATION_SKILLS.keys())

        col_sel, col_info = st.columns([2, 3])
        with col_sel:
            selected_city = st.selectbox(
                "Select a city",
                options=["All cities"] + cities,
                key="loc_city_select",
            )
        with col_info:
            if selected_city != "All cities":
                city_data = LOCATION_SKILLS.get(selected_city, {})
                top_skill = max(city_data, key=city_data.get) if city_data else "—"
                st.metric("Skills tracked", len(city_data))
                st.caption(f"Most in-demand: **{top_skill}**")

        st.markdown("---")

        if selected_city != "All cities":
            city_data = LOCATION_SKILLS.get(selected_city, {})
            if city_data:
                loc_df = pd.DataFrame(
                    list(city_data.items()), columns=["Skill", "Count"]
                ).sort_values("Count", ascending=False)
                loc_df["Category"] = loc_df["Skill"].map(CATEGORIES).fillna("Other")

                fig_loc = px.bar(
                    loc_df, x="Count", y="Skill",
                    color="Category", color_discrete_map=CATEGORY_COLORS,
                    orientation="h", text="Count",
                    title=f"Top Skills in {selected_city}",
                    height=max(400, len(loc_df) * 38),
                )
                fig_loc.update_traces(textposition="outside")
                fig_loc.update_layout(
                    yaxis=dict(categoryorder="total ascending"),
                    plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)",
                    font=dict(color="white", size=12),
                )
                st.plotly_chart(fig_loc, use_container_width=True)

                cat_df = loc_df.groupby("Category")["Count"].sum().reset_index()
                fig_cat = px.pie(
                    cat_df, names="Category", values="Count",
                    color="Category", color_discrete_map=CATEGORY_COLORS,
                    hole=0.4, height=360,
                    title=f"Category Distribution — {selected_city}",
                )
                fig_cat.update_traces(textposition="inside", textinfo="percent+label")
                fig_cat.update_layout(paper_bgcolor="rgba(0,0,0,0)", font=dict(color="white"))
                st.plotly_chart(fig_cat, use_container_width=True)
        else:
            rows = []
            for city, skills in LOCATION_SKILLS.items():
                for skill, count in skills.items():
                    rows.append({"City": city, "Skill": skill, "Count": count})
            all_loc_df = pd.DataFrame(rows)

            if not all_loc_df.empty:
                import numpy as np
                top_overall = (
                    all_loc_df.groupby("Skill")["Count"]
                    .sum().sort_values(ascending=False)
                    .head(12).index.tolist()
                )
                pivot = all_loc_df[all_loc_df["Skill"].isin(top_overall)].pivot_table(
                    index="Skill", columns="City", values="Count", fill_value=0
                )
                z = pivot.values.astype(float)
                z_norm = np.where(z == 0, np.nan, z)

                fig_map = go.Figure(data=go.Heatmap(
                    z=z_norm,
                    x=pivot.columns.tolist(),
                    y=pivot.index.tolist(),
                    colorscale=[[0.00,"#1b4a6b"],[0.40,"#2e8bc0"],[0.70,"#57c1c9"],[1.00,"#f3c969"]],
                    xgap=3, ygap=3, hoverongaps=False,
                    hovertemplate="<b>%{y}</b> in <b>%{x}</b><br>Count: %{z}<extra></extra>",
                    colorbar=dict(
                        title=dict(text="Count", font=dict(color="white", size=11)),
                        tickfont=dict(color="white", size=10), thickness=14, outlinewidth=0,
                    ),
                ))
                fig_map.update_layout(
                    title=dict(text="Skill Demand by City — Top 12 Skills",
                               font=dict(color="white", size=15), x=0.02),
                    height=520, plot_bgcolor="#0e1117", paper_bgcolor="rgba(0,0,0,0)",
                    font=dict(color="white", size=11),
                    xaxis=dict(tickangle=-30, showgrid=False),
                    yaxis=dict(autorange="reversed", showgrid=False),
                    margin=dict(l=100, r=40, t=70, b=80),
                )
                st.plotly_chart(fig_map, use_container_width=True)

                st.markdown("---")
                st.subheader("Top 5 Skills per City")
                cols = st.columns(min(len(cities), 3))
                for idx, city in enumerate(cities):
                    city_df = (
                        all_loc_df[all_loc_df["City"] == city]
                        .sort_values("Count", ascending=False).head(5)
                    )
                    fig_c = px.bar(
                        city_df, x="Count", y="Skill",
                        orientation="h", text="Count",
                        title=city, height=280,
                        color_discrete_sequence=["#2e8bc0"],
                    )
                    fig_c.update_traces(textposition="outside")
                    fig_c.update_layout(
                        yaxis=dict(categoryorder="total ascending"),
                        plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)",
                        font=dict(color="white", size=10),
                        margin=dict(l=10, r=10, t=40, b=10), showlegend=False,
                    )
                    with cols[idx % 3]:
                        st.plotly_chart(fig_c, use_container_width=True)

# ─────────────────────────────────────────────
# FOOTER
# ─────────────────────────────────────────────
st.markdown("---")
st.caption(
    "Software Engineering Project · Group 13 · "
    "NLP-based Job Market Analyzer · "
    "Mock data — real NLP pipeline output will replace this."
)
