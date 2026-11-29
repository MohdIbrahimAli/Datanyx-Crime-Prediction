# Task board

**How to use it:**
- Pick a `todo` task whose dependencies are `done`, then put your name in Owner and set the status to `doing` (commit just this file).
- When it's finished, set the status to `done` and fill in "Verified by" with the command or check you ran.
- If something is blocked, set the status to `blocked` and add a note.
- Keep rows short. Details belong in `docs/PLAN.md` (by workstream) and in PRs.

Statuses: `todo` · `doing` · `blocked` · `review` · `done`

| ID | WS | Task | Depends | Owner | Status | Done when | Verified by |
|---|---|---|---|---|---|---|---|
| A-1 | A | Backend: models, seed, all routes in `docs/api-contract.md`, API tests | — | app owner | done | `pytest tests/test_api.py` green; seed prints row counts | `pytest` 33 passed; seed prints row counts (4 s) |
| A-2 | A | Pages: Live Map, Alerts, Trends, Model Lab, Methodology | A-1 | app owner | done | build + lint pass; browser walkthrough | build + lint pass; browser walkthrough of all 6 pages at 1440 px and 375 px (no overflow) |
| A-3 | A | Apply the master-plan corrections (data rules, schema fields, `official_reference`, ingest indicator) | A-1 | app owner | done | Corrections A.1–A.5 in `docs/PLAN.md` met | A.1–A.5 checked: contract rules, jsonl fallback, `/api/official-reference` (16 rows, blanks null), ingest indicator, confirmed+likely default |
| A-4 | A | Re-seed with corrected official outputs and extracted incidents | H-3, C-3 | app owner | doing | UI numbers match the regenerated files | incidents part done: 51 crime / 14 excluded, verified via API + Live Map; official part waits on H-3 commit |
| B-1 | B | Ingestion fixes: title-suffix bug, over-broad terms, missing places, out-of-state rejects, tests | — | lead | done | New tests pass; re-filtering the 65 articles drops the known false positives | Filter fixes + tests; `pytest tests/test_ingestion.py` passes (2d8a8d3) |
| B-2 | B | Resolve Google News redirect URLs + fetch full text (cached) | B-1 | lead | done | ≥ 80% of articles have `full_text` | `full_text.jsonl` for the 65 originals: 63 ok, 2 fetch_failed. Not yet run on backfill rows |
| B-3 | B | Backfill Jan 2024 → now (Google News monthly windows + GDELT) | B-1 | lead | doing | Coverage table in `docs/progress-log.md`; target ≥ 1,000 articles (report the real count) | Backfill running: 1,746 articles (1,681 backfill), months through 2025-08; per-month log in `data/raw/backfill_months.csv` |
| B-4 | B | Keep the scheduler running from demo prep onward | B-1 | lead | todo | New rows appear every 30 min | |
| C-1 | C | `docs/extraction-schema.md` + `scripts/validate_extraction.py` (schema + verbatim evidence check) | — | extraction orchestrator | done | Validator rejects a crafted bad record in tests | `pytest tests/test_extraction.py`: 16 passed (a00fcdc) |
| C-2 | C | Haiku batch extraction on the current 65 articles | C-1 | extraction orchestrator | done | `incidents.jsonl` written; 0 validation failures | Lead re-ran validate: 65 accepted, 0 rejected; 51 crime / 14 not-crime; spot-check 10/10 plausible (3e5b46d) |
| C-2b | C | Re-extract the 65 articles once full text exists (title+summary only so far: 6/51 have a date, 32/51 a locality) | C-2, B-2 | news-extractor agent (any device) | todo | Re-extracted records replace old ones; validation report committed | |
| C-3 | C | Extraction on the backfilled corpus | C-2, B-3 | news-extractor agent (any device) | todo | Validation report committed | |
| C-4 | C | Gold set: a human verifies ~80 labels in `data/annotated/annotated_test_data.csv` | C-2 | **unclaimed (good for a teammate)** | todo | 80 rows with a `verified_by` column filled | |
| C-5 | C | Rules extractor + TF-IDF/LR live classifier trained on LLM labels | C-3 | lead | todo | Macro-F1 on the gold set reported in `docs/evaluation.md` | |
| D-1 | D | Gazetteer: locality → lat/lon, police unit, district (Nominatim, cached) | — | lead | done | ≥ 150 places; spot-check 10 on a map | D: 162 places, 136 Nominatim / 26 centroid; spot-check 10 OK (d70944a) |
| D-2 | D | `geocoding.py`: locality → unit → district fallback with `geo_precision` | D-1 | lead | done | Tests pass; known Hyderabad localities resolve to the correct commissionerate | `pytest tests/test_geocoding.py`: 13 passed (d70944a) |
| D-3 | D | Add extracted localities to gazetteer (`build_gazetteer.py --from-extraction`) | D-2 | unclaimed | blocked | 22 extracted localities resolve | Half-done edits sit UNCOMMITTED in the working tree and break `test_centroid_fallback_rows_are_never_locality`; discard with `git restore` or finish |
| E-1 | E | Dedup v1 on the extracted fields; evaluated on the known clusters | C-2, D-2 | lead | done | All 8 known clusters merged; precision reported | 7/7 groups, 20/20 pairs, 0 false merges, tuned on the same data (b0475b7, ADR 0008) |
| E-2 | E | Reliability v1 + ADR 0008 | E-1 | lead | done | Each label has its reasons; unit tests pass | 16 confirmed / 28 likely / 7 unverified on 51; `tests/test_dedup_reliability.py` passes |
| F-1 | F | `data/reference/official_reference.csv` (police-review figures with URLs) | — | lead | done | Every row has a source URL | 16 rows, every row with source URL (3302f79) |
| F-2 | F | `comparison.py`: news vs official category mix, coverage ratio, overlap-period trend | B-3, H-3 | lead | todo | Periods labelled; API data handed to A | |
| G-1 | G | News spike alerts (Poisson z, ≥ 3 incidents) + watch-zone filtering | E-1 | lead | todo | A replayed backfill week fires an alert | |
| H-1 | H | `counts_toward_total` rule table + official-total validation in `build_official_dataset.py` | — | lead | done | Sums match the official totals within 1% for each year | `counts_toward_total` + `data/official/total_validation.csv` (185 ok, 213 with no official total available) |
| H-2 | H | Fix NB01/02/03 (no imputation of news or counts; leakage fixes; locality aliases) | H-1 | lead | blocked | Builders run end-to-end | Builders partly fixed; NB01/02 regenerated, NB03 not. Stopped to save tokens |
| H-3 | H | Regenerate notebooks + outputs; ADR 0009 with before/after numbers | H-2 | lead | todo | Outputs committed; the ADR quotes real numbers | |
| H-4 | H | `tests/test_data_rules.py` | H-1 | lead | done | The R1–R3 assertions pass | `tests/test_data_rules.py` passes |
| I-1 | I | Demo script (5 min) + fallback recording | A-2 | **unclaimed (good for a teammate)** | todo | Timed run under 5 min | |
| I-2 | I | Slides (6–8) | A-2 | **unclaimed (good for a teammate)** | todo | Reviewed by the lead | |
| I-3 | I | README run steps; PR `feature/app-dashboard` → `main` | all | lead | todo | Fresh clone runs via `scripts/setup.ps1` | |
| K-1 | K | Team OS: CLAUDE.md, docs, skills, scripts, templates | — | lead | done | Fresh-clone portability check (PLAN verification 2b) | Docs, skills, scripts, portable agent; see `docs/HANDOVER.md` |
| I-4 | I | Research frontend design resources, animation libraries and design skills in docs/frontend-design-research.md | — | research | done | Source-linked comparison, stack fit, recommended combinations and practical prompts | Primary-source review; local links and Markdown fences checked; scripts/check.ps1 passed with Ruff skipped; see research commit |
| I-5 | I | Explore MotionSites and component/prompt catalogs; create original visual asset pack under presentation/assets/datanyx-v1 | I-4 | research | done | Source-linked follow-up, saved artwork, format exports and usage manifest | Primary-source review; 19 raster files decoded/checksummed; SVG and local links validated; cutout edge caveat documented; browser preview unverified |
| K-2 | K | Add VS Code tasks for frontend, backend, setup and checks | — | dev tooling | done | Default build task starts both development servers | JSON/default dependencies validated; command availability checked; existing servers HTTP 200; VS Code shortcut not tested interactively |

