"""Generate notebooks/01_data_cleaning_and_eda.ipynb.

The notebook is kept as source here so it can be regenerated and reviewed as plain Python.
    .venv/Scripts/python notebooks/build_cleaning_notebook.py
"""
from pathlib import Path

import nbformat as nbf

CELLS: list[tuple[str, str]] = []


def md(src: str) -> None:
    CELLS.append(("md", src.strip("\n")))


def code(src: str) -> None:
    CELLS.append(("code", src.strip("\n")))


# --------------------------------------------------------------------------------------------
md(r"""
# Data Cleaning & Exploratory Analysis
### Spatial-Temporal Crime Prediction and Early Detection System (Telangana)

This notebook inspects every dataset in `data/`, cleans the analysis datasets, validates the result and explores
the cleaned data with plots and statistical relationships.

**Scope:** cleaning, quality checks and exploratory analysis only. No model is trained, and there is no
feature engineering, encoding, scaling or prediction pipeline. Nothing is scraped, and the original files in
`data/` are never modified (their checksums are verified at the end).

| Dataset | File | Role |
|---|---|---|
| Official crime statistics (long) | `data/official/official_crime_stats.csv` | One row per year × police unit × crime head (NCRB, 2001–2024) |
| Official crime summary (wide) | `data/official/telangana_crime_summary.csv` | Key crime heads per police unit per year, with year-on-year change and district coordinates |
| News articles | `data/raw/raw_news.csv` | Crime news collected from RSS feeds and GDELT |
| NCRB / GitHub source tables | `data/official/raw_ncrb/*.csv`, `data/official/raw_github/*.csv` | All-India source tables the two official files are built from. Inspected, not re-cleaned |
| District boundaries | `data/official/raw_github/telangana_districts.geojson` | Polygons of the 10 pre-2016 districts, used for maps |
| Placeholders | `data/annotated/*.csv`, `data/processed/*.csv` | Empty files reserved for later stages |

**Outputs**
* Cleaned data: `data/processed/cleaned/*_clean.csv` plus a dtype schema
* Cleaning report: `reports/data_cleaning_report.md` and `.json`, plus flagged outliers
* Figures: `reports/figures/*.png`
""")

# 1 ------------------------------------------------------------------------------------------
md(r"""
## 1. Imports and environment setup
""")
code(r"""
import hashlib
import json
import re
import warnings
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns
from IPython.display import Markdown, display
from scipy import stats

warnings.filterwarnings("ignore", category=FutureWarning)
pd.set_option("display.max_columns", 60)
pd.set_option("display.width", 200)
pd.set_option("display.max_colwidth", 60)

ROOT = Path.cwd().parent if Path.cwd().name == "notebooks" else Path.cwd()
DATA = ROOT / "data"
OUT_DATA = DATA / "processed" / "cleaned"
REPORT_DIR = ROOT / "reports"
FIG_DIR = REPORT_DIR / "figures"
for d in (OUT_DATA, FIG_DIR):
    d.mkdir(parents=True, exist_ok=True)

sns.set_theme(style="whitegrid", context="notebook", palette="deep")
plt.rcParams.update({"figure.dpi": 110, "savefig.dpi": 150, "savefig.bbox": "tight",
                     "axes.titleweight": "bold", "axes.titlesize": 12})

SAVED_FIGURES: list[str] = []


def save_fig(fig, name: str) -> None:
    # Save a figure to reports/figures and remember it for the report.
    path = FIG_DIR / f"{name}.png"
    fig.savefig(path)
    SAVED_FIGURES.append(path.relative_to(ROOT).as_posix())


def md5(path: Path) -> str:
    return hashlib.md5(path.read_bytes()).hexdigest()


print("Project root:", ROOT)
print("pandas", pd.__version__, "| numpy", np.__version__, "| seaborn", sns.__version__)
""")

# 2 ------------------------------------------------------------------------------------------
md(r"""
## 2. Dataset loading

Every CSV under `data/` is discovered automatically. Empty placeholder files are detected and reported rather
than crashing the load. Each original file's MD5 checksum is recorded so we can prove at the end that nothing
was modified.

Each primary dataset is loaded twice:
* **`raw`**: a normal pandas load, used as the working "before" copy.
* **`text`**: every cell read as a literal string (`keep_default_na=False`). This shows placeholders such as
  `"NA"`, `"-"` or `"null"` that pandas would otherwise silently turn into NaN.
""")
code(r"""
PRIMARY = {
    "official_crime_stats": DATA / "official" / "official_crime_stats.csv",
    "crime_summary": DATA / "official" / "telangana_crime_summary.csv",
    "news": DATA / "raw" / "raw_news.csv",
}
GEOJSON = DATA / "official" / "raw_github" / "telangana_districts.geojson"

all_csvs = sorted(p for p in DATA.rglob("*.csv") if OUT_DATA not in p.parents)
ORIGINAL_CHECKSUMS = {p.relative_to(ROOT).as_posix(): md5(p) for p in all_csvs + [GEOJSON]}


def load_csv(path: Path):
    # Return (dataframe, status). Empty files give (None, 'empty').
    if path.stat().st_size == 0:
        return None, "empty"
    try:
        return pd.read_csv(path, low_memory=False), "ok"
    except pd.errors.EmptyDataError:
        return None, "empty"


inventory = []
source_tables = {}
for p in all_csvs:
    df, status = load_csv(p)
    rel = p.relative_to(DATA).as_posix()
    role = ("primary" if p in PRIMARY.values() else
            "source table" if ("raw_ncrb" in rel or "raw_github" in rel) else "placeholder")
    inventory.append({"file": rel, "role": role, "status": status, "size_kb": round(p.stat().st_size / 1024, 1),
                      "rows": None if df is None else len(df), "cols": None if df is None else df.shape[1]})
    if role == "source table" and df is not None:
        source_tables[rel] = df

inventory = pd.DataFrame(inventory)
display(inventory)

raw = {name: pd.read_csv(path, low_memory=False) for name, path in PRIMARY.items()}
text = {name: pd.read_csv(path, dtype=str, keep_default_na=False) for name, path in PRIMARY.items()}
geo = json.loads(GEOJSON.read_text(encoding="utf-8"))
print({k: v.shape for k, v in raw.items()})
""")

# 3 ------------------------------------------------------------------------------------------
md(r"""
## 3. Initial dataset inspection

For each primary dataset: shape, memory, column dtypes, sample rows, numeric and categorical summaries, and
unique-value counts. The all-India source tables and the GeoJSON get a shorter overview, because the official
datasets are already built from them (filtered to Telangana by `scripts/build_official_dataset.py`).
""")
code(r"""
def is_text(s: pd.Series) -> bool:
    return pd.api.types.is_string_dtype(s) or pd.api.types.is_object_dtype(s)


def overview(df: pd.DataFrame, name: str, n_head: int = 3) -> None:
    mem = df.memory_usage(deep=True).sum() / 1024**2
    display(Markdown(f"### `{name}`: {df.shape[0]:,} rows × {df.shape[1]} columns, {mem:.2f} MB in memory"))
    info = pd.DataFrame({"dtype": df.dtypes.astype(str), "non_null": df.notna().sum(),
                         "n_unique": df.nunique(dropna=True),
                         "example": [df[c].dropna().iloc[0] if df[c].notna().any() else None for c in df]})
    display(info)
    display(df.head(n_head))
    num = df.select_dtypes("number")
    if not num.empty:
        display(Markdown("**Numeric summary**"))
        display(num.describe().T.round(2))
    cat_cols = [c for c in df if is_text(df[c])]
    if cat_cols:
        display(Markdown("**Categorical summary**"))
        display(df[cat_cols].describe().T)


for name, df in raw.items():
    overview(df, name)
""")
code(r"""
# Source tables: these are all-India NCRB files. Only the Telangana rows go into the official datasets.
src_rows = []
for rel, df in source_tables.items():
    state_col = next((c for c in df.columns if c.lower() in ("state_name", "state/ut")), None)
    tg = df[state_col].astype(str).str.contains("telangana", case=False).sum() if state_col else None
    src_rows.append({"file": rel, "rows": len(df), "cols": df.shape[1], "missing_cells": int(df.isna().sum().sum()),
                     "duplicate_rows": int(df.duplicated().sum()), "telangana_rows": tg})
display(pd.DataFrame(src_rows))

feat = geo["features"]
print(f"GeoJSON: {len(feat)} features ({feat[0]['geometry']['type']}), property keys: {list(feat[0]['properties'])}")
print("Districts:", [f["properties"]["D_N"] for f in feat])
""")

