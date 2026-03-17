"""Tests for the chart builder."""

from __future__ import annotations

import pandas as pd

from src.visualization.chart_builder import ChartBuilder, build_chart


def test_bar_chart() -> None:
    """Should build a bar chart from categorical + numeric data."""
    df = pd.DataFrame(
        {
            "department": ["Engineering", "Sales", "HR"],
            "count": [50, 30, 20],
        }
    )
    config = {"chart_type": "bar", "x": "department", "y": "count"}
    fig = ChartBuilder.build(df, config, title="Test Bar")

    assert fig is not None
    assert len(fig.data) > 0


def test_metric_chart() -> None:
    """Should build a metric display for single values."""
    df = pd.DataFrame({"total": [1500]})
    config = {"chart_type": "metric", "value_column": "total"}
    fig = ChartBuilder.build(df, config, title="Total Employees")

    assert fig is not None


def test_scatter_chart() -> None:
    """Should build a scatter plot for two numeric columns."""
    df = pd.DataFrame(
        {
            "salary": [5000, 8000, 12000, 15000],
            "score": [3.2, 3.8, 4.1, 4.5],
        }
    )
    config = {"chart_type": "scatter", "x": "salary", "y": "score"}
    fig = ChartBuilder.build(df, config)

    assert fig is not None


def test_no_chart_for_empty_data() -> None:
    """Should return None for empty DataFrame."""
    df = pd.DataFrame()
    config = {"chart_type": "none"}
    fig = ChartBuilder.build(df, config)

    assert fig is None


def test_table_type_returns_none() -> None:
    """Table chart type should return None (displayed as dataframe)."""
    df = pd.DataFrame({"a": [1], "b": [2]})
    config = {"chart_type": "table"}
    fig = ChartBuilder.build(df, config)

    assert fig is None


def test_convenience_function() -> None:
    """build_chart convenience function should work."""
    df = pd.DataFrame({"cat": ["A", "B"], "val": [10, 20]})
    config = {"chart_type": "bar", "x": "cat", "y": "val"}
    fig = build_chart(df, config, "Test")

    assert fig is not None
