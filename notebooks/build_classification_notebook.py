"""Generate notebooks/03_crime_risk_classification.ipynb.

    .venv/Scripts/python notebooks/build_classification_notebook.py
"""
from pathlib import Path

import nbformat as nbf

CELLS: list[tuple[str, str]] = []


def md(src: str) -> None:
    CELLS.append(("md", src.strip("\n")))


def code(src: str) -> None:
    CELLS.append(("code", src.strip("\n")))


# 1 ==========================================================================================
md(r"""
# Spatio-Temporal Crime Risk Classification: Random Forest vs XGBoost
### Spatial-Temporal Crime Prediction and Early Detection System (Telangana)

## 1. Project objective

This notebook classifies **H3 geographic cells × a future time period** into **Low / Medium / High** crime
risk. It uses the leakage-safe feature tables from `02_spatiotemporal_h3_features.ipynb`. It covers target
construction, a leakage audit, a strict chronological split, Random Forest and XGBoost tuning, model
selection, and an evaluation that goes beyond one overall score: by geography, by period, by crime
composition, in unusual periods, and through false alerts per area.

**How to read the results.** A predicted risk class estimates how **historical recorded-crime patterns** are
likely to continue. It is not evidence that any place or person is dangerous. Retrospective classification
scores say nothing about real-world crime prevention.

**What the data allows (established in notebooks 01 and 02, re-checked below):**

* There are no incident-level coordinates. Official NCRB counts are tied to **10 parent-district centroid
  cells** (H3 res 5) and are **annual** (2001–2014, 2017–2022, 2024; NCRB did not publish 2015, 2016 or 2023
  in this project's data).
* Daily, weekly and monthly tables come from **news reports covering ~5 days in November 2026**. They fall
  entirely inside the 2026 test window and have no history before it.

The notebook picks the prediction granularity from the data (Section 4) and **reports any partition that
cannot be filled instead of inventing it**. The official counts used here are the `counts_toward_total` rows only
(no parent + sub-head double counting, no women/cyber views), see `docs/adr/0009-official-counting-fix.md`.
""")

# 2 ==========================================================================================
md(r"""
## 2. Environment setup and imports

Every tunable choice is in `CONFIG`: horizon, risk method, thresholds, split dates, search grids and the
minimum sample sizes used in reporting.
""")
code(r"""
import os
os.environ["PYTHONWARNINGS"] = "ignore::UserWarning"  # also silences joblib worker processes
import json
import hashlib
import itertools
import pickle
import platform
import shutil
import time
import warnings

from pathlib import Path

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns
import geopandas as gpd
import h3
import sklearn
import xgboost as xgb
from scipy.optimize import minimize_scalar
from scipy.stats import spearmanr
from shapely.geometry import Polygon
from sklearn.ensemble import RandomForestClassifier
from sklearn.inspection import permutation_importance
from sklearn.metrics import (accuracy_score, average_precision_score, balanced_accuracy_score,
                             cohen_kappa_score, confusion_matrix, f1_score, log_loss, make_scorer,
                             matthews_corrcoef, precision_recall_curve, precision_recall_fscore_support,
                             precision_score, recall_score, roc_auc_score, roc_curve)
from sklearn.utils.class_weight import compute_sample_weight
from IPython.display import Markdown, display

warnings.filterwarnings("ignore", category=UserWarning, module="sklearn")
from scipy.stats import ConstantInputWarning
warnings.filterwarnings("ignore", category=ConstantInputWarning)
pd.set_option("display.max_columns", 60)
pd.set_option("display.width", 200)
sns.set_theme(style="whitegrid", context="notebook")
plt.rcParams.update({"figure.dpi": 110, "savefig.dpi": 150, "axes.titleweight": "bold"})

CONFIG = {
    "SEED": 42,
    # Finest first. The first table with enough labelled rows in train AND validation is used.
    "FREQ_PREFERENCE": ["daily", "weekly", "monthly", "yearly"],
    # Validation may legitimately have 0 labelled rows: 2024 is a new coverage era (IPC -> BNS, SLL roughly doubled),
    # so its baseline window holds no same-era bucket (ERAS below, docs/adr/0009).
    "MIN_LABELLED_ROWS": {"train": 50, "validation": 0},
    # Coverage eras of the official counts. Growth is only computed against baseline buckets of the SAME era:
    # 2001-2014 IPC only; 2017-2022 IPC + SLL; 2024 BNS + SLL. Never compare across them (data-rules R6).
    "ERAS": [(2001, 2014), (2017, 2022), (2024, 2099)],
    "HORIZON_STEPS": 1,                   # predict bucket t+H from information up to the end of bucket t
    "RISK_METHOD": "baseline_growth",     # or "absolute_intensity" (kept as a documented alternative)
    "BASELINE_WINDOW": 3,                 # buckets of history that form a cell's baseline
    "THRESHOLDS": (0.35, 0.70),           # Low <= 0.35 < Medium <= 0.70 < High
    "SPLIT": {"train_end": "2023-12-31", "val_start": "2024-01-01", "val_end": "2025-12-31",
              "test_start": "2026-01-01"},
    "CV_VAL_YEARS": [2018, 2019, 2020, 2021, 2022],   # rolling-origin folds inside the training period
    "USE_LOCATION_IDS": False,            # lat/lon/H3 parents/area: excluded; tested by ablation in Section 28
    "MIN_CELL_SAMPLES": 5,                # minimum predictions before a per-cell metric is reported
    "RF_GRID": {"n_estimators": [300], "max_depth": [4, 8, None], "min_samples_split": [2, 6],
                "min_samples_leaf": [1, 3, 5], "max_features": ["sqrt", 0.5],
                "class_weight": [None, "balanced_subsample"]},
    "XGB_GRID": {"max_depth": [2, 3, 4, 6], "learning_rate": [0.03, 0.1], "subsample": [0.7, 1.0],
                 "colsample_bytree": [0.6, 1.0], "min_child_weight": [1, 3, 5], "reg_alpha": [0.0, 0.5],
                 "reg_lambda": [1.0, 5.0], "balanced_weights": [False, True]},
    "XGB_N_CONFIGS": 32,                  # random sample from the XGB grid (fixed seed)
    "XGB_MAX_TREES": 600,
    "XGB_EARLY_STOP": 50,
    "PERM_REPEATS": 10,
}
SEED = CONFIG["SEED"]
np.random.seed(SEED)
CLASSES = ["Low", "Medium", "High"]
LABEL_TO_INT = {c: i for i, c in enumerate(CLASSES)}
HIGH = LABEL_TO_INT["High"]
CLASS_COLORS = {"Low": "#4C9F70", "Medium": "#E0A030", "High": "#C8423B"}
MODEL_COLORS = {"Random Forest": "#3A6EA5", "XGBoost": "#D1495B"}

ROOT = Path.cwd().parent if Path.cwd().name == "notebooks" else Path.cwd()
IN = ROOT / "spatiotemporal_outputs"
GEOJSON = ROOT / "data" / "official" / "raw_github" / "telangana_districts.geojson"
OUT = ROOT / "crime_classification_outputs"
PLOTS, REPORTS, MODELS = OUT / "plots", OUT / "reports", OUT / "models"
for p in (OUT, PLOTS, REPORTS, MODELS):
    p.mkdir(parents=True, exist_ok=True)

SAVED_PLOTS: list[str] = []


def save(fig, name: str) -> None:
    path = PLOTS / f"{name}.png"
    fig.savefig(path, bbox_inches="tight")
    SAVED_PLOTS.append(path.relative_to(ROOT).as_posix())
    plt.show()


def md5(p: Path) -> str:
    return hashlib.md5(p.read_bytes()).hexdigest()


def show_md(text: str) -> None:
    display(Markdown(text))


versions = {"python": platform.python_version(), "pandas": pd.__version__, "numpy": np.__version__,
            "scikit-learn": sklearn.__version__, "xgboost": xgb.__version__, "h3": h3.__version__,
            "geopandas": gpd.__version__}
try:
    import shap  # optional
    versions["shap"] = shap.__version__
except ImportError:
    versions["shap"] = "not installed: XGBoost's built-in TreeSHAP (pred_contribs) is used instead"
pd.Series(versions, name="version").to_frame()
""")

# 3 ==========================================================================================
md(r"""
## 3. Load feature-engineered datasets

All four feature tables, the feature manifest (the role of every column) and the run configuration from
notebook 02 are loaded. Input checksums are recorded so the end of the notebook can prove the inputs were
not changed.
""")
code(r"""
FREQS = ["daily", "weekly", "monthly", "yearly"]
TABLES = {f: pd.read_csv(IN / f"crime_features_{f}.csv", parse_dates=["bucket_start", "bucket_end"]) for f in FREQS}
MANIFEST = pd.read_csv(IN / "feature_manifest.csv")
RUN02 = json.loads((IN / "run_config.json").read_text())
SPATIAL = pd.read_csv(IN / "spatial_aggregates.csv")
INPUT_FILES = [IN / f"crime_features_{f}.csv" for f in FREQS] + [IN / "feature_manifest.csv", IN / "run_config.json",
                                                                IN / "spatial_aggregates.csv"]
INPUT_CHECKSUMS = {p.name: md5(p) for p in INPUT_FILES}

PRIMARY_RES, NEIGHBOR_K = RUN02["PRIMARY_RES"], RUN02["NEIGHBOR_K"]
names = SPATIAL[(SPATIAL["resolution"] == PRIMARY_RES) & (SPATIAL["source"] == "official_ncrb")]
CELL_NAME = dict(zip(names["h3_cell"], names["place_names"]))
pd.DataFrame({f: {"rows": len(t), "columns": t.shape[1], "cells": t["h3_cell"].nunique(),
                  "first bucket": t["bucket_start"].min().date(), "last bucket": t["bucket_start"].max().date(),
                  "observed buckets": int(t["is_observed"].sum())} for f, t in TABLES.items()}).T
""")

# 4 ==========================================================================================
md(r"""
## 4. Dataset and feature inspection

Every column is grouped by the role recorded in notebook 02's manifest. A frequency is usable for supervised
learning only if it has enough **labelled** rows (observed target) in the training window defined by the
required split. Validation rows are counted and reported but not required: the coverage-break rule (Section 6)
can leave the validation window with no labelled row, and that is reported, not hidden.
""")
code(r"""
role_tbl = (MANIFEST.groupby(["table", "group"]).size().unstack(0).fillna(0).astype(int)
            .reindex(columns=FREQS))
display(role_tbl)

SPLIT = {k: pd.Timestamp(v) for k, v in CONFIG["SPLIT"].items()}


def partition_of(ts: pd.Series) -> pd.Series:
    # Chronological partition of a target bucket, decided only by its start timestamp.
    return pd.Series(np.select([ts <= SPLIT["train_end"],
                                (ts >= SPLIT["val_start"]) & (ts <= SPLIT["val_end"]),
                                ts >= SPLIT["test_start"]],
                               ["train", "validation", "test"], default="gap"), index=ts.index)


avail = []
for f, t in TABLES.items():
    lab = t[t["is_observed"] & t["target_count"].notna()]
    part = partition_of(lab["bucket_start"]).value_counts()
    avail.append({"table": f, **{p: int(part.get(p, 0)) for p in ["train", "validation", "test"]},
                  "labelled rows": len(lab)})
avail = pd.DataFrame(avail).set_index("table")
need = CONFIG["MIN_LABELLED_ROWS"]
avail["usable"] = (avail["train"] >= need["train"]) & (avail["validation"] >= need["validation"])
display(avail)

usable = [f for f in CONFIG["FREQ_PREFERENCE"] if avail.loc[f, "usable"]]
assert usable, "No feature table has enough labelled rows in the training window; nothing can be trained."
FREQ = usable[0]
DF = TABLES[FREQ].sort_values(["h3_cell", "bucket_start"]).reset_index(drop=True)
MAN = MANIFEST[MANIFEST["table"] == FREQ].set_index("column")
show_md(f"**Selected granularity: `{FREQ}`**, the finest table that satisfies the split. "
        + "; ".join(f"`{f}` rejected: {avail.loc[f, 'train']} train / {avail.loc[f, 'validation']} validation "
                    f"labelled rows" for f in CONFIG["FREQ_PREFERENCE"] if f != FREQ and not avail.loc[f, "usable"]))

roles = {g: list(MAN.index[MAN["group"] == g]) for g in MAN["group"].unique()}
pd.DataFrame({"n_columns": {g: len(c) for g, c in roles.items()},
              "examples": {g: ", ".join(c[:4]) + (" …" if len(c) > 4 else "") for g, c in roles.items()}})
""")
md(r"""
**Identified columns (yearly table):**
* **H3 cell id**: `h3_cell` (res 5). **Time bucket**: `bucket_start` / `bucket_end` (calendar year).
* **Crime count**: `target_count`, plus per-category `target_<category>` columns. These are same-period
  values, so they are **targets, never predictors**.
* **Lag, rolling and historical features**: `feat_lag*`, `feat_roll*`, `feat_expanding_mean`, `feat_trend_*`,
  per-category lag-1 counts and shares. All were built with `shift(1)`, so a row's features use only
  earlier buckets. This is re-verified in Section 9.
* **Spatial neighbourhood**: `feat_nbr_*` (lagged k-ring sums and means), `feat_n_active_neighbors`,
  `feat_dist_nearest_active_km`. **Location identifiers**: `feat_cell_lat/lon`, `feat_h3_parent_r3/r4`.
* **Temporal / time identifiers**: `feat_year`, `feat_years_since_start`, `feat_bucket_index`, `feat_era`.
* **Meta**: `is_observed` (the bucket was published), `coverage_fraction`. Notebook 02 created no risk-class
  target, so it is built here.
""")

# 5 ==========================================================================================
md(r"""
## 5. Prediction horizon definition

The required order of preference was next-day, then next-week. Section 4 shows that the daily and weekly
tables (news, Nov 2026 only) have **no labelled rows before 2026**, so no model could be trained on them under
the required split. The horizon is therefore **one bucket of the selected table**, which is **next year**,
and `CONFIG["HORIZON_STEPS"]` makes it configurable.

For horizon *H*, target bucket *t* takes its features from row *t − H + 1*. That row's features use only
buckets ≤ *t − H*, because notebook 02 lagged every feature by one bucket.
""")
code(r"""
H = CONFIG["HORIZON_STEPS"]
assert H >= 1
# The grid must be continuous (one row per cell per bucket) for row shifting to mean "H buckets earlier".
# Checked against the ACTUAL bucket dates, not against cumcount-style indices (which can never fail): every cell must
# have exactly the expected sequence of bucket starts, and feat_bucket_index must equal the position in that sequence.
_STEP = {"yearly": pd.DateOffset(years=1), "monthly": pd.DateOffset(months=1), "weekly": pd.Timedelta(days=7),
         "daily": pd.Timedelta(days=1)}[FREQ]
_expected, _cur = [], DF["bucket_start"].min()
while _cur <= DF["bucket_start"].max():
    _expected.append(_cur)
    _cur = _cur + _STEP
_expected = pd.DatetimeIndex(_expected)
_bad = [c for c, g in DF.groupby("h3_cell")
        if not (pd.DatetimeIndex(g.sort_values("bucket_start")["bucket_start"]).equals(_expected)
                and (g.sort_values("bucket_start")["feat_bucket_index"].to_numpy()
                     == g.sort_values("bucket_start")["feat_bucket_index"].iloc[0] + np.arange(len(_expected))).all())]
assert not _bad, f"feature grid has missing or misplaced buckets for cells: {_bad}"
print(f"grid continuity OK: {DF['h3_cell'].nunique()} cells x {len(_expected)} {FREQ} buckets "
      f"({_expected.min().date()} to {_expected.max().date()}); unpublished buckets are present but flagged is_observed=False")

FEAT_ALL = [c for c in DF.columns if c.startswith("feat_")]
TGT_ALL = [c for c in DF.columns if c.startswith("target_")]
feat_src = DF.groupby("h3_cell")[FEAT_ALL].shift(H - 1) if H > 1 else DF[FEAT_ALL]
step = {"yearly": "year", "monthly": "month", "weekly": "week", "daily": "day"}[FREQ]
pd.DataFrame({"value": {
    "Prediction unit": f"H3 cell (res {PRIMARY_RES}) × future {step}",
    "Observation period (features)": f"all buckets up to and including t − {H}",
    "Feature availability cutoff": f"end of bucket t − {H} (e.g. 31 Dec {2023 - H + 1} for target year 2024)",
    "Prediction period / target window": f"bucket t, one full {step}",
    "Target variable": "risk class (Low / Medium / High) of the cell's recorded crime count in bucket t",
    "Horizon": f"{H} {step}(s) ahead"}})
""")

