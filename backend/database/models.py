"""SQLAlchemy 2 typed declarative models for every table in the app database."""
from __future__ import annotations

from typing import Any

from sqlalchemy import JSON, Boolean, Float, ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    """Declarative base."""


class Meta(Base):
    """Key/value JSON store (built_at, evaluation tables, model config)."""

    __tablename__ = "meta"
    key: Mapped[str] = mapped_column(String(64), primary_key=True)
    value: Mapped[Any] = mapped_column(JSON, nullable=True)


class Incident(Base):
    """A news incident (one article) with geo, reliability and cluster fields."""

    __tablename__ = "incidents"
    id: Mapped[int] = mapped_column(primary_key=True)
    source: Mapped[str] = mapped_column(String(16), default="news")
    title: Mapped[str] = mapped_column(Text)
    summary: Mapped[str | None] = mapped_column(Text)
    url: Mapped[str | None] = mapped_column(Text)
    publisher: Mapped[str | None] = mapped_column(String(80))
    crime_category: Mapped[str | None] = mapped_column(String(64), index=True)
    crime_detail: Mapped[str | None] = mapped_column(Text)
    crime_keywords: Mapped[str | None] = mapped_column(Text)
    place_name: Mapped[str | None] = mapped_column(String(80))
    district: Mapped[str | None] = mapped_column(String(40), index=True)
    lat: Mapped[float | None] = mapped_column(Float)
    lon: Mapped[float | None] = mapped_column(Float)
    h3_cell: Mapped[str | None] = mapped_column(String(16), index=True)
    geo_precision: Mapped[str | None] = mapped_column(String(40))
    geo_status: Mapped[str | None] = mapped_column(String(16))
    region_scoped_feed: Mapped[bool] = mapped_column(Boolean, default=False)
    occurred_at: Mapped[str | None] = mapped_column(String(24), index=True)
    reliability_score: Mapped[int | None] = mapped_column(Integer)
    reliability_label: Mapped[str | None] = mapped_column(String(16), index=True)
    reliability_reasons: Mapped[list[Any]] = mapped_column(JSON, default=list)
    cluster_id: Mapped[int | None] = mapped_column(Integer, index=True)
    source_count: Mapped[int] = mapped_column(Integer, default=1)
    locality: Mapped[str | None] = mapped_column(String(120))
    police_unit: Mapped[str | None] = mapped_column(String(80))
    incident_date: Mapped[str | None] = mapped_column(String(24))
    date_precision: Mapped[str | None] = mapped_column(String(16))
    summary_1line: Mapped[str | None] = mapped_column(Text)
    cluster_size: Mapped[int | None] = mapped_column(Integer)
    is_crime: Mapped[bool] = mapped_column(Boolean, default=True, server_default="1", index=True)
    extraction_method: Mapped[str | None] = mapped_column(String(16))
    evidence_quote: Mapped[str | None] = mapped_column(Text)


class IncidentSource(Base):
    """A raw article backing an incident."""

    __tablename__ = "incident_sources"
    id: Mapped[int] = mapped_column(primary_key=True)
    incident_id: Mapped[int] = mapped_column(ForeignKey("incidents.id"), index=True)
    publisher: Mapped[str | None] = mapped_column(String(80))
    url: Mapped[str | None] = mapped_column(Text)
    published_at: Mapped[str | None] = mapped_column(String(24))
    fetched_at: Mapped[str | None] = mapped_column(String(24))
    region_scoped_feed: Mapped[bool] = mapped_column(Boolean, default=False)