# 4 ------------------------------------------------------------------------------------------
md(r"""
## 4. Data quality assessment

`quality_profile` builds a per-column audit:
* **missing**: NaN after a normal load
* **blank**: empty or whitespace-only strings
* **placeholder**: literal null tokens (`NA`, `N/A`, `null`, `none`, `-`, `?`, …) in the raw text
* **whitespace**: values with leading or trailing spaces
* **case variants**: labels that differ only by case or spacing (e.g. `Hyderabad` / `HYDERABAD `)
* **bad characters**: Unicode replacement characters (`�`) left by encoding errors
* **flags**: constant, ID-like (unique on every row), excessive missing (> 60 %)

`Unspecified` / `Unknown` are **not** treated as nulls. In the NCRB data they are real categories, e.g. a crime
head where victim gender is not recorded.
""")
code(r"""
NULL_TOKENS = {"", "na", "n/a", "nan", "null", "none", "-", "--", "?", "nil", "#n/a"}
MISSING_THRESHOLD = 0.60


def quality_profile(df: pd.DataFrame, raw_text: pd.DataFrame | None = None) -> pd.DataFrame:
    rows = []
    n = len(df)
    for c in df.columns:
        s = df[c]
        r = {"column": c, "dtype": str(s.dtype), "missing": int(s.isna().sum())}
        r["missing_pct"] = round(100 * r["missing"] / n, 2) if n else 0.0
        r["n_unique"] = int(s.nunique(dropna=True))
        if is_text(s):
            st = s.dropna().astype(str)
            r["blank"] = int((st.str.strip() == "").sum())
            r["whitespace"] = int((st != st.str.strip()).sum())
            norm = st.str.strip().str.lower().str.replace(r"\s+", " ", regex=True)
            r["case_variants"] = int(st.nunique() - norm.nunique())
            r["bad_chars"] = int(st.str.contains("�", regex=False).sum())
        else:
            r.update(blank=0, whitespace=0, case_variants=0, bad_chars=0)
        if raw_text is not None and c in raw_text:
            t = raw_text[c].str.strip().str.lower()
            r["placeholder"] = int(t.isin(NULL_TOKENS - {""}).sum())
        r["constant"] = r["n_unique"] <= 1
        r["id_like"] = bool(is_text(s) and r["n_unique"] == n and n > 1)
        r["excess_missing"] = r["missing_pct"] > 100 * MISSING_THRESHOLD
        rows.append(r)
    return pd.DataFrame(rows).set_index("column")


def dataset_quality(df: pd.DataFrame, key: list[str] | None = None) -> dict:
    text_cols = [c for c in df if is_text(df[c])]
    blank = sum(int((df[c].dropna().astype(str).str.strip() == "").sum()) for c in text_cols)
    return {"rows": len(df), "columns": df.shape[1], "missing_cells": int(df.isna().sum().sum()),
            "blank_cells": blank, "duplicate_rows": int(df.duplicated().sum()),
            "duplicate_keys": int(df.duplicated(key).sum()) if key else None,
            "memory_mb": round(df.memory_usage(deep=True).sum() / 1024**2, 2)}


KEYS = {
    "official_crime_stats": ["year", "police_unit", "dataset", "crime_head", "victim_gender",
                             "victim_age_group", "place_of_occurrence"],
    "crime_summary": ["year", "police_unit"],
    "news": ["article_id"],
}

profiles_before = {n: quality_profile(raw[n], text[n]) for n in raw}
quality_before = {n: dataset_quality(raw[n], KEYS[n]) for n in raw}
display(pd.DataFrame(quality_before).T)
for n, prof in profiles_before.items():
    display(Markdown(f"#### Column audit: `{n}`"))
    display(prof)
""")
code(r"""
# Cross-field consistency checks on the raw data.
ocs, cs, nw = raw["official_crime_stats"], raw["crime_summary"], raw["news"]
checks = {
    "official: negative case counts": int((ocs["cases"] < 0).sum()),
    "official: unparseable period dates": int(pd.to_datetime(ocs["period_start"], errors="coerce").isna().sum()
                                               + pd.to_datetime(ocs["period_end"], errors="coerce").isna().sum()),
    "official: year != year(period_start)": int((pd.to_datetime(ocs["period_start"]).dt.year != ocs["year"]).sum()),
    "official: share of zero-count rows (%)": round(100 * (ocs["cases"] == 0).mean(), 1),
    "summary: infinite YoY values": int(np.isinf(cs.filter(like="_yoy_pct")).sum().sum()),
    "summary: rows with uppercase parent district": int(cs["parent_district_pre2016"].dropna().str.isupper().sum()),
    "news: unparseable timestamps": int(pd.to_datetime(nw["published_at"], errors="coerce", utc=True).isna().sum()),
    "news: titles with encoding damage (\\ufffd)": int(nw["title"].str.contains("�", regex=False).sum()),
    "news: distinct source_name spellings": int(nw["source_name"].nunique()),
}
display(pd.Series(checks, name="value").to_frame())
""")
md(r"""
**What the audit shows**

* `official_crime_stats` is complete: no NaN, no blanks, no duplicate keys. Its problems are structure
  (constant and redundant provenance columns) and dtypes (dates stored as text). About two thirds of the rows
  have `cases == 0`. These are **real zeros**: NCRB reports every crime head for every unit, so they are kept.
* `crime_summary` has a lot of missing data, but it is **structural**: a crime head was simply not published in
  that reporting era (Section 5). Parent district names are upper case, unlike every other place column.
* `news` has missing `summary` (GDELT gives no summary) and `locations` (no Telangana place found). The same
  publisher appears under several spellings (`Siasat` / `The Siasat Daily (via Google News)`). No encoding
  damage was found, but the repair step stays in the pipeline for future feed pulls.
""")

# 5 ------------------------------------------------------------------------------------------
md(r"""
## 5. Missing-value analysis

Imputing a crime count is only valid when values are **missing at random**: the figure exists but was not
recorded. Here we test, for every column, whether its missing values fall into whole reporting years (the
column did not exist in that era) or are scattered inside years where the column is otherwise reported.
""")
code(r"""
def missing_bars(datasets: dict) -> None:
    fig, axes = plt.subplots(1, len(datasets), figsize=(6 * len(datasets), 5))
    for ax, (name, df) in zip(np.atleast_1d(axes), datasets.items()):
        pct = (df.isna().mean() * 100).sort_values(ascending=False)
        pct = pct[pct > 0]
        if pct.empty:
            ax.text(0.5, 0.5, "No missing values", ha="center", va="center", fontsize=12)
            ax.set_axis_off()
        else:
            sns.barplot(x=pct.values, y=pct.index, ax=ax, color="#4c72b0")
            ax.set_xlabel("% missing")
            ax.set_xlim(0, 100)
        ax.set_title(name)
    fig.suptitle("Missing values per column (before cleaning)", fontweight="bold")
    fig.tight_layout()
    save_fig(fig, "01_missing_values_per_column")
    plt.show()


missing_bars(raw)

# Missing-value heatmap for the summary dataset, rows ordered by year.
cs_sorted = raw["crime_summary"].sort_values(["year", "police_unit"]).reset_index(drop=True)
fig, ax = plt.subplots(figsize=(14, 6))
sns.heatmap(cs_sorted.isna().T, cbar_kws={"label": "missing"}, cmap=["#e8eef7", "#c44e52"], ax=ax)
ticks = cs_sorted.groupby("year").head(1).index
ax.set_xticks(ticks)
ax.set_xticklabels(cs_sorted.loc[ticks, "year"], rotation=90)
ax.set_xlabel("rows (ordered by year)")
ax.set_title("crime_summary: missing-value map. Gaps line up with reporting years, so they are structural")
save_fig(fig, "02_missing_heatmap_crime_summary")
plt.show()
""")
code(r"""
# Coverage = share of non-missing values per column per year.
cs = raw["crime_summary"]
num_cols = cs.select_dtypes("number").columns.drop("year")
coverage = cs.groupby("year")[num_cols].apply(lambda g: g.notna().mean())
fig, ax = plt.subplots(figsize=(15, 7))
sns.heatmap(coverage.T, cmap="Blues", vmin=0, vmax=1, linewidths=.3, cbar_kws={"label": "share reported"}, ax=ax)
ax.set_title("crime_summary: share of police units reporting each column, by year")
save_fig(fig, "03_reporting_coverage_by_year")
plt.show()

AGGREGATE_UNIT_TYPES = {"State"}  # the statewide total row has no single district or coordinate


def classify_missing(df: pd.DataFrame, col: str, time_col: str = "year") -> str:
    # Explain why the values in `col` are missing.
    miss = df[col].isna()
    if not miss.any():
        return "complete"
    if "unit_type" in df and df.loc[miss, "unit_type"].isin(AGGREGATE_UNIT_TYPES).all():
        return "not applicable (statewide aggregate row)"
    if col.endswith("_yoy_pct") or col == "prev_year_compared":
        return "undefined (no previous year, or previous value was 0)"
    if time_col in df:
        reported_years = df.loc[~miss, time_col].unique()
        if not df.loc[miss & df[time_col].isin(reported_years)].shape[0]:
            return "structural (not published in that reporting era)"
    return "partial (missing at random within reported years)"


def missing_table(df: pd.DataFrame) -> pd.DataFrame:
    cols = [c for c in df if df[c].isna().any()]
    return pd.DataFrame({"missing": df[cols].isna().sum(), "missing_pct": (df[cols].isna().mean() * 100).round(1),
                         "mechanism": [classify_missing(df, c) for c in cols]})


for n in raw:
    display(Markdown(f"#### Missingness mechanism: `{n}`"))
    t = missing_table(raw[n])
    display(t if not t.empty else Markdown("_no missing values_"))
""")
md(r"""
**Interpretation**

* Count columns such as `ndps_drug_cases`, `pocso` and `cyber_crimes_total` are missing **only** before 2017.
  The 2001–2014 historical table does not include those heads. `total_cognizable_ipc_crimes` is missing **only**
  from 2017, where the NCRB district tables have no grand total. Filling these gaps with a mean or median would
  invent crime counts for years where nothing was measured, which is exactly what we must avoid. They stay
  **NaN** and are documented.
* `*_yoy_pct` values are undefined when there is no previous year (2001, the 2014→2017 gap, newly created
  districts) or the previous count was 0. They stay NaN.
* Coordinates are missing only on the statewide total row, which has no single location.
* The imputation rules from the brief (median for skewed numeric values, mean otherwise, mode or `Unknown` for
  categoricals) are still implemented below. They apply to every column the classifier marks as
  **partial**, so they will run automatically on future data.
""")

