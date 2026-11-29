# Ownership

Each workstream owns its paths. Edit only paths your workstream owns. To change someone else's path, ask its owner (open a task in `docs/tasks.md` or message them). Put your name or GitHub handle in the Owner column when you take a workstream, and mirror it in `.github/CODEOWNERS`.

| WS | Name | Owner | Paths owned |
|---|---|---|---|
| A | App: DB, API, UI | app owner (lead's app session) | `backend/main.py`, `backend/api/**`, `backend/database/**`, `backend/constants.py`, `frontend/**`, `.claude/launch.json`, `docs/api-contract.md`, `docs/adr/0001-0007`, `tests/test_api.py` |
| B | News ingestion + backfill | lead | `backend/ingestion/**`, `tests/test_ingestion.py`, `data/raw/**`, `scripts/backfill_news.py` |
| C | Extraction (LLM batch + live rules) | news-extractor agent, any device (`agents/news-extractor/AGENT.md`); C-5 live classifier: lead | `backend/nlp/extractor.py`, `backend/nlp/classifier.py`, `data/processed/extracted/**`, `docs/extraction-schema.md`, `scripts/validate_extraction.py`, `tests/test_extraction.py` |
| D | Geocoding | lead | `backend/analytics/geocoding.py`, `data/reference/gazetteer.csv`, `tests/test_geocoding.py` |
| E | Dedup, reliability v1, live classifier | lead (takes over from A's v0) | `backend/nlp/deduplication.py`, `backend/nlp/reliability.py`, `scripts/train_live_classifier.py`, `models/live_classifier.*` |
| F | Official reference + comparison | lead | `data/reference/official_reference.csv`, `backend/analytics/comparison.py` |
| G | Alerts | lead | `backend/analytics/alerts.py`, `backend/analytics/trends.py`, `tests/test_alerts.py` |
| H | Official data correctness + notebooks | lead | `scripts/build_official_dataset.py`, `notebooks/**`, `data/official/**`, `data/processed/cleaned/**`, `reports/**`, `spatiotemporal_outputs/**`, `crime_classification_outputs/**`, `tests/test_data_rules.py` |
| I | Demo, slides, README | lead | `README.md`, `docs/demo-script.md`, `docs/evaluation.md`, `presentation/**` |
| M | ML core: models + accuracy | unclaimed | `ml/**`, `data/annotated/**`, `docs/ml-core-plan.md`, `docs/evaluation.md`, `docs/gold-labelling-guide.md`, `tests/test_ml_*.py` |
| K | Team process | lead | `CLAUDE.md`, `AGENTS.md`, `CONTRIBUTING.md`, `docs/PLAN.md`, `docs/architecture.md`, `docs/conventions.md`, `docs/workflow.md`, `docs/data-rules.md`, `docs/ownership.md`, `docs/README.md`, `.claude/skills/**`, `.claude/agents/**`, `agents/**`, `.claude/settings.json`, `.github/**`, `scripts/*.ps1`, `.env.example` |

Shared files that anyone may append to, without rewriting others' lines:
- `docs/tasks.md`: claim tasks and update their status
- `docs/progress-log.md`: append entries only
- `docs/adr/`: add new ADRs with the next free number; never edit an accepted ADR, supersede it instead

`data/annotated/**` (the human-verified gold set) is owned by whoever claims task C-4. Never overwrite another person's labels.
