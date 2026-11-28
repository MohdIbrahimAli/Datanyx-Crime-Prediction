"""API tests: seed a temporary database and hit every route through the FastAPI TestClient."""
from __future__ import annotations

import json
import os
from collections.abc import Iterator
from typing import Any

import pytest
from fastapi.testclient import TestClient

from backend.constants import PARENT_DISTRICTS, STATE_TOTAL_UNIT
from backend.database import connection
from backend.database.seed import seed_all
from backend.nlp.reliability import score_incident


def _no_nan(token: str) -> None:
    raise AssertionError(f"non-finite number {token} in JSON")


class Api:
    """Thin wrapper that parses responses strictly (NaN and Infinity are errors)."""

    def __init__(self, client: TestClient) -> None:
        self.client = client

    def get(self, url: str, status: int = 200, **params: Any) -> Any:
        r = self.client.get(url, params=params)
        assert r.status_code == status, f"{url} -> {r.status_code}: {r.text[:300]}"
        return json.loads(r.text, parse_constant=_no_nan) if status == 200 else r.json()


def _incident_counts() -> tuple[int, int]:
    """(crime incidents, crime incidents with coordinates) straight from the DB, whatever the data source."""
    from backend.database import models as m

    with connection.new_session() as s:
        crime = s.query(m.Incident).filter(m.Incident.is_crime.is_(True)).count()
        on_map = s.query(m.Incident).filter(m.Incident.is_crime.is_(True), m.Incident.lat.isnot(None)).count()
    return crime, on_map


@pytest.fixture(scope="module")
def api(tmp_path_factory: pytest.TempPathFactory) -> Iterator[Api]:
    db = tmp_path_factory.mktemp("db") / "app.db"
    previous = os.environ.get("APP_DB_URL")
    os.environ["APP_DB_URL"] = f"sqlite:///{db.as_posix()}"
    connection.reset_engine()
    seed_all()
    from backend.main import app

    with TestClient(app) as client:
        yield Api(client)
    connection.reset_engine()
    if previous is None:
        os.environ.pop("APP_DB_URL", None)
    else:
        os.environ["APP_DB_URL"] = previous


def test_health(api: Api) -> None:
    body = api.get("/api/health")
    assert body["status"] == "ok" and body["built_at"]
    counts = body["counts"]
    assert counts["incidents"] >= _incident_counts()[0] and counts["official_stats"] == 62640
    assert counts["ml_models"] == 2 and counts["alerts"] > 0 and counts["artifacts"] > 50


def test_overview_surges_match_data(api: Api) -> None:
    body = api.get("/api/overview")
    k = body["kpis"]
    crime, on_map = _incident_counts()
    assert k["news_incidents"] == crime and k["geolocated"] == on_map and k["official_records"] == 62640
    assert k["official_year_span"] == "2001–2024"
    assert k["confirmed"] + k["likely"] + k["unverified"] == crime
    assert len(body["problem_hook"]) == 4
    surges = {s["label"]: s for s in body["surges"]}
    expected = {
        "NDPS drug cases, Telangana": (2018, 311, 2024, 2183),
        "Cyber crimes, Telangana": (2018, 1205, 2024, 27230),
        "NDPS cases, Cyberabad": (2022, 198, 2024, 461),
        "NDPS cases, Warangal": (2022, 82, 2024, 151),
    }
    assert set(surges) == set(expected)
    for label, (fy, fv, ty, tv) in expected.items():
        s = surges[label]
        assert (s["from_year"], s["from_value"], s["to_year"], s["to_value"]) == (fy, fv, ty, tv)
        assert s["change_pct"] == round((tv / fv - 1) * 100, 1)
    assert surges["NDPS drug cases, Telangana"]["scope"] == "state"
    assert len(body["latest_alerts"]) == 5 and len(body["latest_incidents"]) == 6


def test_filters(api: Api) -> None:
    f = api.get("/api/filters")
    assert f["districts"] == PARENT_DISTRICTS
    assert f["police_units"][0] == STATE_TOTAL_UNIT
    assert f["official_years"] == [*range(2001, 2015), *range(2017, 2023), 2024]
    assert "Total / subtotal" not in f["categories"]
    assert f["reliability_labels"] == ["confirmed", "likely", "unverified"]
    assert f["news_date_range"]["min"] < f["news_date_range"]["max"]
    assert {h["key"] for h in f["tracked_heads"]} >= {"ndps_drug_cases", "cyber_crimes_total"}


