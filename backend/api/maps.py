"""Map routes: H3 hexes and district polygons as GeoJSON."""
from __future__ import annotations

import json
from functools import lru_cache
from typing import Any, Literal

import h3
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend.api.common import IS_CRIME, all_categories, csv_list, latest_official_year, official_years
from backend.constants import PARENT_DISTRICTS, ROOT, TRACKED_HEADS
from backend.database import models as m
from backend.database.connection import get_session
from backend.database.schemas import HexCollection

router = APIRouter()

DISTRICT_GEOJSON = ROOT / "data" / "official" / "raw_github" / "telangana_districts.geojson"
DISTRICT_NAME_FIXES = {"RANGAREDDY": "Ranga Reddy", "RANGA REDDY": "Ranga Reddy"}
DEFAULT_HEAD = "total_cognizable_ipc_crimes"
FALLBACK_HEAD = "crimes_against_women_total"


def hex_polygon(cell: str) -> dict[str, Any]:
    """Closed GeoJSON polygon for an H3 cell, coordinates in [lon, lat] order."""
    ring = [[lng, lat] for lat, lng in h3.cell_to_boundary(cell)]
    ring.append(ring[0])
    return {"type": "Polygon", "coordinates": [ring]}


def district_name(raw: str) -> str:
    """Map a D_N value (uppercase) to the parent-district name used in the data."""
    key = raw.strip().upper()
    return DISTRICT_NAME_FIXES.get(key, key.title())


@lru_cache(maxsize=1)
def district_features() -> tuple[dict[str, Any], ...]:
    """Features of the 10 district polygons with a normalised district name."""
    data = json.loads(DISTRICT_GEOJSON.read_text(encoding="utf-8"))
    feats = []
    for f in data["features"]:
        name = district_name(f["properties"]["D_N"])
        if name not in PARENT_DISTRICTS:
            raise ValueError(f"District polygon {name!r} is not one of the 10 parent districts")
        feats.append({"type": "Feature", "geometry": f["geometry"], "properties": {"district": name}})
    return tuple(feats)


def _cell_names(session: Session) -> dict[str, str]:
    """H3 r5 cell -> parent district name."""
    rows = session.execute(
        select(m.H3Cell.h3_cell, m.H3Cell.name).where(m.H3Cell.resolution == 5, m.H3Cell.source == "official_ncrb")
    )
    return {cell: name for cell, name in rows}


@router.get("/map/hexes", response_model=HexCollection)
def hexes(
    source: Literal["news", "official"] = "news",
    year: int | None = None,
    category: str | None = None,
    session: Session = Depends(get_session),
) -> HexCollection:
    """H3 r5 hexes with incident counts (news) or official yearly counts (official)."""
    names = _cell_names(session)
    cats = csv_list(category)
    known = set(all_categories(session))
    if bad := [c for c in cats if c not in known]:
        raise HTTPException(422, f"Unknown categories {bad}")
    rows: list[tuple[str, int, dict[str, int]]] = []  # (cell, count, per-category counts)
    if source == "news":
        stmt = select(m.Incident.h3_cell, m.Incident.crime_category, func.count()).where(IS_CRIME, m.Incident.h3_cell.is_not(None))
        if cats:
            stmt = stmt.where(m.Incident.crime_category.in_(cats))
        by_cell: dict[str, dict[str, int]] = {}
        for cell, cat, n in session.execute(stmt.group_by(m.Incident.h3_cell, m.Incident.crime_category)):
            by_cell.setdefault(cell, {})[cat or "Unclassified"] = n
        rows = [(cell, sum(counts.values()), counts) for cell, counts in by_cell.items()]
        # Locality-level incidents fall in cells outside the 10 district cells: name them by their
        # most-reported locality, then district.
        label = func.coalesce(m.Incident.locality, m.Incident.district)
        for cell, place, _n in session.execute(
            select(m.Incident.h3_cell, label, func.count()).where(IS_CRIME, m.Incident.h3_cell.in_(list(by_cell)))
            .group_by(m.Incident.h3_cell, label).order_by(func.count().desc())
        ):
            if cell not in names and place:
                names[cell] = place
    else:
        years = official_years(session)
        year = year if year is not None else latest_official_year(session)
        if year not in years:
            raise HTTPException(422, f"No official data for {year}; available years: {years}")
        for row in session.scalars(select(m.CellYear).where(m.CellYear.year == year)):
            counts = {c: n for c, n in (row.categories or {}).items() if not cats or c in cats}
            rows.append((row.h3_cell, sum(counts.values()) if cats else row.count_total, counts))
    features = []
    for cell, count, counts in sorted(rows):
        features.append({
            "type": "Feature",
            "geometry": hex_polygon(cell),
            "properties": {
                "h3_cell": cell, "name": names.get(cell), "count": int(count),
                "top_category": max(counts, key=counts.get) if counts else None,
                "categories": {k: int(v) for k, v in counts.items()},
            },
        })
    return HexCollection(features=features)


@router.get("/map/districts", response_model=HexCollection)
def districts(
    year: int | None = None,
    head: str = DEFAULT_HEAD,
    session: Session = Depends(get_session),
) -> HexCollection:
    """The 10 parent-district polygons with an official value, news count and alert count."""
    if head not in TRACKED_HEADS:
        raise HTTPException(422, f"Unknown head {head!r}; expected one of {list(TRACKED_HEADS)}")
    years = official_years(session)
    year = year if year is not None else years[-1]
    if year not in years:
        raise HTTPException(422, f"No official data for {year}; available years: {years}")

    def totals(key: str) -> dict[str, int | None]:
        col = getattr(m.UnitSummary, key)
        rows = session.execute(
            select(m.UnitSummary.parent_district, func.sum(col))
            .where(m.UnitSummary.year == year, m.UnitSummary.parent_district.is_not(None))
            .group_by(m.UnitSummary.parent_district)
        )
        return {d: (int(v) if v is not None else None) for d, v in rows}

    values = totals(head)
    if head == DEFAULT_HEAD and not any(v is not None for v in values.values()):
        head, values = FALLBACK_HEAD, totals(FALLBACK_HEAD)
    news = dict(session.execute(select(m.Incident.district, func.count()).where(IS_CRIME, m.Incident.district.is_not(None)).group_by(m.Incident.district)).all())
    alerts = dict(session.execute(
        select(m.Alert.district, func.count()).where(m.Alert.active.is_(True), m.Alert.district.is_not(None)).group_by(m.Alert.district)
    ).all())
    features = []
    for f in district_features():
        name = f["properties"]["district"]
        features.append({
            "type": "Feature",
            "geometry": f["geometry"],
            "properties": {
                "district": name, "official_value": values.get(name), "head": head, "year": year,
                "news_count": int(news.get(name, 0)), "alert_count": int(alerts.get(name, 0)),
            },
        })
    return HexCollection(features=features)
