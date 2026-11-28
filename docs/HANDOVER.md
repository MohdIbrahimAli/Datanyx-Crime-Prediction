# Handover: resume from here (2026-11-29)

For anyone (person or AI, any account or device) picking this up. It needs no chat history. Read `CLAUDE.md` first, then this file, then `docs/tasks.md`.

## 1. State in one picture
```
News sites ─▶ Collect ─▶ Extract ─▶ Geocode ─▶ Dedupe+Reliability ─▶ SQLite ─▶ API ─▶ React UI
               ✅/🟡       ✅ 65       ✅           ✅ v1                ✅        ✅      ✅ 6 pages
            backfill    (backfill   15 exact     7/7 dup groups
            running     not yet     29 district  16/28/7 labels
            ~1.7k       extracted)
```
- **Branch:** `main` has everything, merged from `feature/app-dashboard` on 2026-11-29. Continue on `feature/app-dashboard`, or on a new `ws-<letter>/<slug>` branch off `main` (`docs/workflow.md`).
- **Tests:** `scripts/check.ps1`. At handover, 1 known failure in the working tree only (see 4a). The committed code passes.

## 2. Run it
```powershell
scripts/setup.ps1                                   # first time: venv + pip + npm
.venv\Scripts\python -m backend.database.seed       # rebuild data/app.db (offline, ~7 s)
scripts/dev.ps1                                     # API :8000, web :5173
scripts/check.ps1                                   # tests + lint + build + attribution scan
```

## 3. What exists and why (priority for the demo)
| Priority | Piece | Where | Status |
|---|---|---|---|
| 1 | Web app: Overview, Live Map, Trends, Alerts, Model Lab, Methodology | `frontend/src`, `backend/api`, `backend/database` | Done; checked in the browser at 1440 and 375 px |
| 1 | Extraction (crime?, type, place, date, summary, verbatim evidence) | `agents/news-extractor/AGENT.md`, `data/processed/extracted/incidents.jsonl` | 65/65 done: 51 crime, 14 excluded |
| 1 | Reliability (confirmed / likely / unverified, with reasons) | `backend/nlp/reliability.py`, ADR 0008 | v1: 16 / 28 / 7 |
| 1 | Dedupe (several outlets become one incident) | `backend/nlp/deduplication.py`, `docs/evaluation-dedup.md` | 7/7 groups, 0 false merges (tuned on the same data) |
| 1 | Map placement (exact dot vs district ring) | `backend/analytics/geocoding.py`, `data/reference/gazetteer.csv` | 15 locality, 2 unit, 29 district, 5 none |
| 2 | Official NCRB comparison + cited police review | `data/official`, `data/reference/official_reference.csv`, `docs/data-rules.md` | Done; double counting fixed via `counts_toward_total` |
| 2 | Official surge alerts + watch zones | `backend/analytics/alerts.py`, ADR 0004 | Done |
| 2 | News ingestion live + backfill | `backend/ingestion`, `scripts/backfill_news.py`, `scripts/fetch_full_text.py` | Live done; backfill at ~1,746 articles, through 2025-08 at handover |
| 3 | Risk model (Model Lab) | `crime_classification_outputs/` | At chance level, built on the OLD double-counted counts (NB03 not regenerated). Present it as "honest limits" |

## 4. Open items, in order
> **Top priority now: the ML core, `docs/ml-core-plan.md` (tasks M-1 … M-10).** It is the judged accuracy part. The table below is secondary to it.
| # | Task (ID in `docs/tasks.md`) | Who fits | How |
|---|---|---|---|
| a | **Fix the 1 failing test (D-3).** Half-done gazetteer edits are uncommitted in `backend/analytics/geocoding.py`, `scripts/build_gazetteer.py`, `data/reference/gazetteer.csv` and `geocode_cache.json` | anyone | Discard: `git restore -- backend/analytics/geocoding.py scripts/build_gazetteer.py data/reference/gazetteer.csv data/reference/geocode_cache.json`, or finish D-3 |
| b | **Finish the backfill (B-3)** and commit `data/raw/raw_news.csv` + `backfill_months.csv` | anyone | Re-run `.venv\Scripts\python scripts/backfill_news.py` (idempotent), then `scripts/fetch_full_text.py` on the new rows |
| c | **Extract the backfilled articles (C-3)**, then reseed | any AI tool, cheap model fine | Follow `agents/news-extractor/AGENT.md`; then `python -m backend.database.seed` |
| d | **News-spike alerts (G-1)**: weekly incidents per unit × category vs baseline (Poisson z, ≥ 3 incidents) | dev | `backend/analytics/alerts.py`; keep the seed-facing signatures |
| e | **Demo script (I-1) + slides (I-2)** | teammate | Story: surge hook (cited review) → live map → incident card ("N outlets" + reasons) → watch zone/alert → news vs official → honest model page |
| f | Gold set (C-4): a human checks ~80 labels | teammate | Gives the only accuracy number we may claim |
| g | Nice to have: re-extract with full text (C-2b), regenerate NB03 on corrected counts (H-2/H-3), live classifier (C-5), news vs official comparison (F-2), hosting | — | See `docs/PLAN.md` |

## 5. Rules that bite (details: `docs/data-rules.md`)
- **Official totals:** use `counts_toward_total` or the state-total row. Never sum all rows: 2001 must come out as 59,977, not 67,911.
- **Problem-sheet numbers** (organised crime 25 → 451, etc.) come from a Telangana Police review on 28 Aug 2026. Always show them as cited. The Cyberabad case counts are not published, so show percentages only.
- **Extraction:** every field is backed by a verbatim quote. Never hand-edit a record to make it pass.
- **Dedupe score:** don't claim the 20/20 as accuracy; it was tuned on the same 65 articles.
- **Git and attribution:** never add AI attribution; stage explicit paths only.

## 6. Who/what was working at handover
| Worker | State |
|---|---|
| App session (workstream A) | Idle; all its work is committed. The next step for A is reseeding after C-3 |
| News backfill subagent (B) | May still be running on the lead's laptop. If `data/raw/raw_news.csv` keeps changing, it is. Otherwise do 4b |
| Other files not from the lead: `presentation/`, `docs/frontend-design-research.md`, `docs/motion-catalogs-and-asset-plan.md`, `.vscode/` | Owned by the "research" / "dev tooling" rows (I-4, I-5, K-2) in `docs/tasks.md`. Left untouched and uncommitted |