def test_incidents_filters_actually_filter(api: Api) -> None:
    everything = api.get("/api/incidents")
    crime, _ = _incident_counts()
    assert everything["total"] == crime and len(everything["items"]) == crime
    dates = [i["occurred_at"] for i in everything["items"]]
    assert dates == sorted(dates, reverse=True)

    geo = api.get("/api/incidents", geolocated="true")
    assert geo["total"] == _incident_counts()[1] and all(i["lat"] is not None for i in geo["items"])
    assert api.get("/api/incidents", geolocated="false")["total"] == _incident_counts()[0] - _incident_counts()[1]

    hyd = api.get("/api/incidents", district="Hyderabad")
    assert 0 < hyd["total"] < 65 and {i["district"] for i in hyd["items"]} == {"Hyderabad"}
    two = api.get("/api/incidents", district="Hyderabad,Adilabad")
    assert {i["district"] for i in two["items"]} == {"Hyderabad", "Adilabad"}

    cat = api.get("/api/incidents", category="Narcotics & excise")
    assert 0 < cat["total"] < 65 and {i["crime_category"] for i in cat["items"]} == {"Narcotics & excise"}

    conf = api.get("/api/incidents", reliability="confirmed")
    assert {i["reliability_label"] for i in conf["items"]} == {"confirmed"}
    assert conf["total"] + api.get("/api/incidents", reliability="likely,unverified")["total"] == _incident_counts()[0]

    q = api.get("/api/incidents", q="ganja")
    assert 0 < q["total"] < 65 and all("ganja" in i["title"].lower() for i in q["items"])

    newest = everything["items"][0]["occurred_at"][:10]
    assert api.get("/api/incidents", date_from=newest)["total"] < 65
    assert api.get("/api/incidents", date_to="2020-01-01")["total"] == 0
    assert len(api.get("/api/incidents", limit=3)["items"]) == 3
    assert api.get("/api/incidents", limit=3)["total"] == _incident_counts()[0]


def test_incident_detail_and_errors(api: Api) -> None:
    items = api.get("/api/incidents")["items"]
    clustered = next(i for i in items if i["source_count"] > 1)
    d = api.get(f"/api/incidents/{clustered['id']}")
    assert d["id"] == clustered["id"] and d["reliability_reasons"] and d["sources"]
    assert d["related"] and all(r["cluster_id"] == d["cluster_id"] and r["id"] != d["id"] for r in d["related"])
    assert {"summary", "crime_detail", "geo_precision"} <= d.keys()
    assert sum(1 for i in items if i["cluster_id"] == d["cluster_id"]) == d["source_count"]
    assert 0 <= d["reliability_score"] <= 100
    api.get("/api/incidents/999999", status=404)
    api.get("/api/incidents/abc", status=422)
    api.get("/api/incidents", status=422, district="Atlantis")
    api.get("/api/incidents", status=422, reliability="certain")


def test_map_hexes_news_and_official(api: Api) -> None:
    fc = api.get("/api/map/hexes")
    assert fc["type"] == "FeatureCollection" and fc["features"]
    assert sum(f["properties"]["count"] for f in fc["features"]) == _incident_counts()[1]
    for f in fc["features"]:
        ring = f["geometry"]["coordinates"][0]
        assert f["geometry"]["type"] == "Polygon" and ring[0] == ring[-1] and len(ring) == 7
        lon, lat = ring[0]
        assert 76 < lon < 82 and 15 < lat < 20  # [lon, lat] order inside Telangana
        p = f["properties"]
        assert p["h3_cell"] and isinstance(p["name"], str) and p["name"] and sum(p["categories"].values()) == p["count"]
    narc = api.get("/api/map/hexes", category="Narcotics & excise")
    assert 0 < sum(f["properties"]["count"] for f in narc["features"]) < 53

    off = api.get("/api/map/hexes", source="official")
    assert len(off["features"]) == 10
    assert all(f["properties"]["count"] > 0 and f["properties"]["top_category"] for f in off["features"])
    old = api.get("/api/map/hexes", source="official", year=2005)
    assert sum(f["properties"]["count"] for f in old["features"]) != sum(f["properties"]["count"] for f in off["features"])
    api.get("/api/map/hexes", status=422, source="official", year=2015)
    api.get("/api/map/hexes", status=422, source="bogus")


