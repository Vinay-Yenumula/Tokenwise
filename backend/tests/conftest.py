"""API test fixtures. DATABASE_URL must point at PostgreSQL."""

from __future__ import annotations

import os
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import text

os.environ.setdefault(
    "DATABASE_URL",
    "postgresql+psycopg://tokenwise:tokenwise@localhost:5432/tokenwise_test",
)
os.environ.setdefault("BILLING_MONTH", "2026-11")
os.environ.setdefault("PLATFORM_FEE_USD", "1200.00")
os.environ.setdefault("DAYS_IN_MONTH", "30")
os.environ.setdefault("SAMPLE_DATA_DIR", str(Path(__file__).resolve().parents[2] / "data"))

from app.config import get_settings  # noqa: E402
from app.db import reset_engine  # noqa: E402
from app.main import app  # noqa: E402

get_settings.cache_clear()
reset_engine(os.environ["DATABASE_URL"])


def _alembic_upgrade() -> None:
    cfg = Config(str(Path(__file__).resolve().parents[1] / "alembic.ini"))
    cfg.set_main_option("sqlalchemy.url", os.environ["DATABASE_URL"])
    command.upgrade(cfg, "head")


@pytest.fixture(scope="session", autouse=True)
def migrated_db():
    _alembic_upgrade()
    yield


@pytest.fixture()
def client(migrated_db):
    from app.db import engine

    with engine.begin() as conn:
        conn.execute(
            text(
                "TRUNCATE import_source_files, usage_rows, model_aliases, price_sheet, projects, "
                "user_department_history, users, departments, billing_runs CASCADE"
            )
        )
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture()
def sample_files():
    data = Path(__file__).resolve().parents[2] / "data"
    names = {
        "usage_events": "usage_events.csv",
        "price_sheet": "price_sheet.csv",
        "model_aliases": "model_aliases.csv",
        "users": "users.csv",
        "user_department_history": "user_department_history.csv",
        "departments": "departments.csv",
        "projects": "projects.csv",
    }
    files = {}
    for key, filename in names.items():
        files[key] = (filename, (data / filename).read_bytes(), "text/csv")
    return files
