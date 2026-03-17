"""Streamlit dashboard for the HR Analytics Copilot.

Provides an interactive chat-like interface where HR managers can type
natural language questions and receive SQL, data tables, charts, and
executive insights.
"""

from __future__ import annotations

import datetime as dt
from pathlib import Path
from typing import Any

import streamlit as st
from loguru import logger

# ---------------------------------------------------------------------------
# Page config
# ---------------------------------------------------------------------------

st.set_page_config(
    page_title="HR Analytics Copilot",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded",
)


# ---------------------------------------------------------------------------
# Initialisation
# ---------------------------------------------------------------------------


@st.cache_resource
def _init_copilot() -> Any:
    """Initialise the copilot (cached across reruns)."""
    from src.config.settings import get_settings
    from src.data.generator import HRDataGenerator
    from src.nl2sql.copilot import HRAnalyticsCopilot

    settings = get_settings()
    db_path = settings.database.url.replace("sqlite:///", "")

    if not Path(db_path).exists():
        logger.info("Generating synthetic HR database...")
        gen = HRDataGenerator()
        gen.generate_all()
        gen.write_to_database(settings.database.url)

    return HRAnalyticsCopilot(
        db_url=settings.database.url,
        api_key=settings.llm.api_key,
        model=settings.llm.model,
        max_rows=settings.nl2sql.max_rows,
    )


copilot = _init_copilot()


# ---------------------------------------------------------------------------
# Session state
# ---------------------------------------------------------------------------

if "history" not in st.session_state:
    st.session_state.history = []  # type: ignore[assignment]


# ---------------------------------------------------------------------------
# Sidebar
# ---------------------------------------------------------------------------

with st.sidebar:
    st.title("📊 HR Analytics Copilot")
    st.markdown("---")

    st.subheader("💡 Example Questions")
    examples = [
        "How many employees per department?",
        "What is the average salary by department?",
        "Show turnover rate by department",
        "Training completion summary",
        "Performance scores by department",
        "Absence summary by type",
        "Recruitment pipeline status",
        "Gender distribution",
        "Top 10 highest salaries",
        "Work location distribution",
    ]

    for example in examples:
        if st.button(example, key=f"ex_{example[:20]}", use_container_width=True):
            st.session_state["pending_question"] = example

    st.markdown("---")

    # Schema summary
    st.subheader("🗃️ Database Schema")
    try:
        schema_summary = copilot.get_schema_summary()
        for table in schema_summary.get("tables", []):
            st.markdown(
                f"**{table['name']}** — {table.get('rows', 0):,} rows, "
                f"{table.get('columns', 0)} cols"
            )
    except Exception:
        st.warning("Could not load schema summary.")

    st.markdown("---")
    st.caption("Mode: template (configure OPENAI_API_KEY for LLM mode)")


# ---------------------------------------------------------------------------
# Main content
# ---------------------------------------------------------------------------

st.header("Ask a Question About Your HR Data")

# Input
question = st.text_input(
    "Type your question:",
    value=st.session_state.pop("pending_question", ""),
    placeholder="e.g., How many employees per department?",
    key="question_input",
)

col_run, col_clear = st.columns([1, 5])
with col_run:
    run_clicked = st.button("🔍 Run Query", type="primary", use_container_width=True)
with col_clear:
    if st.button("🗑️ Clear History"):
        st.session_state.history = []
        st.rerun()


# ---------------------------------------------------------------------------
# Execute query
# ---------------------------------------------------------------------------

if run_clicked and question.strip():
    with st.spinner("Translating and executing..."):
        result = copilot.query(question.strip())

    # Store in history
    st.session_state.history.insert(
        0,
        {
            "question": question.strip(),
            "result": result.to_dict(),
            "timestamp": dt.datetime.now().strftime("%H:%M:%S"),
        },
    )

    # Display result
    st.markdown("---")

    if result.success:
        # SQL
        st.subheader("🔧 Generated SQL")
        st.code(result.translation.sql if result.translation else "N/A", language="sql")

        if result.translation and result.translation.explanation:
            st.caption(f"📝 {result.translation.explanation}")

        # Data
        st.subheader("📋 Results")
        if result.execution and result.execution.success:
            st.dataframe(result.execution.data, use_container_width=True)
            st.caption(
                f"{result.execution.row_count} rows returned in "
                f"{result.execution.execution_time_ms:.0f}ms"
                + (" (truncated)" if result.execution.truncated else "")
            )

        # Chart
        if result.chart_config and result.chart_config.get("chart_type") not in ("none", "table"):
            st.subheader("📈 Visualization")
            try:
                from src.visualization.chart_builder import build_chart

                fig = build_chart(
                    result.execution.data
                    if result.execution
                    else __import__("pandas").DataFrame(),
                    result.chart_config,
                    title=question.strip(),
                )
                if fig:
                    st.plotly_chart(fig, use_container_width=True)
            except Exception as exc:
                st.warning(f"Could not render chart: {exc}")

        # Insight
        if result.insight:
            st.subheader("💡 Executive Insight")
            st.info(result.insight)

        if result.recommendations:
            st.subheader("📌 Recommendations")
            for rec in result.recommendations:
                st.markdown(f"- {rec}")

        st.caption(f"Total pipeline time: {result.total_time_ms:.0f}ms")

    else:
        st.error(f"Query failed: {result.error}")


# ---------------------------------------------------------------------------
# History
# ---------------------------------------------------------------------------

if st.session_state.history:
    st.markdown("---")
    st.subheader("📜 Query History")

    for i, entry in enumerate(st.session_state.history):
        result_data = entry["result"]
        status = "✅" if result_data.get("success") else "❌"
        with st.expander(
            f"{status} [{entry['timestamp']}] {entry['question'][:80]}",
            expanded=(i == 0),
        ):
            if result_data.get("sql"):
                st.code(result_data["sql"], language="sql")
            if result_data.get("row_count", 0) > 0:
                st.caption(
                    f"{result_data['row_count']} rows "
                    f"| {result_data.get('execution_time_ms', 0):.0f}ms"
                )
            if result_data.get("insight"):
                st.markdown(f"**Insight:** {result_data['insight']}")
            if result_data.get("error"):
                st.error(result_data["error"])
