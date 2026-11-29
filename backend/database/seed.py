"""Rebuild data/app.db from the notebook outputs: python -m backend.database.seed (ADR 0002)."""
from __future__ import annotations

import json
import re
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import h3
import pandas as pd
from rapidfuzz import fuzz
from sqlalchemy import insert
from sqlalchemy.orm import Session

from backend.analytics.alerts import news_volume_alerts, official_surge_alerts
try:  # offline gazetteer resolver (workstream D); the seed falls back to district matching without it
    from backend.analytics.geocoding import resolve_many
except ImportError:  # pragma: no cover
    resolve_many = None
from backend.constants import CATEGORY_BY_SLUG, MODEL_NAMES, PARENT_DISTRICTS, ROOT
from backend.database import models as m
from backend.database.captions import CAPTIONS
from backend.database.connection import db_file, get_engine, new_session
from backend.nlp.deduplication import assign_clusters
from backend.nlp.reliability import label_for, score_frame

CLEAN = ROOT / "data" / "processed" / "cleaned"
SPATIAL = ROOT / "spatiotemporal_outputs"
MODEL = ROOT / "crime_classification_outputs"
FIGURES = ROOT / "reports" / "figures"

ARTIFACT_DIRS = [
    ("cleaning", FIGURES, "/static/cleaning"),
    ("spatial", SPATIAL / "plots", "/static/spatial"),
    ("model", MODEL / "plots", "/static/model"),
]

# From crime_classification_outputs/reports/model_evaluation_report.md (Partitions table).
PARTITIONS = [
    {"partition": "train", "window": "2001–2023", "rows": 190, "low": 66, "medium": 67, "high": 57},
    {"partition": "validation", "window": "2024–2025", "rows": 10, "low": 0, "medium": 3, "high": 7},
    {"partition": "test", "window": "2026", "rows": 0, "low": 0, "medium": 0, "high": 0},
]


def _py(v: Any) -> Any:
    """Convert numpy scalars and NaN to plain Python values (NaN becomes None)."""
    if v is None or v is pd.NA or v is pd.NaT:
        return None
    if hasattr(v, "item"):
        v = v.item()
    if isinstance(v, float) and v != v:
        return None
    return v


def records(df: pd.DataFrame) -> list[dict[str, Any]]:
    """DataFrame to a list of plain dicts with NaN replaced by None."""
    cols = list(df.columns)
    return [{c: _py(v) for c, v in zip(cols, row)} for row in df.astype(object).itertuples(index=False, name=None)]


def snake(name: str) -> str:
    """snake_case a column name such as 'cv_macro_f1 (tuning)'."""
    return re.sub(r"[^a-z0-9]+", "_", name.lower()).strip("_")


def bulk(session: Session, model: type[m.Base], rows: list[dict[str, Any]]) -> None:
    """Bulk-insert rows with a single executemany."""
    if rows:
        session.execute(insert(model), rows)


def _iso(ts: Any) -> str | None:
    """Format a timestamp as ISO-8601 UTC with a trailing Z."""
    if ts is None or pd.isna(ts):
        return None
    return pd.Timestamp(ts).tz_convert("UTC").strftime("%Y-%m-%dT%H:%M:%SZ")


def _category_counts(row: pd.Series, columns: list[str]) -> dict[str, int]:
    """Per-category counts from the count_<slug> columns of an aggregate row."""
    out: dict[str, int] = {}
    for col in columns:
        v = row[col]
        if pd.notna(v) and v > 0:
            out[CATEGORY_BY_SLUG[col.removeprefix("count_")]] = int(v)
    return out


def _count_columns(df: pd.DataFrame) -> list[str]:
    """Columns named count_<category slug>."""
    return [c for c in df.columns if c.startswith("count_") and c.removeprefix("count_") in CATEGORY_BY_SLUG]


# --- official -----------------------------------------------------------------------------------