def test_map_districts(api: Api) -> None:
    fc = api.get("/api/map/districts")
    names = [f["properties"]["district"] for f in fc["features"]]
    assert sorted(names) == sorted(PARENT_DISTRICTS)
    p = fc["features"][0]["properties"]
    assert p["year"] == 2024 and p["head"] == "crimes_against_women_total"  # IPC total is null after 2014
    assert all(f["properties"]["official_value"] for f in fc["features"])
    assert sum(f["properties"]["news_count"] for f in fc["features"]) == _incident_counts()[1]
    old = api.get("/api/map/districts", year=2010)
    assert old["features"][0]["properties"]["head"] == "total_cognizable_ipc_crimes"
    ndps = api.get("/api/map/districts", head="ndps_drug_cases")
    assert sum(f["properties"]["official_value"] for f in ndps["features"]) == 2183  # equals the state-total row
    api.get("/api/map/districts", status=422, year=2023)
    api.get("/api/map/districts", status=422, head="nope")


def test_trends(api: Api) -> None:
    t = api.get("/api/trends/official")
    assert t["unit"] == STATE_TOTAL_UNIT and [h["key"] for h in t["heads"]] == [
        "ndps_drug_cases", "cyber_crimes_total", "crimes_against_women_total"]
    years = [r["year"] for r in t["series"]]
    assert years == [*range(2001, 2015), *range(2017, 2023), 2024]
    last = t["series"][-1]
    assert last["ndps_drug_cases"] == 2183 and last["cyber_crimes_total"] == 27230
    assert t["series"][0]["ndps_drug_cases"] is None
    cy = api.get("/api/trends/official", unit="Cyberabad Commissionerate", heads="murder,rape")
    assert [h["key"] for h in cy["heads"]] == ["murder", "rape"] and len(cy["series"]) > 5
    api.get("/api/trends/official", status=404, unit="Nowhere")
    api.get("/api/trends/official", status=422, heads="made_up")

    c = api.get("/api/trends/categories")
    assert "Total / subtotal" not in c["categories"] and c["series"][0]["year"] == 2001
    assert 2015 not in [r["year"] for r in c["series"]]
    recent = api.get("/api/trends/categories", from_year=2017)
    assert min(r["year"] for r in recent["series"]) == 2017
    hyd = api.get("/api/trends/categories", district="Hyderabad", from_year=2024)
    all24 = api.get("/api/trends/categories", from_year=2024)
    assert sum(v for k, v in hyd["series"][0].items() if k != "year") < sum(v for k, v in all24["series"][0].items() if k != "year")
    api.get("/api/trends/categories", status=422, district="Atlantis")

    s = api.get("/api/trends/surges")
    assert 0 < len(s) <= 15 and all(r["police_unit"] != STATE_TOTAL_UNIT for r in s)
    assert [r["change_pct"] for r in s] == sorted((r["change_pct"] for r in s), reverse=True)
    assert all(r["to_value"] >= 50 for r in s)  # default min_value is 50
    one = api.get("/api/trends/surges", head="ndps_drug_cases", limit=3)
    assert len(one) == 3 and {r["head"] for r in one} == {"ndps_drug_cases"}
    api.get("/api/trends/surges", status=422, from_year=2015)

    n = api.get("/api/trends/news-vs-official")
    assert n["official_year"] == 2024 and n["note"] and n["rows"]
    assert abs(sum(r["official_share_pct"] for r in n["rows"]) - 100) < 1
    assert "Unclassified" not in {r["category"] for r in n["rows"]}


