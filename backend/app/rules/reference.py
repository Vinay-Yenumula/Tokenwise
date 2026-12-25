"""Load and normalise the six reference files (BR-01)."""

from __future__ import annotations

from collections import defaultdict
from datetime import date
from typing import Iterable

from app.rules.money import D
from app.rules.normalize import lower_text, trim, upper_code
from app.rules.types import DepartmentRef, PriceRow


def parse_date(value: str) -> date | None:
    text = trim(value)
    try:
        return date.fromisoformat(text)
    except ValueError:
        return None


def load_reference(
    departments_rows: Iterable[dict[str, str]],
    users_rows: Iterable[dict[str, str]],
    history_rows: Iterable[dict[str, str]],
    projects_rows: Iterable[dict[str, str]],
    price_rows: Iterable[dict[str, str]],
    alias_rows: Iterable[dict[str, str]],
) -> tuple[
    list[DepartmentRef],
    dict[str, dict[str, str]],
    dict[str, list[tuple[date, str, int]]],
    dict[str, str],
    list[PriceRow],
    dict[str, str],
]:
    departments: list[DepartmentRef] = []
    seen_dept: set[str] = set()
    for row in departments_rows:
        code = upper_code(row.get("department_code"))
        if not code or code in seen_dept:
            continue
        seen_dept.add(code)
        budget_raw = trim(row.get("monthly_budget_usd"))
        budget = D(budget_raw) if budget_raw else None
        departments.append(
            DepartmentRef(
                department_code=code,
                department_name=trim(row.get("department_name")),
                monthly_budget_usd=budget,
            )
        )
    departments.sort(key=lambda d: d.department_code)

    users: dict[str, dict[str, str]] = {}
    for row in users_rows:
        email = lower_text(row.get("user_email"))
        if email and email not in users:
            users[email] = {
                "user_email": email,
                "full_name": trim(row.get("full_name")),
                "employee_type": trim(row.get("employee_type")),
            }

    history: dict[str, list[tuple[date, str, int]]] = defaultdict(list)
    for index, row in enumerate(history_rows):
        email = lower_text(row.get("user_email"))
        code = upper_code(row.get("department_code"))
        effective = parse_date(row.get("effective_from") or "")
        if not email or not code or effective is None:
            continue
        history[email].append((effective, code, index))
    for email in history:
        # Latest effective_from wins; same-day ties keep the later file row.
        history[email].sort(key=lambda item: (item[0], item[2]))

    projects: dict[str, str] = {}
    for row in projects_rows:
        code = upper_code(row.get("project_code"))
        owner = upper_code(row.get("owning_department_code"))
        if code and code not in projects:
            projects[code] = owner

    prices: list[PriceRow] = []
    for index, row in enumerate(price_rows):
        model = lower_text(row.get("model"))
        effective = parse_date(row.get("effective_from") or "")
        if not model or effective is None:
            continue
        try:
            prices.append(
                PriceRow(
                    model=model,
                    effective_from=effective,
                    input_usd_per_mtok=D(trim(row.get("input_usd_per_mtok")) or "0"),
                    cached_input_usd_per_mtok=D(trim(row.get("cached_input_usd_per_mtok")) or "0"),
                    output_usd_per_mtok=D(trim(row.get("output_usd_per_mtok")) or "0"),
                    source_order=index,
                )
            )
        except Exception:
            continue
    prices.sort(key=lambda p: (p.model, p.effective_from, p.source_order))

    aliases: dict[str, str] = {}
    for row in alias_rows:
        alias = lower_text(row.get("alias"))
        model = lower_text(row.get("model"))
        if alias and model and alias not in aliases:
            aliases[alias] = model

    return departments, users, history, projects, prices, aliases