def seed_official(session: Session) -> tuple[pd.DataFrame, dict[str, str], str]:
    """Load official_stats and unit_summary; return the summary frame, unit-to-parent map and counting basis."""
    summary = pd.read_csv(CLEAN / "telangana_crime_summary_clean.csv")
    parent_of = {
        u: p for u, p in summary[["police_unit", "parent_district_pre2016"]].drop_duplicates().itertuples(index=False)
        if p in PARENT_DISTRICTS
    }
    summary["parent_district"] = summary["parent_district_pre2016"].where(
        summary["parent_district_pre2016"].isin(PARENT_DISTRICTS)
    )
    summary = summary.rename(columns={"parent_district_lat": "lat", "parent_district_lon": "lon"})
    head_cols = [c.name for c in m.UnitSummary.__table__.columns if c.name not in {"id", "year", "police_unit", "district", "unit_type", "admin_period", "parent_district", "lat", "lon"}]
    for c in head_cols:
        if not c.endswith("_pct") and c != "prev_year_compared":
            summary[c] = summary[c].round().astype("Int64")
    summary["prev_year_compared"] = summary["prev_year_compared"].astype("Int64")
    out = summary.rename(columns={"district_name": "district"})
    cols = [c.name for c in m.UnitSummary.__table__.columns if c.name != "id"]
    bulk(session, m.UnitSummary, records(out[cols]))

    stats = pd.read_csv(CLEAN / "official_crime_stats_clean.csv", low_memory=False)
    stats = stats.rename(columns={"district_name": "district"})
    stats["parent_district"] = stats["police_unit"].map(parent_of)
    cols = ["year", "district", "parent_district", "police_unit", "unit_type", "crime_category", "crime_head", "dataset", "is_violent", "cases"]
    basis = "provisional"
    if "counts_toward_total" in stats.columns:
        flag = stats["counts_toward_total"].map(lambda v: None if pd.isna(v) else str(v).strip().lower() in {"true", "1", "yes"})
        stats["counts_toward_total"] = flag.astype(object)
        cols.append("counts_toward_total")
        basis = "counts_toward_total"
    bulk(session, m.OfficialStat, records(stats[cols]))
    return summary, parent_of, basis


# --- spatial ------------------------------------------------------------------------------------


def seed_spatial(session: Session) -> None:
    """Load h3_cells and cell_year."""
    agg = pd.read_csv(SPATIAL / "spatial_aggregates.csv")
    cols = _count_columns(agg)
    rows = [
        {
            "source": r["source"], "resolution": int(r["resolution"]), "h3_cell": r["h3_cell"],
            "name": _py(r["place_names"]), "lat": _py(r["cell_lat"]), "lon": _py(r["cell_lon"]),
            "total": int(r["total_incidents"]), "categories": _category_counts(r, cols),
        }
        for _, r in agg.iterrows()
    ]
    bulk(session, m.H3Cell, rows)
    names = {r["h3_cell"]: r["name"] for r in rows if r["source"] == "official_ncrb" and r["resolution"] == 5}

    yearly = pd.read_csv(SPATIAL / "yearly_spatiotemporal.csv")
    ycols = _count_columns(yearly)
    rows = [
        {
            "h3_cell": r["h3_cell"], "name": names.get(r["h3_cell"]), "year": int(r["year"]),
            "count_total": int(r["count_total"]), "categories": _category_counts(r, ycols),
        }
        for _, r in yearly.iterrows()
    ]
    bulk(session, m.CellYear, rows)


# --- news incidents -----------------------------------------------------------------------------

JSONL_PATH = ROOT / "data" / "processed" / "extracted" / "incidents.jsonl"
REFERENCE_CSV = ROOT / "data" / "reference" / "official_reference.csv"