def test_alerts(api: Api) -> None:
    body = api.get("/api/alerts", limit=3)
    assert body["total"] > 3 and len(body["items"]) == 3
    full = api.get("/api/alerts", limit=2000)["items"]
    assert full[0]["severity"] == "high"
    ranks = [(0 if a["severity"] == "high" else 1) for a in full]
    assert ranks == sorted(ranks)
    assert {a["kind"] for a in full} == {"official_surge", "news_volume"}
    for a in full:
        assert a["scope"] in {"police_unit", "district"} and a["message"] and a["district"] in PARENT_DISTRICTS
        assert a["scope_name"] != STATE_TOTAL_UNIT
    official = [a for a in full if a["kind"] == "official_surge"]
    assert all(a["change_pct"] >= 50 and a["value"] >= 20 and a["first_flagged"] <= int(a["period"]) for a in official)
    cyb = next(a for a in official if a["scope_name"] == "Cyberabad Commissionerate"
               and a["crime_key"] == "ndps_drug_cases" and a["period"] == "2024")
    assert (cyb["baseline"], cyb["value"], cyb["change_pct"]) == (198, 461, 132.8)
    assert cyb["first_flagged"] == 2021 and "rose 133%" in cyb["message"] and cyb["district"] == "Ranga Reddy"
    news = [a for a in full if a["kind"] == "news_volume"]
    assert news and all(".." in a["period"] and a["scope"] == "district" and a["first_flagged"] is None for a in news)

    assert all(a["severity"] == "medium" for a in api.get("/api/alerts", severity="medium", limit=2000)["items"])
    assert {a["kind"] for a in api.get("/api/alerts", kind="news_volume")["items"]} == {"news_volume"}
    assert {a["scope_name"] for a in api.get("/api/alerts", scope_name="Cyberabad Commissionerate")["items"]} == {"Cyberabad Commissionerate"}
    assert {a["period"] for a in api.get("/api/alerts", year=2021, limit=2000)["items"]} == {"2021"}
    assert api.get("/api/alerts", watched_only="true")["total"] == 0
    api.get("/api/alerts", status=422, severity="critical")


def test_watch_zone_round_trip(api: Api) -> None:
    assert api.get("/api/watch-zones") == []
    r = api.client.post("/api/watch-zones", json={
        "name": "Cyberabad narcotics", "district": "Ranga Reddy", "categories": ["Narcotics & excise"]})
    assert r.status_code == 201, r.text
    zone = r.json()
    assert zone["id"] and zone["district"] == "Ranga Reddy" and zone["created_at"]
    assert zone["alert_count"] > 0 and zone["incident_count"] >= 0 and zone["h3_cell"] is None
    listed = api.get("/api/watch-zones")
    assert [z["id"] for z in listed] == [zone["id"]]

    watched = api.get("/api/alerts", watched_only="true", limit=2000)
    assert watched["total"] > 0 and {a["district"] for a in watched["items"]} == {"Ranga Reddy"}

    bad = api.client.post("/api/watch-zones", json={"name": "x", "district": "Atlantis"})
    assert bad.status_code == 422
    assert api.client.post("/api/watch-zones", json={"name": "x", "district": "Medak", "h3_cell": "nope"}).status_code == 422
    assert api.client.post("/api/watch-zones", json={"name": "x", "district": "Medak", "categories": ["Nope"]}).status_code == 422
    assert api.client.post("/api/watch-zones", json={"district": "Medak"}).status_code == 422

    assert api.client.delete(f"/api/watch-zones/{zone['id']}").status_code == 204
    assert api.client.delete(f"/api/watch-zones/{zone['id']}").status_code == 404
    assert api.get("/api/watch-zones") == []


