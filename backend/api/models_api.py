"""Model Lab routes: model comparison, per-model metrics, predictions, features, area performance."""
from __future__ import annotations

import re
from typing import Any, Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend.api.common import get_meta
from backend.constants import MODEL_NAMES
from backend.database import models as m
from backend.database.connection import get_session
from backend.database.schemas import ArtifactOut

router = APIRouter()

ModelName = Literal["random_forest", "xgboost"]


def _selected(session: Session) -> str:
    """Name of the selected model."""
    row = session.scalar(select(m.MlModel).where(m.MlModel.selected.is_(True)))
    return row.name if row else "random_forest"


def _n_cells(session: Session) -> int:
    """Number of district cells with model predictions."""
    return int(session.scalar(select(func.count(func.distinct(m.MlPrediction.h3_cell)))) or 0)


def _label(name: str) -> str:
    """Display name for a model key."""
    return MODEL_NAMES[name]


DEPLOY_MIN_AUC = 0.70  # below this, out-of-sample ranking is too weak to act on
DEPLOY_MIN_KAPPA = 0.20
CHANCE_MAX_AUC = 0.60
CHANCE_MAX_ABS_KAPPA = 0.10
BASELINE_TIE = 0.05  # macro-F1 gap under which we call a model level with a baseline


def _verdict(
    models: list[m.MlModel], eval_table: list[dict[str, Any]], partitions: list[dict[str, Any]], n_cells: int
) -> dict[str, Any]:
    """Plain-language verdict built only from stored metrics (ADR 0006); numbers are never hardcoded."""
    sel = next((x for x in models if x.selected), models[0])
    auc = sel.metrics.get("pooled_macro_auc")
    kappa = sel.metrics.get("pooled_kappa")
    deployable = bool(auc is not None and kappa is not None and auc >= DEPLOY_MIN_AUC and kappa >= DEPLOY_MIN_KAPPA)
    at_chance = auc is not None and kappa is not None and auc <= CHANCE_MAX_AUC and abs(kappa) <= CHANCE_MAX_ABS_KAPPA
    points: list[str] = []
    if auc is None or kappa is None:
        points.append("Out-of-sample AUC or kappa is not available in the model outputs")
    else:
        points.append(
            f"Out-of-sample macro AUC {auc:.2f} and Cohen \u03ba {round(kappa, 2) + 0.0:.2f}"
            + (": at chance level" if at_chance else "")
        )
    model_bt = next((r for r in eval_table if r["eval_set"] == "backtest" and r["model"] == sel.label), None)
    persist = next((r for r in eval_table if r["eval_set"] == "backtest" and r["model"] == "baseline: persistence"), None)
    if model_bt and persist and model_bt.get("macro_f1") is not None and persist.get("macro_f1") is not None:
        a, b = model_bt["macro_f1"], persist["macro_f1"]
        gap = "matches" if abs(a - b) < BASELINE_TIE else ("beats" if a > b else "falls below")
        points.append(f"Backtest macro-F1 {a:.2f} vs {b:.2f} for the persistence baseline: {gap} it")
    rows = sum(p.get("rows", 0) for p in partitions)
    if n_cells and rows:
        points.append(f"Cause: only {n_cells} districts \u00d7 ~{round(rows / n_cells)} yearly rows")
    points.append("Fix: incident-level news data (this app's live layer)")
    headline = "Rigorous pipeline, ready for validation" if deployable else "Rigorous pipeline, not yet predictive"
    return {"deployable": deployable, "headline": headline, "points": points}


@router.get("/models")
def list_models(session: Session = Depends(get_session)) -> dict[str, Any]:
    """Both models with parameters and metrics, the evaluation table, partitions and a verdict."""
    models = list(session.scalars(select(m.MlModel).order_by(m.MlModel.selected.desc(), m.MlModel.name)))
    eval_table = get_meta(session, "eval_table") or []
    partitions = get_meta(session, "partitions") or []
    return {
        "selected": _selected(session),
        "models": [
            {"name": x.name, "label": x.label, "selected": x.selected, "params": x.params, "metrics": x.metrics}
            for x in models
        ],
        "eval_table": eval_table,
        "partitions": partitions,
        "verdict": _verdict(models, eval_table, partitions, _n_cells(session)),
    }


