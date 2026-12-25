"""Rebuild reports from persisted rows using the same business-rule engine."""

from __future__ import annotations

from collections import defaultdict
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import (
    AppUser,
    BillingRun,
    Department,
    ModelAlias,
    PriceSheetRow,
    Project,
    UsageRow,
    UserDepartmentHistory,
)
from app.rules.pipeline import (
    ClassifiedRow,
    DepartmentRef,
    PipelineResult,
    PriceRow,
    build_reports,
)


class MonthNotImported(LookupError):
    pass


def load_result(db: Session, billing_month: str) -> PipelineResult:
    run = db.get(BillingRun, billing_month)
    if run is None:
        raise MonthNotImported(f"No import for billing month {billing_month}")

    departments = [
        DepartmentRef(
            department_code=row.department_code,
            department_name=row.department_name,
            monthly_budget_usd=row.monthly_budget_usd,
        )
        for row in db.scalars(
            select(Department).where(Department.billing_month == billing_month).order_by(Department.department_code)
        )
    ]
    users = {
        row.user_email: {
            "user_email": row.user_email,
            "full_name": row.full_name,
            "employee_type": row.employee_type,
        }
        for row in db.scalars(select(AppUser).where(AppUser.billing_month == billing_month))
    }
    history: dict[str, list[tuple]] = defaultdict(list)
    for row in db.scalars(
        select(UserDepartmentHistory)
        .where(UserDepartmentHistory.billing_month == billing_month)
        .order_by(UserDepartmentHistory.effective_from, UserDepartmentHistory.source_order)
    ):
        history[row.user_email].append((row.effective_from, row.department_code, row.source_order))

    projects = {
        row.project_code: row.owning_department_code
        for row in db.scalars(select(Project).where(Project.billing_month == billing_month))
    }
    prices = [
        PriceRow(
            model=row.model,
            effective_from=row.effective_from,
            input_usd_per_mtok=row.input_usd_per_mtok,
            cached_input_usd_per_mtok=row.cached_input_usd_per_mtok,
            output_usd_per_mtok=row.output_usd_per_mtok,
            source_order=row.source_order,
        )
        for row in db.scalars(
            select(PriceSheetRow)
            .where(PriceSheetRow.billing_month == billing_month)
            .order_by(PriceSheetRow.model, PriceSheetRow.effective_from, PriceSheetRow.source_order)
        )
    ]
    aliases = {
        row.alias: row.model
        for row in db.scalars(select(ModelAlias).where(ModelAlias.billing_month == billing_month))
    }

    classified: list[ClassifiedRow] = []
    for row in db.scalars(
        select(UsageRow).where(UsageRow.billing_month == billing_month).order_by(UsageRow.source_row_number)
    ):
        classified.append(
            ClassifiedRow(
                source_row_number=row.source_row_number,
                raw={
                    "event_id": row.event_id_raw,
                    "timestamp": row.timestamp_raw,
                    "user_email": row.user_email_raw,
                    "project_code": row.project_code_raw,
                    "model": row.model_raw,
                    "input_tokens": row.input_tokens_raw,
                    "cached_input_tokens": row.cached_input_tokens_raw,
                    "output_tokens": row.output_tokens_raw,
                    "status": row.status_raw,
                },
                event_id=row.event_id,
                timestamp_raw=row.timestamp_raw,
                user_email=row.user_email,
                project_code=row.project_code,
                model=row.model,
                input_tokens_raw=row.input_tokens_raw,
                cached_input_tokens_raw=row.cached_input_tokens_raw,
                output_tokens_raw=row.output_tokens_raw,
                status_raw=row.status_raw,
                disposition=row.disposition,
                reason=row.reason,
                timestamp_utc=row.timestamp_utc,
                utc_date=row.utc_date,
                input_tokens=row.input_tokens,
                cached_input_tokens=row.cached_input_tokens,
                output_tokens=row.output_tokens,
                status=row.status,
                priced_model=row.priced_model,
                price_effective_from=row.price_effective_from,
                cost_usd=Decimal(row.cost_usd) if row.cost_usd is not None else None,
                department_code=row.department_code,
                attribution=row.attribution,
            )
        )

    result = PipelineResult(
        billing_month=billing_month,
        rows_in_file=run.rows_in_file,
        classified=classified,
        departments=departments,
        prices=prices,
        aliases=aliases,
        users=users,
        history=history,
        projects=projects,
        platform_fee_usd=Decimal(run.platform_fee_usd),
        days_in_month=run.days_in_month,
    )
    build_reports(result)
    return result


def exclusion_rows(result: PipelineResult) -> list[dict]:
    rows = []
    for row in result.classified:
        if row.disposition == "EXCLUDED":
            kind = "excluded"
        elif row.disposition == "UNPRICED":
            kind = "unpriced"
        elif row.disposition == "ERROR":
            kind = "error"
        else:
            continue
        rows.append(
            {
                "kind": kind,
                "source_row_number": row.source_row_number,
                "event_id": row.event_id,
                "event_id_raw": row.raw.get("event_id", ""),
                "timestamp": row.raw.get("timestamp", ""),
                "user_email": row.raw.get("user_email", ""),
                "project_code": row.raw.get("project_code", ""),
                "model": row.raw.get("model", ""),
                "normalised_model": row.model,
                "input_tokens": row.raw.get("input_tokens", ""),
                "cached_input_tokens": row.raw.get("cached_input_tokens", ""),
                "output_tokens": row.raw.get("output_tokens", ""),
                "status": row.raw.get("status", ""),
                "reason": row.reason,
                "priced_model": row.priced_model,
            }
        )
    return rows