# 6 ------------------------------------------------------------------------------------------
md(r"""
## 6. Cleaning strategy and implementation

| Step | Rule | Why |
|---|---|---|
| Null standardisation | strip whitespace, collapse repeated spaces, map null tokens and blanks to NaN | one representation of "missing" |
| Encoding repair | replace `�` (lost apostrophe) with `'` and decode HTML entities in news text | readable titles for NLP later |
| Label standardisation | canonical casing per column, upper-case place names → title case, publisher aliases → one name | consistent categories |
| Numeric imputation | **partial** missing only: median if \|skew\| > 1 or outliers present, else mean | robust to heavy-tailed counts |
| Categorical imputation | **partial** missing < 5 % → mode, otherwise `Unknown`; aggregate rows → `Not applicable` | no invented specifics |
| Structural / undefined missing | kept as NaN (nullable integer dtype) | never fabricate crime counts |
| Free text (`summary`) | kept as NaN | filler text would pollute later NLP |

Each function returns the cleaned frame **and** a log of what it changed. The logs make up the cleaning report.
""")
code(r"""
CLEAN_LOG: dict[str, dict] = {n: {"null_standardisation": {}, "encoding_repair": {}, "label_standardisation": {},
                                   "imputation": {}, "kept_missing": {}, "dropped_columns": {},
                                   "dtype_changes": {}, "duplicates_removed": {}} for n in raw}


def standardise_nulls(df: pd.DataFrame, name: str) -> pd.DataFrame:
    df = df.copy()
    for c in [c for c in df if is_text(df[c])]:
        s = df[c]
        stripped = s.str.strip().str.replace(r"\s+", " ", regex=True)
        changed_ws = int(((s != stripped) & s.notna()).sum())
        is_null_token = stripped.str.lower().isin(NULL_TOKENS)
        n_tokens = int(is_null_token.sum())
        df[c] = stripped.mask(is_null_token)
        if changed_ws or n_tokens:
            CLEAN_LOG[name]["null_standardisation"][c] = {"whitespace_fixed": changed_ws, "null_tokens_to_nan": n_tokens}
    return df


def repair_text(df: pd.DataFrame, name: str, cols: list[str]) -> pd.DataFrame:
    import html
    df = df.copy()
    for c in cols:
        s = df[c]
        fixed = s.str.replace("�", "'", regex=False).map(lambda v: html.unescape(v) if isinstance(v, str) else v)
        n = int(((fixed != s) & s.notna()).sum())
        df[c] = fixed
        if n:
            CLEAN_LOG[name]["encoding_repair"][c] = n
    return df


def canonical_case(df: pd.DataFrame, name: str, cols: list[str]) -> pd.DataFrame:
    # Map labels that differ only by case/spacing to their most frequent spelling.
    df = df.copy()
    for c in cols:
        s = df[c]
        key = s.str.lower()
        canon = s.groupby(key).agg(lambda x: x.value_counts().idxmax())
        new = key.map(canon)
        n = int(((new != s) & s.notna()).sum())
        df[c] = new.where(s.notna())
        if n:
            CLEAN_LOG[name]["label_standardisation"][f"{c} (case variants)"] = n
    return df


def impute(df: pd.DataFrame, name: str, protect: set[str] = frozenset()) -> pd.DataFrame:
    df = df.copy()
    for c in [c for c in df if df[c].isna().any()]:
        mech = classify_missing(df, c)
        n_miss = int(df[c].isna().sum())
        if c in protect:
            CLEAN_LOG[name]["kept_missing"][c] = {"n": n_miss, "reason": "free text / protected column, left empty"}
            continue
        if mech.startswith("not applicable") and is_text(df[c]):
            df[c] = df[c].fillna("Not applicable")
            CLEAN_LOG[name]["imputation"][c] = {"n": n_miss, "method": "constant 'Not applicable'", "reason": mech}
        elif mech.startswith("partial"):
            if is_text(df[c]):
                if n_miss / len(df) < 0.05:
                    fill, method = df[c].mode().iloc[0], "mode"
                else:
                    fill, method = "Unknown", "constant 'Unknown'"
            else:
                s = df[c].dropna()
                q1, q3 = s.quantile([.25, .75])
                has_outliers = ((s < q1 - 1.5 * (q3 - q1)) | (s > q3 + 1.5 * (q3 - q1))).any()
                use_median = abs(stats.skew(s)) > 1 or has_outliers
                fill, method = (s.median(), "median") if use_median else (s.mean(), "mean")
            df[c] = df[c].fillna(fill)
            CLEAN_LOG[name]["imputation"][c] = {"n": n_miss, "method": method, "value": str(fill), "reason": mech}
        else:
            CLEAN_LOG[name]["kept_missing"][c] = {"n": n_miss, "reason": mech}
    return df
""")
code(r"""
# ---- official_crime_stats -------------------------------------------------------------------------
ocs = standardise_nulls(raw["official_crime_stats"], "official_crime_stats")
ocs_label_cols = ["admin_period", "district_name", "police_unit", "unit_type", "dataset", "legal_code_era",
                  "crime_category", "victim_gender", "victim_age_group", "place_of_occurrence"]
ocs = canonical_case(ocs, "official_crime_stats", ocs_label_cols)
# crime heads are snake_case identifiers: enforce lower snake case
heads_before = ocs["crime_head"].copy()
ocs["crime_head"] = (ocs["crime_head"].str.lower().str.replace(r"[^a-z0-9]+", "_", regex=True).str.strip("_"))
n = int((heads_before != ocs["crime_head"]).sum())
if n:
    CLEAN_LOG["official_crime_stats"]["label_standardisation"]["crime_head (snake_case)"] = n
ocs = impute(ocs, "official_crime_stats")

# ---- crime_summary ---------------------------------------------------------------------------------
cs = standardise_nulls(raw["crime_summary"], "crime_summary")
cs = canonical_case(cs, "crime_summary", ["district_name", "police_unit", "unit_type", "admin_period"])
before = cs["parent_district_pre2016"].copy()
cs["parent_district_pre2016"] = cs["parent_district_pre2016"].str.title().str.replace("Rangareddy", "Ranga Reddy")
CLEAN_LOG["crime_summary"]["label_standardisation"]["parent_district_pre2016 (UPPER -> Title, Rangareddy -> Ranga Reddy)"] = \
    int(((before != cs["parent_district_pre2016"]) & before.notna()).sum())
state_row = cs["unit_type"].eq("State")
cs.loc[state_row & cs["district_name"].eq("ALL"), "district_name"] = "All districts"
cs.loc[state_row, "police_unit"] = "Telangana (state total)"
CLEAN_LOG["crime_summary"]["label_standardisation"]["state total row labels"] = int(state_row.sum())
cs = impute(cs, "crime_summary")

# ---- news ------------------------------------------------------------------------------------------
nw = standardise_nulls(raw["news"], "news")
nw = repair_text(nw, "news", ["title", "summary"])

PUBLISHER_ALIASES = {
    "the siasat daily": "Siasat", "siasat": "Siasat",
    "deccanchronicle.com": "Deccan Chronicle", "deccan chronicle": "Deccan Chronicle",
    "the hindu - hyderabad": "The Hindu", "the hindu": "The Hindu",
    "times of india - hyderabad": "The Times of India", "the times of india": "The Times of India",
    "new indian express - telangana": "The New Indian Express", "the new indian express": "The New Indian Express",
    "tv.rediff.com": "Rediff", "calcuttanews.net": "Calcutta News",
}


def canonical_publisher(name: str) -> str:
    base = re.sub(r"\s*\(via google news\)\s*$", "", name, flags=re.I).strip()
    return PUBLISHER_ALIASES.get(base.lower(), base)


before = nw["source_name"].copy()
nw["source_name"] = nw["source_name"].map(canonical_publisher)
CLEAN_LOG["news"]["label_standardisation"]["source_name (publisher aliases merged)"] = {
    "rows_changed": int((before != nw["source_name"]).sum()),
    "distinct_before": int(before.nunique()), "distinct_after": int(nw["source_name"].nunique())}

# multi-valued '|' fields: trim each item, drop empty items and repeated items
for c in ["crime_keywords", "locations"]:
    before = nw[c].copy()
    nw[c] = nw[c].map(lambda v: "|".join(dict.fromkeys(t.strip() for t in v.split("|") if t.strip()))
                      if isinstance(v, str) else v)
    k = int(((before != nw[c]) & before.notna()).sum())
    if k:
        CLEAN_LOG["news"]["label_standardisation"][f"{c} (list tidy)"] = k

# no Telangana place was matched → explicit category instead of NaN
n_loc = int(nw["locations"].isna().sum())
nw["locations"] = nw["locations"].fillna("Unknown")
CLEAN_LOG["news"]["imputation"]["locations"] = {"n": n_loc, "method": "constant 'Unknown'",
                                                "reason": "no Telangana place name matched in title/summary"}
nw = impute(nw, "news", protect={"summary"})

display(Markdown("**Cleaning log (values changed)**"))
for n in CLEAN_LOG:
    display(Markdown(f"`{n}`"))
    display(pd.DataFrame({k: [json.dumps(v, ensure_ascii=False) if v else "-"]
                          for k, v in CLEAN_LOG[n].items() if k not in ("dropped_columns", "dtype_changes",
                                                                         "duplicates_removed")}).T
            .rename(columns={0: "details"}))
""")

