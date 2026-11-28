# Architecture

How data moves from news and official files to the screen. Items marked **planned** do not exist yet.
Decisions behind this: [adr/](adr/). API shapes: [api-contract.md](api-contract.md).

## Data flow

```
 OFFLINE BATCH (run by people, results saved as files)
 ------------------------------------------------------------------
  RSS feeds + GDELT                     NCRB / Telangana official files
        |                                         |
  backend/ingestion/*                  scripts/build_official_dataset.py
        v                                         v
  data/raw/raw_news.csv                 data/official/*.csv
        |                                         |
  extraction (batch: LLM labels         notebooks 01 / 02 / 03
  written by subagents - planned)       (notebooks/build_*_notebook.py)
        v                                         v
  data/processed/extracted/              reports/, spatiotemporal_outputs/,
  incidents.jsonl (planned)              crime_classification_outputs/
        |                                         |
  geocoding: backend/analytics/geocoding.py       |
  + data/reference/gazetteer.csv (planned)        |
        |                                         |
  dedupe + reliability:                           |
  backend/nlp/deduplication.py, reliability.py    |
        +-------------------+---------------------+
                            v
        python -m backend.database.seed   (drop + create, seconds)
                            v
                       data/app.db  (SQLite, git-ignored)

 RUNTIME (the running app)
 ------------------------------------------------------------------
  data/app.db --> backend/main.py + backend/api/* (FastAPI, /api/*)
                  also serves /static/* plot folders
                            |  JSON over HTTP
                            v
  frontend/src/api/client.js --> hooks/useApi.js --> pages/* + components/*
  (React 19, Vite dev server on :5173, API on :8000)

 LIVE LAYER (planned)
  scheduler (backend/ingestion/scheduler.py) -> new articles ->
  backend/nlp/extractor.py + classifier.py (rules + light trained classifier)
  -> same incidents tables.
```

## Offline batch vs runtime

| | Offline batch | Runtime |
|---|---|---|
| Who runs it | A person or an agent, by hand or by schedule | uvicorn and the browser |
| Needs network | Ingestion and GDELT, yes. Seed and notebooks, no | No. Reads only `data/app.db` and static plot folders |
| Output | Files under `data/` and the output folders | JSON responses |
| Can break the demo | Only if it changes files the seed reads | Yes, so keep routes simple and tested |

The seed is the only bridge. If a number is wrong on screen, trace it: UI -> route -> table -> seed step -> source file.

## Module boundaries

| Path | Does | Must not |
|---|---|---|
| `backend/ingestion/` | Fetch RSS and GDELT, filter, append to `data/raw/raw_news.csv` | Touch the database |
| `backend/nlp/` | Extract, classify, dedupe, score reliability | Do HTTP or database writes |
| `backend/analytics/` | Geocoding, trends, clustering, comparison, alerts (functions over data) | Import FastAPI |
| `backend/database/` | ORM models (`models.py`), response schemas (`schemas.py`), engine (`connection.py`), `seed.py`, `captions.py` | Hold business rules beyond loading |
| `backend/api/` | One router per area. Thin: query, shape, return | Compute metrics inline |
| `backend/constants.py` | Paths (`ROOT`) and shared constants | Import other backend modules |
| `frontend/src/api/client.js` | The only place that makes HTTP calls | |
| `frontend/src/hooks/` | `useApi`, `useFilters` | |
| `frontend/src/components/` | Shared UI pieces | Fetch data |
| `frontend/src/pages/` | One file per route. A folder with the page's name holds its parts | |

Routers registered in `backend/main.py`: overview, incidents, maps, trends, alerts, watch_zones, models_api, artifacts, docs_api.

## Table ownership

Table definitions are in `backend/database/models.py`. "Writer" is the only code that may insert rows.

| Table | Writer | Source |
|---|---|---|
| `meta` | `seed.py` | build timestamps |
| `incidents`, `incident_sources` | `seed.py` | news extraction output, after geocode, dedupe and reliability. Today: `spatiotemporal_outputs/crime_h3_indexed.csv` joined to `data/processed/cleaned/raw_news_clean.csv`. Target: `data/processed/extracted/incidents.jsonl` (planned) |
| `official_stats`, `unit_summary` | `seed.py` | cleaned files from `data/official/` |
| `h3_cells`, `cell_year` | `seed.py` | `spatiotemporal_outputs/` |
| `alerts` | `backend/analytics/alerts.py`, called by `seed.py` | `unit_summary` (official surge) and `incidents` (news spike) |
| `watch_zones` | `backend/api/watch_zones.py` | user input via the API. The only table written at runtime |
| `ml_models`, `ml_predictions`, `ml_features`, `ml_area_perf` | `seed.py` | `crime_classification_outputs/` |
| `artifacts` | `seed.py` | plot files and captions (`backend/database/captions.py`) |
| `official_reference` (planned) | not built | `data/reference/official_reference.csv`. `/api/official-reference` returns `[]` while the file is missing |

The seed drops and recreates everything, so `watch_zones` rows are lost on re-seed. This is known behaviour.

## Where files live

| Path | Contents | Edit by hand? |
|---|---|---|
| `data/raw/` | Ingested news (`raw_news.csv`) | No |
| `data/official/` | Official CSVs and raw downloads | No. Regenerate with `scripts/build_official_dataset.py` |
| `data/processed/` | Cleaned and extracted data | No. Produced by scripts |
| `data/annotated/` | Hand-labelled test set | Only by the labelling owner |
| `data/reference/` | Gazetteer, official reference (planned) | Yes, with a source column |
| `data/app.db` | SQLite database | Never. Rebuild with the seed |
| `reports/`, `spatiotemporal_outputs/`, `crime_classification_outputs/` | Notebook outputs | No. Regenerate the notebook |
| `notebooks/` | Notebooks and the `build_*_notebook.py` scripts that make them | Edit the builder, not the `.ipynb` |
| `docs/` | Plan, contract, ADRs, process docs | Yes |
| `tests/` | pytest | Yes |
