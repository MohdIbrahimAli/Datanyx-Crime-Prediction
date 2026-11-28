"""Generate notebooks/02_spatiotemporal_h3_features.ipynb.

    .venv/Scripts/python notebooks/build_spatiotemporal_notebook.py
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
# Spatial Engineering with H3 & Spatio-Temporal Feature Extraction
### Spatial-Temporal Crime Prediction and Early Detection System (Telangana)

## 1. Project overview and objective

This notebook turns the cleaned crime data from `01_data_cleaning_and_eda.ipynb` into a **geographically indexed,
temporally aggregated, leakage-safe feature dataset**, using Uber's H3 hexagonal grid. The steps are:
records → H3 cells → cell × time-bucket aggregates → a continuous grid that separates true zeros from
unobserved periods → lagged, rolling and neighbour features.

**Scope:** spatial and temporal engineering only. No models, no prediction, no model-based feature
importance, no scraping, no external data.

### What the cleaned data can and cannot support (read this first)

| Source | Spatial detail | Temporal detail | Use here |
|---|---|---|---|
| NCRB official statistics | Police-unit level. Coordinates exist only as the **centroid of the parent (pre-2016) district**, i.e. 10 distinct points | **Calendar year** only (2001–2014, 2017–2022, 2024) | Yearly H3 grid. This is the main modelling table |
| News reports (RSS + GDELT) | Place **names** only, resolved to parent-district centroids with local administrative data | **Publication** timestamp (to the second) | Daily / weekly / monthly grids, over ~1 week of continuous coverage |

There are **no incident-level coordinates and no incident times** anywhere in the project data. So:
* H3 cells represent **district-centroid locations**, not exact crime spots. Finer resolutions do not add detail.
* Daily, weekly and monthly outputs come from **news reports**, which are counts of *reported stories*, not
  of crimes. The hour is the **publication** hour, not the time of the crime.
* Official data has no month, day or hour, so those fields are **left empty, never invented**.

Every output keeps a `geo_precision` / `temporal_resolution` column so later stages cannot mistake this
granularity for incident-level precision.
""")

# 2 ==========================================================================================
md(r"""
## 2. Imports and library setup

All tunable settings are in one `CONFIG` block. Change `PRIMARY_RES`, `NEIGHBOR_K`, `LAGS` or `ROLL_WINDOWS` and
re-run the notebook to experiment.
""")
code(r"""
import hashlib
import json
import re
import warnings
from pathlib import Path

import folium
import geopandas as gpd
import h3
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns
from IPython.display import Markdown, display
from matplotlib.colors import LogNorm, Normalize
from scipy import stats
from shapely.geometry import Point, Polygon

warnings.filterwarnings("ignore", category=FutureWarning)
pd.set_option("display.max_columns", 80)
pd.set_option("display.width", 220)

ROOT = Path.cwd().parent if Path.cwd().name == "notebooks" else Path.cwd()
CLEAN_DIR = ROOT / "data" / "processed" / "cleaned"
GEOJSON = ROOT / "data" / "official" / "raw_github" / "telangana_districts.geojson"
OUT = ROOT / "spatiotemporal_outputs"
PLOTS = OUT / "plots"
PLOTS.mkdir(parents=True, exist_ok=True)

CONFIG = {
    "H3_RESOLUTIONS": [3, 4, 5, 6],      # every resolution gets its own column
    "PRIMARY_RES": None,                 # None = choose automatically (Section 7)
    "NEIGHBOR_K": None,                  # None = choose automatically (Section 7)
    "LOCAL_TZ": "Asia/Kolkata",
    "NEWS_FREQS": ["D", "W", "M"],       # daily, weekly (Mon-start), monthly
    "OFFICIAL_FREQ": "Y",                # NCRB is annual
    "LAGS": {"D": [1, 2, 3, 7], "W": [1, 2, 3], "M": [1, 2, 3], "Y": [1, 2, 3]},
    "ROLL_WINDOWS": {"D": [3, 7], "W": [2, 4], "M": [3], "Y": [3, 5]},
    "MAX_GRID_ROWS": 5_000_000,          # refuse to build a cell x time product larger than this
    "TG_BBOX": {"lat": (15.8, 19.95), "lon": (77.2, 81.35)},
}
FREQ_NAME = {"D": "daily", "W": "weekly", "M": "monthly", "Y": "yearly"}

sns.set_theme(style="whitegrid", context="notebook")
plt.rcParams.update({"figure.dpi": 110, "savefig.dpi": 150, "savefig.bbox": "tight", "axes.titleweight": "bold"})
SAVED_PLOTS: list[str] = []


def save_fig(fig, name: str) -> None:
    path = PLOTS / f"{name}.png"
    fig.savefig(path)
    SAVED_PLOTS.append(path.relative_to(ROOT).as_posix())


def slug(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", str(s).lower()).strip("_")


print("h3", h3.__version__, "| geopandas", gpd.__version__, "| folium", folium.__version__, "| pandas", pd.__version__)
""")

# 3 ==========================================================================================
md(r"""
## 3. Load cleaned datasets

The cleaned CSVs are read-only inputs. Their MD5 checksums are recorded here and checked again at export.
`schema.json`, written by the cleaning notebook, restores the intended dtypes.
""")
code(r"""
def md5(p: Path) -> str:
    return hashlib.md5(p.read_bytes()).hexdigest()


files = sorted(CLEAN_DIR.glob("*.csv"))
INPUT_CHECKSUMS = {p.name: md5(p) for p in files}
schema = json.loads((CLEAN_DIR / "schema.json").read_text()) if (CLEAN_DIR / "schema.json").exists() else {}


def load_clean(path: Path) -> pd.DataFrame:
    df = pd.read_csv(path, low_memory=False)
    for col, t in schema.get(path.name, {}).items():
        if col not in df:
            continue
        if t.startswith("datetime64"):
            df[col] = pd.to_datetime(df[col], utc="UTC" in t)
        elif t == "bool":
            df[col] = df[col].astype(bool)
        elif t.startswith("Int"):
            df[col] = df[col].astype(t)
    return df


datasets = {p.stem.replace("_clean", ""): load_clean(p) for p in files}
display(pd.DataFrame({n: {"rows": len(d), "cols": d.shape[1]} for n, d in datasets.items()}).T)
""")

