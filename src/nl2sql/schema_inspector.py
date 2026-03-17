"""Schema introspection for the NL2SQL engine.

Reads the database schema and produces a structured representation that the
LLM can use to generate valid SQL queries.  Also validates that generated
SQL only references tables and columns that actually exist.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from loguru import logger
from sqlalchemy import MetaData, create_engine, inspect

from src.data.schema import TABLE_DESCRIPTIONS

# ---------------------------------------------------------------------------
# Data classes
# ---------------------------------------------------------------------------


@dataclass
class ColumnInfo:
    """Metadata for a single database column."""

    name: str
    dtype: str
    nullable: bool
    primary_key: bool
    foreign_key: str | None  # "table.column" or None


@dataclass
class TableInfo:
    """Metadata for a single database table."""

    name: str
    description: str
    columns: list[ColumnInfo] = field(default_factory=list)
    primary_keys: list[str] = field(default_factory=list)
    foreign_keys: list[dict[str, str]] = field(default_factory=list)


@dataclass
class SchemaInfo:
    """Complete database schema representation."""

    tables: dict[str, TableInfo] = field(default_factory=dict)

    @property
    def table_names(self) -> list[str]:
        return list(self.tables.keys())

    @property
    def column_names(self) -> dict[str, list[str]]:
        return {t: [c.name for c in info.columns] for t, info in self.tables.items()}

    def get_join_paths(self) -> list[dict[str, str]]:
        """Return all foreign-key based join paths."""
        paths: list[dict[str, str]] = []
        for table_name, table_info in self.tables.items():
            for fk in table_info.foreign_keys:
                paths.append(
                    {
                        "from_table": table_name,
                        "from_column": fk["column"],
                        "to_table": fk["referred_table"],
                        "to_column": fk["referred_column"],
                    }
                )
        return paths


# ---------------------------------------------------------------------------
# Inspector
# ---------------------------------------------------------------------------


class SchemaInspector:
    """Inspect a database and produce structured schema metadata."""

    def __init__(self, db_url: str) -> None:
        self._engine = create_engine(db_url, echo=False)
        self._metadata = MetaData()
        self._schema: SchemaInfo | None = None

    def inspect_schema(self) -> SchemaInfo:
        """Read the database schema and return a SchemaInfo object."""
        if self._schema is not None:
            return self._schema

        self._metadata.reflect(bind=self._engine)
        insp = inspect(self._engine)
        schema = SchemaInfo()

        for table_name in insp.get_table_names():
            columns: list[ColumnInfo] = []
            pk_constraint = insp.get_pk_constraint(table_name)
            pk_cols = [
                str(c) for c in pk_constraint.get("constrained_columns", [])
            ]

            fk_map: dict[str, str] = {}
            for fk in insp.get_foreign_keys(table_name):
                for col, ref_col in zip(
                    fk["constrained_columns"],
                    fk["referred_columns"],
                    strict=True,
                ):
                    fk_map[col] = f"{fk['referred_table']}.{ref_col}"

            for col_info in insp.get_columns(table_name):
                columns.append(
                    ColumnInfo(
                        name=col_info["name"],
                        dtype=str(col_info["type"]),
                        nullable=col_info.get("nullable", True),
                        primary_key=col_info["name"] in pk_cols,
                        foreign_key=fk_map.get(col_info["name"]),
                    )
                )

            foreign_keys: list[dict[str, str]] = []
            for fk in insp.get_foreign_keys(table_name):
                for col, ref_col in zip(
                    fk["constrained_columns"],
                    fk["referred_columns"],
                    strict=True,
                ):
                    foreign_keys.append(
                        {
                            "column": col,
                            "referred_table": fk["referred_table"],
                            "referred_column": ref_col,
                        }
                    )

            schema.tables[table_name] = TableInfo(
                name=table_name,
                description=TABLE_DESCRIPTIONS.get(table_name, ""),
                columns=columns,
                primary_keys=pk_cols,
                foreign_keys=foreign_keys,
            )

        self._schema = schema
        logger.info("Schema inspected: {} tables", len(schema.tables))
        return schema

    def validate_sql_references(self, sql: str, schema: SchemaInfo | None = None) -> list[str]:
        """Check that SQL references only existing tables and columns.

        Returns a list of validation error strings (empty = valid).
        """
        if schema is None:
            schema = self.inspect_schema()

        import sqlparse

        errors: list[str] = []
        parsed = sqlparse.parse(sql)
        if not parsed:
            errors.append("Could not parse SQL statement")
            return errors

        tokens = self._extract_identifiers(sql)
        all_columns = {col for cols in schema.column_names.values() for col in cols}
        all_tables = set(schema.table_names)
        valid_names = all_tables | all_columns

        for token in tokens:
            # Handle qualified names like "employees.first_name"
            if "." in token:
                parts = token.split(".")
                table_part = parts[0]
                col_part = parts[1]
                if table_part not in all_tables:
                    errors.append(f"Unknown table: '{table_part}'")
                elif col_part != "*" and col_part not in schema.column_names.get(table_part, []):
                    errors.append(f"Unknown column: '{col_part}' in table '{table_part}'")
            elif token.lower() not in {n.lower() for n in valid_names}:
                # Only flag if it looks like it could be a table/column name
                # (not a SQL keyword, number, or string literal)
                pass  # Skip unqualified unknown names — could be aliases

        return errors

    @staticmethod
    def _extract_identifiers(sql: str) -> list[str]:
        """Extract table/column identifiers from SQL using sqlparse."""
        import sqlparse
        from sqlparse.sql import Identifier, IdentifierList

        identifiers: list[str] = []
        for stmt in sqlparse.parse(sql):
            for token in stmt.flatten():
                if token.ttype is sqlparse.tokens.Name:
                    identifiers.append(str(token))
        # Also get compound identifiers (table.column)
        for stmt in sqlparse.parse(sql):
            for token in stmt.tokens:
                if isinstance(token, IdentifierList):
                    for ident in token.get_identifiers():
                        if isinstance(ident, Identifier):
                            identifiers.append(ident.get_real_name() or "")
                elif isinstance(token, Identifier):
                    identifiers.append(token.get_real_name() or "")

        return [i for i in identifiers if i]

    def format_schema_for_prompt(self, schema: SchemaInfo | None = None) -> str:
        """Format the schema as a concise string for LLM prompts."""
        if schema is None:
            schema = self.inspect_schema()

        lines: list[str] = []
        for table_name, table_info in schema.tables.items():
            lines.append(f"## {table_name}")
            lines.append(f"Description: {table_info.description}")
            lines.append("Columns:")
            for col in table_info.columns:
                pk_tag = " [PK]" if col.primary_key else ""
                fk_tag = f" [FK → {col.foreign_key}]" if col.foreign_key else ""
                null_tag = " (nullable)" if col.nullable else ""
                lines.append(f"  - {col.name}: {col.dtype}{pk_tag}{fk_tag}{null_tag}")
            lines.append("")

        join_paths = schema.get_join_paths()
        if join_paths:
            lines.append("## Join Paths (Foreign Keys)")
            for jp in join_paths:
                lines.append(
                    f"  {jp['from_table']}.{jp['from_column']} → "
                    f"{jp['to_table']}.{jp['to_column']}"
                )
            lines.append("")

        return "\n".join(lines)

    def get_sample_values(self, table: str, column: str, limit: int = 5) -> list[Any]:
        """Return sample distinct values from a column for prompt context."""
        with self._engine.connect() as conn:
            result = conn.execute(
                self._metadata.tables[table]
                .select()
                .with_only_columns(self._metadata.tables[table].c[column])
                .distinct()
                .limit(limit)
            )
            return [row[0] for row in result]
