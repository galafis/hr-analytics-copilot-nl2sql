"""Tests for the safe SQL executor."""

from __future__ import annotations

from src.nl2sql.executor import SafeSQLExecutor


def test_execute_simple_select(test_db_url: str) -> None:
    """Should execute a simple SELECT and return results."""
    executor = SafeSQLExecutor(test_db_url)
    result = executor.execute("SELECT COUNT(*) AS cnt FROM employees")

    assert result.success
    assert result.row_count == 1
    assert "cnt" in result.column_names
    assert result.data.iloc[0]["cnt"] > 0


def test_execute_join_query(test_db_url: str) -> None:
    """Should handle JOIN queries correctly."""
    executor = SafeSQLExecutor(test_db_url)
    result = executor.execute(
        "SELECT d.department_name, COUNT(*) AS emp_count "
        "FROM employees e "
        "JOIN departments d ON e.department_id = d.department_id "
        "GROUP BY d.department_name "
        "ORDER BY emp_count DESC"
    )

    assert result.success
    assert result.row_count > 0
    assert "department_name" in result.column_names
    assert "emp_count" in result.column_names


def test_execute_with_row_limit(test_db_url: str) -> None:
    """Should truncate results exceeding max_rows."""
    executor = SafeSQLExecutor(test_db_url, max_rows=5)
    result = executor.execute("SELECT * FROM employees")

    assert result.success
    assert result.row_count <= 5
    assert result.truncated


def test_execute_invalid_sql(test_db_url: str) -> None:
    """Should return error for invalid SQL."""
    executor = SafeSQLExecutor(test_db_url)
    result = executor.execute("SELECT * FROM nonexistent_table")

    assert not result.success
    assert result.error is not None


def test_execution_time_recorded(test_db_url: str) -> None:
    """Execution time should be recorded."""
    executor = SafeSQLExecutor(test_db_url)
    result = executor.execute("SELECT * FROM departments")

    assert result.success
    assert result.execution_time_ms >= 0


def test_get_table_stats(test_db_url: str) -> None:
    """Should return row counts for all tables."""
    executor = SafeSQLExecutor(test_db_url)
    stats = executor.get_table_stats()

    assert "employees" in stats
    assert "departments" in stats
    assert stats["employees"] > 0
    assert stats["departments"] == 8
