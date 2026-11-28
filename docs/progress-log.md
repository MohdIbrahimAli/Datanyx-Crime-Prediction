# Progress log

Newest entries at the bottom. Each entry: what was done, why, and what's next.

## Before 2026-11-29: research pipeline
| Step | Output |
|---|---|
| Official dataset from NCRB + GitHub (2001–2024) | `data/official/` |
| News ingestion: 7 RSS feeds + GDELT, filters, dedupe by URL, scheduler, tests | `backend/ingestion/`, `data/raw/raw_news.csv` (65 articles) |
| Cleaning + EDA (notebook 01) | `data/processed/cleaned/`, `reports/` |
| H3 spatial + temporal features, hotspots (notebook 02) | `spatiotemporal_outputs/` |
| Risk classification RF vs XGBoost (notebook 03) | `crime_classification_outputs/`: RF selected, at chance level |
| React + Vite skeleton | `frontend/` |

## 2026-11-29: app build kicked off (12 h left)
- Read problem statement 1702. The scored features are the news-to-map pipeline: extraction, dedup, reliability, map, official comparison, filters, watch zones, alerts. The risk model is only a supporting part.
- Decided: build the presentable app first, defer NLP and Kaggle (ADR 0007). Stack FastAPI + SQLite + React (ADR 0001), light civic UI (ADR 0005), v0 rule-based reliability (ADR 0003) and surge alerts (ADR 0004), honest model framing (ADR 0006).
- Checked the remote: `feature/news-ingestion` is up to date. `main` and `NAMIRAH` are older, with nothing unmerged. Created branch `feature/app-dashboard`.
- Installed fastapi, sqlalchemy, h3, rapidfuzz, pytest and httpx into `.venv`, plus react-router-dom and react-markdown.
- **Data catch:** `telangana_crime_summary_clean.csv` has a `Telangana (state total)` row each year. Summing all units doubles the statewide totals (NDPS 2024 is 2,183, not 4,366). Recorded as a data rule in `docs/api-contract.md`.
- Wrote ADRs 0001–0007 and `api-contract.md`.
- P1 started in parallel: one builder on the backend (models, seed, API, v0 rules, tests), one on the frontend shell (layout, shared components, Overview page).
- Frontend shell finished: `npm run build` and lint pass. 15 shared components are documented in `frontend/src/components/README.md`, the API client covers every route, and the Overview page is built. Added `remark-gfm`, because markdown tables in the ADRs need it. Helpers live in `src/utils/`, because the root `.gitignore` ignores any `lib/` folder.
- Backend finished: 13 tables + meta, a 4 s seed, every contract route, and 24 tests passing. Reliability: 10 confirmed, 47 likely, 8 unverified. Overview surge numbers are verified from the state-total row.
- Review fixes: tightened corroboration (ADR 0003 amendment) and alert severity (ADR 0004 amendment, 208 high → 68 high). The early-warning example holds: Cyberabad NDPS flagged in 2021.
- Master-plan session corrections accepted (this app = workstream A). The double count in `official_crime_stats_clean.csv` was verified: parent + sub-heads in 2001–2014, and CAW/CYBER repeating IPC/SLL from 2017. The contract now has rules for it, series-break markers (2014→2017, 2022→2024), `is_crime` exclusion, cited-vs-computed numbers via `/api/official-reference`, nullable extraction fields on incidents, and ingest freshness in `/api/health`. Builders were re-briefed. `docs/PLAN.md` is now owned by the master plan.
- P2 started while the backend is still being built: one builder on Live Map + Alerts, one on Trends + Model Lab + Methodology. Each owns only its own page files.
- All 6 pages built: Overview, Live Map, Trends, Alerts, Model Lab, Methodology. `npm run lint` clean, `npm run build` passes. Review fixes:
  - Map no longer draws over the sticky header (`BaseMap` isolate).
  - The Live Map category filter uses news categories.
  - The Alerts page defaults to "Current" (latest official year + live news alerts), so news alerts aren't hidden.
  - Cited strip labelled "Cited: Telangana Police half-yearly crime review, 28 Aug 2026"; blank values show "—". The unverified Cyberabad 266/508 counts are not used anywhere.
  - Pages lazy-load: main bundle 1,245 kB → 356 kB.
