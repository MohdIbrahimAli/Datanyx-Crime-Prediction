"""Shared pieces of news ingestion: record schema, relevance filters, URL normalisation, CSV store."""
from __future__ import annotations

import csv
import hashlib
import html
import re
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

ROOT = Path(__file__).resolve().parents[2]
RAW_NEWS_CSV = ROOT / "data" / "raw" / "raw_news.csv"

COLUMNS = [
    "article_id",       # sha1 of the normalised URL (first 16 hex chars)
    "source_type",      # rss | gdelt
    "source_name",      # publisher / feed name
    "feed_url",         # feed or API query the record came from
    "url",
    "title",
    "summary",          # plain-text summary from the feed (empty for GDELT)
    "published_at",     # ISO-8601 UTC
    "fetched_at",       # ISO-8601 UTC
    "language",
    "crime_keywords",   # '|'-joined crime terms found in title+summary
    "locations",        # '|'-joined Telangana places found in title+summary
    "region_scoped_feed",  # True when the feed itself only covers Telangana/Hyderabad
]

# Crime terms. Deliberately specific: bare "police", "held" or "attack" match too much politics/sport.
CRIME_TERMS = [
    "murder", "murdered", "killed", "hacked to death", "stabbed", "stabbing", "shot dead", "homicide",
    "robbery", "robbed", "chain snatching", "chain snatcher", "snatched", "theft", "stolen", "burglary",
    "house break-in", "break-in", "dacoity", "loot", "looted",
    "rape", "raped", "gang-rape", "sexual assault", "sexually assaulted", "molest", "molested", "molestation",
    "harassment", "harassed", "stalking", "pocso", "eve-teasing",
    "kidnap", "kidnapped", "kidnapping", "abduct", "abducted", "abduction", "trafficking", "missing",
    "assault", "assaulted", "attacked", "extortion", "blackmail", "threatened",
    "fraud", "cheating", "cheated", "duped", "scam", "swindled", "cyber crime", "cybercrime", "cyber fraud",
    "online fraud", "digital arrest", "investment fraud", "loan app", "upi fraud", "otp fraud", "phishing",
    "ganja", "drugs", "drug peddler", "narcotics", "ndps", "mdma", "heroin", "cocaine", "opium", "hashish",
    "smuggling", "smuggled", "seized", "contraband",
    "arrested", "arrest", "nabbed", "apprehended", "booked", "fir", "case registered", "remanded",
    "dowry", "acid attack", "domestic violence", "rowdy-sheeter", "rowdy sheeter", "gang war", "riot", "rioting",
    "communal clash", "betting", "gambling", "illicit liquor", "illegal liquor", "counterfeit", "fake currency",
    "poaching", "land grabbing", "land grab", "bribe", "acb", "custodial", "encounter", "honour killing",
]