# 4 ==========================================================================================
md(r"""
## 4. Schema mapping and validation

Columns are matched to internal **roles** (latitude, longitude, timestamp, category, severity, …) by name
patterns, so a renamed column is still found. The resulting role map decides which datasets can be used for
spatial-temporal work.
""")
code(r"""
ROLE_PATTERNS = {
    "id":        [r"^(incident|article|record)_?id$", r"^id$"],
    "latitude":  [r"^lat(itude)?$", r"_lat$", r"latitude"],
    "longitude": [r"^(lon|lng|long)(gitude)?$", r"_(lon|lng)$", r"longitude"],
    "timestamp": [r"^(timestamp|datetime|occurred_at|published_at)$", r"_at$"],
    "period":    [r"^period_start$", r"^date$"],
    "year":      [r"^year$"],
    "category":  [r"^crime_category$", r"^(category|crime_type|offense_type)$"],
    "detail":    [r"^crime_head$", r"^crime_keywords$", r"description"],
    "severity":  [r"^severity$", r"^is_violent$"],
    "count":     [r"^cases$", r"^(count|incidents?)$"],
    "place":     [r"^locations?$", r"^police_unit$", r"^district_name$"],
}


def detect_roles(df: pd.DataFrame) -> dict[str, str | None]:
    roles = {}
    for role, pats in ROLE_PATTERNS.items():
        roles[role] = next((c for p in pats for c in df.columns if re.search(p, c)), None)
    return roles


role_map = pd.DataFrame({n: detect_roles(d) for n, d in datasets.items()}).T
display(role_map)

usability = []
for n, r in role_map.iterrows():
    spatial = "coordinates" if pd.notna(r["latitude"]) else ("place names" if pd.notna(r["place"]) else "none")
    temporal = "timestamp" if pd.notna(r["timestamp"]) else ("year" if pd.notna(r["year"]) else "none")
    usability.append({"dataset": n, "spatial": spatial, "temporal": temporal})
display(pd.DataFrame(usability))
""")
md(r"""
* `official_crime_stats` has categories, a violent/non-violent flag, counts and a year, but **no coordinates**.
  Coordinates come from `telangana_crime_summary`, which maps every police unit to its parent-district centroid.
  The mapping is checked to be constant per unit below.
* `raw_news` has an exact timestamp, but only **place names**.
* `telangana_crime_summary` is a wide re-shape of the same NCRB counts. It is used **only** as the
  unit → coordinate lookup, so no counts are counted twice.
""")
code(r"""
off_raw, summ, news_raw = datasets["official_crime_stats"], datasets["telangana_crime_summary"], datasets["raw_news"]

# police unit -> parent district centroid (validated to be one coordinate per unit)
geo_cols = ["parent_district_pre2016", "parent_district_lat", "parent_district_lon"]
unit_geo = summ.dropna(subset=["parent_district_lat"])[["police_unit", "district_name"] + geo_cols]
assert unit_geo.groupby("police_unit")[geo_cols].nunique().max().max() == 1, "unit has several coordinates"
unit_geo = unit_geo.drop_duplicates("police_unit")
parent_coords = unit_geo.drop_duplicates("parent_district_pre2016").set_index("parent_district_pre2016")[
    ["parent_district_lat", "parent_district_lon"]]
missing_units = set(off_raw["police_unit"]) - set(unit_geo["police_unit"])
print(f"{unit_geo['police_unit'].nunique()} police units -> {len(parent_coords)} distinct coordinates; "
      f"units without coordinates: {missing_units or 'none'}")

# category coverage: which categories NCRB published in which year (needed to tell 0 from 'not reported')
# Only rows with counts_toward_total are summed: total_* heads, parent heads whose sub-heads are also stored and
# the CRIME_AGAINST_WOMEN / CYBER views are excluded (docs/data-rules.md R1, R2; docs/adr/0009).
CATEGORY_COVERAGE = (off_raw[off_raw["counts_toward_total"]]
                     .groupby(["year", "crime_category"]).size().unstack(fill_value=0) > 0)
""")
code(r"""
# ---- Official records: one row per (year, police unit, crime head, victim/place attributes) with cases > 0 ----
off = off_raw[off_raw["counts_toward_total"] & (off_raw["cases"] > 0)].copy()
off = off.merge(unit_geo[["police_unit"] + geo_cols], on="police_unit", how="left", validate="many_to_one")
key = off[["year", "police_unit", "dataset", "crime_head", "victim_gender", "victim_age_group",
           "place_of_occurrence"]].astype(str).agg("|".join, axis=1)
official_records = pd.DataFrame({
    "record_id": "NCRB-" + key.map(lambda s: hashlib.sha1(s.encode()).hexdigest()[:12]),
    "source": "official_ncrb",
    "record_type": "annual_aggregate",
    "incident_count": off["cases"].astype(int),
    "crime_category": off["crime_category"],
    "crime_detail": off["crime_head"],
    "is_violent": off["is_violent"].astype("boolean"),
    "dataset": off["dataset"],
    "legal_code_era": off["legal_code_era"],
    "victim_gender": off["victim_gender"],
    "victim_age_group": off["victim_age_group"],
    "place_of_occurrence": off["place_of_occurrence"],
    "police_unit": off["police_unit"],
    "unit_type": off["unit_type"],
    "place_name": off["parent_district_pre2016"],
    "latitude": off["parent_district_lat"],
    "longitude": off["parent_district_lon"],
    "geo_precision": "parent_district_centroid",
    "timestamp_utc": pd.Series(pd.NaT, index=off.index, dtype="datetime64[ns, UTC]"),
    "period_start": off["period_start"],
    "period_end": off["period_end"],
    "temporal_resolution": "year",
})
assert official_records["record_id"].is_unique
print(f"official records: {len(official_records):,} rows with cases > 0 "
      f"({official_records['incident_count'].sum():,} cases); zero rows are handled by the grid, not dropped as data")
""")
md(r"""
### Resolving news place names to coordinates (local data only)

Only **local, verifiable administrative data** is used. No geocoding service is called.
1. The 33 current district names and 10 parent districts come from the cleaned summary table, with their
   parent-district centroids.
2. A small, explicit **alias table** maps localities and post-2016 district names that NCRB does not report
   separately (e.g. *Gachibowli*, *Medchal*, *Hanamkonda*) to the parent district they lie in. Each entry
   is a matter of administrative fact and can be reviewed below.
3. `Telangana` alone is state-level: it has **no point location**, so the record is excluded from spatial
   aggregation (but kept in the indexed file with a reason).
4. When an article names several places, the **most specific** one is used (locality > district), then the
   first listed. Multi-place articles are flagged.
""")
code(r"""
# locality / new-district name -> parent (pre-2016) district.  Reviewed administrative mapping.
ADMIN_ALIASES = {
    # --- Cyberabad / Rachakonda-side suburbs and mandals: Ranga Reddy district before 2016 ---
    "Rangareddy": "Ranga Reddy", "Medchal": "Ranga Reddy", "Malkajgiri": "Ranga Reddy", "Keesara": "Ranga Reddy",
    "Shamshabad": "Ranga Reddy", "Chevella": "Ranga Reddy", "Gachibowli": "Ranga Reddy", "Madhapur": "Ranga Reddy",
    "HITEC City": "Ranga Reddy", "Vanasthalipuram": "Ranga Reddy", "Cyberabad": "Ranga Reddy",
    "Rachakonda": "Ranga Reddy",   # NCRB Rachakonda -> Ranga Reddy as documented (data rules R7)
    "Kondapur": "Ranga Reddy", "Kukatpally": "Ranga Reddy", "Miyapur": "Ranga Reddy", "Chandanagar": "Ranga Reddy",
    "KPHB": "Ranga Reddy", "LB Nagar": "Ranga Reddy", "L.B. Nagar": "Ranga Reddy", "Uppal": "Ranga Reddy",
    "Hayathnagar": "Ranga Reddy", "Nacharam": "Ranga Reddy", "Ghatkesar": "Ranga Reddy", "Kompally": "Ranga Reddy",
    "Alwal": "Ranga Reddy", "Rajendranagar": "Ranga Reddy", "Narsingi": "Ranga Reddy", "Manikonda": "Ranga Reddy",
    "Kokapet": "Ranga Reddy", "Nanakramguda": "Ranga Reddy", "Financial District": "Ranga Reddy",
    "Bachupally": "Ranga Reddy", "Bachupalli": "Ranga Reddy", "Nizampet": "Ranga Reddy",
    "Quthbullapur": "Ranga Reddy", "Jeedimetla": "Ranga Reddy", "Balanagar": "Ranga Reddy",
    "Moosapet": "Ranga Reddy", "Kushaiguda": "Ranga Reddy", "Saroornagar": "Ranga Reddy", "Meerpet": "Ranga Reddy",
    "Pahadishareef": "Ranga Reddy", "Shamirpet": "Ranga Reddy", "Ibrahimpatnam": "Ranga Reddy",
    "Maheshwaram": "Ranga Reddy", "Tukkuguda": "Ranga Reddy", "Raidurg": "Ranga Reddy",
    "Serilingampally": "Ranga Reddy", "Lingampally": "Ranga Reddy", "Dundigal": "Ranga Reddy",
    "Bollaram": "Ranga Reddy", "Pet Basheerabad": "Ranga Reddy", "Jawaharnagar": "Ranga Reddy",
    "Attapur": "Ranga Reddy", "Future City": "Ranga Reddy", "Vikarabad": "Ranga Reddy",
    # --- Hyderabad city (old Hyderabad district) ---
    "Secunderabad": "Hyderabad", "Chikkadpally": "Hyderabad", "Banjara Hills": "Hyderabad",
    "Jubilee Hills": "Hyderabad", "Ameerpet": "Hyderabad", "Begumpet": "Hyderabad", "Punjagutta": "Hyderabad",
    "Somajiguda": "Hyderabad", "Charminar": "Hyderabad", "Old City": "Hyderabad", "Falaknuma": "Hyderabad",
    "Chandrayangutta": "Hyderabad", "Santoshnagar": "Hyderabad", "Malakpet": "Hyderabad", "Tarnaka": "Hyderabad",
    "Bowenpally": "Hyderabad", "Musheerabad": "Hyderabad", "Abids": "Hyderabad", "Koti": "Hyderabad",
    "Nampally": "Hyderabad", "Mehdipatnam": "Hyderabad", "Tolichowki": "Hyderabad", "Golconda": "Hyderabad",
    "Langar Houz": "Hyderabad", "Amberpet": "Hyderabad", "Narayanguda": "Hyderabad", "Himayatnagar": "Hyderabad",
    "Basheerbagh": "Hyderabad", "Lakdikapul": "Hyderabad", "Khairatabad": "Hyderabad", "Saifabad": "Hyderabad",
    "Marredpally": "Hyderabad", "Trimulgherry": "Hyderabad", "Lalaguda": "Hyderabad", "Chilkalguda": "Hyderabad",
    "Gopalapuram": "Hyderabad", "Kachiguda": "Hyderabad", "Bahadurpura": "Hyderabad", "Kalapathar": "Hyderabad",
    "Dabeerpura": "Hyderabad", "Mirchowk": "Hyderabad", "Hussaini Alam": "Hyderabad", "Shalibanda": "Hyderabad",
    "Kamatipura": "Hyderabad", "Chatrinaka": "Hyderabad", "Reinbazar": "Hyderabad", "Dhoolpet": "Hyderabad",
    "Begum Bazaar": "Hyderabad", "Asifnagar": "Hyderabad", "Humayun Nagar": "Hyderabad", "Masab Tank": "Hyderabad",
    "Film Nagar": "Hyderabad",
    # --- post-2016 districts and towns -> their pre-2016 parent district ---
    "Hanamkonda": "Warangal", "Kazipet": "Warangal", "Mancherial": "Adilabad", "Asifabad": "Adilabad",
    "Kothagudem": "Khammam", "Gadwal": "Mahabubnagar", "Bhupalpally": "Warangal", "Jagtial": "Karimnagar",
    "Ramagundam": "Karimnagar", "Sircilla": "Karimnagar", "Mahbubnagar": "Mahabubnagar",
    "Kumram Bheem": "Adilabad", "Komaram Bheem": "Adilabad", "Jayashankar Bhupalpally": "Warangal", "Patancheru": "Medak", "Zaheerabad": "Medak",
    "Shadnagar": "Mahabubnagar", "Jadcherla": "Mahabubnagar", "Manuguru": "Khammam", "Miryalaguda": "Nalgonda",
    "Kodad": "Nalgonda", "Bodhan": "Nizamabad", "Bellampalli": "Adilabad",
    # Bhongir (Yadadri Bhuvanagiri) was part of Nalgonda before 2016, NOT Ranga Reddy (an earlier version was wrong)
    "Bhuvanagiri": "Nalgonda", "Yadadri": "Nalgonda", "Yadadri Bhuvanagiri": "Nalgonda",
}
# Places in backend/ingestion/common.py TELANGANA_PLACES left UNMAPPED on purpose (not confident which pre-2016
# district they sat in, so the record keeps its text place but gets no point): Dilsukhnagar, Habsiguda, Bolarum,
# Sanathnagar, Erragadda, Borabanda, Sainikpuri, ECIL, Bandlaguda, Kothapet. "Telangana" is state level (no point).
district_to_parent = dict(unit_geo[["district_name", "parent_district_pre2016"]].drop_duplicates().values)
district_to_parent.update({p: p for p in parent_coords.index})
STATE_LEVEL = {"Telangana"}


def resolve_place(locations: str) -> dict:
    # Pick the most specific resolvable place: alias/locality (2) > district (1). State-level -> no point.
    tokens = [t for t in str(locations).split("|") if t and t != "Unknown"]
    best, rank = None, -1
    for t in tokens:
        if t in ADMIN_ALIASES and rank < 2:
            best, rank = (t, ADMIN_ALIASES[t], "admin_alias_table"), 2
        elif t in district_to_parent and rank < 1:
            best, rank = (t, district_to_parent[t], "district_name_match"), 1
    if best is None:
        reason = "state-level mention only" if tokens and set(tokens) <= STATE_LEVEL else \
                 "no place found in text" if not tokens else "place not in local gazetteer"
        return {"place_token": None, "place_name": None, "geo_method": reason}
    return {"place_token": best[0], "place_name": best[1], "geo_method": best[2]}


res_place = pd.DataFrame([resolve_place(v) for v in news_raw["locations"]], index=news_raw.index)
res_place["latitude"] = res_place["place_name"].map(parent_coords["parent_district_lat"])
res_place["longitude"] = res_place["place_name"].map(parent_coords["parent_district_lon"])
display(res_place.assign(locations=news_raw["locations"])
        .groupby(["geo_method", "locations"], dropna=False).size().rename("articles").to_frame())
""")
md(r"""
### News crime category (keyword rule)

The ingestion step already tags each article with matched crime terms (`crime_keywords`). Here each term is
mapped to one of the **official NCRB categories**, so both sources share one category vocabulary. When terms
point to several categories, a fixed priority order decides. Articles whose only terms are procedural
(`arrested`, `seized`, `booked`, …) are labelled `Unclassified`. This is a transparent rule, not a classifier.
The NLP stage will replace it.
""")
code(r"""
KEYWORD_CATEGORY = {   # priority order = dict order
    "Sexual offences": ["rape", "raped", "gang-rape", "sexual assault", "sexually assaulted", "molest", "molested",
                        "molestation", "pocso", "stalking", "harassment", "harassed", "eve-teasing"],
    "Violent & bodily harm": ["murder", "murdered", "killed", "hacked to death", "stabbed", "stabbing", "shot dead",
                              "homicide", "attacked", "assault", "assaulted", "kidnap", "kidnapped", "kidnapping",
                              "abduct", "abducted", "abduction", "trafficking", "acid attack", "honour killing",
                              "threatened"],
    "Cyber crime": ["cybercrime", "cyber crime", "cyber fraud", "online fraud", "digital arrest", "phishing",
                    "upi fraud", "otp fraud", "loan app"],
    "Narcotics & excise": ["ganja", "drugs", "drug peddler", "narcotics", "ndps", "mdma", "heroin", "cocaine",
                           "opium", "hashish", "illicit liquor", "illegal liquor"],
    "Property crime": ["robbery", "robbed", "chain snatching", "chain snatcher", "snatched", "theft", "stolen",
                       "burglary", "house break-in", "break-in", "dacoity", "loot", "looted", "extortion"],
    "Economic, fraud & organised": ["fraud", "cheating", "cheated", "duped", "scam", "swindled", "investment fraud",
                                    "bribe", "acb", "counterfeit", "fake currency", "betting", "gambling",
                                    "land grabbing", "land grab", "blackmail"],
    "Domestic & dowry": ["dowry", "domestic violence"],
    "Public order & security": ["riot", "rioting", "communal clash", "gang war", "rowdy-sheeter", "rowdy sheeter",
                                "encounter", "custodial"],
    "Other / regulatory": ["poaching"],
}
TERM_TO_CAT = {t: c for c, terms in KEYWORD_CATEGORY.items() for t in terms}
CAT_PRIORITY = {c: i for i, c in enumerate(KEYWORD_CATEGORY)}


def news_category(keywords: str) -> str:
    cats = {TERM_TO_CAT[t] for t in str(keywords).lower().split("|") if t in TERM_TO_CAT}
    return min(cats, key=CAT_PRIORITY.get) if cats else "Unclassified"


ts_utc = pd.to_datetime(news_raw["published_at"], utc=True)
news_records = pd.DataFrame({
    "record_id": news_raw["article_id"],
    "source": "news",
    "record_type": "news_report",
    "incident_count": 1,
    "crime_category": news_raw["crime_keywords"].map(news_category),
    "crime_detail": news_raw["crime_keywords"],
    "is_violent": pd.array([pd.NA] * len(news_raw), dtype="boolean"),   # not available for news
    "publisher": news_raw["source_name"].astype(str),
    "title": news_raw["title"],
    "place_mentions": news_raw["locations"],
    "place_token": res_place["place_token"],
    "place_name": res_place["place_name"],
    "geo_method": res_place["geo_method"],
    "multi_place": news_raw["locations"].str.contains("|", regex=False),
    "latitude": res_place["latitude"],
    "longitude": res_place["longitude"],
    "geo_precision": np.where(res_place["place_name"].notna(), "parent_district_centroid", None),
    "timestamp_utc": ts_utc,
    "temporal_resolution": "timestamp (publication time)",
})
display(news_records["crime_category"].value_counts().to_frame("articles"))
""")

