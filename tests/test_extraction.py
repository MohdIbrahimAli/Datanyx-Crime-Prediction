"""Offline tests for scripts/validate_extraction.py (schema + verbatim-evidence validator)."""
from __future__ import annotations

import copy
import importlib.util
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("validate_extraction", ROOT / "scripts" / "validate_extraction.py")
ve = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(ve)

ARTICLES = {
    "a1": {
        "article_id": "a1",
        "title": "Nirmal farmer held for cultivating ganja under the guise of cotton crop",
        "summary": "Police on Tuesday seized 40 ganja plants, allegedly grown by the farmer.",
        "full_text": "",
        "published_at": "2026-11-26T10:00:00Z",
    },
    "a2": {
        "article_id": "a2",
        "title": "Cement truck runs over two cousins on motorcycle in Chevella",
        "summary": "",
        "full_text": "",
        "published_at": "2026-11-26T10:00:00Z",
    },
}

GOOD = {
    "article_id": "a1",
    "is_crime_incident": True,
    "not_crime_reason": None,
    "in_telangana": True,
    "crime_category": "Narcotics & excise",
    "crime_subtype": "ganja cultivation",
    "summary_1line": "Farmer held for growing ganja among cotton crops in Nirmal.",
    "locality": "Nirmal",
    "district_or_city": "Nirmal",
    "police_unit_guess": None,
    "incident_date": "2026-11-24",
    "date_precision": "relative",
    "official_action": "arrested",
    "rumour_markers": ["allegedly"],
    "confidence": 0.9,
    "evidence": {
        "crime": "Nirmal farmer held for cultivating ganja",
        "location": "Nirmal farmer held",
        "date": "Police on Tuesday seized",
    },
}

NOT_CRIME = {
    "article_id": "a2",
    "is_crime_incident": False,
    "not_crime_reason": "Road accident; no criminal case mentioned.",
    "in_telangana": True,
    "crime_category": None,
    "crime_subtype": None,
    "summary_1line": None,
    "locality": "Chevella",
    "district_or_city": None,
    "police_unit_guess": None,
    "incident_date": None,
    "date_precision": "unknown",
    "official_action": "none",
    "rumour_markers": [],
    "confidence": 0.8,
    "evidence": {"crime": None, "location": "motorcycle in Chevella", "date": None},
}


def reasons(rec):
    return ve.validate_record(rec, ARTICLES)


def test_good_record_accepted():
    assert reasons(GOOD) == []


def test_not_crime_record_accepted():
    assert reasons(NOT_CRIME) == []


def test_invented_evidence_rejected():
    rec = copy.deepcopy(GOOD)
    rec["evidence"]["crime"] = "Nirmal farmer arrested with 2 kg of ganja"
    assert any("not verbatim" in r for r in reasons(rec))


def test_bad_category_rejected():
    rec = copy.deepcopy(GOOD)
    rec["crime_category"] = "Drugs"
    assert any("crime_category not allowed" in r for r in reasons(rec))


def test_locality_must_be_in_location_evidence():
    rec = copy.deepcopy(GOOD)
    rec["locality"] = "Bhainsa"
    assert any("does not contain locality" in r for r in reasons(rec))


def test_invented_rumour_marker_rejected():
    rec = copy.deepcopy(GOOD)
    rec["rumour_markers"] = ["viral"]
    assert any("rumour marker" in r for r in reasons(rec))


def test_unknown_article_rejected():
    rec = copy.deepcopy(GOOD)
    rec["article_id"] = "zzz"
    assert any("unknown article_id" in r for r in reasons(rec))


@pytest.mark.parametrize(
    "field,value,needle",
    [
        ("incident_date", "26-11-2026", "incident_date not YYYY-MM-DD"),
        ("date_precision", "week", "date_precision not allowed"),
        ("official_action", "detained", "official_action not allowed"),
        ("confidence", 1.5, "confidence outside"),
        ("not_crime_reason", "x", "must be null"),
    ],
)
def test_field_rules(field, value, needle):
    rec = copy.deepcopy(GOOD)
    rec[field] = value
    assert any(needle in r for r in reasons(rec))


def test_null_date_requires_unknown_precision():
    rec = copy.deepcopy(GOOD)
    rec["incident_date"] = None
    assert any("exactly when incident_date is null" in r for r in reasons(rec))


def test_crime_requires_category_and_evidence():
    rec = copy.deepcopy(GOOD)
    rec["crime_category"] = None
    rec["evidence"]["crime"] = None
    out = reasons(rec)
    assert any("crime_category required" in r for r in out)


def test_whitespace_and_quotes_normalised():
    articles = {"q": {"article_id": "q", "title": "Man ‘robbed’  at knifepoint", "summary": "", "full_text": ""}}
    rec = copy.deepcopy(NOT_CRIME)
    rec.update(article_id="q", locality=None, evidence={"crime": None, "location": None, "date": "Man 'robbed' at"})
    rec["date_precision"] = "unknown"
    # evidence.date is verbatim after normalisation; precision unknown with date evidence is allowed
    assert ve.validate_record(rec, articles) == []


def test_validate_file_flags_bad_json_and_duplicates(tmp_path):
    path = tmp_path / "batch.jsonl"
    path.write_text("\n".join([json.dumps(GOOD), json.dumps(GOOD), "{not json"]), encoding="utf-8")
    acc, rej = ve.validate_file(path, ARTICLES)
    assert len(acc) == 1
    assert len(rej) == 2
    assert any("duplicate" in r["reasons"][0] for r in rej)
    assert any("invalid JSON" in r["reasons"][0] for r in rej)
