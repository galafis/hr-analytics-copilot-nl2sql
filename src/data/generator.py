"""Synthetic HR data generator.

Creates a realistic, fully-relational HR analytics database with ~2 000
employees across 8 departments. Data includes correlated salary histories,
performance reviews, training records, absences, and recruitment pipelines.

Usage
-----
    python -m src.data.generator          # creates data/raw/hr_analytics.db
    python -m src.data.generator --rows 5000 --seed 42
"""

from __future__ import annotations

import argparse
import datetime as dt
import random
import sys
from pathlib import Path
from typing import Any

import numpy as np
from faker import Faker
from loguru import logger
from sqlalchemy import create_engine, insert

from src.data.schema import (
    absences,
    compensation,
    departments,
    employees,
    metadata,
    performance,
    positions,
    recruitment,
    training,
)

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

DEPARTMENTS: list[dict[str, Any]] = [
    {
        "department_name": "Engineering",
        "cost_centre": "CC-ENG-100",
        "head_count_budget": 120,
        "location": "São Paulo",
    },
    {
        "department_name": "Product",
        "cost_centre": "CC-PRD-200",
        "head_count_budget": 35,
        "location": "São Paulo",
    },
    {
        "department_name": "Data Science",
        "cost_centre": "CC-DSC-300",
        "head_count_budget": 40,
        "location": "São Paulo",
    },
    {
        "department_name": "Human Resources",
        "cost_centre": "CC-HRS-400",
        "head_count_budget": 25,
        "location": "São Paulo",
    },
    {
        "department_name": "Finance",
        "cost_centre": "CC-FIN-500",
        "head_count_budget": 30,
        "location": "Curitiba",
    },
    {
        "department_name": "Sales",
        "cost_centre": "CC-SAL-600",
        "head_count_budget": 80,
        "location": "Rio de Janeiro",
    },
    {
        "department_name": "Marketing",
        "cost_centre": "CC-MKT-700",
        "head_count_budget": 25,
        "location": "São Paulo",
    },
    {
        "department_name": "Operations",
        "cost_centre": "CC-OPS-800",
        "head_count_budget": 45,
        "location": "Belo Horizonte",
    },
]

DEPT_WEIGHTS = [0.25, 0.08, 0.10, 0.06, 0.07, 0.20, 0.06, 0.18]

