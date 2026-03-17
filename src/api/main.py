"""FastAPI application factory with lifespan management."""

from __future__ import annotations

import typing
from contextlib import asynccontextmanager
from pathlib import Path

if typing.TYPE_CHECKING:
    from collections.abc import AsyncGenerator

from fastapi import FastAPI
from loguru import logger

from src.api.routes import router
from src.config.settings import get_settings
from src.nl2sql.copilot import HRAnalyticsCopilot


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """Initialise the copilot on startup and clean up on shutdown."""
    settings = get_settings()

    # Ensure the database exists
    db_path = settings.database.url.replace("sqlite:///", "")
    if not Path(db_path).exists():
        logger.warning("Database not found at {} — generating synthetic data", db_path)
        from src.data.generator import HRDataGenerator

        gen = HRDataGenerator()
        gen.generate_all()
        gen.write_to_database(settings.database.url)

    # Initialise copilot
    copilot = HRAnalyticsCopilot(
        db_url=settings.database.url,
        api_key=settings.llm.api_key,
        model=settings.llm.model,
        max_rows=settings.nl2sql.max_rows,
        timeout_seconds=settings.nl2sql.timeout_seconds,
    )

    app.state.copilot = copilot
    logger.info(
        "HR Analytics Copilot initialised (mode={})", "llm" if settings.llm.api_key else "template"
    )

    yield

    logger.info("HR Analytics Copilot shutting down")


def create_app() -> FastAPI:
    """Create and configure the FastAPI application."""
    app = FastAPI(
        title="HR Analytics Copilot",
        description=(
            "Natural Language to SQL copilot for HR analytics. "
            "Ask questions in plain language and get SQL queries, "
            "results, charts, and executive insights."
        ),
        version="1.0.0",
        lifespan=lifespan,
    )
    app.include_router(router, prefix="/api/v1")
    return app


app = create_app()
