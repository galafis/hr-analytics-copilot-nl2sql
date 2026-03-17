"""Tests for the schema inspector."""

from __future__ import annotations

from src.nl2sql.schema_inspector import SchemaInspector


def test_inspect_schema(test_db_url: str) -> None:
    """Should detect all 8 tables in the test database."""
    inspector = SchemaInspector(test_db_url)
    schema = inspector.inspect_schema()

    assert len(schema.tables) == 8
    assert "employees" in schema.table_names
    assert "departments" in schema.table_names


def test_column_info(test_db_url: str) -> None:
    """Employees table should have expected columns."""
    inspector = SchemaInspector(test_db_url)
    schema = inspector.inspect_schema()

    emp_cols = schema.column_names["employees"]
    assert "employee_id" in emp_cols
    assert "first_name" in emp_cols
    assert "department_id" in emp_cols


def test_foreign_keys_detected(test_db_url: str) -> None:
    """Foreign keys should be detected."""
    inspector = SchemaInspector(test_db_url)
    schema = inspector.inspect_schema()

    emp_fks = schema.tables["employees"].foreign_keys
    fk_cols = {fk["column"] for fk in emp_fks}
    assert "department_id" in fk_cols
    assert "position_id" in fk_cols


def test_join_paths(test_db_url: str) -> None:
    """Join paths should be derived from foreign keys."""
    inspector = SchemaInspector(test_db_url)
    schema = inspector.inspect_schema()
    paths = schema.get_join_paths()

    assert len(paths) > 0
    path_strs = [f"{p['from_table']}.{p['from_column']}" for p in paths]
    assert "employees.department_id" in path_strs


def test_format_schema_for_prompt(test_db_url: str) -> None:
    """Formatted schema should contain table and column descriptions."""
    inspector = SchemaInspector(test_db_url)
    text = inspector.format_schema_for_prompt()

    assert "employees" in text
    assert "department_id" in text
    assert "Join Paths" in text


def test_validate_sql_valid_query(test_db_url: str) -> None:
    """Valid SQL should produce no validation errors."""
    inspector = SchemaInspector(test_db_url)
    errors = inspector.validate_sql_references("SELECT employee_id FROM employees")
    # Should not have errors for known tables/columns
    unknown_errors = [e for e in errors if "Unknown table" in e]
    assert len(unknown_errors) == 0
