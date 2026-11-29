"""Collect crime-related Telangana news from publisher RSS feeds and Google News search feeds."""
from __future__ import annotations

import logging
from urllib.parse import quote_plus

import feedparser
import requests

from backend.ingestion.common import is_relevant, make_record

log = logging.getLogger(__name__)

USER_AGENT = "Mozilla/5.0 (compatible; DatanyxCrimeResearch/0.1; +https://github.com/)"


def google_news(query: str) -> str:
    return f"https://news.google.com/rss/search?q={quote_plus(query)}&hl=en-IN&gl=IN&ceid=IN:en"


# region_scoped=True: the feed only covers Hyderabad/Telangana, so a story counts as local even if the
# title/summary doesn't name a place.
FEEDS = [
    {"name": "The Hindu - Hyderabad", "url": "https://www.thehindu.com/news/cities/Hyderabad/feeder/default.rss", "region_scoped": True},
    {"name": "Times of India - Hyderabad", "url": "https://timesofindia.indiatimes.com/rssfeeds/-2128816011.cms", "region_scoped": True},
    {"name": "New Indian Express - Telangana", "url": "https://www.newindianexpress.com/states/telangana/rssfeed/?id=172&getXmlFeed=true", "region_scoped": True},
    {"name": "Telangana Today", "url": "https://telanganatoday.com/feed", "region_scoped": False},  # also carries national/sport news
    {"name": "Siasat", "url": "https://www.siasat.com/feed/", "region_scoped": False},
    {"name": "Google News - Hyderabad crime", "url": google_news("Hyderabad crime OR police OR arrested"), "region_scoped": False},
    {"name": "Google News - Telangana crime", "url": google_news("Telangana crime OR murder OR fraud OR ganja"), "region_scoped": False},
]


def parse_feed(content: bytes | str, feed: dict) -> list[dict]:
    """Turn raw feed XML into relevant records."""
    parsed = feedparser.parse(content)
    records = []
    for e in parsed.entries:
        url = e.get("link", "")
        if not url:
            continue
        source = feed["name"]
        if "news.google.com" in feed["url"] and e.get("source", {}).get("title"):
            source = f"{e['source']['title']} (via Google News)"
        rec = make_record(
            source_type="rss",
            source_name=source,
            feed_url=feed["url"],
            url=url,
            title=e.get("title", ""),
            summary=e.get("summary", e.get("description", "")),
            published=e.get("published_parsed") or e.get("updated_parsed") or e.get("published", ""),
            region_scoped=feed["region_scoped"],
        )
        if is_relevant(f"{rec['title']}. {rec['summary']}", region_scoped=feed["region_scoped"]):
            records.append(rec)
    return records


def fetch_feed(feed: dict, timeout: int = 30) -> list[dict]:
    try:
        r = requests.get(feed["url"], timeout=timeout, headers={"User-Agent": USER_AGENT})
        r.raise_for_status()
    except requests.RequestException as exc:
        log.warning("RSS %s failed: %s", feed["name"], exc)
        return []
    records = parse_feed(r.content, feed)
    log.info("RSS %-32s %3d relevant", feed["name"], len(records))
    return records


def collect(feeds: list[dict] | None = None) -> list[dict]:
    out = []
    for feed in feeds or FEEDS:
        out.extend(fetch_feed(feed))
    return out
