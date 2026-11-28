# Project docs

| Doc | What it is |
|---|---|
| [PLAN.md](PLAN.md) | Current build plan for the app (database, API, UI) |
| [progress-log.md](progress-log.md) | What we did, when and why: newest at the bottom |
| [api-contract.md](api-contract.md) | The API the backend serves and the frontend calls |
| [adr/](adr/) | Architecture decision records: one decision per file |

## Decisions (ADRs)
| # | Decision |
|---|---|
| [0001](adr/0001-app-stack-fastapi-sqlite-react.md) | App stack: FastAPI + SQLite + React |
| [0002](adr/0002-seed-db-from-notebook-outputs.md) | Seed the database from notebook outputs |
| [0003](adr/0003-v0-reliability-rules.md) | Rule-based reliability and dedup (v0) |
| [0004](adr/0004-v0-surge-alerts.md) | Surge alerts from official data and news volume (v0) |
| [0005](adr/0005-light-civic-ui.md) | Light civic dashboard UI |
| [0006](adr/0006-honest-model-framing.md) | Present the risk model honestly |
| [0007](adr/0007-defer-nlp-kaggle.md) | Build the app first, NLP and Kaggle later |

New decision → copy the shape of an existing ADR, take the next number, and add a row here.