INCIDENT_FIELDS = [
    "title", "summary", "url", "publisher", "crime_category", "crime_detail", "crime_keywords", "place_name",
    "district", "lat", "lon", "h3_cell", "geo_precision", "region_scoped_feed", "occurred_at", "fetched_at",
    "reliability_score", "reliability_label", "reliability_reasons", "cluster_id", "locality", "police_unit",
    "incident_date", "date_precision", "summary_1line", "is_crime", "extraction_method", "evidence_quote", "sources",
]
FIELD_ALIASES = {
    "latitude": "lat", "longitude": "lon", "source_name": "publisher", "published_at": "occurred_at",
    "timestamp_utc": "occurred_at", "place_token": "locality", "evidence": "evidence_quote",
    "one_line_summary": "summary_1line", "category": "crime_category",
}
GEO_PRECISIONS = {"locality", "unit", "district"}


def normalise_precision(value: Any) -> str | None:
    """Map precision labels to locality | unit | district (parent_district_centroid becomes district)."""
    if value is None or (isinstance(value, float) and value != value):
        return None
    text = str(value).strip().lower()
    return text if text in GEO_PRECISIONS else "district"


def _parent_lookup(summary: pd.DataFrame) -> dict[str, str]:
    """Lower-case district or police-unit name to parent district."""
    lookup = {d.lower(): d for d in PARENT_DISTRICTS}
    lookup["rangareddy"] = "Ranga Reddy"
    pairs = summary[["police_unit", "district_name", "parent_district"]].dropna(subset=["parent_district"])
    for unit, district, parent in pairs.drop_duplicates().itertuples(index=False):
        lookup.setdefault(str(unit).lower(), parent)
        lookup.setdefault(str(district).lower(), parent)
    return lookup


def _csv_incidents() -> list[dict[str, Any]]:
    """News rows of crime_h3_indexed.csv joined to raw_news_clean.csv (article id, else title, else URL)."""
    idx = pd.read_csv(SPATIAL / "crime_h3_indexed.csv", low_memory=False)
    news = idx[idx["source"] == "news"].reset_index(drop=True)
    raw = pd.read_csv(CLEAN / "raw_news_clean.csv")
    by_id = raw.drop_duplicates("article_id").set_index("article_id")
    by_title = raw.drop_duplicates("title").set_index("title")
    by_url = raw.drop_duplicates("url").set_index("url")

    def lookup(r: pd.Series) -> pd.Series | None:
        if r["record_id"] in by_id.index:
            return by_id.loc[r["record_id"]]
        if r["title"] in by_title.index:
            return by_title.loc[r["title"]]
        if "url" in r and r.get("url") in by_url.index:
            return by_url.loc[r["url"]]
        return None

    rows = []
    for _, r in news.iterrows():
        src = lookup(r)
        valid = r["geo_status"] == "valid"
        published = src["published_at"] if src is not None else r["timestamp_utc"]
        token = r["place_token"] if pd.notna(r["place_token"]) else None
        rows.append({
            "article_id": _py(r["record_id"]),
            "title": r["title"],
            "summary": _py(src["summary"]) if src is not None else None,
            "url": _py(src["url"]) if src is not None else None,
            "publisher": r["publisher"] if pd.notna(r["publisher"]) else (src["source_name"] if src is not None else None),
            "crime_category": _py(r["crime_category"]),
            "crime_detail": _py(r["crime_detail"]),
            "crime_keywords": _py(src["crime_keywords"]) if src is not None else None,
            "place_name": (token or r["place_name"]) if valid else None,
            "locality": token if valid else None,
            "district": r["place_name"] if valid else None,
            "lat": _py(r["latitude"]) if valid else None,
            "lon": _py(r["longitude"]) if valid else None,
            "h3_cell": _py(r["h3_cell"]) if valid else None,
            "geo_precision": normalise_precision(r["geo_precision"]) if valid else None,
            "region_scoped_feed": bool(src["region_scoped_feed"]) if src is not None else False,
            "occurred_at": published,
            "fetched_at": _py(src["fetched_at"]) if src is not None else None,
            "extraction_method": "rules",
            "is_crime": True,
        })
    return rows


_PLACE_NOISE = re.compile(r"\b(district|city|commissionerate|police|urban|rural|mandal)\b", re.I)