# 5 ==========================================================================================
md(r"""
## 5. Coordinate validation

Each record gets a `geo_status`. Invalid records are **flagged and excluded from spatial aggregation, not
deleted**. They stay in `crime_h3_indexed.csv` with the reason.
* `missing`: no coordinate (state-level or unresolved place)
* `invalid_range`: latitude outside [-90, 90] or longitude outside [-180, 180]
* `null_island`: (0, 0), a common placeholder
* `outside_study_area`: valid on Earth but outside the Telangana boundary polygons
""")
code(r"""
districts = gpd.read_file(GEOJSON)
districts = districts.set_crs(4326) if districts.crs is None else districts.to_crs(4326)
districts["name"] = districts["D_N"].str.title().str.replace("Rangareddy", "Ranga Reddy")
STUDY_AREA = districts.geometry.union_all().buffer(0.05)   # ~5 km tolerance at the border


def validate_coords(df: pd.DataFrame) -> pd.Series:
    lat, lon = df["latitude"], df["longitude"]
    status = pd.Series("valid", index=df.index, dtype="object")
    status[lat.isna() | lon.isna()] = "missing"
    rng = lat.notna() & lon.notna() & (~lat.between(-90, 90) | ~lon.between(-180, 180))
    status[rng] = "invalid_range"
    status[(lat == 0) & (lon == 0)] = "null_island"
    chk = status.eq("valid")
    # point-in-polygon only on unique coordinate pairs (cheap even for millions of rows)
    pairs = df.loc[chk, ["latitude", "longitude"]].drop_duplicates()
    inside = {(a, b): STUDY_AREA.contains(Point(b, a)) for a, b in pairs.itertuples(index=False)}
    outside = chk & ~pd.Series([inside.get((a, b), True) for a, b in zip(lat, lon)], index=df.index)
    status[outside] = "outside_study_area"
    return status


records = pd.concat([official_records, news_records], ignore_index=True)
records["geo_status"] = validate_coords(records)
display(records.groupby(["source", "geo_status"]).size().unstack(fill_value=0))
display(Markdown(f"Distinct valid coordinate pairs: **{records.loc[records.geo_status.eq('valid'), ['latitude', 'longitude']].drop_duplicates().shape[0]}**"))
""")

# 6 ==========================================================================================
md(r"""
## 6. H3 indexing

H3 indexing runs on the **unique coordinate pairs** and is then mapped back to the records. This costs the same
for 20 thousand or 20 million rows when locations repeat. Every resolution in `CONFIG["H3_RESOLUTIONS"]` gets its
own column (`h3_r3`, `h3_r4`, …). The original coordinates are kept.
""")
code(r"""
def add_h3(df: pd.DataFrame, resolutions: list[int]) -> pd.DataFrame:
    df = df.copy()
    ok = df["geo_status"].eq("valid")
    pairs = df.loc[ok, ["latitude", "longitude"]].drop_duplicates()
    for r in resolutions:
        lut = {(a, b): h3.latlng_to_cell(a, b, r) for a, b in pairs.itertuples(index=False)}
        col = pd.Series([lut.get((a, b)) for a, b in zip(df["latitude"], df["longitude"])], index=df.index)
        df[f"h3_r{r}"] = col.where(ok)
    return df


records = add_h3(records, CONFIG["H3_RESOLUTIONS"])
assert all(h3.is_valid_cell(c) for r in CONFIG["H3_RESOLUTIONS"] for c in records[f"h3_r{r}"].dropna().unique())
display(records.loc[records.geo_status.eq("valid"), ["source", "place_name", "latitude", "longitude"] +
                    [f"h3_r{r}" for r in CONFIG["H3_RESOLUTIONS"]]].drop_duplicates("place_name"))
""")

# 7 ==========================================================================================
md(r"""
## 7. Resolution comparison

**Trade-off.** Coarse cells (res 3, ~12,000 km²) pool data and reduce sparsity, but they merge distinct
districts. Fine cells (res 6–7, < 40 km²) suit incident-level data, but here every location is a single
centroid, so finer cells only add empty space and no detail.

**Rule used:** `PRIMARY_RES` is the **coarsest resolution at which no two distinct locations share a cell**.
That keeps every district separate without pretending to have more detail than exists.

Neighbour features need nearby active cells. `NEIGHBOR_K` is the **smallest k-ring** at which at least half
of the active cells have one or more active neighbours. Both values can be overridden in `CONFIG`.
""")
code(r"""
valid_pts = records.loc[records.geo_status.eq("valid"), ["latitude", "longitude"]].drop_duplicates()
n_locations = len(valid_pts)


def neighbour_share(cells: set[str], k: int) -> float:
    return np.mean([len((set(h3.grid_disk(c, k)) - {c}) & cells) > 0 for c in cells])


rows = []
for r in CONFIG["H3_RESOLUTIONS"] + [max(CONFIG["H3_RESOLUTIONS"]) + 1]:
    cells = {h3.latlng_to_cell(a, b, r) for a, b in valid_pts.values}
    rows.append({"resolution": r, "edge_km": round(h3.average_hexagon_edge_length(r, unit="km"), 1),
                 "area_km2": round(h3.average_hexagon_area(r, unit="km^2"), 1), "active_cells": len(cells),
                 "locations_merged": n_locations - len(cells),
                 "share_with_neighbour_k1": round(neighbour_share(cells, 1), 2)})
res_table = pd.DataFrame(rows)
display(res_table)

PRIMARY_RES = CONFIG["PRIMARY_RES"] or int(res_table.loc[res_table["locations_merged"] == 0, "resolution"].min())
H3_COL = f"h3_r{PRIMARY_RES}"
if H3_COL not in records:
    records = add_h3(records, [PRIMARY_RES])
active_cells = set(records[H3_COL].dropna())

if CONFIG["NEIGHBOR_K"]:
    NEIGHBOR_K = CONFIG["NEIGHBOR_K"]
else:
    NEIGHBOR_K = next(k for k in range(1, 30) if neighbour_share(active_cells, k) >= 0.5)
radius_km = NEIGHBOR_K * h3.average_hexagon_edge_length(PRIMARY_RES, unit="km") * np.sqrt(3)
COARSER_RES = [r for r in CONFIG["H3_RESOLUTIONS"] if r < PRIMARY_RES]
display(Markdown(f"**Primary resolution: {PRIMARY_RES}** (avg edge {h3.average_hexagon_edge_length(PRIMARY_RES, unit='km'):.1f} km, "
                 f"area {h3.average_hexagon_area(PRIMARY_RES, unit='km^2'):.0f} km²), **{len(active_cells)} active cells**.  \n"
                 f"**Neighbourhood: k = {NEIGHBOR_K}** (about {radius_km:.0f} km radius), "
                 f"{neighbour_share(active_cells, NEIGHBOR_K):.0%} of active cells have ≥1 active neighbour.  \n"
                 f"Parent cells kept as features: {['h3_r%d' % r for r in COARSER_RES]}"))
""")
code(r"""
def hex_gdf(cells, **cols) -> gpd.GeoDataFrame:
    # GeoDataFrame of H3 hexagons (h3 returns (lat, lng); shapely wants (x=lng, y=lat)).
    cells = list(cells)
    geoms = [Polygon([(lng, lat) for lat, lng in h3.cell_to_boundary(c)]) for c in cells]
    return gpd.GeoDataFrame({"h3_cell": cells, **cols}, geometry=geoms, crs=4326)


def base_map(ax, title=""):
    districts.plot(ax=ax, color="#f3f5f9", edgecolor="#8896ab", linewidth=.7)
    for _, d in districts.iterrows():
        p = d.geometry.representative_point()
        ax.text(p.x, p.y - .18, d["name"], fontsize=6.5, ha="center", color="#5a6478")
    ax.set_aspect("equal")
    ax.set_xlabel("longitude")
    ax.set_ylabel("latitude")
    ax.set_title(title)


show_res = CONFIG["H3_RESOLUTIONS"]
fig, axes = plt.subplots(1, len(show_res), figsize=(5 * len(show_res), 5.4))
for ax, r in zip(axes, show_res):
    base_map(ax, f"res {r}: {res_table.set_index('resolution').loc[r, 'active_cells']} cells, "
                 f"{res_table.set_index('resolution').loc[r, 'area_km2']:,.0f} km² each")
    hex_gdf({h3.latlng_to_cell(a, b, r) for a, b in valid_pts.values}).plot(ax=ax, color="#c44e52", alpha=.55,
                                                                           edgecolor="k", linewidth=.5)
    ax.scatter(valid_pts["longitude"], valid_pts["latitude"], s=8, color="k", zorder=3, label="location")
axes[0].legend(loc="lower left")
fig.suptitle("H3 resolution comparison: active cells around the 10 district-centroid locations", fontweight="bold")
fig.tight_layout()
save_fig(fig, "01_h3_resolution_comparison")
plt.show()
""")

