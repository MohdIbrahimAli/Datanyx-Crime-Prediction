"""Offline tests for backend.analytics.geocoding, reading the committed gazetteer."""
from __future__ import annotations

import csv

import pytest

from backend.analytics import geocoding
from backend.analytics.geocoding import resolve, resolve_many
from backend.constants import PARENT_DISTRICTS


def _in_telangana(lat: float, lon: float) -> bool:
    return 15.8 <= lat <= 19.95 and 77.2 <= lon <= 81.35


def test_locality_vanasthalipuram():
    r = resolve("Vanasthalipuram")
    assert r.geo_precision == "locality"
    assert r.parent_district_pre2016 == "Ranga Reddy"
    assert _in_telangana(r.lat, r.lon)
    assert r.h3_r5 and r.h3_r8


def test_old_city_locality_is_hyderabad():
    r = resolve("Chandrayangutta")
    assert r.parent_district_pre2016 == "Hyderabad"
    assert r.police_unit_ncrb == "Hyderabad Commissionerate"
    assert resolve("Charminar").parent_district_pre2016 == "Hyderabad"


def test_alias_lb_nagar():
    r = resolve("Robbery reported near L.B. Nagar on Sunday")
    assert r.place == "LB Nagar"
    assert resolve("L.B. Nagar").lat == resolve("LB Nagar").lat


def test_nizamabad():
    r = resolve("Nizamabad")
    assert r.geo_precision in ("district", "locality")
    assert r.parent_district_pre2016 == "Nizamabad"


def test_unknown_place_is_none():
    r = resolve("Atlantis")
    assert r.geo_precision == "none"
    assert r.lat is None and r.h3_r5 is None and r.place is None
    assert resolve(None).geo_precision == "none"
    assert resolve("").geo_precision == "none"


def test_hyderabad_alone_is_district_not_a_point():
    r = resolve("Hyderabad")
    assert r.geo_precision == "district"
    assert r.parent_district_pre2016 == "Hyderabad"


def test_most_specific_match_wins():
    r = resolve("Two arrested in Kothapet, Hyderabad")
    assert r.place != "Hyderabad"
    assert resolve("Kumuram Bheem Asifabad district").place == "Kumuram Bheem Asifabad"


def test_no_substring_false_match():
    assert resolve("Medakonda").geo_precision == "none"
    assert resolve("Secunderabadi traders").place is None
    assert resolve("Medak").parent_district_pre2016 == "Medak"


def test_district_hint_fallback():
    r = resolve("a village nobody has heard of", district_hint="Warangal")
    assert r.geo_precision == "district"
    assert r.parent_district_pre2016 == "Warangal"
    assert resolve("nothing here", district_hint="Nowhere").geo_precision == "none"


def test_commissionerate_is_unit_precision():
    assert resolve("Cyberabad").geo_precision == "unit"


def test_resolve_many_returns_most_specific():
    r = resolve_many(["Hyderabad", "Gachibowli", "Telangana"])
    assert r.place == "Gachibowli" or r.geo_precision == "district"  # a centroid fallback is never "locality"
    assert _rank(r) >= _rank(resolve("Hyderabad"))
    assert resolve_many([]).geo_precision == "none"
    assert resolve_many(["xyz"]).geo_precision == "none"


def _rank(r):
    return {"none": 0, "district": 1, "unit": 2, "locality": 3}[r.geo_precision]


def test_centroid_fallback_rows_are_never_locality():
    with geocoding.GAZETTEER_PATH.open(encoding="utf-8", newline="") as fh:
        rows = list(csv.DictReader(fh))
    assert len(rows) > 100
    for row in rows:
        assert row["parent_district_pre2016"] in PARENT_DISTRICTS
        assert _in_telangana(float(row["lat"]), float(row["lon"])), row["place"]
        if row["coord_source"] == "district_centroid" and row["place_type"] != "commissionerate":
            assert resolve(row["place"]).geo_precision == "district", row["place"]
        if row["police_unit_source"] == "unknown":
            assert row["police_unit_ncrb"] == ""


def test_module_is_offline(monkeypatch):
    import socket

    def boom(*a, **k):
        raise AssertionError("network used")

    monkeypatch.setattr(socket, "create_connection", boom)
    assert resolve("Uppal").geo_precision in ("locality", "district")