# 6 ==========================================================================================
md(r"""
## 6. Risk score methodology

The risk score must be in [0, 1], fitted on **training-period data only**, and mean something that can be
stated mathematically. First, the properties of the counts that decide which score is defensible:
""")
code(r"""
obs = DF[DF["is_observed"] & DF["target_count"].notna()].copy()
obs["year"] = obs["bucket_start"].dt.year
obs["cell_name"] = obs["h3_cell"].map(CELL_NAME)
fig, axes = plt.subplots(1, 3, figsize=(17, 4.6))
sns.histplot(np.log10(obs["target_count"]), bins=30, ax=axes[0], color="#3A6EA5")
axes[0].set(title="Cell-year crime counts (log10)", xlabel="log10(recorded cases)", ylabel="cell-years")
order = obs.groupby("cell_name")["target_count"].median().sort_values().index
sns.boxplot(data=obs, y="cell_name", x="target_count", order=order, ax=axes[1], color="#9BB7D4", fliersize=3)
axes[1].set(xscale="log", title="Geographic differences: counts per cell", xlabel="recorded cases (log)", ylabel="")
tot = obs.groupby("year")["target_count"].sum()
axes[2].plot(tot.index, tot.values / 1e3, marker="o", color="#C8423B")
axes[2].set(title="Temporal differences: statewide total", xlabel="year", ylabel="thousand cases")
fig.tight_layout()
save(fig, "crime_count_distribution")

diag = pd.DataFrame({"value": {
    "labelled cell-years": len(obs),
    "zero counts": int((obs["target_count"] == 0).sum()),
    "max / min cell median count": round(obs.groupby("h3_cell")["target_count"].median().max()
                                         / obs.groupby("h3_cell")["target_count"].median().min(), 1),
    "statewide total, first vs last labelled year": f"{tot.iloc[0]:,.0f} → {tot.iloc[-1]:,.0f}",
    "unpublished years (gaps)": ", ".join(str(y) for y in sorted(set(range(DF['bucket_start'].dt.year.min(),
                                           DF['bucket_start'].dt.year.max() + 1)) - set(obs['year'])))}})
diag
""")
md(r"""
**What this means for the score:**

1. **No sparsity.** No cell-year has zero cases, so a "probability of any crime" target would be 1 everywhere.
2. **Geography dominates the raw counts.** The largest cell has many times the cases of the smallest. Each cell
   stands for a whole district, and there is **no population denominator** in the project data, so raw counts
   mostly measure district size.
3. **Strong upward trend and structural breaks** (district reorganisation around 2016–2017, the BNS law change
   in 2024, unpublished years). A fixed absolute scale fitted on 2001–2022 puts almost every later cell-year
   into High.

**Candidate scores** (all fitted on the training period only):

| Candidate | Definition | Verdict |
|---|---|---|
| Min–max scaling of counts | (y − min)/(max − min) | Rejected: one extreme cell sets the scale and later years go above 1 |
| Probability of exceeding a threshold | P(Y_t > c \| history) | Rejected: needs a predictive distribution per cell, and there are only ~20 points per cell. Probabilities would be invented, not estimated |
| **A. Absolute intensity percentile** | s = F̂_train(y_t), the training-period empirical CDF of cell-year counts | Kept as a comparison. It measures absolute volume and mostly encodes district size |
| **B. Baseline-relative growth percentile** | g_t = ln(y_t / b_t) / Δ_t, s = F̂_train(g_t) | **Primary** |

**Definition of B.** *b_t* is the cell's mean recorded count over the published buckets in
[t − H − W + 1, t − H] (W = `BASELINE_WINDOW`). These are only buckets available at the feature cutoff.
Δ_t is the time from the centre of those buckets to *t*, which annualises the change across reporting gaps.
*g_t* is the cell's annualised log growth over its own recent baseline. F̂_train is the empirical CDF of
*g* over **training-period cell-years only**, and s = (number of reference cell-years with g ≤ g_t) / n_ref.
So s ∈ [0, 1] by construction. **The reference is refitted for every evaluation:** for a rolling-origin fold with
target year *v* it uses only target years < *v*; for the final models (and for validation and test rows) it uses
the training partition only. Reusing one reference fitted on 2002–2022 for the folds would leak the held-out
years into their own labels.

**Coverage breaks.** The official counts change coverage in 2017 (SLL added to IPC) and in 2024 (IPC replaced by BNS,
SLL roughly doubled), see `docs/adr/0009-official-counting-fix.md`. Growth across such a break compares different
coverage, so *b_t* only uses published buckets of the **same era** as the target (`CONFIG["ERAS"]`). A target whose
baseline window holds no same-era bucket (2017 and 2024) gets no label. It is listed in the "rows without a label"
table and never filled. **Zero counts:** growth is undefined if the target count or the baseline is 0, so such rows
are also left unlabelled and listed (no ±inf or NaN ever reaches the ECDF).

**Interpretation.** s = 0.8 means the cell's growth over its own baseline was higher than 80 % of
training-period cell-years. It is **relative risk** ("this area is rising unusually fast compared with its own
history"). It is **not** absolute intensity and **not** a calibrated probability. For early detection this is
the meaningful question, because it compares each district with itself and does not need the missing
population data.
""")

# 7 ==========================================================================================
md(r"""
## 7. Target creation and label assignment

Boundaries: **Low: s ≤ 0.35; Medium: 0.35 < s ≤ 0.70; High: s > 0.70**. These are closed and half-open
intervals with no gaps and no overlaps, and the edge values are checked by assertion.
""")
code(r"""
LO, HI = CONFIG["THRESHOLDS"]
W = CONFIG["BASELINE_WINDOW"]


def label_from_score(s: np.ndarray) -> np.ndarray:
    s = np.asarray(s, dtype=float)
    assert np.all((s >= 0) & (s <= 1)), "risk score outside [0, 1]"
    return np.select([s <= LO, s <= HI], ["Low", "Medium"], default="High")


edge = label_from_score([0.0, 0.35, 0.3500001, 0.70, 0.7000001, 1.0])
assert list(edge) == ["Low", "Low", "Medium", "Medium", "High", "High"], edge

ERAS = CONFIG["ERAS"]


def era_of(year: int) -> int:
    for k, (lo_y, hi_y) in enumerate(ERAS):
        if lo_y <= year <= hi_y:
            return k
    return -1


# Per-row baseline from information available at the cutoff (buckets t-H-W+1 .. t-H, published only).
# Only buckets of the SAME coverage era as the target are used (see ERAS); the number dropped is recorded.
rows = []
for cell, g in DF.groupby("h3_cell"):
    g = g.set_index("feat_bucket_index")
    yr = g["bucket_start"].dt.year
    for idx, r in g.iterrows():
        natural = [i for i in range(idx - H - W + 1, idx - H + 1) if i in g.index and g.loc[i, "is_observed"]]
        win = [i for i in natural if era_of(yr[i]) == era_of(yr[idx])]
        base = float(np.mean([g.loc[i, "target_count"] for i in win])) if win else np.nan
        delta = (idx - np.mean(win)) if win else np.nan
        rows.append({"h3_cell": cell, "feat_bucket_index": idx,
                     "baseline": base, "baseline_buckets": len(win), "delta": delta,
                     "n_cross_era_dropped": len(natural) - len(win),
                     "max_baseline_index": max(win) if win else np.nan})
BASE = pd.DataFrame(rows)
FRAME = DF.merge(BASE, on=["h3_cell", "feat_bucket_index"], how="left", validate="one_to_one")
FRAME["target_year"] = FRAME["bucket_start"].dt.year
FRAME["cell_name"] = FRAME["h3_cell"].map(CELL_NAME)
FRAME["partition"] = partition_of(FRAME["bucket_start"])
# growth = ln(y / b) / delta, defined only for positive counts (zero-count guard: no -inf / +inf / NaN into the ECDF)
_positive = (FRAME["target_count"] > 0) & (FRAME["baseline"] > 0)
FRAME["growth"] = np.where(_positive, np.log(FRAME["target_count"].where(_positive) / FRAME["baseline"].where(_positive))
                           / FRAME["delta"], np.nan)

# Why a row has no label (never dropped silently).
reason = np.select([~FRAME["is_observed"] | FRAME["target_count"].isna(),
                    FRAME["baseline"].isna() & (FRAME["n_cross_era_dropped"] > 0),
                    FRAME["baseline"].isna(),
                    ~_positive],
                   ["target bucket not published",
                    "baseline window only holds buckets from another coverage era (coverage break)",
                    "no published history in the baseline window",
                    "zero count in target or baseline: growth undefined"], default="")
drop_log = pd.Series(reason[reason != ""]).value_counts().rename("rows without a label").to_frame()
display(drop_log)
LAB = FRAME[reason == ""].copy()
assert np.isfinite(LAB["growth"]).all(), "non-finite growth reached the label step"
assert (LAB["target_count"] > 0).all() and (LAB["baseline"] > 0).all()
n_era_cross = int((LAB["n_cross_era_dropped"] > 0).sum())
assert all(era_of(LAB.loc[i, "target_year"]) >= 0 for i in LAB.index)

SRC_COL = {"baseline_growth": "growth", "absolute_intensity": "target_count"}
train_mask = LAB["partition"] == "train"
# FINAL reference: training partition only. Used for the final models, validation and test labels.
REF = {m: np.sort(LAB.loc[train_mask, c].to_numpy()) for m, c in SRC_COL.items()}
REF_META = {"fitted_on": "train", "n": int(train_mask.sum()),
            "years": [int(LAB.loc[train_mask, "target_year"].min()), int(LAB.loc[train_mask, "target_year"].max())]}


def ecdf_score(x, ref) -> np.ndarray:
    return np.searchsorted(ref, np.asarray(x, dtype=float), side="right") / len(ref)


for m, c in SRC_COL.items():
    LAB[f"score_{m}"] = ecdf_score(LAB[c], REF[m])
    LAB[f"label_{m}"] = label_from_score(LAB[f"score_{m}"])

METHOD = CONFIG["RISK_METHOD"]
LAB["risk_score_final"] = LAB[f"score_{METHOD}"]
LAB["risk_label_final"] = LAB[f"label_{METHOD}"]
LAB["y_final"] = LAB["risk_label_final"].map(LABEL_TO_INT).astype(int)


def fold_ref_labels(v: int):
    # Reference fitted ONLY on training-partition target years < v. Returns (sorted reference, scores of every
    # training row with target year <= v, reference years).
    tr_rows = LAB[train_mask & (LAB["target_year"] < v)]
    ref = np.sort(tr_rows[SRC_COL[METHOD]].to_numpy())
    rows_v = LAB[train_mask & (LAB["target_year"] <= v)]
    return ref, pd.Series(ecdf_score(rows_v[SRC_COL[METHOD]], ref), index=rows_v.index), tr_rows["target_year"]


# "As-of" labels (risk_score / risk_label / y): the label a row gets when it is predicted. For a rolling-origin
# CV year v that is the ECDF of years < v. Rows outside the CV years use the final reference. The evaluation
# tables (backtest rows) therefore never use a threshold that has seen their own year.
LAB["risk_score"] = LAB["risk_score_final"]
FOLD_REF_META = {}
for v in CONFIG["CV_VAL_YEARS"]:
    ref, sc, ref_years = fold_ref_labels(v)
    if len(ref) == 0:
        continue
    in_v = LAB.index[train_mask & (LAB["target_year"] == v)]
    LAB.loc[in_v, "risk_score"] = sc.loc[in_v]
    FOLD_REF_META[v] = {"ref_years_min": int(ref_years.min()), "ref_years_max": int(ref_years.max()), "n_ref": int(len(ref))}
LAB["risk_label"] = label_from_score(LAB["risk_score"])
LAB["y"] = LAB["risk_label"].map(LABEL_TO_INT).astype(int)
assert LAB["risk_score"].between(0, 1).all()
show_md(f"Risk method **`{METHOD}`**. Final reference distribution fitted on **{REF_META['n']} training cell-years "
        f"({REF_META['years'][0]}–{REF_META['years'][1]})**. Labelled rows: **{len(LAB)}**, "
        f"of which {(~train_mask).sum()} are outside the training period. Coverage-break rule: baseline buckets from "
        f"another era are never used; {int(drop_log.loc[drop_log.index.str.contains('coverage break'), 'rows without a label'].sum())} "
        f"cell-years have no same-era baseline and are unlabelled. Each CV fold uses its own reference "
        f"(years < fold year): {FOLD_REF_META}.")
LAB[["h3_cell", "cell_name", "target_year", "partition", "target_count", "baseline", "delta", "growth",
     "risk_score_final", "risk_label_final", "risk_score", "risk_label"]].head(8)
""")