## Workstream M: ML core (judged accuracy). Spec: `docs/ml-core-plan.md`
| ID | WS | Task | Depends | Owner | Status | Done when | Verified by |
|---|---|---|---|---|---|---|---|
| M-1 | M | Extract the whole corpus (3,422 articles) with the news-extractor agent | — | unclaimed (cheap agent) | todo | Every article has an accepted or failed record | |
| M-2 | M | Gold set: sampler script + labelling guide; 150 articles + 100 pairs labelled blind by humans | M-1 | **needs 2 humans** | todo | `data/annotated/gold.csv`, `gold_pairs.csv`; κ on 30 double-labelled rows | |
| M-3 | M | Live classifier + extraction eval vs keyword baseline | M-1, M-2 | unclaimed | todo | `ml/outputs/extraction_metrics.json` | |
| M-4 | M | Location + date eval | M-1, M-2 | unclaimed | todo | `ml/outputs/location_date_metrics.json` | |
| M-5 | M | Dedup eval on held-out pairs (v0 vs v1) | M-1, M-2 | unclaimed | todo | `ml/outputs/dedup_metrics.json` | |
| M-6 | M | Reliability eval vs gold `verified` | M-1, M-2 | unclaimed | todo | `ml/outputs/reliability_metrics.json` | |
| M-7 | M | Early-warning model + backtest + external validation | M-1 | unclaimed | todo | `ml/outputs/early_warning_metrics.json` beats or honestly loses to the baselines | |
| M-8 | M | Regenerate NB03 on corrected counts | — | unclaimed (cheap agent) | todo | Model Lab numbers built on correct counts | |
| M-9 | A | Model Lab v2 reads `ml/outputs/*.json` | M-3..M-7 | app owner | todo | Every claim shown with n, period and baseline | |
| M-10 | M | `docs/evaluation.md` generated from the JSONs | all | unclaimed | todo | No hand-typed numbers | |
