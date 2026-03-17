"""Tests for application settings."""

from __future__ import annotations

from pathlib import Path

from src.config.settings import AppSettings, get_settings


def test_default_settings() -> None:
    """Default settings should load without errors."""
    settings = AppSettings()
    assert settings.llm.model == "gpt-4o-mini"
    assert settings.llm.temperature == 0.0
    assert settings.database.echo is False
    assert settings.nl2sql.max_rows == 500
    assert settings.api.port == 8000


def test_get_settings_singleton() -> None:
    """get_settings should return the same instance."""
    s1 = get_settings()
    s2 = get_settings()
    assert s1 is s2


def test_project_root() -> None:
    """Project root should point to a valid directory."""
    settings = AppSettings()
    assert isinstance(settings.project_root, Path)
    assert settings.project_root.exists()


def test_database_url_default() -> None:
    """Default database URL should use SQLite."""
    settings = AppSettings()
    assert "sqlite" in settings.database.url
