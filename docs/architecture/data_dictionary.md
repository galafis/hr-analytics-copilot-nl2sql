# Data Dictionary — HR Analytics Database

## Entity-Relationship Diagram

```mermaid
erDiagram
    DEPARTMENTS ||--o{ POSITIONS : "has"
    DEPARTMENTS ||--o{ EMPLOYEES : "employs"
    DEPARTMENTS ||--o{ RECRUITMENT : "opens"
    POSITIONS ||--o{ EMPLOYEES : "fills"
    POSITIONS ||--o{ RECRUITMENT : "targets"
    EMPLOYEES ||--o{ COMPENSATION : "receives"
    EMPLOYEES ||--o{ PERFORMANCE : "is reviewed"
    EMPLOYEES ||--o{ TRAINING : "completes"
    EMPLOYEES ||--o{ ABSENCES : "takes"
    EMPLOYEES ||--o{ EMPLOYEES : "manages"
    EMPLOYEES ||--o{ RECRUITMENT : "hires for"
```

## Table: departments

| Column | Type | Nullable | Description |
|--------|------|----------|-------------|
| department_id | INTEGER | No (PK) | Auto-increment primary key |
| department_name | VARCHAR(80) | No | Department name (unique) |
| cost_centre | VARCHAR(20) | No | Cost centre code (e.g., CC-ENG-100) |
| head_count_budget | INTEGER | No | Budgeted headcount for the department |
| location | VARCHAR(60) | No | Primary office location |

## Table: positions

| Column | Type | Nullable | Description |
|--------|------|----------|-------------|
| position_id | INTEGER | No (PK) | Auto-increment primary key |
| title | VARCHAR(100) | No | Job title |
| department_id | INTEGER | No (FK) | References departments.department_id |
| level | VARCHAR(20) | No | Seniority: Junior / Mid / Senior / Lead / Director |
| min_salary | FLOAT | No | Minimum salary band (BRL) |
| max_salary | FLOAT | No | Maximum salary band (BRL) |

## Table: employees

| Column | Type | Nullable | Description |
|--------|------|----------|-------------|
| employee_id | INTEGER | No (PK) | Auto-increment primary key |
| first_name | VARCHAR(60) | No | Employee first name |
| last_name | VARCHAR(60) | No | Employee last name |
| email | VARCHAR(120) | No | Corporate email (unique) |
| gender | VARCHAR(20) | No | Male / Female / Non-Binary |
| birth_date | DATE | No | Date of birth |
| hire_date | DATE | No | Employment start date |
| termination_date | DATE | Yes | Employment end date (NULL if active) |
| department_id | INTEGER | No (FK) | References departments.department_id |
| position_id | INTEGER | No (FK) | References positions.position_id |
| manager_id | INTEGER | Yes (FK) | References employees.employee_id (self-join) |
| employment_type | VARCHAR(20) | No | Full-time / Part-time / Contract |
| work_location | VARCHAR(20) | No | Office / Remote / Hybrid |
| city | VARCHAR(60) | No | City of residence |
| state | VARCHAR(40) | No | State (Brazilian UF) |
| status | VARCHAR(20) | No | Active / Terminated / On Leave |

## Table: compensation

| Column | Type | Nullable | Description |
|--------|------|----------|-------------|
| compensation_id | INTEGER | No (PK) | Auto-increment primary key |
| employee_id | INTEGER | No (FK) | References employees.employee_id |
| effective_date | DATE | No | Date the compensation change took effect |
| base_salary | FLOAT | No | Monthly base salary (BRL) |
| bonus_target_pct | FLOAT | No | Target bonus as percentage (e.g., 0.10 = 10%) |
| currency | VARCHAR(3) | No | Currency code (default: BRL) |
| change_reason | VARCHAR(40) | No | Hire / Merit / Promotion / Adjustment |

## Table: performance

| Column | Type | Nullable | Description |
|--------|------|----------|-------------|
| review_id | INTEGER | No (PK) | Auto-increment primary key |
| employee_id | INTEGER | No (FK) | References employees.employee_id |
| review_period | VARCHAR(10) | No | Period identifier (e.g., 2024-Q2) |
| reviewer_id | INTEGER | Yes (FK) | References employees.employee_id |
| goals_score | FLOAT | No | Goals achievement score (1.0–5.0) |
| competency_score | FLOAT | No | Competency assessment score (1.0–5.0) |
| overall_score | FLOAT | No | Weighted overall score (1.0–5.0) |
| rating | VARCHAR(30) | No | Exceeds / Meets / Below / Needs Improvement |
| comments | TEXT | Yes | Free-text reviewer comments |

## Table: training

| Column | Type | Nullable | Description |
|--------|------|----------|-------------|
| training_id | INTEGER | No (PK) | Auto-increment primary key |
| employee_id | INTEGER | No (FK) | References employees.employee_id |
| course_name | VARCHAR(120) | No | Course or programme name |
| category | VARCHAR(40) | No | Technical / Leadership / Compliance / Soft Skills |
| provider | VARCHAR(80) | No | Training provider |
| start_date | DATE | No | Course start date |
| completion_date | DATE | Yes | Course completion date (NULL if in progress) |
| hours | FLOAT | No | Total training hours |
| cost_brl | FLOAT | No | Training cost in BRL |
| status | VARCHAR(20) | No | Completed / In Progress / Cancelled |

## Table: absences

| Column | Type | Nullable | Description |
|--------|------|----------|-------------|
| absence_id | INTEGER | No (PK) | Auto-increment primary key |
| employee_id | INTEGER | No (FK) | References employees.employee_id |
| absence_type | VARCHAR(30) | No | Vacation / Sick / Parental / Personal |
| start_date | DATE | No | Absence start date |
| end_date | DATE | No | Absence end date |
| days | INTEGER | No | Number of days absent |
| approved | INTEGER | No | 0 = denied, 1 = approved |

## Table: recruitment

| Column | Type | Nullable | Description |
|--------|------|----------|-------------|
| requisition_id | INTEGER | No (PK) | Auto-increment primary key |
| position_id | INTEGER | No (FK) | References positions.position_id |
| department_id | INTEGER | No (FK) | References departments.department_id |
| opened_date | DATE | No | Date the requisition was opened |
| closed_date | DATE | Yes | Date the requisition was closed (NULL if open) |
| status | VARCHAR(20) | No | Open / Filled / Cancelled |
| candidates_total | INTEGER | No | Total candidates who applied |
| candidates_interviewed | INTEGER | No | Candidates who reached interview stage |
| candidates_offered | INTEGER | No | Candidates who received an offer |
| time_to_fill_days | INTEGER | Yes | Days from open to filled (NULL if not filled) |
| source | VARCHAR(40) | No | LinkedIn / Referral / Job Board / Agency / Internal |
| hiring_manager_id | INTEGER | Yes (FK) | References employees.employee_id |

## Key Statistics (default generation: 2 000 employees)

| Table | Approximate Rows |
|-------|-----------------|
| departments | 8 |
| positions | 37 |
| employees | 2 000 |
| compensation | ~6 000 |
| performance | ~8 000 |
| training | ~4 500 |
| absences | ~5 500 |
| recruitment | ~600 |
