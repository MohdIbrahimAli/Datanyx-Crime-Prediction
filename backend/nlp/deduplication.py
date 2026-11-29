"""Duplicate-story clustering (ADR 0003 v0, ADR 0008 v1).

Two entry points, both pure functions over a DataFrame:

* `assign_clusters(df)` returns a 1-based cluster id per row (the signature the seed calls).
* `cluster_frame(df)` returns the full result: cluster_id, cluster_size, canonical (representative) row.

v1 runs when extraction columns are present (`summary_1line` has at least one value). Then only rows that are
crime incidents in Telangana (`is_crime`) can merge, and two rows merge when ALL of these hold:
same crime category, location agreement, dates within DATE_WINDOW_DAYS, and summary text similarity at or
above SUMMARY_THRESHOLD. Union-find makes the merge transitive. Without extraction columns the v0 rule applies
(same district + category, 48 h, title similarity >= 80).
"""
from __future__ import annotations

import re
from collections.abc import Sequence
from functools import lru_cache

import pandas as pd
from rapidfuzz import fuzz, utils

from backend.analytics import geocoding

# v0
TITLE_THRESHOLD = 80
WINDOW_HOURS = 48
# v1 (chosen on the 65 extracted articles, see docs/evaluation-dedup.md)
SUMMARY_THRESHOLD = 60
UNKNOWN_LOCATION_THRESHOLD = 75  # stricter text bar when either article names no place at all
DATE_WINDOW_DAYS = 2
FIGURE_TOLERANCE = 0.10  # two amounts / ages / terms "match" when within 10 %
# Categories the extractor uses interchangeably for the same fraud story (ADR 0008).
CATEGORY_FAMILIES = [{"Cyber crime", "Economic, fraud & organised"}]
# Greater Hyderabad spans two pre-2016 districts; a city-level mention ("Hyderabad") agrees with either.
METRO_DISTRICTS = {"Hyderabad", "Ranga Reddy"}

ESTABLISHED_PUBLISHERS = {
    "hindu", "times of india", "new indian express", "telangana today", "deccan chronicle", "siasat",
}

_SUFFIX_RE = re.compile(r"\s+[-|–]\s+[^-|–]{1,40}$")


def core_title(title: str | None) -> str:
    """Drop trailing ' - Publisher' style suffixes that aggregators append to titles."""
    text = (title or "").strip()
    for _ in range(2):
        text = _SUFFIX_RE.sub("", text)
    return text


def title_similarity(a: str | None, b: str | None) -> float:
    """rapidfuzz token_set_ratio of two titles after removing publisher suffixes."""
    return fuzz.token_set_ratio(core_title(a), core_title(b), processor=utils.default_process)


def text_similarity(a: str | None, b: str | None) -> float:
    """rapidfuzz token_set_ratio of two summaries or titles (publisher suffixes removed)."""
    return title_similarity(a, b)


def _same(a: object, b: object) -> bool:
    """Treat two missing values as equal, otherwise compare directly."""
    if pd.isna(a) and pd.isna(b):
        return True
    return a == b


def canonical_publisher(name: str | None) -> str:
    """Lower-case outlet name without a leading 'The ', section suffix ('- Hyderabad') or '(via Google News)'."""
    text = (name or "").strip().lower()
    text = re.sub(r"\(via [^)]*\)", "", text)
    text = re.split(r"\s+[-|–]\s+", text)[0].strip()
    text = re.sub(r"\.(com|in)$", "", text)
    if text.startswith("the "):
        text = text[4:]
    return text


def is_established(name: str | None) -> bool:
    """True for the established outlets listed in ADR 0003."""
    return canonical_publisher(name) in ESTABLISHED_PUBLISHERS


def has_extraction(df: pd.DataFrame) -> bool:
    """True when the frame carries extraction output (docs/extraction-schema.md) for at least one row."""
    return {"is_crime", "summary_1line"} <= set(df.columns) and bool(df["summary_1line"].notna().any())


def _col(df: pd.DataFrame, name: str) -> list:
    return df[name].tolist() if name in df.columns else [None] * len(df)


