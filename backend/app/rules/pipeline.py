"""Chargeback orchestrator for BR-01 through BR-21.

Each stage lives in its own module:
  reference.py    load reference files
  validation.py   BR-01 to BR-08
  pricing.py      BR-09 to BR-12
  attribution.py  BR-13 to BR-14
  chargeback.py   BR-15 to BR-21
"""

from __future__ import annotations

from decimal import Decimal

from app.rules.attribution import attribute_request
from app.rules.chargeback import build_reports
from app.rules.pricing import price_in_effect, price_index, request_cost, resolve_model
from app.rules.reference import load_reference
from app.rules.types import PipelineResult, PriceRow
from app.rules.validation import classify_usage_rows

# Re-exported so existing imports from app.rules.pipeline keep working.
from app.rules.types import ClassifiedRow, DepartmentRef  # noqa: F401

__all__ = [
    "ClassifiedRow",
    "DepartmentRef",
    "PipelineResult",
    "PriceRow",
    "build_reports",
    "classify_usage_rows",
    "price_and_attribute",
    "request_cost",
    "run_pipeline",
]


def price_and_attribute(result: PipelineResult) -> None:
    """BR-09 through BR-14 for rows that survived cleaning as success."""
    priced_models = {price.model for price in result.prices}
    by_model = price_index(result.prices)
    known = {dept.department_code for dept in result.departments}

    for row in result.classified:
        if row.disposition != "VALID_SUCCESS":
            continue
        resolved = resolve_model(row.model, priced_models, result.aliases)
        if resolved is None:
            row.disposition = "UNPRICED"
            row.reason = "UNKNOWN_MODEL"
            continue
        row.priced_model = resolved
        assert row.utc_date is not None
        price = price_in_effect(resolved, row.utc_date, by_model)
        if price is None:
            row.disposition = "UNPRICED"
            row.reason = "NO_PRICE_IN_EFFECT"
            continue
        row.price_effective_from = price.effective_from
        row.cost_usd = request_cost(
            row.input_tokens or 0,
            row.cached_input_tokens or 0,
            row.output_tokens or 0,
            price,
        )
        dept, kind = attribute_request(
            row.user_email,
            row.project_code,
            row.utc_date,
            result.history,
            result.projects,
            known,
        )
        row.department_code = dept
        row.attribution = kind
        row.disposition = "BILLED"
        row.reason = None


def run_pipeline(
    *,
    usage_rows: list[dict[str, str]],
    departments_rows: list[dict[str, str]],
    users_rows: list[dict[str, str]],
    history_rows: list[dict[str, str]],
    projects_rows: list[dict[str, str]],
    price_rows: list[dict[str, str]],
    alias_rows: list[dict[str, str]],
    billing_month: str,
    platform_fee_usd: Decimal,
    days_in_month: int,
) -> PipelineResult:
    departments, users, history, projects, prices, aliases = load_reference(
        departments_rows, users_rows, history_rows, projects_rows, price_rows, alias_rows
    )
    classified = classify_usage_rows(usage_rows, billing_month)
    result = PipelineResult(
        billing_month=billing_month,
        rows_in_file=len(usage_rows),
        classified=classified,
        departments=departments,
        prices=prices,
        aliases=aliases,
        users=users,
        history=history,
        projects=projects,
        platform_fee_usd=platform_fee_usd,
        days_in_month=days_in_month,
    )
    price_and_attribute(result)
    build_reports(result)
    return result