# 7 ------------------------------------------------------------------------------------------
md(r"""
## 7. Removal of irrelevant columns

Candidates are found automatically (completely empty, constant, or fully determined by another column) and then
checked against a **protected list** of core spatial, temporal and crime columns, which are never dropped. Every
dropped column is listed with its reason. Provenance values (source names and URLs) stay in the report, so
lineage is not lost.
""")
code(r"""
PROTECTED = {
    "official_crime_stats": {"year", "period_start", "period_end", "district_name", "police_unit", "unit_type",
                             "dataset", "legal_code_era", "crime_head", "crime_category", "is_violent",
                             "victim_gender", "victim_age_group", "place_of_occurrence", "cases", "admin_period",
                             "source_file"},
    "crime_summary": {"year", "district_name", "police_unit", "unit_type", "admin_period", "parent_district_pre2016",
                      "parent_district_lat", "parent_district_lon"},
    "news": {"article_id", "url", "title", "summary", "published_at", "fetched_at", "crime_keywords", "locations",
             "source_name", "source_type", "region_scoped_feed", "feed_url"},
}


PROVENANCE = {"source_name", "source_url", "geo_source"}


def determined_by(df: pd.DataFrame, col: str, other: str) -> bool:
    # True if every value of `other` maps to exactly one value of `col`.
    return bool(df.groupby(other, dropna=False)[col].nunique(dropna=False).max() == 1)


def find_drop_candidates(df: pd.DataFrame, name: str) -> dict[str, str]:
    reasons = {}
    for c in df.columns:
        if c in PROTECTED[name]:
            continue
        s = df[c]
        if s.isna().all():
            reasons[c] = "completely empty"
        elif s.nunique(dropna=False) == 1:
            reasons[c] = f"constant: every row is {s.iloc[0]!r}"
        else:
            for other in [o for o in df.columns if o in PROTECTED[name]]:   # deterministic order
                if df[other].nunique() < len(df) and determined_by(df, c, other) and s.nunique() <= df[other].nunique():
                    reasons[c] = f"redundant: fully determined by `{other}` ({s.nunique()} values)"
                    break
        if c in reasons and c in PROVENANCE:
            reasons[c] = "provenance metadata (values kept in this report); " + reasons[c]
    return reasons


def drop_columns(df: pd.DataFrame, name: str) -> pd.DataFrame:
    reasons = find_drop_candidates(df, name)
    for c, why in reasons.items():
        CLEAN_LOG[name]["dropped_columns"][c] = {"reason": why, "values": sorted(map(str, df[c].dropna().unique()))[:5]}
    return df.drop(columns=list(reasons))


ocs = drop_columns(ocs, "official_crime_stats")
cs = drop_columns(cs, "crime_summary")
nw = drop_columns(nw, "news")

dropped = pd.DataFrame([{"dataset": n, "column": c, "reason": v["reason"]}
                        for n in CLEAN_LOG for c, v in CLEAN_LOG[n]["dropped_columns"].items()])
display(dropped)
""")
md(r"""
**Kept on purpose**
* `article_id`: unique per row, so it looks like an "irrelevant ID". It is the primary key that later stages
  (`incident_sources.csv`, deduplication) join on, so it stays.
* `year` next to `period_start`: the integer year is the main time key for official data.
* `source_file`: lineage back to the NCRB table each row came from.
* `prev_year_compared`: shows which year a YoY figure is measured against. Because of reporting gaps (no
  2015, 2016 or 2023), it is not always `year - 1`.
""")

# 8 ------------------------------------------------------------------------------------------
md(r"""
## 8. Data type corrections

* Dates and timestamps → `datetime64` (news timestamps in UTC).
* Labels with few values → `category` (saves memory, keeps the label set fixed).
* Counts → nullable integer `Int32` / `Int64`, so missing values stay missing **without** turning counts into floats.
* Flags → `bool`.
""")
code(r"""
def convert_types(df: pd.DataFrame, name: str, spec: dict[str, str]) -> pd.DataFrame:
    df = df.copy()
    for c, t in spec.items():
        if c not in df:
            continue
        old = str(df[c].dtype)
        if t == "datetime":
            df[c] = pd.to_datetime(df[c], errors="raise")
        elif t == "datetime_utc":
            df[c] = pd.to_datetime(df[c], errors="raise", utc=True)
        elif t == "bool":
            df[c] = df[c].map({True: True, False: False, "True": True, "False": False}).astype(bool)
        elif t.startswith("Int"):
            vals = df[c].dropna()
            assert (vals == vals.round()).all(), f"{c} has non-integer values"
            df[c] = df[c].round().astype(t)
        else:
            df[c] = df[c].astype(t)
        if old != str(df[c].dtype):
            CLEAN_LOG[name]["dtype_changes"][c] = f"{old} -> {df[c].dtype}"
    return df


ocs = convert_types(ocs, "official_crime_stats", {
    "year": "Int16", "period_start": "datetime", "period_end": "datetime", "cases": "Int32", "is_violent": "bool",
    **{c: "category" for c in ["admin_period", "district_name", "police_unit", "unit_type", "dataset",
                               "legal_code_era", "crime_category", "victim_gender", "victim_age_group",
                               "place_of_occurrence", "source_file", "crime_head"]}})

count_cols = [c for c in cs.select_dtypes("number").columns
              if c not in ("year", "prev_year_compared") and not c.endswith(("_pct", "_lat", "_lon"))]
cs = convert_types(cs, "crime_summary", {
    "year": "Int16", "prev_year_compared": "Int16", **{c: "Int64" for c in count_cols},
    **{c: "category" for c in ["district_name", "police_unit", "unit_type", "admin_period", "parent_district_pre2016"]}})

nw = convert_types(nw, "news", {"published_at": "datetime_utc", "fetched_at": "datetime_utc",
                                "region_scoped_feed": "bool", "source_type": "category", "source_name": "category"})

display(pd.DataFrame([{"dataset": n, "column": c, "change": v}
                      for n in CLEAN_LOG for c, v in CLEAN_LOG[n]["dtype_changes"].items()]))
""")

