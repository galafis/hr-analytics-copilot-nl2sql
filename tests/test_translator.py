"""Tests for the NL2SQL translator (template mode)."""

from __future__ import annotations

import pytest

from src.nl2sql.schema_inspector import SchemaInspector
from src.nl2sql.translator import NL2SQLTranslator


@pytest.fixture
def translator(test_db_url: str) -> NL2SQLTranslator:
    """Return a translator in template mode (no API key)."""
    inspector = SchemaInspector(test_db_url)
    return NL2SQLTranslator(schema_inspector=inspector, api_key="")


class TestTemplateTranslation:
    """Template-based translation tests."""

    @pytest.mark.parametrize(
        "question",
        [
            "How many employees are there?",
            "Quantos funcionários temos?",
        ],
    )
    def test_headcount_query(self, translator: NL2SQLTranslator, question: str) -> None:
        result = translator.translate(question)
        assert result.success
        assert result.sql is not None
        assert "employees" in result.sql.lower()
        assert result.mode == "template"

    @pytest.mark.parametrize(
        "question",
        [
            "Employees per department",
            "Funcionários por departamento",
        ],
    )
    def test_dept_distribution(self, translator: NL2SQLTranslator, question: str) -> None:
        result = translator.translate(question)
        assert result.success
        assert result.sql is not None
        assert "department" in result.sql.lower()

    def test_salary_query(self, translator: NL2SQLTranslator) -> None:
        result = translator.translate("What is the average salary by department?")
        assert result.success
        assert "avg" in (result.sql or "").lower()

    def test_turnover_query(self, translator: NL2SQLTranslator) -> None:
        result = translator.translate("Show turnover rate by department")
        assert result.success
        assert "terminated" in (result.sql or "").lower()

    def test_training_query(self, translator: NL2SQLTranslator) -> None:
        result = translator.translate("Training completion summary")
        assert result.success
        assert "training" in (result.sql or "").lower()

    def test_performance_query(self, translator: NL2SQLTranslator) -> None:
        result = translator.translate("Performance scores by department")
        assert result.success
        assert "performance" in (result.sql or "").lower()

    def test_absence_query(self, translator: NL2SQLTranslator) -> None:
        result = translator.translate("Absence summary by type")
        assert result.success
        assert "absences" in (result.sql or "").lower()

    def test_recruitment_query(self, translator: NL2SQLTranslator) -> None:
        result = translator.translate("Recruitment pipeline status")
        assert result.success
        assert "recruitment" in (result.sql or "").lower()

    def test_gender_query(self, translator: NL2SQLTranslator) -> None:
        result = translator.translate("Gender distribution")
        assert result.success
        assert "gender" in (result.sql or "").lower()

    def test_unknown_question(self, translator: NL2SQLTranslator) -> None:
        result = translator.translate("What is the meaning of life?")
        assert not result.success
        assert result.error is not None

    def test_generated_sql_passes_safety(self, translator: NL2SQLTranslator) -> None:
        result = translator.translate("How many employees?")
        assert result.success
        assert result.safety_check is not None
        assert result.safety_check.safe


class TestAvailableTemplates:
    """Template listing tests."""

    def test_templates_available(self, translator: NL2SQLTranslator) -> None:
        templates = translator.get_available_templates()
        assert len(templates) > 5
        for t in templates:
            assert "explanation" in t
            assert "sql_preview" in t
