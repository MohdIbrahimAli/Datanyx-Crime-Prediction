"""Fetch full article text for rows of data/raw/raw_news.csv into data/raw/full_text.jsonl.

    python scripts/fetch_full_text.py                 # every article not yet in full_text.jsonl
    python scripts/fetch_full_text.py --limit 200     # cap this run (newest published first)
    python scripts/fetch_full_text.py --since 2026-11-29T00:00:00Z   # only rows fetched at/after this time

One JSON line per article: article_id, original_url, resolved_url, status, full_text, n_chars, fetched_at.
status: ok | unresolved | fetch_failed | paywalled | empty. Idempotent: ids already in the file are skipped.
Google News links are resolved by (1) following redirects, (2) decoding the base64 article id,
(3) Google's own batchexecute decoder. If all fail the status is "unresolved"; nothing is guessed.
Polite: fixed research user-agent, 15 s timeout, >= 1 s between requests to one host, on-disk cache
(data/raw/_cache/full_text, so a re-run never re-fetches a page).
"""
from __future__ import annotations

import argparse
import base64
import csv
import hashlib
import json
import re
import sys
import time
from pathlib import Path
from urllib.parse import quote, urlsplit

import requests

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from backend.ingestion.common import RAW_NEWS_CSV, now_utc_iso  # noqa: E402

OUT = ROOT / "data" / "raw" / "full_text.jsonl"
CACHE = ROOT / "data" / "raw" / "_cache" / "full_text"
USER_AGENT = "Datanyx-research-bot/0.1"
TIMEOUT = 15
HOST_DELAY_S = 1.0
MIN_CHARS = 200
PAYWALL_RE = re.compile(r"subscribe to (read|continue)|subscribers only|premium (article|content)|sign in to (read|continue)|"
                        r"already a subscriber|unlock this article", re.IGNORECASE)

_session = requests.Session()
_session.headers["User-Agent"] = USER_AGENT
_last_hit: dict[str, float] = {}


def _throttled(method: str, url: str, **kw) -> requests.Response:
    host = urlsplit(url).netloc
    wait = HOST_DELAY_S - (time.monotonic() - _last_hit.get(host, 0))
    if wait > 0:
        time.sleep(wait)
    try:
        return _session.request(method, url, timeout=TIMEOUT, **kw)
    finally:
        _last_hit[host] = time.monotonic()


def is_google_news(url: str) -> bool:
    return urlsplit(url).netloc.endswith("news.google.com")


def _gnews_id(url: str) -> str:
    return urlsplit(url).path.rstrip("/").split("/")[-1]


def decode_gnews_id(article_id: str) -> str | None:
    """Old-style ids embed the publisher URL in base64 (protobuf). Newer 'AU_yq...' ids do not."""
    try:
        raw = base64.urlsafe_b64decode(article_id + "=" * (-len(article_id) % 4))
    except (ValueError, TypeError):
        return None
    if not raw.startswith(b"\x08\x13\x22"):
        return None
    m = re.search(rb"https?://[\x21-\x7e]+", raw)
    return m.group(0).decode("ascii", "ignore") if m else None


def decode_gnews_batchexecute(article_id: str) -> str | None:
    """Ask Google's own endpoint for the target URL (the page carries a signature + timestamp for the id)."""
    page = _throttled("GET", f"https://news.google.com/articles/{article_id}")
    sg = re.search(r'data-n-a-sg="([^"]+)"', page.text)
    ts = re.search(r'data-n-a-ts="([^"]+)"', page.text)
    if not (sg and ts):
        return None
    inner = ('["garturlreq",[["X","X",["X","X"],null,null,1,1,"US:en",null,1,null,null,null,null,null,0,1],'
             f'"X","X",1,[1,1,1],1,1,null,0,0,null,0],"{article_id}",{ts.group(1)},"{sg.group(1)}"]')
    body = "f.req=" + quote(json.dumps([[["Fbv4je", inner, None, "generic"]]]))
    r = _throttled("POST", "https://news.google.com/_/DotsSplashUi/data/batchexecute", data=body,
                   headers={"Content-Type": "application/x-www-form-urlencoded;charset=UTF-8"})
    m = re.search(r'garturlres\\",\\"(https?:[^"\\]+)', r.text)
    return m.group(1).replace("\\u003d", "=").replace("\\u0026", "&") if m else None


