"""Transparent rule-based reliability scoring for news incidents (ADR 0003 v0, ADR 0008 v1).

v1 runs when the frame carries extraction output (deduplication.has_extraction). It adds independent-outlet
corroboration inside a dedup cluster plus the extractor's official_action and rumour_markers, and keeps the
transparent additive points and stored reasons. Without extraction columns the v0 rules run unchanged.
"""
from __future__ import annotations

import re
from collections.abc import Iterable

import pandas as pd

from backend.nlp.deduplication import canonical_publisher, cluster_frame, has_extraction, title_similarity
from backend.nlp.deduplication import is_established as _is_established

ESTABLISHED_PUBLISHERS = {
    "hindu", "times of india", "new indian express", "telangana today", "deccan chronicle", "siasat",
}
RUMOUR_RE = re.compile(r"\b(allegedly|rumou?rs?|viral|unconfirmed|fake news|claims)\b", re.I)
ACTION_RE = re.compile(r"\b(arrest(?:s|ed)?|booked|fir|case registered|seiz(?:ed|es)|remanded)\b", re.I)

CORROBORATION_HOURS = 48
# ADR 0003 says same district + category within 48 h. On real data that credits unrelated stories
# (two different road accidents in one district), so we also require related titles. Set to 0 for the literal rule.
CORROBORATION_MIN_TITLE_SIMILARITY = 60
CONFIRMED_MIN = 70
LIKELY_MIN = 40


def normalise_publisher(name: str | None) -> str:
    """Lower-case a publisher name and drop a leading 'The '."""
    text = (name or "").strip().lower()
    return text[4:] if text.startswith("the ") else text


def is_established(name: str | None) -> bool:
    """True for the established outlets listed in ADR 0003 (also 'The Hindu - Hyderabad', 'Siasat.com' ...)."""
    return normalise_publisher(name) in ESTABLISHED_PUBLISHERS or _is_established(name)


def label_for(score: int) -> str:
    """Map a 0-100 score to confirmed / likely / unverified."""
    if score >= CONFIRMED_MIN:
        return "confirmed"
    if score >= LIKELY_MIN:
        return "likely"
    return "unverified"


def score_incident(
    *,
    publisher: str | None,
    region_scoped_feed: bool,
    geo_valid: bool,
    title: str,
    summary: str = "",
    corroborated_by: Iterable[str] = (),
) -> tuple[int, list[str], str]:
    """Return (score, reasons, label) for one incident from its signals."""
    score = 0
    reasons: list[str] = []
    if is_established(publisher):
        score += 35
        reasons.append("Established publisher (+35)")
    else:
        score += 15
        reasons.append("Aggregator or lesser-known publisher (+15)")
    if region_scoped_feed:
        score += 10
        reasons.append("Feed covers only Telangana / Hyderabad (+10)")
    if geo_valid:
        score += 15
        reasons.append("Specific Telangana place identified (+15)")
    if ACTION_RE.search(f"{title} {summary}"):
        score += 15
        reasons.append("Official action reported: arrest, FIR, seizure or similar (+15)")
    others = sorted(set(corroborated_by))
    if others:
        score += 25
        reasons.append(f"Corroborated by {', '.join(others)} within 48h (+25)")
    if RUMOUR_RE.search(title):
        score -= 20
        reasons.append("Rumour wording in the title (-20)")
    score = max(0, min(100, score))
    return score, reasons, label_for(score)


def corroborating_publishers(df: pd.DataFrame) -> list[list[str]]:
    """For each row, publishers of other articles with the same district and category within 48 h.

    Rows with no district or an unclassified category cannot be corroborated this way, and titles must be
    at least CORROBORATION_MIN_TITLE_SIMILARITY similar. Expects columns title, publisher, district,
    crime_category, occurred_at.
    """
    times = pd.to_datetime(df["occurred_at"], utc=True).tolist()
    pubs = df["publisher"].tolist()
    titles = df["title"].tolist()
    districts = df["district"].tolist()
    cats = df["crime_category"].tolist()
    window = pd.Timedelta(hours=CORROBORATION_HOURS)
    out: list[list[str]] = []
    for i in range(len(df)):
        found: list[str] = []
        if pd.notna(districts[i]) and cats[i] not in (None, "Unclassified") and pd.notna(cats[i]):
            for j in range(len(df)):
                if i == j or districts[j] != districts[i] or cats[j] != cats[i]:
                    continue
                if normalise_publisher(pubs[j]) == normalise_publisher(pubs[i]):
                    continue
                if pd.isna(times[i]) or pd.isna(times[j]) or abs(times[i] - times[j]) > window:
                    continue
                if title_similarity(titles[i], titles[j]) >= CORROBORATION_MIN_TITLE_SIMILARITY:
                    found.append(str(pubs[j]))
        out.append(found)
    return out


