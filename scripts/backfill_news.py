"""Backfill historical crime news (2024-01 .. current month) into data/raw/raw_news.csv. Append-only.

    python scripts/backfill_news.py                       # Google News RSS, month by month, + GDELT recent window
    python scripts/backfill_news.py --start 2025-06 --end 2025-08 --no-gdelt
    python scripts/backfill_news.py --no-google           # GDELT only

Google News RSS search honours `after:YYYY-MM-DD before:YYYY-MM-DD`, but returns at most ~100 items per request
(often fewer) and has no paging. When a window returns >= CAP items and still yields new rows, it is split into smaller windows
(halves, down to 4 days). A window with 0 new rows is not split further. Rows are filtered with the same
rules as the live scheduler (backend.ingestion.common) EXCEPT the 30-day max-age filter, and dedupe through
append_new. They are marked source_type = "rss_backfill" / "gdelt_backfill".
GDELT DOC only serves roughly the last 3 months, so it only covers the most recent window.
Polite: >= 2 s between Google requests, 429/503 backed off, run aborts after repeated blocks.
Writes data/raw/backfill_months.csv (per-month fetched / kept / new, per source) as it goes.
"""
from __future__ import annotations

import argparse
import csv
import logging
import sys
import time
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import quote_plus

import feedparser
import requests

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from backend.ingestion import gdelt, rss  # noqa: E402
from backend.ingestion.common import RAW_NEWS_CSV, append_new  # noqa: E402

log = logging.getLogger("backfill")
LOG_CSV = ROOT / "data" / "raw" / "backfill_months.csv"
USER_AGENT = rss.USER_AGENT
SPACING_S = 2.0
CAP = 40            # Google truncates unevenly (often well under 100); a result this large is split
MIN_WINDOW_DAYS = 4
MAX_CONSECUTIVE_BLOCKS = 6

QUERIES = [
    "Hyderabad crime OR police OR arrested",
    "Telangana crime OR murder OR fraud OR ganja OR NDPS",
    "Cyberabad police",
    "Rachakonda police",
    "Warangal police",
    "cyber fraud Hyderabad",
    "ganja seized Telangana",
    "chain snatching Hyderabad",
    "POCSO Telangana",
    "Hyderabad murder",
    "Hyderabad theft OR robbery",
    "Hyderabad drugs arrested",
    "Telangana rape OR molestation",
    "Telangana police case registered",
]


class Blocked(Exception):
    pass


_last = 0.0
_blocks = 0


def fetch_window(query: str, start: date, end: date) -> bytes | None:
    """One Google News RSS request for [start, end). Returns None on a hard failure."""
    global _last, _blocks
    q = f"{query} after:{start.isoformat()} before:{end.isoformat()}"
    url = f"https://news.google.com/rss/search?q={quote_plus(q)}&hl=en-IN&gl=IN&ceid=IN:en"
    for attempt in range(1, 4):
        wait = SPACING_S - (time.monotonic() - _last)
        if wait > 0:
            time.sleep(wait)
        try:
            r = requests.get(url, timeout=30, headers={"User-Agent": USER_AGENT})
        except requests.RequestException as exc:
            _last = time.monotonic()
            log.warning("request error (%s) attempt %d", exc, attempt)
            time.sleep(10 * attempt)
            continue
        _last = time.monotonic()
        if r.status_code == 200:
            _blocks = 0
            return r.content
        log.warning("HTTP %d for %r %s..%s (attempt %d)", r.status_code, query, start, end, attempt)
        if r.status_code in (429, 503):
            time.sleep(30 * 2 ** (attempt - 1))
        else:
            break
    _blocks += 1
    if _blocks >= MAX_CONSECUTIVE_BLOCKS:
        raise Blocked(f"{_blocks} consecutive failed windows; Google News is blocking or down")
    return None


def run_window(query: str, start: date, end: date, stats: dict) -> None:
    content = fetch_window(query, start, end)
    if content is None:
        stats["failed_requests"] += 1
        return
    fetched = len(feedparser.parse(content).entries)
    feed = {"name": f"Google News - {query}", "url": f"gnews-backfill:{query} after:{start} before:{end}",
            "region_scoped": False}
    recs = rss.parse_feed(content, feed)
    for r in recs:
        r["source_type"] = "rss_backfill"
    new = append_new(recs)
    stats["requests"] += 1
    stats["fetched"] += fetched
    stats["kept"] += len(recs)
    stats["new"] += new
    log.info("  %s..%s %-45s fetched %3d kept %3d new %3d", start, end, query[:45], fetched, len(recs), new)
    if fetched >= CAP and new > 0 and (end - start).days > MIN_WINDOW_DAYS * 2:
        mid = start + (end - start) / 2
        stats["splits"] += 1
        run_window(query, start, mid, stats)
        run_window(query, mid, end, stats)


