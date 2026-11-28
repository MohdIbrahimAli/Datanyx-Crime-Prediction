"""Artifact (plot and map) routes."""
from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.database import models as m
from backend.database.connection import get_session
from backend.database.schemas import ArtifactOut

router = APIRouter()


@router.get("/artifacts", response_model=list[ArtifactOut])
def list_artifacts(
    stage: Literal["cleaning", "spatial", "model"] | None = None,
    session: Session = Depends(get_session),
) -> list[ArtifactOut]:
    """Plots and maps, optionally for one pipeline stage."""
    stmt = select(m.Artifact).order_by(m.Artifact.id)
    if stage:
        stmt = stmt.where(m.Artifact.stage == stage)
    return [ArtifactOut.model_validate(a) for a in session.scalars(stmt)]
