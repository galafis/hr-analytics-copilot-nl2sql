"""SQL safety checks — block dangerous or disallowed operations.

This module implements a multi-layer defence to ensure that only safe,
read-only SQL queries reach the database:

1. **Keyword blocklist** — rejects DDL (CREATE, DROP, ALTER, TRUNCATE),
   DML (INSERT, UPDATE, DELETE, MERGE), and administrative commands.
2. **Statement-type validation** — only SELECT statements are allowed.
3. **Comment / multi-statement stripping** — removes SQL comments and
   rejects queries that contain multiple semicolons (batched statements).
4. **Subquery depth limit** — prevents excessively nested subqueries.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

import sqlparse
from loguru import logger

# ---------------------------------------------------------------------------
# Result
# ---------------------------------------------------------------------------


@dataclass
class SafetyCheckResult:
    """Outcome of a SQL safety check."""

    safe: bool
    reason: str | None = None
    cleaned_sql: str | None = None


# ---------------------------------------------------------------------------
# Blocked patterns
# ---------------------------------------------------------------------------

BLOCKED_KEYWORDS: set[str] = {
    # DDL
    "CREATE",
    "DROP",
    "ALTER",
    "TRUNCATE",
    "RENAME",
    # DML (write)
    "INSERT",
    "UPDATE",
    "DELETE",
    "MERGE",
    "REPLACE",
    # Admin / system
    "GRANT",
    "REVOKE",
    "EXEC",
    "EXECUTE",
    "CALL",
    "ATTACH",
    "DETACH",
    "VACUUM",
    "PRAGMA",
    "LOAD",
    "COPY",
}

BLOCKED_PATTERN = re.compile(
    r"\b(" + "|".join(BLOCKED_KEYWORDS) + r")\b",
    re.IGNORECASE,
)

COMMENT_PATTERN = re.compile(r"(--[^\n]*|/\*.*?\*/)", re.DOTALL)

MAX_SUBQUERY_DEPTH = 3


# ---------------------------------------------------------------------------
# Checker
# ---------------------------------------------------------------------------


class SQLSafetyChecker:
    """Validate that a SQL string is safe for read-only execution."""

    def __init__(self, max_subquery_depth: int = MAX_SUBQUERY_DEPTH) -> None:
        self.max_subquery_depth = max_subquery_depth

    def check(self, sql: str) -> SafetyCheckResult:
        """Run all safety checks and return a combined result."""
        # Step 1: strip comments
        cleaned = COMMENT_PATTERN.sub("", sql).strip()
        if not cleaned:
            return SafetyCheckResult(safe=False, reason="Empty SQL after comment removal")

        # Step 2: reject multiple statements
        statements = [s.strip() for s in cleaned.split(";") if s.strip()]
        if len(statements) > 1:
            return SafetyCheckResult(
                safe=False,
                reason="Multiple SQL statements detected — only single SELECT is allowed",
            )
        cleaned = statements[0]

        # Step 3: keyword blocklist
        match = BLOCKED_PATTERN.search(cleaned)
        if match:
            keyword = match.group(1).upper()
            logger.warning("Blocked SQL keyword detected: {}", keyword)
            return SafetyCheckResult(
                safe=False,
                reason=f"Blocked operation: {keyword} is not allowed",
            )

        # Step 4: must be a SELECT
        parsed = sqlparse.parse(cleaned)
        if not parsed:
            return SafetyCheckResult(safe=False, reason="Could not parse SQL")

        stmt_type = parsed[0].get_type()
        if stmt_type != "SELECT":
            return SafetyCheckResult(
                safe=False,
                reason=f"Only SELECT queries are allowed (got: {stmt_type})",
            )

        # Step 5: subquery depth
        depth = self._measure_subquery_depth(cleaned)
        if depth > self.max_subquery_depth:
            return SafetyCheckResult(
                safe=False,
                reason=(
                    f"Subquery nesting depth {depth} exceeds maximum of {self.max_subquery_depth}"
                ),
            )

        # Step 6: format for readability
        formatted = sqlparse.format(
            cleaned,
            reindent=True,
            keyword_case="upper",
        )

        return SafetyCheckResult(safe=True, cleaned_sql=formatted)

    @staticmethod
    def _measure_subquery_depth(sql: str) -> int:
        """Count the maximum nesting depth of parenthesised SELECT."""
        depth = 0
        max_depth = 0
        sql_upper = sql.upper()
        i = 0
        while i < len(sql_upper):
            if sql_upper[i] == "(":
                depth += 1
                max_depth = max(max_depth, depth)
            elif sql_upper[i] == ")":
                depth = max(0, depth - 1)
            i += 1
        return max_depth