# 8 ==========================================================================================
md(r"""
## 8. Spatial aggregation

`spatial_aggregate()` builds one row per H3 cell for any resolution and source. **Official and news data are
aggregated separately.** Summing official case counts with news-story counts would mix two different
measurements.

Per cell: total incidents, number of records, counts and proportions per category, violent/non-violent counts
(official only), number of unique categories, mean incidents per record, distinct active periods, cell
centroid and area, and density (incidents per km², and per km² per observed year).
""")
code(r"""
def spatial_aggregate(recs: pd.DataFrame, res: int) -> pd.DataFrame:
    col = f"h3_r{res}"
    r = recs[recs[col].notna()].copy()
    if r.empty:
        return pd.DataFrame()
    r["_period"] = np.where(r["temporal_resolution"].eq("year"), r["period_start"].dt.year.astype(str),
                            r["timestamp_utc"].dt.tz_convert(CONFIG["LOCAL_TZ"]).dt.date.astype(str))
    g = r.groupby(col)
    out = pd.DataFrame({
        "total_incidents": g["incident_count"].sum(),
        "n_records": g.size(),
        "n_unique_categories": g["crime_category"].nunique(),
        "mean_incidents_per_record": g["incident_count"].mean().round(2),
        "median_incidents_per_record": g["incident_count"].median(),
        "n_active_periods": g["_period"].nunique(),
        "place_names": g["place_name"].agg(lambda s: "|".join(sorted(s.dropna().unique()))),
    })
    cat = r.pivot_table(index=col, columns="crime_category", values="incident_count", aggfunc="sum", fill_value=0)
    cat.columns = [f"count_{slug(c)}" for c in cat.columns]
    out = out.join(cat)
    for c in cat.columns:
        out[c.replace("count_", "prop_")] = (out[c] / out["total_incidents"]).round(4)
    if r["is_violent"].notna().any():
        v = r.dropna(subset=["is_violent"]).pivot_table(index=col, columns="is_violent", values="incident_count",
                                                        aggfunc="sum", fill_value=0)
        out["count_violent"] = v.get(True, 0)
        out["count_non_violent"] = v.get(False, 0)
        out["prop_violent"] = (out["count_violent"] / out["total_incidents"]).round(4)
    cent = {c: h3.cell_to_latlng(c) for c in out.index}
    out["cell_lat"] = [cent[c][0] for c in out.index]
    out["cell_lon"] = [cent[c][1] for c in out.index]
    out["cell_area_km2"] = [round(h3.cell_area(c, unit="km^2"), 2) for c in out.index]
    out["incidents_per_km2"] = (out["total_incidents"] / out["cell_area_km2"]).round(4)
    out["incidents_per_km2_per_period"] = (out["incidents_per_km2"] / out["n_active_periods"]).round(5)
    out.index.name = "h3_cell"
    return out.reset_index().assign(resolution=res)


spatial_tables = []
for src, recs in records.groupby("source"):
    for r in CONFIG["H3_RESOLUTIONS"]:
        t = spatial_aggregate(recs, r)
        if not t.empty:
            spatial_tables.append(t.assign(source=src))
spatial_aggregates = pd.concat(spatial_tables, ignore_index=True)
lead = ["source", "resolution", "h3_cell", "place_names", "total_incidents", "n_records"]
spatial_aggregates = spatial_aggregates[lead + [c for c in spatial_aggregates if c not in lead]]
display(spatial_aggregates.query("resolution == @PRIMARY_RES").sort_values(["source", "total_incidents"],
                                                                         ascending=[True, False]).head(20))
""")

# 9 ==========================================================================================
md(r"""
## 9. Temporal feature extraction

News timestamps are stored in UTC and converted to **Asia/Kolkata (IST)** before any calendar field is taken,
so a story published at 23:30 IST is counted on the right local day.

* **Season** uses India Meteorological Department seasons: Winter (Jan–Feb), Summer (Mar–May),
  Monsoon (Jun–Sep), Post-monsoon (Oct–Dec).
* **Time of day**: night 21:00–05:00, morning 05–12, afternoon 12–17, evening 17–21.
* **Holiday indicator: not created.** The project has no local holiday calendar, and fetching one would be
  external data.
* Official records only have `year`. Their month, day and hour stay empty.
""")
code(r"""
SEASON = {1: "Winter", 2: "Winter", 3: "Summer", 4: "Summer", 5: "Summer", 6: "Monsoon", 7: "Monsoon",
          8: "Monsoon", 9: "Monsoon", 10: "Post-monsoon", 11: "Post-monsoon", 12: "Post-monsoon"}


def time_of_day(h: pd.Series) -> pd.Series:
    return pd.cut(h, bins=[-1, 4, 11, 16, 20, 23], labels=["night", "morning", "afternoon", "evening", "night"],
                  ordered=False)


def add_temporal_features(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    local = df["timestamp_utc"].dt.tz_convert(CONFIG["LOCAL_TZ"])
    df["timestamp_local"] = local
    has_ts = local.notna()
    # local, timezone-naive time used for bucketing: exact time for news, period start for official records
    df["bucket_time"] = local.dt.tz_localize(None).where(has_ts, df["period_start"])
    df["year"] = df["bucket_time"].dt.year.astype("Int16")
    df["quarter"] = local.dt.quarter.astype("Int8")
    df["month"] = local.dt.month.astype("Int8")
    df["day"] = local.dt.day.astype("Int8")
    df["hour"] = local.dt.hour.astype("Int8")
    df["weekday"] = local.dt.day_of_week.astype("Int8")
    df["weekday_name"] = local.dt.day_name()
    df["is_weekend"] = (local.dt.day_of_week >= 5).astype("boolean").where(has_ts)
    df["season"] = df["month"].map(SEASON)
    df["time_of_day"] = time_of_day(df["hour"].astype(float)).astype("object").where(has_ts)
    return df


records = add_temporal_features(records)
nr = records[records.source.eq("news")]
display(nr[["timestamp_utc", "timestamp_local", "year", "month", "day", "hour", "weekday_name", "is_weekend",
            "season", "time_of_day"]].head())
print("News window (IST):", nr["timestamp_local"].min(), "->", nr["timestamp_local"].max())
""")
code(r"""
fig, axes = plt.subplots(1, 3, figsize=(17, 4.2))
sns.countplot(x=nr["hour"].astype(int), ax=axes[0], color="#4c72b0", order=range(24))
axes[0].set_title("News publication hour (IST)")
axes[0].set_xlabel("hour of publication (not time of crime)")
order = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
sns.countplot(y=nr["weekday_name"], order=order, ax=axes[1], color="#55a868")
axes[1].set_title("News reports by weekday")
sns.countplot(x=nr["time_of_day"], order=["morning", "afternoon", "evening", "night"], ax=axes[2], color="#c44e52")
axes[2].set_title("News reports by time of day")
fig.tight_layout()
save_fig(fig, "02_news_temporal_distributions")
plt.show()
""")

# 10–12 ======================================================================================
md(r"""
## 10. Daily spatio-temporal aggregation
## 11. Weekly aggregation
## 12. Monthly aggregation

`st_aggregate(recs, freq)` is **one configurable function** that serves all frequencies (`D`, `W` (Monday
start), `M`, `Y`). Key = **`h3_cell + bucket_start`**. Each row carries:

* totals, record counts, per-category counts and proportions, number of unique categories
* violent/non-violent counts (official only) and mean incidents per record
* bucket timing: start, end, length in days, year, month, ISO week, quarter, season
* geography: cell centroid, coarser parent cells, place names

These tables are **sparse** (only buckets with at least one record). Section 13 fills them into a
continuous grid.

*Daily, weekly and monthly tables use news data. The official data is aggregated **yearly**, the only
frequency NCRB publishes.*
""")
code(r"""
def bucket_start(t: pd.Series, freq: str) -> pd.Series:
    if freq == "D":
        return t.dt.normalize()
    period = {"W": "W-SUN", "M": "M", "Y": "Y"}[freq]   # W-SUN periods run Monday -> Sunday
    return t.dt.to_period(period).dt.start_time


def bucket_range(start: pd.Timestamp, end: pd.Timestamp, freq: str) -> pd.DatetimeIndex:
    return pd.date_range(start, end, freq={"D": "D", "W": "W-MON", "M": "MS", "Y": "YS"}[freq])


def next_bucket(s: pd.Series, freq: str) -> pd.Series:
    off = {"D": pd.DateOffset(days=1), "W": pd.DateOffset(weeks=1), "M": pd.DateOffset(months=1),
           "Y": pd.DateOffset(years=1)}[freq]
    return s + off


def bucket_calendar(b: pd.Series, freq: str) -> pd.DataFrame:
    end = next_bucket(b, freq) - pd.Timedelta(days=1)
    cal = pd.DataFrame({"bucket_end": end, "bucket_days": (end - b).dt.days + 1, "year": b.dt.year})
    if freq in ("D", "W", "M"):
        cal["month"] = b.dt.month
        cal["quarter"] = b.dt.quarter
        cal["season"] = b.dt.month.map(SEASON)
    if freq in ("D", "W"):
        cal["iso_week"] = b.dt.isocalendar().week.astype(int).values
    if freq == "D":
        cal["weekday"] = b.dt.day_of_week
        cal["is_weekend"] = b.dt.day_of_week >= 5
    return cal


def cell_geo(cells: pd.Series) -> pd.DataFrame:
    u = pd.Series(cells.unique())
    g = pd.DataFrame({"h3_cell": u, "cell_lat": [h3.cell_to_latlng(c)[0] for c in u],
                      "cell_lon": [h3.cell_to_latlng(c)[1] for c in u]})
    for r in COARSER_RES:
        g[f"h3_parent_r{r}"] = [h3.cell_to_parent(c, r) for c in u]
    return g


def st_aggregate(recs: pd.DataFrame, freq: str) -> pd.DataFrame:
    r = recs[recs[H3_COL].notna()].copy()
    r["bucket_start"] = bucket_start(r["bucket_time"], freq)
    keys = [H3_COL, "bucket_start"]
    g = r.groupby(keys)
    out = pd.DataFrame({"count_total": g["incident_count"].sum(), "n_records": g.size(),
                        "n_unique_categories": g["crime_category"].nunique(),
                        "mean_incidents_per_record": g["incident_count"].mean().round(2),
                        "place_names": g["place_name"].agg(lambda s: "|".join(sorted(s.dropna().unique())))})
    cat = r.pivot_table(index=keys, columns="crime_category", values="incident_count", aggfunc="sum", fill_value=0)
    cat.columns = [f"count_{slug(c)}" for c in cat.columns]
    out = out.join(cat)
    for c in cat.columns:
        out[c.replace("count_", "prop_")] = (out[c] / out["count_total"]).round(4)
    if r["is_violent"].notna().any():
        v = r.dropna(subset=["is_violent"]).pivot_table(index=keys, columns="is_violent", values="incident_count",
                                                        aggfunc="sum", fill_value=0)
        out["count_violent"], out["count_non_violent"] = v.get(True, 0), v.get(False, 0)
    if "hour" in r and r["hour"].notna().any():
        out["share_night_publications"] = g["time_of_day"].agg(lambda s: (s == "night").mean()).round(3)
    out = out.reset_index().rename(columns={H3_COL: "h3_cell"})
    out = pd.concat([out, bucket_calendar(out["bucket_start"], freq)], axis=1)
    out = out.merge(cell_geo(out["h3_cell"]), on="h3_cell", how="left")
    out.insert(2, "freq", FREQ_NAME[freq])
    return out


news_valid = records[records.source.eq("news")]
official_valid = records[records.source.eq("official_ncrb")]
ST = {FREQ_NAME[f]: st_aggregate(news_valid, f) for f in CONFIG["NEWS_FREQS"]}
ST["yearly"] = st_aggregate(official_valid, CONFIG["OFFICIAL_FREQ"])
display(pd.DataFrame({k: {"rows": len(v), "cells": v["h3_cell"].nunique(), "buckets": v["bucket_start"].nunique(),
                          "incidents": int(v["count_total"].sum())} for k, v in ST.items()}).T)
display(ST["daily"].head())
display(ST["yearly"].head())
""")

