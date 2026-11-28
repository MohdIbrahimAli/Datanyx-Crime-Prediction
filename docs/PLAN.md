# Master plan: Datanyx 1702 (living document)

> **Status 2026-11-29: see `docs/HANDOVER.md` for what is done and what is next.** The "Verified state" below is the starting audit, not the current state.
>
> Source of truth for scope and order of work. Tasks and owners live in `docs/tasks.md`; history in `docs/progress-log.md`. Update this file via PR when scope changes. "Lead" = the coordinating person/session; "app owner" = whoever owns workstream A in `docs/ownership.md`.

## Context
Problem 1702 (MJCET / IEEE SMC, UrbanTech) asks for a website that turns **news** into a **live safety map**. It must:
- collect crime reports
- extract what, where and when
- classify each incident
- remove duplicate stories
- score reliability (confirmed vs rumour)
- place incidents on a map
- compare with official figures over time
- filter by area, type and period
- let users watch zones and get alerts on unusual activity

It must give a "trustworthy, up-to-date" view and "avoid spreading unverified claims". The audience is police leadership, municipal bodies and residents. About 12 h are left.

User decisions so far:
- FastAPI + SQLite + React, light civic UI (ADRs 0001–0007).
- The lead owns this plan and reviews all work; the app owner builds workstream A.
- Extraction is done by **Haiku subagents run by a separate orchestrator session (see `.claude/skills/run-extraction-batch`)**.
- Demo hosting is undecided: plan for local, with hosting as an optional late task.
- Official data gap: add a **sourced reference table** of the Telangana Police review figures.

## Verified state (checked in code and data, not assumed)

### Done and usable
- **Official NCRB dataset:** 62,640 rows covering 2001–2014, 2017–2022 and 2024, for 36 police units and 29 districts.
- **Summary table:** 398 rows, with a `Telangana (state total)` row each year.
- **Cleaning notebook 01, H3 notebook 02 and model notebook 03,** with their outputs, plots and reports.
- **Ingestion:** 7 RSS feeds + GDELT, 109 crime terms, 162 places (including 107 Hyderabad localities), URL and exact-title dedupe, 30-minute scheduler, 10 offline tests.
- **Kaggle CLI 2.2.5 is authenticated.** The exe is at `%APPDATA%\Python\Python314\Scripts\kaggle.exe` and is not on PATH.
- **Fork progress (latest report):** frontend shell + Overview are done, and build and lint pass. Three builders are running: backend; Live Map + Alerts; Trends + Model Lab + Methodology. As of the audit, no API endpoint existed yet and `seed.py` had not been written.
- **The app owner has built (uncommitted, on `feature/app-dashboard`):**
  - ADRs 0001–0007, `docs/api-contract.md`, PLAN and progress log
  - `backend/database/models.py` (13 tables), `nlp/reliability.py` and `nlp/deduplication.py` (v0 rules), `constants.py`
  - frontend shell with 14 components, the Overview page (317 lines) and 5 placeholder pages

### Weak or broken (the brutal part)
1. **The scored core barely exists.**
   - **News volume:** only 65 articles from a single ingestion run, nearly all dated 24–28 Nov 2026.
   - **No full text:** the longest stored summary is 416 characters. 20 of the 65 URLs are unresolved `news.google.com` redirects.
   - **"Where" is district-centroid only:** there are 10 H3 cells, and those 10 cells are the pre-2016 districts. Locality names such as Vanasthalipuram are matched but then thrown away.
   - **"What" is keyword categories,** with a large `Unclassified` share. **"When" is the publish date,** not the incident date.
2. **Noise in the 65 articles, about 25%:**
   - **False positives:** accidents ("killed" or "booked"), an Andhra Pradesh crash tagged Hyderabad, politics speeches, a food-safety raid, a Bihar lynching, child-marriage statistics.
   - **Undetected duplicates:** about 8 multi-outlet clusters (gym coach ×3, Oasis Fertility ×3, Dhoolpet ganja ×3, Nirmal ganja ×4, …).
   - **Title-suffix bug:** the regex in `backend/ingestion/common.py:155` truncates real titles that contain " - ".