POSITIONS_BY_DEPT: dict[str, list[dict[str, Any]]] = {
    "Engineering": [
        {
            "title": "Software Engineer",
            "level": "Junior",
            "min_salary": 4_500,
            "max_salary": 7_500,
        },
        {"title": "Software Engineer", "level": "Mid", "min_salary": 7_500, "max_salary": 12_000},
        {
            "title": "Software Engineer",
            "level": "Senior",
            "min_salary": 12_000,
            "max_salary": 20_000,
        },
        {"title": "Tech Lead", "level": "Lead", "min_salary": 18_000, "max_salary": 28_000},
        {
            "title": "Engineering Manager",
            "level": "Director",
            "min_salary": 25_000,
            "max_salary": 40_000,
        },
    ],
    "Product": [
        {"title": "Product Analyst", "level": "Junior", "min_salary": 4_000, "max_salary": 7_000},
        {"title": "Product Manager", "level": "Mid", "min_salary": 8_000, "max_salary": 14_000},
        {
            "title": "Senior Product Manager",
            "level": "Senior",
            "min_salary": 14_000,
            "max_salary": 22_000,
        },
        {
            "title": "Head of Product",
            "level": "Director",
            "min_salary": 22_000,
            "max_salary": 35_000,
        },
    ],
    "Data Science": [
        {"title": "Data Analyst", "level": "Junior", "min_salary": 4_000, "max_salary": 7_000},
        {"title": "Data Scientist", "level": "Mid", "min_salary": 8_000, "max_salary": 14_000},
        {
            "title": "Senior Data Scientist",
            "level": "Senior",
            "min_salary": 14_000,
            "max_salary": 22_000,
        },
        {"title": "ML Engineer", "level": "Mid", "min_salary": 9_000, "max_salary": 16_000},
        {"title": "Head of Data", "level": "Director", "min_salary": 22_000, "max_salary": 38_000},
    ],
    "Human Resources": [
        {"title": "HR Analyst", "level": "Junior", "min_salary": 3_500, "max_salary": 6_000},
        {
            "title": "HR Business Partner",
            "level": "Mid",
            "min_salary": 7_000,
            "max_salary": 12_000,
        },
        {"title": "HR Manager", "level": "Senior", "min_salary": 12_000, "max_salary": 18_000},
        {"title": "CHRO", "level": "Director", "min_salary": 25_000, "max_salary": 45_000},
    ],
    "Finance": [
        {
            "title": "Financial Analyst",
            "level": "Junior",
            "min_salary": 4_000,
            "max_salary": 7_000,
        },
        {
            "title": "Senior Financial Analyst",
            "level": "Mid",
            "min_salary": 7_000,
            "max_salary": 12_000,
        },
        {
            "title": "Finance Manager",
            "level": "Senior",
            "min_salary": 12_000,
            "max_salary": 20_000,
        },
        {"title": "CFO", "level": "Director", "min_salary": 28_000, "max_salary": 50_000},
    ],
    "Sales": [
        {
            "title": "Sales Representative",
            "level": "Junior",
            "min_salary": 3_500,
            "max_salary": 6_000,
        },
        {"title": "Account Executive", "level": "Mid", "min_salary": 6_000, "max_salary": 11_000},
        {"title": "Sales Manager", "level": "Senior", "min_salary": 11_000, "max_salary": 18_000},
        {"title": "VP Sales", "level": "Director", "min_salary": 22_000, "max_salary": 38_000},
    ],
    "Marketing": [
        {
            "title": "Marketing Analyst",
            "level": "Junior",
            "min_salary": 3_500,
            "max_salary": 6_000,
        },
        {
            "title": "Marketing Specialist",
            "level": "Mid",
            "min_salary": 6_000,
            "max_salary": 10_000,
        },
        {
            "title": "Marketing Manager",
            "level": "Senior",
            "min_salary": 10_000,
            "max_salary": 16_000,
        },
        {"title": "CMO", "level": "Director", "min_salary": 22_000, "max_salary": 40_000},
    ],
    "Operations": [
        {
            "title": "Operations Analyst",
            "level": "Junior",
            "min_salary": 3_500,
            "max_salary": 6_000,
        },
        {
            "title": "Operations Coordinator",
            "level": "Mid",
            "min_salary": 5_500,
            "max_salary": 9_000,
        },
        {
            "title": "Operations Manager",
            "level": "Senior",
            "min_salary": 9_000,
            "max_salary": 15_000,
        },
        {"title": "COO", "level": "Director", "min_salary": 25_000, "max_salary": 45_000},
    ],
}

TRAINING_COURSES: list[dict[str, str]] = [
    {"course_name": "Python for Data Analysis", "category": "Technical", "provider": "DataCamp"},
    {"course_name": "Advanced SQL Masterclass", "category": "Technical", "provider": "Udemy"},
    {
        "course_name": "Machine Learning Fundamentals",
        "category": "Technical",
        "provider": "Coursera",
    },
    {
        "course_name": "Leadership Essentials",
        "category": "Leadership",
        "provider": "Harvard Online",
    },
    {
        "course_name": "Project Management Professional",
        "category": "Leadership",
        "provider": "PMI",
    },
    {
        "course_name": "Agile & Scrum Certification",
        "category": "Technical",
        "provider": "Scrum.org",
    },
    {
        "course_name": "Workplace Safety & Compliance",
        "category": "Compliance",
        "provider": "Internal",
    },
    {"course_name": "Anti-Harassment Training", "category": "Compliance", "provider": "Internal"},
    {"course_name": "Data Privacy (LGPD)", "category": "Compliance", "provider": "Internal"},
    {
        "course_name": "Effective Communication",
        "category": "Soft Skills",
        "provider": "Dale Carnegie",
    },
    {"course_name": "Negotiation Skills", "category": "Soft Skills", "provider": "Coursera"},
    {
        "course_name": "Cloud Architecture (AWS)",
        "category": "Technical",
        "provider": "AWS Training",
    },
    {"course_name": "Financial Modelling", "category": "Technical", "provider": "CFI"},
    {
        "course_name": "People Analytics Fundamentals",
        "category": "Technical",
        "provider": "Wharton Online",
    },
    {
        "course_name": "Diversity & Inclusion Workshop",
        "category": "Soft Skills",
        "provider": "Internal",
    },
]

ABSENCE_TYPES = ["Vacation", "Sick", "Parental", "Personal"]
ABSENCE_WEIGHTS = [0.50, 0.25, 0.10, 0.15]

