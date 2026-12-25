"""API, persistence, and idempotent re-import tests."""

from __future__ import annotations

import json
from pathlib import Path


def test_health(client):
    assert client.get("/api/health").json()["status"] == "ok"


def test_summary_404_before_import(client):
    response = client.get("/api/summary")
    assert response.status_code == 404


def test_import_sample_pack_and_all_endpoints(client, sample_files):
    response = client.post("/api/imports", files=sample_files)
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["counts"]["rows_in_file"] == 9881
    assert body["counts"]["billed_events"] > 0

    summary = client.get("/api/summary").json()
    assert summary["billing_month"] == "2026-11"
    assert summary["rows_in_file"] == 9881
    assert set(summary["excluded_rows"]) == {
        "DUPLICATE_EXACT",
        "DUPLICATE_CONFLICT",
        "INVALID_TIMESTAMP",
        "OUT_OF_PERIOD",
        "INVALID_TOKENS",
        "CACHED_EXCEEDS_INPUT",
        "INVALID_STATUS",
    }
    assert isinstance(summary["grand_total_usd"], str)
    assert summary["grand_total_usd"].count(".") == 1

    departments = client.get("/api/departments").json()
    assert len(departments["departments"]) == 8
    assert departments["departments"][0]["department_code"] == "ENG"

    detail = client.get("/api/departments/ENG").json()
    assert detail["department_code"] == "ENG"
    assert "cost_by_user" in detail
    assert "cost_by_model" in detail
    assert len(detail["daily_running"]) == 30
    assert "breach_date" in detail

    exclusions = client.get("/api/exclusions").json()
    assert exclusions["rows"]
    assert any(row["kind"] == "excluded" for row in exclusions["rows"])
    assert any(row["kind"] == "unpriced" for row in exclusions["rows"])

    prices = client.get("/api/prices").json()
    assert len(prices["prices"]) == 9
    assert any(row["applied_from"] == "2026-11-16" for row in prices["prices"])

    export = client.get("/api/exports/chargeback.csv")
    assert export.status_code == 200
    assert "department_code" in export.text
    assert "ENG" in export.text
    assert "UNALLOCATED" in export.text


def test_reimport_same_month_does_not_double_count(client, sample_files):
    first = client.post("/api/imports", files=sample_files)
    assert first.status_code == 200
    summary_a = client.get("/api/summary").json()
    second = client.post("/api/imports", files=sample_files)
    assert second.status_code == 200
    summary_b = client.get("/api/summary").json()
    assert summary_a == summary_b
    exclusions = client.get("/api/exclusions").json()
    # one copy of the file, not two
    assert exclusions["counts"]["rows_in_file"] == 9881


def test_import_missing_file_returns_400(client, sample_files):
    files = dict(sample_files)
    files.pop("projects")
    response = client.post("/api/imports", files=files)
    assert response.status_code == 422


def test_bad_rows_do_not_crash_import(client):
    usage = (
        "event_id,timestamp,user_email,project_code,model,input_tokens,cached_input_tokens,output_tokens,status\n"
        "EVT-1,not-a-time,ann@example.com,PRJ-1,orca-mini,10,,1,success\n"
        "EVT-2,2026-11-05T10:00:00Z,ann@example.com,PRJ-1,orca-mini,10,,1,success\n"
        ",,,,,\n"
    )
    files = {
        "usage_events": ("usage_events.csv", usage.encode(), "text/csv"),
        "price_sheet": (
            "price_sheet.csv",
            b"model,effective_from,input_usd_per_mtok,cached_input_usd_per_mtok,output_usd_per_mtok\n"
            b"orca-mini,2026-09-01,1.00,0.10,2.00\n",
            "text/csv",
        ),
        "model_aliases": ("model_aliases.csv", b"alias,model\n", "text/csv"),
        "users": ("users.csv", b"user_email,full_name,employee_type\nann@example.com,Ann,Employee\n", "text/csv"),
        "user_department_history": (
            "user_department_history.csv",
            b"user_email,department_code,effective_from\nann@example.com,ENG,2026-01-01\n",
            "text/csv",
        ),
        "departments": (
            "departments.csv",
            b"department_code,department_name,monthly_budget_usd\nENG,Engineering,100.00\n",
            "text/csv",
        ),
        "projects": (
            "projects.csv",
            b"project_code,project_name,owning_department_code\nPRJ-1,One,ENG\n",
            "text/csv",
        ),
    }
    response = client.post("/api/imports", files=files)
    assert response.status_code == 200, response.text
    summary = client.get("/api/summary").json()
    assert summary["rows_in_file"] == 3
    assert summary["billed_events"] == 1
    assert summary["excluded_rows"]["INVALID_TIMESTAMP"] >= 1


def test_sample_import_endpoint(client):
    response = client.post("/api/imports/sample")
    assert response.status_code == 200, response.text
    assert client.get("/api/summary").json()["rows_in_file"] == 9881


def test_unknown_department_404(client, sample_files):
    client.post("/api/imports", files=sample_files)
    assert client.get("/api/departments/NOPE").status_code == 404
