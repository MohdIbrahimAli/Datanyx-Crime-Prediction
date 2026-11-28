"""Incident routes."""
from __future__ import annotations

from datetime import date, timedelta

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend.api.common import IS_CRIME, check_districts, check_reliability, csv_list
from backend.database import models as m
from backend.database.connection import get_session
from backend.database.schemas import IncidentDetail, IncidentList, IncidentSummary, SourceOut

router = APIRouter()


@router.get("/incidents", response_model=IncidentList)
def list_incidents(
    district: str | None = None,
    category: str | None = None,
    reliability: str | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
    geolocated: bool | None = None,
    q: str | None = None,
    limit: int = Query(500, ge=1, le=5000),
    session: Session = Depends(get_session),
) -> IncidentList:
    """News incidents, newest first. Comma lists are allowed for district, category and reliability."""
    where = [IS_CRIME]
    if districts := check_districts(csv_list(district)):
        where.append(m.Incident.district.in_(districts))
    if categories := csv_list(category):
        where.append(m.Incident.crime_category.in_(categories))
    if labels := check_reliability(csv_list(reliability)):
        where.append(m.Incident.reliability_label.in_(labels))
    if date_from:
        where.append(m.Incident.occurred_at >= date_from.isoformat())
    if date_to:
        where.append(m.Incident.occurred_at < (date_to + timedelta(days=1)).isoformat())
    if geolocated is not None:
        where.append(m.Incident.lat.is_not(None) if geolocated else m.Incident.lat.is_(None))
    if q and q.strip():
        where.append(m.Incident.title.ilike(f"%{q.strip()}%"))
    total = int(session.scalar(select(func.count()).select_from(m.Incident).where(*where)) or 0)
    rows = session.scalars(
        select(m.Incident).where(*where).order_by(m.Incident.occurred_at.desc(), m.Incident.id.desc()).limit(limit)
    )
    return IncidentList(total=total, items=[IncidentSummary.model_validate(r) for r in rows])


@router.get("/incidents/{incident_id}", response_model=IncidentDetail)
def get_incident(incident_id: int, session: Session = Depends(get_session)) -> IncidentDetail:
    """One incident with reasons, sources and related cluster members."""
    row = session.get(m.Incident, incident_id)
    if row is None:
        raise HTTPException(404, "Incident not found")
    members = list(session.scalars(select(m.Incident).where(IS_CRIME, m.Incident.cluster_id == row.cluster_id).order_by(m.Incident.id)))
    ids = [i.id for i in members] or [row.id]
    sources = session.scalars(select(m.IncidentSource).where(m.IncidentSource.incident_id.in_(ids)).order_by(m.IncidentSource.id))
    own_first = sorted(sources, key=lambda s: s.incident_id != row.id)
    detail = IncidentDetail.model_validate(row)
    return detail.model_copy(update={
        "sources": [SourceOut(publisher=s.publisher, url=s.url, published_at=s.published_at, region_scoped_feed=s.region_scoped_feed) for s in own_first],
        "related": [IncidentSummary.model_validate(i) for i in members if i.id != row.id],
    })
