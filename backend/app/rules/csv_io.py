"""CSV helpers that never crash on a messy row."""

from __future__ import annotations

import csv
import io
from pathlib import Path


def read_csv_bytes(payload: bytes) -> list[dict[str, str]]:
    text = payload.decode("utf-8-sig")
    reader = csv.DictReader(io.StringIO(text))
    rows: list[dict[str, str]] = []
    if reader.fieldnames is None:
        return rows
    for raw in reader:
        row = { (key or "").strip(): ("" if value is None else str(value)) for key, value in raw.items() }
        rows.append(row)
    return rows


def read_csv_path(path: str | Path) -> list[dict[str, str]]:
    return read_csv_bytes(Path(path).read_bytes())


REQUIRED_FILES = {
    "usage_events": "usage_events.csv",
    "price_sheet": "price_sheet.csv",
    "model_aliases": "model_aliases.csv",
    "users": "users.csv",
    "user_department_history": "user_department_history.csv",
    "departments": "departments.csv",
    "projects": "projects.csv",
}


def load_pack(directory: str | Path) -> dict[str, list[dict[str, str]]]:
    root = Path(directory)
    pack: dict[str, list[dict[str, str]]] = {}
    for key, filename in REQUIRED_FILES.items():
        pack[key] = read_csv_path(root / filename)
    return pack