3. **Official data double-counting traps.** These are verified:
   - **2001–2014 (`IPC_HISTORICAL`):** total heads (`total_ipc_crimes`, `total_cognizable_ipc_crimes`, `kidnapping_abduction_total`) are stored next to their sub-heads. A naive sum doubles the total: 2001 comes out as 127,888 when the real total is about 60k.
   - **2017+:** `CRIME_AGAINST_WOMEN` and `CYBER` overlap the IPC/BNS heads, so summing across datasets double-counts.
   - **Summary table:** the `Telangana (state total)` row doubles any sum taken over all units. The app owner caught this and wrote it into the contract, but `docs/PLAN.md:13` still shows the doubled numbers (4,366; 54,460).
   - **Breaks in the series:**
     - IPC is replaced by BNS in 2024.
     - 2015, 2016 and 2023 are missing.
     - Districts go from 10 to 33 in 2016.
     - The 10 H3 cells are parent-district centroids.
4. **The problem sheet's numbers aren't in our data.** They come from a Telangana Police half-yearly review (2023-24 → 2025-26, reported Aug 2026): organised crime 25 → 451 (+1,704%), narcotics +46.10% (2,026 → 2,960), Cyberabad narcotics +90.98% (counts not printed in the source articles), Warangal +142.31%. Our NCRB data gives different figures for different periods, e.g. Cyberabad NDPS 198 → 461 for 2022 → 24. We must show the review numbers as a cited reference and never claim we reproduced them.
5. **News vs official "over time" has no overlapping period:** news covers Nov 2026, official data ends at 2024. A comparison is only honest if we (a) backfill news to cover 2024–2026, or (b) compare shapes (category mix, district share, direction of change) and label it that way.
6. **Notebooks 02/03 are built on counts inflated two or three times, and their labels track data coverage, not crime.** From the audit:
   - **Double counting:** `count_total` (NB02:721) sums parent heads together with their sub-heads (`rape`, `kidnapping_abduction`, `theft`, …). 2001: 67,911 summed vs 59,977 official. 2014: +33%. From 2017, the women's dataset repeats IPC heads (e.g. 2022 rape 814 = 814) and is still added on top. NB01:891 claims "cases are not counted twice", which is false.
   - **Labels driven by coverage:** 2014 gets 8 High / 0 Low although the official total fell. 2017 compares IPC-only against IPC + SLL + women + cyber. So NB03's labels partly track coverage changes, not crime.
   - **Leakage:** the ECDF used for labels is fitted on all of 2002–2022 and then used to label CV fold years. XGBoost early stopping watches the fold it is scored on. The static spatial features act as cell IDs. The continuity assert can never fail.
   - **Coarse geography:** 36 police units collapse to 10 cells of about 260 km² each. Density and Gi* figures are computed with n = 10, which says almost nothing.
   - **News handling:** news is never used in NB03, and can't be with this table selector. 107 of the 162 ingestion places can't be resolved by NB02 (almost all Hyderabad localities). One gap day throws away all earlier news history (NB02:834).
   - **Cleaning:** NB01 would fill missing news timestamps with the most common timestamp. That is invented data.
   - Result: RF macro AUC 0.52, κ ≈ 0. The numbers are wrong *and* the result is at chance. ADR 0006's honest framing still applies, but the **counts must be fixed before any number is shown in the UI**.
7. **Environment:**
   - `.venv` (Python 3.14) has fastapi, sqlalchemy, h3, rapidfuzz, xgboost, apscheduler and feedparser.
   - It lacks trafilatura, dateparser, geopy, spacy, sentence-transformers and torch, although `requirements.txt` lists them.
   - There is no `.env` and no LLM key.
   - Ollama is installed, but its server isn't running.
