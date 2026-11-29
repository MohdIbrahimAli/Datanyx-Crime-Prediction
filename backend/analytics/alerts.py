"""Surge alert rules (ADR 0004): official year-on-year surges per police unit and news-volume spikes."""
from __future__ import annotations

import math
from typing import Any

import pandas as pd

from backend.constants import ALERT_HEADS, STATE_TOTAL_UNIT, TRACKED_HEADS

MIN_CHANGE_PCT = 50.0
MIN_VALUE = 20
HIGH_CHANGE_PCT = 100.0
HIGH_MIN_VALUE = 50
HIGH_ZSCORE = 3.0
STD_FLOOR_FRACTION = 0.10  # z-score denominator is at least 10% of the prior mean, so small counts don't explode
NEWS_MIN_COUNT = 3
NEWS_HIGH_COUNT = 5
NEWS_WINDOW_DAYS = 7


def _std(values: list[float]) -> float:
    """Sample standard deviation (0 for fewer than two values)."""
    if len(values) < 2:
        return 0.0
    mean = sum(values) / len(values)
    return math.sqrt(sum((v - mean) ** 2 for v in values) / (len(values) - 1))


def official_surge_alerts(summary: pd.DataFrame, heads: list[str] | None = None) -> list[dict[str, Any]]:
    """Flag unit x head x year rises of at least 50% and 20 cases over the previous available year.

    The z-score compares the value with the mean of up to 3 prior available years. Years are never
    compared across an administrative change (admin_period), and the state-total row is skipped.
    Expects columns year, police_unit, admin_period, parent_district, lat, lon and the head columns.
    """
    alerts: list[dict[str, Any]] = []
    units = summary[summary["police_unit"] != STATE_TOTAL_UNIT]
    for unit, unit_df in units.groupby("police_unit", sort=True):
        unit_df = unit_df.sort_values("year")
        first = unit_df.iloc[0]
        for head in heads or ALERT_HEADS:
            series = unit_df[["year", "admin_period", head]].dropna(subset=[head])
            rows = list(series.itertuples(index=False))
            flagged: list[dict[str, Any]] = []
            for i in range(1, len(rows)):
                cur, prev = rows[i], rows[i - 1]
                value, baseline = float(cur[2]), float(prev[2])
                if cur.admin_period != prev.admin_period or baseline <= 0 or value < MIN_VALUE:
                    continue
                change = (value / baseline - 1) * 100
                if change < MIN_CHANGE_PCT:
                    continue
                prior = [float(r[2]) for r in rows[max(0, i - 3):i] if r.admin_period == cur.admin_period]
                prior_mean = sum(prior) / len(prior)
                z = (value - prior_mean) / max(_std(prior), STD_FLOOR_FRACTION * prior_mean, 1.0)
                big_jump = change >= HIGH_CHANGE_PCT and value >= HIGH_MIN_VALUE
                severity = "high" if big_jump and z >= HIGH_ZSCORE else "medium"
                label = TRACKED_HEADS.get(head, head)
                flagged.append({
                    "kind": "official_surge", "severity": severity, "scope": "police_unit",
                    "scope_name": unit, "district": first["parent_district"],
                    "lat": _num(first["lat"]), "lon": _num(first["lon"]),
                    "crime_key": head, "crime_label": label,
                    "period": str(int(cur.year)), "year": int(cur.year),
                    "baseline": baseline, "value": value,
                    "change_pct": round(change, 1), "zscore": round(z, 2),
                    "message": (
                        f"{label} in {unit} rose {change:.0f}% ({baseline:.0f} \u2192 {value:.0f}) vs {int(prev.year)}."
                    ),
                    "source": "official",
                })
            if flagged:
                earliest = min(a["year"] for a in flagged)
                for a in flagged:
                    a["first_flagged"] = earliest
                alerts.extend(flagged)
    return alerts


def news_volume_alerts(
    incidents: pd.DataFrame, centroids: dict[str, tuple[float, float]] | None = None
) -> list[dict[str, Any]]:
    """Flag districts whose last 7 days of news reach at least 3 incidents and twice their usual weekly pace.

    Expects columns district and occurred_at (timezone-aware datetimes). Usual pace is the district's
    daily average over the whole news window times 7.
    """
    df = incidents.dropna(subset=["district", "occurred_at"]).copy()
    if df.empty:
        return []
    df["occurred_at"] = pd.to_datetime(df["occurred_at"], utc=True)
    all_times = pd.to_datetime(incidents["occurred_at"], utc=True).dropna()
    end = all_times.max()
    span_days = max((end - all_times.min()).total_seconds() / 86400, float(NEWS_WINDOW_DAYS))
    win_start = (end - pd.Timedelta(days=NEWS_WINDOW_DAYS - 1)).normalize()
    period = f"{win_start.date()}..{end.date()}"
    alerts: list[dict[str, Any]] = []
    for district, g in df.groupby("district"):
        recent = int((g["occurred_at"] >= win_start).sum())
        usual = len(g) / span_days * NEWS_WINDOW_DAYS
        if recent < NEWS_MIN_COUNT or recent < 2 * usual:
            continue
        lat, lon = (centroids or {}).get(str(district), (None, None))
        change = (recent / usual - 1) * 100 if usual else None
        alerts.append({
            "kind": "news_volume", "severity": "high" if recent >= NEWS_HIGH_COUNT else "medium",
            "scope": "district", "scope_name": str(district), "district": str(district),
            "lat": lat, "lon": lon, "crime_key": "news_volume", "crime_label": "News incident volume",
            "period": period, "year": int(end.year), "baseline": round(usual, 1), "value": float(recent),
            "change_pct": round(change, 1) if change is not None else None, "zscore": None,
            "first_flagged": None,
            "message": (
                f"{recent} crime reports from {district} in the last {NEWS_WINDOW_DAYS} days "
                f"({period}), against about {usual:.1f} in a usual week."
            ),
            "source": "news",
        })
    return alerts


def _num(v: Any) -> float | None:
    """Convert a possibly-missing number to float or None."""
    return None if v is None or pd.isna(v) else float(v)
