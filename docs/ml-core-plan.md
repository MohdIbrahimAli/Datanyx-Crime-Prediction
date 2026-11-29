# ML core: models, accuracy and scores (workstream M)

The judged core of the project is the data science: models with **measured accuracy against human truth and simple baselines**. This plan defines each claim we will make, the data, the split, the metric, the baseline and what "done" means. Any agent or person can execute it; tasks are M-1 … M-8 in `docs/tasks.md`.

Rules:
- `docs/data-rules.md` applies. In particular, accuracy is reported only against the human gold set (N7).
- No tuning on test data.
- Report a result even when it loses to the baseline.

## Data (as of 2026-11-29)
| Set | Size | Use |
|---|---|---|
| `data/raw/raw_news.csv` | 3,422 articles, 2024-01 → 2026-11 (150–540 per quarter) | Corpus |
| `data/processed/extracted/incidents.jsonl` | 65 extracted (LLM, validated) | Grows to the full corpus after M-1 |
| Gold set `data/annotated/gold.csv` | 0 → target **150 articles**, human-labelled **blind** | Test set for M-3 … M-6 |
| NCRB official (`data/official/`) | 2001–2024, yearly per police unit | External check + secondary model M-8 |
| Police review (`data/reference/official_reference.csv`) | 16 cited rows (e.g. Adilabad narcotics 57 → 219) | External validation of M-7 |

**Time split, used by every model:**
- **train ≤ 2025-12**
- **test = 2026-01 → 2026-11**
- The gold set is drawn only from the test months, and gold articles never enter training.

## Claims, with how each is proven
| ID | Claim (what we say to judges) | Model / method | Baseline | Metric | Test data |
|---|---|---|---|---|---|
| M-3 | "We separate real crime incidents from noise" | (a) LLM extractor; (b) live classifier: TF-IDF + logistic regression trained on LLM labels | Current keyword filter (`backend/ingestion/common.py`) | Precision, recall, F1 for `is_crime` | Gold |
| M-3 | "We classify incident type" | Same two models | Keyword→category map (NB02 `KEYWORD_CATEGORY`) | Macro-F1, per-class F1, confusion matrix | Gold |
| M-4 | "We locate incidents" | LLM locality + `geocoding.resolve` | District-name match only | Accuracy at police-unit level and district level; % placed at locality | Gold |
| M-4 | "We find when it happened" | LLM `incident_date` | Publish date | Exact-day accuracy where gold has a date | Gold |
| M-5 | "We merge duplicate stories" | Dedup v1 (ADR 0008) | Dedup v0 (exact title) | Pairwise precision, recall, F1 | 100 human-labelled candidate pairs from **test months** (held out; v1 rules were tuned on the Nov 2026 sample) |
| M-6 | "Reliability scores mean something" | Reliability v1 score | Publisher tier alone | ROC-AUC and precision@confirmed against the gold label `verified` (official action reported by a named outlet, not hearsay) | Gold |
| M-7 | **"We warn early"** | Weekly early-warning model per police unit (or parent district) × category group. Target: next-4-week incidents > 1.5 × trailing 12-week mean **and** ≥ 3. Features: lags, rolling means, trend, seasonality, neighbour units, category. Models: Poisson GLM and gradient boosting (XGBoost is installed) | Persistence ("flagged now → flagged next"); trailing-mean threshold rule | PR-AUC, precision and recall at a fixed alert budget (top-k unit-weeks), median lead time | Chronological: train ≤ 2025-06, validate 2025-07 → 12, test 2026 |
| M-7 | External validation | Does the model flag the areas the police review later named (Adilabad, Nizamabad narcotics; Cyberabad, Warangal narcotics) before Aug 2026? | — | Hit/miss per named area, with the date first flagged | `official_reference.csv` |
| M-8 | Secondary: official-data model | Regenerate NB03 on corrected counts (`counts_toward_total`) with the leakage fixes (PLAN workstream H) | Persistence | As in NB03 | NB03 splits |

## Tasks and order
| Task | What | Depends | Fits |
|---|---|---|---|
| M-1 | **Extract the whole corpus** with `agents/news-extractor/AGENT.md` (~137 batches of 25) | — | Haiku / any cheap agent, any device |
| M-2 | **Gold set.** `ml/make_gold_sample.py` draws 150 articles from 2026 test months, stratified by month and keyword category, and writes `data/annotated/gold_to_label.csv` **without LLM labels**. A human fills: `is_crime`, `in_telangana`, `category`, `locality`, `police_unit`, `incident_date`, `verified` (yes/no), `labeller`. The guide `docs/gold-labelling-guide.md` explains each column with examples. Also 100 duplicate candidate pairs: `gold_pairs_to_label.csv` (same / different). | M-1 (for pair sampling) | Script: cheap model. Labels: **2 humans, ~45 min each**. Double-label 30 rows to report agreement (Cohen's κ) |
| M-3 | `ml/train_live_classifier.py` + `ml/eval_extraction.py` → `ml/outputs/extraction_metrics.json` | M-1, M-2 | Sonnet |
| M-4 | `ml/eval_location_date.py` → `ml/outputs/location_date_metrics.json` | M-1, M-2 | Sonnet |
| M-5 | `ml/eval_dedup.py` → `ml/outputs/dedup_metrics.json` | M-1, M-2 | Sonnet |
| M-6 | `ml/eval_reliability.py` → `ml/outputs/reliability_metrics.json` | M-1, M-2 | Sonnet |
| M-7 | `ml/early_warning.py` (features, models, backtest, external validation) → `ml/outputs/early_warning_metrics.json`, `ml/outputs/early_warning_alerts.csv`, plots | M-1 | Sonnet; Kaggle only if it runs > 10 min |
| M-8 | Regenerate NB03 on corrected counts | — | Cheap model (PLAN H-2/H-3) |
| M-9 | **Model Lab v2** in the app: one table of every claim (model vs baseline, metric, n, test period), confusion matrix, early-warning backtest chart, external-validation table. Reads `ml/outputs/*.json` via the seed | M-3 … M-7 | App owner |
| M-10 | `docs/evaluation.md`: every number, with its n, period and baseline. This is the slide source | all | any |

## Definition of done (per task)
- The script runs from a clean clone with `.venv\Scripts\python ml/<script>.py` and writes its JSON into `ml/outputs/`.
- Each JSON holds `n`, `period`, `baseline`, `model` and `metrics`, plus `generated_at`.
- Tests in `tests/test_ml_*.py` cover the split logic: no test-month rows in training, gold ids excluded from training.
- Numbers are copied into `docs/evaluation.md` by script, not by hand.

## Ownership
- **Workstream M** owns `ml/**`, `data/annotated/**`, `docs/ml-core-plan.md`, `docs/evaluation.md` and `docs/gold-labelling-guide.md`.
- **The app owner** owns the Model Lab v2 UI (M-9).
- **M-1 output** belongs to workstream C's paths.
