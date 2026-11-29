"""Offline place resolver: free text or a place name -> point, precision, parent district, police unit, H3 cells.

Reads data/reference/gazetteer.csv once (see scripts/build_gazetteer.py) and the old-district polygons
for centroids. No network access at import or at run time.

Precision (docs/data-rules.md N2):
  locality  a named place with an OpenStreetMap point
  unit      a police commissionerate; the point is the parent-district centroid, not a location
  district  only the parent district is known (also used for places whose point fell back to a centroid)
  none      nothing matched
"""
from __future__ import annotations

import csv
import json
import logging
import re
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import h3

from backend.constants import PARENT_DISTRICTS, ROOT

log = logging.getLogger(__name__)

GAZETTEER_PATH = ROOT / "data/reference/gazetteer.csv"
GEOJSON_PATH = ROOT / "data/official/raw_github/telangana_districts.geojson"

H3_COARSE = 5
H3_FINE = 8

_RANK = {"none": 0, "district": 1, "unit": 2, "locality": 3}


@dataclass(frozen=True)
class GeoResult:
    """Outcome of a lookup. Every field except geo_precision is None when nothing matched."""

    place: str | None
    lat: float | None
    lon: float | None
    geo_precision: str  # locality | unit | district | none
    parent_district_pre2016: str | None
    police_unit_ncrb: str | None
    h3_r5: str | None
    h3_r8: str | None


NO_RESULT = GeoResult(None, None, None, "none", None, None, None, None)


def _norm(text: str) -> str:
    return re.sub(r"\s+", " ", text.strip().lower())


def _parent_key(name: str) -> str:
    return re.sub(r"[^a-z]", "", name.lower())


@lru_cache(maxsize=1)
def _centroids() -> dict[str, tuple[float, float]]:
    """Centroid (lat, lon) of every old district polygon, keyed by PARENT_DISTRICTS name."""
    try:
        from shapely.geometry import shape
    except ImportError:  # pragma: no cover - shapely is a project dependency
        log.warning("shapely missing; district centroids unavailable")
        return {}
    by_key = {_parent_key(p): p for p in PARENT_DISTRICTS}
    out: dict[str, tuple[float, float]] = {}
    gj = json.loads(GEOJSON_PATH.read_text(encoding="utf-8"))
    for feat in gj["features"]:
        name = by_key.get(_parent_key(feat["properties"]["D_N"]))
        if name:
            c = shape(feat["geometry"]).centroid
            out[name] = (round(c.y, 6), round(c.x, 6))
    return out


@lru_cache(maxsize=1)
def _gazetteer() -> tuple[dict[str, dict], re.Pattern[str] | None]:
    """Load the gazetteer once: ({normalised alias -> row}, one regex over all aliases, longest first)."""
    index: dict[str, dict] = {}
    if not GAZETTEER_PATH.exists():
        log.warning("gazetteer not found at %s; only district hints will resolve", GAZETTEER_PATH)
        return index, None
    with GAZETTEER_PATH.open(encoding="utf-8", newline="") as fh:
        for row in csv.DictReader(fh):
            for name in [row["place"], *[a for a in row["aliases"].split("|") if a]]:
                index.setdefault(_norm(name), row)
    if not index:
        return index, None
    alts = sorted(index, key=len, reverse=True)
    body = "|".join(r"\s+".join(re.escape(w) for w in a.split(" ")) for a in alts)
    return index, re.compile(rf"(?<!\w)(?:{body})(?!\w)", re.IGNORECASE)


def _precision(row: dict) -> str:
    if row["place_type"] == "commissionerate":
        return "unit"
    if row["place_type"] == "district" or row["coord_source"] != "nominatim":
        return "district"  # a centroid or a whole-district name is never shown as an exact spot
    return "locality"


def _result(place: str, lat: float, lon: float, precision: str, parent: str | None, unit: str | None) -> GeoResult:
    return GeoResult(
        place=place, lat=lat, lon=lon, geo_precision=precision,
        parent_district_pre2016=parent, police_unit_ncrb=unit or None,
        h3_r5=h3.latlng_to_cell(lat, lon, H3_COARSE), h3_r8=h3.latlng_to_cell(lat, lon, H3_FINE),
    )


def _from_row(row: dict) -> GeoResult:
    return _result(row["place"], float(row["lat"]), float(row["lon"]), _precision(row),
                   row["parent_district_pre2016"] or None, row["police_unit_ncrb"])


def _from_hint(hint: str | None) -> GeoResult:
    """District-level fallback: the hint is a parent district name or any gazetteer name."""
    if not hint or not hint.strip():
        return NO_RESULT
    key = _parent_key(hint)
    for parent, (lat, lon) in _centroids().items():
        if _parent_key(parent) == key:
            return _result(parent, lat, lon, "district", parent, None)
    index, _ = _gazetteer()
    row = index.get(_norm(hint))
    if row:
        parent = row["parent_district_pre2016"]
        if parent in _centroids():
            lat, lon = _centroids()[parent]
            return _result(row["place"], lat, lon, "district", parent, row["police_unit_ncrb"] if row["place_type"] != "locality" else None)
    return NO_RESULT


def resolve(text_or_place: str | None, district_hint: str | None = None) -> GeoResult:
    """Resolve free text (or a bare place name) to the most specific known location.

    The most specific match wins (locality, then unit, then district; longer names break ties), matched
    case-insensitively on whole words only. With no match, `district_hint` (a parent district or a known
    place name) gives a district-level result; otherwise the result has geo_precision "none".
    """
    if not text_or_place or not text_or_place.strip():
        return _from_hint(district_hint)
    index, pattern = _gazetteer()
    best: tuple[tuple[int, bool, int], dict] | None = None
    if pattern is not None:
        for m in pattern.finditer(text_or_place):
            row = index[_norm(m.group(0))]
            score = (_RANK[_precision(row)], row["place_type"] != "district", len(m.group(0)))
            if best is None or score > best[0]:
                best = (score, row)
    if best is not None:
        return _from_row(best[1])
    return _from_hint(district_hint)


def resolve_many(places: list[str]) -> GeoResult:
    """Resolve several place strings and return the most specific result (first wins on ties)."""
    best = NO_RESULT
    for p in places or []:
        res = resolve(p)
        if _RANK[res.geo_precision] > _RANK[best.geo_precision]:
            best = res
    return best
