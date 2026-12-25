# Tokenwise

Internal chargeback app for Kestrel Ridge Solutions. It imports the AI gateway log and reference files, applies the Tokenwise business rules, and shows department spend against budget.

## Working UI Walkthrough

![Tokenwise UI Walkthrough](docs/tokenwise-demo.gif)

[Full walkthrough video (WebM)](docs/tokenwise-walkthrough.webm)

### Screenshots

| Dashboard | Engineering drill-down | Data quality |
| --- | --- | --- |
| [![Dashboard](docs/01-dashboard.png)](docs/01-dashboard.png) | [![Engineering drill-down](docs/02-eng-drilldown.png)](docs/02-eng-drilldown.png) | [![Data quality](docs/03-data-quality.png)](docs/03-data-quality.png) |

- [Dashboard](docs/01-dashboard.png)
- [Engineering drill-down](docs/02-eng-drilldown.png)
- [Data quality](docs/03-data-quality.png)

## Folder Structure

```
Tokenwise/
├── .github/
│   └── workflows/
│       └── ci.yml
├── backend/
│   ├── alembic/
│   │   └── versions/
│   │       └── 001_initial.py
│   ├── app/
│   │   ├── api/
│   │   │   └── routes.py
│   │   ├── rules/
│   │   ├── services/
│   │   ├── cli.py
│   │   ├── config.py
│   │   ├── db.py
│   │   ├── main.py
│   │   └── models.py
│   ├── tests/
│   ├── Dockerfile
│   ├── entrypoint.sh
│   ├── requirements.txt
│   └── requirements-dev.txt
├── data/
│   ├── departments.csv
│   ├── model_aliases.csv
│   ├── price_sheet.csv
│   ├── projects.csv
│   ├── token_spend_data_pack.xlsx
│   ├── usage_events.csv
│   ├── user_department_history.csv
│   └── users.csv
├── docs/
│   ├── 01-dashboard.png
│   ├── 02-eng-drilldown.png
│   ├── 03-data-quality.png
│   ├── tokenwise-demo.gif
│   └── tokenwise-walkthrough.webm
├── frontend/
│   ├── src/
│   │   ├── pages/
│   │   ├── api.ts
│   │   ├── App.tsx
│   │   └── main.tsx
│   ├── Dockerfile
│   ├── package.json
│   └── vite.config.ts
├── results/
│   └── summary.json
├── .dockerignore
├── .env.example
├── .gitignore
├── AI_USAGE.md
├── docker-compose.yml
└── README.md
```

## Run it

From a clean clone, with Docker Compose v2:

```bash
docker compose up --build
```

Then open:

- Dashboard: http://localhost:8080
- API docs: http://localhost:8000/docs

On the Import page, upload the seven CSVs from `data/`, or click **Import supplied sample pack**. Re-importing the same month replaces that month’s results.

Configuration comes from environment variables. Defaults are in `.env.example`. Copy that file to `.env` if you want to override them. The Compose defaults are local demo credentials, not production secrets.

## Tests

Backend tests need PostgreSQL. With the Compose database running, or any Postgres 16 instance:

```bash
cd backend
python3 -m venv .venv
. .venv/bin/activate
pip install -r requirements-dev.txt
export DATABASE_URL=postgresql+psycopg://tokenwise:tokenwise@localhost:5432/tokenwise_test
createdb ...   # or: docker compose exec db createdb -U tokenwise tokenwise_test
pytest -q
```

Frontend production build:

```bash
cd frontend
npm ci
npm run build
```

CI runs the same backend tests and frontend build on every push (`.github/workflows/ci.yml`).

## Architecture

- `backend/app/rules/` holds BR-01 through BR-21 as a pure pipeline. Money uses `Decimal` only. `pipeline.py` orchestrates the stages: `reference.py` loads the reference files, `validation.py` covers BR-01 to BR-08, `pricing.py` covers BR-09 to BR-12, `attribution.py` covers BR-13 to BR-14, and `chargeback.py` covers BR-15 to BR-21. Shared dataclasses live in `types.py`.
- `POST /api/imports` parses the seven files, runs the pipeline, and replaces the billing month in PostgreSQL. Schema changes go through Alembic.
- Report endpoints rebuild the summary, department drill-down, exclusions and price periods from the stored rows with the same rule engine.
- `frontend/` is a React + TypeScript dashboard: chargeback table, department running total, data quality, price sheet, and CSV download.
- `results/summary.json` is the `GET /api/summary` payload after importing the supplied pack.

## Assumptions

Where the spec left a choice, this build uses the reading below.

1. **Duplicate comparison (BR-02).** “Every other column matches after trimming spaces” compares trimmed text only. Case differences such as `Success` vs `success` count as `DUPLICATE_CONFLICT`. The first row in file order always wins, even if that first row later fails another check.
2. **Blank event IDs.** After normalisation a blank `event_id` is still a key. A second blank ID is treated as a duplicate of the first.
3. **Timestamps (BR-04).** The accepted shape is `YYYY-MM-DDTHH:MM:SS`, optional fractional seconds of any length, optional `Z` or `±HH:MM`. A space instead of `T`, a missing offset colon, or an impossible calendar date is `INVALID_TIMESTAMP`. A timestamp with no offset is UTC.
4. **Tokens (BR-06).** Digits means ASCII `0-9` only. Leading zeros are allowed. Blank `cached_input_tokens` is 0.
5. **Status (BR-07).** Status is trimmed and compared case-insensitively. It is not otherwise rewritten.
6. **Reference files.** After BR-01 normalisation, the first row for a department, user, project, alias or price identity is kept. If two department-history or price rows share the same `effective_from`, the later file row wins.
7. **users.csv.** The user list is imported and stored. Attribution uses `user_department_history.csv` and `projects.csv` only, as BR-13 describes. A service account with no history falls through to the project.
8. **Unknown department (BR-14).** If the chosen history or project department is missing from `departments.csv`, the request is `UNALLOCATED` and the next attribution step is not tried.
9. **Zero budget.** A blank budget is `No budget`. A budget of `0.00` is treated the same way, because a percentage of zero is undefined.
10. **Price periods.** Each price row is listed with the dates it actually covered in the billing month, clipped to that month. A row that starts after the month, such as the 2026-12-01 orca-large price, is listed with blank applied dates and `$0.00` billed.
11. **cost_by_model_usd.** Keys are the canonical priced model names after alias resolution. `unpriced_by_model` keys are the normalised model text as written in the log.
12. **CSV export.** The download is the department chargeback table plus an `UNALLOCATED` line, so the ledger file matches the dashboard.
13. **Error rows.** Failed requests are not billed. They are listed on the data-quality page with reason `ERROR` so finance can see them, even though they are not in `excluded_rows`.
14. **Fee accrual.** `DAYS_IN_MONTH` is a setting (default 30) and is used for the even daily build-up of the platform fee, independent of calendar length.
15. **Rounding.** Individual request costs stay unrounded. Reported money is half-up to 2 decimal places; percentages are half-up to 1 decimal place. Breach dates compare the unrounded running charge with the budget.

## Regenerating `results/summary.json`

After the stack is up and the sample pack is imported:

```bash
curl -s http://localhost:8000/api/summary > results/summary.json
```