# 9 ------------------------------------------------------------------------------------------
md(r"""
## 9. Duplicate handling

* **Exact duplicate rows** and **duplicate natural keys** are removed (keeping the first).
* **News**: the same story can arrive through two channels, e.g. a publisher's own feed and Google News.
  Titles are normalised (lower case, publisher suffix removed, punctuation removed) to find these. Cross-source
  copies are **reported but kept**: later stages (deduplication, source-reliability scoring) need to see that
  several outlets covered the same incident. Only rows with the same URL from the *same* source are removed.
""")
code(r"""
def drop_dupes(df: pd.DataFrame, name: str, key: list[str]) -> pd.DataFrame:
    n0 = len(df)
    df = df.drop_duplicates()
    exact = n0 - len(df)
    n1 = len(df)
    df = df.drop_duplicates(subset=key, keep="first")
    CLEAN_LOG[name]["duplicates_removed"] = {"exact_rows": exact, f"duplicate_key {key}": n1 - len(df)}
    return df.reset_index(drop=True)


ocs = drop_dupes(ocs, "official_crime_stats", KEYS["official_crime_stats"])
cs = drop_dupes(cs, "crime_summary", KEYS["crime_summary"])
nw = drop_dupes(nw, "news", ["source_name", "url"])
nw = drop_dupes(nw, "news", KEYS["news"]) if nw["article_id"].duplicated().any() else nw


def norm_title(t: str) -> str:
    t = re.sub(r"\s+[-|–]\s+[^-|–]{2,60}$", "", t)          # trailing " - Publisher"
    return re.sub(r"[^a-z0-9 ]", "", t.lower()).strip()


nw_title_key = nw["title"].map(norm_title)
cross = nw[nw_title_key.duplicated(keep=False)].assign(title_key=nw_title_key)
CLEAN_LOG["news"]["duplicates_removed"]["cross_source_same_story (kept)"] = int(nw_title_key.duplicated().sum())
display(pd.DataFrame({n: CLEAN_LOG[n]["duplicates_removed"] for n in CLEAN_LOG}).T.fillna(0))
display(cross[["source_name", "title", "published_at"]] if not cross.empty else Markdown("_No cross-source repeats._"))
""")

# 10 -----------------------------------------------------------------------------------------
md(r"""
## 10. Outlier inspection

Crime counts are heavily right-skewed: Hyderabad and Cyberabad report far more cases than rural districts.
That is **real signal, not error**, so outliers are flagged and plotted but **never removed**. The IQR rule is
applied on `log1p(cases)` within each crime head, so a unit counts as an outlier only when it is extreme *for
that type of crime*.
""")
code(r"""
def iqr_flags(values: pd.Series, k: float = 1.5) -> pd.Series:
    v = np.log1p(values.astype(float))
    q1, q3 = v.quantile([.25, .75])
    iqr = q3 - q1
    if iqr == 0:
        return pd.Series(False, index=values.index)
    return (v < q1 - k * iqr) | (v > q3 + k * iqr)


def as_plain(df: pd.DataFrame) -> pd.DataFrame:
    # Analysis copy: categories -> str (so plots only show observed labels), nullable ints -> float.
    out = df.copy()
    for c in out:
        if isinstance(out[c].dtype, pd.CategoricalDtype):
            out[c] = out[c].astype(str)
        elif pd.api.types.is_integer_dtype(out[c]) and out[c].dtype.name[0] == "I":
            out[c] = out[c].astype(float)
    return out


crime_rows = as_plain(ocs[ocs["crime_category"] != "Total / subtotal"])
flags = crime_rows.groupby("crime_head", observed=True)["cases"].transform(iqr_flags).astype(bool)
outliers = crime_rows[flags].sort_values("cases", ascending=False)
print(f"Flagged {len(outliers):,} of {len(crime_rows):,} rows ({100*len(outliers)/len(crime_rows):.1f}%) as within-head outliers")
display(outliers[["year", "police_unit", "dataset", "crime_head", "cases"]].head(15))
display(Markdown("**Police units that produce the most outlier flags**"))
display(outliers["police_unit"].value_counts().head(10).to_frame("outlier_rows"))

fig, axes = plt.subplots(1, 2, figsize=(16, 6))
sns.boxplot(data=crime_rows, x="dataset", y="cases", ax=axes[0], color="#8fb3de", fliersize=2)
axes[0].set_yscale("symlog", linthresh=10)
axes[0].set_ylim(bottom=0)
axes[0].tick_params(axis="x", rotation=25)
axes[0].set_title("Case counts per row, by source table (symlog scale)")
axes[0].set_ylabel("cases")
key_cols = ["murder", "rape", "robbery", "burglary", "dowry_deaths", "cyber_crimes_total", "ndps_drug_cases", "pocso"]
units = as_plain(cs[cs["unit_type"] != "State"])
long_key = units[key_cols].astype(float).melt(var_name="crime", value_name="cases").dropna()
sns.boxplot(data=long_key, y="crime", x="cases", ax=axes[1], color="#f0a986", fliersize=2)
axes[1].set_xscale("symlog", linthresh=10)
axes[1].set_xlim(left=0)
axes[1].set_title("Key crime heads per police unit-year (symlog scale)")
fig.tight_layout()
save_fig(fig, "04_outlier_boxplots")
plt.show()

yoy = units.filter(like="_yoy_pct")
fig, ax = plt.subplots(figsize=(12, 4.5))
sns.boxplot(data=yoy.melt(var_name="metric", value_name="pct").dropna(), x="pct", y="metric", ax=ax, color="#9ccaa0")
ax.axvline(0, color="grey", lw=1)
ax.set_title("Year-on-year % change. Extreme values come from small base counts (e.g. 2 → 59)")
save_fig(fig, "05_yoy_outliers")
plt.show()
outliers.to_csv(REPORT_DIR / "outliers_flagged.csv", index=False)
""")

# 11 -----------------------------------------------------------------------------------------
md(r"""
## 11. Post-cleaning validation

Each check returns pass/fail. The notebook stops with an error if any **hard** check fails.
""")
code(r"""
TG_LAT, TG_LON = (15.8, 19.95), (77.2, 81.35)   # Telangana bounding box
NOW = pd.Timestamp.now(tz="UTC")

checks = []


def check(dataset: str, name: str, ok: bool, detail="") -> None:
    checks.append({"dataset": dataset, "check": name, "passed": bool(ok), "detail": detail})


for n, df in {"official_crime_stats": ocs, "crime_summary": cs, "news": nw}.items():
    check(n, "no duplicate rows", df.duplicated().sum() == 0)
    check(n, "natural key unique", df.duplicated(KEYS[n]).sum() == 0, str(KEYS[n]))
    unexplained = [c for c in df if df[c].isna().any() and c not in CLEAN_LOG[n]["kept_missing"]]
    check(n, "every remaining NaN is documented", not unexplained, ", ".join(unexplained))
    txt = [c for c in df if is_text(df[c]) or isinstance(df[c].dtype, pd.CategoricalDtype)]
    blanks = sum(int((df[c].dropna().astype(str).str.strip() == "").sum()) for c in txt)
    check(n, "no blank / whitespace-only strings", blanks == 0, f"{blanks} found")

check("official_crime_stats", "cases are non-negative integers", (ocs["cases"] >= 0).all(), str(ocs["cases"].dtype))
check("official_crime_stats", "period_start <= period_end", (ocs["period_start"] <= ocs["period_end"]).all())
check("official_crime_stats", "year == year(period_start)", (ocs["period_start"].dt.year == ocs["year"]).all())
check("official_crime_stats", "years within 2001-2024", ocs["year"].between(2001, 2024).all(),
      f"years: {sorted(ocs['year'].unique().tolist())}")

lat, lon = cs["parent_district_lat"].dropna(), cs["parent_district_lon"].dropna()
check("crime_summary", "latitude inside Telangana", lat.between(*TG_LAT).all(), f"{lat.min():.3f} to {lat.max():.3f}")
check("crime_summary", "longitude inside Telangana", lon.between(*TG_LON).all(), f"{lon.min():.3f} to {lon.max():.3f}")
check("crime_summary", "lat/lon missing together", (cs["parent_district_lat"].isna() == cs["parent_district_lon"].isna()).all())
check("crime_summary", "no infinite YoY values", not np.isinf(cs.filter(like="_yoy_pct").astype(float)).any().any())
check("crime_summary", "count columns non-negative", (cs[count_cols].fillna(0) >= 0).all().all())

check("news", "published_at not in the future", (nw["published_at"] <= NOW).all())
check("news", "published_at <= fetched_at", (nw["published_at"] <= nw["fetched_at"]).all())
check("news", "no encoding damage left", not nw["title"].str.contains("�", regex=False).any())
check("news", "URLs are http(s)", nw["url"].str.match(r"^https?://").all())

gx = [pt[0] for f in geo["features"] for ring in (f["geometry"]["coordinates"] if f["geometry"]["type"] == "Polygon"
      else [r for p in f["geometry"]["coordinates"] for r in p]) for pt in ring]
gy = [pt[1] for f in geo["features"] for ring in (f["geometry"]["coordinates"] if f["geometry"]["type"] == "Polygon"
      else [r for p in f["geometry"]["coordinates"] for r in p]) for pt in ring]
check("geojson", "boundary coordinates are lon/lat inside Telangana",
      min(gx) >= TG_LON[0] and max(gx) <= TG_LON[1] and min(gy) >= TG_LAT[0] and max(gy) <= TG_LAT[1],
      f"lon {min(gx):.2f}-{max(gx):.2f}, lat {min(gy):.2f}-{max(gy):.2f}")

checks = pd.DataFrame(checks)
display(checks)
assert checks["passed"].all(), "Validation failed:\n" + checks[~checks["passed"]].to_string()
""")
code(r"""
CLEAN = {"official_crime_stats": ocs, "crime_summary": cs, "news": nw}
quality_after = {n: dataset_quality(CLEAN[n], KEYS[n]) for n in CLEAN}
ba = pd.concat({"before": pd.DataFrame(quality_before).T, "after": pd.DataFrame(quality_after).T}, axis=1)
ba = ba.swaplevel(axis=1).sort_index(axis=1, level=0, sort_remaining=False)
display(Markdown("### Before vs after data-quality report"))
display(ba)

dtype_report = pd.concat({n: pd.DataFrame({"before": raw[n].dtypes.astype(str),
                                           "after": CLEAN[n].dtypes.reindex(raw[n].columns).astype(str).replace("nan", "(dropped)")})
                          for n in CLEAN})
display(dtype_report[dtype_report["before"] != dtype_report["after"]])
""")
md(r"""
`missing_cells` after cleaning is **not zero**, and should not be. The remaining NaN are the structural or
undefined gaps from Section 5, each documented in `kept_missing`. `memory_mb` drops because of the `category`
and nullable-integer dtypes.
""")

