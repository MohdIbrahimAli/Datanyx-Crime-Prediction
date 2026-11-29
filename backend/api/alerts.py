"""Alert routes."""
from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Depends, Query
from sqlalchemy import Select, case, func, select
from sqlalchemy.orm import Session

from backend.database import models as m
from backend.database.connection import get_session
from backend.database.schemas import AlertList, AlertOut

router = APIRouter()


def ordered_alerts(stmt: Select) -> Select:
    """Order by severity (high first), then period descending, then change_pct descending."""
    severity_rank = case((m.Alert.severity == "high", 0), else_=1)
    return stmt.order_by(severity_rank, m.Alert.year.desc(), m.Alert.period.desc(), m.Alert.change_pct.desc(), m.Alert.id)


@router.get("/alerts", response_model=AlertList)
def list_alerts(
    severity: Literal["high", "medium"] | None = None,
    kind: Literal["official_surge", "news_volume"] | None = None,
    scope_name: str | None = None,
    year: int | None = None,
    watched_only: bool = False,
    limit: int = Query(200, ge=1, le=2000),
    session: Session = Depends(get_session),
) -> AlertList:
    """Alerts, most severe and most recent first."""
    where = []
    if severity:
        where.append(m.Alert.severity == severity)
    if kind:
        where.append(m.Alert.kind == kind)
    if scope_name:
        where.append(m.Alert.scope_name == scope_name)
    if year is not None:
        where.append(m.Alert.year == year)
    if watched_only:
        watched = set(session.scalars(select(m.WatchZone.district)))
        where.append(m.Alert.district.in_(watched))
    total = int(session.scalar(select(func.count()).select_from(m.Alert).where(*where)) or 0)
    rows = session.scalars(ordered_alerts(select(m.Alert).where(*where)).limit(limit))
    return AlertList(total=total, items=[AlertOut.model_validate(r) for r in rows])