def _clean(v: object) -> str | None:
    if v is None or (not isinstance(v, str) and pd.isna(v)):
        return None
    text = str(v).strip()
    return text or None


@lru_cache(maxsize=4096)
def _resolve(place: str | None, hint: str | None):
    return geocoding.resolve(place, hint)


def place_info(df: pd.DataFrame) -> list[dict]:
    """Per row: resolved place, precision, parent district and police units (empty/None when unknown)."""
    out = []
    for loc, city, pname, dist, unit in zip(
        _col(df, "locality"), _col(df, "district_or_city"), _col(df, "place_name"),
        _col(df, "district"), _col(df, "police_unit"),
    ):
        place = _clean(loc) or _clean(city) or _clean(pname)
        hint = _clean(dist)
        res = _resolve(place, hint)
        guess = _resolve(_clean(unit), None) if _clean(unit) else None
        parent = res.parent_district_pre2016 or hint or (guess.parent_district_pre2016 if guess else None)
        units = {u for u in (res.police_unit_ncrb, guess.police_unit_ncrb if guess else None) if u}
        known = bool(res.place or parent)
        out.append({
            "place": (res.place or "").lower() or None,
            "precision": res.geo_precision if res.place else ("district" if parent else "none"),
            "parent": parent,
            "units": units,
            "known": known,
        })
    return out


def locations_agree(a: dict, b: dict) -> bool:
    """Same resolved place, a shared police unit, or the same parent district when one side is only district-level."""
    if not (a["known"] and b["known"]):
        return False
    if a["place"] and a["place"] == b["place"]:
        return True
    if a["units"] & b["units"]:
        return True
    coarse = a["precision"] != "locality" or b["precision"] != "locality"
    if not coarse or not (a["parent"] and b["parent"]):
        return False
    return a["parent"] == b["parent"] or {a["parent"], b["parent"]} <= METRO_DISTRICTS


_WORDS = {w: i for i, w in enumerate(
    "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen "
    "seventeen eighteen nineteen twenty".split())}
_NUM = r"(\d[\d,]*(?:\.\d+)?|" + "|".join(_WORDS) + r")"
_MONEY_RE = re.compile(rf"(?:rs\.?|₹|inr)\s*{_NUM}\s*(crore|cr|lakh|lakhs|l)?\b", re.I)
_AGE_RE = re.compile(rf"\b{_NUM}[- ]year[- ]old", re.I)
_TERM_RE = re.compile(rf"\b{_NUM}[- ]years?\b(?![- ]old)", re.I)
_UNIT = {"crore": 1e7, "cr": 1e7, "lakh": 1e5, "lakhs": 1e5, "l": 1e5}


def _to_num(tok: str) -> float:
    t = tok.lower().replace(",", "")
    return float(_WORDS[t]) if t in _WORDS else float(t)


def figures(text: str | None) -> dict[str, list[float]]:
    """Money (in rupees), ages and sentence terms (years) mentioned in a text; years like 2017 are ignored."""
    t = text or ""
    out: dict[str, list[float]] = {}
    for m in _MONEY_RE.finditer(t):
        out.setdefault("money", []).append(_to_num(m.group(1)) * _UNIT.get((m.group(2) or "").lower(), 1.0))
    for kind, rx in (("age", _AGE_RE), ("term", _TERM_RE)):
        vals = [_to_num(m.group(1)) for m in rx.finditer(t)]
        if vals:
            out[kind] = vals
    return out


def figures_conflict(a: str | None, b: str | None) -> bool:
    """True when both texts state the same kind of figure and no two values agree within FIGURE_TOLERANCE."""
    fa, fb = figures(a), figures(b)
    for kind in fa.keys() & fb.keys():
        if not any(abs(x - y) <= FIGURE_TOLERANCE * max(x, y) for x in fa[kind] for y in fb[kind]):
            return True
    return False


def categories_compatible(a: object, b: object) -> bool:
    """Same category, or two categories of one fraud family."""
    return a == b or any(a in fam and b in fam for fam in CATEGORY_FAMILIES)