# 12 -----------------------------------------------------------------------------------------
md(r"""
## 12. Exploratory data analysis

Two things to keep in mind when reading the official-data plots:
1. **Reporting eras are not directly comparable.** The 2001–2014 historical IPC table, the 2017–2022 NCRB
   district tables (IPC + SLL + women + cyber) and the 2024 BNS tables use different crime heads. There is no
   data for 2015, 2016 or 2023.
2. **`Total / subtotal` rows are excluded** from sums, so cases are not counted twice.
""")
code(r"""
crime_rows = as_plain(ocs[ocs["crime_category"] != "Total / subtotal"])
units_only = crime_rows[crime_rows["unit_type"] != "State"]

# 12.1 Temporal trend by source table
yearly = crime_rows.groupby(["year", "dataset"], observed=True)["cases"].sum().reset_index()
yearly["cases"] = yearly["cases"].astype(float)
fig, ax = plt.subplots(figsize=(13, 5.5))
sns.lineplot(data=yearly, x="year", y="cases", hue="dataset", marker="o", ax=ax)
for gap in (2015, 2016, 2023):
    ax.axvspan(gap - .5, gap + .5, color="grey", alpha=.15)
ax.set_title("Statewide recorded cases per year by source table (grey = no published data)")
ax.set_ylabel("cases")
ax.yaxis.set_major_formatter(plt.FuncFormatter(lambda v, _: f"{v/1000:.0f}k"))
save_fig(fig, "06_trend_by_dataset")
plt.show()

# 12.2 Long-run trend of comparable heads (state total row of the summary table)
state = as_plain(cs[cs["unit_type"] == "State"]).sort_values("year")
heads = ["murder", "attempt_to_murder", "rape", "robbery", "burglary", "dowry_deaths", "cruelty_by_husband_relatives"]
fig, axes = plt.subplots(2, 4, figsize=(17, 7), sharex=True)
for ax, h in zip(axes.flat, heads + ["cyber_crimes_total"]):
    ax.plot(state["year"], state[h].astype(float), marker="o", ms=4, color="#4c72b0")
    ax.set_title(h.replace("_", " "))
    ax.tick_params(axis="x", rotation=45)
fig.suptitle("Telangana statewide trend of key crime heads, 2001–2024", fontweight="bold")
fig.tight_layout()
save_fig(fig, "07_key_crime_trends")
plt.show()
""")
code(r"""
# 12.3 Crime-type frequency and imbalance
cat_tot = crime_rows.groupby("crime_category", observed=True)["cases"].sum().astype(float).sort_values()
head_tot = crime_rows.groupby("crime_head", observed=True)["cases"].sum().astype(float).sort_values(ascending=False)
fig, axes = plt.subplots(1, 2, figsize=(17, 6.5))
axes[0].barh(cat_tot.index.astype(str), cat_tot.values, color="#4c72b0")
axes[0].set_xscale("log")
axes[0].set_title("Total recorded cases by crime category (log scale)")
for i, v in enumerate(cat_tot.values):
    axes[0].text(v, i, f" {v:,.0f}", va="center", fontsize=8)
cum = head_tot.cumsum() / head_tot.sum() * 100
axes[1].plot(np.arange(1, len(cum) + 1), cum.values, color="#c44e52")
n80 = int((cum < 80).sum()) + 1
axes[1].axhline(80, ls="--", color="grey")
axes[1].axvline(n80, ls="--", color="grey")
axes[1].set_xscale("log")
axes[1].set_title(f"Imbalance: {n80} of {len(cum)} crime heads hold 80 % of all cases")
axes[1].set_xlabel("crime heads ranked by volume (log)")
axes[1].set_ylabel("cumulative % of cases")
fig.tight_layout()
save_fig(fig, "08_crime_type_imbalance")
plt.show()

top = head_tot.head(20)
fig, ax = plt.subplots(figsize=(11, 7))
sns.barplot(x=top.values, y=top.index, ax=ax, color="#55a868")
ax.set_title("Top 20 crime heads by total recorded cases (all years)")
ax.set_xlabel("cases")
save_fig(fig, "09_top_crime_heads")
plt.show()
""")
code(r"""
# 12.4 Spatial distribution across police units
unit_year = (units_only.groupby(["police_unit", "year"], observed=True)["cases"].sum().astype(float)
             .unstack("year"))
unit_year = unit_year.loc[unit_year.sum(axis=1).sort_values(ascending=False).index]
fig, ax = plt.subplots(figsize=(15, 10))
sns.heatmap(np.log10(unit_year.replace(0, np.nan)), cmap="rocket_r", ax=ax, cbar_kws={"label": "log10(cases)"},
            linewidths=.2)
ax.set_title("Recorded cases per police unit and year (log10). Blank = unit did not exist or no data")
save_fig(fig, "10_unit_year_heatmap")
plt.show()

latest = units_only[units_only["year"] == 2022].groupby(["police_unit", "unit_type"], observed=True)["cases"] \
    .sum().astype(float).reset_index().sort_values("cases", ascending=False)
fig, ax = plt.subplots(figsize=(11, 9))
sns.barplot(data=latest, y="police_unit", x="cases", hue="unit_type", dodge=False, ax=ax)
ax.set_title("Recorded cases by police unit, 2022 (IPC + SLL + women + cyber tables)")
save_fig(fig, "11_cases_by_unit_2022")
plt.show()
""")
code(r"""
# 12.5 Map: pre-2016 district boundaries with summary-table crime volume at district centroids
recent = units[units["year"].between(2017, 2022)]
geo_vol = (recent.groupby(["parent_district_pre2016", "parent_district_lat", "parent_district_lon"], observed=True)
           [["murder", "rape", "robbery", "burglary", "cyber_crimes_total"]].sum().astype(float))
geo_vol["total"] = geo_vol.sum(axis=1)
geo_vol = geo_vol.reset_index()

fig, ax = plt.subplots(figsize=(9, 9))
for f in geo["features"]:
    g = f["geometry"]
    polys = [g["coordinates"]] if g["type"] == "Polygon" else g["coordinates"]
    for p in polys:
        ring = np.array(p[0])
        ax.fill(ring[:, 0], ring[:, 1], color="#eef2f7", ec="#7a8ca5", lw=.8)
    c = np.array(polys[0][0]).mean(axis=0)
    ax.text(c[0], c[1] - .12, f["properties"]["D_N"].title(), ha="center", fontsize=7, color="#4a5568")
sc = ax.scatter(geo_vol["parent_district_lon"], geo_vol["parent_district_lat"], s=geo_vol["total"] / geo_vol["total"].max() * 2500,
                c=geo_vol["total"], cmap="Reds", alpha=.75, ec="k", lw=.5)
plt.colorbar(sc, ax=ax, shrink=.6, label="murder + rape + robbery + burglary + cyber (2017-22)")
ax.set_aspect("equal")
ax.set_xlabel("longitude")
ax.set_ylabel("latitude")
ax.set_title("Spatial concentration of key crimes by parent district")
save_fig(fig, "12_crime_map")
plt.show()
""")
code(r"""
# 12.6 Victim and place attributes
fig, axes = plt.subplots(1, 3, figsize=(18, 5))
for ax, col in zip(axes, ["victim_gender", "victim_age_group", "place_of_occurrence"]):
    s = crime_rows[crime_rows[col] != "Unspecified"].groupby(col, observed=True)["cases"].sum().astype(float)
    s = s[s > 0].sort_values()
    ax.barh(s.index.astype(str), s.values, color="#8172b3")
    ax.set_title(f"{col.replace('_', ' ')} (rows where recorded)")
    ax.set_xlabel("cases")
fig.tight_layout()
save_fig(fig, "13_victim_place_attributes")
plt.show()

# 12.7 Distributions of numeric features
dist_cols = ["murder", "rape", "robbery", "burglary", "cruelty_by_husband_relatives", "cyber_crimes_total",
             "ndps_drug_cases", "total_cognizable_ipc_crimes"]
fig, axes = plt.subplots(2, 4, figsize=(18, 7.5))
for ax, c in zip(axes.flat, dist_cols):
    v = units[c].dropna().astype(float)
    sns.histplot(np.log1p(v), kde=True, ax=ax, color="#4c72b0", bins=25)
    ax.set_title(f"{c.replace('_', ' ')}\nskew={stats.skew(v):.2f} (raw)")
    ax.set_xlabel("log1p(count)")
fig.suptitle("Distribution of crime counts per police unit-year (log1p), with density", fontweight="bold")
fig.tight_layout()
save_fig(fig, "14_numeric_distributions")
plt.show()
""")
code(r"""
# 12.8 News data: time, source, crime terms and places
fig, axes = plt.subplots(2, 2, figsize=(17, 10))
daily = nw.set_index("published_at").resample("D").size()
axes[0, 0].bar(daily.index, daily.values, color="#4c72b0", width=.8)
axes[0, 0].set_title("Articles per publication day")
axes[0, 0].tick_params(axis="x", rotation=45)
src = nw["source_name"].value_counts()
axes[0, 1].barh(src.index[::-1].astype(str), src.values[::-1], color="#55a868")
axes[0, 1].set_title("Articles by publisher (after alias merging)")
kw = nw["crime_keywords"].str.split("|").explode().str.lower().value_counts().head(15)
axes[1, 0].barh(kw.index[::-1], kw.values[::-1], color="#c44e52")
axes[1, 0].set_title("Most frequent crime terms in news")
loc = nw.loc[nw["locations"] != "Unknown", "locations"].str.split("|").explode().value_counts().head(15)
axes[1, 1].barh(loc.index[::-1], loc.values[::-1], color="#8172b3")
axes[1, 1].set_title("Most frequent Telangana places in news")
fig.tight_layout()
save_fig(fig, "15_news_overview")
plt.show()
print(f"News window: {nw['published_at'].min():%Y-%m-%d} to {nw['published_at'].max():%Y-%m-%d}, "
      f"{len(nw)} articles, {(nw['locations'] == 'Unknown').sum()} without a Telangana place")
""")