# 13 =========================================================================================
md(r"""
## 13. Grid continuity and zero-incident handling

A forecasting table needs **every cell × every bucket** in the observed period, including empty ones. An empty
bucket can mean two different things, and they are kept apart:

| Situation | Value | `is_observed` |
|---|---|---|
| Source was collecting, nothing reported for this cell | **0** (true zero) | True |
| Source not collecting / not published (NCRB 2015, 2016, 2023; news before continuous coverage) | **NaN** | False |
| A category NCRB did not publish that year (e.g. cyber crime before 2017) | category column **NaN** | True |

**News coverage window.** RSS feeds only keep recent items. The window is therefore the full span from the
first to the last article date. Days inside the span with no article are true zeros (collection was running);
nothing before the first article is assumed. Every valid article lies inside the grid. The last day is partial (collection stopped mid-day). Its
`coverage_fraction` < 1 marks it, and weekly/monthly buckets get the share of their days that was observed.

The grid size is checked against `MAX_GRID_ROWS` **before** the Cartesian product is built.
""")
code(r"""
def news_observation_window(recs: pd.DataFrame) -> tuple[pd.Timestamp, pd.Timestamp, float]:
    # Full span from the first to the last article day. A day inside the span with no article is a true zero
    # (the feeds were collecting); the earlier version kept only the last unbroken run of days, so one quiet
    # day discarded all earlier history.
    days = recs["bucket_time"].dt.normalize()
    start, last = days.min(), days.max()
    last_ts = recs["bucket_time"].max()
    last_day_fraction = round((last_ts - last).total_seconds() / 86400, 3)
    return start, last, last_day_fraction


def daily_coverage(start, end, last_fraction) -> pd.Series:
    cov = pd.Series(1.0, index=pd.date_range(start, end, freq="D"))
    cov.iloc[-1] = last_fraction
    return cov


def build_grid(agg: pd.DataFrame, freq: str, buckets: pd.DatetimeIndex, coverage: pd.Series,
               cat_coverage: pd.DataFrame | None = None) -> pd.DataFrame:
    cells = sorted(active_cells)
    n = len(cells) * len(buckets)
    print(f"[{FREQ_NAME[freq]}] grid = {len(cells)} cells x {len(buckets)} buckets = {n:,} rows")
    if n > CONFIG["MAX_GRID_ROWS"]:
        raise MemoryError(f"grid of {n:,} rows exceeds MAX_GRID_ROWS; raise the limit or use a coarser frequency")
    idx = pd.MultiIndex.from_product([cells, buckets], names=["h3_cell", "bucket_start"])
    count_cols = [c for c in agg if c.startswith("count_")]
    extra = [c for c in ["share_night_publications"] if c in agg]   # NaN when a bucket has no records
    g = (agg.set_index(["h3_cell", "bucket_start"])[count_cols + ["n_records"] + extra]
         .reindex(idx).reset_index())
    g["coverage_fraction"] = g["bucket_start"].map(coverage).fillna(0.0)
    g["is_observed"] = g["coverage_fraction"] > 0
    g.loc[g["is_observed"], count_cols + ["n_records"]] = g.loc[g["is_observed"], count_cols + ["n_records"]].fillna(0)
    g.loc[~g["is_observed"], count_cols + ["n_records"]] = np.nan
    if cat_coverage is not None:                       # category not published that year -> NaN, not 0
        for cat in cat_coverage.columns:
            col = f"count_{slug(cat)}"
            if col in g:
                reported = g["bucket_start"].dt.year.map(cat_coverage[cat]).fillna(False).astype(bool)
                g.loc[~reported, col] = np.nan
    g = g.merge(cell_geo(g["h3_cell"]), on="h3_cell", how="left")
    g = pd.concat([g, bucket_calendar(g["bucket_start"], freq)], axis=1)
    g.insert(2, "freq", FREQ_NAME[freq])
    return g.sort_values(["h3_cell", "bucket_start"]).reset_index(drop=True)


# ---- news grids -------------------------------------------------------------------------------
w_start, w_end, last_frac = news_observation_window(news_valid)
day_cov = daily_coverage(w_start, w_end, last_frac)
excluded_before = int((news_valid["bucket_time"] < w_start).sum())
display(Markdown(f"News coverage window: **{w_start:%Y-%m-%d} → {w_end:%Y-%m-%d}** ({len(day_cov)} days, "
                 f"last day {last_frac:.0%} observed). {excluded_before} earlier article(s) are outside the grid."))

GRIDS = {}
for f in CONFIG["NEWS_FREQS"]:
    buckets = bucket_range(bucket_start(pd.Series([w_start]), f).iloc[0], w_end, f)
    # coverage of a bucket = observed days in it / days in it
    cov = day_cov.groupby(bucket_start(day_cov.index.to_series(), f)).sum()
    days_in = pd.Series({b: (next_bucket(pd.Series([b]), f).iloc[0] - b).days for b in buckets})
    cov = (cov / days_in).reindex(buckets).fillna(0).round(4)
    agg = st_aggregate(news_valid[news_valid["bucket_time"] >= w_start], f)   # only the coverage window
    GRIDS[FREQ_NAME[f]] = build_grid(agg, f, buckets, cov)

# ---- official yearly grid ----------------------------------------------------------------------
years = bucket_range(pd.Timestamp(f"{official_valid['year'].min()}-01-01"),
                     pd.Timestamp(f"{official_valid['year'].max()}-01-01"), "Y")
published = set(official_valid["year"].dropna().astype(int))
year_cov = pd.Series([1.0 if y.year in published else 0.0 for y in years], index=years)
GRIDS["yearly"] = build_grid(ST["yearly"], "Y", years, year_cov, CATEGORY_COVERAGE)

summary_rows = []
for k, g in GRIDS.items():
    summary_rows.append({"table": k, "cells": g["h3_cell"].nunique(), "buckets": g["bucket_start"].nunique(),
                         "grid_rows": len(g), "observed_rows": int(g["is_observed"].sum()),
                         "unobserved_rows": int((~g["is_observed"]).sum()),
                         "true_zero_rows": int((g["is_observed"] & g["count_total"].eq(0)).sum()),
                         "sparsity_pct": round(100 * (g["is_observed"] & g["count_total"].eq(0)).sum()
                                               / max(1, g["is_observed"].sum()), 1)})
grid_summary = pd.DataFrame(summary_rows)
display(grid_summary)
""")

# 14–17 ======================================================================================
md(r"""
## 14. Spatial feature extraction

Static per-cell features: centroid, cell area, coarser parent cells (for hierarchical pooling), the active
neighbour ids within the k-ring, the number of active neighbours, and the distance to the nearest active cell.
Parent ids stay raw strings. **Encoding is left to the modelling stage.**
""")
code(r"""
def spatial_features(cells: list[str], k: int) -> pd.DataFrame:
    cells = sorted(cells)
    cs = set(cells)
    rows = []
    for c in cells:
        nb = sorted((set(h3.grid_disk(c, k)) - {c}) & cs)
        lat, lon = h3.cell_to_latlng(c)
        others = [h3.cell_to_latlng(o) for o in cs - {c}]
        nearest = min(h3.great_circle_distance((lat, lon), o, unit="km") for o in others) if others else np.nan
        rows.append({"h3_cell": c, "feat_cell_lat": lat, "feat_cell_lon": lon,
                     "feat_cell_area_km2": round(h3.cell_area(c, unit="km^2"), 2),
                     **{f"feat_h3_parent_r{r}": h3.cell_to_parent(c, r) for r in COARSER_RES},
                     "feat_n_active_neighbors": len(nb), "neighbor_cells": "|".join(nb),
                     "feat_dist_nearest_active_km": round(nearest, 1)})
    return pd.DataFrame(rows)


SPATIAL_FEATS = spatial_features(list(active_cells), NEIGHBOR_K)
NEIGHBOR_MAP = (SPATIAL_FEATS[["h3_cell", "neighbor_cells"]].assign(neighbor=lambda d: d["neighbor_cells"].str.split("|"))
                .explode("neighbor").query("neighbor != ''")[["h3_cell", "neighbor"]])
display(SPATIAL_FEATS)
""")
md(r"""
## 15. Temporal feature extraction (bucket level)

These describe the **target bucket itself**, so they are known in advance and safe to use: year, month,
quarter, season, ISO week, weekday and weekend for daily buckets. For yearly data there is also `era`
(IPC pre-2024 vs BNS 2024+) and the years since the series began.

Hour and time-of-day exist only at record level (news publication time, Section 9). They have no meaning for
day-or-longer buckets, so here they appear only as the *lagged* share of night publications.
""")
code(r"""
def temporal_bucket_features(g: pd.DataFrame, freq: str) -> pd.DataFrame:
    f = pd.DataFrame(index=g.index)
    f["feat_year"] = g["year"]
    if freq in ("D", "W", "M"):
        f["feat_month"] = g["month"]
        f["feat_quarter"] = g["quarter"]
        f["feat_season"] = g["season"]
    if freq in ("D", "W"):
        f["feat_iso_week"] = g["iso_week"]
    if freq == "D":
        f["feat_weekday"] = g["weekday"]
        f["feat_is_weekend"] = g["is_weekend"]
    if freq == "Y":
        f["feat_era"] = np.where(g["year"] >= 2024, "BNS (2024+)", "IPC (pre-2024)")
        f["feat_years_since_start"] = g["year"] - g["year"].min()
    f["feat_bucket_index"] = g.groupby("h3_cell").cumcount()
    return f
""")
md(r"""
## 16. Historical lag and rolling feature engineering

**Leakage rules, enforced in code:**
1. Rows are sorted by `h3_cell`, `bucket_start`, and the grid is continuous, so `shift(k)` means exactly
   *k buckets earlier*. This is asserted.
2. Every historical value comes from `shift(1)` **before** any rolling or expanding step. A feature at bucket
   *t* only sees buckets ≤ *t − 1*.
3. The current bucket's counts appear **only** in `target_*` columns.
4. Unobserved buckets stay NaN in history. Rolling means skip them, and `feat_hist_obs_w*` records how many
   observed buckets were available.

Features: lags of the total count, rolling mean/sum/max, expanding mean, short-minus-long trend, buckets since
the last incident, and per-category lag-1 counts, lag-1 proportions, rolling means and number of active
categories.
""")
code(r"""
def history_features(g: pd.DataFrame, freq: str) -> pd.DataFrame:
    # Leakage-safe historical features. g must be a continuous grid sorted by cell, time.
    assert g.equals(g.sort_values(["h3_cell", "bucket_start"])), "grid must be sorted by cell, time"
    steps = g.groupby("h3_cell")["bucket_start"].apply(lambda s: s.diff().dropna().nunique() <= 1 if freq in "DW" else True)
    assert steps.all(), "grid is not continuous"
    lags, wins = CONFIG["LAGS"][freq], CONFIG["ROLL_WINDOWS"][freq]
    f = pd.DataFrame(index=g.index)
    cell = g["h3_cell"]
    y = g["count_total"].astype(float)
    past = y.groupby(cell).shift(1)                 # value at t-1: the only entry point to history
    for k in lags:
        f[f"feat_lag{k}_count"] = y.groupby(cell).shift(k)
    for w in wins:
        roll = past.groupby(cell).rolling(w, min_periods=1)
        f[f"feat_roll{w}_mean"] = roll.mean().reset_index(level=0, drop=True)
        f[f"feat_roll{w}_sum"] = roll.sum().reset_index(level=0, drop=True).where(f[f"feat_roll{w}_mean"].notna())
        f[f"feat_roll{w}_max"] = roll.max().reset_index(level=0, drop=True)
        f[f"feat_hist_obs_w{w}"] = past.notna().astype(float).groupby(cell).rolling(w, min_periods=1).sum() \
            .reset_index(level=0, drop=True)
    f["feat_expanding_mean"] = past.groupby(cell).expanding().mean().reset_index(level=0, drop=True)
    if len(wins) >= 2:
        f["feat_trend_short_minus_long"] = f[f"feat_roll{wins[0]}_mean"] - f[f"feat_roll{wins[-1]}_mean"]
    f["feat_trend_lag1_minus_lag2"] = f["feat_lag1_count"] - y.groupby(cell).shift(2)
    # buckets since the last bucket with >= 1 incident, computed on shifted data only
    pos = g["bucket_index"].where(past > 0)
    last_pos = pos.groupby(cell).ffill()
    f["feat_buckets_since_last_incident"] = g["bucket_index"] - last_pos + 1   # incident in t-1 -> 1

    cat_cols = [c for c in g if c.startswith("count_") and c not in ("count_total", "count_violent", "count_non_violent")]
    for c in cat_cols + [c for c in ("count_violent",) if c in g]:
        cp = g[c].astype(float).groupby(cell).shift(1)
        f[f"feat_lag1_{c}"] = cp
        f[f"feat_roll{wins[0]}_mean_{c}"] = cp.groupby(cell).rolling(wins[0], min_periods=1).mean() \
            .reset_index(level=0, drop=True)
        f[f"feat_lag1_prop_{c.replace('count_', '')}"] = (cp / past).where(past > 0)
    f["feat_lag1_n_active_categories"] = (g[cat_cols].astype(float).groupby(cell).shift(1) > 0).sum(axis=1) \
        .where(past.notna())
    if "share_night_publications" in g:
        f["feat_lag1_share_night_publications"] = g["share_night_publications"].groupby(cell).shift(1)
    return f
""")
md(r"""
## 17. Neighbor-cell feature extraction

For each cell, the **already-lagged** features of its active k-ring neighbours (lag-1 count and the first
rolling mean) are summed and averaged. Using lagged neighbour values keeps these features leakage-safe: a
neighbour's *current* count is just as unknown at prediction time as the cell's own count.
""")
code(r"""
def neighbor_features(g: pd.DataFrame, hist: pd.DataFrame, freq: str) -> pd.DataFrame:
    w0 = CONFIG["ROLL_WINDOWS"][freq][0]
    src = pd.DataFrame({"neighbor": g["h3_cell"], "bucket_start": g["bucket_start"],
                        "nb_lag1": hist["feat_lag1_count"], "nb_roll": hist[f"feat_roll{w0}_mean"]})
    m = NEIGHBOR_MAP.merge(src, on="neighbor", how="inner")
    agg = m.groupby(["h3_cell", "bucket_start"]).agg(
        feat_nbr_lag1_sum=("nb_lag1", lambda s: s.sum(min_count=1)),
        feat_nbr_lag1_mean=("nb_lag1", "mean"),
        **{f"feat_nbr_roll{w0}_mean_sum": ("nb_roll", lambda s: s.sum(min_count=1))})
    out = g[["h3_cell", "bucket_start"]].merge(agg.reset_index(), on=["h3_cell", "bucket_start"], how="left")
    out.index = g.index
    own = hist["feat_lag1_count"]
    out["feat_own_minus_nbr_lag1_mean"] = own - out["feat_nbr_lag1_mean"]
    return out.drop(columns=["h3_cell", "bucket_start"])


def build_feature_table(grid: pd.DataFrame, freq: str) -> pd.DataFrame:
    g = grid.sort_values(["h3_cell", "bucket_start"]).reset_index(drop=True)
    g["bucket_index"] = g.groupby("h3_cell").cumcount()
    hist = history_features(g, freq)
    nbr = neighbor_features(g, hist, freq)
    temp = temporal_bucket_features(g, freq)
    targets = g[[c for c in g if c.startswith("count_")]].add_prefix("target_").rename(
        columns=lambda c: c.replace("target_count_total", "target_count").replace("target_count_", "target_"))
    ident = g[["h3_cell", "bucket_start", "bucket_end", "freq", "is_observed", "coverage_fraction"]]
    out = pd.concat([ident, targets, temp, hist, nbr], axis=1)
    out = out.merge(SPATIAL_FEATS.drop(columns=["neighbor_cells"]), on="h3_cell", how="left")
    return out


FEATURES = {k: build_feature_table(g, {"daily": "D", "weekly": "W", "monthly": "M", "yearly": "Y"}[k])
            for k, g in GRIDS.items()}
for k, f in FEATURES.items():
    n_feat = sum(c.startswith("feat_") for c in f)
    n_tgt = sum(c.startswith("target_") for c in f)
    print(f"{k:8s} {f.shape[0]:5d} rows | {n_tgt:2d} target columns | {n_feat:3d} predictor columns")
display(FEATURES["yearly"].query("is_observed").head())
""")

