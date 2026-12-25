"""BR-01 value normalisation."""

from __future__ import annotations


def trim(value: str | None) -> str:
    if value is None:
        return ""
    return str(value).strip()


def upper_code(value: str | None) -> str:
    return trim(value).upper()


def lower_text(value: str | None) -> str:
    return trim(value).lower()


USAGE_COLUMNS = (
    "event_id",
    "timestamp",
    "user_email",
    "project_code",
    "model",
    "input_tokens",
    "cached_input_tokens",
    "output_tokens",
    "status",
)


def trim_row(row: dict[str, str | None], columns: tuple[str, ...] | None = None) -> dict[str, str]:
    keys = columns if columns is not None else tuple(row.keys())
    return {key: trim(row.get(key)) for key in keys}