# 8 ==========================================================================================
md(r"""
## 8. Target distribution analysis

Label balance, how labels vary by area and by year, and a comparison of the two candidate scores. Cramér's V
between label and cell measures how much of the label is just "which district it is". These descriptive tables use
the **final** reference (training partition only). The per-fold labels used inside cross-validation are tabulated in
Section 10.
""")
code(r"""
def cramers_v(a, b) -> float:
    ct = pd.crosstab(a, b).to_numpy()
    if min(ct.shape) < 2:
        return np.nan
    n = ct.sum()
    exp = ct.sum(1, keepdims=True) @ ct.sum(0, keepdims=True) / n
    chi2 = ((ct - exp) ** 2 / exp).sum()
    return float(np.sqrt(chi2 / (n * (min(ct.shape) - 1))))


cand = []
for m in REF:
    for part, g in LAB.groupby("partition"):
        vc = g[f"label_{m}"].value_counts()
        cand.append({"method": m, "partition": part, **{c: int(vc.get(c, 0)) for c in CLASSES},
                     "V(label, cell)": round(cramers_v(g[f"label_{m}"], g["h3_cell"]), 2),
                     "V(label, year)": round(cramers_v(g[f"label_{m}"], g["target_year"]), 2)})
cand = pd.DataFrame(cand)
display(cand)

imb = LAB.groupby("partition")["risk_label_final"].value_counts().unstack().reindex(columns=CLASSES).fillna(0).astype(int)
imb["majority / minority"] = (imb[CLASSES].max(axis=1) / imb[CLASSES].replace(0, np.nan).min(axis=1)).round(2)
display(imb)

fig, axes = plt.subplots(1, 3, figsize=(17, 4.4))
sns.histplot(LAB, x="risk_score_final", hue="partition", bins=20, multiple="stack", ax=axes[0],
             palette={"train": "#9BB7D4", "validation": "#E0A030", "test": "#C8423B"})
for v in (LO, HI):
    axes[0].axvline(v, ls="--", color="k", lw=1)
axes[0].set(title="Risk score distribution (thresholds dashed)", xlabel="risk score s")
(imb[CLASSES].T / imb[CLASSES].sum(axis=1)).T.plot.bar(stacked=True, ax=axes[1], color=[CLASS_COLORS[c] for c in CLASSES], rot=0)
axes[1].set(title="Label share by partition", ylabel="share", xlabel="")
axes[1].legend(title="", bbox_to_anchor=(1, 1))
share = LAB.groupby("target_year")["risk_label_final"].value_counts(normalize=True).unstack().reindex(columns=CLASSES).fillna(0)
share.plot.area(ax=axes[2], color=[CLASS_COLORS[c] for c in CLASSES], alpha=0.85, lw=0)
axes[2].axvline(2023.5, color="k", ls=":")
axes[2].set(title="Label share by target year (dotted: train | validation)", xlabel="year", ylabel="share")
axes[2].legend(title="", loc="lower left")
fig.tight_layout()
save(fig, "target_label_distribution")

fig, ax = plt.subplots(figsize=(15, 4.4))
grid = LAB.pivot(index="cell_name", columns="target_year", values="y_final")
sns.heatmap(grid, cmap=sns.color_palette([CLASS_COLORS[c] for c in CLASSES], as_cmap=True), cbar=False,
            linewidths=0.5, linecolor="white", vmin=0, vmax=2, ax=ax)
ax.set(title="Risk label per cell and year (green Low · amber Medium · red High; blank = no label)",
       xlabel="target year", ylabel="")
save(fig, "risk_label_heatmap")
""")
code(r"""
DISTRICTS = gpd.read_file(GEOJSON)
if DISTRICTS.crs is None or DISTRICTS.crs.to_epsg() != 4326:
    DISTRICTS = DISTRICTS.set_crs(4326) if DISTRICTS.crs is None else DISTRICTS.to_crs(4326)
CELLS = sorted(DF["h3_cell"].unique())
HEX = gpd.GeoDataFrame({"h3_cell": CELLS},
                       geometry=[Polygon([(lng, lat) for lat, lng in h3.cell_to_boundary(c)]) for c in CELLS], crs=4326)
HEX["cell_name"] = HEX["h3_cell"].map(CELL_NAME)


LABEL_OFFSET = {"Hyderabad": (26, -14)}  # Hyderabad and Ranga Reddy cells are adjacent; keep labels apart


def hexmap(ax, values: pd.Series, title: str, cmap="viridis", fmt="{:.2f}", vmin=None, vmax=None, mask=None):
    # Draw district outlines plus the H3 cells coloured by `values` (index = h3_cell); masked cells are hatched.
    DISTRICTS.boundary.plot(ax=ax, color="#999999", lw=0.6)
    g = HEX.merge(values.rename("v"), left_on="h3_cell", right_index=True, how="left")
    hidden = g["h3_cell"].isin(mask) if mask is not None else pd.Series(False, index=g.index)
    shown, blank = g.loc[~hidden & g["v"].notna()], g.loc[hidden | g["v"].isna()]
    if len(shown):
        shown.plot(ax=ax, column="v", cmap=cmap, legend=True, vmin=vmin, vmax=vmax, edgecolor="k", lw=0.8,
                   legend_kwds={"shrink": 0.6})
    if len(blank):
        blank.plot(ax=ax, color="#EEEEEE", edgecolor="k", hatch="///", lw=0.8)
    for _, r in g.iterrows():
        c = r.geometry.centroid
        txt = "n<min" if hidden.loc[_] else ("–" if pd.isna(r["v"]) else fmt.format(r["v"]))
        ax.annotate(f"{r['cell_name']}\n{txt}", (c.x, c.y), ha="center", va="center", fontsize=7.5,
                    xytext=LABEL_OFFSET.get(r["cell_name"], (0, 14)), textcoords="offset points",
                    bbox=dict(boxstyle="round,pad=0.15", fc="white", alpha=0.75, lw=0))
    ax.set(title=title, xlabel="", ylabel="")
    ax.set_axis_off()


fig, axes = plt.subplots(1, 2, figsize=(15, 6.5))
hexmap(axes[0], LAB[LAB.partition == "train"].groupby("h3_cell")["risk_score_final"].mean(),
       "Mean risk score, training period", cmap="RdYlGn_r", vmin=0, vmax=1)
hexmap(axes[1], LAB[LAB.partition == "train"].groupby("h3_cell")["y_final"].apply(lambda s: (s == HIGH).mean()),
       "Share of High-risk years, training period", cmap="Reds", vmin=0, vmax=1)
fig.suptitle("Geographic risk distribution (H3 res 5 cells over district boundaries)", fontweight="bold")
save(fig, "geographic_risk_distribution")
""")
md(r"""
**Reading the comparison.** Read the Cramér's V columns above: the *absolute intensity* score ties labels to the
district (a large V with the cell means "which district" explains the label), and a trend in counts pushes later years
into High. The *baseline-growth* score is balanced on the training partition by construction (it is an ECDF of the
same rows) and its labels depend on the year more than on the district. Any imbalance in validation or test rows is a
distribution shift, not something to correct: re-fitting thresholds on validation data is not allowed.
""")

# 9 ==========================================================================================
md(r"""
## 9. Feature selection and leakage audit

**Excluded from the predictor matrix, with reasons:**
* `target_*`: same-period counts, which is direct leakage.
* `h3_cell`, `bucket_*`, `freq`, `is_observed`, `coverage_fraction`: identifiers and meta. They stay in the
  frame for grouping only.
* **Time identifiers** (`feat_year`, `feat_years_since_start`, `feat_bucket_index`): trees cannot extrapolate
  beyond the training years, and these would let the model memorise year-level label shares.
* **Location identifiers** (`feat_cell_lat/lon`, `feat_h3_parent_r3/r4`, `feat_cell_area_km2`): with 10 cells
  these act as cell IDs and invite per-cell memorisation. This is set by `USE_LOCATION_IDS` and tested by
  ablation in Section 28.
* Features that are **constant or fully missing in training**, such as `feat_era`, which is "IPC" in all
  training years and changes exactly at validation, so it carries no learnable information.

* **Static spatial-context features** (`feat_n_active_neighbors`, `feat_dist_nearest_active_km`): each is one
  constant per cell, so with 10 cells they identify the cell exactly and act as cell IDs. They are excluded.

Kept: lagged and rolling history, per-category history and lagged neighbour features. The automated checks
follow.
""")
code(r"""
TIME_IDS = ["feat_year", "feat_years_since_start", "feat_bucket_index"]
LOC_IDS = ["feat_cell_lat", "feat_cell_lon", "feat_h3_parent_r3", "feat_h3_parent_r4", "feat_cell_area_km2"]
STATIC_SPATIAL = ["feat_n_active_neighbors", "feat_dist_nearest_active_km"]   # constant per cell = a cell ID
for c in FEAT_ALL:
    LAB[c] = feat_src.loc[LAB.index, c].to_numpy() if H > 1 else LAB[c]

tr = LAB[LAB["partition"] == "train"]
excluded = {c: "time identifier" for c in TIME_IDS if c in FEAT_ALL}
if not CONFIG["USE_LOCATION_IDS"]:
    excluded.update({c: "location identifier" for c in LOC_IDS if c in FEAT_ALL})
excluded.update({c: "static per-cell value: acts as a cell ID" for c in STATIC_SPATIAL if c in FEAT_ALL})
for c in FEAT_ALL:
    if c in excluded:
        continue
    if not pd.api.types.is_numeric_dtype(LAB[c]):
        excluded[c] = "non-numeric (would need encoding)"
    elif tr[c].notna().sum() == 0:
        excluded[c] = "all missing in training"
    elif tr[c].nunique(dropna=True) <= 1:
        excluded[c] = "constant in training"
FEATURES = [c for c in FEAT_ALL if c not in excluded]
GROUP = {c: MAN.loc[c, "group"] for c in FEAT_ALL}
display(pd.Series(excluded, name="reason").rename_axis("excluded feature").to_frame())
print(f"{len(FEATURES)} predictors kept:", pd.Series([GROUP[c] for c in FEATURES]).value_counts().to_dict())
""")
code(r"""
CHECKS = []


def check(name: str, ok: bool, detail: str = "") -> None:
    CHECKS.append({"check": name, "result": "PASS" if ok else "FAIL", "detail": detail})


bad = [c for c in FEATURES if c.startswith("target_") or c in ("h3_cell", "bucket_start", "bucket_end", "freq",
                                                             "is_observed", "coverage_fraction", "risk_score",
                                                             "risk_label", "y", "growth", "baseline")]
check("No target, label, score or identifier column in predictors", not bad, ", ".join(bad) or f"{len(FEATURES)} predictors")
check("Time identifiers excluded", not set(TIME_IDS) & set(FEATURES))
check("Location identifiers excluded", CONFIG["USE_LOCATION_IDS"] or not set(LOC_IDS) & set(FEATURES))
check("Static per-cell spatial features excluded", not set(STATIC_SPATIAL) & set(FEATURES))
_within_cell = DF.groupby("h3_cell")[[c for c in FEATURES if c.startswith("feat_")]].nunique(dropna=True).max()
check("No predictor is constant within every cell (would act as a cell ID)",
      bool((DF.groupby("h3_cell")[FEATURES].nunique(dropna=True).max() > 1).all()),
      ", ".join(DF.groupby("h3_cell")[FEATURES].nunique(dropna=True).max().loc[lambda x: x <= 1].index) or f"{len(FEATURES)} predictors vary over time")
check("Growth is finite for every labelled row (zero-count guard)", bool(np.isfinite(LAB["growth"]).all()))
check("Baseline buckets share the target's coverage era",
      bool(all(era_of(LAB.loc[i, "target_year"]) == era_of(DF.loc[DF["feat_bucket_index"] == mb, "bucket_start"].dt.year.iloc[0])
               for i, mb in zip(LAB.index, LAB["max_baseline_index"].fillna(LAB["feat_bucket_index"])))),
      "ERAS " + str(CONFIG["ERAS"]))
check("Every CV-fold reference uses only target years before the fold year",
      all(m["ref_years_max"] < v for v, m in FOLD_REF_META.items()), str(FOLD_REF_META))

# Recompute the history features from the raw target series and compare (alignment / cutoff check).
G = DF.set_index(["h3_cell", "feat_bucket_index"])["target_count"].where(DF.set_index(["h3_cell", "feat_bucket_index"])["is_observed"])
G = G.unstack(0).sort_index()
rec = {"feat_lag1_count": G.shift(1), "feat_lag2_count": G.shift(2), "feat_lag3_count": G.shift(3),
       "feat_roll3_mean": G.shift(1).rolling(3, min_periods=1).mean(),
       "feat_roll5_max": G.shift(1).rolling(5, min_periods=1).max(),
       "feat_expanding_mean": G.shift(1).expanding().mean()}
for f, mat in rec.items():
    s = mat.stack(future_stack=True).rename("rec").reset_index().rename(columns={"level_1": "h3_cell"})
    s.columns = ["feat_bucket_index", "h3_cell", "rec"]
    m = DF[["h3_cell", "feat_bucket_index", f]].merge(s, on=["h3_cell", "feat_bucket_index"])
    both = m[f].notna() & m["rec"].notna()
    ok = np.allclose(m.loc[both, f], m.loc[both, "rec"]) and (m[f].isna() == m["rec"].isna()).all()
    check(f"{f} uses only buckets < t (recomputed)", ok, f"{both.sum()} values compared")

# Neighbour features: sum of k-ring neighbours' counts in the previous bucket.
active = set(CELLS)
nbrs = {c: [n for n in h3.grid_disk(c, NEIGHBOR_K) if n != c and n in active] for c in CELLS}
prev = G.shift(1)
exp_sum = pd.DataFrame({c: prev[nbrs[c]].sum(axis=1, min_count=1) if nbrs[c] else np.nan for c in CELLS})
s = exp_sum.stack(future_stack=True).rename("rec").reset_index()
s.columns = ["feat_bucket_index", "h3_cell", "rec"]
m = DF[["h3_cell", "feat_bucket_index", "feat_nbr_lag1_sum"]].merge(s, on=["h3_cell", "feat_bucket_index"])
both = m["feat_nbr_lag1_sum"].notna() & m["rec"].notna()
check("Neighbour sum uses previous-bucket neighbour counts only", bool(np.allclose(m.loc[both, "feat_nbr_lag1_sum"],
      m.loc[both, "rec"])), f"{both.sum()} values compared, k={NEIGHBOR_K}")

# No predictor reveals the same-period target.
eq = {c: float((LAB[c] == LAB["target_count"]).mean()) for c in FEATURES}
rho = {c: abs(spearmanr(LAB[c], LAB["risk_score"], nan_policy="omit")[0]) for c in FEATURES if LAB[c].notna().sum() > 10}
check("No predictor equals the same-period count", max(eq.values()) < 0.01, f"max equality share {max(eq.values()):.3f}")
check("No predictor is a near-copy of the risk score (|ρ| < 0.95)", max(rho.values()) < 0.95,
      f"max |ρ| = {max(rho.values()):.2f} ({max(rho, key=rho.get)})")

# Target construction.
check("Baseline uses only buckets <= t-H", bool((LAB["max_baseline_index"] <= LAB["feat_bucket_index"] - H).all()))
check("Final risk-score reference fitted on training rows only",
      REF_META["fitted_on"] == "train" and REF_META["years"][1] <= SPLIT["train_end"].year and REF_META["n"] == int((LAB.partition == "train").sum()),
      f"n={REF_META['n']}, years {REF_META['years']}")
check("Thresholds fixed in CONFIG, not fitted on any data", True, f"{CONFIG['THRESHOLDS']}")

# Split integrity.
key = LAB[["h3_cell", "bucket_start"]]
check("No duplicate (cell, bucket) rows", not key.duplicated().any())
p_rng = LAB.groupby("partition")["bucket_start"].agg(["min", "max"])
order_ok = all(p_rng.loc[a, "max"] < p_rng.loc[b, "min"] for a, b in [("train", "validation"), ("validation", "test")]
               if a in p_rng.index and b in p_rng.index)
check("Partitions are chronological and non-overlapping", order_ok, "; ".join(f"{p}: {r['min'].date()}–{r['max'].date()}" for p, r in p_rng.iterrows()))
check("Split decided by timestamps (no random sampling)", True, "partition_of() uses bucket_start only")
check("No learned preprocessing (scaler / imputer / encoder)", True,
      "tree models use raw values and native missing-value handling; class weights come from training labels")
LEAK = pd.DataFrame(CHECKS)
display(LEAK)
assert (LEAK["result"] == "PASS").all(), "leakage audit failed"
""")