8. **Git:** `main` and `NAMIRAH` are stale at "empty backend structure". All work sits on feature branches, and the app owner's work is uncommitted.
9. **"Live" is untested:** the scheduler has run once and has never run for hours. Nothing yet carries new articles through to the map.

## What wins (judging lens, mapped to the sheet)
| Sheet requirement | What the judges must see in the demo | Workstream |
|---|---|---|
| Collect crime reports | Ingestion runs live during the pitch; counter of articles and sources | B |
| What / where / when | Incident card: summary, type, locality pin (not district centroid), incident date | C, D |
| Classify | Category consistent with NCRB categories, with measured accuracy | C, E |
| Remove duplicates | "3 outlets → 1 incident" cluster view | E |
| Reliability (confirmed vs rumour) | Badge plus a short "why"; unverified items hidden by default | E |
| Map | Leaflet locality pins, H3 hexes, police-unit layer | A, D |
| Compare with official | Honest comparison panel plus the surge story with cited police-review numbers | F |
| Filters, watch zones, alerts | Filter by area, type, period and reliability; follow a zone; alert fires on a news spike | A, G |
| Trustworthy | Evaluation numbers on a human-checked gold set; methodology and ADR pages; honest model page | C, H, I |

## Workstreams

### A. App (app owner; owns `backend/main.py`, `backend/api/**`, `backend/database/**`, `frontend/**`)
Continue the app owner's plan (P1–P3), with these corrections, sent to the app owner on 2026-11-29:
1. Fix the doubled surge numbers in `docs/PLAN.md`.
2. Add these data rules to the contract and the seed step:
   - never sum total heads together with their sub-heads
   - never sum across datasets (`CRIME_AGAINST_WOMEN`/`CYBER` overlap IPC/BNS)
   - draw a series-break marker on charts at 2014→2017 and at 2024 (IPC→BNS)
3. **Seed must read the extraction outputs from workstream C when they exist** (`data/processed/extracted/incidents.jsonl`) and fall back to `crime_h3_indexed.csv`. The incident schema gets new fields: `locality`, `police_unit`, `geo_precision` (locality / unit / district), `incident_date`, `date_precision`, `summary_1line`, `cluster_size`, `is_crime` (false items excluded), `extraction_method` (llm / rules).
4. Add an `official_reference` table and endpoint for the police-review figures, with a source URL on each row.
5. Show a "Last ingested / N new today" indicator; the Live Map defaults to confirmed + likely.

### B. News data volume and quality (lead + subagents; owns `backend/ingestion/**`, `tests/test_ingestion.py`, `data/raw/**`)
1. **Fixes:**
   - title-suffix regex
   - tighten the over-broad terms (missing, seized, booked, killed, encounter, loot) so they need a second crime signal
   - add the missing places (Dhoolpet, Bandlaguda, Kothapet, Jadcherla, Manuguru, Begum Bazaar, Kumram Bheem) plus an out-of-state reject list (Andhra Pradesh cities, Bihar, …)
   - add a tests case for each fix
2. **Resolve Google News redirect URLs** to the publisher URL. **Fetch full text** with trafilatura (cached, polite, timeout).
3. **Backfill** using Google News RSS with `after:`/`before:` date windows, one month at a time, over Jan 2024 → now, plus the GDELT DOC API over its rolling window. Target ≥ 1,000 Telangana crime articles. This gives a real time series and overlaps the official 2024 data and the police-review periods. Record the coverage honestly in docs. Risk: Google News may cap results per query. In that case we stop at whatever volume we get and say so.
4. Keep the scheduler running from the start of the demo prep, so "live" is real.

