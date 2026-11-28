"""Dedup v1 and reliability v1 (ADR 0008) on synthetic frames, plus the v0 fallback signature."""
from __future__ import annotations

import pandas as pd

from backend.nlp.deduplication import assign_clusters, cluster_frame, figures, figures_conflict
from backend.nlp.reliability import label_for, score_frame, score_incident_v1

SUMMARY = "Excise teams arrested seven wanted suspects in a ganja crackdown in Dhoolpet."
SUMMARY_B = "Seven wanted accused were held in an excise ganja crackdown in Dhoolpet."


def _row(**kw) -> dict:
    base = {
        "title": "t", "publisher": "The Hindu", "crime_category": "Narcotics & excise", "is_crime": True,
        "summary_1line": SUMMARY, "locality": "Dhoolpet", "district": "Hyderabad", "incident_date": None,
        "occurred_at": "2026-11-26T10:00:00Z", "region_scoped_feed": True, "geo_precision": "locality",
        "official_action": "none", "rumour_markers": [],
    }
    base.update(kw)
    return base


def _frame(*rows: dict) -> pd.DataFrame:
    df = pd.DataFrame(list(rows))
    df["occurred_at"] = pd.to_datetime(df["occurred_at"], utc=True)
    return df


def test_two_outlets_on_the_same_event_merge() -> None:
    df = _frame(
        _row(title="A", publisher="Hyderabad Mail", summary_1line=SUMMARY_B),
        _row(title="B", publisher="The Hindu", occurred_at="2026-11-26T14:00:00Z"),
        _row(title="C", publisher="Siasat", summary_1line="A completely different story about a bus crash.",
             crime_category="Negligence & traffic", locality="Warangal", district="Warangal"),
    )
    cf = cluster_frame(df)
    assert cf.cluster_id.iloc[0] == cf.cluster_id.iloc[1] != cf.cluster_id.iloc[2]
    assert list(cf.cluster_size) == [2, 2, 1]
    assert list(cf.is_representative) == [False, True, True]  # established outlet is canonical
    assert assign_clusters(df) == list(cf.cluster_id)


def test_same_category_in_different_places_does_not_merge() -> None:
    df = _frame(_row(), _row(locality="Warangal", district="Warangal"))
    assert len(set(assign_clusters(df))) == 2


def test_more_than_two_days_apart_does_not_merge() -> None:
    near = _frame(_row(), _row(occurred_at="2026-11-28T09:00:00Z"))
    far = _frame(_row(), _row(occurred_at="2026-11-29T10:00:00Z"))
    assert len(set(assign_clusters(near))) == 1
    assert len(set(assign_clusters(far))) == 2


def test_incident_date_beats_publish_date() -> None:
    df = _frame(
        _row(incident_date="2026-11-01", occurred_at="2026-11-26T10:00:00Z"),
        _row(occurred_at="2026-11-26T10:00:00Z"),
    )
    assert len(set(assign_clusters(df))) == 2


def test_different_category_or_not_crime_stays_apart() -> None:
    df = _frame(_row(), _row(crime_category="Property crime"), _row(is_crime=False), _row(is_crime=False))
    assert len(set(assign_clusters(df))) == 4  # not-crime rows never cluster, even with each other


def test_conflicting_amounts_do_not_merge() -> None:
    a = dict(crime_category="Cyber crime", locality="Hyderabad", summary_1line="A retired techie lost Rs 4.27 crore in a trading scam.")
    b = dict(a, summary_1line="A retired techie lost Rs 2.28 crore in a trading scam.")
    assert len(set(assign_clusters(_frame(_row(**a), _row(**b))))) == 2
    assert figures_conflict("lost Rs 4.27 crore", "lost Rs 2.28 crore")
    assert not figures_conflict("cheated of Rs 10.05 lakh", "cheated of Rs 10 lakh")
    assert figures("a 28-year-old man jailed for two years")["term"] == [2.0]


def test_missing_location_needs_a_stricter_text_match() -> None:
    same = "A Telangana farmer was arrested for growing ganja in a cotton field."
    loose = "Farmer held for ganja cultivation among cotton crops."
    dup = _frame(_row(summary_1line=same, locality=None, district=None), _row(summary_1line=same, locality=None, district=None))
    weak = _frame(_row(summary_1line=same, locality=None, district=None), _row(summary_1line=loose, locality=None, district=None))
    assert len(set(assign_clusters(dup))) == 1
    assert len(set(assign_clusters(weak))) == 2