# 10 =========================================================================================
md(r"""
## 10. Chronological data splitting

The required split is used unchanged: **train ≤ 2023 · validation 2024–2025 · test 2026**. Lag features were
computed on the full chronological grid **before** partitioning, as required. Each row's lags look only
backwards, so validation rows may use training-period history and nothing flows the other way.

Validation has at most one published year (2024), so **hyperparameters are tuned with rolling-origin
cross-validation inside the training period**. For each fold year *v* in 2018–2022, a model is trained on all
training rows with target year < *v* and scored on year *v*. **Labels are per fold:** the ECDF that turns growth
into Low / Medium / High is fitted on years < *v* only, and both the fold-train and the fold-validation rows are
labelled with it. If the validation window has labelled rows they serve as an untouched hold-out; **under the
coverage-break rule 2024 has none** (its baseline window holds only IPC-era years), and the table below says so.
""")
code(r"""
X_COLS = FEATURES
PART = {p: LAB[LAB["partition"] == p] for p in ["train", "validation", "test"]}
HAS_VALIDATION = len(PART["validation"]) > 0
span = []
for p in ["train", "validation", "test"]:
    lo = {"train": DF["bucket_start"].min(), "validation": SPLIT["val_start"], "test": SPLIT["test_start"]}[p]
    g = PART[p]
    hi = {"train": SPLIT["train_end"].date(), "validation": SPLIT["val_end"].date(),
          "test": g["bucket_end"].max().date() if len(g) else "latest available (no data)"}[p]
    span.append({"partition": p, "required window": f"{lo.date()} → {hi}",
                 "labelled rows": len(g), "cells": g["h3_cell"].nunique(),
                 "target years present": ", ".join(map(str, sorted(g["target_year"].unique()))) or "none",
                 **{c: int((g["risk_label_final"] == c).sum()) for c in CLASSES}})
SPAN = pd.DataFrame(span).set_index("partition")
display(SPAN)
TEST_AVAILABLE = len(PART["test"]) > 0
missing_years = [y for y in range(SPLIT["val_start"].year, SPLIT["val_end"].year + 1) if y not in set(PART["validation"]["target_year"])]
show_md(f"* Validation years with no labelled row: **{missing_years or 'none'}**"
        + (" (no hold-out: model comparison uses the rolling-origin backtest only)." if not HAS_VALIDATION else ".") + "\n"
        f"* Test partition: **{len(PART['test'])} labelled rows**. "
        + ("" if TEST_AVAILABLE else "The latest published official year is "
           f"{int(LAB['target_year'].max())}. No 2026 cell-year has an official count, and the 2026 news tables "
           "cannot be scored by a yearly model (different unit, horizon and features). **No test metrics will be "
           "reported, and none will be fabricated.**"))

FOLDS = []
for v in CONFIG["CV_VAL_YEARS"]:
    trn, val = PART["train"][PART["train"]["target_year"] < v], PART["train"][PART["train"]["target_year"] == v]
    if len(val) == 0 or len(trn) == 0:
        continue
    ref, sc, _ = fold_ref_labels(v)
    fy = pd.Series(label_from_score(sc.to_numpy()), index=sc.index).map(LABEL_TO_INT).astype(int)   # fold labels
    assert (fy.loc[val.index] == LAB.loc[val.index, "y"]).all(), "as-of labels disagree with the fold labels"
    complete = set(fy.loc[trn.index]) == {0, 1, 2}
    FOLDS.append({"year": v, "train_idx": trn.index, "val_idx": val.index, "complete": complete, "y": fy, "ref": ref})
display(pd.DataFrame([{"fold year": f["year"], "train rows": len(f["train_idx"]), "val rows": len(f["val_idx"]),
                       "all 3 classes in fold-train": f["complete"], "reference n": len(f["ref"]),
                       **{f"fold-train {c}": int((f["y"].loc[f["train_idx"]] == i).sum()) for i, c in enumerate(CLASSES)},
                       **{f"fold-val {c}": int((f["y"].loc[f["val_idx"]] == i).sum()) for i, c in enumerate(CLASSES)}}
                      for f in FOLDS]))
FOLDS = [f for f in FOLDS if f["complete"]]
assert FOLDS, "no usable rolling-origin fold"

fig, ax = plt.subplots(figsize=(13, 2.8))
for i, f in enumerate(FOLDS):
    ax.scatter(LAB.loc[f["train_idx"], "target_year"].unique(), [i] * LAB.loc[f["train_idx"], "target_year"].nunique(), color="#9BB7D4", s=30)
    ax.scatter([f["year"]], [i], color="#3A6EA5", s=60, marker="s")
yv = sorted(PART["validation"]["target_year"].unique())
if len(yv):
    ax.scatter(yv, [len(FOLDS)] * len(yv), color="#E0A030", s=60, marker="s")
ax.set_yticks(range(len(FOLDS) + 1), [f"CV fold {f['year']}" for f in FOLDS] + ["validation hold-out"])
ax.axvline(SPLIT["train_end"].year + 0.5, color="k", ls=":")
ax.set(title="Chronological design (light = fit, square = evaluate)", xlabel="target year")
save(fig, "chronological_split")
""")

# 11 =========================================================================================
md(r"""
## 11. Baseline analysis

Any useful model must beat simple rules that use the same information:
* **Majority class**: always predict the most common training label.
* **Persistence**: predict the cell's most recent label that was available at the cutoff. Backtest folds use that
  fold's own labels, so the baselines face exactly the same labels as the models.
* **Cell mode**: predict the cell's most frequent label over its history before the cutoff.
* **Momentum rule**: apply the score's own ECDF to the last observed annual growth. This is the ECDF fitted
  on training data, applied to information available before the target period.
""")
code(r"""
def metric_block(y, yhat, proba=None) -> dict:
    y, yhat = np.asarray(y), np.asarray(yhat)
    p, r, f, _ = precision_recall_fscore_support(y, yhat, labels=[0, 1, 2], average=None, zero_division=0)
    out = {"n": len(y), "accuracy": accuracy_score(y, yhat), "balanced_accuracy": balanced_accuracy_score(y, yhat),
           "macro_precision": precision_score(y, yhat, labels=[0, 1, 2], average="macro", zero_division=0),
           "macro_recall": recall_score(y, yhat, labels=[0, 1, 2], average="macro", zero_division=0),
           "macro_f1": f1_score(y, yhat, labels=[0, 1, 2], average="macro", zero_division=0),
           "weighted_precision": precision_score(y, yhat, labels=[0, 1, 2], average="weighted", zero_division=0),
           "weighted_recall": recall_score(y, yhat, labels=[0, 1, 2], average="weighted", zero_division=0),
           "weighted_f1": f1_score(y, yhat, labels=[0, 1, 2], average="weighted", zero_division=0),
           "cohen_kappa": cohen_kappa_score(y, yhat, labels=[0, 1, 2]) if len(set(y) | set(yhat)) > 1 else np.nan,
           "mcc": matthews_corrcoef(y, yhat) if len(set(y) | set(yhat)) > 1 else np.nan,
           "high_precision": p[HIGH], "high_recall": r[HIGH], "high_f1": f[HIGH],
           "log_loss": log_loss(y, np.clip(proba, 1e-6, 1), labels=[0, 1, 2]) if proba is not None else np.nan}
    return out


def prior_labels(df_idx, yser, ref) -> pd.DataFrame:
    # Baseline rules computed from labels/growth of buckets <= t-H of the same cell only. `yser` = labels under the
    # reference in force for this evaluation (fold reference for the backtest, final reference for validation).
    rows = []
    for i in df_idx:
        r = LAB.loc[i]
        hist = LAB[(LAB["h3_cell"] == r["h3_cell"]) & (LAB["feat_bucket_index"] <= r["feat_bucket_index"] - H)]
        hist = hist[hist.index.isin(yser.index)]
        last = hist.sort_values("feat_bucket_index").iloc[-1] if len(hist) else None
        rows.append({"idx": i,
                     "persistence": yser.loc[last.name] if last is not None else np.nan,
                     "cell_mode": yser.loc[hist.index].mode().iloc[0] if len(hist) else np.nan,
                     "momentum": LABEL_TO_INT[label_from_score(ecdf_score([last[SRC_COL[METHOD]]], ref))[0]]
                     if last is not None else np.nan})
    return pd.DataFrame(rows).set_index("idx")


# (eval rows, labels in force, reference in force, training rows) per evaluation unit
EVAL_UNITS = {"backtest": [(f["val_idx"], f["y"], f["ref"], f["train_idx"]) for f in FOLDS]}
if HAS_VALIDATION:
    EVAL_UNITS["validation"] = [(PART["validation"].index, LAB["y_final"], REF[METHOD], PART["train"].index)]
base_rows = []
for name, units in EVAL_UNITS.items():
    idx_all, y_true, parts = [], [], []
    for idx, yser, ref, tr_idx in units:
        pri = prior_labels(idx, yser, ref)
        majority = int(yser.loc[tr_idx].mode().iloc[0])
        parts.append(pd.DataFrame({"majority class": majority, **{k: pri[k] for k in ["persistence", "cell_mode", "momentum"]}}, index=idx))
        y_true.append(yser.loc[idx])
    P_ = pd.concat(parts)
    y_ = pd.concat(y_true)
    for rule in ["majority class", "persistence", "cell_mode", "momentum"]:
        yhat = P_[rule]
        ok = yhat.notna()
        if ok.sum() == 0:
            continue
        mb = metric_block(y_[ok], yhat[ok].astype(int))
        base_rows.append({"eval_set": name, "model": f"baseline: {rule}", "coverage": f"{ok.sum()}/{len(P_)}", **mb})
BASELINES = pd.DataFrame(base_rows)
BASELINES.round(3)[["eval_set", "model", "coverage", "accuracy", "balanced_accuracy", "macro_f1", "high_recall", "high_precision"]]
""")

# 12 / 13 ====================================================================================
md(r"""
## 12. Random Forest model

`RandomForestClassifier` with a fixed seed and scikit-learn's native missing-value support, so no imputation
is fitted. Class imbalance is handled through `class_weight` as a tuned option.

## 13. Random Forest tuning

A controlled grid of 72 configurations is scored by rolling-origin CV. The selection criterion is **mean
macro-F1 across folds**, with mean log loss as the tie-break. Macro-F1 weighs each risk class equally, so a
model cannot win by ignoring a minority class.
""")
code(r"""
def to_xy(idx, fold=None):
    # Labels: the fold's own labels inside cross-validation, the final (train-only) reference otherwise.
    ys = fold["y"] if (fold is not None and "y" in fold) else LAB["y_final"]
    return LAB.loc[idx, X_COLS], ys.loc[idx].to_numpy()


def full_proba(model, X) -> np.ndarray:
    # Probabilities for all 3 classes in fixed order, even if a class was absent in training.
    p = model.predict_proba(X)
    out = np.zeros((len(X), 3))
    out[:, model.classes_.astype(int)] = p
    return out


def grid_list(grid: dict) -> list[dict]:
    keys = list(grid)
    return [dict(zip(keys, v)) for v in itertools.product(*grid.values())]


def make_rf(params, n_jobs=-1):
    return RandomForestClassifier(**params, random_state=SEED, n_jobs=n_jobs)


def cv_eval(make, params, fit_kw=None, use_weights=False, early_pair=None):
    # early_pair = (make_early, make_fixed): XGBoost early stopping on an INNER chronological split. The latest
    # training year of the fold is held out to choose the number of trees; the fold's scored year is never used
    # for stopping. The model is then refitted on all fold-train rows with that fixed number of trees.
    scores, oof, extra = [], [], []
    for f in FOLDS:
        Xt, yt = to_xy(f["train_idx"], f)
        Xv, yv = to_xy(f["val_idx"], f)
        kw = {}
        if use_weights:
            kw["sample_weight"] = compute_sample_weight("balanced", yt)
        if early_pair is not None:
            yrs = LAB.loc[f["train_idx"], "target_year"].to_numpy()
            inner_tr, inner_ev = yrs < yrs.max(), yrs == yrs.max()
            kw_in = {"sample_weight": compute_sample_weight("balanced", yt[inner_tr])} if use_weights else {}
            m_in = early_pair[0](params)
            m_in.fit(Xt[inner_tr], yt[inner_tr], eval_set=[(Xt[inner_ev], yt[inner_ev])], verbose=False, **kw_in)
            best_it = int(m_in.best_iteration)
            m = early_pair[1](params, best_it + 1)
            m.fit(Xt, yt, **kw)
            extra.append(best_it)
        else:
            m = make(params)
            if fit_kw:
                kw.update(fit_kw(Xv, yv))
            m.fit(Xt, yt, **kw)
            extra.append(getattr(m, "best_iteration", None))
        proba = full_proba(m, Xv)
        yhat = proba.argmax(1)
        scores.append(metric_block(yv, yhat, proba))
        oof.append(pd.DataFrame(proba, index=f["val_idx"], columns=["p_low", "p_medium", "p_high"]).assign(fold=f["year"]))
    s = pd.DataFrame(scores)
    return s["macro_f1"].mean(), s["log_loss"].mean(), s["macro_f1"].std(), pd.concat(oof), extra


t0 = time.time()
rf_res = []
for params in grid_list(CONFIG["RF_GRID"]):
    f1m, ll, f1s, _, _ = cv_eval(make_rf, params)
    rf_res.append({**params, "cv_macro_f1": f1m, "cv_macro_f1_sd": f1s, "cv_log_loss": ll})
RF_SEARCH = pd.DataFrame(rf_res).sort_values(["cv_macro_f1", "cv_log_loss"], ascending=[False, True]).reset_index(drop=True)
RF_BEST = {k: (None if pd.isna(v) else v) if not isinstance(v, str) else v
           for k, v in RF_SEARCH.iloc[0][list(CONFIG["RF_GRID"])].to_dict().items()}
RF_BEST = {k: (int(v) if isinstance(v, (float, np.floating)) and float(v).is_integer() and k != "max_features" else v)
           for k, v in RF_BEST.items()}
print(f"{len(RF_SEARCH)} RF configurations in {time.time() - t0:.0f}s. Best: {RF_BEST}")
RF_SEARCH.head(8).round(3)
""")
code(r"""
_, _, _, RF_OOF, _ = cv_eval(make_rf, RF_BEST)
Xtr, ytr = to_xy(PART["train"].index)
rf_model = make_rf(RF_BEST).fit(Xtr, ytr)
fig, ax = plt.subplots(figsize=(11, 4))
piv = RF_SEARCH.pivot_table(index="max_depth", columns="min_samples_leaf", values="cv_macro_f1", aggfunc="max", dropna=False)
piv.index = [str(i) for i in piv.index]
sns.heatmap(piv, annot=True, fmt=".3f", cmap="Blues", ax=ax)
ax.set(title="Random Forest: best CV macro-F1 by max_depth × min_samples_leaf", xlabel="min_samples_leaf", ylabel="max_depth")
save(fig, "rf_tuning")
""")

# 14 / 15 ====================================================================================
md(r"""
## 14. XGBoost model

`XGBClassifier(objective="multi:softprob", num_class=3, eval_metric="mlogloss")`. Labels are mapped once and
consistently: Low = 0, Medium = 1, High = 2. Missing values use XGBoost's learned default branches, and the
seed is fixed.

## 15. XGBoost tuning

32 configurations are sampled with a fixed seed from the grid. In each CV fold **early stopping** uses an
**inner chronological split**: the latest year of the fold's training rows is held out to pick the number of
trees, then the model is refitted on all fold-train rows with that many trees. The fold's scored year is never
used for stopping, and neither is any validation or test year. The final number of trees is the median best
iteration across folds. Class imbalance is handled through `balanced_weights`, a tuned option that sets the
sample weights from the training labels.

The CV scores are still somewhat optimistic because the same folds choose the hyperparameters. The fixed-tree
re-score (Section 28, ablation row "chosen features") is the cleanest CV number.
""")
code(r"""
def make_xgb(params, n_estimators=None, early=True):
    p = {k: v for k, v in params.items() if k != "balanced_weights"}
    return xgb.XGBClassifier(objective="multi:softprob", num_class=3, eval_metric="mlogloss", tree_method="hist",
                             n_estimators=n_estimators or CONFIG["XGB_MAX_TREES"], random_state=SEED, n_jobs=4,
                             early_stopping_rounds=CONFIG["XGB_EARLY_STOP"] if early else None, verbosity=0, **p)


rng = np.random.default_rng(SEED)
all_xgb = grid_list(CONFIG["XGB_GRID"])
xgb_space = [all_xgb[i] for i in rng.choice(len(all_xgb), size=min(CONFIG["XGB_N_CONFIGS"], len(all_xgb)), replace=False)]
t0 = time.time()
xgb_res = []
for params in xgb_space:
    f1m, ll, f1s, _, iters = cv_eval(None, params, use_weights=params["balanced_weights"],
                                     early_pair=(lambda p: make_xgb(p),
                                                 lambda p, n: make_xgb(p, n_estimators=n, early=False)))
    xgb_res.append({**params, "cv_macro_f1": f1m, "cv_macro_f1_sd": f1s, "cv_log_loss": ll,
                    "n_trees": int(np.median([i + 1 for i in iters]))})
XGB_SEARCH = pd.DataFrame(xgb_res).sort_values(["cv_macro_f1", "cv_log_loss"], ascending=[False, True]).reset_index(drop=True)
best_row = XGB_SEARCH.iloc[0]
XGB_BEST = {k: (bool(best_row[k]) if k == "balanced_weights" else
                int(best_row[k]) if k in ("max_depth", "min_child_weight") else float(best_row[k])) for k in CONFIG["XGB_GRID"]}
XGB_TREES = int(best_row["n_trees"])
print(f"{len(XGB_SEARCH)} XGB configurations in {time.time() - t0:.0f}s. Best: {XGB_BEST}, trees={XGB_TREES}")
XGB_SEARCH.head(8).round(3)
""")
code(r"""
def make_xgb_final(params):
    return make_xgb(params, n_estimators=XGB_TREES, early=False)


_, _, _, XGB_OOF, _ = cv_eval(make_xgb_final, XGB_BEST, use_weights=XGB_BEST["balanced_weights"])
xgb_model = make_xgb_final(XGB_BEST)
xgb_model.fit(Xtr, ytr, sample_weight=compute_sample_weight("balanced", ytr) if XGB_BEST["balanced_weights"] else None)

fig, axes = plt.subplots(1, 2, figsize=(13, 4))
sns.scatterplot(data=XGB_SEARCH, x="n_trees", y="cv_macro_f1", hue="max_depth", palette="viridis", ax=axes[0], s=60)
axes[0].set(title="XGBoost search: CV macro-F1 vs early-stopped trees", xlabel="median best iteration")
sns.boxplot(data=XGB_SEARCH, x="learning_rate", y="cv_macro_f1", hue="balanced_weights", ax=axes[1])
axes[1].set(title="XGBoost search by learning rate / class weighting")
fig.tight_layout()
save(fig, "xgb_tuning")
""")