### C. Extraction with Haiku subagents (orchestrator session; owns `data/processed/extracted/**`, `backend/nlp/extractor.py`, `backend/nlp/classifier.py`, `docs/extraction-schema.md`)
- **Schema (JSON per article):**
  - `is_crime_incident` with a reason
  - `crime_category` from the NCRB-aligned list in `backend/constants.py` plus `crime_subtype`
  - `summary_1line`
  - `locality`, `city/district`, `police_unit_guess`
  - `incident_date` with its precision
  - `persons_arrested` / `official_action` flag
  - `rumour_markers`
  - `confidence`
  - `evidence_quote`: a span copied from the text, so every field can be checked and nothing can be invented
- **Orchestrator:** an Opus/Sonnet session splits the articles into batches of about 25 and runs **Haiku subagents** on them.
  - Every output is validated against the schema.
  - Each `evidence_quote` must appear word for word in the source text, or the record is rejected and retried.
  - Results are merged into `incidents.jsonl`.
- **Honesty constraint:** this extraction is an offline batch. The running app cannot call subagents. For live new articles, the app uses the **rules extractor** (gazetteer + regex + keyword classifier) in `extractor.py`/`classifier.py`. A TF-IDF + logistic-regression classifier is trained on the LLM labels so live articles get the same categories. The demo says this plainly: "LLM-labelled corpus → lightweight live classifier".
- **Gold set:** about 80 articles in `data/annotated/annotated_test_data.csv`. LLM labels are pre-filled, then **a teammate verifies them by hand** (about 30 min). Report extraction accuracy, category macro-F1, geo accuracy and dedupe precision on it. Without human checking, the metric is not claimed.

### D. Geocoding ( owns `backend/analytics/geocoding.py`, `data/reference/gazetteer.csv`)
- Build a gazetteer with columns locality → lat/lon, police_unit (commissionerate or district police), district. Seed it from the 162 places in `common.py`. Add coordinates from OSM Nominatim: 1 request/s, cached, polite user-agent with no personal data.
- Map each incident to a locality pin, an H3 r7/r8 cell for the map, and its police unit for joining to official data. Fallback chain: locality → unit → district centroid, recorded in `geo_precision`.

### E. Dedup + reliability v1 + live classifier (owns `backend/nlp/deduplication.py`, `reliability.py` after the app owner's v0, `scripts/train_live_classifier.py`)
- **Dedup:** extracted locality + category + date ± 2 days + summary similarity (rapidfuzz). Optionally add sentence embeddings, run on Kaggle or locally if torch installs on Python 3.14; this is optional, not on the critical path. Evaluate it on the known clusters (gym coach, Oasis, Dhoolpet, …).
- **Reliability v1:** keep ADR 0003's rules and add:
  - number of independent outlets in the cluster
  - official-action evidence quote
  - rumour markers from extraction
  - publisher tier
  - Out-of-state or non-crime items are excluded entirely, not just scored low.
  - Write ADR 0008.

### F. Official reference + comparison (lead; owns `data/reference/official_reference.csv`, `docs/data-rules.md`, `backend/analytics/comparison.py`)
- Hand-enter the police-review figures with source URLs (NewsMeter, Telangana Today, Siasat). Try NCRB 2023 district tables only if a CSV turns up within 20 minutes.
- **Comparison:**
  - news category mix vs official category mix for the same district or unit
  - news monthly counts vs official direction, using the 2024 overlap from the backfill
  - a "coverage ratio" per unit, showing where the news under- or over-reports
  - Every chart is labelled with its periods.

### G. Alerts v1 (owns `backend/analytics/alerts.py`, `trends.py`)
- **News alerts:** per police unit × category, the weekly count of distinct incidents (after dedupe and above the reliability threshold) is compared with a trailing baseline using a Poisson z-score. Require at least 3 incidents. Also flag first-seen hotspots.
- **Watch zones** filter these alerts.
- **Official surge alerts** keep ADR 0004, including the "would have flagged in year X" backtest.
- **Demo moment:** replaying the backfill week by week shows an alert firing before the cited review.