def test_models(api: Api) -> None:
    body = api.get("/api/models")
    assert body["selected"] == "random_forest"
    assert [x["name"] for x in body["models"]] == ["random_forest", "xgboost"]
    rf = body["models"][0]
    assert rf["selected"] and rf["params"]["n_estimators"] == 300
    assert "pooled_macro_auc" in rf["metrics"] and "cv_macro_f1_tuning" in rf["metrics"]
    assert abs(rf["metrics"]["pooled_macro_auc"] - 0.515) < 0.001
    assert {r["model"] for r in body["eval_table"]} >= {"Random Forest", "XGBoost", "baseline: persistence"}
    assert [p["partition"] for p in body["partitions"]] == ["train", "validation", "test"]
    assert body["partitions"][0]["rows"] == 190
    v = body["verdict"]
    assert v["deployable"] is False and v["headline"] and len(v["points"]) == 4

    d = api.get("/api/models/random_forest")
    assert d["model"] == "random_forest" and d["class_metrics"] and d["auc"] and d["calibration"] and d["period_performance"]
    assert {r["class"] for r in d["class_metrics"]} == {"Low", "Medium", "High"}
    assert all(p["stage"] == "model" for p in d["plots"]) and d["plots"]
    assert not any("xgb" in p["url"] for p in d["plots"])
    x = api.get("/api/models/xgboost")
    assert any("xgb" in p["url"] for p in x["plots"]) and not any("_rf" in p["url"] or "/rf_" in p["url"] for p in x["plots"])
    api.get("/api/models/lightgbm", status=404)

    preds = api.get("/api/models/predictions")
    assert len(preds) == 60
    assert {p["eval_set"] for p in preds} == {"backtest", "validation"}
    assert all(p["correct"] == (p["actual"] == p["predicted"]) for p in preds)
    assert len(api.get("/api/models/predictions", eval_set="validation")) == 10
    assert len(api.get("/api/models/predictions", model="xgboost", eval_set="backtest")) == 50
    api.get("/api/models/predictions", status=422, eval_set="test")

    feats = api.get("/api/models/features", top=5)
    assert len(feats) == 5 and feats[0]["rf_impurity"] >= feats[-1]["rf_impurity"] and feats[0]["label"]
    by_gain = api.get("/api/models/features", top=5, sort="xgb_gain")
    assert by_gain[0]["xgb_gain"] >= by_gain[-1]["xgb_gain"]
    assert len(api.get("/api/models/features")) == 20
    api.get("/api/models/features", status=422, sort="bogus")

    area = api.get("/api/models/area-performance")
    assert len(area) == 10 and {a["cell_name"] for a in area} == set(PARENT_DISTRICTS)
    assert all(a["lat"] and a["lon"] for a in area)
    assert {"false_alerts_per_100", "missed_high", "high_recall", "high_precision", "macro_f1"} <= area[0].keys()
    assert len(api.get("/api/models/area-performance", model="xgboost")) == 10


def test_artifacts_docs_static(api: Api) -> None:
    arts = api.get("/api/artifacts")
    assert len(arts) > 50 and all(a["caption"] and a["title"] and a["url"].startswith("/static/") for a in arts)
    assert {a["stage"] for a in arts} == {"cleaning", "spatial", "model"}
    maps = [a for a in arts if a["kind"] == "map"]
    assert len(maps) == 1 and maps[0]["url"] == "/static/spatial/h3_crime_map.html"
    assert {a["stage"] for a in api.get("/api/artifacts", stage="model")} == {"model"}
    api.get("/api/artifacts", status=422, stage="other")
    for a in (arts[0], maps[0], next(a for a in arts if a["stage"] == "model")):
        assert api.client.get(a["url"]).status_code == 200

    docs = api.get("/api/docs")
    kinds = {d["kind"] for d in docs}
    assert kinds == {"adr", "report", "plan"}
    slugs = {d["slug"] for d in docs}
    assert "PLAN" in slugs and "0003-v0-reliability-rules" in slugs and "data_cleaning_report" in slugs
    doc = api.get("/api/docs/0003-v0-reliability-rules")
    assert doc["kind"] == "adr" and doc["title"].startswith("ADR 0003") and "confirmed" in doc["markdown"]
    api.get("/api/docs/does-not-exist", status=404)
    api.get("/api/docs/..%2F..%2Frequirements", status=404)


def test_cors_header(api: Api) -> None:
    r = api.client.get("/api/health", headers={"Origin": "http://localhost:5173"})
    assert r.headers["access-control-allow-origin"] == "http://localhost:5173"


def test_reliability_rules() -> None:
    score, reasons, label = score_incident(
        publisher="The Hindu", region_scoped_feed=True, geo_valid=True,
        title="Two arrested for chain snatching", corroborated_by=["Telangana Today"])
    assert (score, label) == (100, "confirmed") and any("Corroborated by Telangana Today" in r for r in reasons)
    score, _, label = score_incident(
        publisher="Google News", region_scoped_feed=False, geo_valid=False, title="Viral claim of murder, allegedly")
    assert score == 0 and label == "unverified"  # 15 - 20 clipped at 0
    assert score_incident(publisher="Siasat", region_scoped_feed=False, geo_valid=True, title="Man robbed")[2] == "likely"


# --- round 2: double counting, breaks, extraction fields, reference, health, verdict ---------------

BREAKS = [
    {"after_year": 2014, "before_year": 2017, "label": "No data 2015–16 · districts reorganised"},
    {"after_year": 2022, "before_year": 2024, "label": "No data 2023 · IPC → BNS"},
]


def _mutate(fn: Any) -> None:
    """Run fn(session) against the test database and commit."""
    with connection.new_session() as session:
        fn(session)
        session.commit()


