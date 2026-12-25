"""Chargeback aggregation: BR-15 through BR-21, plus the price-period report."""

from __future__ import annotations

from collections import defaultdict
from datetime import date
from decimal import Decimal
from typing import Any

from app.rules.money import ZERO, floor_cents, money_str, pct_str, round_money, round_pct
from app.rules.pricing import price_index
from app.rules.timestamps import month_dates
from app.rules.types import (
    ATTRIBUTION_KINDS,
    EXCLUSION_REASONS,
    UNPRICED_REASONS,
    ClassifiedRow,
    PipelineResult,
)


def largest_remainder(
    unrounded_direct: dict[str, Decimal],
    platform_fee: Decimal,
) -> dict[str, Decimal]:
    """BR-16: split the fee by unrounded direct cost using largest remainder."""
    eligible = {code: cost for code, cost in unrounded_direct.items() if cost > ZERO}
    shares = {code: ZERO for code in unrounded_direct}
    if not eligible:
        return shares

    total_direct = sum(eligible.values(), ZERO)
    fee_cents = int((platform_fee * Decimal(100)).to_integral_value())
    floored: dict[str, int] = {}
    fractions: dict[str, Decimal] = {}
    for code, cost in eligible.items():
        exact_share = platform_fee * cost / total_direct
        exact_cents = exact_share * Decimal(100)
        down = floor_cents(exact_share)
        floored[code] = down
        fractions[code] = exact_cents - Decimal(down)

    leftover = fee_cents - sum(floored.values())
    order = sorted(eligible.keys(), key=lambda code: (-fractions[code], code))
    for i in range(leftover):
        floored[order[i]] += 1

    for code, cents in floored.items():
        shares[code] = Decimal(cents) / Decimal(100)
    return shares


def status_for(pct: Decimal | None, budget: Decimal | None) -> tuple[str, str]:
    """BR-18: status from the rounded percentage of budget."""
    if budget is None:
        return "", "No budget"
    rounded = round_pct(pct if pct is not None else ZERO)
    if rounded < Decimal("80.0"):
        return pct_str(pct if pct is not None else ZERO), "OK"
    if rounded < Decimal("100.0"):
        return pct_str(pct if pct is not None else ZERO), "Watch"
    if rounded < Decimal("120.0"):
        return pct_str(pct if pct is not None else ZERO), "Over"
    return pct_str(pct if pct is not None else ZERO), "Critical"


def breach_date(
    daily_unrounded: dict[date, Decimal],
    fee_share: Decimal,
    budget: Decimal | None,
    days: list[date],
    days_in_month: int,
) -> str:
    """BR-19: first day running_charge(d) > budget, compared without rounding."""
    if budget is None:
        return ""
    running_direct = ZERO
    for index, day in enumerate(days, start=1):
        running_direct += daily_unrounded.get(day, ZERO)
        running_charge = running_direct + (fee_share * Decimal(index) / Decimal(days_in_month))
        if running_charge > budget:
            return day.isoformat()
    return ""


