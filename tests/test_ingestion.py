"""Offline tests for news ingestion (no network)."""
import csv

from backend.ingestion import gdelt, rss
from backend.ingestion.common import (
    append_new, article_id, find_crime_terms, find_places, is_relevant, make_record, normalize_url, title_key,
    to_utc_iso,
)

RSS_XML = """<?xml version="1.0"?><rss version="2.0"><channel><title>t</title>
<item><title>Man stabbed to death in Kukatpally</title><link>https://example.com/a?utm_source=x</link>
<description>&lt;p&gt;Police registered a case of murder.&lt;/p&gt;</description>
<pubDate>Sat, 28 Nov 2026 10:00:00 +0530</pubDate></item>
<item><title>India win cricket series</title><link>https://example.com/b</link>
<description>Great match.</description><pubDate>Sat, 28 Nov 2026 09:00:00 +0000</pubDate></item>
<item><title>Ganja worth Rs 2 lakh seized, two arrested</title><link>https://example.com/c</link>
<description>Excise officials acted on a tip-off.</description><pubDate>Sat, 28 Nov 2026 08:00:00 +0000</pubDate></item>
</channel></rss>"""


def test_crime_and_place_matching():
    assert "murder" in find_crime_terms("Youth murdered? No - a murder case in LB Nagar")
    assert "chain snatching" in find_crime_terms("Chain-snatching cases rise")
    assert find_places("Two held in L.B. Nagar and Gachibowli") == ["L.B. Nagar", "Gachibowli"]
    assert find_places("Firm in Telangana") == ["Telangana"]
    assert find_crime_terms("Holiday held for festival; heart attack awareness") == []
    assert find_crime_terms("first meeting") == []  # 'fir' must not match inside words


def test_is_relevant():
    assert is_relevant("Woman cheated of Rs 10 lakh in Cyberabad")
    assert not is_relevant("Woman cheated of Rs 10 lakh in Mumbai")
    assert is_relevant("Woman cheated of Rs 10 lakh", region_scoped=True)
    assert not is_relevant("New flyover opened in Hyderabad")


def test_url_normalisation_and_ids():
    a = "https://www.Example.com/story/?utm_source=tw&id=5#top"
    b = "https://example.com/story?id=5"
    assert normalize_url(a) == normalize_url(b) == "https://example.com/story?id=5"
    assert article_id(a) == article_id(b)


def test_title_key_strips_publisher_suffix():
    assert title_key("Man held for fraud - The Hindu") == title_key("Man held for fraud")


def test_to_utc_iso():
    assert to_utc_iso("Sat, 28 Nov 2026 10:00:00 +0530") == "2026-11-28T04:30:00Z"
    assert to_utc_iso("2026-11-28T17:06:01+05:30") == "2026-11-28T11:36:01Z"
    assert to_utc_iso("not a date") == ""


def test_parse_rss_filters_and_cleans():
    recs = rss.parse_feed(RSS_XML, {"name": "Test", "url": "https://example.com/feed", "region_scoped": True})
    titles = [r["title"] for r in recs]
    assert titles == ["Man stabbed to death in Kukatpally", "Ganja worth Rs 2 lakh seized, two arrested"]
    first = recs[0]
    assert first["summary"] == "Police registered a case of murder."
    assert first["published_at"] == "2026-11-28T04:30:00Z"
    assert first["locations"] == "Kukatpally"
    assert "stabbed" in first["crime_keywords"].split("|")


def test_parse_gdelt():
    payload = {"articles": [
        {"url": "https://x.in/1", "title": "Hyderabad: two arrested in Rs 484 cr racket", "seendate": "20261128T104500Z",
         "domain": "x.in", "language": "English"},
        {"url": "https://x.in/2", "title": "Hyderabad weather today", "seendate": "20261128T104500Z",
         "domain": "x.in", "language": "English"},
        {"url": "https://x.in/3", "title": "హైదరాబాద్ arrested", "seendate": "20261128T104500Z",
         "domain": "x.in", "language": "Telugu"},
    ]}
    recs = gdelt.parse_articles(payload, "q")
    assert [r["url"] for r in recs] == ["https://x.in/1"]
    assert recs[0]["published_at"] == "2026-11-28T10:45:00Z"
    assert recs[0]["source_type"] == "gdelt"


def test_append_new_dedupes(tmp_path):
    path = tmp_path / "raw.csv"
    path.write_text("")  # mimics the empty tracked file
    r1 = make_record(source_type="rss", source_name="A", feed_url="f", url="https://a.com/1",
                     title="Man arrested in Hyderabad for theft", summary="")
    r2 = make_record(source_type="rss", source_name="B (via Google News)", feed_url="f", url="https://news.google.com/x",
                     title="Man arrested in Hyderabad for theft - A", summary="")
    r3 = make_record(source_type="rss", source_name="A", feed_url="f", url="https://a.com/2",
                     title="Robbery in Uppal", summary="")
    assert append_new([r1, r2], path) == 1          # r2 is the same story re-surfaced
    assert append_new([r1, r3], path) == 1          # r1 already stored
    rows = list(csv.DictReader(path.open(encoding="utf-8")))
    assert [r["title"] for r in rows] == ["Man arrested in Hyderabad for theft", "Robbery in Uppal"]


def test_noise_phrases_and_boilerplate():
    assert find_crime_terms("declared brain-dead following a cardiac arrest") == []
    rec = make_record(source_type="rss", source_name="Siasat", feed_url="f", url="https://s.com/1",
                      title="Workers assaulted at Chikkamagaluru estate",
                      summary="Allegations of assault … Get the latest updates in Hyderabad City News, Technology")
    assert rec["locations"] == ""
    assert not is_relevant(f"{rec['title']}. {rec['summary']}")


def test_is_recent():
    from backend.ingestion.common import is_recent, now_utc_iso
    assert is_recent({"published_at": now_utc_iso()}, 30)
    assert not is_recent({"published_at": "2017-12-13T08:00:00Z"}, 30)
    assert is_recent({"published_at": ""}, 30)