def test_breaks_on_yearly_routes(api: Api) -> None:
    assert api.get("/api/trends/official")["breaks"] == BREAKS
    assert api.get("/api/trends/categories")["breaks"] == BREAKS


def test_category_trends_reconcile_with_published_totals(api: Api) -> None:
    cat = api.get("/api/trends/categories")
    basis = api.get("/api/health").get("official_basis")
    assert cat["provisional"] is (basis != "counts_toward_total") if basis else isinstance(cat["provisional"], bool)
    if cat["provisional"]:
        assert cat["note"]
    published = {
        r["year"]: r["total_cognizable_ipc_crimes"]
        for r in api.get("/api/trends/official", heads="total_cognizable_ipc_crimes")["series"]
        if r["total_cognizable_ipc_crimes"] is not None
    }
    sums = {r["year"]: sum(v for k, v in r.items() if k != "year") for r in cat["series"]}
    assert published[2001] == 59977 and published[2014] == 106830
    for year, total in published.items():  # 2001-2014: category sums equal the published statewide totals
        assert sums[year] == total, year
    assert sums[2001] != 67911  # the double-counted sum
    assert 2015 not in sums and 2023 not in sums and sums[2022] > 0 and sums[2024] > 0
    for year in (2022, 2024):  # CAW and CYBER repeat other tables and must not be added on top
        assert sums[year] < 220000


def test_counts_toward_total_flag_takes_over(api: Api) -> None:
    from backend.database import models as m

    def flag_murders(session: Any) -> None:
        session.get(m.Meta, "official_basis").value = "counts_toward_total"
        session.query(m.OfficialStat).update({m.OfficialStat.counts_toward_total: False})
        session.query(m.OfficialStat).filter(m.OfficialStat.year == 2001, m.OfficialStat.crime_head == "murder").update(
            {m.OfficialStat.counts_toward_total: True})

    def restore(session: Any) -> None:
        session.get(m.Meta, "official_basis").value = "provisional"
        session.query(m.OfficialStat).update({m.OfficialStat.counts_toward_total: None})

    _mutate(flag_murders)
    try:
        cat = api.get("/api/trends/categories")
        assert cat["provisional"] is False
        assert [r["year"] for r in cat["series"]] == [2001]
        murders = api.get("/api/trends/official", heads="murder")["series"][0]["murder"]
        assert cat["series"][0]["Violent & bodily harm"] == murders == 1331
        assert api.get("/api/trends/news-vs-official")["provisional"] is False
    finally:
        _mutate(restore)
    assert api.get("/api/trends/categories")["provisional"] is True


def test_incident_extraction_fields(api: Api) -> None:
    items = api.get("/api/incidents")["items"]
    keys = {"locality", "police_unit", "geo_precision", "incident_date", "date_precision", "summary_1line",
            "cluster_size", "is_crime", "extraction_method"}
    assert all(keys <= i.keys() for i in items)
    assert all(i["is_crime"] is True and i["extraction_method"] in {"rules", "llm"} for i in items)
    geo = [i for i in items if i["lat"] is not None]
    assert geo and {i["geo_precision"] for i in geo} <= {"locality", "unit", "district"}
    assert all(i["geo_precision"] is None for i in items if i["lat"] is None)
    assert any(i["locality"] for i in geo)
    assert all(i["cluster_size"] == i["source_count"] for i in items)
    d = api.get(f"/api/incidents/{items[0]['id']}")
    assert "evidence_quote" in d and "geo_precision" in d


def test_is_crime_false_is_excluded_everywhere(api: Api) -> None:
    from backend.database import models as m

    target = next(i for i in api.get("/api/incidents", geolocated="true")["items"])
    hexes_before = sum(f["properties"]["count"] for f in api.get("/api/map/hexes")["features"])
    kpis_before = api.get("/api/overview")["kpis"]

    def hide(session: Any) -> None:
        session.get(m.Incident, target["id"]).is_crime = False

    def show(session: Any) -> None:
        session.get(m.Incident, target["id"]).is_crime = True

    _mutate(hide)
    try:
        crime, on_map = _incident_counts()  # already reflects the hidden row
        assert api.get("/api/incidents")["total"] == crime
        assert target["id"] not in {i["id"] for i in api.get("/api/incidents")["items"]}
        assert sum(f["properties"]["count"] for f in api.get("/api/map/hexes")["features"]) == hexes_before - 1
        k = api.get("/api/overview")["kpis"]
        assert k["news_incidents"] == kpis_before["news_incidents"] - 1 and k["geolocated"] == kpis_before["geolocated"] - 1
        assert k["confirmed"] + k["likely"] + k["unverified"] == crime
        assert sum(f["properties"]["news_count"] for f in api.get("/api/map/districts")["features"]) == on_map
        assert api.get(f"/api/incidents/{target['id']}")["is_crime"] is False  # still kept in the DB
    finally:
        _mutate(show)
    assert api.get("/api/incidents")["total"] == _incident_counts()[0]