def resolve_parent(place: Any, lookup: dict[str, str]) -> str | None:
    """Parent district for a free-text place ("Kumram Bheem Asifabad district", "Cyberabad Police"), else None."""
    if not isinstance(place, str) or not place.strip():
        return None
    text = place.strip().lower()
    if text in lookup:
        return lookup[text]
    core = " ".join(_PLACE_NOISE.sub(" ", text).split())
    if not core:
        return None
    if core in lookup:
        return lookup[core]
    # Containment either way: "gadwal" in "jogulamba gadwal", "kumram bheem asifabad" vs "kumuram bheem asifabad".
    hits = {parent for key, parent in lookup.items() if core in key or (len(key) > 4 and key in core)}
    if len(hits) == 1:
        return hits.pop()
    close = {parent for key, parent in lookup.items() if fuzz.token_set_ratio(core, key) >= 90}
    return close.pop() if len(close) == 1 else None


def _read_jsonl(path: Path) -> list[dict[str, Any]]:
    """Parse a JSONL file, skipping blank, malformed and non-object lines (counted on stdout)."""
    out: list[dict[str, Any]] = []
    skipped = 0
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        try:
            obj = json.loads(line)
        except json.JSONDecodeError:
            skipped += 1
            continue
        if isinstance(obj, dict):
            out.append(obj)
        else:
            skipped += 1
    if skipped:
        print(f"{path.name}: skipped {skipped} malformed line(s)")
    return out


def _raw_articles() -> dict[str, dict[str, Any]]:
    """Article metadata by article_id from the cleaned news file, plus newer rows from data/raw/raw_news.csv."""
    frames = [pd.read_csv(CLEAN / "raw_news_clean.csv")]
    raw_path = ROOT / "data" / "raw" / "raw_news.csv"
    if raw_path.is_file():
        frames.append(pd.read_csv(raw_path))
    articles: dict[str, dict[str, Any]] = {}
    for frame in frames:
        for r in frame.to_dict("records"):
            aid = _py(r.get("article_id"))
            if aid and aid not in articles:
                articles[aid] = {
                    "article_id": aid, "title": _py(r.get("title")), "summary": _py(r.get("summary")),
                    "url": _py(r.get("url")), "publisher": _py(r.get("source_name")),
                    "crime_keywords": _py(r.get("crime_keywords")), "occurred_at": _py(r.get("published_at")),
                    "fetched_at": _py(r.get("fetched_at")),
                    "region_scoped_feed": str(r.get("region_scoped_feed")).lower() == "true",
                    "extraction_method": "rules", "is_crime": True,
                }
    return articles


def _place_at(rec: dict[str, Any], parent: str, centroids: dict[str, tuple[float, float]]) -> None:
    """Put a record at its parent district's centroid (district precision)."""
    lat, lon = centroids[parent]
    rec.update(district=parent, lat=lat, lon=lon, geo_precision="district", h3_cell=h3.latlng_to_cell(lat, lon, 5))


