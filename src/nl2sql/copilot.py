"""HR Analytics Copilot — end-to-end NL2SQL pipeline orchestrator.

Ties together: translation → safety → execution → visualization → insight.
This is the main entry-point that API and dashboard layers call.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Any

import pandas as pd
from loguru import logger

from src.nl2sql.executor import ExecutionResult, SafeSQLExecutor
from src.nl2sql.safety import SQLSafetyChecker
from src.nl2sql.schema_inspector import SchemaInspector
from src.nl2sql.translator import NL2SQLTranslator, TranslationResult

# ---------------------------------------------------------------------------
# Pipeline result
# ---------------------------------------------------------------------------


@dataclass
class CopilotResult:
    """Full result of a copilot query."""

    question: str
    translation: TranslationResult | None = None
    execution: ExecutionResult | None = None
    chart_config: dict[str, Any] | None = None
    insight: str | None = None
    recommendations: list[str] = field(default_factory=list)
    total_time_ms: float = 0.0
    success: bool = False
    error: str | None = None

    def to_dict(self) -> dict[str, Any]:
        """Serialise to a JSON-safe dictionary."""
        data: dict[str, Any] = {
            "question": self.question,
            "success": self.success,
            "total_time_ms": round(self.total_time_ms, 2),
        }
        if self.translation:
            data["sql"] = self.translation.sql
            data["sql_explanation"] = self.translation.explanation
            data["translation_mode"] = self.translation.mode
        if self.execution:
            data["row_count"] = self.execution.row_count
            data["column_names"] = self.execution.column_names
            data["execution_time_ms"] = self.execution.execution_time_ms
            data["truncated"] = self.execution.truncated
            if self.execution.success:
                data["data"] = self.execution.data.to_dict(orient="records")
        if self.chart_config:
            data["chart_config"] = self.chart_config
        if self.insight:
            data["insight"] = self.insight
        if self.recommendations:
            data["recommendations"] = self.recommendations
        if self.error:
            data["error"] = self.error
        return data


# ---------------------------------------------------------------------------
# Copilot
# ---------------------------------------------------------------------------


class HRAnalyticsCopilot:
    """Orchestrate the full NL2SQL pipeline."""

    def __init__(
        self,
        db_url: str,
        api_key: str = "",
        model: str = "gpt-4o-mini",
        max_rows: int = 500,
        timeout_seconds: int = 30,
    ) -> None:
        self._inspector = SchemaInspector(db_url)
        self._translator = NL2SQLTranslator(
            schema_inspector=self._inspector,
            api_key=api_key,
            model=model,
        )
        self._executor = SafeSQLExecutor(
            db_url=db_url,
            max_rows=max_rows,
            timeout_seconds=timeout_seconds,
        )
        self._safety = SQLSafetyChecker()
        self._db_url = db_url

    def query(self, question: str) -> CopilotResult:
        """Execute the full pipeline: question → SQL → results → insight."""
        start = time.perf_counter()
        result = CopilotResult(question=question)

        # Step 1: Translate NL → SQL
        translation = self._translator.translate(question)
        result.translation = translation

        if not translation.success or not translation.sql:
            result.error = translation.error or "Translation failed"
            result.total_time_ms = (time.perf_counter() - start) * 1000
            return result

        # Step 2: Execute SQL
        execution = self._executor.execute(translation.sql)
        result.execution = execution

        if not execution.success:
            result.error = execution.error or "Execution failed"
            result.total_time_ms = (time.perf_counter() - start) * 1000
            return result

        # Step 3: Auto-detect chart type
        result.chart_config = self._suggest_chart(execution.data, execution.column_names)

        # Step 4: Generate insight
        insight, recommendations = self._generate_insight(
            question, execution.data, execution.column_names
        )
        result.insight = insight
        result.recommendations = recommendations

        result.success = True
        result.total_time_ms = (time.perf_counter() - start) * 1000

        logger.info(
            "Copilot query completed in {:.0f}ms: '{}' → {} rows",
            result.total_time_ms,
            question[:50],
            execution.row_count,
        )
        return result

    def get_schema_summary(self) -> dict[str, Any]:
        """Return a summary of the database schema."""
        schema = self._inspector.inspect_schema()
        stats = self._executor.get_table_stats()

        summary: dict[str, Any] = {"tables": []}
        for name, info in schema.tables.items():
            summary["tables"].append(
                {
                    "name": name,
                    "description": info.description,
                    "columns": len(info.columns),
                    "rows": stats.get(name, 0),
                }
            )
        return summary

    def get_available_templates(self) -> list[dict[str, str]]:
        """Return available template patterns for offline mode."""
        return self._translator.get_available_templates()

    # ── Chart suggestion ─────────────────────────────────────────

    @staticmethod
    def _suggest_chart(
        df: pd.DataFrame,
        columns: list[str],
    ) -> dict[str, Any]:
        """Suggest the best chart type based on data shape and column types."""
        if df.empty:
            return {"chart_type": "none", "reason": "No data to visualise"}

        n_rows, n_cols = df.shape
        numeric_cols = df.select_dtypes(include=["number"]).columns.tolist()
        categorical_cols = [c for c in columns if c not in numeric_cols]

        # Single value
        if n_rows == 1 and n_cols == 1:
            return {
                "chart_type": "metric",
                "value_column": columns[0],
                "reason": "Single scalar value",
            }

        # One categorical + one numeric → bar chart
        if len(categorical_cols) >= 1 and len(numeric_cols) >= 1:
            return {
                "chart_type": "bar",
                "x": categorical_cols[0],
                "y": numeric_cols[0],
                "reason": "Categorical × numeric data",
            }

        # Two numeric columns → scatter
        if len(numeric_cols) >= 2 and len(categorical_cols) == 0:
            return {
                "chart_type": "scatter",
                "x": numeric_cols[0],
                "y": numeric_cols[1],
                "reason": "Two numeric dimensions",
            }

        # Multiple numeric → table (too complex for auto-chart)
        if len(numeric_cols) > 2:
            return {
                "chart_type": "table",
                "reason": "Multiple numeric columns — use table view",
            }

        return {
            "chart_type": "table",
            "reason": "Default to table for complex data shapes",
        }

    # ── Insight generation ───────────────────────────────────────

    @staticmethod
    def _generate_insight(
        question: str,
        df: pd.DataFrame,
        columns: list[str],
    ) -> tuple[str, list[str]]:
        """Generate a textual insight and recommendations from query results."""
        if df.empty:
            return "The query returned no results.", ["Try broadening the query criteria."]

        n_rows = len(df)
        numeric_cols = df.select_dtypes(include=["number"]).columns.tolist()
        insights_parts: list[str] = []
        recommendations: list[str] = []

        # Summary statistics
        insights_parts.append(
            f"The query returned {n_rows} record(s) across {len(columns)} column(s)."
        )

        for col in numeric_cols:
            mean_val = df[col].mean()
            max_val = df[col].max()
            min_val = df[col].min()

            if "salary" in col.lower() or "cost" in col.lower():
                insights_parts.append(
                    f"For '{col}': average = R$ {mean_val:,.2f}, "
                    f"range = R$ {min_val:,.2f} – R$ {max_val:,.2f}."
                )
            elif "pct" in col.lower() or "rate" in col.lower():
                insights_parts.append(
                    f"For '{col}': average = {mean_val:.1f}%, "
                    f"range = {min_val:.1f}% – {max_val:.1f}%."
                )
            elif "score" in col.lower():
                insights_parts.append(
                    f"For '{col}': average = {mean_val:.2f}, "
                    f"range = {min_val:.2f} – {max_val:.2f}."
                )
            else:
                insights_parts.append(
                    f"For '{col}': average = {mean_val:,.1f}, "
                    f"range = {min_val:,.1f} – {max_val:,.1f}."
                )

        # Detect outliers and recommend actions
        question_lower = question.lower()
        has_turnover = (
            "turnover" in question_lower or "rotatividade" in question_lower
        )
        if has_turnover and "turnover_pct" in df.columns:
            high_turnover = df[df["turnover_pct"] > 20]
            if not high_turnover.empty:
                depts = ", ".join(
                    high_turnover.iloc[:3]["department_name"].tolist()
                )
                recommendations.append(
                    f"Departments with turnover above 20% ({depts}) "
                    f"should be prioritised for retention initiatives "
                    f"(stay interviews, compensation review)."
                )

        if "salary" in question_lower or "salário" in question_lower:
            recommendations.append(
                "Consider running a compensation equity analysis to identify "
                "pay gaps across gender, tenure, and department dimensions."
            )

        if "training" in question_lower or "treinamento" in question_lower:
            recommendations.append(
                "Track training ROI by correlating course completions with "
                "subsequent performance review improvements."
            )

        if "performance" in question_lower or "desempenho" in question_lower:
            recommendations.append(
                "Identify employees with consistently declining scores for "
                "targeted coaching and development plans."
            )

        if "absence" in question_lower or "ausência" in question_lower:
            recommendations.append(
                "Monitor departments with high sick-leave rates — these may "
                "indicate burnout or workplace environment issues."
            )

        if "recruitment" in question_lower or "recrutamento" in question_lower:
            recommendations.append(
                "Benchmark time-to-fill against industry standards (typically "
                "30–45 days for tech roles) and optimise bottleneck stages."
            )

        if not recommendations:
            recommendations.append(
                "Consider cross-referencing this data with additional HR metrics "
                "for a more comprehensive analysis."
            )

        return " ".join(insights_parts), recommendations
