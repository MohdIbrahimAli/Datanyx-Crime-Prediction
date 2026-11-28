"""Watch zone routes."""
from __future__ import annotations

from datetime import datetime, timezone

import h3
from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend.api.common import IS_CRIME, all_categories, check_districts
from backend.database import models as m
from backend.database.connection import get_session
from backend.database.schemas import WatchZoneIn, WatchZoneOut

router = APIRouter()


def _out(session: Session, zone: m.WatchZone) -> WatchZoneOut:
    """Build a WatchZoneOut with live alert and incident counts."""
    alerts = select(func.count()).select_from(m.Alert).where(m.Alert.district == zone.district, m.Alert.active.is_(True))
    incidents = select(func.count()).select_from(m.Incident).where(IS_CRIME, m.Incident.district == zone.district)
    if zone.h3_cell:
        incidents = incidents.where(m.Incident.h3_cell == zone.h3_cell)
    if zone.categories:
        incidents = incidents.where(m.Incident.crime_category.in_(zone.categories))
    return WatchZoneOut(
        id=zone.id, name=zone.name, district=zone.district, h3_cell=zone.h3_cell,
        categories=list(zone.categories or []), created_at=zone.created_at,
        alert_count=int(session.scalar(alerts) or 0), incident_count=int(session.scalar(incidents) or 0),
    )


@router.get("/watch-zones", response_model=list[WatchZoneOut])
def list_zones(session: Session = Depends(get_session)) -> list[WatchZoneOut]:
    """All watch zones, oldest first."""
    return [_out(session, z) for z in session.scalars(select(m.WatchZone).order_by(m.WatchZone.id))]


@router.post("/watch-zones", response_model=WatchZoneOut, status_code=201)
def create_zone(body: WatchZoneIn, session: Session = Depends(get_session)) -> WatchZoneOut:
    """Create a watch zone for one of the 10 districts."""
    check_districts([body.district])
    if body.h3_cell is not None and not h3.is_valid_cell(body.h3_cell):
        raise HTTPException(422, f"Invalid H3 cell {body.h3_cell!r}")
    known = set(all_categories(session))
    bad = [c for c in body.categories if c not in known]
    if bad:
        raise HTTPException(422, f"Unknown categories {bad}")
    zone = m.WatchZone(
        name=body.name.strip(), district=body.district, h3_cell=body.h3_cell, categories=body.categories,
        created_at=datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    )
    session.add(zone)
    session.commit()
    return _out(session, zone)


@router.delete("/watch-zones/{zone_id}", status_code=204)
def delete_zone(zone_id: int, session: Session = Depends(get_session)) -> Response:
    """Delete a watch zone."""
    zone = session.get(m.WatchZone, zone_id)
    if zone is None:
        raise HTTPException(404, "Watch zone not found")
    session.delete(zone)
    session.commit()
    return Response(status_code=204)
