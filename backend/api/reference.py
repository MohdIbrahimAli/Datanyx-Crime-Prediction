"""Cited official figures (problem sheet / Telangana Police review), served apart from computed numbers."""
from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.database import models as m
from backend.database.connection import get_session
from backend.database.schemas import OfficialReferenceOut

router = APIRouter()


@router.get("/official-reference", response_model=list[OfficialReferenceOut])
def official_reference(session: Session = Depends(get_session)) -> list[OfficialReferenceOut]:
    """Rows of data/reference/official_reference.csv, or an empty list when the file is missing."""
    rows = session.scalars(select(m.OfficialReference).order_by(m.OfficialReference.id))
    return [OfficialReferenceOut.model_validate(r) for r in rows]