# 13 -----------------------------------------------------------------------------------------
md(r"""
## 13. Feature relationship analysis

All of these are statistical measures, **no trained models**:
* **Spearman correlation** between crime heads. It is rank-based, so heavy tails do not dominate. It is
  computed on 2017–2022 so every column covers the same rows.
* **Cramér's V** between the categorical attributes of the official data (how much one label tells you about another).
* **Kruskal–Wallis**: do case counts differ between unit types or legal-code eras?
* **Temporal persistence**: rank correlation of a unit's crime volume in year *t* and year *t + 1*. This is a
  direct check of how much past crime levels say about the next year, which matters for spatio-temporal prediction.
""")
code(r"""
modern = units[units["year"].between(2017, 2022)]
corr_cols = [c for c in count_cols if modern[c].notna().all() and modern[c].astype(float).std() > 0]
corr = modern[corr_cols].astype(float).corr(method="spearman")
fig, ax = plt.subplots(figsize=(13, 11))
mask = np.triu(np.ones_like(corr, dtype=bool), k=1)
sns.heatmap(corr, mask=mask, cmap="vlag", center=0, vmin=-1, vmax=1, annot=True, fmt=".2f", annot_kws={"size": 7},
            square=True, ax=ax, cbar_kws={"shrink": .7, "label": "Spearman ρ"})
ax.set_title("Spearman correlation of crime heads across police unit-years (2017-2022)")
save_fig(fig, "16_correlation_heatmap")
plt.show()

pairs = corr.where(~np.tril(np.ones_like(corr, dtype=bool))).stack().dropna().sort_values(ascending=False)
display(Markdown("**Strongest and weakest pairwise relationships**"))
display(pd.concat([pairs.head(8), pairs.tail(5)]).to_frame("spearman_rho").round(3))
""")
code(r"""
def cramers_v(x: pd.Series, y: pd.Series) -> float:
    ct = pd.crosstab(x, y)
    if min(ct.shape) < 2:
        return np.nan
    chi2 = stats.chi2_contingency(ct, correction=False)[0]
    n = ct.values.sum()
    r, k = ct.shape
    phi2 = max(0, chi2 / n - (k - 1) * (r - 1) / (n - 1))
    rc, kc = r - (r - 1) ** 2 / (n - 1), k - (k - 1) ** 2 / (n - 1)
    return float(np.sqrt(phi2 / max(1e-12, min(kc - 1, rc - 1))))


cat_feats = ["dataset", "crime_category", "unit_type", "legal_code_era", "victim_gender", "victim_age_group",
             "place_of_occurrence", "is_violent"]
cv = pd.DataFrame(index=cat_feats, columns=cat_feats, dtype=float)
for a in cat_feats:
    for b in cat_feats:
        cv.loc[a, b] = 1.0 if a == b else cramers_v(crime_rows[a], crime_rows[b])
fig, ax = plt.subplots(figsize=(9, 7.5))
sns.heatmap(cv, annot=True, fmt=".2f", cmap="mako_r", vmin=0, vmax=1, square=True, ax=ax)
ax.set_title("Cramér's V between categorical attributes (bias-corrected)")
save_fig(fig, "17_cramers_v")
plt.show()

nonzero = crime_rows[crime_rows["cases"] > 0]
for col in ["unit_type", "legal_code_era", "is_violent"]:
    groups = [g["cases"].astype(float).values for _, g in nonzero.groupby(col, observed=True)]
    h, p = stats.kruskal(*groups)
    med = nonzero.groupby(col, observed=True)["cases"].median().to_dict()
    print(f"Kruskal-Wallis cases ~ {col:15s} H={h:9.1f}  p={p:.2e}  medians={med}")

ct = pd.crosstab(crime_rows["unit_type"], crime_rows["crime_category"], values=crime_rows["cases"].astype(float),
                 aggfunc="sum", normalize="index") * 100
fig, ax = plt.subplots(figsize=(15, 3.8))
sns.heatmap(ct, annot=True, fmt=".1f", cmap="YlOrRd", ax=ax, cbar_kws={"label": "% of unit type's cases"})
ax.set_title("Crime mix by police unit type (% of cases)")
save_fig(fig, "18_crime_mix_by_unit_type")
plt.show()
""")
code(r"""
# Temporal persistence: does a unit's volume in year t rank-predict year t+1?
per_unit_year = units_only.groupby(["police_unit", "dataset", "year"], observed=True)["cases"].sum().astype(float).reset_index()
rows = []
for ds, g in per_unit_year.groupby("dataset", observed=True):
    w = g.pivot(index="police_unit", columns="year", values="cases")
    years = sorted(w.columns)
    for y0, y1 in zip(years, years[1:]):
        if y1 - y0 != 1:
            continue
        pair = w[[y0, y1]].dropna()
        if len(pair) > 5:
            rows.append({"dataset": ds, "from": y0, "to": y1, "units": len(pair),
                         "spearman": stats.spearmanr(pair[y0], pair[y1])[0]})
persist = pd.DataFrame(rows)
fig, ax = plt.subplots(figsize=(12, 4.5))
sns.lineplot(data=persist, x="to", y="spearman", hue="dataset", marker="o", ax=ax)
ax.set_ylim(0, 1.02)
ax.set_title("Year-to-year rank persistence of police-unit crime volume (Spearman ρ, t vs t+1)")
ax.set_xlabel("year t+1")
save_fig(fig, "19_temporal_persistence")
plt.show()
display(persist.groupby("dataset")["spearman"].agg(["mean", "min", "max", "count"]).round(3))
""")

