"""The supplied pack must stay internally consistent after a full pipeline run."""

from __future__ import annotations

from decimal import Decimal
from pathlib import Path

from app.rules.csv_io import load_pack
from app.rules.pipeline import run_pipeline


def test_sample_pack_row_accounting_and_fee_shares():
    pack = load_pack(Path(__file__).resolve().parents[2] / "data")
    result = run_pipeline(
        usage_rows=pack["usage_events"],
        departments_rows=pack["departments"],
        users_rows=pack["users"],
        history_rows=pack["user_department_history"],
        projects_rows=pack["projects"],
        price_rows=pack["price_sheet"],
        alias_rows=pack["model_aliases"],
        billing_month="2026-11",
        platform_fee_usd=Decimal("1200.00"),
        days_in_month=30,
    )
    summary = result.summary
    excluded = sum(summary["excluded_rows"].values())
    unpriced = sum(summary["unpriced_events"].values())
    assert summary["rows_in_file"] == 9881
    assert excluded + summary["error_events"] + unpriced + summary["billed_events"] == 9881
    assert sum(summary["attribution_counts"].values()) == summary["billed_events"]
    fee = sum(Decimal(row["platform_share_usd"]) for row in summary["departments"])
    assert fee == Decimal("1200.00")
    assert summary["platform_fee_allocated_usd"] == "1200.00"
    assert Decimal(summary["grand_total_usd"]) == Decimal(summary["total_direct_cost_usd"]) + Decimal("1200.00")
    codes = [row["department_code"] for row in summary["departments"]]
    assert codes == sorted(codes)
    legal = next(row for row in summary["departments"] if row["department_code"] == "LEG")
    assert legal["status"] == "No budget"
    assert legal["budget_usd"] == ""
    assert legal["breach_date"] == ""