def overlay_extraction(
    base: list[dict[str, Any]], records: list[dict[str, Any]], lookup: dict[str, str],
    centroids: dict[str, tuple[float, float]], articles: dict[str, dict[str, Any]] | None = None,
) -> list[dict[str, Any]]:
    """Merge extraction records (docs/extraction-schema.md) onto article rows by article_id.

    Articles without an extraction record keep their rule-based fields. Extraction records whose
    article is not in `base` are built from `articles` (raw news metadata); records with no
    article metadata at all are dropped and counted.
    """
    by_id = {r["article_id"]: dict(r) for r in base if r.get("article_id")}
    order = [r["article_id"] for r in base if r.get("article_id")]
    no_id = [dict(r) for r in base if not r.get("article_id")]
    dropped = 0
    for ext in records:
        aid = ext.get("article_id")
        if not aid:
            dropped += 1
            continue
        row = by_id.get(aid)
        if row is None:
            meta = (articles or {}).get(aid)
            if meta is None or not meta.get("title"):
                dropped += 1
                continue
            row = dict(meta)
            by_id[aid] = row
            order.append(aid)
        evidence = ext.get("evidence") if isinstance(ext.get("evidence"), dict) else {}
        row["is_crime"] = bool(ext.get("is_crime_incident")) and bool(ext.get("in_telangana"))
        row["crime_category"] = ext.get("crime_category") or row.get("crime_category") or "Unclassified"
        row["crime_detail"] = ext.get("crime_subtype") or row.get("crime_detail")
        row["summary_1line"] = ext.get("summary_1line")
        row["locality"] = ext.get("locality")
        row["incident_date"] = ext.get("incident_date")
        row["date_precision"] = ext.get("date_precision")
        row["evidence_quote"] = evidence.get("crime")
        row["extraction_method"] = ext.get("extraction_method") or "llm"
        row["police_unit"] = ext.get("police_unit_guess")
        # Signals the v1 scorer and dedup read (ADR 0008); not stored as DB columns.
        row["official_action"] = ext.get("official_action")
        row["rumour_markers"] = ext.get("rumour_markers")
        row["in_telangana"] = ext.get("in_telangana")
        row["district_or_city"] = ext.get("district_or_city")
        place = ext.get("locality") or ext.get("district_or_city")
        row["place_name"] = place or row.get("place_name")
        candidates = [p for p in (ext.get("locality"), ext.get("district_or_city"), ext.get("police_unit_guess")) if p]
        geo = resolve_many(candidates) if resolve_many and candidates else None
        if geo is not None and geo.lat is not None and geo.parent_district_pre2016 in centroids:
            # Gazetteer hit (workstream D): its precision and police unit win over the extractor's guess.
            row.update(district=geo.parent_district_pre2016, lat=geo.lat, lon=geo.lon,
                       geo_precision=geo.geo_precision, h3_cell=geo.h3_r5 or h3.latlng_to_cell(geo.lat, geo.lon, 5))
            row["police_unit"] = geo.police_unit_ncrb or row["police_unit"]
            continue
        parent = next(
            (p for p in (resolve_parent(v, lookup) for v in
                         (ext.get("locality"), ext.get("district_or_city"), ext.get("police_unit_guess"))) if p),
            None,
        )
        if parent and parent in centroids:
            _place_at(row, parent, centroids)
        # Otherwise keep the base row's keyword-based location (or none) until the geocoder (workstream D) lands.
    if dropped:
        print(f"extraction overlay: dropped {dropped} record(s) with no article metadata")
    return [by_id[a] for a in order] + no_id


def _jsonl_incidents(path: Path, lookup: dict[str, str], centroids: dict[str, tuple[float, float]]) -> list[dict[str, Any]]:
    """Legacy full-record JSONL (each line carries its own title): known fields and aliases kept, the rest ignored."""
    rows: list[dict[str, Any]] = []
    for raw in _read_jsonl(path):
        rec = {k: raw[k] for k in INCIDENT_FIELDS if k in raw}
        for alias, canon in FIELD_ALIASES.items():
            if alias in raw and canon not in rec:
                rec[canon] = raw[alias]
        if not str(rec.get("title") or "").strip():
            continue
        district = rec.get("district")
        parent = lookup.get(str(district).strip().lower()) if district else None
        if parent is None and rec.get("police_unit"):
            parent = lookup.get(str(rec["police_unit"]).strip().lower())
        rec["district"] = parent
        if rec.get("lat") is None or rec.get("lon") is None:
            rec["lat"] = rec["lon"] = None
            if parent in centroids:
                rec["lat"], rec["lon"] = centroids[parent]
                rec["geo_precision"] = "district"
        rec["geo_precision"] = normalise_precision(rec.get("geo_precision")) if rec.get("lat") is not None else None
        if rec.get("lat") is not None and not rec.get("h3_cell"):
            rec["h3_cell"] = h3.latlng_to_cell(float(rec["lat"]), float(rec["lon"]), 5)
        rec["place_name"] = rec.get("place_name") or rec.get("locality") or parent
        rec["crime_category"] = rec.get("crime_category") or "Unclassified"
        rec["is_crime"] = True if rec.get("is_crime") is None else bool(rec["is_crime"])
        rec["region_scoped_feed"] = bool(rec.get("region_scoped_feed"))
        rows.append(rec)
    return rows


