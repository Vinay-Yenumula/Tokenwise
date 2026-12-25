"""Persist a pipeline run. Re-importing a month replaces that month's rows."""

from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal

from sqlalchemy import delete
from sqlalchemy.orm import Session

from app.models import (
    AppUser,
    BillingRun,
    Department,
    ImportSourceFile,
    ModelAlias,
    PriceSheetRow,
    Project,
    UsageRow,
    UserDepartmentHistory,
)
from app.rules.csv_io import REQUIRED_FILES, read_csv_bytes
from app.rules.pipeline import PipelineResult, run_pipeline


class ImportError_(ValueError):
    pass


def parse_uploads(files: dict[str, bytes]) -> dict[str, list[dict[str, str]]]:
    missing = [REQUIRED_FILES[name] for name in REQUIRED_FILES if name not in files or not files[name]]
    if missing:
        raise ImportError_(f"Missing required files: {', '.join(missing)}")
    pack: dict[str, list[dict[str, str]]] = {}
    for name in REQUIRED_FILES:
        try:
            pack[name] = read_csv_bytes(files[name])
        except UnicodeDecodeError as exc:
            raise ImportError_(f"{REQUIRED_FILES[name]} is not valid UTF-8") from exc
        except Exception as exc:
            raise ImportError_(f"Could not read {REQUIRED_FILES[name]}: {exc}") from exc
    if not pack["departments"]:
        raise ImportError_("departments.csv has no data rows")
    return pack


def run_from_pack(
    pack: dict[str, list[dict[str, str]]],
    billing_month: str,
    platform_fee_usd: Decimal,
    days_in_month: int,
) -> PipelineResult:
    return run_pipeline(
        usage_rows=pack["usage_events"],
        departments_rows=pack["departments"],
        users_rows=pack["users"],
        history_rows=pack["user_department_history"],
        projects_rows=pack["projects"],
        price_rows=pack["price_sheet"],
        alias_rows=pack["model_aliases"],
        billing_month=billing_month,
        platform_fee_usd=platform_fee_usd,
        days_in_month=days_in_month,
    )


def replace_month(db: Session, result: PipelineResult, source_files: dict[str, bytes] | None = None) -> None:
    """Delete the previous run for this month, then insert the new one."""
    month = result.billing_month
    db.execute(delete(UsageRow).where(UsageRow.billing_month == month))
    db.execute(delete(ModelAlias).where(ModelAlias.billing_month == month))
    db.execute(delete(PriceSheetRow).where(PriceSheetRow.billing_month == month))
    db.execute(delete(Project).where(Project.billing_month == month))
    db.execute(delete(UserDepartmentHistory).where(UserDepartmentHistory.billing_month == month))
    db.execute(delete(AppUser).where(AppUser.billing_month == month))
    db.execute(delete(Department).where(Department.billing_month == month))
    db.execute(delete(BillingRun).where(BillingRun.billing_month == month))
    db.flush()

    db.add(
        BillingRun(
            billing_month=month,
            imported_at=datetime.now(timezone.utc),
            rows_in_file=result.rows_in_file,
            platform_fee_usd=result.platform_fee_usd,
            days_in_month=result.days_in_month,
        )
    )
    db.flush()

    for dept in result.departments:
        db.add(
            Department(
                billing_month=month,
                department_code=dept.department_code,
                department_name=dept.department_name,
                monthly_budget_usd=dept.monthly_budget_usd,
            )
        )
    for user in result.users.values():
        db.add(
            AppUser(
                billing_month=month,
                user_email=user["user_email"],
                full_name=user["full_name"],
                employee_type=user["employee_type"],
            )
        )
    for email, rows in result.history.items():
        for effective, code, order in rows:
            db.add(
                UserDepartmentHistory(
                    billing_month=month,
                    user_email=email,
                    department_code=code,
                    effective_from=effective,
                    source_order=order,
                )
            )
    for code, owner in result.projects.items():
        db.add(
            Project(
                billing_month=month,
                project_code=code,
                project_name="",
                owning_department_code=owner,
            )
        )
    for price in result.prices:
        db.add(
            PriceSheetRow(
                billing_month=month,
                model=price.model,
                effective_from=price.effective_from,
                input_usd_per_mtok=price.input_usd_per_mtok,
                cached_input_usd_per_mtok=price.cached_input_usd_per_mtok,
                output_usd_per_mtok=price.output_usd_per_mtok,
                source_order=price.source_order,
            )
        )
    for alias, model in result.aliases.items():
        db.add(ModelAlias(billing_month=month, alias=alias, model=model))

    for row in result.classified:
        db.add(
            UsageRow(
                billing_month=month,
                source_row_number=row.source_row_number,
                event_id_raw=row.raw.get("event_id", ""),
                timestamp_raw=row.raw.get("timestamp", ""),
                user_email_raw=row.raw.get("user_email", ""),
                project_code_raw=row.raw.get("project_code", ""),
                model_raw=row.raw.get("model", ""),
                input_tokens_raw=row.raw.get("input_tokens", ""),
                cached_input_tokens_raw=row.raw.get("cached_input_tokens", ""),
                output_tokens_raw=row.raw.get("output_tokens", ""),
                status_raw=row.raw.get("status", ""),
                event_id=row.event_id,
                user_email=row.user_email,
                project_code=row.project_code,
                model=row.model,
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
                cost_usd=row.cost_usd,
                department_code=row.department_code,
                attribution=row.attribution,
                is_duplicate=row.reason in ("DUPLICATE_EXACT", "DUPLICATE_CONFLICT"),
            )
        )
    if source_files is not None:
        store_source_files(db, month, source_files)
    db.commit()


def load_source_files(db: Session, billing_month: str) -> dict[str, bytes]:
    rows = db.query(ImportSourceFile).filter(ImportSourceFile.billing_month == billing_month).all()
    return {row.file_key: bytes(row.content) for row in rows}


def store_source_files(db: Session, billing_month: str, files: dict[str, bytes]) -> None:
    now = datetime.now(timezone.utc)
    for key in REQUIRED_FILES:
        row = db.get(ImportSourceFile, (billing_month, key))
        if row is None:
            db.add(
                ImportSourceFile(
                    billing_month=billing_month,
                    file_key=key,
                    content=files[key],
                    updated_at=now,
                )
            )
        else:
            row.content = files[key]
            row.updated_at = now


def merge_source_files(
    stored: dict[str, bytes],
    uploaded: dict[str, bytes],
) -> tuple[dict[str, bytes], list[str], list[str]]:
    merged = dict(stored)
    merged.update(uploaded)
    updated = [key for key in REQUIRED_FILES if key in uploaded]
    reused = [key for key in REQUIRED_FILES if key not in uploaded]
    return merged, updated, reused


def import_pack(
    db: Session,
    files: dict[str, bytes],
    billing_month: str,
    platform_fee_usd: Decimal,
    days_in_month: int,
    merge_existing: bool = False,
) -> tuple[PipelineResult, list[str], list[str]]:
    uploaded = {key: payload for key, payload in files.items() if payload}
    if merge_existing:
        stored = load_source_files(db, billing_month)
        merged, updated, reused = merge_source_files(stored, uploaded)
    else:
        merged = uploaded
        updated = [key for key in REQUIRED_FILES if key in uploaded]
        reused = []
    pack = parse_uploads(merged)
    result = run_from_pack(pack, billing_month, platform_fee_usd, days_in_month)
    replace_month(db, result, source_files=merged)
    return result, updated, reused
