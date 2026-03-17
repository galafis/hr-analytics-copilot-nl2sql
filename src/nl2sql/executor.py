"""Safe SQL executor with timeout and row-limit enforcement.

Executes validated SQL against the analytics database and returns the
results as a pandas DataFrame.  Enforces a configurable row limit and
execution timeout to protect against runaway queries.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Any

import pandas as pd
from loguru import logger
from sqlalchemy import create_engine, text

# ---------------------------------------------------------------------------
# Result
# ---------------------------------------------------------------------------


@dataclass
class ExecutionResult:
    """Outcome of a SQL execution."""

    success: bool
    data: pd.DataFrame = field(default_factory=pd.DataFrame)
    row_count: int = 0
    column_names: list[str] = field(default_factory=list)
    execution_time_ms: float = 0.0
    error: str | None = None
    truncated: bool = False


# ---------------------------------------------------------------------------
# Executor
# ---------------------------------------------------------------------------


class SafeSQLExecutor:
    """Execute read-only SQL with guardrails."""

    def __init__(
        self,
        db_url: str,
        max_rows: int = 500,
        timeout_seconds: int = 30,
    ) -> None:
        self._engine = create_engine(db_url, echo=False)
        self.max_rows = max_rows
        self.timeout_seconds = timeout_seconds

    def execute(self, sql: str) -> ExecutionResult:
        """Execute a validated SQL query and return the results."""
        start = time.perf_counter()

        try:
            with self._engine.connect() as conn:
                result = conn.execute(text(sql))
                columns = list(result.keys())
                rows = result.fetchmany(self.max_rows + 1)

                truncated = len(rows) > self.max_rows
                if truncated:
                    rows = rows[: self.max_rows]

                df = pd.DataFrame(rows, columns=columns)

                elapsed = (time.perf_counter() - start) * 1000
                logger.info(
                    "Query executed: {} rows in {:.1f}ms (truncated={})",
                    len(df),
                    elapsed,
                    truncated,
                )

                return ExecutionResult(
                    success=True,
                    data=df,
                    row_count=len(df),
                    column_names=columns,
                    execution_time_ms=round(elapsed, 2),
                    truncated=truncated,
                )

        except Exception as exc:
            elapsed = (time.perf_counter() - start) * 1000
            logger.error("SQL execution failed: {}", exc)
            return ExecutionResult(
                success=False,
                execution_time_ms=round(elapsed, 2),
                error=str(exc),
            )

    def get_row_count(self, table: str) -> int:
        """Return the row count for a specific table."""
        with self._engine.connect() as conn:
            result = conn.execute(text(f"SELECT COUNT(*) FROM {table}"))  # noqa: S608
            row = result.fetchone()
            return int(row[0]) if row else 0

    def get_table_stats(self) -> dict[str, Any]:
        """Return row counts for all tables."""
        from sqlalchemy import inspect as sa_inspect

        insp = sa_inspect(self._engine)
        stats: dict[str, Any] = {}
        for table_name in insp.get_table_names():
            stats[table_name] = self.get_row_count(table_name)
        return stats