def _score(**kw) -> tuple[int, list[str], str]:
    args = dict(publisher="Telangana Today", region_scoped_feed=False, title="Man booked", geo_precision="locality")
    args.update(kw)
    return score_incident_v1(**args)


def test_arrested_raises_the_score() -> None:
    base = _score(official_action="none")[0]
    score, reasons, _ = _score(official_action="arrested")
    assert score == base + 15
    assert "Police action reported: arrested (+15)" in reasons


def test_rumour_marker_lowers_the_score() -> None:
    base = _score()[0]
    score, reasons, _ = _score(rumour_markers=["viral"])
    assert score == base - 20 and "Rumour wording: viral (-20)" in reasons
    # routine legal hedging beside a police action costs only 5
    hedged, hedged_reasons, _ = _score(official_action="arrested", rumour_markers=["allegedly"])
    assert hedged == _score(official_action="arrested")[0] - 5
    assert any(r.startswith("Hedging wording beside a police action: allegedly") for r in hedged_reasons)


def test_independent_outlets_corroborate() -> None:
    one = _score()[0]
    two, _, _ = _score(independent_outlets=["A", "B"])
    three, reasons, _ = _score(independent_outlets=["A", "B", "C"])
    assert (two, three) == (one + 25, one + 35)
    assert any(r.startswith("3 independent outlets: A, B, C") for r in reasons)
    assert label_for(100) == "confirmed" and label_for(40) == "likely" and label_for(39) == "unverified"


def test_score_frame_counts_independent_outlets_in_a_cluster() -> None:
    df = _frame(
        _row(publisher="Hyderabad Mail", official_action="arrested", summary_1line=SUMMARY_B),
        _row(publisher="The Hindu", official_action="arrested"),
        _row(publisher="Hyderabad Mail", official_action="arrested", occurred_at="2026-11-26T12:00:00Z"),
        _row(publisher="Siasat", crime_category="Property crime", locality="Warangal", district="Warangal",
             summary_1line="Chain snatcher caught in Warangal.", official_action="arrested"),
    )
    sc = score_frame(df)
    assert list(sc.independent_publishers) == [2, 2, 2, 1]  # the same outlet twice counts once
    assert sc.reliability_score.iloc[1] > sc.reliability_score.iloc[3] - 20
    assert all(any("independent outlets" in r for r in rs) for rs in sc.reliability_reasons.iloc[:3])


def test_not_crime_rows_are_flagged_and_unlabelled() -> None:
    df = _frame(_row(), _row(is_crime=False, summary_1line="Court summons a politician."))
    sc = score_frame(df)
    assert list(sc.reliability_excluded) == [False, True]
    assert sc.reliability_label.iloc[0] in {"confirmed", "likely", "unverified"} and pd.isna(sc.reliability_label.iloc[1])
    assert sc.reliability_score.iloc[1] > 0 and sc.reliability_reasons.iloc[1][0].startswith("Excluded")


def test_v0_fallback_without_extraction_columns() -> None:
    """The seed's v0 call (no summary_1line / is_crime) must keep working with the same signatures."""
    df = pd.DataFrame({
        "title": ["Two arrested for chain snatching", "Two held for chain snatching", "Cat show opens"],
        "publisher": ["The Hindu", "Siasat", "Telangana Today"],
        "region_scoped_feed": [True, False, False],
        "geo_status": ["valid", "valid", "missing"],
        "summary": [None, None, None],
        "district": ["Warangal", "Warangal", None],
        "crime_category": ["Property crime", "Property crime", "Unclassified"],
        "occurred_at": pd.to_datetime(["2026-11-26T10:00:00Z", "2026-11-26T20:00:00Z", "2026-11-26T10:00:00Z"], utc=True),
    })
    ids = assign_clusters(df)
    assert ids[0] == ids[1] != ids[2]
    sc = score_frame(df)
    assert list(sc.columns[:3]) == ["reliability_score", "reliability_label", "reliability_reasons"]
    assert sc.reliability_reasons.iloc[0] and set(sc.reliability_label) <= {"confirmed", "likely", "unverified"}
    assert any(r.startswith("Corroborated by") for r in sc.reliability_reasons.iloc[0])