# 18 =========================================================================================
md(r"""
## 18. Visualization and exploratory analysis

### 18.1 Geographic
""")
code(r"""
SPA = spatial_aggregates.query("resolution == @PRIMARY_RES")
off_spa = SPA[SPA.source.eq("official_ncrb")].copy()
news_spa = SPA[SPA.source.eq("news")].copy()

fig, axes = plt.subplots(1, 2, figsize=(17, 8))
base_map(axes[0], "Record locations: official (bubble = total cases) and news reports")
axes[0].scatter(off_spa["cell_lon"], off_spa["cell_lat"], s=off_spa["total_incidents"] / off_spa["total_incidents"].max() * 3000,
                color="#4c72b0", alpha=.45, ec="k", lw=.5, label="NCRB cases 2001-2024")
axes[0].scatter(news_spa["cell_lon"], news_spa["cell_lat"], s=news_spa["total_incidents"] * 25, color="#c44e52",
                marker="D", alpha=.8, ec="k", lw=.5, label="news reports")
axes[0].legend(loc="lower left", markerscale=.4)

base_map(axes[1], f"H3 grid (res {PRIMARY_RES}): active cells and k={NEIGHBOR_K} neighbourhood")
ring = set().union(*[h3.grid_disk(c, NEIGHBOR_K) for c in active_cells]) - active_cells
hex_gdf(ring).plot(ax=axes[1], color="#dde6f2", edgecolor="#b8c7dc", linewidth=.2)
hex_gdf(active_cells).plot(ax=axes[1], color="#c44e52", edgecolor="k", linewidth=.6)
axes[1].plot([], [], "s", color="#c44e52", label="active cell")
axes[1].plot([], [], "s", color="#dde6f2", label=f"k={NEIGHBOR_K} neighbourhood")
axes[1].legend(loc="lower left")
fig.tight_layout()
save_fig(fig, "03_points_and_h3_grid")
plt.show()
""")
code(r"""
# density + ranking
obs_years = len(published)
off_spa["cases_per_km2_per_year"] = off_spa["total_incidents"] / off_spa["cell_area_km2"] / obs_years
fig = plt.figure(figsize=(17, 7.5))
ax0 = fig.add_subplot(1, 2, 1)
base_map(ax0, f"Crime density: NCRB cases per km² per year (res {PRIMARY_RES} cell, log scale)\n"
             "each cell drawn with its k=2 ring for visibility, not a wider spatial extent")
gd = hex_gdf(off_spa["h3_cell"], density=off_spa["cases_per_km2_per_year"].values)
# enlarge display: draw each active cell's k=2 disk so tiny hexes stay visible, coloured by its density
disk = pd.concat([hex_gdf(h3.grid_disk(c, 2), density=d) for c, d in zip(gd["h3_cell"], gd["density"])])
disk.plot(ax=ax0, column="density", cmap="Reds", norm=LogNorm(gd["density"].min(), gd["density"].max()),
          edgecolor="none", legend=True, legend_kwds={"label": "cases / km² / year", "shrink": .6})
ax1 = fig.add_subplot(1, 2, 2)
rank = off_spa.sort_values("total_incidents")
ax1.barh(rank["place_names"] + "  ·  " + rank["h3_cell"].str[:9], rank["total_incidents"], color="#4c72b0")
ax1.set_title("High-crime cells ranked by total NCRB cases (2001-2024)")
ax1.set_xlabel("total recorded cases")
fig.tight_layout()
save_fig(fig, "04_density_and_ranking")
plt.show()
""")
code(r"""
# category mix per cell (official) and Getis-Ord Gi* hotspot statistic
prop_cols = [c for c in off_spa if c.startswith("prop_") and c != "prop_violent"]
mix = off_spa.set_index("place_names")[prop_cols].rename(columns=lambda c: c.replace("prop_", "")) * 100
mix = mix.loc[off_spa.sort_values("total_incidents", ascending=False)["place_names"]]
fig, ax = plt.subplots(figsize=(14, 6))
mix.plot(kind="bar", stacked=True, ax=ax, colormap="tab20", width=.8)
ax.set_ylabel("% of cell's cases")
ax.set_title("Crime-category mix by H3 cell (NCRB, all years)")
ax.legend(bbox_to_anchor=(1.01, 1), loc="upper left", fontsize=8)
save_fig(fig, "05_category_mix_by_cell")
plt.show()


def getis_ord_gi_star(values: pd.Series, cells: list[str], k: int) -> pd.Series:
    # Local Gi* with binary k-ring weights (self included).
    x = values.values.astype(float)
    n, xbar, s = len(x), x.mean(), x.std(ddof=0)
    idx = {c: i for i, c in enumerate(cells)}
    z = []
    for c in cells:
        w = np.zeros(n)
        for nb in set(h3.grid_disk(c, k)) & set(cells):
            w[idx[nb]] = 1
        W, S1 = w.sum(), (w ** 2).sum()
        denom = s * np.sqrt((n * S1 - W ** 2) / (n - 1))
        z.append((w @ x - xbar * W) / denom if denom > 0 else np.nan)
    return pd.Series(z, index=cells)


gi = getis_ord_gi_star(off_spa.set_index("h3_cell")["total_incidents"], list(off_spa["h3_cell"]), NEIGHBOR_K)
off_spa["gi_star_z"] = off_spa["h3_cell"].map(gi)
fig, ax = plt.subplots(figsize=(8.5, 8))
base_map(ax, f"Getis-Ord Gi* hotspot z-score (k={NEIGHBOR_K}, n={len(gi)} cells)")
sc = ax.scatter(off_spa["cell_lon"], off_spa["cell_lat"], c=off_spa["gi_star_z"], cmap="coolwarm", s=600,
                norm=Normalize(-2.5, 2.5), ec="k")
plt.colorbar(sc, ax=ax, shrink=.6, label="Gi* z (|z| > 1.96 ≈ 95% significance)")
for _, r in off_spa.iterrows():
    ax.text(r["cell_lon"], r["cell_lat"] + .17, f"{r['gi_star_z']:.1f}", ha="center", fontsize=8, fontweight="bold")
save_fig(fig, "06_hotspot_gi_star")
plt.show()
display(off_spa[["place_names", "total_incidents", "gi_star_z"]].sort_values("gi_star_z", ascending=False))
""")
md(r"""
With only 10 cells, Gi* is a **descriptive** hotspot signal and not a robust significance test. The Hyderabad
/ Ranga Reddy cluster is the only area where a cell and its neighbourhood are both high.
""")
code(r"""
# Interactive Folium map: hexagons coloured by NCRB total, news reports as markers
fmap = folium.Map(location=[17.9, 79.1], zoom_start=7, tiles="OpenStreetMap")
folium.GeoJson(districts[["name", "geometry"]], name="districts",
               style_function=lambda _: {"color": "#7a8ca5", "weight": 1, "fillOpacity": 0}).add_to(fmap)
cmap = plt.get_cmap("Reds")
norm = LogNorm(off_spa["total_incidents"].min(), off_spa["total_incidents"].max())
for _, r in off_spa.iterrows():
    color = "#%02x%02x%02x" % tuple(int(255 * v) for v in cmap(norm(r["total_incidents"]))[:3])
    folium.Polygon([(lat, lng) for lat, lng in h3.cell_to_boundary(r["h3_cell"])], color="black", weight=1,
                   fill=True, fill_color=color, fill_opacity=.8,
                   popup=folium.Popup(f"<b>{r['place_names']}</b><br>H3 {r['h3_cell']}<br>NCRB cases: "
                                      f"{r['total_incidents']:,}<br>violent share: {r['prop_violent']:.1%}"
                                      f"<br>Gi* z: {r['gi_star_z']:.2f}", max_width=250)).add_to(fmap)
    folium.Circle([r["cell_lat"], r["cell_lon"]], radius=float(np.sqrt(r["total_incidents"]) * 40), color=color,
                  fill=True, fill_opacity=.35, weight=1).add_to(fmap)
nm = news_valid.dropna(subset=["latitude"])
for (lat, lon), grp in nm.groupby(["latitude", "longitude"]):
    folium.Marker([lat + .06, lon + .06], icon=folium.Icon(color="blue", icon="info-sign"),
                  tooltip=f"{len(grp)} news reports ({grp['place_name'].iloc[0]})").add_to(fmap)
folium.LayerControl().add_to(fmap)
fmap.save(PLOTS / "h3_crime_map.html")
SAVED_PLOTS.append((PLOTS / "h3_crime_map.html").relative_to(ROOT).as_posix())
fmap
""")
md(r"""
### 18.2 Temporal
""")
code(r"""
yg = GRIDS["yearly"]
state_year = yg.groupby("bucket_start")["count_total"].sum(min_count=1)
fig, axes = plt.subplots(1, 3, figsize=(19, 4.6), gridspec_kw={"width_ratios": [1.6, 1.2, 0.8]})
axes[0].plot(state_year.index.year, state_year.values, marker="o", color="#4c72b0")
for y in state_year[state_year.isna()].index.year:
    axes[0].axvspan(y - .5, y + .5, color="grey", alpha=.2)
axes[0].set_title("NCRB cases per year, all cells (grey = not published)")
axes[0].set_ylabel("cases")
dg = GRIDS["daily"]
dd = dg.groupby("bucket_start").agg(reports=("count_total", "sum"), cov=("coverage_fraction", "first"))
axes[1].bar(dd.index.strftime("%a %d %b"), dd["reports"], color=np.where(dd["cov"] < 1, "#f0a986", "#c44e52"))
axes[1].set_title("News reports per day (light = partial day)")
axes[1].tick_params(axis="x", rotation=45)
wk = GRIDS["weekly"].groupby("bucket_start").agg(reports=("count_total", "sum"), cov=("coverage_fraction", "first"))
axes[2].bar([f"wk {d:%d %b}\n{c:.0%} cov." for d, c in zip(wk.index, wk["cov"])], wk["reports"], color="#8172b3")
axes[2].set_title("News reports per week")
fig.tight_layout()
save_fig(fig, "07_crime_count_over_time")
plt.show()

wd = dg.query("is_observed").groupby("bucket_start").agg(n=("count_total", "sum"), wknd=("is_weekend", "first"))
fig, ax = plt.subplots(figsize=(6, 4))
sns.barplot(x=wd["wknd"].map({True: "weekend", False: "weekday"}), y=wd["n"], ax=ax, errorbar="sd",
            color="#55a868")
ax.set_title("News reports per day: weekday vs weekend (±1 sd)")
ax.set_ylabel("reports per day")
ax.set_xlabel("")
save_fig(fig, "08_weekday_vs_weekend")
plt.show()
print("Weekday/weekend comparison uses", len(wd), "observed days; treat as illustrative only.")
""")
md(r"""
**Seasonal trends are not plotted.** Official data has no month field, and the news covers fewer than two
weeks inside one season (post-monsoon). A seasonal comparison would be noise. The `season` feature is still
computed, so it fills in once more data has been collected.
""")
md(r"""
### 18.3 Spatio-temporal
""")
code(r"""
label = off_spa.set_index("h3_cell")["place_names"]
hm = yg.pivot(index="h3_cell", columns="bucket_start", values="count_total")
hm.index = hm.index.map(label)
hm.columns = hm.columns.year
hm = hm.loc[hm.sum(axis=1).sort_values(ascending=False).index]
fig, ax = plt.subplots(figsize=(16, 5.5))
sns.heatmap(hm, cmap="rocket_r", norm=LogNorm(), ax=ax, cbar_kws={"label": "cases (log)"}, linewidths=.3,
            linecolor="white")
ax.set_title("H3 cell × year: NCRB cases (blank columns = year not published)")
ax.set_xlabel("year")
ax.set_ylabel("cell (parent district)")
save_fig(fig, "09_cell_year_heatmap")
plt.show()

dh = dg.pivot(index="h3_cell", columns="bucket_start", values="count_total")
dh.index = dh.index.map(lambda c: label.get(c, c))
dh.columns = dh.columns.strftime("%d %b")
fig, ax = plt.subplots(figsize=(9, 4.5))
sns.heatmap(dh, annot=True, fmt=".0f", cmap="Blues", ax=ax, cbar_kws={"label": "news reports"})
ax.set_title("H3 cell × day: news reports in the coverage window")
ax.set_ylabel("")
save_fig(fig, "10_cell_day_heatmap")
plt.show()
""")
code(r"""
# category trends across cells (official, modern era where all categories are published)
cats_show = ["count_violent_bodily_harm", "count_property_crime", "count_sexual_offences", "count_cyber_crime",
             "count_economic_fraud_organised", "count_narcotics_excise"]
fig, axes = plt.subplots(2, 3, figsize=(18, 8.5), sharex=True)
top_cells = hm.index[:6]
for ax, c in zip(axes.flat, cats_show):
    p = yg.pivot(index="bucket_start", columns="h3_cell", values=c)
    p.columns = p.columns.map(label)
    for cell in top_cells:
        ax.plot(p.index.year, p[cell], marker="o", ms=3, label=cell)
    ax.set_title(c.replace("count_", "").replace("_", " "))
    ax.set_yscale("log")
axes[0, 0].legend(fontsize=8)
fig.suptitle("Crime-category trends in the six busiest cells (NCRB; gaps = not published)", fontweight="bold")
fig.tight_layout()
save_fig(fig, "11_category_trends_by_cell")
plt.show()

# spatial distribution changes: each cell's share of the statewide total in selected years
sel = [y for y in (2005, 2014, 2018, 2022, 2024) if y in published]
fig, axes = plt.subplots(1, len(sel), figsize=(4.2 * len(sel), 4.8))
for ax, y in zip(axes, sel):
    s = yg[yg["bucket_start"].dt.year == y][["h3_cell", "count_total", "cell_lat", "cell_lon"]].copy()
    s["share"] = s["count_total"] / s["count_total"].sum() * 100
    base_map(ax, f"{y}")
    ax.scatter(s["cell_lon"], s["cell_lat"], s=s["share"] * 40, c=s["share"], cmap="Reds", vmin=0, vmax=40,
               ec="k", lw=.5)
    for _, r in s.nlargest(2, "share").iterrows():
        ax.text(r["cell_lon"], r["cell_lat"] + .2, f"{r['share']:.0f}%", ha="center", fontsize=8, fontweight="bold")
    ax.set_xlabel("")
    ax.set_ylabel("")
fig.suptitle("Spatial distribution change: each cell's share of statewide NCRB cases", fontweight="bold")
fig.tight_layout()
save_fig(fig, "12_spatial_share_change")
plt.show()
""")
md(r"""
### 18.4 Feature relationships

These are statistical relationships only. **None of this is model-based feature importance.** The yearly
table is used because it is the only one with enough history for lags to mean something.
""")
code(r"""
fy = FEATURES["yearly"].query("is_observed").copy()
num_feats = ["target_count", "feat_lag1_count", "feat_lag2_count", "feat_lag3_count", "feat_roll3_mean",
             "feat_roll5_mean", "feat_expanding_mean", "feat_trend_short_minus_long", "feat_nbr_lag1_mean",
             "feat_nbr_lag1_sum", "feat_lag1_n_active_categories", "feat_lag1_prop_violent",
             "feat_n_active_neighbors", "feat_dist_nearest_active_km", "feat_years_since_start"]
num_feats = [c for c in num_feats if c in fy]
corr = fy[num_feats].astype(float).corr(method="spearman")
fig, ax = plt.subplots(figsize=(12, 10))
sns.heatmap(corr, mask=np.triu(np.ones_like(corr, bool), 1), annot=True, fmt=".2f", cmap="vlag", center=0,
            vmin=-1, vmax=1, annot_kws={"size": 7}, ax=ax, cbar_kws={"label": "Spearman ρ"})
ax.set_title("Spearman correlation of yearly features and target (observed cell-years)")
save_fig(fig, "13_feature_correlation")
plt.show()
display(corr["target_count"].drop("target_count").sort_values(ascending=False).to_frame("ρ with target").round(3))
""")
code(r"""
fig, axes = plt.subplots(1, 3, figsize=(18, 5))
for ax, lag in zip(axes, [1, 2, 3]):
    d = fy[[f"feat_lag{lag}_count", "target_count"]].dropna().astype(float)
    rho = stats.spearmanr(d.iloc[:, 0], d.iloc[:, 1])[0]
    ax.scatter(d.iloc[:, 0], d.iloc[:, 1], alpha=.6, color="#4c72b0", ec="k", lw=.3)
    lim = [d.min().min() * .8, d.max().max() * 1.2]
    ax.plot(lim, lim, ls="--", color="grey")
    ax.set_xscale("log")
    ax.set_yscale("log")
    ax.set_title(f"lag-{lag} vs target  (Spearman ρ = {rho:.2f}, n = {len(d)})")
    ax.set_xlabel(f"cases {lag} year(s) earlier")
    ax.set_ylabel("cases this year (target)")
fig.tight_layout()
save_fig(fig, "14_lag_relationships")
plt.show()

fig, axes = plt.subplots(1, 2, figsize=(16, 5))
d = fy[["feat_nbr_lag1_mean", "feat_lag1_count", "target_count"]].dropna().astype(float)
axes[0].scatter(d["feat_nbr_lag1_mean"], d["target_count"], alpha=.6, color="#c44e52", ec="k", lw=.3)
axes[0].set_xscale("log")
axes[0].set_yscale("log")
axes[0].set_title(f"Neighbour activity (lag-1 mean) vs target, ρ = {stats.spearmanr(d.iloc[:, 0], d.iloc[:, 2])[0]:.2f}")
axes[0].set_xlabel("mean cases in active neighbour cells, previous year")
axes[0].set_ylabel("cases this year")
long_feats = ["feat_lag1_count", "feat_roll3_mean", "feat_nbr_lag1_mean", "feat_trend_short_minus_long"]
dist = fy[long_feats].astype(float).melt(var_name="feature", value_name="value").dropna()
dist["value"] = np.sign(dist["value"]) * np.log1p(dist["value"].abs())
sns.violinplot(data=dist, x="value", y="feature", ax=axes[1], color="#8fb3de", cut=0)
axes[1].set_title("Feature distributions (signed log1p)")
fig.tight_layout()
save_fig(fig, "15_neighbor_and_distributions")
plt.show()

top4 = hm.index[:4]
fig, axes = plt.subplots(1, 4, figsize=(19, 4), sharey=False)
for ax, name in zip(axes, top4):
    cell = label[label == name].index[0]
    s = FEATURES["yearly"][FEATURES["yearly"]["h3_cell"] == cell]
    ax.plot(s["bucket_start"].dt.year, s["target_count"], "o-", label="target (cases)", color="#4c72b0")
    ax.plot(s["bucket_start"].dt.year, s["feat_roll3_mean"], "s--", label="rolling-3 mean (past only)", color="#dd8452")
    ax.set_title(name)
axes[0].legend(fontsize=8)
fig.suptitle("Historical activity trend: target vs leakage-safe rolling mean", fontweight="bold")
fig.tight_layout()
save_fig(fig, "16_historical_trends")
plt.show()
""")