# 16 =========================================================================================
md(r"""
## 16. Validation comparison

Both models use the same features, target, horizon and partitions. Two out-of-sample views:
* **Backtest (rolling-origin)**: out-of-fold predictions for 2018–2022. Each year is predicted by a model
  that saw only earlier years.
* **Validation hold-out (2024)**: predicted by the model trained on all training data (≤ 2023). It only
  exists if the validation window has labelled rows. Under the coverage-break rule it has none (Section 10), so
  every metric below comes from the backtest, and "backtest+validation" equals the backtest.
* Labels of backtest rows are the **as-of labels** of Section 7 (ECDF fitted on years before the row's year).
""")
code(r"""
PRED = []
for name, model, oof in [("Random Forest", rf_model, RF_OOF), ("XGBoost", xgb_model, XGB_OOF)]:
    sets = [("backtest", oof.drop(columns="fold").assign(fold=oof["fold"]))]
    if HAS_VALIDATION:
        vp = pd.DataFrame(full_proba(model, LAB.loc[PART["validation"].index, X_COLS]), index=PART["validation"].index,
                          columns=["p_low", "p_medium", "p_high"]).assign(fold="validation")
        sets.append(("validation", vp))
    for subset, df in sets:
        PRED.append(df.assign(model=name, eval_set=subset))
PRED = pd.concat(PRED)
PRED = PRED.join(LAB[["h3_cell", "cell_name", "target_year", "bucket_start", "partition", "target_count", "baseline",
                      "growth", "risk_score", "risk_label", "y"]])
PRED["pred_y"] = PRED[["p_low", "p_medium", "p_high"]].to_numpy().argmax(1)
PRED["predicted_label"] = PRED["pred_y"].map(dict(enumerate(CLASSES)))
PRED["actual_label"] = PRED["risk_label"]


def model_metrics(df: pd.DataFrame) -> dict:
    return metric_block(df["y"], df["pred_y"], df[["p_low", "p_medium", "p_high"]].to_numpy())


rows = []
for (m, s), g in PRED.groupby(["model", "eval_set"]):
    rows.append({"eval_set": s, "model": m, "coverage": f"{len(g)}/{len(g)}", **model_metrics(g)})
for m, g in PRED.groupby("model"):
    rows.append({"eval_set": "backtest+validation", "model": m, "coverage": f"{len(g)}/{len(g)}", **model_metrics(g)})
COMPARE = pd.concat([pd.DataFrame(rows), BASELINES], ignore_index=True)
cols = ["eval_set", "model", "n", "accuracy", "balanced_accuracy", "macro_f1", "weighted_f1", "high_recall",
        "high_precision", "cohen_kappa", "mcc", "log_loss"]
display(COMPARE[cols].sort_values(["eval_set", "macro_f1"], ascending=[True, False]).round(3))

_sets = [x for x in ["backtest", "validation"] if x in set(COMPARE["eval_set"])]
fig, axes = plt.subplots(1, len(_sets), figsize=(7.5 * len(_sets), 4.6), sharey=True, squeeze=False)
for ax, s in zip(axes[0], _sets):
    d = COMPARE[COMPARE["eval_set"] == s].set_index("model")[["accuracy", "balanced_accuracy", "macro_f1", "high_recall", "high_precision"]]
    d.T.plot.bar(ax=ax, rot=20, width=0.8, color=[MODEL_COLORS.get(m, "#BBBBBB") if not m.startswith("baseline") else
                                                 {"baseline: majority class": "#DDDDDD", "baseline: persistence": "#AAAAAA",
                                                  "baseline: cell_mode": "#888888", "baseline: momentum": "#555555"}[m] for m in d.index])
    ax.set(title=f"{s}: models vs baselines", ylim=(0, 1))
    ax.legend(fontsize=8, loc="upper right")
fig.tight_layout()
save(fig, "model_performance_comparison")
""")

# 17 =========================================================================================
md(r"""
## 17. Model selection

**Rule, fixed before looking at any results:** choose the model with the higher **macro-F1 over all
out-of-sample predictions**, pooling backtest and validation (validation is empty under the coverage-break rule,
so this is the backtest). With so few rows a single misclassification moves macro-F1 by roughly 0.1. If the difference is below 0.02, prefer
the model with the lower log loss on the same predictions. The test partition plays no part.
""")
code(r"""
pool = COMPARE[(COMPARE["eval_set"] == "backtest+validation") & COMPARE["model"].isin(MODEL_COLORS)].set_index("model")
diff = pool.loc["Random Forest", "macro_f1"] - pool.loc["XGBoost", "macro_f1"]
if abs(diff) >= 0.02:
    BEST_NAME = "Random Forest" if diff > 0 else "XGBoost"
    why = f"macro-F1 difference {diff:+.3f} (RF − XGB) is at least 0.02"
else:
    BEST_NAME = pool["log_loss"].idxmin()
    why = f"macro-F1 difference {diff:+.3f} is below 0.02, so the tie-break on log loss decides"
show_md(f"**Selected model: {BEST_NAME}** ({why}). Pooled macro-F1: RF {pool.loc['Random Forest', 'macro_f1']:.3f}, "
        f"XGB {pool.loc['XGBoost', 'macro_f1']:.3f}. Log loss: RF {pool.loc['Random Forest', 'log_loss']:.3f}, "
        f"XGB {pool.loc['XGBoost', 'log_loss']:.3f}.")
""")

# 18 =========================================================================================
md(r"""
## 18. Final refitting strategy

* `random_forest_model.pkl` / `xgboost_model.pkl`: fitted on the **training partition only (≤ 2023)**. These
  are the models that produced the validation numbers above.
* `best_model.pkl`: the selected configuration, **locked** and refitted on **train + validation (≤ 2025; the
  validation window has no labelled row under the coverage-break rule, so this is the training partition)**, for use on future years. The risk-score reference distribution and the thresholds
  stay fitted on training data only. No hyperparameter, threshold or class weight is re-estimated, and no
  test-period data is used.
""")
code(r"""
refit_idx = PART["train"].index.union(PART["validation"].index)
Xr, yr = to_xy(refit_idx)
if BEST_NAME == "Random Forest":
    best_model = make_rf(RF_BEST).fit(Xr, yr)
else:
    best_model = make_xgb_final(XGB_BEST)
    best_model.fit(Xr, yr, sample_weight=compute_sample_weight("balanced", yr) if XGB_BEST["balanced_weights"] else None)
print(f"best_model = {BEST_NAME}, refitted on {len(refit_idx)} rows, target years "
      f"{LAB.loc[refit_idx, 'target_year'].min()}–{LAB.loc[refit_idx, 'target_year'].max()}")
""")

# 19 =========================================================================================
md(r"""
## 19. Test-set evaluation

The locked models are evaluated **once** on the 2026 partition, if it exists.
""")
code(r"""
PRED_COLS = ["h3_cell", "cell_name", "bucket_start", "target_year", "actual_label", "predicted_label", "p_low",
             "p_medium", "p_high", "model", "eval_set", "target_count", "risk_score"]
if TEST_AVAILABLE:
    tp = []
    for name, model in [("Random Forest", rf_model), ("XGBoost", xgb_model)]:
        p = pd.DataFrame(full_proba(model, LAB.loc[PART["test"].index, X_COLS]), index=PART["test"].index,
                         columns=["p_low", "p_medium", "p_high"])
        tp.append(p.assign(model=name, eval_set="test").join(LAB[["h3_cell", "cell_name", "bucket_start", "target_year",
                                                                  "target_count", "risk_score", "risk_label", "y"]]))
    TEST_PRED = pd.concat(tp)
    TEST_PRED["pred_y"] = TEST_PRED[["p_low", "p_medium", "p_high"]].to_numpy().argmax(1)
    TEST_PRED["predicted_label"] = TEST_PRED["pred_y"].map(dict(enumerate(CLASSES)))
    TEST_PRED["actual_label"] = TEST_PRED["risk_label"]
    EVAL = TEST_PRED
    EVAL_NAME = "test (2026)"
else:
    TEST_PRED = pd.DataFrame(columns=PRED_COLS)
    EVAL = PRED
    EVAL_NAME = "backtest 2018–2022 + validation 2024 (out-of-sample, NOT a test set)"
    show_md("**Test evaluation not possible.** The 2026 partition has **0 labelled rows** in the selected yearly "
            "table: NCRB counts for 2025 and 2026 are not in the project data, and the 2026 news tables use a different "
            "unit, horizon and feature set. `test_predictions.csv` is written with headers only.\n\n"
            "So that Sections 20–29 still give an honest picture of reliability, they use the **out-of-sample "
            "backtest + validation predictions**. Every one of those predictions was made by a model that had not "
            "seen its year. They are **not** an unbiased test estimate: hyperparameters were chosen on the backtest "
            "folds, so backtest scores are somewhat optimistic.")
print("Sections 20-29 evaluate on:", EVAL_NAME, f"({len(EVAL) // 2} cell-years per model)")
""")

# 20 =========================================================================================
md(r"""
## 20. Accuracy, Precision, Recall, F1 analysis

Per-class metrics plus macro and weighted averages, then absolute and row-normalised confusion matrices.
""")
code(r"""
crow = []
for (m, s), g in pd.concat([EVAL.assign(eval_set=EVAL["eval_set"]), EVAL.assign(eval_set="all")]).groupby(["model", "eval_set"]):
    p, r, f, sup = precision_recall_fscore_support(g["y"], g["pred_y"], labels=[0, 1, 2], zero_division=0)
    for i, c in enumerate(CLASSES):
        crow.append({"model": m, "eval_set": s, "class": c, "precision": p[i], "recall": r[i], "f1": f[i], "support": int(sup[i])})
CLASS_METRICS = pd.DataFrame(crow)
display(CLASS_METRICS[CLASS_METRICS["eval_set"] == "all"].pivot(index="class", columns="model",
        values=["precision", "recall", "f1", "support"]).reindex(CLASSES).round(3))

fig, axes = plt.subplots(2, 2, figsize=(12, 10))
CM = {}
for j, m in enumerate(MODEL_COLORS):
    g = EVAL[EVAL["model"] == m]
    cm = confusion_matrix(g["y"], g["pred_y"], labels=[0, 1, 2])
    CM[m] = cm
    with np.errstate(invalid="ignore", divide="ignore"):
        cmn = cm / cm.sum(1, keepdims=True)
    sns.heatmap(cm, annot=True, fmt="d", cmap="Blues", ax=axes[0, j], xticklabels=CLASSES, yticklabels=CLASSES, cbar=False)
    sns.heatmap(cmn, annot=True, fmt=".2f", cmap="Blues", vmin=0, vmax=1, ax=axes[1, j], xticklabels=CLASSES, yticklabels=CLASSES, cbar=False)
    for i in (0, 1):
        axes[i, j].set(xlabel="predicted", ylabel="actual")
    axes[0, j].set_title(f"{m}: counts")
    axes[1, j].set_title(f"{m}: row-normalised (recall)")
fig.suptitle(f"Confusion matrices: {EVAL_NAME}", fontweight="bold")
fig.tight_layout()
save(fig, "confusion_matrices")
for m in MODEL_COLORS:
    save_name = "rf" if m == "Random Forest" else "xgb"
    fig, ax = plt.subplots(figsize=(4.6, 4))
    sns.heatmap(CM[m], annot=True, fmt="d", cmap="Blues", xticklabels=CLASSES, yticklabels=CLASSES, cbar=False, ax=ax)
    ax.set(title=f"{m} confusion matrix", xlabel="predicted", ylabel="actual")
    save(fig, f"confusion_matrix_{save_name}")

err = []
for m, cm in CM.items():
    err.append({"model": m, "Low→Medium": cm[0, 1], "Low→High (false alarm)": cm[0, 2], "Medium→Low": cm[1, 0],
                "Medium→High": cm[1, 2], "High→Low (missed)": cm[2, 0], "High→Medium (missed)": cm[2, 1],
                "High cells missed (total)": cm[2, 0] + cm[2, 1], "actual High": cm[2].sum()})
pd.DataFrame(err).set_index("model")
""")

# 21 =========================================================================================
md(r"""
## 21. ROC and AUC analysis

One-vs-rest ROC per class. A class's AUC is computed only when the evaluation set has both positives and
negatives for it, and is otherwise reported as undefined. The macro average covers the defined classes, and
the weighted average weights them by prevalence.
""")
code(r"""
def auc_table(df: pd.DataFrame) -> dict:
    out, w = {}, {}
    P = df[["p_low", "p_medium", "p_high"]].to_numpy()
    for i, c in enumerate(CLASSES):
        yb = (df["y"].to_numpy() == i).astype(int)
        out[c] = roc_auc_score(yb, P[:, i]) if 0 < yb.sum() < len(yb) else np.nan
        w[c] = yb.sum()
    vals = {c: v for c, v in out.items() if not np.isnan(v)}
    out["macro"] = np.mean(list(vals.values())) if vals else np.nan
    out["weighted"] = sum(vals[c] * w[c] for c in vals) / sum(w[c] for c in vals) if vals else np.nan
    return out


arow = []
for (m, s), g in pd.concat([EVAL, EVAL.assign(eval_set="all")]).groupby(["model", "eval_set"]):
    arow.append({"model": m, "eval_set": s, **{f"auc_{k}": v for k, v in auc_table(g).items()}})
AUC = pd.DataFrame(arow)
display(AUC.round(3))

fig, axes = plt.subplots(1, 2, figsize=(13, 5.2))
for ax, m in zip(axes, MODEL_COLORS):
    g = EVAL[EVAL["model"] == m]
    for i, c in enumerate(CLASSES):
        yb = (g["y"] == i).astype(int)
        if 0 < yb.sum() < len(yb):
            fpr, tpr, _ = roc_curve(yb, g[["p_low", "p_medium", "p_high"]].to_numpy()[:, i])
            ax.plot(fpr, tpr, color=CLASS_COLORS[c], lw=2, label=f"{c} (AUC {roc_auc_score(yb, g[['p_low', 'p_medium', 'p_high']].to_numpy()[:, i]):.2f})")
    ax.plot([0, 1], [0, 1], "k--", lw=1)
    ax.set(title=f"{m}: one-vs-rest ROC", xlabel="false positive rate", ylabel="true positive rate")
    ax.legend(loc="lower right")
fig.suptitle(EVAL_NAME, fontsize=10)
fig.tight_layout()
save(fig, "roc_curves")
""")

