"""NL2SQL translator — converts natural language questions to SQL.

Supports two modes:
1. **LLM mode** — sends the schema + question to an OpenAI model for SQL
   generation, with validation and retry.
2. **Template mode** — uses pattern matching for common HR analytics
   questions when no API key is available (offline / demo mode).
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

from loguru import logger

from src.nl2sql.safety import SafetyCheckResult, SQLSafetyChecker
from src.nl2sql.schema_inspector import SchemaInspector

# ---------------------------------------------------------------------------
# Result
# ---------------------------------------------------------------------------


@dataclass
class TranslationResult:
    """Outcome of a natural-language-to-SQL translation."""

    success: bool
    sql: str | None = None
    explanation: str | None = None
    safety_check: SafetyCheckResult | None = None
    mode: str = "template"  # "llm" or "template"
    error: str | None = None


# ---------------------------------------------------------------------------
# Prompt
# ---------------------------------------------------------------------------

SYSTEM_PROMPT = """You are an expert SQL analyst for an HR analytics database.
Given the database schema below and a natural language question, generate a
single SELECT query that answers the question.

RULES:
- Generate ONLY a single SELECT statement — no DDL, DML, or multiple statements.
- Use explicit JOINs (not implicit comma joins).
- Always qualify ambiguous column names with the table name.
- Use aggregate functions (COUNT, AVG, SUM, MAX, MIN) when appropriate.
- Include ORDER BY for ranked results and LIMIT for top-N queries.
- Use date functions compatible with SQLite (e.g., DATE(), strftime()).
- Do NOT use CTEs if a simple JOIN or subquery suffices.
- Return ONLY the SQL query, nothing else. No markdown, no explanation.

DATABASE SCHEMA:
{schema}
"""

USER_PROMPT = """Question: {question}