RECRUITMENT_SOURCES = ["LinkedIn", "Referral", "Job Board", "Agency", "Internal"]
RECRUITMENT_SOURCE_WEIGHTS = [0.35, 0.25, 0.20, 0.10, 0.10]

STATES = ["SP", "RJ", "MG", "PR", "SC", "RS", "BA", "DF"]
CITIES: dict[str, list[str]] = {
    "SP": ["São Paulo", "Campinas", "Santos"],
    "RJ": ["Rio de Janeiro", "Niterói"],
    "MG": ["Belo Horizonte", "Uberlândia"],
    "PR": ["Curitiba", "Londrina"],
    "SC": ["Florianópolis", "Joinville"],
    "RS": ["Porto Alegre"],
    "BA": ["Salvador"],
    "DF": ["Brasília"],
}

PERFORMANCE_RATINGS = {
    (4.5, 5.0): "Exceeds Expectations",
    (3.5, 4.5): "Meets Expectations",
    (2.5, 3.5): "Below Expectations",
    (1.0, 2.5): "Needs Improvement",
}


# ---------------------------------------------------------------------------
# Generator
# ---------------------------------------------------------------------------


class HRDataGenerator:
    """Generate a fully-relational synthetic HR analytics database."""

    def __init__(self, n_employees: int = 2_000, seed: int = 42) -> None:
        self.n_employees = n_employees
        self.seed = seed
        self.rng = np.random.default_rng(seed)
        self.fake = Faker("pt_BR")
        self.fake.seed_instance(seed)
        random.seed(seed)

        self._dept_rows: list[dict[str, Any]] = []
        self._pos_rows: list[dict[str, Any]] = []
        self._emp_rows: list[dict[str, Any]] = []
        self._comp_rows: list[dict[str, Any]] = []
        self._perf_rows: list[dict[str, Any]] = []
        self._train_rows: list[dict[str, Any]] = []
        self._abs_rows: list[dict[str, Any]] = []
        self._rec_rows: list[dict[str, Any]] = []

    # ── Departments ───────────────────────────────────────────────

    def _generate_departments(self) -> None:
        for i, dept in enumerate(DEPARTMENTS, start=1):
            row = {"department_id": i, **dept}
            self._dept_rows.append(row)
        logger.info("Generated {} departments", len(self._dept_rows))

    # ── Positions ─────────────────────────────────────────────────

    def _generate_positions(self) -> None:
        pos_id = 1
        for dept_row in self._dept_rows:
            dept_name = dept_row["department_name"]
            dept_id = dept_row["department_id"]
            for pos_def in POSITIONS_BY_DEPT[dept_name]:
                self._pos_rows.append(
                    {
                        "position_id": pos_id,
                        "department_id": dept_id,
                        **pos_def,
                    }
                )
                pos_id += 1
        logger.info("Generated {} positions", len(self._pos_rows))

    # ── Employees ─────────────────────────────────────────────────

    def _generate_employees(self) -> None:
        today = dt.date(2025, 3, 1)
        dept_ids = [d["department_id"] for d in self._dept_rows]
        dept_choices = self.rng.choice(dept_ids, size=self.n_employees, p=DEPT_WEIGHTS)

        for i in range(1, self.n_employees + 1):
            dept_id = int(dept_choices[i - 1])
            dept_positions = [p for p in self._pos_rows if p["department_id"] == dept_id]

            # Weight towards junior/mid roles
            level_weights = {
                "Junior": 0.35,
                "Mid": 0.30,
                "Senior": 0.20,
                "Lead": 0.10,
                "Director": 0.05,
            }
            weights = [level_weights.get(p["level"], 0.2) for p in dept_positions]
            total = sum(weights)
            weights = [w / total for w in weights]
            pos = dept_positions[self.rng.choice(len(dept_positions), p=weights)]

            gender = self.rng.choice(["Male", "Female", "Non-Binary"], p=[0.48, 0.48, 0.04])
            birth_date = self.fake.date_of_birth(minimum_age=22, maximum_age=60)
            hire_date = self.fake.date_between(
                start_date=dt.date(2015, 1, 1),
                end_date=dt.date(2025, 2, 1),
            )

            # ~18% turnover
            terminated = self.rng.random() < 0.18
            termination_date = None
            status = "Active"
            if terminated and hire_date < dt.date(2024, 6, 1):
                term_start = hire_date + dt.timedelta(days=90)
                if term_start < today:
                    termination_date = self.fake.date_between(
                        start_date=term_start,
                        end_date=min(today, dt.date(2025, 2, 28)),
                    )
                    status = "Terminated"

            on_leave = not terminated and self.rng.random() < 0.03
            if on_leave:
                status = "On Leave"

            emp_type = str(
                self.rng.choice(
                    ["Full-time", "Part-time", "Contract"],
                    p=[0.80, 0.10, 0.10],
                )
            )
            work_loc = str(
                self.rng.choice(
                    ["Office", "Remote", "Hybrid"],
                    p=[0.40, 0.30, 0.30],
                )
            )
            state = str(self.rng.choice(STATES))
            city = str(self.rng.choice(CITIES[state]))

            first_name = self.fake.first_name()
            last_name = self.fake.last_name()

            self._emp_rows.append(
                {
                    "employee_id": i,
                    "first_name": first_name,
                    "last_name": last_name,
                    "email": f"{first_name.lower()}.{last_name.lower()}.{i}@meridiantech.com.br",
                    "gender": str(gender),
                    "birth_date": birth_date,
                    "hire_date": hire_date,
                    "termination_date": termination_date,
                    "department_id": dept_id,
                    "position_id": pos["position_id"],
                    "manager_id": None,  # assigned below
                    "employment_type": emp_type,
                    "work_location": work_loc,
                    "city": city,
                    "state": state,
                    "status": status,
                }
            )

        # Assign managers: directors are managers of their department
        directors: dict[int, int] = {}
        for emp in self._emp_rows:
            pos = next(p for p in self._pos_rows if p["position_id"] == emp["position_id"])
            if pos["level"] == "Director":
                directors[emp["department_id"]] = emp["employee_id"]

        for emp in self._emp_rows:
            pos = next(p for p in self._pos_rows if p["position_id"] == emp["position_id"])
            if pos["level"] != "Director" and emp["department_id"] in directors:
                emp["manager_id"] = directors[emp["department_id"]]

        logger.info("Generated {} employees", len(self._emp_rows))

    # ── Compensation ──────────────────────────────────────────────

    def _generate_compensation(self) -> None:
        comp_id = 1
        for emp in self._emp_rows:
            pos = next(p for p in self._pos_rows if p["position_id"] == emp["position_id"])
            base = round(float(self.rng.uniform(pos["min_salary"], pos["max_salary"])), 2)

            bonus_map = {
                "Junior": 0.05,
                "Mid": 0.10,
                "Senior": 0.15,
                "Lead": 0.20,
                "Director": 0.30,
            }
            bonus_pct = bonus_map.get(pos["level"], 0.10)

            # Initial hire compensation
            self._comp_rows.append(
                {
                    "compensation_id": comp_id,
                    "employee_id": emp["employee_id"],
                    "effective_date": emp["hire_date"],
                    "base_salary": base,
                    "bonus_target_pct": bonus_pct,
                    "currency": "BRL",
                    "change_reason": "Hire",
                }
            )
            comp_id += 1

            # Annual merit raises
            current_date = emp["hire_date"]
            end_date = emp["termination_date"] or dt.date(2025, 3, 1)
            year = current_date.year + 1
            while dt.date(year, 1, 15) < end_date:
                raise_pct = float(self.rng.normal(0.06, 0.03))
                raise_pct = max(0.02, min(0.15, raise_pct))
                base = round(base * (1 + raise_pct), 2)

                reason = "Merit"
                if self.rng.random() < 0.15:
                    reason = "Promotion"
                    base = round(base * 1.10, 2)

                self._comp_rows.append(
                    {
                        "compensation_id": comp_id,
                        "employee_id": emp["employee_id"],
                        "effective_date": dt.date(year, 1, 15),
                        "base_salary": base,
                        "bonus_target_pct": bonus_pct,
                        "currency": "BRL",
                        "change_reason": reason,
                    }
                )
                comp_id += 1
                year += 1

        logger.info("Generated {} compensation records", len(self._comp_rows))

    # ── Performance ───────────────────────────────────────────────

    def _generate_performance(self) -> None:
        review_id = 1
        periods = ["2022-Q4", "2023-Q2", "2023-Q4", "2024-Q2", "2024-Q4"]

        for emp in self._emp_rows:
            for period in periods:
                year = int(period.split("-")[0])
                quarter = int(period.split("Q")[1])
                period_date = dt.date(year, quarter * 3, 28)

                if emp["hire_date"] > period_date:
                    continue
                if emp["termination_date"] and emp["termination_date"] < period_date:
                    continue

                goals = float(np.clip(self.rng.normal(3.6, 0.8), 1.0, 5.0))
                competency = float(np.clip(self.rng.normal(3.5, 0.7), 1.0, 5.0))
                overall = round((goals * 0.6 + competency * 0.4), 2)
                overall = float(np.clip(overall, 1.0, 5.0))

                rating = "Meets Expectations"
                for (low, high), label in PERFORMANCE_RATINGS.items():
                    if low <= overall < high:
                        rating = label
                        break

                self._perf_rows.append(
                    {
                        "review_id": review_id,
                        "employee_id": emp["employee_id"],
                        "review_period": period,
                        "reviewer_id": emp["manager_id"],
                        "goals_score": round(goals, 2),
                        "competency_score": round(competency, 2),
                        "overall_score": overall,
                        "rating": rating,
                        "comments": None,
                    }
                )
                review_id += 1

        logger.info("Generated {} performance reviews", len(self._perf_rows))

    # ── Training ──────────────────────────────────────────────────

    def _generate_training(self) -> None:
        train_id = 1
        for emp in self._emp_rows:
            n_courses = int(self.rng.poisson(2.5))
            if n_courses == 0:
                continue

            courses = random.sample(TRAINING_COURSES, k=min(n_courses, len(TRAINING_COURSES)))
            for course in courses:
                start = self.fake.date_between(
                    start_date=emp["hire_date"],
                    end_date=dt.date(2025, 2, 1),
                )
                hours = round(float(self.rng.uniform(4, 40)), 1)
                cost = round(float(self.rng.uniform(0, 2_500)), 2)

                completed = self.rng.random() < 0.85
                status = "Completed" if completed else "In Progress"
                completion_date = (
                    start + dt.timedelta(days=int(self.rng.integers(7, 90))) if completed else None
                )

                self._train_rows.append(
                    {
                        "training_id": train_id,
                        "employee_id": emp["employee_id"],
                        "course_name": course["course_name"],
                        "category": course["category"],
                        "provider": course["provider"],
                        "start_date": start,
                        "completion_date": completion_date,
                        "hours": hours,
                        "cost_brl": cost,
                        "status": status,
                    }
                )
                train_id += 1

        logger.info("Generated {} training records", len(self._train_rows))

    # ── Absences ──────────────────────────────────────────────────

    def _generate_absences(self) -> None:
        abs_id = 1
        for emp in self._emp_rows:
            n_absences = int(self.rng.poisson(3.0))
            for _ in range(n_absences):
                end_date = emp["termination_date"] or dt.date(2025, 2, 28)
                if emp["hire_date"] >= end_date:
                    continue

                start = self.fake.date_between(
                    start_date=emp["hire_date"],
                    end_date=end_date,
                )
                abs_type = str(self.rng.choice(ABSENCE_TYPES, p=ABSENCE_WEIGHTS))

                days_map = {
                    "Vacation": (5, 20),
                    "Sick": (1, 10),
                    "Parental": (30, 120),
                    "Personal": (1, 5),
                }
                lo, hi = days_map[abs_type]
                days = int(self.rng.integers(lo, hi + 1))

                self._abs_rows.append(
                    {
                        "absence_id": abs_id,
                        "employee_id": emp["employee_id"],
                        "absence_type": abs_type,
                        "start_date": start,
                        "end_date": start + dt.timedelta(days=days),
                        "days": days,
                        "approved": int(self.rng.random() < 0.95),
                    }
                )
                abs_id += 1

        logger.info("Generated {} absence records", len(self._abs_rows))

    # ── Recruitment ───────────────────────────────────────────────

    def _generate_recruitment(self) -> None:
        req_id = 1
        for _ in range(int(self.n_employees * 0.3)):
            dept_id = int(self.rng.choice([d["department_id"] for d in self._dept_rows]))
            dept_positions = [p for p in self._pos_rows if p["department_id"] == dept_id]
            pos = dept_positions[self.rng.choice(len(dept_positions))]

            opened = self.fake.date_between(
                start_date=dt.date(2022, 1, 1),
                end_date=dt.date(2025, 2, 1),
            )
            filled = self.rng.random() < 0.75
            cancelled = not filled and self.rng.random() < 0.3

            if filled:
                ttf = int(self.rng.integers(15, 90))
                closed_date = opened + dt.timedelta(days=ttf)
                status = "Filled"
            elif cancelled:
                closed_date = opened + dt.timedelta(days=int(self.rng.integers(10, 60)))
                ttf = None
                status = "Cancelled"
            else:
                closed_date = None
                ttf = None
                status = "Open"

            total_candidates = int(self.rng.integers(5, 80))
            interviewed = min(
                total_candidates,
                int(self.rng.integers(2, max(3, total_candidates // 2))),
            )
            offered = min(
                interviewed,
                int(self.rng.integers(0, max(1, interviewed // 3) + 1)),
            )

            source = str(self.rng.choice(RECRUITMENT_SOURCES, p=RECRUITMENT_SOURCE_WEIGHTS))

            managers = [e["employee_id"] for e in self._emp_rows if e["department_id"] == dept_id]
            hiring_mgr = int(self.rng.choice(managers)) if managers else None

            self._rec_rows.append(
                {
                    "requisition_id": req_id,
                    "position_id": pos["position_id"],
                    "department_id": dept_id,
                    "opened_date": opened,
                    "closed_date": closed_date,
                    "status": status,
                    "candidates_total": total_candidates,
                    "candidates_interviewed": interviewed,
                    "candidates_offered": offered,
                    "time_to_fill_days": ttf,
                    "source": source,
                    "hiring_manager_id": hiring_mgr,
                }
            )
            req_id += 1

        logger.info("Generated {} recruitment requisitions", len(self._rec_rows))

    # ── Orchestrator ──────────────────────────────────────────────

    def generate_all(self) -> dict[str, int]:
        """Generate all tables and return row counts."""
        logger.info("Starting data generation (n={}, seed={})", self.n_employees, self.seed)
        self._generate_departments()
        self._generate_positions()
        self._generate_employees()
        self._generate_compensation()
        self._generate_performance()
        self._generate_training()
        self._generate_absences()
        self._generate_recruitment()

        return {
            "departments": len(self._dept_rows),
            "positions": len(self._pos_rows),
            "employees": len(self._emp_rows),
            "compensation": len(self._comp_rows),
            "performance": len(self._perf_rows),
            "training": len(self._train_rows),
            "absences": len(self._abs_rows),
            "recruitment": len(self._rec_rows),
        }

    def write_to_database(self, db_url: str) -> Path:
        """Write all generated data to a SQLAlchemy-compatible database."""
        engine = create_engine(db_url, echo=False)
        metadata.create_all(engine)

        table_data = [
            (departments, self._dept_rows),
            (positions, self._pos_rows),
            (employees, self._emp_rows),
            (compensation, self._comp_rows),
            (performance, self._perf_rows),
            (training, self._train_rows),
            (absences, self._abs_rows),
            (recruitment, self._rec_rows),
        ]

        with engine.begin() as conn:
            for table, rows in table_data:
                if rows:
                    conn.execute(insert(table), rows)

        db_path = db_url.replace("sqlite:///", "")
        logger.info("Database written to {}", db_path)
        return Path(db_path)

    def get_table_data(self) -> dict[str, list[dict[str, Any]]]:
        """Return all generated data as a dict of table-name → rows."""
        return {
            "departments": self._dept_rows,
            "positions": self._pos_rows,
            "employees": self._emp_rows,
            "compensation": self._comp_rows,
            "performance": self._perf_rows,
            "training": self._train_rows,
            "absences": self._abs_rows,
            "recruitment": self._rec_rows,
        }


# ---------------------------------------------------------------------------
# CLI entry-point
# ---------------------------------------------------------------------------


def main(argv: list[str] | None = None) -> None:
    """Generate the HR analytics database from the command line."""
    parser = argparse.ArgumentParser(description="Generate synthetic HR analytics database")
    parser.add_argument("--rows", type=int, default=2_000, help="Number of employees to generate")
    parser.add_argument("--seed", type=int, default=42, help="Random seed for reproducibility")
    parser.add_argument(
        "--output",
        type=str,
        default=str(
            Path(__file__).resolve().parent.parent.parent / "data" / "raw" / "hr_analytics.db"
        ),
        help="Output database path",
    )
    args = parser.parse_args(argv)

    gen = HRDataGenerator(n_employees=args.rows, seed=args.seed)
    counts = gen.generate_all()

    db_url = f"sqlite:///{args.output}"
    gen.write_to_database(db_url)

    total = sum(counts.values())
    logger.info("Total records: {}", total)
    for table_name, count in counts.items():
        logger.info("  {}: {:,} rows", table_name, count)


if __name__ == "__main__":
    main(sys.argv[1:])