class OfficialStat(Base):
    """One NCRB row: unit x year x crime head."""

    __tablename__ = "official_stats"
    id: Mapped[int] = mapped_column(primary_key=True)
    year: Mapped[int] = mapped_column(Integer)
    district: Mapped[str] = mapped_column(String(60))
    parent_district: Mapped[str | None] = mapped_column(String(40))
    police_unit: Mapped[str] = mapped_column(String(80))
    unit_type: Mapped[str] = mapped_column(String(40))
    crime_category: Mapped[str] = mapped_column(String(64))
    crime_head: Mapped[str] = mapped_column(String(120))
    dataset: Mapped[str | None] = mapped_column(String(32))
    is_violent: Mapped[bool | None] = mapped_column(Boolean)
    cases: Mapped[int] = mapped_column(Integer)
    counts_toward_total: Mapped[bool | None] = mapped_column(Boolean)

    __table_args__ = (
        Index("ix_official_year_cat", "year", "crime_category"),
        Index("ix_official_parent", "parent_district"),
    )


class UnitSummary(Base):
    """Per police unit x year summary of key heads with year-on-year changes."""

    __tablename__ = "unit_summary"
    id: Mapped[int] = mapped_column(primary_key=True)
    year: Mapped[int] = mapped_column(Integer, index=True)
    police_unit: Mapped[str] = mapped_column(String(80), index=True)
    district: Mapped[str] = mapped_column(String(60))
    unit_type: Mapped[str] = mapped_column(String(40))
    admin_period: Mapped[str] = mapped_column(String(80))
    parent_district: Mapped[str | None] = mapped_column(String(40), index=True)
    lat: Mapped[float | None] = mapped_column(Float)
    lon: Mapped[float | None] = mapped_column(Float)
    murder: Mapped[int | None] = mapped_column(Integer)
    attempt_to_murder: Mapped[int | None] = mapped_column(Integer)
    rape: Mapped[int | None] = mapped_column(Integer)
    robbery: Mapped[int | None] = mapped_column(Integer)
    dacoity: Mapped[int | None] = mapped_column(Integer)
    burglary: Mapped[int | None] = mapped_column(Integer)
    kidnapping_for_ransom: Mapped[int | None] = mapped_column(Integer)
    dowry_deaths: Mapped[int | None] = mapped_column(Integer)
    cruelty_by_husband_relatives: Mapped[int | None] = mapped_column(Integer)
    stalking: Mapped[int | None] = mapped_column(Integer)
    fake_news_rumours: Mapped[int | None] = mapped_column(Integer)
    organised_crime_bns: Mapped[int | None] = mapped_column(Integer)
    ndps_drug_cases: Mapped[int | None] = mapped_column(Integer)
    liquor_excise_prohibition: Mapped[int | None] = mapped_column(Integer)
    arms_act: Mapped[int | None] = mapped_column(Integer)
    pocso: Mapped[int | None] = mapped_column(Integer)
    gambling: Mapped[int | None] = mapped_column(Integer)
    cyber_crimes_total: Mapped[int | None] = mapped_column(Integer)
    crimes_against_women_total: Mapped[int | None] = mapped_column(Integer)
    total_cognizable_ipc_crimes: Mapped[int | None] = mapped_column(Integer)
    murder_yoy_pct: Mapped[float | None] = mapped_column(Float)
    rape_yoy_pct: Mapped[float | None] = mapped_column(Float)
    ndps_drug_cases_yoy_pct: Mapped[float | None] = mapped_column(Float)
    cyber_crimes_total_yoy_pct: Mapped[float | None] = mapped_column(Float)
    crimes_against_women_total_yoy_pct: Mapped[float | None] = mapped_column(Float)
    prev_year_compared: Mapped[int | None] = mapped_column(Integer)


class H3Cell(Base):
    """Spatial aggregate of one H3 cell for a source at a resolution."""

    __tablename__ = "h3_cells"
    id: Mapped[int] = mapped_column(primary_key=True)
    source: Mapped[str] = mapped_column(String(16))
    resolution: Mapped[int] = mapped_column(Integer)
    h3_cell: Mapped[str] = mapped_column(String(16), index=True)
    name: Mapped[str | None] = mapped_column(String(120))
    lat: Mapped[float | None] = mapped_column(Float)
    lon: Mapped[float | None] = mapped_column(Float)
    total: Mapped[int] = mapped_column(Integer)
    categories: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)


