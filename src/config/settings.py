"""Centralised application settings using Pydantic v2 BaseSettings."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent


class LLMSettings(BaseSettings):
    """LLM provider configuration."""

    model_config = SettingsConfigDict(env_prefix="OPENAI_")

    api_key: str = Field(default="", alias="OPENAI_API_KEY")
    model: str = Field(default="gpt-4o-mini", alias="OPENAI_MODEL")
    temperature: float = 0.0
    max_tokens: int = 2048


class DatabaseSettings(BaseSettings):
    """Database connection configuration."""

    model_config = SettingsConfigDict(env_prefix="DATABASE_")

    url: str = Field(
        default=f"sqlite:///{PROJECT_ROOT / 'data' / 'raw' / 'hr_analytics.db'}",
        alias="DATABASE_URL",
    )
    echo: bool = Field(default=False, alias="DATABASE_ECHO")


class NL2SQLSettings(BaseSettings):
    """NL2SQL engine configuration."""

    model_config = SettingsConfigDict(env_prefix="NL2SQL_")

    max_rows: int = Field(default=500, alias="NL2SQL_MAX_ROWS")
    timeout_seconds: int = Field(default=30, alias="NL2SQL_TIMEOUT_SECONDS")
    allow_joins: bool = Field(default=True, alias="NL2SQL_ALLOW_JOINS")
    max_join_depth: int = Field(default=3, alias="NL2SQL_MAX_JOIN_DEPTH")


class APISettings(BaseSettings):
    """API server configuration."""

    model_config = SettingsConfigDict(env_prefix="API_")

    host: str = Field(default="0.0.0.0", alias="API_HOST")  # noqa: S104
    port: int = Field(default=8000, alias="API_PORT")
    debug: bool = Field(default=False, alias="API_DEBUG")


class AppSettings(BaseSettings):
    """Root settings aggregating all sub-configurations."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    llm: LLMSettings = Field(default_factory=LLMSettings)
    database: DatabaseSettings = Field(default_factory=DatabaseSettings)
    nl2sql: NL2SQLSettings = Field(default_factory=NL2SQLSettings)
    api: APISettings = Field(default_factory=APISettings)

    project_root: Path = PROJECT_ROOT


@lru_cache(maxsize=1)
def get_settings() -> AppSettings:
    """Return cached application settings singleton."""
    return AppSettings()
