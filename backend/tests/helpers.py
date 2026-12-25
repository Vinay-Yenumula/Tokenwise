"""Tiny in-memory data packs for business-rule tests."""

from __future__ import annotations

from decimal import Decimal

from app.rules.pipeline import run_pipeline

DEFAULT_DEPTS = [
    {"department_code": "ENG", "department_name": "Engineering", "monthly_budget_usd": "100.00"},
    {"department_code": "OPS", "department_name": "Operations", "monthly_budget_usd": "50.00"},
    {"department_code": "LEG", "department_name": "Legal", "monthly_budget_usd": ""},
]
DEFAULT_USERS = [
    {"user_email": "ann@example.com", "full_name": "Ann", "employee_type": "Employee"},
    {"user_email": "bob@example.com", "full_name": "Bob", "employee_type": "Employee"},
]
DEFAULT_HISTORY = [
    {"user_email": "ann@example.com", "department_code": "ENG", "effective_from": "2026-01-01"},
    {"user_email": "bob@example.com", "department_code": "OPS", "effective_from": "2026-11-20"},
]
DEFAULT_PROJECTS = [
    {"project_code": "PRJ-1", "project_name": "One", "owning_department_code": "ENG"},
    {"project_code": "PRJ-2", "project_name": "Two", "owning_department_code": "OPS"},
    {"project_code": "PRJ-X", "project_name": "Unknown owner", "owning_department_code": "RND"},
]
DEFAULT_PRICES = [
    {
        "model": "orca-mini",
        "effective_from": "2026-09-01",
        "input_usd_per_mtok": "1.00",
        "cached_input_usd_per_mtok": "0.10",
        "output_usd_per_mtok": "2.00",
    },
    {
        "model": "orca-mini",
        "effective_from": "2026-11-16",
        "input_usd_per_mtok": "2.00",
        "cached_input_usd_per_mtok": "0.20",
        "output_usd_per_mtok": "4.00",
    },
    {
        "model": "late-model",
        "effective_from": "2026-11-10",
        "input_usd_per_mtok": "10.00",
        "cached_input_usd_per_mtok": "1.00",
        "output_usd_per_mtok": "20.00",
    },
]
DEFAULT_ALIASES = [{"alias": "mini", "model": "orca-mini"}]


def event(**overrides: str) -> dict[str, str]:
    row = {
        "event_id": "EVT-1",
        "timestamp": "2026-11-05T10:00:00Z",
        "user_email": "ann@example.com",
        "project_code": "PRJ-1",
        "model": "orca-mini",
        "input_tokens": "1000000",
        "cached_input_tokens": "",
        "output_tokens": "0",
        "status": "success",
    }
    row.update(overrides)
    return row


def run(usage, **kwargs):
    return run_pipeline(
        usage_rows=usage,
        departments_rows=kwargs.get("departments", DEFAULT_DEPTS),
        users_rows=kwargs.get("users", DEFAULT_USERS),
        history_rows=kwargs.get("history", DEFAULT_HISTORY),
        projects_rows=kwargs.get("projects", DEFAULT_PROJECTS),
        price_rows=kwargs.get("prices", DEFAULT_PRICES),
        alias_rows=kwargs.get("aliases", DEFAULT_ALIASES),
        billing_month=kwargs.get("billing_month", "2026-11"),
        platform_fee_usd=kwargs.get("platform_fee_usd", Decimal("1200.00")),
        days_in_month=kwargs.get("days_in_month", 30),
    )
