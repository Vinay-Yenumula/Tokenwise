"""Clean and validate usage rows: BR-01 through BR-08."""

from __future__ import annotations

from app.rules.normalize import USAGE_COLUMNS, lower_text, trim_row, upper_code
from app.rules.timestamps import in_billing_period, parse_timestamp
from app.rules.types import ClassifiedRow


def ascii_digits(value: str) -> bool:
    return value != "" and all(ch in "0123456789" for ch in value)


def classify_usage_rows(
    usage_rows: list[dict[str, str]],
    billing_month: str,
) -> list[ClassifiedRow]:
    """BR-01 through BR-08. Duplicates are decided first, in file order."""
    classified: list[ClassifiedRow] = []
    first_trimmed: dict[str, dict[str, str]] = {}

    for index, raw_row in enumerate(usage_rows, start=1):
        trimmed = trim_row(raw_row, USAGE_COLUMNS)
        event_id = upper_code(trimmed["event_id"])
        user_email = lower_text(trimmed["user_email"])
        project_code = upper_code(trimmed["project_code"])
        model = lower_text(trimmed["model"])
        status_norm = lower_text(trimmed["status"])

        row = ClassifiedRow(
            source_row_number=index,
            raw={key: "" if raw_row.get(key) is None else str(raw_row.get(key)) for key in USAGE_COLUMNS},
            event_id=event_id,
            timestamp_raw=trimmed["timestamp"],
            user_email=user_email,
            project_code=project_code,
            model=model,
            input_tokens_raw=trimmed["input_tokens"],
            cached_input_tokens_raw=trimmed["cached_input_tokens"],
            output_tokens_raw=trimmed["output_tokens"],
            status_raw=trimmed["status"],
            disposition="PENDING",
        )

        # BR-02: duplicate check comes first. Blank event ids still participate.
        if event_id in first_trimmed:
            first = first_trimmed[event_id]
            others_match = all(trimmed[col] == first[col] for col in USAGE_COLUMNS if col != "event_id")
            row.disposition = "EXCLUDED"
            row.reason = "DUPLICATE_EXACT" if others_match else "DUPLICATE_CONFLICT"
            classified.append(row)
            continue

        first_trimmed[event_id] = trimmed

        # BR-03 order.
        ts = parse_timestamp(trimmed["timestamp"])
        if ts is None:
            row.disposition = "EXCLUDED"
            row.reason = "INVALID_TIMESTAMP"
            classified.append(row)
            continue
        row.timestamp_utc = ts
        row.utc_date = ts.date()

        if not in_billing_period(ts, billing_month):
            row.disposition = "EXCLUDED"
            row.reason = "OUT_OF_PERIOD"
            classified.append(row)
            continue

        input_raw = trimmed["input_tokens"]
        output_raw = trimmed["output_tokens"]
        cached_raw = trimmed["cached_input_tokens"]
        if not ascii_digits(input_raw) or not ascii_digits(output_raw):
            row.disposition = "EXCLUDED"
            row.reason = "INVALID_TOKENS"
            classified.append(row)
            continue
        if cached_raw != "" and not ascii_digits(cached_raw):
            row.disposition = "EXCLUDED"
            row.reason = "INVALID_TOKENS"
            classified.append(row)
            continue

        input_tokens = int(input_raw)
        output_tokens = int(output_raw)
        cached_tokens = 0 if cached_raw == "" else int(cached_raw)
        row.input_tokens = input_tokens
        row.output_tokens = output_tokens
        row.cached_input_tokens = cached_tokens

        if cached_tokens > input_tokens:
            row.disposition = "EXCLUDED"
            row.reason = "CACHED_EXCEEDS_INPUT"
            classified.append(row)
            continue

        if status_norm not in ("success", "error"):
            row.disposition = "EXCLUDED"
            row.reason = "INVALID_STATUS"
            classified.append(row)
            continue
        row.status = status_norm

        if status_norm == "error":
            # BR-08: counted, not billed, not priced, not attributed.
            row.disposition = "ERROR"
            row.reason = "ERROR"
            classified.append(row)
            continue

        row.disposition = "VALID_SUCCESS"
        classified.append(row)

    return classified
