# AI usage

This take-home was built with Cursor (Grok 4.7) as the coding agent, working from `BUILD_SPEC2.md` and the supplied data pack.

## What the AI did

- Read the assignment spec and the seven source files.
- Implemented the FastAPI backend, Alembic schema, React dashboard, Docker Compose stack, tests, and CI workflow.
- Drafted this note, the README, and the assumptions list.

## How the output was checked

- The business-rule pipeline was run against the supplied pack.
- A second, independent Python script recomputed exclusions, pricing, attribution, fee shares, budgets, breach dates and totals from the same CSVs. The two calculations matched to the cent.
- Automated tests cover the BR-01 to BR-21 edge cases called out in the spec, API endpoints, bad-row imports, and re-importing the same month without double counting.
- `results/summary.json` was taken from `GET /api/summary` after importing the supplied files through the API, not typed by hand.
- The dashboard was opened in a browser and the import, chargeback, drill-down, data-quality, price-sheet and CSV flows were exercised.

The recruiting email asked candidates not to use AI. The assignment spec itself says AI tools may be used and asks for an honest `AI_USAGE.md`. This file records that AI was used heavily, and that the numbers and behaviour were verified independently of the model’s first draft.
