"""Tests for the end-to-end copilot pipeline."""

from __future__ import annotations

from src.nl2sql.copilot import HRAnalyticsCopilot


def test_copilot_query_success(test_db_url: str) -> None:
    """Full pipeline should succeed for a known template question."""
    copilot = HRAnalyticsCopilot(db_url=test_db_url, api_key="")
    result = copilot.query("How many employees per department?")

    assert result.success
    assert result.translation is not None
    assert result.translation.sql is not None
    assert result.execution is not None
    assert result.execution.row_count > 0
    assert result.chart_config is not None
    assert result.insight is not None
    assert result.total_time_ms > 0


def test_copilot_query_failure(test_db_url: str) -> None:
    """Unknown questions should return a meaningful error."""
    copilot = HRAnalyticsCopilot(db_url=test_db_url, api_key="")
    result = copilot.query("What is quantum entanglement?")

    assert not result.success
    assert result.error is not None


def test_copilot_schema_summary(test_db_url: str) -> None:
    """Schema summary should list all tables with row counts."""
    copilot = HRAnalyticsCopilot(db_url=test_db_url, api_key="")
    summary = copilot.get_schema_summary()

    assert "tables" in summary
    assert len(summary["tables"]) == 8
    table_names = {t["name"] for t in summary["tables"]}
    assert "employees" in table_names


def test_copilot_to_dict(test_db_url: str) -> None:
    """CopilotResult.to_dict should produce JSON-safe output."""
    copilot = HRAnalyticsCopilot(db_url=test_db_url, api_key="")
    result = copilot.query("Average salary by department")

    data = result.to_dict()
    assert isinstance(data, dict)
    assert "question" in data
    assert "success" in data
    if result.success:
        assert "data" in data
        assert "sql" in data


def test_copilot_chart_suggestion(test_db_url: str) -> None:
    """Chart config should suggest an appropriate chart type."""
    copilot = HRAnalyticsCopilot(db_url=test_db_url, api_key="")
    result = copilot.query("Employees per department")

    assert result.success
    assert result.chart_config is not None
    assert result.chart_config["chart_type"] in ("bar", "table", "metric", "scatter", "pie")


def test_copilot_recommendations(test_db_url: str) -> None:
    """Results should include recommendations."""
    copilot = HRAnalyticsCopilot(db_url=test_db_url, api_key="")
    result = copilot.query("Show turnover rate by department")

    assert result.success
    assert len(result.recommendations) > 0


def test_copilot_available_templates(test_db_url: str) -> None:
    """Template listing should work."""
    copilot = HRAnalyticsCopilot(db_url=test_db_url, api_key="")
    templates = copilot.get_available_templates()
    assert len(templates) > 5
