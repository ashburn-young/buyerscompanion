"""
Buyer Companion Agent — Interactive Dashboard
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
A polished Streamlit UI for the Monday Buyer Review pipeline.
"""

from __future__ import annotations

import json
import logging
import sys
import time
from datetime import datetime
from pathlib import Path

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent))

from analysis.ranker import rank_top_bottom
from analysis.chase import calculate_chase_orders
from analysis.rtv_markdown import recommend_rtv_markdown
from analysis.rollup import build_rollup
from analysis.action_sheets import generate_action_sheets
from config import AnalysisConfig, AppConfig
from ingestion import load_vendor_workbook

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# Page Config
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
st.set_page_config(
    page_title="Buyer Companion Agent",
    page_icon="🛍️",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# Custom CSS
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
st.markdown("""
<style>
    /* Global */
    .stApp { font-family: 'Inter', 'Segoe UI', sans-serif; }

    /* Hero header */
    .hero-container {
        background: linear-gradient(135deg, #1e3a5f 0%, #2563eb 50%, #7c3aed 100%);
        border-radius: 16px;
        padding: 2rem 2.5rem;
        margin-bottom: 1.5rem;
        box-shadow: 0 8px 32px rgba(37, 99, 235, 0.3);
    }
    .hero-title {
        font-size: 2.2rem;
        font-weight: 800;
        color: white;
        margin: 0;
        letter-spacing: -0.5px;
    }
    .hero-subtitle {
        font-size: 1.05rem;
        color: rgba(255,255,255,0.85);
        margin-top: 0.4rem;
    }

    /* Metric cards */
    .metric-card {
        background: linear-gradient(145deg, #1e293b, #334155);
        border-radius: 12px;
        padding: 1.2rem 1.4rem;
        border-left: 4px solid;
        box-shadow: 0 4px 12px rgba(0,0,0,0.2);
        transition: transform 0.2s ease;
    }
    .metric-card:hover { transform: translateY(-2px); }
    .metric-card.chase { border-color: #22c55e; }
    .metric-card.rtv { border-color: #f59e0b; }
    .metric-card.markdown { border-color: #ef4444; }
    .metric-card.info { border-color: #3b82f6; }
    .metric-label {
        font-size: 0.8rem;
        color: #94a3b8;
        text-transform: uppercase;
        letter-spacing: 1px;
        font-weight: 600;
    }
    .metric-value {
        font-size: 2rem;
        font-weight: 800;
        color: white;
        margin: 0.2rem 0;
    }
    .metric-delta {
        font-size: 0.85rem;
        color: #94a3b8;
    }

    /* Pipeline steps */
    .pipeline-step {
        background: #1e293b;
        border-radius: 10px;
        padding: 1rem 1.2rem;
        margin: 0.4rem 0;
        border-left: 3px solid #3b82f6;
        display: flex;
        align-items: center;
        gap: 0.8rem;
    }
    .pipeline-step.active {
        border-left-color: #22c55e;
        background: linear-gradient(90deg, rgba(34,197,94,0.1), transparent);
    }
    .pipeline-step.done {
        border-left-color: #22c55e;
        opacity: 0.8;
    }
    .step-num {
        background: #3b82f6;
        color: white;
        width: 28px;
        height: 28px;
        border-radius: 50%;
        display: flex;
        align-items: center;
        justify-content: center;
        font-weight: 700;
        font-size: 0.85rem;
        flex-shrink: 0;
    }
    .step-num.done { background: #22c55e; }
    .step-text { font-size: 0.95rem; color: #e2e8f0; }

    /* Email draft cards */
    .email-card {
        background: #1e293b;
        border-radius: 12px;
        padding: 1.5rem;
        margin: 0.8rem 0;
        border: 1px solid #334155;
    }
    .email-header {
        display: flex;
        justify-content: space-between;
        align-items: center;
        margin-bottom: 0.8rem;
    }
    .email-to {
        color: #94a3b8;
        font-size: 0.85rem;
    }
    .email-subject {
        font-size: 1.1rem;
        font-weight: 700;
        color: #f1f5f9;
        margin: 0.3rem 0;
    }
    .email-body {
        color: #cbd5e1;
        font-size: 0.9rem;
        line-height: 1.6;
        white-space: pre-wrap;
        max-height: 300px;
        overflow-y: auto;
        padding: 1rem;
        background: #0f172a;
        border-radius: 8px;
        margin-top: 0.5rem;
    }

    /* Status badges */
    .badge {
        display: inline-block;
        padding: 0.2rem 0.7rem;
        border-radius: 20px;
        font-size: 0.75rem;
        font-weight: 600;
        text-transform: uppercase;
        letter-spacing: 0.5px;
    }
    .badge-chase { background: rgba(34,197,94,0.15); color: #22c55e; }
    .badge-rtv { background: rgba(245,158,11,0.15); color: #f59e0b; }
    .badge-md { background: rgba(239,68,68,0.15); color: #ef4444; }
    .badge-a { background: rgba(34,197,94,0.2); color: #22c55e; }
    .badge-b { background: rgba(59,130,246,0.2); color: #60a5fa; }
    .badge-c { background: rgba(148,163,184,0.2); color: #94a3b8; }

    /* Chat */
    .chat-msg-user {
        background: #2563eb;
        color: white;
        padding: 0.8rem 1.2rem;
        border-radius: 16px 16px 4px 16px;
        margin: 0.5rem 0;
        max-width: 80%;
        margin-left: auto;
    }
    .chat-msg-agent {
        background: #334155;
        color: #e2e8f0;
        padding: 0.8rem 1.2rem;
        border-radius: 16px 16px 16px 4px;
        margin: 0.5rem 0;
        max-width: 80%;
    }

    /* Tabs styling */
    .stTabs [data-baseweb="tab-list"] {
        gap: 0;
        background: #1e293b;
        border-radius: 10px;
        padding: 4px;
    }
    .stTabs [data-baseweb="tab"] {
        border-radius: 8px;
        padding: 0.5rem 1.2rem;
        font-weight: 600;
    }

    /* Hide default streamlit elements */
    #MainMenu { visibility: hidden; }
    footer { visibility: hidden; }
    .stDeployButton { display: none; }

    /* Architecture diagram */
    .arch-box {
        background: #1e293b;
        border: 1px solid #334155;
        border-radius: 8px;
        padding: 0.8rem;
        text-align: center;
        font-size: 0.85rem;
        color: #e2e8f0;
        font-weight: 600;
    }
    .arch-arrow { color: #3b82f6; text-align: center; font-size: 1.5rem; }
</style>
""", unsafe_allow_html=True)


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# Session state init
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
for key in ["pipeline_run", "chat_history", "email_approvals"]:
    if key not in st.session_state:
        st.session_state[key] = None if key == "pipeline_run" else []


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# Helper functions
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
def fmt_currency(val: float) -> str:
    return f"${val:,.0f}"


def fmt_pct(val: float) -> str:
    return f"{val:.1%}" if val <= 1 else f"{val:.1f}%"


def render_metric_card(label: str, value: str, delta: str = "", card_type: str = "info"):
    st.markdown(f"""
    <div class="metric-card {card_type}">
        <div class="metric-label">{label}</div>
        <div class="metric-value">{value}</div>
        <div class="metric-delta">{delta}</div>
    </div>
    """, unsafe_allow_html=True)


def render_pipeline_step(num: int, text: str, done: bool = False, active: bool = False):
    cls = "done" if done else ("active" if active else "")
    num_cls = "done" if done else ""
    icon = "✓" if done else str(num)
    st.markdown(f"""
    <div class="pipeline-step {cls}">
        <div class="step-num {num_cls}">{icon}</div>
        <div class="step-text">{text}</div>
    </div>
    """, unsafe_allow_html=True)


def priority_color(p: str) -> str:
    return {"A": "#22c55e", "B": "#3b82f6", "C": "#94a3b8"}.get(p, "#94a3b8")


def action_color(action: str) -> str:
    if "RTV" in str(action):
        return "#f59e0b"
    if "Markdown" in str(action):
        return "#ef4444"
    return "#94a3b8"


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# SIDEBAR
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
with st.sidebar:
    st.markdown("### 🛍️ Buyer Companion")
    st.markdown("---")

    # Data source
    st.markdown("#### 📊 Data Source")
    default_path = str(Path(__file__).parent.parent / "Synthetic Merchant Excel Workbook_TESTcopy.xlsx")
    data_source = st.radio(
        "Select data source:",
        ["Default Hercules Workbook", "Upload Custom"],
        label_visibility="collapsed",
    )

    workbook_path = None
    if data_source == "Default Hercules Workbook":
        if Path(default_path).exists():
            workbook_path = default_path
            st.success(f"✅ Hercules Workbook loaded")
        else:
            st.error("Default workbook not found")
    else:
        uploaded = st.file_uploader("Upload .xlsx", type=["xlsx"])
        if uploaded:
            tmp = Path("tmp_upload.xlsx")
            tmp.write_bytes(uploaded.read())
            workbook_path = str(tmp)

    st.markdown("---")
    st.markdown("#### ⚙️ Configuration")

    with st.expander("Analysis Thresholds", expanded=False):
        top_n = st.slider("Top N SKUs", 3, 10, 5)
        bottom_n = st.slider("Bottom N SKUs", 3, 10, 5)
        wos_rtv = st.slider("WOS → RTV Threshold", 15.0, 30.0, 20.0, 0.5)
        chase_weeks = st.slider("Chase Horizon (weeks)", 2, 8, 4)

    st.markdown("---")
    st.markdown("#### 🤖 AI Model")
    st.code("gpt-4o", language=None)
    st.caption("Azure AI Foundry • Entra ID Auth")

    st.markdown("---")
    st.markdown("#### 🏗️ Architecture")
    st.markdown("""
    ```
    Scheduler → Ingestion → Analysis
                              ↓
              Action Sheets + Comms
                              ↓
              Human-in-the-Loop Gate
                              ↓
              Excel / Outlook / Teams
    ```
    """)

    # Run button
    st.markdown("---")
    run_pipeline = st.button(
        "🚀 Run Monday Review",
        type="primary",
        use_container_width=True,
        disabled=workbook_path is None,
    )


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# HERO HEADER
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
st.markdown("""
<div class="hero-container">
    <div class="hero-title">🛍️ Buyer Companion Agent</div>
    <div class="hero-subtitle">
        AI-powered Monday Review — Chase winners, exit losers, protect margin
    </div>
</div>
""", unsafe_allow_html=True)


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# PIPELINE EXECUTION
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
if run_pipeline and workbook_path:
    cfg = AnalysisConfig(
        top_n=top_n, bottom_n=bottom_n,
        wos_rtv_threshold=wos_rtv, chase_weeks=chase_weeks,
    )

    progress = st.progress(0, text="Initializing pipeline...")
    steps_container = st.container()

    with steps_container:
        # Step 1
        progress.progress(10, text="📥 Step 1/7 — Ingesting vendor workbook...")
        time.sleep(0.3)
        df = load_vendor_workbook(workbook_path)

        # Step 2
        progress.progress(25, text="📊 Step 2/7 — Ranking Top/Bottom SKUs...")
        time.sleep(0.3)
        ranked_df = rank_top_bottom(df, cfg)

        # Step 3
        progress.progress(40, text="🚀 Step 3/7 — Calculating chase orders...")
        time.sleep(0.3)
        ranked_with_lw = ranked_df.merge(
            df[["SKU", "LW Units Sold"]].drop_duplicates("SKU"), on="SKU", how="left"
        )
        chase_df = calculate_chase_orders(ranked_with_lw, cfg)

        # Step 4
        progress.progress(55, text="📦 Step 4/7 — Generating RTV/markdown recs...")
        time.sleep(0.3)
        rtv_md_df = recommend_rtv_markdown(ranked_with_lw, df, cfg)

        # Step 5
        progress.progress(70, text="📋 Step 5/7 — Building subcategory rollup...")
        time.sleep(0.3)
        rollup_df = build_rollup(chase_df, rtv_md_df)

        # Step 6
        progress.progress(85, text="📑 Step 6/7 — Generating action sheets...")
        time.sleep(0.3)
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        output_dir = Path("output")
        output_dir.mkdir(exist_ok=True)
        action_path = output_dir / f"Hercules_Action_Sheets_{timestamp}.xlsx"
        generate_action_sheets(chase_df, rtv_md_df, rollup_df, action_path)

        # Step 7
        progress.progress(95, text="✉️ Step 7/7 — Drafting communications...")
        time.sleep(0.3)
        drafted_emails = []
        try:
            config = AppConfig.from_env()
            if config.has_ai:
                from comms import create_drafter, draft_manager_email, draft_planner_email, draft_vendor_email
                client = create_drafter(config)
                drafted_emails.append(draft_manager_email(rollup_df, chase_df, rtv_md_df, client, config))
                drafted_emails.append(draft_planner_email(rollup_df, chase_df, client, config))
                drafted_emails.append(draft_vendor_email("Hercules", chase_df, rtv_md_df, client, config))
        except Exception as e:
            logger.warning("AI email drafting failed, using templates: %s", e)

        if not drafted_emails:
            from comms import _template_manager_email, _template_planner_email, _template_vendor_email, DraftedEmail
            drafted_emails = [
                DraftedEmail("manager", "Buyer Manager", "Monday Review — Hercules Weekly Performance", _template_manager_email(rollup_df, chase_df, rtv_md_df)),
                DraftedEmail("planner", "Planner", "Hercules — Chase Orders & OTB Impact", _template_planner_email(rollup_df, chase_df)),
                DraftedEmail("vendor", "Hercules", "Hercules Weekly Sales Update", _template_vendor_email("Hercules", chase_df, rtv_md_df)),
            ]

        progress.progress(100, text="✅ Pipeline complete!")
        time.sleep(0.5)
        progress.empty()

    # Store results
    st.session_state.pipeline_run = {
        "df": df,
        "ranked_df": ranked_df,
        "chase_df": chase_df,
        "rtv_md_df": rtv_md_df,
        "rollup_df": rollup_df,
        "drafted_emails": drafted_emails,
        "action_path": str(action_path),
        "timestamp": timestamp,
    }
    st.session_state.email_approvals = ["pending"] * len(drafted_emails)
    st.toast("🎉 Monday Review pipeline complete!", icon="✅")


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# MAIN CONTENT — Show results if pipeline has run
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
if st.session_state.pipeline_run:
    run = st.session_state.pipeline_run
    df = run["df"]
    ranked_df = run["ranked_df"]
    chase_df = run["chase_df"]
    rtv_md_df = run["rtv_md_df"]
    rollup_df = run["rollup_df"]
    drafted_emails = run["drafted_emails"]

    # ── KPI Strip ──────────────────────────────────────────────────────
    st.markdown("### 📈 Executive Summary")
    k1, k2, k3, k4 = st.columns(4)

    total_skus = len(df)
    total_subcats = df["Subcategory"].nunique()
    chase_count = len(chase_df[chase_df["4-Week Chase Qty"] > 0]) if not chase_df.empty and "4-Week Chase Qty" in chase_df.columns else 0
    rtv_count = len(rtv_md_df[rtv_md_df["Action"].str.contains("RTV", na=False)]) if not rtv_md_df.empty else 0
    md_count = len(rtv_md_df[rtv_md_df["Action"].str.contains("Markdown", na=False)]) if not rtv_md_df.empty else 0

    with k1:
        render_metric_card("Total SKUs", f"{total_skus:,}", f"{total_subcats} subcategories", "info")
    with k2:
        render_metric_card("Chase Opportunities", str(chase_count), "A/B/C Priority", "chase")
    with k3:
        render_metric_card("RTV Recommended", str(rtv_count), "Return to Vendor", "rtv")
    with k4:
        render_metric_card("Markdown Actions", str(md_count), "20-30% reduction", "markdown")

    st.markdown("<br>", unsafe_allow_html=True)

    # ── Tabs ──────────────────────────────────────────────────────────
    tab_overview, tab_chase, tab_exit, tab_rollup, tab_emails, tab_chat = st.tabs([
        "📊 Overview",
        "🚀 Chase Orders",
        "📦 Exit Actions",
        "📋 Subcategory Rollup",
        "✉️ Email Drafts",
        "💬 Chat",
    ])

    # ━━━━━━━━━━━━━━━━━━━━━ TAB: OVERVIEW ━━━━━━━━━━━━━━━━━━━━━━━━━━━
    with tab_overview:
        col_chart1, col_chart2 = st.columns(2)

        with col_chart1:
            # Units sold by subcategory
            subcat_sales = df.groupby("Subcategory").agg(
                total_units=("Units Sold", "sum"),
                total_revenue=("Total $ Sold", "sum"),
                avg_gm=("Gross Margin %", "mean"),
            ).reset_index().sort_values("total_units", ascending=True)

            fig1 = px.bar(
                subcat_sales,
                y="Subcategory",
                x="total_units",
                orientation="h",
                title="Units Sold by Subcategory",
                color="avg_gm",
                color_continuous_scale=["#ef4444", "#f59e0b", "#22c55e"],
                labels={"total_units": "Total Units Sold", "avg_gm": "Avg GM%"},
            )
            fig1.update_layout(
                plot_bgcolor="rgba(0,0,0,0)",
                paper_bgcolor="rgba(0,0,0,0)",
                font_color="#e2e8f0",
                height=500,
                coloraxis_colorbar=dict(title="GM%"),
            )
            st.plotly_chart(fig1, use_container_width=True)

        with col_chart2:
            # Revenue treemap
            fig2 = px.treemap(
                df,
                path=["Category", "Subcategory"],
                values="Total $ Sold",
                color="Gross Margin %",
                color_continuous_scale=["#ef4444", "#f59e0b", "#22c55e"],
                title="Revenue by Category → Subcategory (color = GM%)",
            )
            fig2.update_layout(
                paper_bgcolor="rgba(0,0,0,0)",
                font_color="#e2e8f0",
                height=500,
            )
            st.plotly_chart(fig2, use_container_width=True)

        # Top/Bottom ranked table
        st.markdown("#### 🏆 Top & Bottom 5 SKUs by Subcategory")
        subcat_filter = st.selectbox(
            "Filter by Subcategory:",
            ["All"] + sorted(ranked_df["Subcategory"].unique().tolist()),
            key="overview_subcat_filter",
        )
        display_ranked = ranked_df.copy()
        if subcat_filter != "All":
            display_ranked = display_ranked[display_ranked["Subcategory"] == subcat_filter]

        # Color-code the Rank Type
        st.dataframe(
            display_ranked.style.apply(
                lambda row: [
                    "background-color: rgba(34,197,94,0.1)" if row["Rank Type"] == "Top"
                    else "background-color: rgba(239,68,68,0.1)"
                ] * len(row),
                axis=1,
            ),
            use_container_width=True,
            height=400,
        )

    # ━━━━━━━━━━━━━━━━━━━━━ TAB: CHASE ORDERS ━━━━━━━━━━━━━━━━━━━━━━━
    with tab_chase:
        if not chase_df.empty:
            st.markdown("#### 🚀 Chase Order Recommendations")
            st.caption("A-priority = high GM$ + low WOS | B = moderate | C = monitor")

            # Priority distribution chart
            col_pri, col_wos = st.columns(2)
            with col_pri:
                priority_counts = chase_df["Priority"].value_counts().reset_index()
                priority_counts.columns = ["Priority", "Count"]
                fig_pri = px.pie(
                    priority_counts, names="Priority", values="Count",
                    title="Priority Distribution",
                    color="Priority",
                    color_discrete_map={"A": "#22c55e", "B": "#3b82f6", "C": "#94a3b8"},
                    hole=0.45,
                )
                fig_pri.update_layout(
                    paper_bgcolor="rgba(0,0,0,0)",
                    plot_bgcolor="rgba(0,0,0,0)",
                    font_color="#e2e8f0",
                )
                st.plotly_chart(fig_pri, use_container_width=True)

            with col_wos:
                fig_wos = px.scatter(
                    chase_df, x="WOS", y="GM$ Contribution",
                    color="Priority",
                    size="Units Sold",
                    hover_data=["SKU", "Item Name", "4-Week Chase Qty"],
                    title="WOS vs GM$ Contribution",
                    color_discrete_map={"A": "#22c55e", "B": "#3b82f6", "C": "#94a3b8"},
                )
                fig_wos.update_layout(
                    paper_bgcolor="rgba(0,0,0,0)",
                    plot_bgcolor="rgba(0,0,0,0)",
                    font_color="#e2e8f0",
                )
                st.plotly_chart(fig_wos, use_container_width=True)

            # Chase table
            subcat_filter_chase = st.selectbox(
                "Filter by Subcategory:",
                ["All"] + sorted(chase_df["Subcategory"].unique().tolist()),
                key="chase_subcat_filter",
            )
            display_chase = chase_df.copy()
            if subcat_filter_chase != "All":
                display_chase = display_chase[display_chase["Subcategory"] == subcat_filter_chase]

            st.dataframe(
                display_chase.style.apply(
                    lambda row: [
                        f"background-color: rgba({34 if row['Priority']=='A' else 59},{197 if row['Priority']=='A' else 130},{94 if row['Priority']=='A' else 246},0.1)"
                    ] * len(row),
                    axis=1,
                ),
                use_container_width=True,
                height=400,
            )
        else:
            st.info("No chase data available yet. Run the pipeline first.")

    # ━━━━━━━━━━━━━━━━━━━━━ TAB: EXIT ACTIONS ━━━━━━━━━━━━━━━━━━━━━━━
    with tab_exit:
        if not rtv_md_df.empty:
            st.markdown("#### 📦 RTV & Markdown Recommendations")

            col_rtv_chart, col_md_chart = st.columns(2)

            with col_rtv_chart:
                rtv_items = rtv_md_df[rtv_md_df["Action"].str.contains("RTV", na=False)]
                if not rtv_items.empty:
                    rtv_by_subcat = rtv_items.groupby("Subcategory").agg(
                        count=("SKU", "count"),
                        total_oh=("Units OH", "sum"),
                    ).reset_index().sort_values("total_oh", ascending=True)

                    fig_rtv = px.bar(
                        rtv_by_subcat, y="Subcategory", x="total_oh",
                        orientation="h",
                        title=f"🔄 RTV — {len(rtv_items)} SKUs",
                        color_discrete_sequence=["#f59e0b"],
                        labels={"total_oh": "Units On-Hand"},
                    )
                    fig_rtv.update_layout(
                        paper_bgcolor="rgba(0,0,0,0)",
                        plot_bgcolor="rgba(0,0,0,0)",
                        font_color="#e2e8f0",
                        height=350,
                    )
                    st.plotly_chart(fig_rtv, use_container_width=True)

            with col_md_chart:
                md_items = rtv_md_df[rtv_md_df["Action"].str.contains("Markdown", na=False)]
                if not md_items.empty:
                    md_by_subcat = md_items.groupby("Subcategory").agg(
                        count=("SKU", "count"),
                        total_oh=("Units OH", "sum"),
                    ).reset_index().sort_values("total_oh", ascending=True)

                    fig_md = px.bar(
                        md_by_subcat, y="Subcategory", x="total_oh",
                        orientation="h",
                        title=f"🏷️ Markdown — {len(md_items)} SKUs",
                        color_discrete_sequence=["#ef4444"],
                        labels={"total_oh": "Units On-Hand"},
                    )
                    fig_md.update_layout(
                        paper_bgcolor="rgba(0,0,0,0)",
                        plot_bgcolor="rgba(0,0,0,0)",
                        font_color="#e2e8f0",
                        height=350,
                    )
                    st.plotly_chart(fig_md, use_container_width=True)

            # Full table
            subcat_filter_exit = st.selectbox(
                "Filter by Subcategory:",
                ["All"] + sorted(rtv_md_df["Subcategory"].unique().tolist()),
                key="exit_subcat_filter",
            )
            action_filter = st.multiselect(
                "Filter by Action:",
                rtv_md_df["Action"].unique().tolist(),
                default=rtv_md_df["Action"].unique().tolist(),
            )

            display_exit = rtv_md_df.copy()
            if subcat_filter_exit != "All":
                display_exit = display_exit[display_exit["Subcategory"] == subcat_filter_exit]
            display_exit = display_exit[display_exit["Action"].isin(action_filter)]

            st.dataframe(
                display_exit.style.apply(
                    lambda row: [
                        "background-color: rgba(245,158,11,0.1)" if "RTV" in str(row.get("Action", ""))
                        else "background-color: rgba(239,68,68,0.1)"
                    ] * len(row),
                    axis=1,
                ),
                use_container_width=True,
                height=400,
            )
        else:
            st.info("No exit actions available yet. Run the pipeline first.")

    # ━━━━━━━━━━━━━━━━━━━━━ TAB: SUBCATEGORY ROLLUP ━━━━━━━━━━━━━━━━━
    with tab_rollup:
        if not rollup_df.empty:
            st.markdown("#### 📋 Subcategory Rollup — Decision Summary")

            # Stacked bar: Chase vs RTV vs Markdown by subcategory
            rollup_melted = rollup_df.melt(
                id_vars=["Subcategory"],
                value_vars=["Chase SKUs", "RTV SKUs", "Markdown SKUs"],
                var_name="Action Type",
                value_name="SKU Count",
            )
            fig_rollup = px.bar(
                rollup_melted, x="Subcategory", y="SKU Count",
                color="Action Type",
                title="SKU Action Distribution by Subcategory",
                color_discrete_map={
                    "Chase SKUs": "#22c55e",
                    "RTV SKUs": "#f59e0b",
                    "Markdown SKUs": "#ef4444",
                },
                barmode="group",
            )
            fig_rollup.update_layout(
                paper_bgcolor="rgba(0,0,0,0)",
                plot_bgcolor="rgba(0,0,0,0)",
                font_color="#e2e8f0",
                xaxis_tickangle=-45,
                height=400,
            )
            st.plotly_chart(fig_rollup, use_container_width=True)

            # Summary table
            st.dataframe(rollup_df, use_container_width=True, height=500)

            # Download action sheets
            if Path(run["action_path"]).exists():
                with open(run["action_path"], "rb") as f:
                    st.download_button(
                        "📥 Download Action Sheets (.xlsx)",
                        data=f.read(),
                        file_name=Path(run["action_path"]).name,
                        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                        type="primary",
                    )
        else:
            st.info("No rollup data available yet. Run the pipeline first.")

    # ━━━━━━━━━━━━━━━━━━━━━ TAB: EMAIL DRAFTS ━━━━━━━━━━━━━━━━━━━━━━━
    with tab_emails:
        st.markdown("#### ✉️ Drafted Communications — Human-in-the-Loop Review")
        st.caption("Review, edit, and approve each email before sending.")

        if drafted_emails:
            for idx, email in enumerate(drafted_emails):
                icon = {"manager": "👔", "planner": "📊", "vendor": "🏭"}.get(email.recipient_type, "📧")
                status = st.session_state.email_approvals[idx] if idx < len(st.session_state.email_approvals) else "pending"

                with st.expander(
                    f"{icon} {email.subject}  {'✅' if status == 'approved' else '⏳' if status == 'pending' else '❌'}",
                    expanded=(status == "pending"),
                ):
                    st.markdown(f"""
                    <div class="email-card">
                        <div class="email-to">To: {email.recipient_name} ({email.recipient_type})</div>
                        <div class="email-subject">{email.subject}</div>
                    </div>
                    """, unsafe_allow_html=True)

                    # Editable body
                    edited_body = st.text_area(
                        "Email body (edit before approving):",
                        value=email.body,
                        height=250,
                        key=f"email_body_{idx}",
                    )

                    # Approve / Reject buttons
                    col_a, col_r, col_s = st.columns([1, 1, 3])
                    with col_a:
                        if st.button("✅ Approve", key=f"approve_{idx}", type="primary"):
                            st.session_state.email_approvals[idx] = "approved"
                            st.toast(f"✅ {email.recipient_type.title()} email approved!", icon="✅")
                            st.rerun()
                    with col_r:
                        if st.button("❌ Reject", key=f"reject_{idx}"):
                            st.session_state.email_approvals[idx] = "rejected"
                            st.toast(f"❌ {email.recipient_type.title()} email rejected.", icon="❌")
                            st.rerun()

            # Summary bar
            approved = sum(1 for s in st.session_state.email_approvals if s == "approved")
            total = len(drafted_emails)
            if approved == total:
                st.success(f"🎉 All {total} emails approved! Ready to send via Outlook/Teams.")
            else:
                st.info(f"📩 {approved}/{total} emails approved. Review remaining drafts above.")
        else:
            st.info("No email drafts available yet. Run the pipeline first.")

    # ━━━━━━━━━━━━━━━━━━━━━ TAB: CHAT ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    with tab_chat:
        st.markdown("#### 💬 Ask the Buyer Companion")
        st.caption("Ask follow-up questions about the analysis, specific SKUs, or recommendations.")

        # Chat history
        for msg in st.session_state.chat_history:
            role_class = "chat-msg-user" if msg["role"] == "user" else "chat-msg-agent"
            icon = "🧑" if msg["role"] == "user" else "🤖"
            st.markdown(f"""
            <div class="{role_class}">
                {icon} {msg["content"]}
            </div>
            """, unsafe_allow_html=True)

        # Chat input
        user_input = st.chat_input("Ask about your data... (e.g., 'Why is SKU HRC-W-10004 flagged for RTV?')")

        if user_input:
            st.session_state.chat_history.append({"role": "user", "content": user_input})

            # Try AI response, fall back to data lookup
            answer = None
            try:
                config = AppConfig.from_env()
                if config.has_ai:
                    from auth import get_openai_client
                    client = get_openai_client(config)

                    data_context = f"""Available data: {len(df)} SKUs, {df['Subcategory'].nunique()} subcategories.
Subcategories: {', '.join(sorted(df['Subcategory'].unique()))}

Ranked sample (Top/Bottom):
{ranked_df.head(20).to_string(index=False)}

Chase orders sample:
{chase_df.head(10).to_string(index=False) if not chase_df.empty else 'None'}

RTV/Markdown sample:
{rtv_md_df.head(10).to_string(index=False) if not rtv_md_df.empty else 'None'}

Rollup:
{rollup_df.to_string(index=False) if not rollup_df.empty else 'None'}"""

                    response = client.chat.completions.create(
                        model=config.model,
                        messages=[
                            {"role": "system", "content": f"You are the Buyer Companion AI for Hercules. Answer merchandising questions using this data:\n{data_context}"},
                            *[{"role": m["role"], "content": m["content"]} for m in st.session_state.chat_history[-6:]],
                        ],
                        temperature=0.3,
                        max_tokens=800,
                    )
                    answer = response.choices[0].message.content
            except Exception as e:
                logger.warning("Chat AI failed: %s", e)

            if not answer:
                # Fallback: data-driven lookup
                if any(sku in user_input.upper() for sku in df["SKU"].str.upper().values):
                    sku = [s for s in df["SKU"].values if s.upper() in user_input.upper()][0]
                    sku_data = df[df["SKU"] == sku].iloc[0]
                    answer = f"**{sku}** — {sku_data['Item Name']}\n\n"
                    answer += f"- Units Sold: {sku_data['Units Sold']:,}\n"
                    answer += f"- WOS: {sku_data['WOS']:.1f}\n"
                    answer += f"- GM%: {sku_data['Gross Margin %']:.1%}\n"
                    answer += f"- Units OH: {sku_data['Units OH']:,} | In Transit: {sku_data['Units In Transit']:,}\n"

                    in_rtv = rtv_md_df[rtv_md_df["SKU"] == sku] if not rtv_md_df.empty else pd.DataFrame()
                    if not in_rtv.empty:
                        action = in_rtv.iloc[0]["Action"]
                        answer += f"\n**Action:** {action}"
                else:
                    answer = "I can help with specific SKU lookups — try asking about a specific SKU number or subcategory. For AI-powered responses, ensure Azure OpenAI is configured."

            st.session_state.chat_history.append({"role": "assistant", "content": answer})
            st.rerun()


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# EMPTY STATE
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
else:
    # Show onboarding / architecture view
    st.markdown("### 🏗️ Pipeline Architecture")

    col1, col2, col3 = st.columns(3)
    with col1:
        st.markdown("""
        <div class="arch-box" style="border-left: 4px solid #3b82f6;">
            ⏰ Scheduler<br><small>Sun/Mon trigger</small>
        </div>
        """, unsafe_allow_html=True)
    with col2:
        st.markdown("""
        <div class="arch-box" style="border-left: 4px solid #8b5cf6;">
            📥 Data Ingestion<br><small>Excel / OneDrive / Lake</small>
        </div>
        """, unsafe_allow_html=True)
    with col3:
        st.markdown("""
        <div class="arch-box" style="border-left: 4px solid #22c55e;">
            🧠 Analysis Engine<br><small>5 deterministic tools</small>
        </div>
        """, unsafe_allow_html=True)

    st.markdown("<div class='arch-arrow'>⬇</div>", unsafe_allow_html=True)

    col4, col5, col6 = st.columns(3)
    with col4:
        st.markdown("""
        <div class="arch-box" style="border-left: 4px solid #f59e0b;">
            📑 Action Sheets<br><small>Per-subcategory Excel</small>
        </div>
        """, unsafe_allow_html=True)
    with col5:
        st.markdown("""
        <div class="arch-box" style="border-left: 4px solid #ec4899;">
            ✉️ Comm Drafter<br><small>AI-powered emails</small>
        </div>
        """, unsafe_allow_html=True)
    with col6:
        st.markdown("""
        <div class="arch-box" style="border-left: 4px solid #06b6d4;">
            💬 Chat Interface<br><small>Follow-up questions</small>
        </div>
        """, unsafe_allow_html=True)

    st.markdown("<div class='arch-arrow'>⬇</div>", unsafe_allow_html=True)

    st.markdown("""
    <div class="arch-box" style="border: 2px solid #f59e0b; max-width: 600px; margin: 0 auto;">
        👤 Human-in-the-Loop Gate<br>
        <small>Buyer reviews, edits, approves or rejects</small>
    </div>
    """, unsafe_allow_html=True)

    st.markdown("<div class='arch-arrow'>⬇</div>", unsafe_allow_html=True)

    col7, col8, col9 = st.columns(3)
    with col7:
        st.markdown("""
        <div class="arch-box" style="border-left: 4px solid #22c55e;">
            📊 Excel / OneDrive<br><small>Action sheets saved</small>
        </div>
        """, unsafe_allow_html=True)
    with col8:
        st.markdown("""
        <div class="arch-box" style="border-left: 4px solid #3b82f6;">
            📧 Outlook<br><small>Emails sent</small>
        </div>
        """, unsafe_allow_html=True)
    with col9:
        st.markdown("""
        <div class="arch-box" style="border-left: 4px solid #8b5cf6;">
            💬 Teams<br><small>Chat + notifications</small>
        </div>
        """, unsafe_allow_html=True)

    st.markdown("<br>", unsafe_allow_html=True)
    st.info("👈 Click **Run Monday Review** in the sidebar to start the pipeline.")

    # Show what the pipeline does
    st.markdown("### 📋 Pipeline Steps")
    steps = [
        "📥 Ingest & validate vendor workbook (1,000 SKUs, 20 columns)",
        "📊 Rank Top 5 / Bottom 5 SKUs per subcategory by Units Sold",
        "🚀 Calculate 4-week chase orders with A/B/C priority",
        "📦 Generate RTV (WOS ≥ 20) & markdown (20-30%) recommendations",
        "📋 Build subcategory rollup for buyer stand-up",
        "📑 Generate formatted Excel action sheets (one tab per subcategory)",
        "✉️ Draft AI-powered emails for manager, planner, and vendors",
    ]
    for i, step in enumerate(steps, 1):
        render_pipeline_step(i, step)


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# Footer
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
st.markdown("---")
st.markdown(
    "<div style='text-align:center; color:#64748b; font-size:0.8rem;'>"
    "Buyer Companion Agent • Powered by Azure AI Foundry (gpt-4o) • Entra ID Auth"
    "</div>",
    unsafe_allow_html=True,
)