def build_incident_frame(summary: pd.DataFrame) -> pd.DataFrame:
    """News incidents from extracted/incidents.jsonl when present, else from crime_h3_indexed.csv."""
    rows = _csv_incidents()
    if JSONL_PATH.is_file():
        centroids = {
            r.parent_district: (float(r.lat), float(r.lon))
            for r in summary.dropna(subset=["parent_district", "lat"]).drop_duplicates("parent_district").itertuples()
        }
        lookup = _parent_lookup(summary)
        records = _read_jsonl(JSONL_PATH)
        if records and all(r.get("title") and not r.get("article_id") for r in records):
            rows = _jsonl_incidents(JSONL_PATH, lookup, centroids)  # legacy self-contained records
        else:
            rows = overlay_extraction(rows, records, lookup, centroids, _raw_articles())
        n_crime = sum(1 for r in rows if r.get("is_crime") is not False)
        print(f"incidents: {len(rows)} articles, {n_crime} crime, {len(rows) - n_crime} not-crime (from {JSONL_PATH.name})")
    df = pd.DataFrame(rows)
    for col in INCIDENT_FIELDS:
        if col not in df.columns:
            df[col] = None
    df["occurred_at"] = pd.to_datetime(df["occurred_at"], utc=True, errors="coerce")
    df["fetched_at"] = pd.to_datetime(df["fetched_at"], utc=True, errors="coerce")
    df["source"] = "news"
    df["geo_status"] = df["lat"].map(lambda v: "valid" if pd.notna(v) else "missing")
    df["is_crime"] = df["is_crime"].map(lambda v: True if v is None or pd.isna(v) else bool(v))
    return df.reset_index(drop=True)


def _apply_rules(df: pd.DataFrame) -> pd.DataFrame:
    """Fill reliability fields with the v0 rules unless the extractor already supplied them."""
    scored = score_frame(df)
    has_score = df["reliability_score"].notna()
    df["reliability_score"] = df["reliability_score"].where(has_score, scored["reliability_score"]).astype(int)
    labels = [
        lab if isinstance(lab, str) and lab else label_for(int(score))
        for lab, score in zip(df["reliability_label"], df["reliability_score"])
    ]
    # Rule-scored rows always take the rule label; supplied scores keep theirs.
    df["reliability_label"] = [lab if given else scored.at[i, "reliability_label"] for i, (lab, given) in enumerate(zip(labels, has_score))]
    df["reliability_reasons"] = [
        r if isinstance(r, list) and r else scored.at[i, "reliability_reasons"] for i, r in enumerate(df["reliability_reasons"])
    ]
    return df


def seed_incidents(session: Session, summary: pd.DataFrame) -> pd.DataFrame:
    """Score, cluster and store the news incidents; returns the frame for alert generation."""
    df = _apply_rules(build_incident_frame(summary))
    if df["cluster_id"].isna().any():
        df["cluster_id"] = assign_clusters(df)
    df["cluster_id"] = df["cluster_id"].astype(int)
    df["source_count"] = df.groupby("cluster_id")["cluster_id"].transform("size")
    df["cluster_size"] = df["source_count"]
    df["id"] = range(1, len(df) + 1)

    cols = [c.name for c in m.Incident.__table__.columns]
    out = df.copy()
    out["occurred_at"] = out["occurred_at"].map(_iso)
    bulk(session, m.Incident, records(out[cols]))
    sources = []
    for _, r in df.iterrows():
        given = r["sources"] if isinstance(r["sources"], list) else []
        entries = [s for s in given if isinstance(s, dict)] or [{
            "publisher": r["publisher"], "url": r["url"], "published_at": r["occurred_at"],
            "fetched_at": r["fetched_at"], "region_scoped_feed": r["region_scoped_feed"],
        }]
        for s in entries:
            sources.append({
                "incident_id": int(r["id"]), "publisher": _py(s.get("publisher")), "url": _py(s.get("url")),
                "published_at": _iso(pd.to_datetime(s.get("published_at"), utc=True, errors="coerce")),
                "fetched_at": _iso(pd.to_datetime(s.get("fetched_at", r["fetched_at"]), utc=True, errors="coerce")),
                "region_scoped_feed": bool(s.get("region_scoped_feed", r["region_scoped_feed"])),
            })
    bulk(session, m.IncidentSource, sources)
    return df


