"""Relational schema definition for the HR analytics database.

Tables
------
departments     — organisational units (8 departments)
positions       — job titles with salary bands (40+ positions)
employees       — active and terminated employees (~2 000 records)
compensation    — salary history with annual adjustments
performance     — quarterly / annual performance evaluations
training        — training programmes completed by employees
absences        — leave and absence records
recruitment     — open and filled requisitions with pipeline data

All tables use integer primary keys and explicit foreign-key constraints so
that the NL2SQL engine can resolve JOINs from the schema alone.
"""

from __future__ import annotations

from sqlalchemy import (
    Column,
    Date,
    Float,
    ForeignKey,
    Integer,
    MetaData,
    String,
    Table,
    Text,
)

metadata = MetaData()

departments = Table(
    "departments",
    metadata,
    Column("department_id", Integer, primary_key=True, autoincrement=True),
    Column("department_name", String(80), nullable=False, unique=True),
    Column("cost_centre", String(20), nullable=False),
    Column("head_count_budget", Integer, nullable=False),
    Column("location", String(60), nullable=False),
)

positions = Table(
    "positions",
    metadata,
    Column("position_id", Integer, primary_key=True, autoincrement=True),
    Column("title", String(100), nullable=False),
    Column("department_id", Integer, ForeignKey("departments.department_id"), nullable=False),
    Column("level", String(20), nullable=False),  # Junior / Mid / Senior / Lead / Director
    Column("min_salary", Float, nullable=False),
    Column("max_salary", Float, nullable=False),
)

employees = Table(
    "employees",
    metadata,
    Column("employee_id", Integer, primary_key=True, autoincrement=True),
    Column("first_name", String(60), nullable=False),
    Column("last_name", String(60), nullable=False),
    Column("email", String(120), nullable=False, unique=True),
    Column("gender", String(20), nullable=False),
    Column("birth_date", Date, nullable=False),
    Column("hire_date", Date, nullable=False),
    Column("termination_date", Date, nullable=True),
    Column("department_id", Integer, ForeignKey("departments.department_id"), nullable=False),
    Column("position_id", Integer, ForeignKey("positions.position_id"), nullable=False),
    Column("manager_id", Integer, ForeignKey("employees.employee_id"), nullable=True),
    Column("employment_type", String(20), nullable=False),  # Full-time / Part-time / Contract
    Column("work_location", String(20), nullable=False),  # Office / Remote / Hybrid
    Column("city", String(60), nullable=False),
    Column("state", String(40), nullable=False),
    Column("status", String(20), nullable=False),  # Active / Terminated / On Leave
)

compensation = Table(
    "compensation",
    metadata,
    Column("compensation_id", Integer, primary_key=True, autoincrement=True),
    Column("employee_id", Integer, ForeignKey("employees.employee_id"), nullable=False),
    Column("effective_date", Date, nullable=False),
    Column("base_salary", Float, nullable=False),
    Column("bonus_target_pct", Float, nullable=False),
    Column("currency", String(3), nullable=False, default="BRL"),
    Column("change_reason", String(40), nullable=False),  # Hire / Merit / Promotion / Adjustment
)

performance = Table(
    "performance",
    metadata,
    Column("review_id", Integer, primary_key=True, autoincrement=True),
    Column("employee_id", Integer, ForeignKey("employees.employee_id"), nullable=False),
    Column("review_period", String(10), nullable=False),  # e.g. 2024-Q1
    Column("reviewer_id", Integer, ForeignKey("employees.employee_id"), nullable=True),
    Column("goals_score", Float, nullable=False),  # 1.0–5.0
    Column("competency_score", Float, nullable=False),  # 1.0–5.0
    Column("overall_score", Float, nullable=False),  # 1.0–5.0
    Column("rating", String(30), nullable=False),  # Exceeds / Meets / Below / Needs Improvement
    Column("comments", Text, nullable=True),
)

training = Table(
    "training",
    metadata,
    Column("training_id", Integer, primary_key=True, autoincrement=True),
    Column("employee_id", Integer, ForeignKey("employees.employee_id"), nullable=False),
    Column("course_name", String(120), nullable=False),
    Column(
        "category", String(40), nullable=False
    ),  # Technical / Leadership / Compliance / Soft Skills
    Column("provider", String(80), nullable=False),
    Column("start_date", Date, nullable=False),
    Column("completion_date", Date, nullable=True),
    Column("hours", Float, nullable=False),
    Column("cost_brl", Float, nullable=False),
    Column("status", String(20), nullable=False),  # Completed / In Progress / Cancelled
)

absences = Table(
    "absences",
    metadata,
    Column("absence_id", Integer, primary_key=True, autoincrement=True),
    Column("employee_id", Integer, ForeignKey("employees.employee_id"), nullable=False),
    Column("absence_type", String(30), nullable=False),  # Vacation / Sick / Parental / Personal
    Column("start_date", Date, nullable=False),
    Column("end_date", Date, nullable=False),
    Column("days", Integer, nullable=False),
    Column("approved", Integer, nullable=False, default=1),  # 0/1 boolean
)

recruitment = Table(
    "recruitment",
    metadata,
    Column("requisition_id", Integer, primary_key=True, autoincrement=True),
    Column("position_id", Integer, ForeignKey("positions.position_id"), nullable=False),
    Column("department_id", Integer, ForeignKey("departments.department_id"), nullable=False),
    Column("opened_date", Date, nullable=False),
    Column("closed_date", Date, nullable=True),
    Column("status", String(20), nullable=False),  # Open / Filled / Cancelled
    Column("candidates_total", Integer, nullable=False),
    Column("candidates_interviewed", Integer, nullable=False),
    Column("candidates_offered", Integer, nullable=False),
    Column("time_to_fill_days", Integer, nullable=True),
    Column("source", String(40), nullable=False),  # LinkedIn / Referral / Job Board / Agency
    Column("hiring_manager_id", Integer, ForeignKey("employees.employee_id"), nullable=True),
)

ALL_TABLES = [
    departments,
    positions,
    employees,
    compensation,
    performance,
    training,
    absences,
    recruitment,
]

TABLE_DESCRIPTIONS: dict[str, str] = {
    "departments": "Organisational departments with budget and location information.",
    "positions": "Job titles grouped by department, with seniority level and salary band.",
    "employees": "All employees (active, terminated, on leave) with demographic and org data.",
    "compensation": "Salary change history including hires, merit raises, and promotions.",
    "performance": "Quarterly and annual performance review scores and ratings.",
    "training": "Training courses and certifications completed by employees.",
    "absences": "Leave and absence records (vacation, sick, parental, personal).",
    "recruitment": "Job requisitions with candidate pipeline metrics and time-to-fill.",
}
