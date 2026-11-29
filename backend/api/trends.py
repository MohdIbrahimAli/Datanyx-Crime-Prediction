"""Trend routes: official series, category mix, surges and news-vs-official."""
from __future__ import annotations

from typing import Any

import pandas as pd
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend.analytics.trends import news_vs_official, surge_table
from backend.api.common import IS_CRIME, check_districts, csv_list, latest_official_year, official_filter, official_years
from backend.constants import BREAKS, DEFAULT_TREND_HEADS, STATE_TOTAL_UNIT, TRACKED_HEADS
from backend.database import models as m
from backend.database.connection import get_session

router = APIRouter()


def _summary_frame(session: Session) -> pd.DataFrame:
    """The unit summary as a DataFrame (all heads)."""
    return pd.read_sql(select(m.UnitSummary), session.get_bind())


@router.get("/trends/official")
def official_trend(
    unit: str = STATE_TOTAL_UNIT,
    heads: str = ",".join(DEFAULT_TREND_HEADS),
    session: Session = Depends(get_session),
) -> dict[str, Any]:
    """Yearly values of the chosen heads for one police unit (only years that exist)."""
    keys = csv_list(heads) or list(DEFAULT_TREND_HEADS)
    if bad := [k for k in keys if k not in TRACKED_HEADS]:
        raise HTTPException(422, f"Unknown heads {bad}; expected keys of {list(TRACKED_HEADS)}")
    rows = list(session.scalars(select(m.UnitSummary).where(m.UnitSummary.police_unit == unit).order_by(m.UnitSummary.year)))
    if not rows:
        raise HTTPException(404, f"Unknown police unit {unit!r}")
    series = [{"year": r.year, **{k: getattr(r, k) for k in keys}} for r in rows]
    return {
        "unit": unit, "heads": [{"key": k, "label": TRACKED_HEADS[k]} for k in keys],
        "series": series, "breaks": BREAKS,
    }


@router.get("/trends/categories")
def category_trend(
    district: str | None = None,
    from_year: int | None = None,
    session: Session = Depends(get_session),
) -> dict[str, Any]:
    """Cases per crime category per year from official_stats, without double counting."""
    where, provisional, note = official_filter(session)
    if district:
        where.append(m.OfficialStat.parent_district.in_(check_districts([district])))
    if from_year is not None:
        where.append(m.OfficialStat.year >= from_year)
    rows = session.execute(
        select(m.OfficialStat.year, m.OfficialStat.crime_category, func.sum(m.OfficialStat.cases))
        .where(*where).group_by(m.OfficialStat.year, m.OfficialStat.crime_category)
    ).all()
    totals: dict[str, int] = {}
    by_year: dict[int, dict[str, int]] = {}
    for year, cat, n in rows:
        by_year.setdefault(year, {})[cat] = int(n)
        totals[cat] = totals.get(cat, 0) + int(n)
    categories = sorted(totals, key=lambda c: -totals[c])
    series = [{"year": y, **by_year[y]} for y in sorted(by_year)]
    return {"categories": categories, "series": series, "breaks": BREAKS, "provisional": provisional, "note": note}


@router.get("/trends/surges")
def surges(
    from_year: int = 2022,
    to_year: int = 2024,
    head: str | None = None,
    min_value: int = Query(50, ge=0),
    min_base: int = Query(20, ge=0),
    limit: int = Query(15, ge=1, le=500),
    session: Session = Depends(get_session),
) -> list[dict[str, Any]]:
    """Police units ranked by rise between two years (state-total row excluded).

    `min_base` drops rows whose starting value is tiny, so a 2 -> 276 jump doesn't read as +13,700%.
    """
    years = official_years(session)
    for y in (from_year, to_year):
        if y not in years:
            raise HTTPException(422, f"No official data for {y}; available years: {years}")
    if head is not None and head not in TRACKED_HEADS:
        raise HTTPException(422, f"Unknown head {head!r}; expected one of {list(TRACKED_HEADS)}")
    rows = surge_table(_summary_frame(session), from_year, to_year, head, min_value, 500)
    return [r for r in rows if (r.get("from_value") or 0) >= min_base][:limit]


@router.get("/trends/news-vs-official")
def news_vs_official_route(session: Session = Depends(get_session)) -> dict[str, Any]:
    """Category shares in our news sample next to the latest official year."""
    year = latest_official_year(session)
    news = dict(session.execute(
        select(m.Incident.crime_category, func.count()).where(IS_CRIME, m.Incident.crime_category.is_not(None)).group_by(m.Incident.crime_category)
    ).all())
    where, provisional, basis_note = official_filter(session)
    official = dict(session.execute(
        select(m.OfficialStat.crime_category, func.sum(m.OfficialStat.cases))
        .where(m.OfficialStat.year == year, *where)
        .group_by(m.OfficialStat.crime_category)
    ).all())
    rows, unclassified = news_vs_official({k: int(v) for k, v in news.items()}, {k: int(v) for k, v in official.items()})
    note = (
        f"News counts come from {sum(news.values())} recent articles ({unclassified} unclassified and left out of the shares); "
        f"official counts are NCRB cases for {year}. The two differ in period and coverage, so compare shares, not totals. "
        f"{basis_note}"
    )
    return {"official_year": year, "rows": rows, "note": note, "provisional": provisional}