# 22 =========================================================================================
md(r"""
## 22. Precision-Recall analysis

PR curves suit imbalanced classes. The dashed line is each class's prevalence, which is the AP of a random
ranking. High risk, the class an early-detection system acts on, gets its own panel comparing the two models.
""")
code(r"""
aprow = []
fig, axes = plt.subplots(1, 3, figsize=(18, 5))
for ax, m in zip(axes[:2], MODEL_COLORS):
    g = EVAL[EVAL["model"] == m]
    P = g[["p_low", "p_medium", "p_high"]].to_numpy()
    for i, c in enumerate(CLASSES):
        yb = (g["y"] == i).astype(int).to_numpy()
        if yb.sum() == 0:
            aprow.append({"model": m, "class": c, "average_precision": np.nan, "prevalence": 0.0})
            continue
        pr, rc, _ = precision_recall_curve(yb, P[:, i])
        ap = average_precision_score(yb, P[:, i])
        aprow.append({"model": m, "class": c, "average_precision": ap, "prevalence": yb.mean()})
        ax.step(rc, pr, where="post", color=CLASS_COLORS[c], lw=2, label=f"{c} (AP {ap:.2f})")
        ax.axhline(yb.mean(), color=CLASS_COLORS[c], ls="--", lw=0.8)
    ax.set(title=f"{m}: precision–recall", xlabel="recall", ylabel="precision", ylim=(0, 1.05))
    ax.legend(loc="lower left")
for m in MODEL_COLORS:
    g = EVAL[EVAL["model"] == m]
    yb = (g["y"] == HIGH).astype(int)
    pr, rc, _ = precision_recall_curve(yb, g["p_high"])
    axes[2].step(rc, pr, where="post", color=MODEL_COLORS[m], lw=2, label=f"{m} (AP {average_precision_score(yb, g['p_high']):.2f})")
axes[2].axhline((EVAL[EVAL.model == BEST_NAME]["y"] == HIGH).mean(), color="k", ls="--", lw=1, label="prevalence")
axes[2].set(title="High risk detection: RF vs XGBoost", xlabel="recall", ylabel="precision", ylim=(0, 1.05))
axes[2].legend(loc="lower left")
fig.tight_layout()
save(fig, "precision_recall_curves")
AP = pd.DataFrame(aprow)
AP.pivot(index="class", columns="model", values=["average_precision", "prevalence"]).reindex(CLASSES).round(3)
""")

# 23 =========================================================================================
md(r"""
## 23. Geographic performance

Metrics are grouped by H3 cell, labelled with its parent district. Each cell has only a handful of
predictions, so **a metric is shown only for cells with at least `MIN_CELL_SAMPLES` predictions**. Counts and
incident totals are always reported alongside, so sparse cells cannot mislead. Hatched cells fall below the
threshold.
""")
code(r"""
MINN = CONFIG["MIN_CELL_SAMPLES"]


def group_perf(df: pd.DataFrame, by: str) -> pd.DataFrame:
    rows = []
    for (m, key), g in df.groupby(["model", by]):
        yt, yp = g["y"].to_numpy(), g["pred_y"].to_numpy()
        hi_t, hi_p = yt == HIGH, yp == HIGH
        r = {"model": m, by: key, "n_predictions": len(g), "incidents": int(g["target_count"].sum()),
             "actual_high": int(hi_t.sum()), "predicted_high": int(hi_p.sum()),
             "true_high_alerts": int((hi_t & hi_p).sum()), "false_high_alerts": int((~hi_t & hi_p).sum()),
             "missed_high": int((hi_t & ~hi_p).sum()),
             "accuracy": accuracy_score(yt, yp), "macro_f1": f1_score(yt, yp, labels=[0, 1, 2], average="macro", zero_division=0),
             "macro_precision": precision_score(yt, yp, labels=[0, 1, 2], average="macro", zero_division=0),
             "macro_recall": recall_score(yt, yp, labels=[0, 1, 2], average="macro", zero_division=0),
             "high_recall": (hi_t & hi_p).sum() / hi_t.sum() if hi_t.sum() else np.nan,
             "high_precision": (hi_t & hi_p).sum() / hi_p.sum() if hi_p.sum() else np.nan,
             "false_positive_count": int((yp > yt).sum()), "false_negative_count": int((yp < yt).sum())}
        r["false_alert_rate"] = r["false_high_alerts"] / max(int((~hi_t).sum()), 1)
        r["reliable"] = len(g) >= MINN
        rows.append(r)
    out = pd.DataFrame(rows)
    metric_cols = ["accuracy", "macro_f1", "macro_precision", "macro_recall", "high_recall", "high_precision", "false_alert_rate"]
    out.loc[~out["reliable"], metric_cols] = np.nan
    return out


GEO = group_perf(EVAL, "cell_name")
GEO.insert(2, "h3_cell", GEO["cell_name"].map({v: k for k, v in CELL_NAME.items()}))
display(GEO[GEO.model == BEST_NAME].sort_values("macro_f1", ascending=False).round(2)
        [["cell_name", "n_predictions", "incidents", "accuracy", "macro_f1", "high_recall", "high_precision",
          "false_high_alerts", "missed_high", "false_positive_count", "false_negative_count"]])
best_geo = GEO[GEO.model == BEST_NAME].dropna(subset=["macro_f1"])
show_md(f"**{BEST_NAME}**: best cells {', '.join(best_geo.nlargest(3, 'macro_f1')['cell_name'])}; "
        f"weakest cells {', '.join(best_geo.nsmallest(3, 'macro_f1')['cell_name'])}. "
        f"Most missed High years: {', '.join(f'{r.cell_name} ({r.missed_high})' for r in best_geo.nlargest(3, 'missed_high').itertuples())}.")

fig, axes = plt.subplots(2, 2, figsize=(15, 13))
for j, m in enumerate(MODEL_COLORS):
    g = GEO[GEO.model == m].set_index("h3_cell")
    low = list(g.index[~g["reliable"]])
    hexmap(axes[0, j], g["macro_f1"], f"{m}: macro-F1 per cell", cmap="RdYlGn", vmin=0, vmax=1, mask=low)
    hexmap(axes[1, j], g["high_recall"], f"{m}: High-risk recall per cell", cmap="RdYlGn", vmin=0, vmax=1, mask=low)
fig.suptitle(f"Geographic performance (min {MINN} predictions per cell) · {EVAL_NAME}", fontweight="bold")
fig.tight_layout()
save(fig, "geographic_performance_map")

fig, ax = plt.subplots(figsize=(12, 4.5))
sns.barplot(data=GEO, x="cell_name", y="macro_f1", hue="model", palette=MODEL_COLORS, ax=ax)
ax.set(title="Macro-F1 by district cell", xlabel="", ylabel="macro-F1", ylim=(0, 1))
ax.tick_params(axis="x", rotation=30)
save(fig, "f1_by_region")
""")

# 24 =========================================================================================
md(r"""
## 24. Monthly performance

**Monthly and seasonal analysis is impossible here.** The only trainable table is yearly. Every prediction
covers a whole calendar year, so no prediction belongs to a month or season. Inventing monthly targets by
splitting annual counts would fabricate data. The same breakdown is given **per target year** instead, and it
is exported as `monthly_performance.csv` with `period_granularity = "year"` so the file is not misread.
""")
code(r"""
PERIOD = group_perf(EVAL, "target_year")
auc_y = {(m, y): auc_table(g)["macro"] for (m, y), g in EVAL.groupby(["model", "target_year"])}
PERIOD["macro_auc_ovr"] = [auc_y[(m, y)] for m, y in zip(PERIOD["model"], PERIOD["target_year"])]
PERIOD.insert(0, "period_granularity", "year")
display(PERIOD.pivot(index="target_year", columns="model", values=["accuracy", "macro_f1", "high_recall",
        "high_precision", "macro_auc_ovr", "false_high_alerts", "missed_high"]).round(2))

fig, axes = plt.subplots(1, 3, figsize=(18, 4.4))
for m, g in PERIOD.groupby("model"):
    axes[0].plot(g["target_year"].astype(str), g["macro_f1"], marker="o", color=MODEL_COLORS[m], label=m)
    axes[1].plot(g["target_year"].astype(str), g["high_recall"], marker="o", color=MODEL_COLORS[m], label=m)
    axes[2].plot(g["target_year"].astype(str), g["macro_precision"], marker="o", color=MODEL_COLORS[m], label=f"{m} precision")
    axes[2].plot(g["target_year"].astype(str), g["macro_recall"], marker="s", ls="--", color=MODEL_COLORS[m], label=f"{m} recall")
for ax, t in zip(axes, ["Macro-F1 per target year", "High-risk recall per target year", "Macro precision / recall per year"]):
    ax.set(title=t, ylim=(-0.05, 1.05), xlabel="target year")
    ax.legend(fontsize=8)
fig.tight_layout()
save(fig, "period_performance")
""")

# 25 =========================================================================================
md(r"""
## 25. Crime-type performance

The target is **aggregate cell-level risk**. The model does not predict risk per crime type, so per-type
classification metrics would be invalid. What is valid is a **subgroup analysis**: does accuracy depend on
the cell's crime mix? The mix is taken from the **lagged** category shares, which are known at prediction
time. Two views follow: the dominant category in the previous year, and the correlation between each
category's prior share and prediction errors.
""")
code(r"""
prop_cols = [c for c in FEAT_ALL if c.startswith("feat_lag1_prop_") and c != "feat_lag1_prop_violent"]
E = EVAL.join(LAB[prop_cols])
E["dominant_prior_category"] = E[prop_cols].fillna(-1.0).idxmax(axis=1).str.replace("feat_lag1_prop_", "")
E.loc[E[prop_cols].isna().all(axis=1), "dominant_prior_category"] = "unknown (no lag-1 year)"
E["correct"] = (E["y"] == E["pred_y"]).astype(int)
E["missed_high"] = ((E["y"] == HIGH) & (E["pred_y"] != HIGH)).astype(int)
TYPE_PERF = group_perf(E, "dominant_prior_category")
display(TYPE_PERF.round(2)[["model", "dominant_prior_category", "n_predictions", "accuracy", "macro_f1", "high_recall", "missed_high"]])
cr = []
for m, g in E[E.model == BEST_NAME].groupby("model"):
    for c in prop_cols:
        ok = g[c].notna()
        if ok.sum() >= 10 and g.loc[ok, c].nunique() > 1:
            cr.append({"category": c.replace("feat_lag1_prop_", ""), "rows": int(ok.sum()),
                       "mean_prior_share": g.loc[ok, c].mean(),
                       "rho(share, correct)": spearmanr(g.loc[ok, c], g.loc[ok, "correct"])[0],
                       "rho(share, missed High)": spearmanr(g.loc[ok, c], g.loc[ok, "missed_high"])[0]})
TYPE_CORR = pd.DataFrame(cr, columns=["category", "rows", "mean_prior_share", "rho(share, correct)", "rho(share, missed High)"]).sort_values("mean_prior_share", ascending=False)
TYPE_CORR.round(3)
""")
md(r"""
The correlations are descriptive and computed on few rows. Categories that only exist from 2017 onwards
(cyber crime, crimes against SC/ST, narcotics) have far fewer rows. A rare category with |ρ| around 0.3 on
30–40 rows is not distinguishable from noise.
""")

# 26 =========================================================================================
md(r"""
## 26. Unusual period evaluation

Unusual periods are **detected from the data** with thresholds fitted on the training period:
* **Statewide shock year**: the year's statewide annualised growth (sum over cells, same baseline rule) has
  a robust z-score > 2 against the training years (median / 1.4826·MAD).
* **Geographic shift year**: the spread of growth across cells (std) has a robust z > 2.
* **Unusual cell-year**: the cell's growth deviates from the training median by more than 2 robust SDs.

Model metrics are then compared between unusual and normal rows.
""")
code(r"""
def robust_z(x, ref):
    med = np.median(ref)
    mad = 1.4826 * np.median(np.abs(ref - med))
    return (x - med) / mad if mad > 0 else np.zeros_like(x)


state = FRAME[FRAME["is_observed"]].groupby("feat_bucket_index").agg(total=("target_count", "sum"), year=("target_year", "first"))
st_rows = []
for idx, r in state.iterrows():
    win = [i for i in range(idx - H - W + 1, idx - H + 1) if i in state.index]
    if win:
        st_rows.append({"target_year": int(r["year"]), "state_growth": np.log(r["total"] / state.loc[win, "total"].mean()) / (idx - np.mean(win))})
ST = pd.DataFrame(st_rows).set_index("target_year")
ST["growth_dispersion"] = LAB.groupby("target_year")["growth"].std()
trn_years = ST.index <= SPLIT["train_end"].year
for c in ["state_growth", "growth_dispersion"]:
    ST[f"z_{c}"] = robust_z(ST[c].to_numpy(), ST.loc[trn_years, c].dropna().to_numpy())
ST["unusual_year"] = (ST["z_state_growth"].abs() > 2) | (ST["z_growth_dispersion"].abs() > 2)
display(ST.round(3))

g_tr = LAB.loc[LAB.partition == "train", "growth"].to_numpy()
LAB["z_cell_growth"] = robust_z(LAB["growth"].to_numpy(), g_tr)
E = E.join(LAB[["z_cell_growth"]])
E["unusual_cell_year"] = E["z_cell_growth"].abs() > 2
E["unusual_state_year"] = E["target_year"].map(ST["unusual_year"]).eq(True)
E["period_type"] = np.select([E["unusual_state_year"], E["unusual_cell_year"]], ["unusual statewide year", "unusual cell-year"], "normal")
UNUSUAL = group_perf(E, "period_type")
display(UNUSUAL.round(2)[["model", "period_type", "n_predictions", "accuracy", "macro_precision", "macro_recall", "macro_f1",
                          "high_recall", "false_high_alerts", "missed_high"]])
show_md("Unusual statewide years in the evaluation window: " + (", ".join(map(str, ST.index[ST.unusual_year & ST.index.isin(E.target_year)])) or "none")
        + f". Unusual cell-years: {int(E[E.model == BEST_NAME]['unusual_cell_year'].sum())}.")

fig, axes = plt.subplots(1, 2, figsize=(15, 4.3))
axes[0].bar(ST.index.astype(str), ST["z_state_growth"], color=np.where(ST["unusual_year"], "#C8423B", "#9BB7D4"))
axes[0].axhline(2, ls="--", color="k", lw=0.8)
axes[0].axhline(-2, ls="--", color="k", lw=0.8)
axes[0].set(title="Statewide growth robust z (red = unusual year)", xlabel="target year")
axes[0].tick_params(axis="x", rotation=60)
sns.barplot(data=UNUSUAL, x="period_type", y="macro_f1", hue="model", palette=MODEL_COLORS, ax=axes[1])
axes[1].set(title="Macro-F1: normal vs unusual periods", xlabel="", ylim=(0, 1))
fig.tight_layout()
save(fig, "unusual_periods")
""")

# 27 =========================================================================================
md(r"""
## 27. False-alert analysis

**Definition.** A *High-risk alert* is a cell-period predicted **High**. A **false alert** is an alert whose
actual class is Low or Medium. A **missed High** is an actual High that was not predicted High. Counts and
rates are kept apart, and every rate shows its denominator:
* *false alerts per 100 predictions* = false alerts / all predictions × 100
* *false-alert rate (per non-High)* = false alerts / actual non-High predictions
* *alert precision* = true alerts / all alerts
""")
code(r"""
fa = []
for m, g in EVAL.groupby("model"):
    hi_t, hi_p = g["y"] == HIGH, g["pred_y"] == HIGH
    fa.append({"model": m, "predictions": len(g), "alerts": int(hi_p.sum()), "correct_alerts": int((hi_t & hi_p).sum()),
               "false_alerts": int((~hi_t & hi_p).sum()), "missed_high": int((hi_t & ~hi_p).sum()),
               "false_alerts_per_100_predictions": 100 * (~hi_t & hi_p).sum() / len(g),
               "false_alert_rate_per_nonhigh": (~hi_t & hi_p).sum() / max((~hi_t).sum(), 1),
               "alert_precision": (hi_t & hi_p).sum() / hi_p.sum() if hi_p.sum() else np.nan,
               "alert_recall": (hi_t & hi_p).sum() / hi_t.sum() if hi_t.sum() else np.nan})
FA_TOTAL = pd.DataFrame(fa).set_index("model")
display(FA_TOTAL.round(3))

FA_AREA = GEO[["model", "cell_name", "h3_cell", "n_predictions", "incidents", "actual_high", "predicted_high",
               "true_high_alerts", "false_high_alerts", "missed_high", "false_alert_rate", "high_precision", "reliable"]].copy()
FA_AREA["alert_frequency"] = FA_AREA["predicted_high"] / FA_AREA["n_predictions"]
FA_AREA["false_alerts_per_100_predictions"] = 100 * FA_AREA["false_high_alerts"] / FA_AREA["n_predictions"]
FA_AREA = FA_AREA.sort_values(["model", "false_high_alerts", "false_alert_rate"], ascending=[True, False, False])
display(FA_AREA[FA_AREA.model == BEST_NAME].round(2))
FA_PERIOD = PERIOD[["model", "target_year", "n_predictions", "predicted_high", "false_high_alerts", "missed_high"]]

fig, axes = plt.subplots(2, 2, figsize=(15, 13))
for j, m in enumerate(MODEL_COLORS):
    g = FA_AREA[FA_AREA.model == m].set_index("h3_cell")
    hexmap(axes[0, j], g["false_high_alerts"].astype(float), f"{m}: false High alerts (count)", cmap="Oranges", fmt="{:.0f}", vmin=0)
    hexmap(axes[1, j], g["missed_high"].astype(float), f"{m}: missed High-risk years (count)", cmap="Purples", fmt="{:.0f}", vmin=0)
fig.suptitle(f"False alerts and missed High risk by area · {EVAL_NAME}", fontweight="bold")
fig.tight_layout()
save(fig, "false_alert_and_missed_high_maps")

fig, axes = plt.subplots(1, 2, figsize=(15, 4.3))
sns.barplot(data=FA_PERIOD, x="target_year", y="false_high_alerts", hue="model", palette=MODEL_COLORS, ax=axes[0])
axes[0].set(title="False High alerts per target year", xlabel="target year")
hp = FA_TOTAL[["alert_precision", "alert_recall"]].T
hp.plot.bar(ax=axes[1], color=[MODEL_COLORS[m] for m in hp.columns], rot=0)
axes[1].set(title="High-risk alert precision and recall", ylim=(0, 1))
fig.tight_layout()
save(fig, "high_risk_precision_recall")
""")

