"""Tests for the synthetic HR data generator."""

from __future__ import annotations

import datetime as dt
from typing import Any

from src.data.generator import HRDataGenerator


def test_generator_creates_all_tables(sample_data: dict[str, list[dict[str, Any]]]) -> None:
    """All 8 tables should be populated."""
    expected_tables = [
        "departments",
        "positions",
        "employees",
        "compensation",
        "performance",
        "training",
        "absences",
        "recruitment",
    ]
    for table in expected_tables:
        assert table in sample_data
        assert len(sample_data[table]) > 0


def test_departments_count(sample_data: dict[str, list[dict[str, Any]]]) -> None:
    """Should have exactly 8 departments."""
    assert len(sample_data["departments"]) == 8


def test_employee_count(sample_data: dict[str, list[dict[str, Any]]]) -> None:
    """Should have the requested number of employees."""
    assert len(sample_data["employees"]) == 200


def test_employee_fields(sample_data: dict[str, list[dict[str, Any]]]) -> None:
    """Employees should have all required fields."""
    emp = sample_data["employees"][0]
    required = [
        "employee_id",
        "first_name",
        "last_name",
        "email",
        "gender",
        "birth_date",
        "hire_date",
        "department_id",
        "position_id",
        "employment_type",
        "work_location",
        "status",
    ]
    for field in required:
        assert field in emp


def test_compensation_linked_to_employees(sample_data: dict[str, list[dict[str, Any]]]) -> None:
    """Every compensation record should reference an existing employee."""
    emp_ids = {e["employee_id"] for e in sample_data["employees"]}
    for comp in sample_data["compensation"]:
        assert comp["employee_id"] in emp_ids


def test_performance_scores_in_range(sample_data: dict[str, list[dict[str, Any]]]) -> None:
    """Performance scores should be between 1.0 and 5.0."""
    for perf in sample_data["performance"]:
        assert 1.0 <= perf["overall_score"] <= 5.0
        assert 1.0 <= perf["goals_score"] <= 5.0
        assert 1.0 <= perf["competency_score"] <= 5.0


def test_positions_have_salary_bands(sample_data: dict[str, list[dict[str, Any]]]) -> None:
    """Positions should have min_salary < max_salary."""
    for pos in sample_data["positions"]:
        assert pos["min_salary"] < pos["max_salary"]


def test_reproducibility() -> None:
    """Same seed should produce identical data."""
    gen1 = HRDataGenerator(n_employees=50, seed=123)
    gen1.generate_all()
    data1 = gen1.get_table_data()

    gen2 = HRDataGenerator(n_employees=50, seed=123)
    gen2.generate_all()
    data2 = gen2.get_table_data()

    for table in data1:
        assert len(data1[table]) == len(data2[table])
        if data1[table]:
            # Compare first row (excluding dates which might differ in format)
            for key in data1[table][0]:
                if not isinstance(data1[table][0][key], dt.date):
                    assert data1[table][0][key] == data2[table][0][key], (
                        f"Mismatch in {table}.{key}"
                    )


def test_write_to_database(tmp_path: Any) -> None:
    """Should write all data to a SQLite database."""
    db_path = tmp_path / "test.db"
    url = f"sqlite:///{db_path}"

    gen = HRDataGenerator(n_employees=50, seed=42)
    gen.generate_all()
    gen.write_to_database(url)

    assert db_path.exists()
    assert db_path.stat().st_size > 0


def test_training_records_exist(sample_data: dict[str, list[dict[str, Any]]]) -> None:
    """Training table should have records."""
    assert len(sample_data["training"]) > 0
    for rec in sample_data["training"][:10]:
        assert rec["hours"] > 0
        assert rec["status"] in ("Completed", "In Progress", "Cancelled")


def test_absences_have_valid_types(sample_data: dict[str, list[dict[str, Any]]]) -> None:
    """Absence records should have valid types."""
    valid_types = {"Vacation", "Sick", "Parental", "Personal"}
    for absence in sample_data["absences"][:20]:
        assert absence["absence_type"] in valid_types
        assert absence["days"] > 0
