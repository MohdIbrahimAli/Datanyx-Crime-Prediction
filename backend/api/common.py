"""Shared helpers for the API routers."""
from __future__ import annotations

from typing import Any

from fastapi import HTTPException
from sqlalchemy import ColumnElement, and_, func, not_, select
from sqlalchemy.orm import Session

from backend.constants import (
    PARENT_DISTRICTS, PARENT_HEADS_2001_2013, PARENT_HEADS_2014, PROVISIONAL_DATASETS, RELIABILITY_LABELS,
    SUBTOTAL_CATEGORY, UNCLASSIFIED,
)
from backend.database import models as m


def csv_list(value: str | None) -> list[str]:
    """Split a comma-separated query value into trimmed non-empty items."""
    return [v.strip() for v in (value or "").split(",") if v.strip()]


def check_districts(values: list[str]) -> list[str]:
    """Raise 422 unless every value is one of the 10 parent districts."""
    bad = [v for v in values if v not in PARENT_DISTRICTS]
    if bad:
        raise HTTPException(422, f"Unknown district {bad}; expected one of {PARENT_DISTRICTS}")
    return values


def check_reliability(values: list[str]) -> list[str]:
    """Raise 422 unless every value is a reliability label."""
    bad = [v for v in values if v not in RELIABILITY_LABELS]
    if bad:
        raise HTTPException(422, f"Unknown reliability {bad}; expected one of {RELIABILITY_LABELS}")
    return values


def official_years(session: Session) -> list[int]:
    """Years present in the official unit summary, ascending."""
    return list(session.scalars(select(m.UnitSummary.year).distinct().order_by(m.UnitSummary.year)))


def latest_official_year(session: Session) -> int:
    """Latest official year."""
    return official_years(session)[-1]


def get_meta(session: Session, key: str) -> Any:
    """Read one JSON value from the meta table."""
    row = session.get(m.Meta, key)
    return row.value if row else None


def all_categories(session: Session) -> list[str]:
    """Official categories (without subtotal) plus the news-only Unclassified, sorted."""
    cats = set(session.scalars(select(m.OfficialStat.crime_category).distinct()))
    cats.discard(SUBTOTAL_CATEGORY)
    cats.add(UNCLASSIFIED)
    return sorted(cats)


# Incidents flagged is_crime = false stay in the database but never reach the map, counts or alerts.
IS_CRIME = m.Incident.is_crime.is_(True)

PROVISIONAL_NOTE = (
    "Provisional: only IPC / BNS / SLL rows are summed, parent heads whose sub-heads are also stored are dropped, "
    "and the CRIME_AGAINST_WOMEN and CYBER tables are left out because they repeat heads of other tables. "
    "2001–2014 sums reconcile to the published IPC totals. Cleaning will replace this with a counts_toward_total flag."
)
FLAGGED_NOTE = "Counts use only rows flagged counts_toward_total in the cleaned data, so nothing is counted twice."


def official_filter(session: Session) -> tuple[list[ColumnElement[bool]], bool, str]:
    """WHERE clauses for summing official_stats without double counting, plus (provisional, note)."""
    o = m.OfficialStat
    if get_meta(session, "official_basis") == "counts_toward_total":
        return [o.counts_toward_total.is_(True), o.crime_category != SUBTOTAL_CATEGORY], False, FLAGGED_NOTE
    where = [
        o.crime_category != SUBTOTAL_CATEGORY,
        o.dataset.in_(PROVISIONAL_DATASETS),
        not_(and_(o.year <= 2013, o.crime_head.in_(PARENT_HEADS_2001_2013))),
        not_(and_(o.year == 2014, o.crime_head.in_(PARENT_HEADS_2014))),
    ]
    return where, True, PROVISIONAL_NOTE


def count(session: Session, *where: Any) -> int:
    """Count incidents matching the given conditions."""
    return int(session.scalar(select(func.count()).select_from(m.Incident).where(IS_CRIME, *where)) or 0)
