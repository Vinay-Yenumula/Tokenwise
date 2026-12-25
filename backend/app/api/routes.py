"""REST endpoints required by the Tokenwise spec."""

from __future__ import annotations

import csv
import io
from pathlib import Path

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.db import get_db
from app.rules.csv_io import REQUIRED_FILES
from app.services.import_service import ImportError_, import_pack
from app.services.report_service import MonthNotImported, exclusion_rows, load_result

router = APIRouter(prefix="/api")


def _month(settings: Settings, month: str | None) -> str:
    return month or settings.billing_month


def _load(db: Session, settings: Settings, month: str | None):
    try:
        return load_result(db, _month(settings, month))
    except MonthNotImported as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


def _import_response(result, updated_files: list[str], reused_files: list[str]) -> dict:
    return {
        "billing_month": result.billing_month,
        "counts": result.import_counts,
        "summary": {
            "rows_in_file": result.summary["rows_in_file"],
            "billed_events": result.summary["billed_events"],
            "error_events": result.summary["error_events"],
            "excluded_rows": result.summary["excluded_rows"],
            "unpriced_events": result.summary["unpriced_events"],
            "grand_total_usd": result.summary["grand_total_usd"],
        },
        "updated_files": updated_files,
        "reused_files": reused_files,
    }


def _selected_upload(upload: UploadFile | None) -> bool:
    return upload is not None and bool(upload.filename)


@router.post("/imports")
async def create_import(
    usage_events: UploadFile | None = File(None),
    price_sheet: UploadFile | None = File(None),
    model_aliases: UploadFile | None = File(None),
    users: UploadFile | None = File(None),
    user_department_history: UploadFile | None = File(None),
    departments: UploadFile | None = File(None),
    projects: UploadFile | None = File(None),
    billing_month: str | None = Form(None),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict:
    uploads = {
        "usage_events": usage_events,
        "price_sheet": price_sheet,
        "model_aliases": model_aliases,
        "users": users,
        "user_department_history": user_department_history,
        "departments": departments,
        "projects": projects,
    }
    files: dict[str, bytes] = {}
    for key, upload in uploads.items():
        if _selected_upload(upload):
            files[key] = await upload.read()
    if not files:
        raise HTTPException(status_code=400, detail="Upload at least one CSV file.")
    month = billing_month or settings.billing_month
    try:
        result, updated_files, reused_files = import_pack(
            db,
            files,
            month,
            settings.platform_fee_usd,
            settings.days_in_month,
            merge_existing=True,
        )
    except ImportError_ as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return _import_response(result, updated_files, reused_files)


@router.post("/imports/sample")
def import_sample(
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict:
    root = Path(settings.sample_data_dir)
    files: dict[str, bytes] = {}
    for key, filename in REQUIRED_FILES.items():
        path = root / filename
        if not path.exists():
            raise HTTPException(status_code=404, detail=f"Sample file {filename} is not available")
        files[key] = path.read_bytes()
    result, updated_files, reused_files = import_pack(
        db, files, settings.billing_month, settings.platform_fee_usd, settings.days_in_month
    )
    return _import_response(result, updated_files, reused_files)


@router.get("/summary")
def get_summary(
    month: str | None = Query(None),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict:
    return _load(db, settings, month).summary


@router.get("/departments")
def list_departments(
    month: str | None = Query(None),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict:
    result = _load(db, settings, month)
    return {
        "billing_month": result.billing_month,
        "departments": [
            {k: v for k, v in row.items() if k not in ("cost_by_user", "cost_by_model", "daily_running", "direct_cost_unrounded")}
            for row in result.department_reports
        ],
        "unallocated": result.unallocated_report,
        "grand_total_usd": result.summary["grand_total_usd"],
        "platform_fee_allocated_usd": result.summary["platform_fee_allocated_usd"],
        "total_direct_cost_usd": result.summary["total_direct_cost_usd"],
        "unallocated_direct_cost_usd": result.summary["unallocated_direct_cost_usd"],
    }


@router.get("/departments/{code}")
def get_department(
    code: str,
    month: str | None = Query(None),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict:
    result = _load(db, settings, month)
    wanted = code.strip().upper()
    for row in result.department_reports:
        if row["department_code"] == wanted:
            return {"billing_month": result.billing_month, **row}
    raise HTTPException(status_code=404, detail=f"Unknown department {wanted}")


@router.get("/exclusions")
def list_exclusions(
    month: str | None = Query(None),
    kind: str | None = Query(None),
    reason: str | None = Query(None),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict:
    result = _load(db, settings, month)
    rows = exclusion_rows(result)
    if kind:
        rows = [row for row in rows if row["kind"] == kind]
    if reason:
        rows = [row for row in rows if row["reason"] == reason]
    return {
        "billing_month": result.billing_month,
        "counts": {
            "excluded_rows": result.summary["excluded_rows"],
            "error_events": result.summary["error_events"],
            "unpriced_events": result.summary["unpriced_events"],
            "unpriced_by_model": result.summary["unpriced_by_model"],
            "rows_in_file": result.summary["rows_in_file"],
        },
        "rows": rows,
    }


@router.get("/prices")
def list_prices(
    month: str | None = Query(None),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict:
    result = _load(db, settings, month)
    return {
        "billing_month": result.billing_month,
        "prices": result.price_report,
        "cost_by_price_period_usd": result.summary["cost_by_price_period_usd"],
        "cost_by_model_usd": result.summary["cost_by_model_usd"],
    }


@router.get("/exports/chargeback.csv")
def export_chargeback(
    month: str | None = Query(None),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> StreamingResponse:
    result = _load(db, settings, month)
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(
        [
            "department_code",
            "department_name",
            "direct_cost_usd",
            "platform_share_usd",
            "total_charge_usd",
            "budget_usd",
            "pct_of_budget",
            "status",
            "breach_date",
        ]
    )
    for row in result.department_reports:
        writer.writerow(
            [
                row["department_code"],
                row["department_name"],
                row["direct_cost_usd"],
                row["platform_share_usd"],
                row["total_charge_usd"],
                row["budget_usd"],
                row["pct_of_budget"],
                row["status"],
                row["breach_date"],
            ]
        )
    unalloc = result.unallocated_report
    writer.writerow(
        [
            unalloc["department_code"],
            unalloc["department_name"],
            unalloc["direct_cost_usd"],
            unalloc["platform_share_usd"],
            unalloc["total_charge_usd"],
            unalloc["budget_usd"],
            unalloc["pct_of_budget"],
            unalloc["status"],
            unalloc["breach_date"],
        ]
    )
    buffer.seek(0)
    filename = f"chargeback-{result.billing_month}.csv"
    return StreamingResponse(
        iter([buffer.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