class CellYear(Base):
    """Yearly official crime count for one H3 r5 cell."""

    __tablename__ = "cell_year"
    id: Mapped[int] = mapped_column(primary_key=True)
    h3_cell: Mapped[str] = mapped_column(String(16), index=True)
    name: Mapped[str | None] = mapped_column(String(80))
    year: Mapped[int] = mapped_column(Integer, index=True)
    count_total: Mapped[int] = mapped_column(Integer)
    categories: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)


class Alert(Base):
    """A surge alert from official data or a news-volume rule."""

    __tablename__ = "alerts"
    id: Mapped[int] = mapped_column(primary_key=True)
    kind: Mapped[str] = mapped_column(String(20), index=True)
    severity: Mapped[str] = mapped_column(String(10), index=True)
    scope: Mapped[str] = mapped_column(String(20))
    scope_name: Mapped[str] = mapped_column(String(80), index=True)
    district: Mapped[str | None] = mapped_column(String(40), index=True)
    lat: Mapped[float | None] = mapped_column(Float)
    lon: Mapped[float | None] = mapped_column(Float)
    crime_key: Mapped[str] = mapped_column(String(60))
    crime_label: Mapped[str] = mapped_column(String(80))
    period: Mapped[str] = mapped_column(String(32))
    year: Mapped[int] = mapped_column(Integer, index=True)
    baseline: Mapped[float | None] = mapped_column(Float)
    value: Mapped[float | None] = mapped_column(Float)
    change_pct: Mapped[float | None] = mapped_column(Float)
    zscore: Mapped[float | None] = mapped_column(Float)
    first_flagged: Mapped[int | None] = mapped_column(Integer)
    active: Mapped[bool] = mapped_column(Boolean, default=False)
    message: Mapped[str] = mapped_column(Text)
    source: Mapped[str] = mapped_column(String(20))


class WatchZone(Base):
    """A user-defined watch zone."""

    __tablename__ = "watch_zones"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(120))
    district: Mapped[str] = mapped_column(String(40))
    h3_cell: Mapped[str | None] = mapped_column(String(16))
    categories: Mapped[list[Any]] = mapped_column(JSON, default=list)
    created_at: Mapped[str] = mapped_column(String(24))


class OfficialReference(Base):
    """A cited official figure (problem sheet / police review), kept apart from computed numbers."""

    __tablename__ = "official_reference"
    id: Mapped[int] = mapped_column(primary_key=True)
    metric: Mapped[str] = mapped_column(String(160))
    area: Mapped[str | None] = mapped_column(String(80))
    period_from: Mapped[str | None] = mapped_column(String(24))
    period_to: Mapped[str | None] = mapped_column(String(24))
    value_from: Mapped[float | None] = mapped_column(Float)
    value_to: Mapped[float | None] = mapped_column(Float)
    change_pct: Mapped[float | None] = mapped_column(Float)
    source_name: Mapped[str | None] = mapped_column(String(160))
    source_url: Mapped[str | None] = mapped_column(Text)
    note: Mapped[str | None] = mapped_column(Text)


class MlModel(Base):
    """A trained model with its hyper-parameters and comparison metrics."""

    __tablename__ = "ml_models"
    name: Mapped[str] = mapped_column(String(40), primary_key=True)
    label: Mapped[str] = mapped_column(String(40))
    selected: Mapped[bool] = mapped_column(Boolean, default=False)
    params: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    metrics: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)


