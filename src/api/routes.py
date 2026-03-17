"""FastAPI route definitions for the HR Analytics Copilot."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException, Request
from loguru import logger

from src.api.schemas import (
    HealthResponse,
    QueryRequest,
    QueryResponse,
    SchemaResponse,
    TemplateResponse,
)

router = APIRouter()


# ---------------------------------------------------------------------------
# Health
# ---------------------------------------------------------------------------


@router.get("/health", response_model=HealthResponse, tags=["system"])
def health_check(request: Request) -> HealthResponse:
    """Return service health and database status."""
    copilot = request.app.state.copilot
    try:
        schema_summary = copilot.get_schema_summary()
        tables = schema_summary.get("tables", [])
        total_rows = sum(t.get("rows", 0) for t in tables)
        return HealthResponse(
            status="healthy",
            database_connected=True,
            tables_loaded=len(tables),
            total_rows=total_rows,
        )
    except Exception as exc:
        logger.error("Health check failed: {}", exc)
        return HealthResponse(
            status="degraded",
            database_connected=False,
        )


# ---------------------------------------------------------------------------
# Query
# ---------------------------------------------------------------------------


@router.post("/query", response_model=QueryResponse, tags=["copilot"])
def execute_query(request: Request, body: QueryRequest) -> QueryResponse:
    """Execute a natural language query against the HR database."""
    copilot = request.app.state.copilot

    try:
        result = copilot.query(body.question)
        response_data: dict[str, Any] = result.to_dict()
        return QueryResponse(**response_data)
    except Exception as exc:
        logger.exception("Query execution error")
        raise HTTPException(status_code=500, detail=str(exc)) from exc


# ---------------------------------------------------------------------------
# Schema
# ---------------------------------------------------------------------------


@router.get("/schema", response_model=SchemaResponse, tags=["metadata"])
def get_schema(request: Request) -> SchemaResponse:
    """Return the database schema summary."""
    copilot = request.app.state.copilot
    summary = copilot.get_schema_summary()
    return SchemaResponse(tables=summary.get("tables", []))


# ---------------------------------------------------------------------------
# Templates
# ---------------------------------------------------------------------------


@router.get("/templates", response_model=TemplateResponse, tags=["metadata"])
def get_templates(request: Request) -> TemplateResponse:
    """Return available query templates for offline mode."""
    copilot = request.app.state.copilot
    templates = copilot.get_available_templates()
    return TemplateResponse(templates=templates, mode="template")
