"""Pure trend helpers over the unit summary and category counts."""
from __future__ import annotations

from typing import Any

import pandas as pd

from backend.constants import STATE_TOTAL_UNIT, TRACKED_HEADS, UNCLASSIFIED


def head_value(summary: pd.DataFrame, unit: str, head: str, year: int) -> float | None:
    """Value of one head for one unit and year, or None when missing."""
    rows = summary[(summary["police_unit"] == unit) & (summary["year"] == year)]
    if rows.empty or pd.isna(rows.iloc[0][head]):
        return None
    return float(rows.iloc[0][head])


def pct_change(old: float, new: float) -> float | None:
    """Percentage change from old to new, rounded to 1 dp (None when old is 0)."""
    return round((new / old - 1) * 100, 1) if old else None


def surge_table(
    summary: pd.DataFrame, from_year: int, to_year: int, head: str | None = None,
    min_value: int = 20, limit: int = 15,
) -> list[dict[str, Any]]:
    """Rank police units by percentage rise of a head between two years (state-total row excluded)."""
    heads = [head] if head else list(TRACKED_HEADS)
    units = summary[summary["police_unit"] != STATE_TOTAL_UNIT]
    a = units[units["year"] == from_year].set_index("police_unit")
    b = units[units["year"] == to_year].set_index("police_unit")
    out: list[dict[str, Any]] = []
    for h in heads:
        for unit in a.index.intersection(b.index):
            old, new = a.at[unit, h], b.at[unit, h]
            if pd.isna(old) or pd.isna(new) or old <= 0 or new < min_value:
                continue
            out.append({
                "police_unit": unit, "head": h, "head_label": TRACKED_HEADS[h],
                "from_value": int(old), "to_value": int(new), "change_pct": pct_change(float(old), float(new)),
            })
    out.sort(key=lambda r: (-(r["change_pct"] or 0), r["police_unit"]))
    return out[:limit]


def news_vs_official(
    news_counts: dict[str, int], official_cases: dict[str, int]
) -> tuple[list[dict[str, Any]], int]:
    """Side-by-side category shares; unclassified news is left out of the shares. Returns (rows, n_unclassified)."""
    unclassified = int(news_counts.get(UNCLASSIFIED, 0))
    news = {k: v for k, v in news_counts.items() if k != UNCLASSIFIED}
    news_total = sum(news.values()) or 1
    off_total = sum(official_cases.values()) or 1
    rows = []
    for cat in sorted(set(news) | set(official_cases)):
        n, o = int(news.get(cat, 0)), int(official_cases.get(cat, 0))
        rows.append({
            "category": cat, "news_count": n, "news_share_pct": round(n / news_total * 100, 1),
            "official_cases": o, "official_share_pct": round(o / off_total * 100, 1),
        })
    rows.sort(key=lambda r: -r["official_cases"])
    return rows, unclassified