# 14 -----------------------------------------------------------------------------------------
md(r"""
## 14. Summary of important observations

The numbers below are computed from the cleaned data, so they stay correct if the inputs are refreshed.
""")
code(r"""
violent_share = (crime_rows.loc[crime_rows["is_violent"], "cases"].sum() / crime_rows["cases"].sum() * 100)
cyber = state.set_index("year")["cyber_crimes_total"].astype(float).dropna()
hyd_units = ["Hyderabad Commissionerate", "Cyberabad Commissionerate", "Rachakonda Commissionerate"]
y22 = units_only[units_only["year"] == 2022]
metro_share = y22[y22["police_unit"].isin(hyd_units)]["cases"].sum() / y22["cases"].sum() * 100
obs = [
    f"Official data covers **{ocs['year'].nunique()} years** ({ocs['year'].min()}–{ocs['year'].max()}, no 2015/2016/2023), "
    f"**{ocs['police_unit'].nunique()} police units** and **{ocs['crime_head'].nunique()} crime heads**.",
    f"Crime volume is very imbalanced: **{n80} of {len(cum)} heads** account for 80 % of recorded cases.",
    f"The three Hyderabad metro commissionerates recorded **{metro_share:.0f} %** of all 2022 cases. Spatial concentration is strong.",
    f"Cyber crime rose from **{cyber.iloc[0]:,.0f} ({int(cyber.index[0])})** to **{cyber.iloc[-1]:,.0f} ({int(cyber.index[-1])})** statewide, "
    f"the fastest-growing category.",
    f"Violent and bodily-harm heads make up **{violent_share:.1f} %** of recorded cases.",
    f"Year-to-year rank persistence of unit crime volume averages **ρ = {persist['spearman'].mean():.2f}**. "
    f"Past levels are a strong baseline signal for spatio-temporal prediction.",
    f"Missing values in the summary table are **structural** (era-dependent reporting). None were imputed, so no "
    f"crime counts were invented.",
    f"News: **{len(nw)} articles** over {(nw['published_at'].max() - nw['published_at'].min()).days} days, "
    f"{nw['source_name'].nunique()} publishers after alias merging. "
    f"{(nw['locations'] == 'Unknown').sum()} articles have no Telangana place and need review in the NLP stage.",
]
display(Markdown("\n".join(f"* {o}" for o in obs)))
""")
md(r"""
**Recommendations for the next phase (feature extraction & preprocessing)**
* Model each reporting era separately, or map crime heads to the shared `crime_category` before joining eras.
  Raw crime heads are not comparable across 2014 → 2017 → 2024.
* District boundaries changed in 2016 (10 → 33 districts). Use `parent_district_pre2016` (crime summary) to
  aggregate up when you need a consistent spatial unit over time.
* Counts are heavy-tailed: use log or rate transforms (per population) when preprocessing, not raw counts.
* Keep the structural NaN as NaN, or add explicit "not reported" indicators. Do not fill them with 0.
* News volume is still small (one month). The incident pipeline (NLP extraction, deduplication) should run for
  longer before news can be used as a temporal signal.
""")

# 15 -----------------------------------------------------------------------------------------
md(r"""
## 15. Final cleaned dataset overview and export

Files are written to new paths only. The checksums recorded at load time are compared again to prove the
original datasets were not modified.
""")
code(r"""
OUTPUT_FILES = {
    "official_crime_stats": OUT_DATA / "official_crime_stats_clean.csv",
    "crime_summary": OUT_DATA / "telangana_crime_summary_clean.csv",
    "news": OUT_DATA / "raw_news_clean.csv",
}
assert not set(OUTPUT_FILES.values()) & set(PRIMARY.values()), "refusing to overwrite an original file"

schema = {}
for n, path in OUTPUT_FILES.items():
    df = CLEAN[n]
    df.to_csv(path, index=False, date_format="%Y-%m-%dT%H:%M:%SZ" if n == "news" else "%Y-%m-%d")
    schema[path.name] = {c: str(t) for c, t in df.dtypes.items()}
(OUT_DATA / "schema.json").write_text(json.dumps(schema, indent=2), encoding="utf-8")

for n, df in CLEAN.items():
    display(Markdown(f"### `{OUTPUT_FILES[n].relative_to(ROOT).as_posix()}`: {df.shape[0]:,} rows × {df.shape[1]} columns"))
    display(pd.DataFrame({"dtype": df.dtypes.astype(str), "missing": df.isna().sum(), "n_unique": df.nunique()}).T)
    display(df.head(3))

changed = [p for p, h in ORIGINAL_CHECKSUMS.items() if md5(ROOT / p) != h]
assert not changed, f"original files changed: {changed}"
print(f"Verified: all {len(ORIGINAL_CHECKSUMS)} original files are unchanged.")
""")
code(r"""
def to_jsonable(o):
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating,)):
        return float(o)
    if isinstance(o, (np.bool_,)):
        return bool(o)
    return str(o)


report = {
    "generated_at": pd.Timestamp.now(tz="UTC").isoformat(),
    "inputs": inventory.to_dict("records"),
    "quality_before": quality_before, "quality_after": quality_after,
    "cleaning_log": CLEAN_LOG,
    "validation": checks.to_dict("records"),
    "outliers_flagged": int(len(outliers)),
    "outputs": {n: p.relative_to(ROOT).as_posix() for n, p in OUTPUT_FILES.items()},
    "figures": SAVED_FIGURES,
    "observations": obs,
}
(REPORT_DIR / "data_cleaning_report.json").write_text(json.dumps(report, indent=2, default=to_jsonable), encoding="utf-8")


def md_table(df: pd.DataFrame) -> str:
    df = df.reset_index() if df.index.name or not isinstance(df.index, pd.RangeIndex) else df
    cols = [str(c) for c in df.columns]
    lines = ["| " + " | ".join(cols) + " |", "|" + "---|" * len(cols)]
    def fmt(v):
        if v is None or (isinstance(v, float) and np.isnan(v)):
            return ""
        if isinstance(v, (float, np.floating)) and float(v).is_integer():
            return f"{int(v):,}" if abs(v) >= 10000 else str(int(v))
        return str(v).replace("|", "/")
    lines += ["| " + " | ".join(fmt(v) for v in row) + " |" for row in df.itertuples(index=False)]
    return "\n".join(lines)


sec = ["# Data Cleaning Report", "",
       f"Generated by `notebooks/01_data_cleaning_and_eda.ipynb` on {report['generated_at'][:19]} UTC.",
       "Original files in `data/` were not modified (MD5 verified).", "",
       "## Inputs", md_table(inventory), "",
       "## Before vs after", md_table(pd.DataFrame(quality_before).T.add_suffix(" (before)")
                                      .join(pd.DataFrame(quality_after).T.add_suffix(" (after)"))
                                      .rename_axis("dataset")), ""]
for n, log in CLEAN_LOG.items():
    sec += [f"## `{n}`", ""]
    sec += ["### Dropped columns", md_table(pd.DataFrame([{"column": c, "reason": v["reason"]}
                                                          for c, v in log["dropped_columns"].items()]))
            if log["dropped_columns"] else "_none_", ""]
    sec += ["### Missing-value handling"]
    mv = [{"column": c, "action": f"imputed ({v['method']})", "n": v["n"], "reason": v["reason"]}
          for c, v in log["imputation"].items()]
    mv += [{"column": c, "action": "kept as NaN", "n": v["n"], "reason": v["reason"]} for c, v in log["kept_missing"].items()]
    sec += [md_table(pd.DataFrame(mv)) if mv else "_no missing values_", ""]
    sec += ["### Data type corrections", md_table(pd.DataFrame([{"column": c, "change": v} for c, v in
                                                               log["dtype_changes"].items()])) if log["dtype_changes"] else "_none_", ""]
    sec += ["### Duplicates", md_table(pd.DataFrame([log["duplicates_removed"]])), ""]
    other = {k: log[k] for k in ("null_standardisation", "encoding_repair", "label_standardisation") if log[k]}
    if other:
        sec += ["### Text and label fixes", "```json", json.dumps(other, indent=2, default=to_jsonable), "```", ""]
sec += ["## Validation", md_table(checks), "",
        f"## Outliers\n{len(outliers):,} rows flagged (IQR on log1p within crime head) and **kept**. See `reports/outliers_flagged.csv`.", "",
        "## Key observations", *[f"* {o.replace('**', '')}" for o in obs], "",
        "## Figures", *[f"* `{f}`" for f in SAVED_FIGURES]]
(REPORT_DIR / "data_cleaning_report.md").write_text("\n".join(sec), encoding="utf-8")
print("Report written:", (REPORT_DIR / "data_cleaning_report.md").relative_to(ROOT).as_posix())
print(f"{len(SAVED_FIGURES)} figures saved to", FIG_DIR.relative_to(ROOT).as_posix())
""")

# --------------------------------------------------------------------------------------------
nb = nbf.v4.new_notebook()
nb.cells = [nbf.v4.new_markdown_cell(s) if t == "md" else nbf.v4.new_code_cell(s) for t, s in CELLS]
nb.metadata["kernelspec"] = {"name": "python3", "display_name": "Python 3", "language": "python"}
nb.metadata["language_info"] = {"name": "python"}
out = Path(__file__).with_name("01_data_cleaning_and_eda.ipynb")
nbf.write(nb, out)
print("wrote", out)