# 28 =========================================================================================
md(r"""
## 28. Feature importance

* **RF**: impurity importance (biased towards high-cardinality features) and permutation importance.
* **XGBoost**: gain, weight and cover from the booster, plus permutation importance.
* **Permutation importance** is computed out-of-sample: each fold's model is scored on its own held-out year,
  with log loss over all 3 classes, and the results are averaged over folds. A High-vs-rest average-precision
  variant shows what drives High detection.
* **TreeSHAP** values come from XGBoost's built-in `pred_contribs`, which is exact TreeSHAP, so the separate
  `shap` package is not needed. Mean |SHAP| is shown for the High class.

Importance describes what the model relies on. It is **not causal**.
""")
code(r"""
ll_scorer = make_scorer(log_loss, response_method="predict_proba", greater_is_better=False, labels=[0, 1, 2])


def ap_high(est, X, y):
    return average_precision_score((np.asarray(y) == HIGH).astype(int), full_proba(est, X)[:, HIGH]) if (np.asarray(y) == HIGH).any() else np.nan


def cv_permutation(make, fit_weights=False):
    res_ll, res_ap = [], []
    _units = FOLDS + ([{"year": "validation", "train_idx": PART["train"].index, "val_idx": PART["validation"].index}]
                      if HAS_VALIDATION else [])
    for k, f in enumerate(_units):
        Xt, yt = to_xy(f["train_idx"], f)
        Xv, yv = to_xy(f["val_idx"], f)
        m = make()
        m.fit(Xt, yt, **({"sample_weight": compute_sample_weight("balanced", yt)} if fit_weights else {}))
        res_ll.append(permutation_importance(m, Xv, yv, scoring=ll_scorer, n_repeats=CONFIG["PERM_REPEATS"], random_state=SEED + k).importances_mean)
        if (yv == HIGH).any() and (yv != HIGH).any():
            res_ap.append(permutation_importance(m, Xv, yv, scoring=ap_high, n_repeats=CONFIG["PERM_REPEATS"], random_state=SEED + k).importances_mean)
    return np.mean(res_ll, axis=0), np.nanmean(res_ap, axis=0)


rf_perm, rf_perm_hi = cv_permutation(lambda: make_rf(RF_BEST, n_jobs=1))  # single-threaded: avoids a worker pool per predict call
xgb_perm, xgb_perm_hi = cv_permutation(lambda: make_xgb_final(XGB_BEST).set_params(n_jobs=1), fit_weights=XGB_BEST["balanced_weights"])
booster = xgb_model.get_booster()
gscore = {t: booster.get_score(importance_type=t) for t in ["gain", "weight", "cover"]}
contrib = booster.predict(xgb.DMatrix(LAB.loc[EVAL.index.unique(), X_COLS]), pred_contribs=True)  # (n, classes, features+1)
shap_high = np.abs(contrib[:, HIGH, :-1]).mean(0)

FI = pd.DataFrame({"feature": X_COLS, "group": [GROUP[c] for c in X_COLS],
                   "rf_impurity": rf_model.feature_importances_, "rf_permutation_logloss": rf_perm,
                   "rf_permutation_high_ap": rf_perm_hi,
                   "xgb_gain": [gscore["gain"].get(c, 0.0) for c in X_COLS],
                   "xgb_weight": [gscore["weight"].get(c, 0.0) for c in X_COLS],
                   "xgb_cover": [gscore["cover"].get(c, 0.0) for c in X_COLS],
                   "xgb_permutation_logloss": xgb_perm, "xgb_permutation_high_ap": xgb_perm_hi,
                   "xgb_mean_abs_shap_high": shap_high})
for c in ["rf_impurity", "xgb_gain", "xgb_mean_abs_shap_high"]:
    FI[f"{c}_rank"] = FI[c].rank(ascending=False).astype(int)
FI = FI.sort_values("rf_permutation_logloss", ascending=False).reset_index(drop=True)
display(FI.head(15).round(4))

top = FI.assign(score=FI[["rf_permutation_logloss", "xgb_permutation_logloss"]].max(axis=1)).nlargest(15, "score")
fig, axes = plt.subplots(1, 3, figsize=(19, 6.5), sharey=True)
ylab = top["feature"].str.replace("feat_", "")
axes[0].barh(ylab, top["rf_permutation_logloss"], color=MODEL_COLORS["Random Forest"], alpha=0.85, label="RF")
axes[0].barh(ylab, top["xgb_permutation_logloss"], color=MODEL_COLORS["XGBoost"], alpha=0.5, label="XGB")
axes[0].set(title="Out-of-sample permutation importance\n(log-loss increase)")
axes[0].legend()
axes[1].barh(ylab, top["rf_impurity"] / top["rf_impurity"].sum(), color=MODEL_COLORS["Random Forest"])
axes[1].set(title="RF impurity importance (share of top 15)")
axes[2].barh(ylab, top["xgb_mean_abs_shap_high"], color=MODEL_COLORS["XGBoost"])
axes[2].set(title="XGBoost mean |TreeSHAP|, High class")
axes[0].invert_yaxis()
fig.tight_layout()
save(fig, "feature_importance_comparison")
""")
code(r"""
grp = FI.groupby("group")[["rf_permutation_logloss", "xgb_permutation_logloss", "rf_permutation_high_ap",
                           "xgb_permutation_high_ap", "xgb_mean_abs_shap_high"]].sum().round(4)
display(grp)
for g in ["historical (lagged)", "neighbour (lagged)", "spatial (static)"]:
    sub = FI[FI.group == g]
    if len(sub):
        print(f"Top {g}: " + ", ".join(sub.nlargest(3, "rf_permutation_logloss")["feature"].str.replace("feat_", "")))

top_feats = FI.head(12)["feature"].tolist()
corr = LAB[top_feats].corr(method="spearman")
pairs = [(a, b, corr.loc[a, b]) for a, b in itertools.combinations(top_feats, 2) if abs(corr.loc[a, b]) >= 0.95]
show_md("**Potentially redundant pairs among the top 12 (|Spearman ρ| ≥ 0.95):** "
        + ("; ".join(f"`{a.replace('feat_', '')}` ~ `{b.replace('feat_', '')}` ({r:.2f})" for a, b, r in pairs) or "none"))

# Identifier dependence: does adding location / time IDs change CV performance?
abl = []
for label, extra in [("chosen features", []), ("+ location IDs", ["feat_cell_lat", "feat_cell_lon", "feat_cell_area_km2"]),
                     ("+ time IDs", ["feat_year"]), ("+ static spatial features", STATIC_SPATIAL)]:
    X_COLS = FEATURES + extra
    abl.append({"feature set": label, "RF cv_macro_f1": cv_eval(make_rf, RF_BEST)[0],
                "XGB cv_macro_f1": cv_eval(make_xgb_final, XGB_BEST, use_weights=XGB_BEST["balanced_weights"])[0]})
X_COLS = FEATURES
ABLATION = pd.DataFrame(abl).set_index("feature set")
ABLATION.round(3)
""")
md(r"""
**Identifier dependence.** Location and time IDs are excluded from the chosen models, so the models cannot
depend on them directly. The ablation shows what adding them would do in CV. A large gain would mean the
target is mostly "which cell / which year", which is a sign of memorisation, not transferable risk patterns.
The two static spatial-context features (`n_active_neighbors`, `dist_nearest_active_km`) are constant per cell,
so they are cell IDs in disguise. They are excluded from the chosen models and appear only as the last ablation row.
""")

# 29 =========================================================================================
md(r"""
## 29. Probability calibration

The checks are the multiclass Brier score (sum of squared errors over 3 classes), top-label expected
calibration error (ECE, 5 bins), a reliability diagram for High-vs-rest, and the confidence of High
predictions. With so few evaluation rows, reliability bins are coarse, so read them as indicative.

**Calibration experiment, kept separate from the main results.** One temperature *T* is fitted on the
**backtest** out-of-fold probabilities (training period) by minimising log loss. If the validation window has
labelled rows it is then applied to them and compared with the uncalibrated values; under the coverage-break rule
there are none, so the temperature is reported but not evaluated out of sample. Test data is never used. The
exported predictions stay **uncalibrated**.
""")
code(r"""
def brier_multi(y, P):
    Y = np.eye(3)[np.asarray(y)]
    return float(((P - Y) ** 2).sum(1).mean())


def ece_top(y, P, bins=5):
    conf, pred = P.max(1), P.argmax(1)
    edges = np.linspace(0, 1, bins + 1)
    e = 0.0
    for lo, hi in zip(edges[:-1], edges[1:]):
        m = (conf > lo) & (conf <= hi)
        if m.any():
            e += m.mean() * abs((pred[m] == np.asarray(y)[m]).mean() - conf[m].mean())
    return float(e)


def temp_scale(P, T):
    L = np.log(np.clip(P, 1e-9, 1)) / T
    L -= L.max(1, keepdims=True)
    Q = np.exp(L)
    return Q / Q.sum(1, keepdims=True)


cal, T_FIT = [], {}
fig, axes = plt.subplots(1, 3, figsize=(18, 4.8))
for m, g in EVAL.groupby("model"):
    P, y = g[["p_low", "p_medium", "p_high"]].to_numpy(), g["y"].to_numpy()
    bt, vd = (g["eval_set"] == "backtest").to_numpy(), (g["eval_set"] == "validation").to_numpy()
    T = T_FIT[m] = float(minimize_scalar(lambda t: log_loss(y[bt], temp_scale(P[bt], t), labels=[0, 1, 2]), bounds=(0.2, 10), method="bounded").x)
    for name, Pv in ([("uncalibrated", P[vd]), (f"temperature T={T:.2f}", temp_scale(P[vd], T))] if vd.any() else []):
        cal.append({"model": m, "probabilities": name, "eval_rows": "validation 2024", "brier_multiclass": brier_multi(y[vd], Pv),
                    "log_loss": log_loss(y[vd], np.clip(Pv, 1e-6, 1), labels=[0, 1, 2]), "ece_top_label": ece_top(y[vd], Pv)})
    cal.append({"model": m, "probabilities": "uncalibrated", "eval_rows": "backtest+validation", "brier_multiclass": brier_multi(y, P),
                "log_loss": log_loss(y, np.clip(P, 1e-6, 1), labels=[0, 1, 2]), "ece_top_label": ece_top(y, P)})
    yb = (y == HIGH).astype(int)
    bins = np.linspace(0, 1, 6)
    idx = np.clip(np.digitize(P[:, HIGH], bins) - 1, 0, 4)
    rel = pd.DataFrame({"b": idx, "p": P[:, HIGH], "y": yb}).groupby("b").agg(p=("p", "mean"), y=("y", "mean"), n=("y", "size"))
    axes[0].plot(rel["p"], rel["y"], marker="o", color=MODEL_COLORS[m], label=m)
    for _, r in rel.iterrows():
        axes[0].annotate(f"n={int(r.n)}", (r.p, r.y), fontsize=7, xytext=(3, 3), textcoords="offset points")
    sns.kdeplot(P[g["pred_y"].to_numpy() == HIGH, HIGH], ax=axes[1], color=MODEL_COLORS[m], label=m, fill=True, alpha=0.3, warn_singular=False)
    wrong = g["y"].to_numpy() != g["pred_y"].to_numpy()
    axes[2].hist([P.max(1)[~wrong], P.max(1)[wrong]], bins=np.linspace(0.3, 1, 8), label=[f"{m} correct", f"{m} wrong"],
                 color=[MODEL_COLORS[m], "#BBBBBB"], alpha=0.7, histtype="stepfilled" if m == "Random Forest" else "step", lw=2)
axes[0].plot([0, 1], [0, 1], "k--", lw=1)
axes[0].set(title="Reliability: High vs rest (5 bins)", xlabel="mean predicted P(High)", ylabel="observed High share")
axes[0].legend()
axes[1].set(title="Confidence of High predictions", xlabel="P(High) when predicted High")
axes[1].legend()
axes[2].set(title="Top-class confidence: correct vs wrong", xlabel="max probability")
axes[2].legend(fontsize=7)
fig.tight_layout()
save(fig, "probability_calibration")
CALIB = pd.DataFrame(cal)
over = EVAL[(EVAL[["p_low", "p_medium", "p_high"]].max(axis=1) >= 0.7) & (EVAL["y"] != EVAL["pred_y"])]
display(CALIB.round(3))
show_md(f"Overconfident errors (wrong with max probability ≥ 0.7): "
        + ", ".join(f"{m}: {int((over.model == m).sum())}" for m in MODEL_COLORS) + ".")
""")

# 30 =========================================================================================
md(r"""
## 30. Model comparison summary
""")
code(r"""
summ = []
for m in MODEL_COLORS:
    r = COMPARE[(COMPARE.model == m)].set_index("eval_set")
    a = AUC[(AUC.model == m) & (AUC.eval_set == "all")].iloc[0]
    summ.append({"model": m, "selected": m == BEST_NAME,
                 "cv_macro_f1 (tuning)": (RF_SEARCH if m == "Random Forest" else XGB_SEARCH)["cv_macro_f1"].iloc[0],
                 "backtest_macro_f1": r.loc["backtest", "macro_f1"],
                 "validation_macro_f1": r["macro_f1"].get("validation", np.nan),
                 "pooled_accuracy": r.loc["backtest+validation", "accuracy"],
                 "pooled_balanced_accuracy": r.loc["backtest+validation", "balanced_accuracy"],
                 "pooled_macro_f1": r.loc["backtest+validation", "macro_f1"],
                 "pooled_weighted_f1": r.loc["backtest+validation", "weighted_f1"],
                 "pooled_high_recall": r.loc["backtest+validation", "high_recall"],
                 "pooled_high_precision": r.loc["backtest+validation", "high_precision"],
                 "pooled_kappa": r.loc["backtest+validation", "cohen_kappa"], "pooled_mcc": r.loc["backtest+validation", "mcc"],
                 "pooled_log_loss": r.loc["backtest+validation", "log_loss"], "pooled_macro_auc": a["auc_macro"],
                 "false_alerts_per_100": FA_TOTAL.loc[m, "false_alerts_per_100_predictions"],
                 "missed_high": FA_TOTAL.loc[m, "missed_high"],
                 "test_metrics": "available" if TEST_AVAILABLE else "not available (0 labelled 2026 rows)"})
MODEL_COMPARISON = pd.DataFrame(summ).set_index("model")
_bb_set = "validation" if (BASELINES.eval_set == "validation").any() else "backtest"
bestbase = BASELINES[BASELINES.eval_set == _bb_set].sort_values("macro_f1", ascending=False).iloc[0]
display(MODEL_COMPARISON.T)
show_md(f"Best baseline on {_bb_set}: **{bestbase['model']}**, macro-F1 {bestbase['macro_f1']:.3f}, "
        f"High recall {bestbase['high_recall']:.2f}.")
""")
md(r"""
**Which metrics matter for early detection.** Accuracy is the least informative metric here, because it
rewards predicting the common class. The system exists to flag rising areas, so the priorities are:
1. **High-risk recall**: missed rising areas are the costliest error.
2. **High-risk alert precision / false alerts per 100 predictions**: every false alert costs attention,
   and too many false alerts make users ignore the system.
3. **Macro-F1 and balanced accuracy**: they summarise all three classes without letting the majority class
   dominate. **Cohen's κ / MCC** show how much the model beats chance agreement.
4. **Log loss / Brier score**: only if probabilities will be used to rank areas.
""")

