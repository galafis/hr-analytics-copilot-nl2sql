"""Tests for the FastAPI API layer."""

from __future__ import annotations

from src.api.schemas import (
    HealthResponse,
    QueryRequest,
    QueryResponse,
    SchemaResponse,
    TemplateResponse,
)


class TestSchemaValidation:
    """Pydantic schema validation tests."""

    def test_query_request_valid(self) -> None:
        req = QueryRequest(question="How many employees?")
        assert req.question == "How many employees?"
        assert req.max_rows == 500

    def test_query_request_custom_max_rows(self) -> None:
        req = QueryRequest(question="Test question", max_rows=100)
        assert req.max_rows == 100

    def test_query_response_success(self) -> None:
        resp = QueryResponse(
            question="Test",
            success=True,
            sql="SELECT 1",
            row_count=1,
            column_names=["col1"],
            data=[{"col1": 1}],
        )
        assert resp.success
        assert resp.sql == "SELECT 1"

    def test_query_response_error(self) -> None:
        resp = QueryResponse(
            question="Test",
            success=False,
            error="Something went wrong",
        )
        assert not resp.success
        assert resp.error is not None

    def test_health_response(self) -> None:
        resp = HealthResponse(
            status="healthy",
            database_connected=True,
            tables_loaded=8,
            total_rows=10000,
        )
        assert resp.status == "healthy"
        assert resp.tables_loaded == 8

    def test_schema_response(self) -> None:
        resp = SchemaResponse(tables=[{"name": "employees", "rows": 2000}])
        assert len(resp.tables) == 1

    def test_template_response(self) -> None:
        resp = TemplateResponse(
            templates=[{"explanation": "Count employees", "sql_preview": "SELECT..."}],
            mode="template",
        )
        assert len(resp.templates) == 1
        assert resp.mode == "template"