- Ownership: `backend/analytics/**` (G) and `backend/nlp/**` (E) moved to other workstreams. The v0 code there was handed over as-is, and the app workstream no longer edits it.
- Backend round 2 (incident extraction fields, `official_reference`, health freshness, provisional category trends, computed verdict) was interrupted by a usage limit and resumed.
- Backend round 2 done:
  - Provisional category totals now equal the official state-total row: 2001 = 59,977 (was 67,911) and 2014 = 106,830. 2017+ can't be reconciled, because no IPC total is published after 2014.
  - `/api/official-reference` serves 16 cited rows, with blank cells as null.
  - Health shows `last_ingested_at`; the model verdict is computed from DB metrics.
  - `/api/trends/surges` gets `min_base` (default 20), so tiny bases (2 → 276) don't top the list.
  - 33 tests pass.
- Browser walkthrough of all 6 pages with real data, at 1440 px and 375 px (no horizontal overflow). Fixes from it:
  - CARTO tiles needed an API key (watermark), so we switched to keyless Esri Light Gray Canvas.
  - Wheel-zoom is off by default, so page scrolling never zooms the map.
  - The Overview leads with the 4 problem-sheet figures and the rest sit behind "Show all"; percent-only rows show the % instead of "— → —".
  - The Alerts severity copy now matches the ADR 0004 amendment.
  - The Vite DevTools overlay ("Unauthorized" toast) is now opt-in via `VITE_DEVTOOLS=1`.
- `scripts/check.ps1`: pytest, lint, build and attribution scan pass. Ruff was skipped (not installed). The first build attempt collided with a concurrent Vite build from another process; the rerun passed.
- Next for A: A-4 (re-seed when H-3 corrected outputs and C-3 extracted incidents land). The seed already switches automatically when `counts_toward_total` or `incidents.jsonl` appear.
- Port note: during the build, builders ran throwaway mock APIs from their own scratchpad (`mock.mjs` on port 8000) to test the UI before the backend existed. Those mocks served fake data, such as "Mahbubnagar Commissionerate" and hex cells named "cell0". None of their data reached the repo. They are gone now: port 8000 serves the real API (`uvicorn backend.main:app`, started from `.claude/launch.json` "api"). If port 8000 ever returns names like those, it's a stale mock. Stop it and start the real API.

## 2026-11-29: frontend design resource research
- Added `docs/frontend-design-research.md`: component libraries, motion engines, visual assets, inspiration sites, prompt-based tools, design skills, stack-specific recommendations and reusable prompts.
- Reviewed primary product/docs sources and current frontend configuration. The document contains 64 distinct external links; inaccessible catalogs are explicitly marked. No libraries or skills were installed and no frontend code was changed.
- Verification: local-link check found 0 missing targets; 10 Markdown code fences are balanced; `git diff --check` passed. `scripts/check.ps1` completed with 33 tests passing, frontend lint/build and attribution scan passing; Ruff skipped because it is not installed. Checks reflect the shared checkout at execution time.
- Next: select a visual direction and implement a Live Map/incident-detail prototype within workstream A. The recommended starting combination is existing React/Tailwind, selected shadcn/ui primitives, Motion and the existing map/chart libraries.