# 31 =========================================================================================
md(r"""
## 31. Limitations
""")
code(r"""
lim = [
    f"**No 2026 test evaluation and no validation hold-out.** The selected yearly table has 0 labelled rows in 2026, and "
    f"validation has {len(PART['validation'])} labelled rows (2024 is a new coverage era with no same-era baseline; 2025 is unpublished). "
    f"All reliability analysis uses {len(EVAL) // 2} out-of-sample cell-years per model (the rolling-origin backtest), and backtest "
    f"scores are optimistic because they also guided tuning.",
    "**Tiny sample.** 10 cells × ~20 labelled years. Per-cell and per-year metrics rest on 5–10 predictions, so a single error "
    "moves them by 10–20 points. Treat differences under ~0.1 macro-F1 as noise.",
    "**Spatial resolution.** Cells are parent-district centroids, not crime locations, so risk is district-level. H3 maps "
    "only show which district a number belongs to.",
    "**Temporal resolution.** Annual only: no next-day/next-week horizon, and no monthly or seasonal analysis.",
    "**Target meaning.** The label ranks a cell's growth over its own recent baseline. It reflects relative change in "
    "*recorded* crime, which also moves with reporting practice, district reorganisation (2016–2017) and the 2024 IPC→BNS "
    "change, not only with actual crime.",
    "**Coverage breaks.** Growth is only computed inside a coverage era (IPC only to 2014; IPC + SLL 2017–2022; BNS + SLL from "
    "2024), so 2017 and 2024 cannot be labelled and the latest published year is never evaluated. Reporting gaps "
    "(2015–2016, 2023) stretch baselines over several years.",
    "**Probabilities** are model scores, not calibrated probabilities, and the risk score itself is a percentile rank, not a probability.",
    "**Not a deployment claim.** Retrospective scores do not show that the system would prevent or reduce crime.",
]
show_md("\n".join(f"{i}. {t}" for i, t in enumerate(lim, 1)))
""")

# 32 =========================================================================================
md(r"""
## 32. Final conclusions
""")
code(r"""
b = MODEL_COMPARISON.loc[BEST_NAME]
o = MODEL_COMPARISON.loc[[m for m in MODEL_COLORS if m != BEST_NAME][0]]
pers = BASELINES[(BASELINES.eval_set == "backtest") & (BASELINES.model == "baseline: persistence")]
mom = BASELINES[(BASELINES.eval_set == "backtest") & (BASELINES.model == "baseline: momentum")]
best_rule = max(pers["macro_f1"].max() if len(pers) else 0, mom["macro_f1"].max() if len(mom) else 0)
gap = b["backtest_macro_f1"] - best_rule
verdict = "beats" if gap >= 0.05 else ("is on par with" if gap > -0.05 else "is worse than")
skill = b["pooled_kappa"] >= 0.1 and b["pooled_macro_auc"] >= 0.6
pb = PERIOD[PERIOD.model == BEST_NAME].dropna(subset=["macro_f1"])
worst_y = pb.loc[pb["macro_f1"].idxmin()]
gb = GEO[GEO.model == BEST_NAME].dropna(subset=["macro_f1"])
worst_c = gb.loc[gb["macro_f1"].idxmin()]
con = [
    ("**Neither model shows reliable predictive skill.** " if not skill else "")
    + f"Out-of-sample Cohen's κ {b['pooled_kappa']:.2f} and macro AUC {b['pooled_macro_auc']:.2f} "
    + ("are close to chance (κ = 0, AUC = 0.5)." if not skill else "indicate some skill above chance."),
    f"**Selected model: {BEST_NAME}**. Pooled out-of-sample macro-F1 {b['pooled_macro_f1']:.3f} vs {o['pooled_macro_f1']:.3f}; "
    f"High recall {b['pooled_high_recall']:.2f}, High precision {b['pooled_high_precision']:.2f}; "
    f"κ {b['pooled_kappa']:.2f}; macro AUC {b['pooled_macro_auc']:.2f}.",
    f"Against simple rules on the backtest, the selected model **{verdict}** the persistence "
    f"and momentum baselines (macro-F1 {b['backtest_macro_f1']:.3f} vs "
    f"{pers['macro_f1'].max() if len(pers) else float('nan'):.3f} / {mom['macro_f1'].max() if len(mom) else float('nan'):.3f}).",
    f"False alerts: {b['false_alerts_per_100']:.1f} per 100 cell-year predictions, with {int(b['missed_high'])} missed High cell-years "
    f"for {BEST_NAME}. See `false_alerts_by_area.csv` for the per-district breakdown with denominators.",
    f"Weakest target year for {BEST_NAME}: {int(worst_y['target_year'])} (macro-F1 {worst_y['macro_f1']:.2f}); "
    f"weakest district: {worst_c['cell_name']} (macro-F1 {worst_c['macro_f1']:.2f}, {int(worst_c['n_predictions'])} predictions). "
    "Per-year and per-district numbers rest on 6–10 predictions each.",
    f"Calibration: the fitted temperature is {T_FIT[BEST_NAME]:.2f}"
    + (" (at the search bound), which flattens probabilities towards uniform. The data says the model's confidence is not justified."
       if T_FIT[BEST_NAME] >= 9.9 else "."),
    ("**Suitability:** the pipeline (target, leakage audit, chronological validation, area-level error analysis) is complete and "
     "reusable, but these models are **not suitable for deployment testing**. With 10 district cells and annual data there is "
     "too little signal for next-year relative risk. The next step is finer-grained data (incident locations and dates), "
     "plus a real held-out year to score."
     if not skill else
     "**Suitability:** shows some skill on out-of-sample years, but rests on very few rows. Re-test on a real held-out year "
     "before any deployment testing."),
]
show_md("\n".join(f"* {c}" for c in con))
""")

# 33 =========================================================================================
md(r"""
## 33. Export models, metrics, and predictions
""")
code(r"""
def dump(obj, name):
    with open(MODELS / name, "wb") as fh:
        pickle.dump(obj, fh)
    return f"models/{name}"


meta_common = {"features": FEATURES, "label_map": LABEL_TO_INT, "risk_method": METHOD, "thresholds": CONFIG["THRESHOLDS"],
               "risk_reference": REF_META, "horizon_steps": H, "granularity": FREQ, "seed": SEED, "versions": versions}
exports = [
    dump({"model": rf_model, "params": RF_BEST, "trained_on": "train (target years <= 2023)", **meta_common}, "random_forest_model.pkl"),
    dump({"model": xgb_model, "params": {**XGB_BEST, "n_estimators": XGB_TREES}, "trained_on": "train (target years <= 2023)", **meta_common}, "xgboost_model.pkl"),
    dump({"model": best_model, "name": BEST_NAME, "trained_on": "train + validation (target years <= 2025; validation has no labelled rows under the era rule)",
          "risk_reference_values": REF[METHOD], **meta_common}, "best_model.pkl"),
]
model_cfg = {"selected_model": BEST_NAME, "selection_rule": "pooled backtest+validation macro-F1; log loss if |diff| < 0.02",
             "random_forest": RF_BEST, "xgboost": {**XGB_BEST, "n_estimators": XGB_TREES, "objective": "multi:softprob",
                                                    "eval_metric": "mlogloss", "early_stopping": "inner chronological split inside each CV fold (latest fold-train year)"},
             "cv_folds": [f["year"] for f in FOLDS], "cv_fold_label_references": FOLD_REF_META, "eras": CONFIG["ERAS"],
             **{k: v for k, v in meta_common.items() if k != "versions"},
             "versions": versions, "config": CONFIG, "test_available": TEST_AVAILABLE}
(MODELS / "model_config.json").write_text(json.dumps(model_cfg, indent=2, default=str))
exports.append("models/model_config.json")


def to_csv(df, name):
    df.to_csv(OUT / name, index=False)
    return name


val_pred = PRED[PRED.eval_set == "validation"]
exports += [
    to_csv(val_pred[PRED_COLS], "validation_predictions.csv"),
    to_csv(PRED[PRED.eval_set == "backtest"][PRED_COLS], "backtest_predictions.csv"),
    to_csv(TEST_PRED[PRED_COLS] if TEST_AVAILABLE else TEST_PRED, "test_predictions.csv"),
    to_csv(COMPARE, "classification_metrics.csv"),
    to_csv(CLASS_METRICS, "class_metrics.csv"),
    to_csv(AUC.merge(AP.pivot(index="model", columns="class", values="average_precision").add_prefix("ap_").reset_index(), on="model"), "auc_metrics.csv"),
    to_csv(PERIOD, "monthly_performance.csv"),
    to_csv(GEO, "geographic_performance.csv"),
    to_csv(FA_AREA, "false_alerts_by_area.csv"),
    to_csv(MODEL_COMPARISON.reset_index(), "model_comparison.csv"),
    to_csv(FI, "feature_importance.csv"),
    to_csv(LEAK, "leakage_audit.csv"),
    to_csv(CALIB, "calibration_metrics.csv"),
    to_csv(RF_SEARCH, "rf_search_results.csv"),
    to_csv(XGB_SEARCH, "xgb_search_results.csv"),
    to_csv(LAB[["h3_cell", "cell_name", "target_year", "partition", "target_count", "baseline", "delta", "growth",
                "score_baseline_growth", "label_baseline_growth", "score_absolute_intensity", "label_absolute_intensity"]], "risk_targets.csv"),
]


def tbl(df: pd.DataFrame, digits=3) -> str:
    d = df.copy()
    for c in d.select_dtypes("number").columns:
        d[c] = d[c].map(lambda v: "" if pd.isna(v) else (f"{v:.{digits}f}" if isinstance(v, float) and not float(v).is_integer() else f"{v:g}"))
    d = d.astype(str)
    return "\n".join(["| " + " | ".join(d.columns) + " |", "|" + "---|" * len(d.columns)]
                     + ["| " + " | ".join(r) + " |" for r in d.to_numpy()])


R_METHOD = f'''# Risk-target methodology

* Unit: H3 res-{PRIMARY_RES} cell (parent-district centroid) × next {step} (horizon {H}).
* Method: **{METHOD}**. g_t = ln(y_t / b_t) / Δ_t, where b_t is the mean published count in buckets [t-H-{W}+1, t-H] and Δ_t
  the distance from their centre to t. Score s = F̂_train(g_t), the empirical CDF over {REF_META['n']} training cell-years
  ({REF_META['years'][0]}–{REF_META['years'][1]}), so s ∈ [0, 1].
* Reference refitted per evaluation: each CV fold uses target years < the fold year ({FOLD_REF_META}); validation, test and the final
  models use the training partition only. Baseline buckets must be from the target's coverage era ({CONFIG['ERAS']}); growth is
  undefined for zero counts, and those rows are unlabelled.
* Labels: Low s ≤ {LO}; Medium {LO} < s ≤ {HI}; High s > {HI}. Thresholds come from CONFIG, not fitted.
* Meaning: relative risk (growth over the cell's own baseline vs the training distribution). Not absolute intensity, not a probability.
* Rejected: min–max scaling (unstable, out-of-range for later years); exceedance probability (no defensible predictive distribution
  with ~20 points per cell). Absolute-intensity percentile kept for comparison only.

## Rows without a label
{tbl(drop_log.reset_index().rename(columns={'index': 'reason'}))}

## Candidate comparison
{tbl(cand)}

## Label counts by partition
{tbl(imb.reset_index())}
'''
R_LEAK = f'''# Leakage audit report

Granularity `{FREQ}`, horizon {H}. {len(FEATURES)} predictors. All checks must PASS before training (enforced by assertion).

{tbl(LEAK)}

## Excluded columns
{tbl(pd.Series(excluded, name='reason').rename_axis('feature').reset_index())}

Also excluded: all `target_*` columns, identifiers (`h3_cell`, `bucket_start`, `bucket_end`, `freq`) and meta (`is_observed`, `coverage_fraction`).
'''
R_EVAL = f'''# Model evaluation report

Evaluation set for Sections 20–29: **{EVAL_NAME}**.
{'' if TEST_AVAILABLE else 'The 2026 test partition has 0 labelled rows, so no test metrics exist and none are reported.'}

## Partitions
{tbl(SPAN.reset_index())}

## Overall metrics (models and baselines)
{tbl(COMPARE[cols])}

## Per-class metrics (all out-of-sample rows)
{tbl(CLASS_METRICS[CLASS_METRICS.eval_set == 'all'])}

## AUC (one-vs-rest)
{tbl(AUC)}

## False alerts
{tbl(FA_TOTAL.reset_index())}

## Unusual vs normal periods
{tbl(UNUSUAL[['model', 'period_type', 'n_predictions', 'accuracy', 'macro_f1', 'high_recall', 'false_high_alerts', 'missed_high']])}

## Calibration
{tbl(CALIB)}

## Limitations
''' + "\n".join(f"{i}. {t}" for i, t in enumerate(lim, 1))
R_COMP = f'''# Final model comparison report

Selected: **{BEST_NAME}** (rule: pooled backtest+validation macro-F1; log-loss tie-break if |diff| < 0.02).

{tbl(MODEL_COMPARISON.reset_index())}

## Best hyperparameters
* Random Forest: `{RF_BEST}`
* XGBoost: `{XGB_BEST}`, trees = {XGB_TREES}

## Identifier ablation (CV macro-F1)
{tbl(ABLATION.reset_index())}

## Conclusions
''' + "\n".join(f"* {c}" for c in con)
for name, text in [("risk_target_methodology.md", R_METHOD), ("leakage_audit_report.md", R_LEAK),
                   ("model_evaluation_report.md", R_EVAL), ("model_comparison_report.md", R_COMP)]:
    (REPORTS / name).write_text(text, encoding="utf-8")
    exports.append(f"reports/{name}")

(OUT / "run_manifest.json").write_text(json.dumps({"inputs_md5": INPUT_CHECKSUMS, "exports": exports, "plots": SAVED_PLOTS,
                                                    "evaluation_set": EVAL_NAME}, indent=2))
changed = [p.name for p in INPUT_FILES if md5(p) != INPUT_CHECKSUMS[p.name]]
assert not changed, f"inputs modified: {changed}"
show_md("**Written to `crime_classification_outputs/`:**\n" + "\n".join(f"* `{e}`" for e in exports)
        + f"\n* `plots/`: {len(SAVED_PLOTS)} figures\n* `run_manifest.json`\n\nInput feature files verified unchanged.")
""")

# ===========================================================================================
nb = nbf.v4.new_notebook()
nb.cells = [nbf.v4.new_markdown_cell(s) if t == "md" else nbf.v4.new_code_cell(s) for t, s in CELLS]
nb.metadata["kernelspec"] = {"name": "python3", "display_name": "Python 3", "language": "python"}
nb.metadata["language_info"] = {"name": "python"}
out = Path(__file__).with_name("03_crime_risk_classification.ipynb")
nbf.write(nb, out)
print("wrote", out)
