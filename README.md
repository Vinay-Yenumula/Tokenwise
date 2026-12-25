# Tokenwise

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

## Run it

From a clean clone, with Docker Compose v2:

```bash
docker compose up --build
```

Then open:

- Dashboard: http://localhost:8080
- API docs: http://localhost:8000/docs

On the Import page, upload all 7 CSVs from `data/` for a new billing month, or upload just the 1–2 files you want to change for an existing month. Omitted files keep their previously imported data. You can also click **Import supplied sample pack**. Re-importing replaces that month’s computed results.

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
- `POST /api/imports` accepts 1–7 CSVs, reuses any previously stored source files for that billing month, runs the pipeline, and replaces the month in PostgreSQL. Schema changes go through Alembic.
- Report endpoints rebuild the summary, department drill-down, exclusions and price periods from the stored rows with the same rule engine.
- `frontend/` is a React + TypeScript dashboard: chargeback table, department running total, data quality, price sheet, and CSV download.
- `results/summary.json` is the `GET /api/summary` payload after importing the supplied pack.

## Regenerating `results/summary.json`

After the stack is up and the sample pack is imported:

```bash
curl -s http://localhost:8000/api/summary > results/summary.json
```
