"""Tests for the database schema definition."""

from __future__ import annotations

from src.data.schema import ALL_TABLES, TABLE_DESCRIPTIONS, metadata


def test_all_tables_defined() -> None:
    """ALL_TABLES should contain 8 table objects."""
    assert len(ALL_TABLES) == 8


def test_table_descriptions_complete() -> None:
    """Every table should have a description."""
    for table in ALL_TABLES:
        assert table.name in TABLE_DESCRIPTIONS
        assert len(TABLE_DESCRIPTIONS[table.name]) > 0


def test_metadata_has_tables() -> None:
    """SQLAlchemy metadata should contain all tables."""
    assert len(metadata.tables) == 8


def test_employees_table_columns() -> None:
    """Employees table should have expected columns."""
    emp_table = metadata.tables["employees"]
    col_names = {c.name for c in emp_table.columns}
    expected = {
        "employee_id",
        "first_name",
        "last_name",
        "email",
        "gender",
        "birth_date",
        "hire_date",
        "termination_date",
        "department_id",
        "position_id",
        "manager_id",
        "employment_type",
        "work_location",
        "city",
        "state",
        "status",
    }
    assert expected.issubset(col_names)


def test_foreign_keys_exist() -> None:
    """Key tables should have foreign key constraints."""
    emp_table = metadata.tables["employees"]
    fk_cols = {fk.parent.name for fk in emp_table.foreign_keys}
    assert "department_id" in fk_cols
    assert "position_id" in fk_cols