def resolve(url: str) -> str | None:
    if not is_google_news(url):
        return url
    try:  # 1. plain HTTP redirects
        r = _throttled("GET", url, allow_redirects=True)
        if not is_google_news(r.url):
            return r.url
    except requests.RequestException:
        pass
    gid = _gnews_id(url)
    found = decode_gnews_id(gid)  # 2. base64 id
    if found:
        return found
    try:  # 3. batchexecute
        return decode_gnews_batchexecute(gid)
    except requests.RequestException:
        return None


def extract(html_text: str, url: str) -> str:
    import trafilatura
    return (trafilatura.extract(html_text, url=url, include_comments=False, include_tables=False,
                                favor_recall=True) or "").strip()


def process(article_id: str, url: str) -> dict:
    rec = {"article_id": article_id, "original_url": url, "resolved_url": "", "status": "", "full_text": "",
           "n_chars": 0, "fetched_at": now_utc_iso()}
    cache_file = CACHE / f"{hashlib.sha1(url.encode()).hexdigest()}.json"
    if cache_file.exists():
        cached = json.loads(cache_file.read_text(encoding="utf-8"))
        return {**rec, **{k: cached[k] for k in ("resolved_url", "status", "full_text", "n_chars")}}
    resolved = resolve(url)
    if not resolved:
        rec["status"] = "unresolved"
    else:
        rec["resolved_url"] = resolved
        try:
            r = _throttled("GET", resolved, allow_redirects=True)
            if r.status_code in (401, 402):
                rec["status"] = "paywalled"
            elif r.status_code != 200:
                rec["status"] = "fetch_failed"
            else:
                text = extract(r.text, resolved)
                rec["full_text"], rec["n_chars"] = text, len(text)
                if len(text) >= MIN_CHARS:
                    rec["status"] = "ok"
                elif PAYWALL_RE.search(r.text):
                    rec["status"] = "paywalled"
                else:
                    rec["status"] = "empty"
        except requests.RequestException:
            rec["status"] = "fetch_failed"
    CACHE.mkdir(parents=True, exist_ok=True)
    cache_file.write_text(json.dumps({k: rec[k] for k in ("resolved_url", "status", "full_text", "n_chars")}),
                          encoding="utf-8")
    return rec


def done_ids() -> set[str]:
    if not OUT.exists():
        return set()
    ids = set()
    for line in OUT.read_text(encoding="utf-8").splitlines():
        try:
            ids.add(json.loads(line)["article_id"])
        except (ValueError, KeyError):
            pass
    return ids


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--limit", type=int, default=0, help="max articles this run (0 = all)")
    ap.add_argument("--since", default="", help="only rows with fetched_at >= this ISO time")
    args = ap.parse_args()
    with RAW_NEWS_CSV.open(newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    seen = done_ids()
    todo = [r for r in rows if r["article_id"] not in seen and (not args.since or r["fetched_at"] >= args.since)]
    todo.sort(key=lambda r: r["published_at"], reverse=True)
    if args.limit:
        todo = todo[: args.limit]
    print(f"{len(rows)} rows, {len(seen)} already done, {len(todo)} to fetch", flush=True)
    counts: dict[str, int] = {}
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with OUT.open("a", encoding="utf-8") as out:
        for i, r in enumerate(todo, 1):
            rec = process(r["article_id"], r["url"])
            out.write(json.dumps(rec, ensure_ascii=False) + "\n")
            out.flush()
            counts[rec["status"]] = counts.get(rec["status"], 0) + 1
            if i % 25 == 0 or i == len(todo):
                print(f"{i}/{len(todo)} {counts}", flush=True)
    print("this run:", counts)


if __name__ == "__main__":
    main()