def build_reports(result: PipelineResult) -> None:
    """Fill summary, department, unallocated and price reports from classified rows."""
    excluded_counts = {reason: 0 for reason in EXCLUSION_REASONS}
    unpriced_counts = {reason: 0 for reason in UNPRICED_REASONS}
    unpriced_by_model: dict[str, int] = defaultdict(int)
    attribution_counts = {kind: 0 for kind in ATTRIBUTION_KINDS}
    error_events = 0
    billed: list[ClassifiedRow] = []

    for row in result.classified:
        if row.disposition == "EXCLUDED" and row.reason in excluded_counts:
            excluded_counts[row.reason] += 1
        elif row.disposition == "ERROR":
            error_events += 1
        elif row.disposition == "UNPRICED" and row.reason in unpriced_counts:
            unpriced_counts[row.reason] += 1
            unpriced_by_model[row.model] += 1
        elif row.disposition == "BILLED":
            billed.append(row)
            if row.attribution in attribution_counts:
                attribution_counts[row.attribution] += 1

    billed_tokens = {
        "input": sum(row.input_tokens or 0 for row in billed),
        "cached_input": sum(row.cached_input_tokens or 0 for row in billed),
        "output": sum(row.output_tokens or 0 for row in billed),
    }

    dept_codes = [d.department_code for d in result.departments]
    unrounded_direct: dict[str, Decimal] = {code: ZERO for code in dept_codes}
    daily_cost: dict[str, dict[date, Decimal]] = {code: defaultdict(lambda: ZERO) for code in dept_codes}
    cost_by_user_dept: dict[str, dict[str, Decimal]] = {code: defaultdict(lambda: ZERO) for code in dept_codes}
    cost_by_model_dept: dict[str, dict[str, Decimal]] = {code: defaultdict(lambda: ZERO) for code in dept_codes}
    unallocated_cost = ZERO
    cost_by_model: dict[str, Decimal] = defaultdict(lambda: ZERO)
    cost_by_period: dict[str, Decimal] = defaultdict(lambda: ZERO)
    cost_by_user: dict[str, Decimal] = defaultdict(lambda: ZERO)

    for row in billed:
        cost = row.cost_usd or ZERO
        model_key = row.priced_model or row.model
        period_key = f"{model_key}@{row.price_effective_from.isoformat()}" if row.price_effective_from else model_key
        cost_by_model[model_key] += cost
        cost_by_period[period_key] += cost
        if row.user_email:
            cost_by_user[row.user_email] += cost
        if row.department_code and row.department_code in unrounded_direct:
            unrounded_direct[row.department_code] += cost
            if row.utc_date:
                daily_cost[row.department_code][row.utc_date] += cost
            user_key = row.user_email if row.user_email else "(blank)"
            cost_by_user_dept[row.department_code][user_key] += cost
            cost_by_model_dept[row.department_code][model_key] += cost
        else:
            unallocated_cost += cost

    fee_shares = largest_remainder(unrounded_direct, result.platform_fee_usd)
    days = month_dates(result.billing_month, result.days_in_month)

    department_reports: list[dict[str, Any]] = []
    summary_departments: list[dict[str, Any]] = []
    rounded_direct_sum = ZERO

    for dept in result.departments:
        code = dept.department_code
        direct_rounded = round_money(unrounded_direct[code])
        rounded_direct_sum += direct_rounded
        share = fee_shares.get(code, ZERO)
        total = direct_rounded + share
        budget = dept.monthly_budget_usd
        if budget is None:
            pct_value = None
            pct_text, status = "", "No budget"
            budget_text = ""
        else:
            pct_value = (total / budget * Decimal(100)) if budget != ZERO else None
            if pct_value is None:
                pct_text, status = "", "No budget"
            else:
                pct_text, status = status_for(pct_value, budget)
            budget_text = money_str(budget)
        breach = breach_date(
            daily_cost[code],
            share,
            budget if budget not in (None, ZERO) else None,
            days,
            result.days_in_month,
        )
        if budget is None or budget == ZERO:
            breach = ""

        running_rows = []
        running_direct = ZERO
        for index, day in enumerate(days, start=1):
            day_cost = daily_cost[code].get(day, ZERO)
            running_direct += day_cost
            running_fee = share * Decimal(index) / Decimal(result.days_in_month)
            running_charge = running_direct + running_fee
            running_rows.append(
                {
                    "date": day.isoformat(),
                    "day": index,
                    "direct_cost_usd": money_str(day_cost),
                    "direct_cost_unrounded": str(day_cost),
                    "running_direct_usd": money_str(running_direct),
                    "running_fee_usd": money_str(running_fee),
                    "running_charge_usd": money_str(running_charge),
                    "running_charge_unrounded": str(running_charge),
                    "budget_usd": budget_text,
                    "over_budget": bool(budget is not None and budget != ZERO and running_charge > budget),
                }
            )

        by_user = [
            {"user_email": email, "cost_usd": money_str(cost)}
            for email, cost in sorted(cost_by_user_dept[code].items(), key=lambda item: (-item[1], item[0]))
        ]
        by_model = [
            {"model": model, "cost_usd": money_str(cost)}
            for model, cost in sorted(cost_by_model_dept[code].items(), key=lambda item: (-item[1], item[0]))
        ]

        report = {
            "department_code": code,
            "department_name": dept.department_name,
            "direct_cost_usd": money_str(direct_rounded),
            "direct_cost_unrounded": str(unrounded_direct[code]),
            "platform_share_usd": money_str(share),
            "total_charge_usd": money_str(total),
            "budget_usd": budget_text,
            "pct_of_budget": pct_text,
            "status": status,
            "breach_date": breach,
            "cost_by_user": by_user,
            "cost_by_model": by_model,
            "daily_running": running_rows,
        }
        department_reports.append(report)
        summary_departments.append(
            {
                "department_code": code,
                "department_name": dept.department_name,
                "direct_cost_usd": money_str(direct_rounded),
                "platform_share_usd": money_str(share),
                "total_charge_usd": money_str(total),
                "budget_usd": budget_text,
                "pct_of_budget": pct_text,
                "status": status,
                "breach_date": breach,
            }
        )

    unallocated_rounded = round_money(unallocated_cost)
    total_direct = rounded_direct_sum + unallocated_rounded
    any_usage = any(cost > ZERO for cost in unrounded_direct.values())
    platform_allocated = result.platform_fee_usd if any_usage else ZERO
    grand_total = total_direct + platform_allocated

    top_users = sorted(cost_by_user.items(), key=lambda item: (-item[1], item[0]))[:5]

    result.department_reports = department_reports
    result.unallocated_report = {
        "department_code": "UNALLOCATED",
        "department_name": "Unallocated",
        "direct_cost_usd": money_str(unallocated_rounded),
        "direct_cost_unrounded": str(unallocated_cost),
        "platform_share_usd": "0.00",
        "total_charge_usd": money_str(unallocated_rounded),
        "budget_usd": "",
        "pct_of_budget": "",
        "status": "",
        "breach_date": "",
    }

    # Price sheet: period each row actually applied to in the billing month.
    by_model = price_index(result.prices)
    month_start, month_end = days[0], days[-1]
    billed_by_period: dict[tuple[str, date], Decimal] = defaultdict(lambda: ZERO)
    for row in billed:
        if row.priced_model and row.price_effective_from:
            billed_by_period[(row.priced_model, row.price_effective_from)] += row.cost_usd or ZERO

    price_report: list[dict[str, Any]] = []
    for model, rows in sorted(by_model.items()):
        for i, price in enumerate(rows):
            next_start = rows[i + 1].effective_from if i + 1 < len(rows) else None
            applied_from = price.effective_from
            applied_to = next_start.fromordinal(next_start.toordinal() - 1) if next_start else None
            # Clip to the billing month.
            period_from = max(applied_from, month_start)
            period_to = month_end if applied_to is None else min(applied_to, month_end)
            applies = (
                period_from <= period_to
                and applied_from <= month_end
                and (applied_to is None or applied_to >= month_start)
            )
            price_report.append(
                {
                    "model": price.model,
                    "effective_from": price.effective_from.isoformat(),
                    "input_usd_per_mtok": f"{price.input_usd_per_mtok:.2f}",
                    "cached_input_usd_per_mtok": f"{price.cached_input_usd_per_mtok:.2f}",
                    "output_usd_per_mtok": f"{price.output_usd_per_mtok:.2f}",
                    "applied_from": period_from.isoformat() if applies else "",
                    "applied_to": period_to.isoformat() if applies else "",
                    "applies_in_month": applies,
                    "billed_cost_usd": money_str(billed_by_period.get((price.model, price.effective_from), ZERO)),
                }
            )
    result.price_report = price_report

    result.summary = {
        "billing_month": result.billing_month,
        "rows_in_file": result.rows_in_file,
        "excluded_rows": excluded_counts,
        "error_events": error_events,
        "unpriced_events": unpriced_counts,
        "unpriced_by_model": {key: unpriced_by_model[key] for key in sorted(unpriced_by_model)},
        "billed_events": len(billed),
        "billed_tokens": billed_tokens,
        "attribution_counts": attribution_counts,
        "departments": summary_departments,
        "unallocated_direct_cost_usd": money_str(unallocated_rounded),
        "total_direct_cost_usd": money_str(total_direct),
        "platform_fee_allocated_usd": money_str(platform_allocated),
        "grand_total_usd": money_str(grand_total),
        "cost_by_model_usd": {key: money_str(cost_by_model[key]) for key in sorted(cost_by_model)},
        "cost_by_price_period_usd": {key: money_str(cost_by_period[key]) for key in sorted(cost_by_period)},
        "top_5_users_by_cost": [
            {"user_email": email, "cost_usd": money_str(cost)} for email, cost in top_users
        ],
    }

    result.import_counts = {
        "rows_in_file": result.rows_in_file,
        "excluded_rows": excluded_counts,
        "error_events": error_events,
        "unpriced_events": unpriced_counts,
        "unpriced_by_model": result.summary["unpriced_by_model"],
        "billed_events": len(billed),
        "attribution_counts": attribution_counts,
        "departments": len(result.departments),
        "price_rows": len(result.prices),
        "users": len(result.users),
        "projects": len(result.projects),
        "aliases": len(result.aliases),
    }