# Telangana districts, police commissionerates and frequently reported Hyderabad localities.
TELANGANA_PLACES = [
    "Telangana", "Hyderabad", "Secunderabad", "Cyberabad", "Rachakonda", "Ramagundam",
    "Adilabad", "Bhadradri Kothagudem", "Kothagudem", "Jagitial", "Jagtial", "Jayashankar Bhupalpally",
    "Bhupalpally", "Jogulamba Gadwal", "Gadwal", "Kamareddy", "Karimnagar", "Khammam", "Kumuram Bheem Asifabad",
    "Asifabad", "Mahabubabad", "Mahabubnagar", "Mahbubnagar", "Mancherial", "Medak", "Medchal", "Malkajgiri",
    "Mulugu", "Nagarkurnool", "Nalgonda", "Narayanpet", "Nirmal", "Nizamabad", "Peddapalli", "Rajanna Sircilla",
    "Sircilla", "Ranga Reddy", "Rangareddy", "Sangareddy", "Siddipet", "Suryapet", "Vikarabad", "Wanaparthy",
    "Warangal", "Hanamkonda", "Kazipet", "Yadadri Bhuvanagiri", "Bhuvanagiri", "Yadadri", "Miryalaguda",
    "Kodad", "Bodhan", "Mancherial", "Bellampalli", "Zaheerabad", "Shadnagar",
    # Hyderabad metro localities
    "Gachibowli", "Madhapur", "HITEC City", "Kondapur", "Kukatpally", "Miyapur", "Chandanagar", "KPHB",
    "Banjara Hills", "Jubilee Hills", "Ameerpet", "Begumpet", "Punjagutta", "Somajiguda", "Charminar",
    "Old City", "Falaknuma", "Chandrayangutta", "Santoshnagar", "Malakpet", "Dilsukhnagar", "LB Nagar",
    "L.B. Nagar", "Vanasthalipuram", "Hayathnagar", "Uppal", "Nacharam", "Ghatkesar", "Kompally",
    "Alwal", "Bowenpally", "Tarnaka", "Habsiguda", "Musheerabad", "Abids", "Koti", "Nampally", "Mehdipatnam",
    "Tolichowki", "Golconda", "Langar Houz", "Attapur", "Rajendranagar", "Shamshabad", "Narsingi",
    "Manikonda", "Kokapet", "Nanakramguda", "Financial District", "Patancheru", "Bachupally", "Nizampet",
    "Quthbullapur", "Jeedimetla", "Balanagar", "Sanathnagar", "Erragadda", "Borabanda", "Moosapet",
    "Sainikpuri", "ECIL", "Kushaiguda", "Saroornagar", "Meerpet", "Pahadishareef", "Shamirpet",
    "Keesara", "Ibrahimpatnam", "Chevella", "Maheshwaram", "Tukkuguda", "Amberpet", "Chikkadpally",
    "Narayanguda", "Himayatnagar", "Basheerbagh", "Lakdikapul", "Khairatabad", "Saifabad", "Marredpally",
    "Trimulgherry", "Bolarum", "Lalaguda", "Chilkalguda", "Gopalapuram", "Kachiguda", "Bahadurpura",
    "Kalapathar", "Dabeerpura", "Mirchowk", "Hussaini Alam", "Shalibanda", "Kamatipura", "Chatrinaka",
    "Reinbazar", "Asifnagar", "Humayun Nagar", "Masab Tank", "Film Nagar", "Raidurg", "Serilingampally",
    "Lingampally", "Bachupalli", "Dundigal", "Bollaram", "Pet Basheerabad", "Jawaharnagar",
]
TELANGANA_PLACES = list(dict.fromkeys(TELANGANA_PLACES))  # de-duplicate, keep order


def _terms_regex(terms: list[str]) -> re.Pattern:
    alts = sorted((re.escape(t).replace(r"\ ", r"[\s-]+").replace(r"\-", r"[\s-]?") for t in terms), key=len, reverse=True)
    return re.compile(r"(?<![A-Za-z])(" + "|".join(alts) + r")(?![A-Za-z])", re.IGNORECASE)


CRIME_RE = _terms_regex(CRIME_TERMS)
PLACE_RE = _terms_regex(TELANGANA_PLACES)


def _key(s: str) -> str:
    return re.sub(r"[\s-]+", "", s.lower())


_CRIME_CANON = {_key(t): t for t in CRIME_TERMS}
_PLACE_CANON = {_key(p): p for p in TELANGANA_PLACES}


def _canonical_matches(rx: re.Pattern, canon: dict, text: str) -> list[str]:
    return list(dict.fromkeys(canon.get(_key(m.group(1)), m.group(1)) for m in rx.finditer(text or "")))


# Phrases that contain a crime word but aren't about crime.
NOT_CRIME_RE = re.compile(r"cardiac arrest|heart attack|panic attack|missing out|missed|house arrest of (the )?ball",
                          re.IGNORECASE)


def find_crime_terms(text: str) -> list[str]:
    return _canonical_matches(CRIME_RE, _CRIME_CANON, NOT_CRIME_RE.sub(" ", text or ""))


def find_places(text: str) -> list[str]:
    return _canonical_matches(PLACE_RE, _PLACE_CANON, text)


def is_relevant(text: str, region_scoped: bool = False) -> bool:
    """Crime-related AND about Telangana (a Telangana-only feed counts as being about Telangana)."""
    return bool(find_crime_terms(text)) and (region_scoped or bool(find_places(text)))


