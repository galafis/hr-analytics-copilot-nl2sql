"""Shared fixtures for the HR Analytics Copilot test suite."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

from src.data.generator import HRDataGenerator


@pytest.fixture(scope="session")
def project_root() -> Path:
    """Return the project root directory."""
    return Path(__file__).resolve().parent.parent


@pytest.fixture(scope="session")
def test_db_url(tmp_path_factory: pytest.TempPathFactory) -> str:
    """Create and populate a temporary test database."""
    db_dir = tmp_path_factory.mktemp("data")
    db_path = db_dir / "test_hr.db"
    url = f"sqlite:///{db_path}"

    gen = HRDataGenerator(n_employees=200, seed=42)
    gen.generate_all()
    gen.write_to_database(url)

    return url


@pytest.fixture(scope="session")
def generator() -> HRDataGenerator:
    """Return a pre-generated HRDataGenerator instance."""
    gen = HRDataGenerator(n_employees=200, seed=42)
    gen.generate_all()
    return gen


@pytest.fixture(scope="session")
def sample_data(generator: HRDataGenerator) -> dict[str, list[dict[str, Any]]]:
    """Return all generated table data."""
    return generator.get_table_data()
