"""Rule-based duplicate-story clustering (ADR 0003): same district and category, within 48 h, similar titles."""
from __future__ import annotations

from collections.abc import Sequence

import re

import pandas as pd
from rapidfuzz import fuzz, utils

TITLE_THRESHOLD = 80
WINDOW_HOURS = 48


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


def _same(a: object, b: object) -> bool:
    """Treat two missing values as equal, otherwise compare directly."""
    if pd.isna(a) and pd.isna(b):
        return True
    return a == b


def assign_clusters(df: pd.DataFrame) -> list[int]:
    """Return a 1-based cluster id per row (same order as df); singletons get their own id.

    Expects columns title, district, crime_category, occurred_at (timezone-aware datetimes).
    """
    n = len(df)
    parent = list(range(n))

    def find(i: int) -> int:
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    titles: Sequence[str] = df["title"].fillna("").tolist()
    districts = df["district"].tolist()
    cats = df["crime_category"].tolist()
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

    ids: dict[int, int] = {}
    out: list[int] = []
    for i in range(n):
        root = find(i)
        out.append(ids.setdefault(root, len(ids) + 1))
    return out