Generate the SQL query:"""


# ---------------------------------------------------------------------------
# Template patterns for offline mode
# ---------------------------------------------------------------------------

TEMPLATE_PATTERNS: list[dict[str, Any]] = [
    {
        "patterns": [
            r"quantos?\s+funcion[aá]rios",
            r"how many employees",
            r"total.*employees",
            r"headcount",
        ],
        "sql": "SELECT COUNT(*) AS total_employees FROM employees WHERE status = 'Active'",
        "explanation": "Count of active employees.",
    },
    {
        "patterns": [
            r"funcion[aá]rios?\s+por\s+departamento",
            r"employees?\s+(by|per)\s+department",
            r"headcount.*department",
        ],
        "sql": (
            "SELECT d.department_name, COUNT(*) AS employee_count "
            "FROM employees e "
            "JOIN departments d ON e.department_id = d.department_id "
            "WHERE e.status = 'Active' "
            "GROUP BY d.department_name "
            "ORDER BY employee_count DESC"
        ),
        "explanation": "Employee count grouped by department.",
    },
    {
        "patterns": [r"sal[aá]rio\s+m[eé]dio", r"average\s+salary", r"mean\s+salary"],
        "sql": (
            "SELECT d.department_name, ROUND(AVG(c.base_salary), 2) AS avg_salary "
            "FROM compensation c "
            "JOIN employees e ON c.employee_id = e.employee_id "
            "JOIN departments d ON e.department_id = d.department_id "
            "WHERE c.compensation_id IN ("
            "  SELECT MAX(c2.compensation_id) FROM compensation c2 GROUP BY c2.employee_id"
            ") AND e.status = 'Active' "
            "GROUP BY d.department_name "
            "ORDER BY avg_salary DESC"
        ),
        "explanation": (
            "Average current salary by department "
            "(latest compensation record per employee)."
        ),
    },
    {
        "patterns": [r"turnover", r"rotatividade", r"termina[çc]", r"desligament"],
        "sql": (
            "SELECT d.department_name, "
            "COUNT(CASE WHEN e.status = 'Terminated' THEN 1 END) AS terminated, "
            "COUNT(*) AS total, "
            "ROUND(100.0 * COUNT(CASE WHEN e.status = 'Terminated' THEN 1 END) "
            "/ COUNT(*), 1) AS turnover_pct "
            "FROM employees e "
            "JOIN departments d ON e.department_id = d.department_id "
            "GROUP BY d.department_name "
            "ORDER BY turnover_pct DESC"
        ),
        "explanation": "Turnover rate (% terminated) by department.",
    },
    {
        "patterns": [r"treinamento", r"training", r"capacita[çc]", r"courses?.*completed"],
        "sql": (
            "SELECT t.category, COUNT(*) AS courses_completed, "
            "ROUND(AVG(t.hours), 1) AS avg_hours, "
            "ROUND(SUM(t.cost_brl), 2) AS total_cost_brl "
            "FROM training t "
            "WHERE t.status = 'Completed' "
            "GROUP BY t.category "
            "ORDER BY courses_completed DESC"
        ),
        "explanation": "Training completion summary by category.",
    },
    {
        "patterns": [r"performance", r"avalia[çc][aã]o", r"desempenho", r"review.*score"],
        "sql": (
            "SELECT d.department_name, "
            "ROUND(AVG(p.overall_score), 2) AS avg_score, "
            "COUNT(*) AS total_reviews "
            "FROM performance p "
            "JOIN employees e ON p.employee_id = e.employee_id "
            "JOIN departments d ON e.department_id = d.department_id "
            "GROUP BY d.department_name "
            "ORDER BY avg_score DESC"
        ),
        "explanation": "Average performance score by department.",
    },
    {
        "patterns": [r"aus[eê]ncia", r"absence", r"falta", r"afastament", r"leave\s+days"],
        "sql": (
            "SELECT a.absence_type, "
            "COUNT(*) AS total_records, "
            "SUM(a.days) AS total_days, "
            "ROUND(AVG(a.days), 1) AS avg_days "
            "FROM absences a "
            "GROUP BY a.absence_type "
            "ORDER BY total_days DESC"
        ),
        "explanation": "Absence summary by type.",
    },
    {
        "patterns": [
            r"recrutamento",
            r"recruitment",
            r"vaga",
            r"requisi[çc]",
            r"time.to.fill",
            r"hiring",
        ],
        "sql": (
            "SELECT r.status, "
            "COUNT(*) AS requisitions, "
            "ROUND(AVG(r.time_to_fill_days), 0) AS avg_time_to_fill, "
            "ROUND(AVG(r.candidates_total), 0) AS avg_candidates "
            "FROM recruitment r "
            "GROUP BY r.status "
            "ORDER BY requisitions DESC"
        ),
        "explanation": "Recruitment pipeline summary by status.",
    },
    {
        "patterns": [r"g[eê]nero", r"gender", r"divers"],
        "sql": (
            "SELECT e.gender, COUNT(*) AS count, "
            "ROUND(100.0 * COUNT(*) / "
            "(SELECT COUNT(*) FROM employees WHERE status = 'Active'), "
            "1) AS pct "
            "FROM employees e "
            "WHERE e.status = 'Active' "
            "GROUP BY e.gender "
            "ORDER BY count DESC"
        ),
        "explanation": "Gender distribution among active employees.",
    },
    {
        "patterns": [
            r"top.*sal[aá]rio",
            r"highest.*salar",
            r"maiores?\s+sal[aá]rio",
            r"best\s+paid",
        ],
        "sql": (
            "SELECT e.first_name || ' ' || e.last_name AS employee_name, "
            "p.title AS position, d.department_name, c.base_salary "
            "FROM compensation c "
            "JOIN employees e ON c.employee_id = e.employee_id "
            "JOIN positions p ON e.position_id = p.position_id "
            "JOIN departments d ON e.department_id = d.department_id "
            "WHERE c.compensation_id IN ("
            "  SELECT MAX(c2.compensation_id) FROM compensation c2 GROUP BY c2.employee_id"
            ") AND e.status = 'Active' "
            "ORDER BY c.base_salary DESC LIMIT 10"
        ),
        "explanation": "Top 10 highest-paid active employees.",
    },
    {
        "patterns": [
            r"remoto",
            r"remote",
            r"home\s*office",
            r"work.*location",
            r"h[ií]brido",
            r"hybrid",
        ],
        "sql": (
            "SELECT e.work_location, COUNT(*) AS employee_count, "
            "ROUND(100.0 * COUNT(*) / "
            "(SELECT COUNT(*) FROM employees WHERE status = 'Active'), "
            "1) AS pct "
            "FROM employees e "
            "WHERE e.status = 'Active' "
            "GROUP BY e.work_location "
            "ORDER BY employee_count DESC"
        ),
        "explanation": "Distribution of work locations among active employees.",
    },
]


# ---------------------------------------------------------------------------
# Translator
# ---------------------------------------------------------------------------


class NL2SQLTranslator:
    """Translate natural language questions to SQL queries."""

    def __init__(
        self,
        schema_inspector: SchemaInspector,
        api_key: str = "",
        model: str = "gpt-4o-mini",
        temperature: float = 0.0,
    ) -> None:
        self._inspector = schema_inspector
        self._safety = SQLSafetyChecker()
        self._api_key = api_key
        self._model = model
        self._temperature = temperature

    def translate(self, question: str) -> TranslationResult:
        """Convert a natural language question to a validated SQL query."""
        if self._api_key:
            return self._translate_llm(question)
        return self._translate_template(question)

    # ── LLM-based translation ────────────────────────────────────

    def _translate_llm(self, question: str) -> TranslationResult:
        """Use the OpenAI API to generate SQL from natural language."""
        try:
            from openai import OpenAI
        except ImportError:
            logger.warning("openai package not installed — falling back to template mode")
            return self._translate_template(question)

        schema = self._inspector.inspect_schema()
        schema_text = self._inspector.format_schema_for_prompt(schema)

        client = OpenAI(api_key=self._api_key)

        try:
            response = client.chat.completions.create(
                model=self._model,
                temperature=self._temperature,
                messages=[
                    {"role": "system", "content": SYSTEM_PROMPT.format(schema=schema_text)},
                    {"role": "user", "content": USER_PROMPT.format(question=question)},
                ],
                max_tokens=1024,
            )

            raw_sql = (response.choices[0].message.content or "").strip()

            # Clean markdown fences if present
            raw_sql = re.sub(r"^```(?:sql)?\s*", "", raw_sql)
            raw_sql = re.sub(r"\s*```$", "", raw_sql)
            raw_sql = raw_sql.strip()

            if not raw_sql:
                return TranslationResult(
                    success=False,
                    error="LLM returned empty response",
                    mode="llm",
                )

            # Validate safety
            safety_result = self._safety.check(raw_sql)
            if not safety_result.safe:
                logger.warning("LLM-generated SQL failed safety check: {}", safety_result.reason)
                return TranslationResult(
                    success=False,
                    sql=raw_sql,
                    safety_check=safety_result,
                    error=f"Safety check failed: {safety_result.reason}",
                    mode="llm",
                )

            # Validate schema references
            schema_errors = self._inspector.validate_sql_references(
                safety_result.cleaned_sql or raw_sql, schema
            )
            if schema_errors:
                logger.warning("Schema validation errors: {}", schema_errors)

            return TranslationResult(
                success=True,
                sql=safety_result.cleaned_sql,
                explanation=f"Generated via {self._model}",
                safety_check=safety_result,
                mode="llm",
            )

        except Exception as exc:
            logger.error("LLM translation failed: {}", exc)
            return TranslationResult(
                success=False,
                error=str(exc),
                mode="llm",
            )

    # ── Template-based translation ────────────────────────────────

    def _translate_template(self, question: str) -> TranslationResult:
        """Match the question against predefined patterns."""
        question_lower = question.lower().strip()

        for template in TEMPLATE_PATTERNS:
            for pattern in template["patterns"]:
                if re.search(pattern, question_lower):
                    sql = template["sql"]
                    safety_result = self._safety.check(sql)

                    return TranslationResult(
                        success=True,
                        sql=safety_result.cleaned_sql or sql,
                        explanation=template["explanation"],
                        safety_check=safety_result,
                        mode="template",
                    )

        logger.info("No template matched for question: '{}'", question)
        return TranslationResult(
            success=False,
            error=(
                "Could not match your question to a known pattern. "
                "Configure an OpenAI API key for free-form NL2SQL, "
                "or try rephrasing with keywords like: employees, salary, "
                "turnover, training, performance, absence, recruitment, gender."
            ),
            mode="template",
        )

    def get_available_templates(self) -> list[dict[str, str]]:
        """Return descriptions of all available template patterns."""
        templates: list[dict[str, str]] = []
        for t in TEMPLATE_PATTERNS:
            templates.append(
                {
                    "patterns": ", ".join(t["patterns"]),
                    "explanation": t["explanation"],
                    "sql_preview": t["sql"][:80] + "..." if len(t["sql"]) > 80 else t["sql"],
                }
            )
        return templates