### H. Official data correctness + notebook regeneration (high priority: wrong numbers are a disqualifier; owns `scripts/build_official_dataset.py`, `notebooks/build_*_notebook.py`, `*_outputs/`)
Goal: correct numbers, not better-looking ones.
1. Add a `counts_toward_total` boolean to `official_crime_stats.csv`, set per (dataset, year, head) by an explicit rule table in `build_official_dataset.py`. The rules:
   - Use the official `total_*` heads for totals.
   - Category sums count leaf heads only, never a parent together with its children.
   - The women/cyber datasets are views and never get added to IPC/BNS.
   - Store a validation table that compares our computed total with the official total for each year and unit. It must be within 1%, or the row is flagged.
2. Fix NB01 so it never fills news timestamps or NCRB counts; missing stays missing. Fix NB02:
   - use `counts_toward_total`
   - add the locality aliases and correct Bhuvanagiri
   - drop the "longest consecutive run" news window
3. Fix NB03:
   - per-fold ECDF thresholds
   - early stopping on an inner split
   - remove the ID-like static features
   - a real continuity check
   - zero-count guards
   - add a "same coverage" restriction: train only on comparable-era rows, or use per-era normalised growth
4. Regenerate 01 → 02 → 03 locally (the data is small, so no GPU is needed; Kaggle only if a run exceeds 10 minutes). Then hand the new outputs to the app owner to re-seed.
5. Expect the model to stay weak. Report whatever comes out: the Model Lab shows the corrected numbers next to the baselines. ADR 0009 records the fix and the before/after numbers.
6. **No new deep model.** A news-based H3 × week risk model is a stretch goal only if B yields ≥ 1,000 incidents and time remains.

### I. Demo, docs, delivery (lead)
- 5-minute demo script:
  1. surge hook with cited figures
  2. live ingestion tick
  3. map → incident card with sources and reliability "why"
  4. dedupe cluster
  5. watch zone → alert
  6. news vs official
  7. methodology, evaluation numbers and honest model page
- Plus 6–8 slides, screenshots and a fallback recording.
- Root `README.md` with run steps. `docs/progress-log.md` updated each phase. ADRs 0008+ for every new decision.
- Merge `feature/app-dashboard` → `main` via PR before judging. No AI attribution anywhere.
- Optional hosting (Render for the API, Vercel for the web) only if everything else is green by hour 10.

### J. Guardrail skill (requested): `~/.claude/skills/no-shallow-work/SKILL.md`
Rules:
- Verify every number against data before stating it.
- Quote file:line for every claim about code.
- Never present placeholders as done.
- Label estimates as estimates.
- Run the thing before calling it working.
- Re-read the requirement and say which part is not met.
- For subagent output: validate against the source, and reject invented fields.
- When a prompt is narrow, check the surrounding system before acting.
- Report weak results plainly.

It applies to every session, and every subagent brief references it.

### K. Team operating system: structure, conventions, skills, instructions (lead; first task, before any other session starts new work)
Goal: any teammate (on their own laptop, with or without Claude) or any agent can pick up a task without breaking someone else's work, and nobody drifts from the plan. Everything is committed to the repo so it travels to friends' machines through `git pull`.