def seed_reference(session: Session) -> None:
    """Load cited official figures from data/reference/official_reference.csv when it exists."""
    if not REFERENCE_CSV.is_file():
        return
    df = pd.read_csv(REFERENCE_CSV, dtype=str).dropna(how="all")
    for col in ("value_from", "value_to", "change_pct"):
        df[col] = pd.to_numeric(df[col], errors="coerce") if col in df.columns else None
    cols = [c.name for c in m.OfficialReference.__table__.columns if c.name != "id"]
    for c in cols:
        if c not in df.columns:
            df[c] = None
    bulk(session, m.OfficialReference, records(df[cols]))


# --- alerts -------------------------------------------------------------------------------------


def seed_alerts(session: Session, summary: pd.DataFrame, incidents: pd.DataFrame) -> None:
    """Run the v0 alert rules and store the results."""
    official = official_surge_alerts(summary)
    latest = int(summary["year"].max())
    for a in official:
        a["active"] = a["year"] == latest
    centroids = {
        r.parent_district: (float(r.lat), float(r.lon))
        for r in summary.dropna(subset=["parent_district", "lat"]).drop_duplicates("parent_district").itertuples()
    }
    news = news_volume_alerts(incidents, centroids)
    for a in news:
        a["active"] = True
    allv = sorted(official + news, key=lambda a: (a["year"], a["scope_name"], a["crime_key"]))
    bulk(session, m.Alert, [{"id": i, **a} for i, a in enumerate(allv, start=1)])


# --- model --------------------------------------------------------------------------------------


def _model_key(label: str) -> str:
    """'Random Forest' -> 'random_forest'; baselines keep their own snake_case."""
    return snake(label)


def seed_model(session: Session) -> None:
    """Load ml_* tables plus the evaluation tables kept in meta."""
    config = json.loads((MODEL / "models" / "model_config.json").read_text(encoding="utf-8"))
    selected = snake(config["selected_model"])
    comparison = pd.read_csv(MODEL / "model_comparison.csv")
    rows = []
    for r in comparison.to_dict("records"):
        key = snake(r["model"])
        metrics = {snake(k): _py(v) for k, v in r.items() if k not in {"model", "selected"} and isinstance(_py(v), (int, float)) and not isinstance(_py(v), bool)}
        rows.append({
            "name": key, "label": MODEL_NAMES[key], "selected": key == selected,
            "params": config.get(key, {}), "metrics": metrics,
        })
    bulk(session, m.MlModel, rows)

    preds = []
    for name in ("backtest_predictions", "validation_predictions"):
        preds.append(pd.read_csv(MODEL / f"{name}.csv"))
    pred = pd.concat(preds, ignore_index=True)
    pred["model"] = pred["model"].map(snake)
    pred = pred.rename(columns={"actual_label": "actual", "predicted_label": "predicted"})
    cols = [c.name for c in m.MlPrediction.__table__.columns if c.name != "id"]
    bulk(session, m.MlPrediction, records(pred[cols]))

    feats = pd.read_csv(MODEL / "feature_importance.csv")
    cols = [c.name for c in m.MlFeature.__table__.columns if c.name != "id"]
    bulk(session, m.MlFeature, records(feats[cols]))

    geo = pd.read_csv(MODEL / "geographic_performance.csv")
    fa = pd.read_csv(MODEL / "false_alerts_by_area.csv")[["model", "h3_cell", "false_alerts_per_100_predictions"]]
    area = geo.merge(fa, on=["model", "h3_cell"], how="left").rename(
        columns={"false_alerts_per_100_predictions": "false_alerts_per_100"}
    )
    area["model"] = area["model"].map(snake)
    centers = pd.read_csv(SPATIAL / "spatial_aggregates.csv")
    centers = centers[(centers["resolution"] == 5) & (centers["source"] == "official_ncrb")].set_index("h3_cell")
    area["lat"] = area["h3_cell"].map(centers["cell_lat"])
    area["lon"] = area["h3_cell"].map(centers["cell_lon"])
    cols = [c.name for c in m.MlAreaPerf.__table__.columns if c.name != "id"]
    bulk(session, m.MlAreaPerf, records(area[cols]))

    def table(name: str) -> list[dict[str, Any]]:
        return records(pd.read_csv(MODEL / f"{name}.csv"))

    bulk(session, m.Meta, [
        {"key": "model_config", "value": config},
        {"key": "eval_table", "value": table("classification_metrics")},
        {"key": "class_metrics", "value": table("class_metrics")},
        {"key": "auc", "value": table("auc_metrics")},
        {"key": "calibration", "value": table("calibration_metrics")},
        {"key": "period_performance", "value": table("monthly_performance")},
        {"key": "partitions", "value": PARTITIONS},
    ])