def test_official_reference_loads_blanks_as_null(api: Api) -> None:
    import csv

    from backend.database.seed import REFERENCE_CSV

    with open(REFERENCE_CSV, encoding="utf-8", newline="") as fh:
        expected = list(csv.DictReader(fh))
    rows = api.get("/api/official-reference")
    assert len(rows) == len(expected) == 16
    text_cols = ["metric", "area", "period_from", "period_to", "source_name", "source_url", "note"]
    blanks = 0
    for got, want in zip(rows, expected):
        for col in ("value_from", "value_to", "change_pct"):
            if want[col].strip() == "":
                blanks += 1
                assert got[col] is None, (want["metric"], col)  # never 0 or ""
            else:
                assert got[col] == pytest.approx(float(want[col]))
        for col in text_cols:
            assert got[col] == (want[col] if want[col].strip() else None), (want["metric"], col)
    assert blanks > 0, "expected at least one blank numeric cell in the reference CSV"


def test_health_freshness(api: Api) -> None:
    h = api.get("/api/health")
    assert h["last_ingested_at"] and h["last_ingested_at"].endswith("Z")
    assert isinstance(h["new_today"], int) and h["new_today"] >= 0
    assert h["counts"]["official_reference"] == 16


def test_verdict_is_built_from_db_metrics(api: Api) -> None:
    from backend.database import models as m

    def set_metrics(auc: float, kappa: float):
        def run(session: Any) -> None:
            row = session.get(m.MlModel, "random_forest")
            row.metrics = {**row.metrics, "pooled_macro_auc": auc, "pooled_kappa": kappa}
        return run

    original = {x["name"]: x for x in api.get("/api/models")["models"]}["random_forest"]["metrics"]
    base = api.get("/api/models")["verdict"]
    assert f"{original['pooled_macro_auc']:.2f}" in base["points"][0] and base["deployable"] is False
    _mutate(set_metrics(0.91, 0.55))
    try:
        v = api.get("/api/models")["verdict"]
        assert "0.91" in v["points"][0] and "0.55" in v["points"][0] and "chance" not in v["points"][0]
        assert v["deployable"] is True and v["headline"] != base["headline"]
    finally:
        _mutate(set_metrics(original["pooled_macro_auc"], original["pooled_kappa"]))
    assert api.get("/api/models")["verdict"] == base


def test_jsonl_loader_is_defensive(tmp_path: Any) -> None:
    from backend.database.seed import _jsonl_incidents, normalise_precision

    path = tmp_path / "incidents.jsonl"
    path.write_text("\n".join([
        json.dumps({"title": "Man held in Sangareddy", "latitude": 17.6, "longitude": 78.1, "district": "Sangareddy",
                    "published_at": "2026-11-20T10:00:00Z", "unknown_key": 1, "is_crime": True,
                    "extraction_method": "llm", "evidence_quote": "held", "geo_precision": "locality"}),
        "not json",
        json.dumps({"title": "", "district": "Medak"}),
        json.dumps({"title": "Not a crime story", "district": "Medak", "is_crime": False}),
        json.dumps([1, 2]),
    ]), encoding="utf-8")
    rows = _jsonl_incidents(path, {"sangareddy": "Medak", "medak": "Medak"}, {"Medak": (17.9, 78.3)})
    assert len(rows) == 2
    first, second = rows
    assert first["district"] == "Medak" and first["lat"] == 17.6 and first["geo_precision"] == "locality"
    assert first["h3_cell"] and first["extraction_method"] == "llm" and "unknown_key" not in first
    assert first["occurred_at"] == "2026-11-20T10:00:00Z"
    assert second["is_crime"] is False and (second["lat"], second["geo_precision"]) == (17.9, "district")
    assert normalise_precision("parent_district_centroid") == "district" and normalise_precision(None) is None