# Publisher boilerplate appended to every summary (it names "Hyderabad", which would make any story look local).
BOILERPLATE_RE = re.compile(r"(…|\.\.\.)?\s*(Get the latest updates in .*|The post .* appeared first on .*)$",
                            re.IGNORECASE | re.DOTALL)


def clean_html(text: str) -> str:
    text = re.sub(r"<[^>]+>", " ", text or "")
    text = re.sub(r"\s+", " ", html.unescape(text)).strip()
    return BOILERPLATE_RE.sub("", text).strip()


def is_recent(record: dict, max_age_days: int) -> bool:
    """Undated records are kept (the extractor can date them from the text)."""
    if not record.get("published_at"):
        return True
    published = datetime.strptime(record["published_at"], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
    return (datetime.now(timezone.utc) - published).days <= max_age_days


_TRACKING = re.compile(r"^(utm_|fbclid|gclid|ref$|ref_|cmpid|from$|ocid)", re.IGNORECASE)


def normalize_url(url: str) -> str:
    parts = urlsplit((url or "").strip())
    query = urlencode([(k, v) for k, v in parse_qsl(parts.query) if not _TRACKING.match(k)])
    path = parts.path.rstrip("/") or "/"
    return urlunsplit((parts.scheme.lower() or "https", parts.netloc.lower().removeprefix("www."), path, query, ""))


def article_id(url: str) -> str:
    return hashlib.sha1(normalize_url(url).encode("utf-8")).hexdigest()[:16]


def title_key(title: str) -> str:
    """Normalised title used to skip the same story re-surfaced by an aggregator (e.g. 'Title - Publisher')."""
    t = re.sub(r"\s+[-|–]\s+[^-|–]{1,60}$", "", (title or "").strip())
    return re.sub(r"[^a-z0-9]+", " ", t.lower()).strip()


def to_utc_iso(value) -> str:
    """Accepts a datetime, RFC-822 string, ISO string or time.struct_time; returns ISO-8601 UTC ('' if unknown)."""
    if not value:
        return ""
    try:
        if isinstance(value, datetime):
            dt = value
        elif hasattr(value, "tm_year"):
            dt = datetime(*value[:6], tzinfo=timezone.utc)
        else:
            s = str(value).strip()
            try:
                dt = parsedate_to_datetime(s)
            except (TypeError, ValueError):
                dt = datetime.fromisoformat(s.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    except (TypeError, ValueError, OverflowError):
        return ""


def now_utc_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def make_record(*, source_type: str, source_name: str, feed_url: str, url: str, title: str, summary: str = "",
                published=None, language: str = "English", region_scoped: bool = False) -> dict:
    title, summary = clean_html(title), clean_html(summary)
    text = f"{title}. {summary}"
    return {
        "article_id": article_id(url),
        "source_type": source_type,
        "source_name": source_name,
        "feed_url": feed_url,
        "url": url,
        "title": title,
        "summary": summary,
        "published_at": to_utc_iso(published),
        "fetched_at": now_utc_iso(),
        "language": language,
        "crime_keywords": "|".join(find_crime_terms(text)),
        "locations": "|".join(find_places(text)),
        "region_scoped_feed": region_scoped,
    }


def load_existing(path: Path = RAW_NEWS_CSV) -> tuple[set[str], set[str]]:
    """Article ids and title keys already stored."""
    ids, titles = set(), set()
    if path.exists() and path.stat().st_size > 0:
        with path.open(newline="", encoding="utf-8") as f:
            for row in csv.DictReader(f):
                ids.add(row["article_id"])
                titles.add(title_key(row["title"]))
    return ids, titles


def append_new(records: list[dict], path: Path = RAW_NEWS_CSV) -> int:
    """Append records not already stored (by article id or identical title). Returns number written."""
    ids, titles = load_existing(path)
    new = []
    for r in records:
        tk = title_key(r["title"])
        if r["article_id"] in ids or (tk and tk in titles):
            continue
        ids.add(r["article_id"])
        titles.add(tk)
        new.append(r)
    if not new:
        return 0
    path.parent.mkdir(parents=True, exist_ok=True)
    write_header = not path.exists() or path.stat().st_size == 0
    with path.open("a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=COLUMNS)
        if write_header:
            w.writeheader()
        w.writerows({k: r.get(k, "") for k in COLUMNS} for r in new)
    return len(new)