def score_frame(df: pd.DataFrame) -> pd.DataFrame:
    """Score every row; returns columns reliability_score, reliability_label, reliability_reasons.

    Expects publisher, region_scoped_feed, geo_status, title, summary, district, crime_category, occurred_at.
    """
    if has_extraction(df):
        return score_frame_v1(df)
    corroboration = corroborating_publishers(df)
    rows = []
    for (_, r), others in zip(df.iterrows(), corroboration):
        summary = r.get("summary")
        score, reasons, label = score_incident(
            publisher=r.get("publisher"),
            region_scoped_feed=bool(r.get("region_scoped_feed")),
            geo_valid=r.get("geo_status") == "valid",
            title=str(r.get("title") or ""),
            summary=str(summary) if pd.notna(summary) else "",
            corroborated_by=others,
        )
        rows.append({"reliability_score": score, "reliability_label": label, "reliability_reasons": reasons})
    return pd.DataFrame(rows, index=df.index)


# --- v1 (ADR 0008) ------------------------------------------------------------------------------------

STRONG_ACTIONS = {"arrested", "booked", "fir", "seized", "remanded", "convicted"}
POINTS_ESTABLISHED = 35
POINTS_OTHER_OUTLET = 15
POINTS_REGION_FEED = 10
POINTS_SPECIFIC_PLACE = 15
POINTS_DISTRICT_ONLY = 5
POINTS_OFFICIAL_ACTION = 15
POINTS_TWO_OUTLETS = 25
POINTS_THREE_PLUS_OUTLETS = 35
PENALTY_RUMOUR = 20
PENALTY_HEDGE_WITH_ACTION = 5
LEGAL_HEDGES = {"allegedly", "alleged", "alleges", "alleging", "allegation", "allegations", "suspect", "suspected"}
_FEED_SUFFIX_RE = re.compile(r"\s+-\s+([^-|]{2,40})$")


def _present(value: object) -> bool:
    if isinstance(value, (list, tuple, set)):
        return True
    return not (value is None or pd.isna(value))


def _as_list(value: object) -> list[str]:
    return [str(v) for v in value if str(v).strip()] if isinstance(value, (list, tuple, set)) else []


def score_incident_v1(
    *,
    publisher: str | None,
    region_scoped_feed: bool,
    title: str,
    summary: str = "",
    geo_precision: str | None = None,
    place: str | None = None,
    official_action: str | None = None,
    rumour_markers: Iterable[str] | None = None,
    independent_outlets: Iterable[str] = (),
) -> tuple[int, list[str], str]:
    """Return (score, reasons, label) for one crime incident (ADR 0008).

    `independent_outlets` are the distinct outlet names in the incident's dedup cluster, this article's own
    outlet included. `official_action` and `rumour_markers` come from extraction; when they are None the
    v0 word lists are searched in the title and summary instead. Every reason carries its points.
    """
    score = 0
    reasons: list[str] = []
    name = (publisher or "").strip() or "unknown outlet"
    if is_established(publisher):
        score += POINTS_ESTABLISHED
        reasons.append(f"Established outlet: {name} (+{POINTS_ESTABLISHED})")
    else:
        score += POINTS_OTHER_OUTLET
        reasons.append(f"Aggregator or lesser-known outlet: {name} (+{POINTS_OTHER_OUTLET})")
    if region_scoped_feed:
        score += POINTS_REGION_FEED
        reasons.append(f"Feed covers only Telangana / Hyderabad (+{POINTS_REGION_FEED})")
    if geo_precision in ("locality", "unit"):
        score += POINTS_SPECIFIC_PLACE
        reasons.append(f"Specific place identified{': ' + place if place else ''} (+{POINTS_SPECIFIC_PLACE})")
    elif geo_precision == "district":
        score += POINTS_DISTRICT_ONLY
        reasons.append(f"District-level location only (+{POINTS_DISTRICT_ONLY})")
    action = (official_action or "").lower() or None
    if action is None:
        found = ACTION_RE.search(f"{title} {summary}")
        action = found.group(0).lower() if found else "none"
    if action in STRONG_ACTIONS:
        score += POINTS_OFFICIAL_ACTION
        what = "court conviction" if action == "convicted" else action
        kind = "Official outcome reported" if action == "convicted" else "Police action reported"
        reasons.append(f"{kind}: {what} (+{POINTS_OFFICIAL_ACTION})")
    outlets = sorted({o for o in independent_outlets if o})
    if len(outlets) >= 2:
        pts = POINTS_TWO_OUTLETS if len(outlets) == 2 else POINTS_THREE_PLUS_OUTLETS
        score += pts
        reasons.append(f"{len(outlets)} independent outlets: {', '.join(outlets)} (+{pts})")
    if rumour_markers is None:
        markers = [m.group(0).lower() for m in RUMOUR_RE.finditer(title)]
    else:
        markers = [str(m).lower() for m in rumour_markers if str(m).strip()]
    if markers:
        shown = ", ".join(dict.fromkeys(markers))
        if action in STRONG_ACTIONS and all(m in LEGAL_HEDGES for m in markers):
            # "man arrested for allegedly ..." is routine legal wording around a police action, not a rumour.
            score -= PENALTY_HEDGE_WITH_ACTION
            reasons.append(f"Hedging wording beside a police action: {shown} (-{PENALTY_HEDGE_WITH_ACTION})")
        else:
            score -= PENALTY_RUMOUR
            reasons.append(f"Rumour wording: {shown} (-{PENALTY_RUMOUR})")
    score = max(0, min(100, score))
    return score, reasons, label_for(score)


