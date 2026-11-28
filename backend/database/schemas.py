"""Pydantic v2 response and request schemas for the API (see docs/api-contract.md)."""
from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class ORM(BaseModel):
    """Base for models built from ORM rows."""

    model_config = ConfigDict(from_attributes=True)


class IncidentSummary(ORM):
    """Incident row as listed on the map and in tables."""

    id: int
    title: str
    publisher: str | None = None
    url: str | None = None
    crime_category: str | None = None
    place_name: str | None = None
    district: str | None = None
    lat: float | None = None
    lon: float | None = None
    h3_cell: str | None = None
    occurred_at: str | None = None
    reliability_score: int | None = None
    reliability_label: Literal["confirmed", "likely", "unverified"] | None = None
    cluster_id: int | None = None
    source_count: int = 1
    locality: str | None = None
    police_unit: str | None = None
    geo_precision: str | None = None
    incident_date: str | None = None
    date_precision: str | None = None
    summary_1line: str | None = None
    cluster_size: int | None = None
    is_crime: bool = True
    extraction_method: str | None = None


class SourceOut(BaseModel):
    """One article backing an incident."""

    publisher: str | None = None
    url: str | None = None
    published_at: str | None = None
    region_scoped_feed: bool = False


class IncidentDetail(IncidentSummary):
    """Incident with reasons, sources and related cluster members."""

    summary: str | None = None
    crime_detail: str | None = None
    evidence_quote: str | None = None
    reliability_reasons: list[str] = Field(default_factory=list)
    sources: list[SourceOut] = Field(default_factory=list)
    related: list[IncidentSummary] = Field(default_factory=list)


class IncidentList(BaseModel):
    """Paged incident list."""

    total: int
    items: list[IncidentSummary]


class AlertOut(ORM):
    """Surge or news-volume alert."""

    id: int
    kind: Literal["official_surge", "news_volume"]
    severity: Literal["high", "medium"]
    scope: Literal["police_unit", "district"]
    scope_name: str
    district: str | None = None
    lat: float | None = None
    lon: float | None = None
    crime_key: str
    crime_label: str
    period: str
    baseline: float | None = None
    value: float | None = None
    change_pct: float | None = None
    zscore: float | None = None
    first_flagged: int | None = None
    message: str


class AlertList(BaseModel):
    """Alert list with total before the limit."""

    total: int
    items: list[AlertOut]


class WatchZoneIn(BaseModel):
    """Body for creating a watch zone."""

    name: str = Field(min_length=1, max_length=120)
    district: str
    h3_cell: str | None = None
    categories: list[str] = Field(default_factory=list)


class WatchZoneOut(BaseModel):
    """Watch zone with live counts."""

    id: int
    name: str
    district: str
    h3_cell: str | None = None
    categories: list[str] = Field(default_factory=list)
    created_at: str
    alert_count: int = 0
    incident_count: int = 0


class ArtifactOut(ORM):
    """A plot or map served from /static."""

    id: int
    stage: Literal["cleaning", "spatial", "model"]
    kind: Literal["plot", "map"]
    title: str
    caption: str
    url: str


class DocItem(BaseModel):
    """Entry in the docs list."""

    slug: str
    title: str
    kind: Literal["adr", "report", "plan"]


class DocDetail(DocItem):
    """A document with its markdown."""

    markdown: str


class Health(BaseModel):
    """Health check payload."""

    status: Literal["ok"] = "ok"
    built_at: str | None = None
    last_ingested_at: str | None = None
    new_today: int = 0
    official_basis: str | None = None  # "counts_toward_total" or "provisional": which double-count rule is live
    counts: dict[str, int]


class OfficialReferenceOut(ORM):
    """A cited official figure with its source."""

    metric: str
    area: str | None = None
    period_from: str | None = None
    period_to: str | None = None
    value_from: float | None = None
    value_to: float | None = None
    change_pct: float | None = None
    source_name: str | None = None
    source_url: str | None = None
    note: str | None = None


class HexCollection(BaseModel):
    """GeoJSON feature collection (hexes or districts)."""

    type: Literal["FeatureCollection"] = "FeatureCollection"
    features: list[dict[str, Any]]