# 19 =========================================================================================
md(r"""
## 19. Feature leakage validation

Three independent tests on **every** feature table:
1. **Independent recomputation**: lag-1 is rebuilt by joining each row to the same cell's previous bucket.
   It must equal `feat_lag1_count` exactly.
2. **Future-perturbation test**: add +1000 to the target of one observed (cell, t) and rebuild all features. No
   predictor in any row at time ≤ *t*, for **any** cell (neighbour features included), may change.
3. **No target copies**: no predictor column may be identical to a target column, and the first bucket of
   each cell must have empty lag features.
""")
code(r"""
FREQ_CODE = {"daily": "D", "weekly": "W", "monthly": "M", "yearly": "Y"}
leak_results = []
rng = np.random.default_rng(42)

for name, feats in FEATURES.items():
    freq = FREQ_CODE[name]
    pred = [c for c in feats if c.startswith("feat_")]
    tgt = [c for c in feats if c.startswith("target_")]

    # 1 independent lag-1
    prev = feats[["h3_cell", "bucket_start", "target_count"]].copy()
    prev["bucket_start"] = next_bucket(prev["bucket_start"], freq)
    chk = feats[["h3_cell", "bucket_start", "feat_lag1_count"]].merge(
        prev.rename(columns={"target_count": "expected"}), on=["h3_cell", "bucket_start"], how="left")
    ok1 = np.allclose(chk["feat_lag1_count"].astype(float), chk["expected"].astype(float), equal_nan=True)

    # 2 perturbation: corrupt a future target, prior predictors must not move
    grid = GRIDS[name]
    not_last = grid["bucket_start"] < grid["bucket_start"].max()
    obs_rows = grid.index[grid["is_observed"] & not_last] if (grid["is_observed"] & not_last).any()         else grid.index[grid["is_observed"]]
    i = rng.choice(obs_rows)
    t = grid.loc[i, "bucket_start"]
    g2 = grid.copy()
    g2.loc[i, "count_total"] += 1000
    f2 = build_feature_table(g2, freq)
    mask = feats["bucket_start"] <= t
    a = feats.loc[mask, pred].reset_index(drop=True)
    b = f2.loc[mask, pred].reset_index(drop=True)
    ok2 = a.astype(str).equals(b.astype(str))
    # sanity: the perturbation should reach later rows (otherwise the test proves nothing)
    later_changed = not feats.loc[~mask, pred].astype(str).reset_index(drop=True).equals(
        f2.loc[~mask, pred].astype(str).reset_index(drop=True)) if (~mask).any() else None

    # 3 no copies of the target, first bucket has no lags
    o = feats[feats["is_observed"]]
    ok3 = not any(o[p].nunique() > 1 and np.allclose(pd.to_numeric(o[p], errors="coerce").astype(float),
                                                     o[t_].astype(float), equal_nan=True)
                  for p in pred if pd.api.types.is_numeric_dtype(o[p]) for t_ in tgt)
    first = feats.groupby("h3_cell").head(1)
    ok4 = first[[c for c in pred if re.match(r"feat_(lag|roll|nbr|expanding)", c)]].isna().all().all()

    leak_results.append({"table": name, "lag1_recomputed": ok1, "future_perturbation_safe": ok2,
                         "perturbation_reached_later_rows": later_changed, "no_target_copies": ok3,
                         "first_bucket_lags_empty": ok4, "perturbed": f"{grid.loc[i, 'h3_cell']} @ {t.date()}"})

leak = pd.DataFrame(leak_results)
display(leak)
assert leak[["lag1_recomputed", "future_perturbation_safe", "no_target_copies", "first_bucket_lags_empty"]].all().all()
print("All leakage checks passed.")
""")

