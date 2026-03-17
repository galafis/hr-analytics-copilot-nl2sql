# System Architecture — HR Analytics Copilot NL2SQL

## Overview

The HR Analytics Copilot is a natural-language-to-SQL system that enables HR managers and analysts to query a relational HR database using plain language. The system translates questions into safe, validated SQL, executes them, and presents results with automatic visualisations and executive insights.

## Architecture Diagram

```mermaid
graph TD
    A[User Question] --> B[NL2SQL Translator]
    B --> C{LLM Available?}
    C -->|Yes| D[OpenAI API]
    C -->|No| E[Template Matcher]
    D --> F[SQL Safety Checker]
    E --> F
    F --> G{Safe?}
    G -->|No| H[Reject + Error Message]
    G -->|Yes| I[Safe SQL Executor]
    I --> J[Result DataFrame]
    J --> K[Chart Builder]
    J --> L[Insight Generator]
    K --> M[Plotly Figure]
    L --> N[Executive Summary]
    M --> O[Dashboard / API Response]
    N --> O
```

## Component Responsibilities

| Component | Module | Responsibility |
|-----------|--------|----------------|
| Schema Inspector | `src.nl2sql.schema_inspector` | Reads database schema, provides structured metadata, validates SQL references |
| NL2SQL Translator | `src.nl2sql.translator` | Converts natural language to SQL (LLM or template mode) |
| SQL Safety Checker | `src.nl2sql.safety` | Blocks DDL/DML, multi-statements, comment injection, deep subqueries |
| Safe SQL Executor | `src.nl2sql.executor` | Executes validated SQL with row limits and timeout |
| Chart Builder | `src.visualization.chart_builder` | Auto-detects chart type from data shape and builds Plotly figures |
| Copilot Orchestrator | `src.nl2sql.copilot` | Coordinates the full pipeline and generates insights |
| FastAPI Layer | `src.api.*` | REST API with /query, /health, /schema, /templates |
| Streamlit Dashboard | `src.dashboard.app` | Interactive chat-like interface with query history |

## Security Model

```mermaid
graph LR
    A[User Input] --> B[Keyword Blocklist]
    B --> C[Statement Type Check]
    C --> D[Comment Stripping]
    D --> E[Multi-Statement Rejection]
    E --> F[Subquery Depth Limit]
    F --> G[Schema Validation]
    G --> H[Row Limit Enforcement]
    H --> I[Read-Only Execution]
```

### Blocked Operations
- DDL: CREATE, DROP, ALTER, TRUNCATE, RENAME
- DML: INSERT, UPDATE, DELETE, MERGE, REPLACE
- Admin: GRANT, REVOKE, EXEC, ATTACH, PRAGMA

## Data Flow

1. User submits a question (via Streamlit or API)
2. Translator generates SQL using LLM or template matching
3. Safety checker validates the SQL (5-layer defence)
4. Executor runs the query with row limit and timeout
5. Chart builder suggests visualisation based on data shape
6. Insight generator produces executive summary and recommendations
7. Full result is returned to the user

## Deployment Options

| Mode | Command | Description |
|------|---------|-------------|
| API only | `make run-api` | FastAPI on port 8000 |
| Dashboard only | `make run-ui` | Streamlit on port 8501 |
| Full stack | `docker compose up` | Both services with shared database |