# --- artifacts ----------------------------------------------------------------------------------

_ACRONYMS = {"rf": "RF", "xgb": "XGBoost", "h3": "H3", "gi": "Gi*", "roc": "ROC", "ndps": "NDPS", "yoy": "YoY", "cramers": "Cramer's", "v": "V"}


def humanise(stem: str) -> str:
    """'06_hotspot_gi_star' -> 'Hotspot Gi* star'."""
    words = re.sub(r"^\d+_", "", stem).split("_")
    out = [_ACRONYMS.get(w, w) for w in words]
    text = " ".join(out)
    return text[:1].upper() + text[1:]


def seed_artifacts(session: Session) -> None:
    """Scan the plot folders and store one artifact per file."""
    rows = []
    for stage, folder, prefix in ARTIFACT_DIRS:
        if not folder.is_dir():
            continue
        for f in sorted(folder.iterdir()):
            if f.suffix.lower() not in {".png", ".html"}:
                continue
            rows.append({
                "stage": stage, "kind": "map" if f.suffix.lower() == ".html" else "plot",
                "path": str(f.relative_to(ROOT).as_posix()), "title": humanise(f.stem),
                "caption": CAPTIONS.get((stage, f.stem), ""), "url": f"{prefix}/{f.name}",
            })
    bulk(session, m.Artifact, rows)


# --- entry points -------------------------------------------------------------------------------


def seed_all() -> dict[str, int]:
    """Drop and recreate every table, load all sources, and return row counts."""
    path = db_file()
    if path is not None:
        path.parent.mkdir(parents=True, exist_ok=True)
    engine = get_engine()
    m.Base.metadata.drop_all(engine)
    m.Base.metadata.create_all(engine)
    with new_session() as session:
        summary, _, basis = seed_official(session)
        seed_spatial(session)
        incidents = seed_incidents(session, summary)
        seed_alerts(session, summary, incidents[incidents["is_crime"]])
        seed_reference(session)
        seed_model(session)
        seed_artifacts(session)
        bulk(session, m.Meta, [
            {"key": "built_at", "value": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")},
            {"key": "official_basis", "value": basis},
        ])
        session.commit()
        return m.table_counts(session)


def main() -> None:
    """CLI entry point."""
    start = time.perf_counter()
    counts = seed_all()
    for name, n in counts.items():
        print(f"{name:18s} {n:>8d}")
    print(f"seeded in {time.perf_counter() - start:.1f}s")


if __name__ == "__main__":
    main()
