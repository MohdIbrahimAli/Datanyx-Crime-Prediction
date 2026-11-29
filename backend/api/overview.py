"""Health, filters and overview routes."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend.analytics.trends import pct_change
from backend.api.alerts import ordered_alerts
from backend.api.common import IS_CRIME, all_categories, get_meta, official_years
from backend.constants import PARENT_DISTRICTS, RELIABILITY_LABELS, STATE_TOTAL_UNIT, TRACKED_HEADS
from backend.database import models as m
from backend.database.connection import get_session
from backend.database.schemas import AlertOut, Health, IncidentSummary

router = APIRouter()

# Quotes from problem statement 1702, shown as reported (not our data).
PROBLEM_HOOK = [
    {"label": "Organised crime cases", "value": "25 → 451", "note": "over three years"},
    {"label": "Narcotics cases, Telangana", "value": "+46.10%", "note": ""},
    {"label": "Narcotics, Cyberabad", "value": "+90.98%", "note": ""},
    {"label": "Narcotics, Warangal", "value": "+142.31%", "note": ""},
]

# label, scope, unit, head, from_year, to_year (None = latest year with data)
SURGE_SPECS: list[tuple[str, str, str, str, int, int | None]] = [
    ("NDPS drug cases, Telangana", "state", STATE_TOTAL_UNIT, "ndps_drug_cases", 2018, None),
    ("Cyber crimes, Telangana", "state", STATE_TOTAL_UNIT, "cyber_crimes_total", 2018, None),
    ("NDPS cases, Cyberabad", "police_unit", "Cyberabad Commissionerate", "ndps_drug_cases", 2022, None),
    ("NDPS cases, Warangal", "police_unit", "Warangal Commissionerate", "ndps_drug_cases", 2022, None),
]


IST = timezone(timedelta(hours=5, minutes=30))


def _parse_ts(value: str) -> datetime:
    """Parse an ISO timestamp stored with a trailing Z."""
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def ingest_freshness(session: Session) -> tuple[str | None, int]:
    """(latest fetched_at over news sources, incidents first fetched today in Asia/Kolkata)."""
    rows = session.execute(
        select(m.IncidentSource.incident_id, func.min(m.IncidentSource.fetched_at), func.max(m.IncidentSource.fetched_at))
        .join(m.Incident, m.Incident.id == m.IncidentSource.incident_id)
        .where(IS_CRIME, m.IncidentSource.fetched_at.is_not(None))
        .group_by(m.IncidentSource.incident_id)
    ).all()
    if not rows:
        return None, 0
    today = datetime.now(IST).date()
    new_today = sum(1 for _, first, _ in rows if _parse_ts(first).astimezone(IST).date() == today)
    return max(last for _, _, last in rows), new_today


@router.get("/health", response_model=Health)
def health(session: Session = Depends(get_session)) -> Health:
    """Liveness plus table row counts."""
    last_fetch, new_today = ingest_freshness(session)
    return Health(
        built_at=get_meta(session, "built_at"), last_ingested_at=last_fetch, new_today=new_today,
        official_basis=get_meta(session, "official_basis"),
        counts=m.table_counts(session),
    )


@router.get("/filters")
def filters(session: Session = Depends(get_session)) -> dict[str, Any]:
    """Option lists for the UI filters."""
    units = list(session.scalars(select(m.UnitSummary.police_unit).distinct().order_by(m.UnitSummary.police_unit)))
    units = [STATE_TOTAL_UNIT] + [u for u in units if u != STATE_TOTAL_UNIT]
    lo, hi = session.execute(select(func.min(m.Incident.occurred_at), func.max(m.Incident.occurred_at)).where(IS_CRIME)).one()
    news_cats = sorted(set(session.scalars(select(m.Incident.crime_category).where(IS_CRIME).distinct())) - {None})
    return {
        "districts": PARENT_DISTRICTS,
        "police_units": units,
        "categories": all_categories(session),
        "news_categories": news_cats,
        "reliability_labels": RELIABILITY_LABELS,
        "official_years": official_years(session),
        "news_date_range": {"min": lo, "max": hi},
        "tracked_heads": [{"key": k, "label": v} for k, v in TRACKED_HEADS.items()],
    }


def _surges(session: Session) -> list[dict[str, Any]]:
    """Headline surges computed from the unit summary (state-total row for statewide figures)."""
    out = []
    for label, scope, unit, head, from_year, to_year in SURGE_SPECS:
        col = getattr(m.UnitSummary, head)
        rows = session.execute(
            select(m.UnitSummary.year, col)
            .where(m.UnitSummary.police_unit == unit, col.is_not(None))
            .order_by(m.UnitSummary.year)
        ).all()
        values = {y: v for y, v in rows}
        if not values:
            continue
        end = to_year or max(values)
        if from_year not in values or end not in values:
            continue
        out.append({
            "label": label, "scope": scope, "from_year": from_year, "from_value": values[from_year],
            "to_year": end, "to_value": values[end], "change_pct": pct_change(values[from_year], values[end]),
        })
    return out


def _scalar(session: Session, stmt: Any) -> int:
    """Run a count-style statement and return an int."""
    return int(session.scalar(stmt) or 0)


@router.get("/overview")
def overview(session: Session = Depends(get_session)) -> dict[str, Any]:
    """Headline numbers, reported hooks, computed surges, latest alerts and incidents."""
    labels = dict(session.execute(
        select(m.Incident.reliability_label, func.count()).where(IS_CRIME).group_by(m.Incident.reliability_label)
    ).all())
    years = official_years(session)
    active = session.execute(
        select(m.Alert.severity, func.count()).where(m.Alert.active.is_(True)).group_by(m.Alert.severity)
    ).all()
    n_incidents = select(func.count()).select_from(m.Incident).where(IS_CRIME)
    kpis = {
        "news_incidents": _scalar(session, n_incidents),
        "geolocated": _scalar(session, n_incidents.where(m.Incident.lat.is_not(None))),
        "confirmed": labels.get("confirmed", 0),
        "likely": labels.get("likely", 0),
        "unverified": labels.get("unverified", 0),
        "clusters": _scalar(session, select(func.count(func.distinct(m.Incident.cluster_id))).where(IS_CRIME)),
        "multi_source_clusters": _scalar(
            session, select(func.count(func.distinct(m.Incident.cluster_id))).where(IS_CRIME, m.Incident.source_count > 1)
        ),
        "active_alerts": sum(c for _, c in active),
        "high_alerts": sum(c for s, c in active if s == "high"),
        "districts_covered": _scalar(session, select(func.count(func.distinct(m.Incident.district))).where(IS_CRIME)),
        "official_records": _scalar(session, select(func.count()).select_from(m.OfficialStat)),
        "official_year_span": f"{years[0]}–{years[-1]}",
        "publishers": _scalar(session, select(func.count(func.distinct(m.Incident.publisher))).where(IS_CRIME)),
    }
    alerts = ordered_alerts(select(m.Alert).where(m.Alert.active.is_(True))).limit(5)
    incidents = select(m.Incident).where(IS_CRIME).order_by(m.Incident.occurred_at.desc(), m.Incident.id.desc()).limit(6)
    return {
        "updated_at": get_meta(session, "built_at"),
        "kpis": kpis,
        "problem_hook": PROBLEM_HOOK,
        "surges": _surges(session),
        "latest_alerts": [AlertOut.model_validate(a).model_dump() for a in session.scalars(alerts)],
        "latest_incidents": [IncidentSummary.model_validate(i).model_dump() for i in session.scalars(incidents)],
    }