def test_extraction_overlay_follows_schema_mapping() -> None:
    from backend.database.seed import overlay_extraction, resolve_parent

    lookup = {"medak": "Medak", "sangareddy": "Medak", "kumuram bheem asifabad": "Adilabad",
              "cyberabad commissionerate": "Ranga Reddy", "adilabad": "Adilabad"}
    centroids = {"Medak": (17.9, 78.3), "Adilabad": (19.2, 78.9), "Ranga Reddy": (17.3, 78.4)}
    assert resolve_parent("Kumram Bheem Asifabad district", lookup) == "Adilabad"
    assert resolve_parent("Cyberabad Police", lookup) == "Ranga Reddy"
    assert resolve_parent("Dhoolpet", lookup) is None and resolve_parent(None, lookup) is None

    base = [
        {"article_id": "a1", "title": "Ganja seized in Sangareddy", "district": None, "lat": None,
         "crime_category": "Unclassified", "extraction_method": "rules", "is_crime": True},
        {"article_id": "a2", "title": "Truck accident", "district": "Medak", "lat": 17.9, "lon": 78.3,
         "extraction_method": "rules", "is_crime": True},
        {"article_id": "a3", "title": "Untouched story", "district": "Medak", "extraction_method": "rules", "is_crime": True},
    ]
    records = [
        {"article_id": "a1", "is_crime_incident": True, "in_telangana": True, "crime_category": "Narcotics & excise",
         "crime_subtype": "ganja", "summary_1line": "Ganja seized.", "locality": None, "district_or_city": "Sangareddy",
         "police_unit_guess": None, "incident_date": "2026-11-20", "date_precision": "day",
         "evidence": {"crime": "Ganja seized"}, "extraction_method": "llm"},
        {"article_id": "a2", "is_crime_incident": False, "in_telangana": True, "evidence": {"crime": None}},
        {"article_id": "x9", "is_crime_incident": True, "in_telangana": False},  # no article metadata: dropped
        {"article_id": "a4", "is_crime_incident": True, "in_telangana": True, "district_or_city": "Adilabad",
         "evidence": {"crime": "held"}},
    ]
    articles = {"a4": {"article_id": "a4", "title": "Backfilled story", "url": "u", "is_crime": True}}
    rows = {r["article_id"]: r for r in overlay_extraction(base, records, lookup, centroids, articles)}
    assert set(rows) == {"a1", "a2", "a3", "a4"}
    a1 = rows["a1"]
    assert a1["is_crime"] is True and a1["crime_category"] == "Narcotics & excise" and a1["crime_detail"] == "ganja"
    assert a1["district"] == "Medak" and a1["lat"] is not None and a1["geo_precision"] in {"locality", "unit", "district"} and a1["h3_cell"]
    assert a1["evidence_quote"] == "Ganja seized" and a1["extraction_method"] == "llm"
    assert a1["incident_date"] == "2026-11-20" and a1["place_name"] == "Sangareddy"
    assert rows["a2"]["is_crime"] is False
    assert rows["a3"]["extraction_method"] == "rules"  # no extraction record: unchanged
    assert rows["a4"]["title"] == "Backfilled story" and rows["a4"]["district"] == "Adilabad"


def test_not_crime_incidents_are_excluded_everywhere(api: Api) -> None:
    from backend.database import models as m

    with connection.new_session() as s:
        crime = s.query(m.Incident).filter(m.Incident.is_crime.is_(True)).count()
        on_map = s.query(m.Incident).filter(m.Incident.is_crime.is_(True), m.Incident.lat.isnot(None)).count()
        total = s.query(m.Incident).count()
    assert api.get("/api/incidents?limit=500")["total"] == crime
    assert api.get("/api/overview")["kpis"]["news_incidents"] == crime
    hexes = api.get("/api/map/hexes?source=news")["features"]
    assert sum(f["properties"]["count"] for f in hexes) == on_map
    if total > crime:  # extraction file present: not-crime rows exist in the DB but never in the API
        ids = {i["id"] for i in api.get("/api/incidents?limit=500")["items"]}
        assert len(ids) == crime


def test_health_reports_official_basis(api: Api) -> None:
    assert api.get("/api/health")["official_basis"] in {"counts_toward_total", "provisional"}