class MlPrediction(Base):
    """An out-of-sample prediction for one cell-year."""

    __tablename__ = "ml_predictions"
    id: Mapped[int] = mapped_column(primary_key=True)
    model: Mapped[str] = mapped_column(String(40), index=True)
    h3_cell: Mapped[str] = mapped_column(String(16))
    cell_name: Mapped[str] = mapped_column(String(80))
    target_year: Mapped[int] = mapped_column(Integer)
    eval_set: Mapped[str] = mapped_column(String(16), index=True)
    actual: Mapped[str | None] = mapped_column(String(10))
    predicted: Mapped[str | None] = mapped_column(String(10))
    p_low: Mapped[float | None] = mapped_column(Float)
    p_medium: Mapped[float | None] = mapped_column(Float)
    p_high: Mapped[float | None] = mapped_column(Float)
    risk_score: Mapped[float | None] = mapped_column(Float)
    target_count: Mapped[float | None] = mapped_column(Float)


class MlFeature(Base):
    """Feature importances for both models."""

    __tablename__ = "ml_features"
    id: Mapped[int] = mapped_column(primary_key=True)
    feature: Mapped[str] = mapped_column(String(100))
    group: Mapped[str] = mapped_column(String(40))
    rf_impurity: Mapped[float | None] = mapped_column(Float)
    rf_permutation_logloss: Mapped[float | None] = mapped_column(Float)
    rf_permutation_high_ap: Mapped[float | None] = mapped_column(Float)
    xgb_gain: Mapped[float | None] = mapped_column(Float)
    xgb_weight: Mapped[float | None] = mapped_column(Float)
    xgb_cover: Mapped[float | None] = mapped_column(Float)
    xgb_permutation_logloss: Mapped[float | None] = mapped_column(Float)
    xgb_permutation_high_ap: Mapped[float | None] = mapped_column(Float)
    xgb_mean_abs_shap_high: Mapped[float | None] = mapped_column(Float)
    rf_impurity_rank: Mapped[int | None] = mapped_column(Integer)
    xgb_gain_rank: Mapped[int | None] = mapped_column(Integer)
    xgb_mean_abs_shap_high_rank: Mapped[int | None] = mapped_column(Integer)


class MlAreaPerf(Base):
    """Per-area model performance and false-alert statistics."""

    __tablename__ = "ml_area_perf"
    id: Mapped[int] = mapped_column(primary_key=True)
    model: Mapped[str] = mapped_column(String(40), index=True)
    cell_name: Mapped[str] = mapped_column(String(80))
    h3_cell: Mapped[str] = mapped_column(String(16))
    lat: Mapped[float | None] = mapped_column(Float)
    lon: Mapped[float | None] = mapped_column(Float)
    n_predictions: Mapped[int | None] = mapped_column(Integer)
    accuracy: Mapped[float | None] = mapped_column(Float)
    macro_f1: Mapped[float | None] = mapped_column(Float)
    high_recall: Mapped[float | None] = mapped_column(Float)
    high_precision: Mapped[float | None] = mapped_column(Float)
    false_alerts_per_100: Mapped[float | None] = mapped_column(Float)
    missed_high: Mapped[int | None] = mapped_column(Integer)
    actual_high: Mapped[int | None] = mapped_column(Integer)
    predicted_high: Mapped[int | None] = mapped_column(Integer)
    false_high_alerts: Mapped[int | None] = mapped_column(Integer)


class Artifact(Base):
    """A plot, map or report file served from one of the output folders."""

    __tablename__ = "artifacts"
    id: Mapped[int] = mapped_column(primary_key=True)
    stage: Mapped[str] = mapped_column(String(16), index=True)
    kind: Mapped[str] = mapped_column(String(8))
    path: Mapped[str] = mapped_column(Text)
    title: Mapped[str] = mapped_column(String(160))
    caption: Mapped[str] = mapped_column(Text)
    url: Mapped[str] = mapped_column(Text)


def table_counts(session: Any) -> dict[str, int]:
    """Row count of every table, keyed by table name."""
    from sqlalchemy import func, select

    return {
        name: int(session.scalar(select(func.count()).select_from(table)) or 0)
        for name, table in Base.metadata.tables.items()
    }
