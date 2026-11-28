"""Transparent rule-based reliability scoring for news incidents (ADR 0003)."""
from __future__ import annotations

import re
from collections.abc import Iterable

import pandas as pd

from backend.nlp.deduplication import title_similarity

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
    """True for the established outlets listed in ADR 0003."""
    return normalise_publisher(name) in ESTABLISHED_PUBLISHERS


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