def event_dates(df: pd.DataFrame) -> list[pd.Timestamp]:
    """incident_date when present, else the publish date, as naive day-level timestamps (NaT when neither)."""
    inc = pd.to_datetime(pd.Series(_col(df, "incident_date"), index=df.index), errors="coerce", utc=True)
    pub = pd.to_datetime(df["occurred_at"], utc=True, errors="coerce")
    best = inc.where(inc.notna(), pub)
    return [t.tz_localize(None).normalize() if pd.notna(t) else pd.NaT for t in best]


def _pick_canonical(members: list[int], pubs: list, texts: list) -> int:
    """Established outlet first, then the longest text, then the first row."""
    return max(members, key=lambda i: (is_established(pubs[i]), len(texts[i] or ""), -i))


def cluster_frame(df: pd.DataFrame) -> pd.DataFrame:
    """Cluster rows; returns cluster_id, cluster_size, is_representative, canonical_index (frame index label).

    The result is indexed like `df`. In v1, rows that are not crime incidents in Telangana stay singletons.
    """
    n = len(df)
    parent = list(range(n))

    def find(i: int) -> int:
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    v1 = has_extraction(df)
    titles: Sequence[str] = df["title"].fillna("").tolist()
    cats = df["crime_category"].tolist()
    pubs = _col(df, "publisher")
    if v1:
        crime = [True if pd.isna(v) else bool(v) for v in _col(df, "is_crime")]
        if "in_telangana" in df.columns:
            crime = [c and (True if pd.isna(t) else bool(t)) for c, t in zip(crime, df["in_telangana"].tolist())]
        texts = [_clean(s) or t for s, t in zip(_col(df, "summary_1line"), titles)]
        places = place_info(df)
        dates = event_dates(df)
        for i in range(n):
            if not crime[i] or pd.isna(cats[i]) or cats[i] == "Unclassified":
                continue
            for j in range(i + 1, n):
                if not crime[j] or pd.isna(dates[i]) or pd.isna(dates[j]) or not categories_compatible(cats[i], cats[j]):
                    continue
                if abs((dates[i] - dates[j]).days) > DATE_WINDOW_DAYS:
                    continue
                sim = text_similarity(texts[i], texts[j])
                if places[i]["known"] and places[j]["known"]:
                    if not locations_agree(places[i], places[j]) or sim < SUMMARY_THRESHOLD:
                        continue
                elif sim < UNKNOWN_LOCATION_THRESHOLD:
                    continue
                if figures_conflict(texts[i], texts[j]):
                    continue
                parent[find(j)] = find(i)
    else:
        texts = list(titles)
        districts = df["district"].tolist()
        times = pd.to_datetime(df["occurred_at"], utc=True).tolist()
        window = pd.Timedelta(hours=WINDOW_HOURS)
        for i in range(n):
            for j in range(i + 1, n):
                if not (_same(districts[i], districts[j]) and _same(cats[i], cats[j])):
                    continue
                if pd.isna(times[i]) or pd.isna(times[j]) or abs(times[i] - times[j]) > window:
                    continue
                if title_similarity(titles[i], titles[j]) >= TITLE_THRESHOLD:
                    parent[find(j)] = find(i)

    roots = [find(i) for i in range(n)]
    seen: dict[int, int] = {}
    ids = [seen.setdefault(r, len(seen) + 1) for r in roots]
    groups: dict[int, list[int]] = {}
    for i, r in enumerate(roots):
        groups.setdefault(r, []).append(i)
    canon = {r: _pick_canonical(m, pubs, texts) for r, m in groups.items()}
    labels = list(df.index)
    return pd.DataFrame({
        "cluster_id": ids,
        "cluster_size": [len(groups[r]) for r in roots],
        "is_representative": [canon[r] == i for i, r in enumerate(roots)],
        "canonical_index": [labels[canon[r]] for r in roots],
    }, index=df.index)


def assign_clusters(df: pd.DataFrame) -> list[int]:
    """Return a 1-based cluster id per row (same order as df); singletons get their own id.

    Expects columns title, district, crime_category, occurred_at (timezone-aware datetimes). When extraction
    columns (is_crime, summary_1line, locality, incident_date ...) are present the v1 rules apply.
    """
    return cluster_frame(df)["cluster_id"].tolist()