# 20 =========================================================================================
md(r"""
## 20. Final dataset validation
""")
code(r"""
TG = CONFIG["TG_BBOX"]
val = []


def v(table, check, ok, detail=""):
    val.append({"table": table, "check": check, "passed": bool(ok), "detail": detail})


for name, f in FEATURES.items():
    v(name, "(h3_cell, bucket_start) unique", not f.duplicated(["h3_cell", "bucket_start"]).any())
    n_c, n_b = f["h3_cell"].nunique(), f["bucket_start"].nunique()
    v(name, "grid complete (cells × buckets)", len(f) == n_c * n_b, f"{n_c} × {n_b} = {len(f)}")
    v(name, "all H3 ids valid", f["h3_cell"].map(h3.is_valid_cell).all())
    v(name, "H3 resolution = PRIMARY_RES", f["h3_cell"].map(h3.get_resolution).eq(PRIMARY_RES).all())
    v(name, "centroids inside Telangana bbox", f["feat_cell_lat"].between(*TG["lat"]).all() and
      f["feat_cell_lon"].between(*TG["lon"]).all())
    v(name, "targets non-negative", (f.filter(like="target_").fillna(0) >= 0).all().all())
    v(name, "unobserved rows have no target", f.loc[~f["is_observed"], "target_count"].isna().all())
    v(name, "observed rows have a total target", f.loc[f["is_observed"], "target_count"].notna().all())
    v(name, "identifiers have no NaN", f[["h3_cell", "bucket_start", "freq"]].notna().all().all())
v("records", "every valid record has an H3 cell", records.loc[records.geo_status.eq("valid"), H3_COL].notna().all())
v("records", "no H3 cell on an invalid record", records.loc[~records.geo_status.eq("valid"), H3_COL].isna().all())
# Independent reference: recompute from the uncleaned source file and the official total heads, not from our own sums.
src = pd.read_csv(ROOT / "data" / "official" / "official_crime_stats.csv",
                  usecols=["year", "dataset", "crime_head", "cases", "counts_toward_total"])
src_by_year = src[src["counts_toward_total"]].groupby("year")["cases"].sum()
grid_by_year = ST["yearly"].groupby("year")["count_total"].sum()
v("records", "official yearly count_total == counts_toward_total sum of source file",
  (grid_by_year.reindex(src_by_year.index).fillna(0).astype(int) == src_by_year).all(),
  f"{int(grid_by_year.sum()):,} cases over {len(grid_by_year)} years")
tot_heads = src[src["crime_head"].isin(["total_ipc_crimes", "total_cognizable_ipc_crimes"])].groupby("year")["cases"].sum()
hist_years = [y for y in tot_heads.index if y in grid_by_year.index]
v("records", "2001-2014 yearly count_total == official total head (<=1%)",
  all(abs(grid_by_year[y] - tot_heads[y]) / tot_heads[y] <= 0.01 for y in hist_years),
  "; ".join(f"{y}: {int(grid_by_year[y]):,} vs {int(tot_heads[y]):,}" for y in hist_years[:3]) + " ...")
validation = pd.DataFrame(val)
display(validation)
assert validation["passed"].all(), validation[~validation["passed"]]
""")

# 21 =========================================================================================
md(r"""
## 21. Summary of engineered features

Each column is assigned a **role**: `identifier`, `target`, `predictor` or `meta`. Predictors start with
`feat_`, targets with `target_`. The manifest is exported so the modelling stage can select columns by role
instead of by guesswork.
""")
code(r"""
def role(c: str) -> str:
    if c.startswith("target_"):
        return "target"
    if c.startswith("feat_"):
        return "predictor"
    if c in ("h3_cell", "bucket_start", "bucket_end", "freq"):
        return "identifier"
    return "meta"


def group(c: str) -> str:
    if c.startswith("feat_nbr") or c == "feat_own_minus_nbr_lag1_mean":
        return "neighbour (lagged)"
    if re.match(r"feat_(lag|roll|expanding|trend|buckets_since|hist)", c):
        return "historical (lagged)"
    if re.match(r"feat_(cell|h3_parent|n_active_neighbors|dist)", c):
        return "spatial (static)"
    if c.startswith("feat_"):
        return "temporal (calendar)"
    return role(c)


manifest = pd.concat([pd.DataFrame({"table": n, "column": f.columns, "role": [role(c) for c in f],
                                    "group": [group(c) for c in f],
                                    "dtype": f.dtypes.astype(str).values,
                                    "non_null_pct": (f.notna().mean() * 100).round(1).values})
                      for n, f in FEATURES.items()], ignore_index=True)
display(manifest.groupby(["table", "group"]).size().unstack(fill_value=0))

summary = grid_summary.merge(
    manifest.pivot_table(index="table", columns="role", values="column", aggfunc="count").reset_index(), on="table")
summary["source"] = np.where(summary["table"].eq("yearly"), "official_ncrb", "news")
summary["h3_resolution"] = PRIMARY_RES
summary["neighbor_k"] = NEIGHBOR_K
summary["period_start"] = summary["table"].map({k: f["bucket_start"].min().date() for k, f in FEATURES.items()})
summary["period_end"] = summary["table"].map({k: f["bucket_end"].max().date() for k, f in FEATURES.items()})
summary["total_incidents"] = summary["table"].map({k: f["target_count"].sum() for k, f in FEATURES.items()})
display(summary)
""")
md(r"""
**Key takeaways**
* `crime_features_yearly.csv` (NCRB) is the main modelling table: 10 cells × 24 years with 3–5 years of
  leakage-safe history. Lag-1 rank correlation with the target is very high (see 18.4). Crime volume is
  persistent, which makes lagged counts a strong baseline signal.
* The daily, weekly and monthly news tables are structurally complete and leakage-safe, but they cover only
  about a week. The pipeline is ready, and they become useful as news collection continues. Re-running this
  notebook rebuilds them.
* Spatial detail is limited to district centroids. Once incident-level coordinates exist (e.g. from the NLP
  stage or police data), lower `PRIMARY_RES` to 7–8 and the same code applies unchanged.
""")

# 22 =========================================================================================
md(r"""
## 22. Export all outputs
""")
code(r"""
def to_csv(df: pd.DataFrame, name: str) -> str:
    path = OUT / name
    df.to_csv(path, index=False)
    return f"{name}  ({len(df):,} rows × {df.shape[1]} cols)"


indexed = records.drop(columns=["bucket_time"]).copy()
indexed["h3_cell"] = indexed[H3_COL]
exports = [
    to_csv(indexed, "crime_h3_indexed.csv"),
    to_csv(spatial_aggregates, "spatial_aggregates.csv"),
    to_csv(ST["daily"], "daily_spatiotemporal.csv"),
    to_csv(ST["weekly"], "weekly_spatiotemporal.csv"),
    to_csv(ST["monthly"], "monthly_spatiotemporal.csv"),
    to_csv(ST["yearly"], "yearly_spatiotemporal.csv"),
    to_csv(FEATURES["daily"], "crime_features_daily.csv"),
    to_csv(FEATURES["weekly"], "crime_features_weekly.csv"),
    to_csv(FEATURES["monthly"], "crime_features_monthly.csv"),
    to_csv(FEATURES["yearly"], "crime_features_yearly.csv"),
    to_csv(summary, "spatiotemporal_summary.csv"),
    to_csv(manifest, "feature_manifest.csv"),
    to_csv(leak, "leakage_checks.csv"),
]
run_config = {**CONFIG, "PRIMARY_RES": PRIMARY_RES, "NEIGHBOR_K": NEIGHBOR_K, "coarser_res": COARSER_RES,
              "news_window": [str(w_start.date()), str(w_end.date())], "h3_version": h3.__version__,
              "inputs_md5": INPUT_CHECKSUMS, "plots": SAVED_PLOTS}
(OUT / "run_config.json").write_text(json.dumps(run_config, indent=2, default=str))

changed = [n for n, h in INPUT_CHECKSUMS.items() if md5(CLEAN_DIR / n) != h]
assert not changed, f"cleaned inputs modified: {changed}"
display(Markdown("**Written to `spatiotemporal_outputs/`:**\n" + "\n".join(f"* `{e}`" for e in exports) +
                 f"\n* `run_config.json`\n* `plots/`: {len(SAVED_PLOTS)} files\n\nCleaned input files verified unchanged."))
""")

# ===========================================================================================
nb = nbf.v4.new_notebook()
nb.cells = [nbf.v4.new_markdown_cell(s) if t == "md" else nbf.v4.new_code_cell(s) for t, s in CELLS]
nb.metadata["kernelspec"] = {"name": "python3", "display_name": "Python 3", "language": "python"}
nb.metadata["language_info"] = {"name": "python"}
out = Path(__file__).with_name("02_spatiotemporal_h3_features.ipynb")
nbf.write(nb, out)
print("wrote", out)
