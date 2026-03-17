"""Tests for the SQL safety checker."""

from __future__ import annotations

import pytest

from src.nl2sql.safety import SQLSafetyChecker


@pytest.fixture
def checker() -> SQLSafetyChecker:
    return SQLSafetyChecker()


class TestBlockedKeywords:
    """DDL and DML operations should be blocked."""

    @pytest.mark.parametrize(
        "sql",
        [
            "DROP TABLE employees",
            "DELETE FROM employees WHERE 1=1",
            "INSERT INTO employees VALUES (1, 'test')",
            "UPDATE employees SET status = 'Terminated'",
            "CREATE TABLE hack (id INT)",
            "ALTER TABLE employees ADD COLUMN pwned INT",
            "TRUNCATE TABLE employees",
            "GRANT ALL ON employees TO public",
        ],
    )
    def test_blocked_operations(self, checker: SQLSafetyChecker, sql: str) -> None:
        result = checker.check(sql)
        assert not result.safe
        assert result.reason is not None
        assert "Blocked" in result.reason or "SELECT" in result.reason


class TestValidSelects:
    """Valid SELECT queries should pass."""

    @pytest.mark.parametrize(
        "sql",
        [
            "SELECT * FROM employees",
            "SELECT COUNT(*) FROM employees WHERE status = 'Active'",
            (
                "SELECT d.department_name, COUNT(*) FROM employees e "
                "JOIN departments d ON e.department_id = d.department_id "
                "GROUP BY d.department_name"
            ),
            "SELECT AVG(base_salary) FROM compensation",
        ],
    )
    def test_valid_selects(self, checker: SQLSafetyChecker, sql: str) -> None:
        result = checker.check(sql)
        assert result.safe
        assert result.cleaned_sql is not None


class TestCommentStripping:
    """SQL comments should be stripped before validation."""

    def test_comment_removal(self, checker: SQLSafetyChecker) -> None:
        sql = "SELECT * FROM employees -- this is a comment"
        result = checker.check(sql)
        assert result.safe

    def test_block_comment_removal(self, checker: SQLSafetyChecker) -> None:
        sql = "SELECT * FROM employees /* block comment */"
        result = checker.check(sql)
        assert result.safe


class TestMultipleStatements:
    """Multiple statements should be rejected."""

    def test_semicolon_injection(self, checker: SQLSafetyChecker) -> None:
        sql = "SELECT * FROM employees; DROP TABLE employees"
        result = checker.check(sql)
        assert not result.safe


class TestSubqueryDepth:
    """Excessive subquery nesting should be rejected."""

    def test_deep_nesting(self) -> None:
        checker = SQLSafetyChecker(max_subquery_depth=2)
        sql = "SELECT * FROM (SELECT * FROM (SELECT * FROM (SELECT * FROM employees)))"
        result = checker.check(sql)
        assert not result.safe
        assert "depth" in (result.reason or "").lower()

    def test_acceptable_nesting(self, checker: SQLSafetyChecker) -> None:
        sql = (
            "SELECT * FROM employees "
            "WHERE department_id IN (SELECT department_id FROM departments)"
        )
        result = checker.check(sql)
        assert result.safe


class TestEmptyInput:
    """Empty or whitespace-only input should be rejected."""

    def test_empty_string(self, checker: SQLSafetyChecker) -> None:
        result = checker.check("")
        assert not result.safe

    def test_only_comments(self, checker: SQLSafetyChecker) -> None:
        result = checker.check("-- just a comment")
        assert not result.safe