def months(start: str, end: str):
    y, m = map(int, start.split("-"))
    ey, em = map(int, end.split("-"))
    while (y, m) <= (ey, em):
        first = date(y, m, 1)
        nxt = date(y + (m == 12), m % 12 + 1, 1)
        yield first, nxt
        y, m = nxt.year, nxt.month


def write_log(rows: list[dict]) -> None:
    cols = ["month", "source", "requests", "failed_requests", "splits", "fetched", "kept", "new"]
    with LOG_CSV.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        w.writerows(rows)


def gdelt_backfill(days: int, rows: list[dict]) -> None:
    """GDELT DOC with explicit start/end datetimes, 7-day windows, over its supported (~3 month) range."""
    end = datetime.now(timezone.utc)
    start = end - timedelta(days=days)
    fmt = "%Y%m%d%H%M%S"
    stats_by_month: dict[str, dict] = defaultdict(lambda: defaultdict(int))
    w_start = start
    while w_start < end:
        w_end = min(w_start + timedelta(days=7), end)
        for q in gdelt.QUERIES:
            params = {"query": q, "mode": "artlist", "format": "json", "maxrecords": 250, "sort": "datedesc",
                      "startdatetime": w_start.strftime(fmt), "enddatetime": w_end.strftime(fmt)}
            payload, status = None, None
            for attempt in range(1, gdelt.RETRIES + 1):
                try:
                    r = requests.get(gdelt.API, params=params, timeout=60, headers={"User-Agent": "Mozilla/5.0"})
                except requests.RequestException as exc:
                    log.warning("GDELT %r attempt %d failed: %s", q, attempt, exc)
                else:
                    status = r.status_code
                    if r.status_code == 200 and r.text.lstrip().startswith("{"):
                        payload = r.json()
                        break
                    if r.status_code == 200:
                        payload = {}
                        break
                    log.info("GDELT %r attempt %d: HTTP %d", q, attempt, r.status_code)
                time.sleep(gdelt.SPACING_S * attempt * 2)
            month = w_start.strftime("%Y-%m")
            s = stats_by_month[month]
            if payload is None:
                s["failed_requests"] += 1
            else:
                recs = gdelt.parse_articles(payload, q)
                for rec in recs:
                    rec["source_type"] = "gdelt_backfill"
                s["requests"] += 1
                s["fetched"] += len(payload.get("articles", []))
                s["kept"] += len(recs)
                s["new"] += append_new(recs)
                log.info("GDELT %s %-40r fetched %3d kept %3d", w_start.date(), q, len(payload.get("articles", [])), len(recs))
            time.sleep(gdelt.SPACING_S)
        w_start = w_end
    for month, s in sorted(stats_by_month.items()):
        rows.append({"month": month, "source": "gdelt", "requests": s["requests"], "failed_requests": s["failed_requests"],
                     "splits": 0, "fetched": s["fetched"], "kept": s["kept"], "new": s["new"]})


def main() -> None:
    now = datetime.now(timezone.utc)
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--start", default="2024-01", help="first month YYYY-MM")
    ap.add_argument("--end", default=now.strftime("%Y-%m"), help="last month YYYY-MM (default: current)")
    ap.add_argument("--no-google", action="store_true")
    ap.add_argument("--no-gdelt", action="store_true")
    ap.add_argument("--gdelt-days", type=int, default=85, help="GDELT look-back (its API supports ~3 months)")
    args = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

    rows: list[dict] = []
    try:
        if not args.no_google:
            for first, nxt in months(args.start, args.end):
                stats: dict = defaultdict(int)
                for q in QUERIES:
                    run_window(q, first, nxt, stats)
                log.info("%s: fetched %d, kept %d, new %d", first.strftime("%Y-%m"), stats["fetched"], stats["kept"], stats["new"])
                rows.append({"month": first.strftime("%Y-%m"), "source": "google_news", **{k: stats[k] for k in
                            ("requests", "failed_requests", "splits", "fetched", "kept", "new")}})
                write_log(rows)
        if not args.no_gdelt:
            gdelt_backfill(args.gdelt_days, rows)
    except Blocked as exc:
        log.error("ABORTED: %s", exc)
    finally:
        write_log(rows)
    total = sum(r["new"] for r in rows)
    log.info("done: %d new rows appended to %s", total, RAW_NEWS_CSV)


if __name__ == "__main__":
    main()