@router.get("/models/predictions")
def predictions(
    model: ModelName | None = None,
    eval_set: Literal["backtest", "validation", "all"] = "all",
    session: Session = Depends(get_session),
) -> list[dict[str, Any]]:
    """Out-of-sample predictions per cell and year."""
    name = model or _selected(session)
    stmt = select(m.MlPrediction).where(m.MlPrediction.model == name)
    if eval_set != "all":
        stmt = stmt.where(m.MlPrediction.eval_set == eval_set)
    rows = session.scalars(stmt.order_by(m.MlPrediction.target_year, m.MlPrediction.cell_name))
    return [
        {
            "h3_cell": r.h3_cell, "cell_name": r.cell_name, "target_year": r.target_year, "eval_set": r.eval_set,
            "actual": r.actual, "predicted": r.predicted, "p_low": r.p_low, "p_medium": r.p_medium,
            "p_high": r.p_high, "risk_score": r.risk_score,
            "correct": (r.actual == r.predicted) if r.actual and r.predicted else None,
        }
        for r in rows
    ]


def _feature_label(name: str) -> str:
    """'feat_trend_lag1_minus_lag2' -> 'Trend lag1 minus lag2'."""
    text = re.sub(r"^feat_", "", name).replace("_", " ")
    return text[:1].upper() + text[1:]


@router.get("/models/features")
def features(
    top: int = Query(20, ge=1, le=100),
    sort: Literal["rf_impurity", "xgb_gain", "xgb_mean_abs_shap_high"] = "rf_impurity",
    session: Session = Depends(get_session),
) -> list[dict[str, Any]]:
    """Top features by importance."""
    col = getattr(m.MlFeature, sort)
    rows = session.scalars(select(m.MlFeature).order_by(col.desc().nulls_last(), m.MlFeature.feature).limit(top))
    return [
        {
            "feature": r.feature, "label": _feature_label(r.feature), "group": r.group,
            "rf_impurity": r.rf_impurity, "xgb_gain": r.xgb_gain, "xgb_mean_abs_shap_high": r.xgb_mean_abs_shap_high,
            "rf_impurity_rank": r.rf_impurity_rank, "xgb_gain_rank": r.xgb_gain_rank,
            "xgb_mean_abs_shap_high_rank": r.xgb_mean_abs_shap_high_rank,
        }
        for r in rows
    ]


@router.get("/models/area-performance")
def area_performance(model: ModelName | None = None, session: Session = Depends(get_session)) -> list[dict[str, Any]]:
    """Per-district-cell performance and false-alert statistics."""
    name = model or _selected(session)
    rows = session.scalars(select(m.MlAreaPerf).where(m.MlAreaPerf.model == name).order_by(m.MlAreaPerf.cell_name))
    return [
        {
            "cell_name": r.cell_name, "h3_cell": r.h3_cell, "lat": r.lat, "lon": r.lon,
            "n_predictions": r.n_predictions, "accuracy": r.accuracy, "macro_f1": r.macro_f1,
            "high_recall": r.high_recall, "high_precision": r.high_precision,
            "false_alerts_per_100": r.false_alerts_per_100, "missed_high": r.missed_high,
        }
        for r in rows
    ]


def _plots_for(name: str, rows: list[m.Artifact]) -> list[m.Artifact]:
    """Model plots shared by both models plus those specific to this one."""
    other = "xgb" if name == "random_forest" else "rf"
    pattern = re.compile(rf"(^|_){other}(_|$)")
    return [a for a in rows if not pattern.search(a.path.rsplit("/", 1)[-1].rsplit(".", 1)[0])]


@router.get("/models/{name}")
def model_detail(name: str, session: Session = Depends(get_session)) -> dict[str, Any]:
    """Class metrics, AUC, calibration, per-year performance and plots for one model."""
    if name not in MODEL_NAMES:
        raise HTTPException(404, f"Unknown model {name!r}")
    label = _label(name)

    def own(key: str) -> list[dict[str, Any]]:
        return [{k: v for k, v in r.items() if k != "model"} for r in get_meta(session, key) or [] if r.get("model") == label]

    artifacts = list(session.scalars(select(m.Artifact).where(m.Artifact.stage == "model").order_by(m.Artifact.id)))
    return {
        "model": name,
        "class_metrics": own("class_metrics"),
        "auc": own("auc"),
        "calibration": own("calibration"),
        "period_performance": own("period_performance"),
        "plots": [ArtifactOut.model_validate(a).model_dump() for a in _plots_for(name, artifacts)],
    }