## 2026-11-29: extraction handed to a portable agent (lead)
- C-1/C-2 done by the extraction orchestrator session (a00fcdc, 3e5b46d). The lead re-ran `scripts/validate_extraction.py validate` on batches 001–003: 65 accepted, 0 rejected.
- Result: 51 crime incidents in Telangana and 14 not-crime. The 14 are court scheduling, speeches, road accidents, statistics roundups, a food-safety raid, a suicide-bid rescue, an Andhra Pradesh crash and a 1994 Bihar case. That matches every false positive the audit listed.
- Lead spot-check of 10 random crime records against their titles: category, locality and summary are plausible for all 10. Dhoolpet appears twice (the same raid), which is a dedupe case for E-1.
- Limits: the extractor saw title + summary only, so 32/51 records have a locality and 6/51 have an incident date. Re-extraction after full text lands is task C-2b.
- Extraction now runs from `agents/news-extractor/AGENT.md`, which any tool or device can follow. In Claude Code it is also the `news-extractor` subagent.
- A-4 (part 1): reseeded with `data/processed/extracted/incidents.jsonl` (65 records from workstream C).
  - Extraction records carry only `article_id` + extracted fields, so the seed now overlays them onto the article rows by `article_id`, following the mapping table in `docs/extraction-schema.md` (`is_crime = is_crime_incident AND in_telangana`, `evidence_quote = evidence.crime`, …). Backfilled articles missing from the cleaned file are built from `data/raw/raw_news.csv`; records with no article metadata are dropped and counted.
  - Result: 65 articles, **51 crime / 14 not-crime**. All 65 are `llm`, and all 51 crime records have an evidence quote. 44 of the 51 are on the map. The 7 others: 2 say "Dhoolpet" (a Hyderabad locality the gazetteer will resolve) and 5 name no place. Free-text places ("Kumram Bheem Asifabad district", "Cyberabad Police") map to parent districts via `resolve_parent`; the rest keep keyword locations until workstream D's geocoder lands.
  - Not-crime rows are excluded everywhere: API total 51, KPIs 51, hex and district sums 44, and news alerts count crime only (Hyderabad 23 → 21). Reliability on the 51: 16 confirmed, 27 likely, 8 unverified. The Live Map default (confirmed + likely) shows 43.
  - The uncommitted, in-progress cleaned official CSV already has `counts_toward_total`, so the seed switched to it (`meta.official_basis`). Category sums still equal the published totals: 2001 = 59,977, 2014 = 106,830.
  - API tests now derive expected counts from the DB instead of hardcoding 65/53. `pytest`: 90 passed across all workstreams.
- A-4 (part 2): the seed now uses workstream D's gazetteer resolver (`backend/analytics/geocoding.resolve_many`) on the extracted locality, district/city and police-unit guess, before falling back to district matching. 46 of 51 crime incidents are now placed (was 44): 15 at locality level (e.g. Dhoolpet at its own coordinates), 2 at unit level, 29 at district level. 5 name no place. 20+ incidents carry a police unit from the gazetteer. Because the v0 reliability rule rewards a specific place, labels moved to 16 confirmed / 29 likely / 6 unverified. Hexes in the new locality cells are named by their most-reported locality. `pytest`: 90 passed.
- Live Map no longer draws approximate locations as exact pins. Only `geo_precision = locality` gets a dot. District- and unit-level reports (the gazetteer's unit coordinates are district centroids) are grouped into one dashed ring per area with a count; clicking a ring filters the list to that district. Placed split of the 51 crime incidents: 15 locality, 2 unit, 29 district, 5 none.
- `/api/health` now returns `official_basis` (`counts_toward_total` or `provisional`), shown as a note under the Methodology data-sources table. `pytest`: 91 passed.
- Correction to the entry above: the final run at commit 4fc8ac4 was **103 passed, 1 failed**, not "91 passed" (other workstreams had added tests in between). The failure is `tests/test_geocoding.py::test_centroid_fallback_rows_are_never_locality` (gazetteer row "Kothapet" returns `locality`, test expects `district`). That's workstream D's in-progress gazetteer, not app code; all app tests pass.
- Seed now carries `official_action`, `rumour_markers`, `in_telangana` and `district_or_city` into the frame the v1 scorer and dedup read (ADR 0008). Reseeded: 51 crime incidents, 16 confirmed, 28 likely, 7 unverified. Clusters: 31 single-source, 4 of size 2, 12 of size 3, 4 of size 4. The incident card shows "Reported by N outlets" next to the reliability badge (checked in the browser). `pytest`: 103 passed, 1 failed (`test_geocoding.py::test_centroid_fallback_rows_are_never_locality`, workstream D).
