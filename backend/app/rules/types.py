"""Shared types and reason codes for the chargeback pipeline."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal
from typing import Any

EXCLUSION_REASONS = (
    "DUPLICATE_EXACT",
    "DUPLICATE_CONFLICT",
    "INVALID_TIMESTAMP",
    "OUT_OF_PERIOD",
    "INVALID_TOKENS",
    "CACHED_EXCEEDS_INPUT",
    "INVALID_STATUS",
)
UNPRICED_REASONS = ("UNKNOWN_MODEL", "NO_PRICE_IN_EFFECT")
ATTRIBUTION_KINDS = ("USER", "PROJECT", "UNALLOCATED")


@dataclass
class ClassifiedRow:
    source_row_number: int
    raw: dict[str, str]
    event_id: str
    timestamp_raw: str
    user_email: str
    project_code: str
    model: str
    input_tokens_raw: str
    cached_input_tokens_raw: str
    output_tokens_raw: str
    status_raw: str
    disposition: str
    reason: str | None = None
    timestamp_utc: datetime | None = None
    utc_date: date | None = None
    input_tokens: int | None = None
    cached_input_tokens: int | None = None
    output_tokens: int | None = None
    status: str | None = None
    priced_model: str | None = None
    price_effective_from: date | None = None
    cost_usd: Decimal | None = None
    department_code: str | None = None
    attribution: str | None = None


@dataclass
class PriceRow:
    model: str
    effective_from: date
    input_usd_per_mtok: Decimal
    cached_input_usd_per_mtok: Decimal
    output_usd_per_mtok: Decimal
    source_order: int


@dataclass
class DepartmentRef:
    department_code: str
    department_name: str
    monthly_budget_usd: Decimal | None


@dataclass
class PipelineResult:
    billing_month: str
    rows_in_file: int
    classified: list[ClassifiedRow]
    departments: list[DepartmentRef]
    prices: list[PriceRow]
    aliases: dict[str, str]
    users: dict[str, dict[str, str]]
    history: dict[str, list[tuple[date, str, int]]]
    projects: dict[str, str]
    platform_fee_usd: Decimal
    days_in_month: int
    summary: dict[str, Any] = field(default_factory=dict)
    department_reports: list[dict[str, Any]] = field(default_factory=list)
    unallocated_report: dict[str, Any] = field(default_factory=dict)
    price_report: list[dict[str, Any]] = field(default_factory=list)
    import_counts: dict[str, Any] = field(default_factory=dict)
