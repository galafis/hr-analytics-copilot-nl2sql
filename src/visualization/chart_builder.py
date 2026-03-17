"""Automatic chart generation from query results.

Given a pandas DataFrame and a chart configuration dict (from CopilotResult),
creates a Plotly figure ready for display in Streamlit or export.
"""

from __future__ import annotations

from typing import Any

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from loguru import logger

# ---------------------------------------------------------------------------
# Corporate colour palette
# ---------------------------------------------------------------------------

COLORS = [
    "#2563EB",  # Blue
    "#7C3AED",  # Purple
    "#059669",  # Emerald
    "#D97706",  # Amber
    "#DC2626",  # Red
    "#0891B2",  # Cyan
    "#4F46E5",  # Indigo
    "#CA8A04",  # Yellow
]

TEMPLATE = "plotly_white"


# ---------------------------------------------------------------------------
# Builder
# ---------------------------------------------------------------------------


class ChartBuilder:
    """Build Plotly charts from query results and auto-detected config."""

    @staticmethod
    def build(
        df: pd.DataFrame,
        chart_config: dict[str, Any],
        title: str = "",
    ) -> go.Figure | None:
        """Create a Plotly figure from data and chart configuration."""
        chart_type = chart_config.get("chart_type", "table")

        if chart_type == "none" or df.empty:
            return None

        builder_map = {
            "bar": ChartBuilder._build_bar,
            "scatter": ChartBuilder._build_scatter,
            "metric": ChartBuilder._build_metric,
            "pie": ChartBuilder._build_pie,
            "line": ChartBuilder._build_line,
        }

        builder = builder_map.get(chart_type)
        if builder is None:
            logger.info("No chart builder for type '{}' — returning None", chart_type)
            return None

        try:
            fig = builder(df, chart_config, title)
            fig.update_layout(
                template=TEMPLATE,
                font={"family": "Inter, sans-serif", "size": 12},
                margin={"l": 40, "r": 40, "t": 60, "b": 40},
                height=420,
            )
            return fig
        except Exception as exc:
            logger.error("Chart build failed: {}", exc)
            return None

    # ── Chart types ──────────────────────────────────────────────

    @staticmethod
    def _build_bar(
        df: pd.DataFrame,
        config: dict[str, Any],
        title: str,
    ) -> go.Figure:
        x = config.get("x", df.columns[0])
        y = config.get("y", df.columns[1] if len(df.columns) > 1 else df.columns[0])

        fig = px.bar(
            df,
            x=x,
            y=y,
            title=title or f"{y} by {x}",
            color_discrete_sequence=COLORS,
            text_auto=True,
        )
        fig.update_traces(textposition="outside")
        fig.update_layout(xaxis_title=x, yaxis_title=y)
        return fig

    @staticmethod
    def _build_scatter(
        df: pd.DataFrame,
        config: dict[str, Any],
        title: str,
    ) -> go.Figure:
        x = config.get("x", df.columns[0])
        y = config.get("y", df.columns[1] if len(df.columns) > 1 else df.columns[0])

        fig = px.scatter(
            df,
            x=x,
            y=y,
            title=title or f"{y} vs {x}",
            color_discrete_sequence=COLORS,
        )
        return fig

    @staticmethod
    def _build_metric(
        df: pd.DataFrame,
        config: dict[str, Any],
        title: str,
    ) -> go.Figure:
        col = config.get("value_column", df.columns[0])
        value = df.iloc[0][col]

        fig = go.Figure(
            go.Indicator(
                mode="number",
                value=float(value) if isinstance(value, (int, float)) else 0,
                title={"text": title or col},
            )
        )
        return fig

    @staticmethod
    def _build_pie(
        df: pd.DataFrame,
        config: dict[str, Any],
        title: str,
    ) -> go.Figure:
        labels = config.get("labels", df.columns[0])
        values = config.get("values", df.columns[1] if len(df.columns) > 1 else df.columns[0])

        fig = px.pie(
            df,
            names=labels,
            values=values,
            title=title or f"Distribution of {labels}",
            color_discrete_sequence=COLORS,
        )
        return fig

    @staticmethod
    def _build_line(
        df: pd.DataFrame,
        config: dict[str, Any],
        title: str,
    ) -> go.Figure:
        x = config.get("x", df.columns[0])
        y = config.get("y", df.columns[1] if len(df.columns) > 1 else df.columns[0])

        fig = px.line(
            df,
            x=x,
            y=y,
            title=title or f"{y} over {x}",
            color_discrete_sequence=COLORS,
            markers=True,
        )
        return fig


def build_chart(
    df: pd.DataFrame,
    chart_config: dict[str, Any],
    title: str = "",
) -> go.Figure | None:
    """Convenience function for building a chart."""
    return ChartBuilder.build(df, chart_config, title)
