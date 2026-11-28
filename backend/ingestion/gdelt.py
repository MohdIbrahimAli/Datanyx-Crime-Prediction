"""Collect Telangana crime news from the GDELT DOC 2.0 API (free, no key).

GDELT allows roughly one request per 5 seconds per IP and often answers 429 even when spaced out,
so this collector is best-effort: requests are spaced, 429s are retried with back-off, and failures
are logged without stopping the run.
"""
from __future__ import annotations

import logging
import time
from datetime import datetime, timezone

import requests

from backend.ingestion.common import is_relevant, make_record

log = logging.getLogger(__name__)

API = "https://api.gdeltproject.org/api/v2/doc/doc"
# Short queries: long OR-chains get rate-limited much more often.
QUERIES = [
    "(Hyderabad OR Telangana) police arrested",
    "(Hyderabad OR Telangana) murder",
    "(Hyderabad OR Cyberabad) fraud",
    "Telangana ganja",
]
SPACING_S = 12
RETRIES = 3


def parse_articles(payload: dict, query: str) -> list[dict]:
    records = []
    for a in payload.get("articles", []):
        if a.get("language", "English") != "English":
            continue
        seen = a.get("seendate", "")
        try:
            published = datetime.strptime(seen, "%Y%m%dT%H%M%SZ").replace(tzinfo=timezone.utc)
        except ValueError:
            published = None
        rec = make_record(
            source_type="gdelt",
            source_name=a.get("domain", ""),
            feed_url=f"{API}?query={query}",
            url=a.get("url", ""),
            title=a.get("title", ""),
            published=published,
            language=a.get("language", "English"),
        )
        if rec["url"] and is_relevant(rec["title"]):
            records.append(rec)
    return records


def fetch_query(query: str, timespan: str = "1d", max_records: int = 75) -> list[dict]:
    params = {"query": query, "mode": "artlist", "format": "json", "maxrecords": max_records,
              "timespan": timespan, "sort": "datedesc"}
    for attempt in range(1, RETRIES + 1):
        try:
            r = requests.get(API, params=params, timeout=60, headers={"User-Agent": "Mozilla/5.0"})
        except requests.RequestException as exc:
            log.warning("GDELT %r attempt %d failed: %s", query, attempt, exc)
        else:
            if r.status_code == 200 and r.text.lstrip().startswith("{"):
                return parse_articles(r.json(), query)
            if r.status_code == 200:  # empty result comes back as non-JSON text
                return []
            log.info("GDELT %r attempt %d: HTTP %d", query, attempt, r.status_code)
        time.sleep(SPACING_S * attempt * 2)
    log.warning("GDELT %r gave up after %d attempts", query, RETRIES)
    return []


def collect(timespan: str = "1d", queries: list[str] | None = None) -> list[dict]:
    out = []
    for i, q in enumerate(queries or QUERIES):
        if i:
            time.sleep(SPACING_S)
        recs = fetch_query(q, timespan=timespan)
        log.info("GDELT %-40r %3d relevant", q, len(recs))
        out.extend(recs)
    return out
