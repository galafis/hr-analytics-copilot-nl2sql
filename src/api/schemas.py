"""Pydantic v2 request/response schemas for the HR Analytics Copilot API."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field

# ---------------------------------------------------------------------------
# Requests
# ---------------------------------------------------------------------------


class QueryRequest(BaseModel):
    """Natural language question submitted by the user."""

    question: str = Field(
        ..., min_length=3, max_length=500, examples=["How many employees per department?"]
    )
    max_rows: int = Field(default=500, ge=1, le=5000)


# ---------------------------------------------------------------------------
# Responses
# ---------------------------------------------------------------------------


class QueryResponse(BaseModel):
    """Full copilot response including SQL, data, chart, and insight."""

    question: str
    success: bool
    sql: str | None = None
    sql_explanation: str | None = None
    translation_mode: str | None = None
    row_count: int = 0
    column_names: list[str] = Field(default_factory=list)
    data: list[dict[str, Any]] = Field(default_factory=list)
    execution_time_ms: float = 0.0
    truncated: bool = False
    chart_config: dict[str, Any] | None = None
    insight: str | None = None
    recommendations: list[str] = Field(default_factory=list)
    total_time_ms: float = 0.0
    error: str | None = None


class HealthResponse(BaseModel):
    """Service health status."""

    status: str = "healthy"
    database_connected: bool = True
    tables_loaded: int = 0
    total_rows: int = 0


class SchemaResponse(BaseModel):
    """Database schema summary."""

    tables: list[dict[str, Any]] = Field(default_factory=list)


class TemplateResponse(BaseModel):
    """Available query templates for offline mode."""

    templates: list[dict[str, str]] = Field(default_factory=list)
    mode: str = "template"


class HistoryEntry(BaseModel):
    """A single query history entry."""

    question: str
    sql: str | None = None
    success: bool
    row_count: int = 0
    timestamp: str = ""