def _outlet_names(df: pd.DataFrame) -> list[str]:
    """Display name of each row's outlet: the publisher, or the title suffix when the publisher is a Google News feed."""
    out = []
    for pub, title in zip(df["publisher"].tolist(), df["title"].fillna("").tolist()):
        name = str(pub) if _present(pub) else ""
        if canonical_publisher(name).startswith("google news"):
            suffix = _FEED_SUFFIX_RE.search(title)
            name = suffix.group(1).strip() if suffix else ""
        out.append(name)
    return out


def score_frame_v1(df: pd.DataFrame) -> pd.DataFrame:
    """v1 scoring for a frame with extraction columns.

    Returns reliability_score, reliability_label, reliability_reasons, independent_publishers and
    reliability_excluded. Rows that are not crime incidents in Telangana (is_crime false) keep their score but get
    label None and reliability_excluded True: they never reach the map (data rule N3).
    """
    cf = cluster_frame(df)
    names = _outlet_names(df)
    by_cluster: dict[int, dict[str, str]] = {}
    for cid, name in zip(cf["cluster_id"], names):
        key = canonical_publisher(name)
        if key:
            by_cluster.setdefault(cid, {}).setdefault(key, name)
    wanted = (
        "publisher", "region_scoped_feed", "title", "summary_1line", "summary", "geo_precision", "geo_status",
        "place_name", "official_action", "rumour_markers", "is_crime", "in_telangana",
    )
    cols = {c: df[c].tolist() if c in df.columns else [None] * len(df) for c in wanted}
    rows = []
    for i in range(len(df)):
        crime = (not _present(cols["is_crime"][i]) or bool(cols["is_crime"][i])) and (
            not _present(cols["in_telangana"][i]) or bool(cols["in_telangana"][i]))
        precision = cols["geo_precision"][i] if _present(cols["geo_precision"][i]) else (
            "district" if cols["geo_status"][i] == "valid" else None)
        summary = cols["summary_1line"][i] if _present(cols["summary_1line"][i]) else cols["summary"][i]
        markers = cols["rumour_markers"][i]
        action = cols["official_action"][i]
        outlets = list(by_cluster.get(int(cf["cluster_id"].iloc[i]), {}).values()) if crime else [names[i]]
        score, reasons, label = score_incident_v1(
            publisher=cols["publisher"][i] if _present(cols["publisher"][i]) else None,
            region_scoped_feed=bool(cols["region_scoped_feed"][i]) if _present(cols["region_scoped_feed"][i]) else False,
            title=str(cols["title"][i] or ""),
            summary=str(summary) if _present(summary) else "",
            geo_precision=precision,
            place=str(cols["place_name"][i]) if _present(cols["place_name"][i]) else None,
            official_action=str(action) if _present(action) else None,
            rumour_markers=_as_list(markers) if _present(markers) else None,
            independent_outlets=outlets,
        )
        label_out: str | None = label
        if not crime:
            reasons = ["Excluded from the map: not a crime incident in Telangana (score kept for audit)", *reasons]
            label_out = None
        rows.append({
            "reliability_score": score, "reliability_label": label_out, "reliability_reasons": reasons,
            "independent_publishers": len(outlets), "reliability_excluded": not crime,
        })
    return pd.DataFrame(rows, index=df.index)