| File | Purpose |
|---|---|
| `CLAUDE.md` (repo root) | Loaded automatically by every Claude session on every machine. It holds: the project goal in 5 lines; links to the plan, architecture, conventions and data rules; hard rules (no AI attribution, data rules, file ownership, no `git add -A`, verify before claiming, update the progress log); how to run, test and seed |
| `AGENTS.md` | One-line pointer to `CLAUDE.md`, for teammates using other AI tools (Cursor, Codex, Antigravity are installed on this machine) |
| `docs/architecture.md` | Diagram and data flow: ingestion → extraction → geocode → dedupe → reliability → DB → API → UI, plus the alerts path. Module boundaries and which module owns which table |
| `docs/conventions.md` | Python style (ruff, type hints, pathlib, no prints in library code); JS style (ESLint, a component per file, API calls only via `src/api/client.js`); naming; folder layout; how to add an API route (contract first) or a page; how to add a migration (seed rebuild); commit message style |
| `docs/data-rules.md` | The double-counting rules, series breaks, missing years, the "never claim the review numbers as ours" rule, and coordinate and date precision fields |
| `docs/api-contract.md` | Already exists from the app owner. Becomes the single source of truth; changes need a PR that touches the contract first |
| `docs/ownership.md` + `.github/CODEOWNERS` | Workstream → paths → person/session. Prevents two people editing the same files |
| `docs/workflow.md` | Branching (`feat/<ws>-<short>` off `feature/app-dashboard` today, then `main` after the merge), small PRs, rebase before PR, review checklist, the definition of done |
| `CONTRIBUTING.md` | Setup on a new machine: Python version, `.venv`, `pip install -r requirements.txt`, `npm ci`, seed, run both servers, run tests. Short and copy-paste ready |
| `.github/pull_request_template.md` | What changed, which workstream, how it was verified (commands and output), data rules checked, docs/ADR updated, and confirmation of no AI attribution |
| `.env.example` | All env vars with comments and no values |
| `scripts/setup.ps1`, `scripts/dev.ps1`, `scripts/check.ps1` | One command each for setup, run-all and pre-push checks (pytest + ruff + `npm run lint` + `npm run build`) |
| `.claude/settings.json` (committed) | Shared permissions allowlist for safe commands (pytest, npm run, git status/diff) and hooks. Stays separate from personal `settings.local.json`, which remains gitignored |
| `.claude/skills/` (committed, project-scoped; every teammate's Claude loads them) | `project-guardrails` (skill J content: verify, no invented numbers, no placeholders as done); `data-rules` (load before touching official data); `add-api-route` and `add-page` (contract-first recipes); `run-extraction-batch` (the Haiku batch protocol with evidence-quote validation); `handoff` (update the progress log + ownership before ending a session) |
| `docs/adr/0008+` | One ADR per new decision: extraction via subagents + live rules classifier, gazetteer geocoding, reliability v1, news alerts, backfill strategy, team workflow |
| Memory | A pointer in my memory to `CLAUDE.md` and the guardrails skill. The user-level `~/.claude/skills/no-shallow-work` mirrors the project guardrail, so it also applies outside this repo |

**Portability (user requirement):** teammates use their own Claude Code accounts, and the lead may switch accounts. Nothing may depend on this machine's chat history, memory or user-level skills. That means:
- **Everything lives in the repo:** the master plan (`docs/PLAN.md`), skills (`.claude/skills/`), `CLAUDE.md`, the ADRs, and a **task board** (`docs/tasks.md`: ID, workstream, owner, status, files, done-check). Teammates claim a task by editing the board in a small PR or commit.
- `docs/progress-log.md` + `docs/tasks.md` are the handoff. Any fresh Claude on any machine reads `CLAUDE.md` → `docs/PLAN.md` → `docs/tasks.md` and knows what to do next.
- User-level files (`~/.claude/skills/no-shallow-work`, memory) are only mirrors for convenience, never the source of truth.
- The orchestrator brief for extraction (C) lives in `.claude/skills/run-extraction-batch/SKILL.md`, so any teammate's Claude can run a batch.
- Secrets (e.g. any future API key, Kaggle token) stay in each person's `.env` / `~/.kaggle`, never in the repo. `CONTRIBUTING.md` says how to set them up.

Anti-drift mechanisms:
- `docs/PLAN.md` is replaced by this master plan as the living plan; the app owner's plan becomes its workstream A section.
- Every session starts by reading `CLAUDE.md` and ends with the `handoff` skill.
- `scripts/check.ps1` must pass before every push.
- The progress log gets an entry per merged PR.

## First actions after approval (in order)
1. Message the app owner with:
   - the data corrections (A.1–A.5)
   - the coming `counts_toward_total` change
   - the new incident schema fields
   - the instruction to stop editing `docs/PLAN.md`, which this master plan replaces; the app owner's section becomes workstream A
2. Write K + J (Sonnet subagents draft the docs from the outlines; I review every line against the code). Commit only those paths and push `feature/app-dashboard`, so friends can pull.
3. Start the extraction orchestrator session (C) which runs Haiku subagents per `.claude/skills/run-extraction-batch`.
4. Dispatch subagents for H, B and D in parallel. Their file sets don't overlap.
5. Review each result; update the task board and progress log; continue with E, F, G and I.

## Coordination rules
- **File ownership:** each workstream owns only the files listed for it. The app owner owns the app files. Changes to the contract go through the lead and the app owner.
- **Shared checkout:** sessions share this folder, so no session switches branches or runs `git add -A`. Each commits only its own paths, with a message stating what was verified.
- **Subagent briefs** always include the brief itself, the files owned, the files not to touch, a done-checklist and a verification command. I review each diff before it is committed.

## Timeline (hours from start)
| Time | Work |
|---|---|
| 0–1 | K (team OS: CLAUDE.md, conventions, architecture, ownership, task board, skills, scripts) + J; commit and push so friends can pull; send corrections to the app owner; data rules doc (F); then start orchestrator session C |
| 1–3 | H counting fix + NB regeneration (subagent) ‖ B fixes + backfill (subagent) ‖ D gazetteer (subagent) ‖ app owner P1–P2 ‖ C extraction on the current 65, then on backfill batches. Friends claim tasks from `docs/tasks.md` (good fits: gold-set labelling, the reference table, slides, UI polish) |
| 3–5 | C on the full corpus; E dedupe + reliability v1; G news alerts; F reference table + comparison; app owner re-seeds with corrected outputs |
| 5–6.5 | Gold set: a human verifies ~80 labels; compute metrics; app owner wires the extracted incidents into the seed and UI |
| 6.5–8 | Integration, browser walkthrough of every page, fixes, docs, ADRs |
| 8–10 | Demo script, slides, recording, README, PR → main |
| 10–12 | Buffer; optional hosting; live scheduler running |

## Verification (end-to-end)
1. **Pipeline:** `pytest -q`, including new ingestion and extraction-validation tests. The seed prints row counts: incidents ≥ 500 after dedupe, every incident has `geo_precision`, and 0 records fail the evidence-quote check.
2. **Data rules:** a test asserts the statewide 2024 NDPS figure is 2,183 (state-total row). For every year, the sum of `counts_toward_total` rows must be within 1% of the official `total_*` head where one exists (e.g. 2001 = 59,977, 2014 = 106,830). A further test checks that category sums never mix datasets.
2b. **Portability:** clone the repo into a temp folder and start a fresh Claude Code session with no memory. Ask it "what's next?" It must answer from `CLAUDE.md`, the plan and the task board alone. `scripts/setup.ps1` must work from a clean clone.
3. **Metrics on the human-verified gold set:** classification macro-F1, locality accuracy, duplicate-pair precision and recall. Printed in `docs/evaluation.md`, with no placeholder numbers.
4. **App:** uvicorn and Vite started via `.claude/launch.json`. Built-in browser walkthrough of all 6 pages at desktop width and 375 px. Filters change the results. A watch zone is created and an alert appears for it. No console errors.
5. **Live:** the scheduler adds articles during a 30-minute test. They appear on the map after the rules extractor runs.
6. **Demo:** a timed full run-through of the script under 5 minutes, with a fallback recording.

## Risks
| Risk | Mitigation |
|---|---|
| Google News backfill caps | Accept a smaller corpus and say so |
| Nominatim rate limit | Use the cached gazetteer; fall back to district level |
| Haiku invents fields | Evidence-quote validation; the gold set |
| Python 3.14 wheel gaps (torch/spacy) | They are not on the critical path; use Kaggle or Anaconda 3.13 if needed |
| Two sessions in one folder | Strict file ownership |
| Venue Wi-Fi | Prebuilt DB and a recorded demo |
