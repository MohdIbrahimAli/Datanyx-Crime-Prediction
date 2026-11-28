# ADR 0002: Seed the database from notebook outputs

- **Status:** Accepted
- **Date:** 2026-11-29

## Context
Notebooks 01–03 already produced cleaned data, H3 features, model metrics and plots as files. Re-computing any of that inside the app would cost time and risk different numbers from the notebooks.

## Decision
- `backend/database/seed.py` reads the existing outputs and loads them into SQLite. It rebuilds `data/app.db` from scratch every run (drop + create) and finishes in seconds.
- `data/app.db` is git-ignored. It is regenerated, never edited by hand.
- Plots are not copied into the database. FastAPI serves the existing PNG folders under `/static/`, and the `artifacts` table stores their paths and captions.
- The v0 reliability, dedup and alert rules (ADR 0003, 0004) run inside the seed step.

## Consequences
- The app always shows exactly the numbers in the notebooks and reports.
- When the NLP pipeline lands, it writes to the same `incidents` and `incident_sources` tables. The screens don't change.
