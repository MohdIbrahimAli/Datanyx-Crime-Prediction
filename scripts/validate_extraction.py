"""Build extraction input batches, validate LLM extraction output, and merge accepted records.

Schema and rules: docs/extraction-schema.md. Protocol: .claude/skills/run-extraction-batch/SKILL.md.

Usage (from the repo root):
    python scripts/validate_extraction.py batches [--size 25]
    python scripts/validate_extraction.py validate data/processed/extracted/batches/batch_001.jsonl [...]
    python scripts/validate_extraction.py merge data/processed/extracted/batches/batch_*.jsonl

`validate` exits 1 if any record is rejected. `merge` validates, upserts the accepted records into
incidents.jsonl, appends rejects to failed.jsonl, and writes validation_report.json.
"""
from __future__ import annotations

import argparse
import csv
import glob
import json
import re
import sys
import unicodedata
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
RAW_NEWS = ROOT / "data" / "raw" / "raw_news.csv"
FULL_TEXT = ROOT / "data" / "raw" / "full_text.jsonl"
INPUT_DIR = ROOT / "data" / "processed" / "extraction_input"
OUT_DIR = ROOT / "data" / "processed" / "extracted"
BATCH_OUT_DIR = OUT_DIR / "batches"
INCIDENTS = OUT_DIR / "incidents.jsonl"
FAILED = OUT_DIR / "failed.jsonl"
REPORT = OUT_DIR / "validation_report.json"

ALLOWED_CATEGORIES = {
    "Violent & bodily harm", "Sexual offences", "Domestic & dowry", "Property crime",
    "Economic, fraud & organised", "Cyber crime", "Narcotics & excise", "Public order & security",
    "Crimes against SC/ST", "Negligence & traffic", "Other / regulatory", "Unclassified",
}
DATE_PRECISION = {"day", "month", "relative", "unknown"}
OFFICIAL_ACTION = {"arrested", "booked", "fir", "seized", "remanded", "convicted", "none"}
REQUIRED = {
    "article_id": str, "is_crime_incident": bool, "not_crime_reason": (str, type(None)),
    "in_telangana": bool, "crime_category": (str, type(None)), "crime_subtype": (str, type(None)),
    "summary_1line": (str, type(None)), "locality": (str, type(None)),
    "district_or_city": (str, type(None)), "police_unit_guess": (str, type(None)),
    "incident_date": (str, type(None)), "date_precision": str, "official_action": str,
    "rumour_markers": list, "confidence": (int, float), "evidence": dict,
}
EVIDENCE_KEYS = ("crime", "location", "date")
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
QUOTES = str.maketrans({"‘": "'", "’": "'", "“": '"', "”": '"', "′": "'"})


def norm(text: str) -> str:
    """Normalise for the verbatim check: NFKC, straight quotes, collapsed whitespace."""
    text = unicodedata.normalize("NFKC", text or "").translate(QUOTES)
    return re.sub(r"\s+", " ", text).strip()


def article_text(article: dict[str, Any]) -> str:
    parts = [article.get("title") or "", article.get("summary") or "", article.get("full_text") or ""]
    return "\n".join(parts)


# ---------------------------------------------------------------- inputs

def load_full_text(path: Path = FULL_TEXT) -> dict[str, str]:
    if not path.exists():
        return {}
    out: dict[str, str] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        row = json.loads(line)
        if row.get("status") == "ok" and row.get("full_text"):
            out[str(row["article_id"])] = row["full_text"]
    return out


def load_articles_from_csv(path: Path = RAW_NEWS) -> list[dict[str, Any]]:
    with path.open(encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh))


def build_batches(size: int = 25, only_new: bool = True) -> list[Path]:
    """Write extraction_input/batch_NNN.jsonl files for articles not yet in incidents.jsonl."""
    done = set(load_jsonl_by_id(INCIDENTS)) if only_new else set()
    full = load_full_text()
    rows = [r for r in load_articles_from_csv() if r["article_id"] not in done]
    INPUT_DIR.mkdir(parents=True, exist_ok=True)
    existing = sorted(INPUT_DIR.glob("batch_*.jsonl"))
    start = len(existing) + 1
    written: list[Path] = []
    for i in range(0, len(rows), size):
        path = INPUT_DIR / f"batch_{start + i // size:03d}.jsonl"
        with path.open("w", encoding="utf-8") as fh:
            for r in rows[i:i + size]:
                rec = {
                    "article_id": r["article_id"], "title": r.get("title") or "",
                    "summary": r.get("summary") or "", "full_text": full.get(r["article_id"], ""),
                    "source_name": r.get("source_name") or "", "url": r.get("url") or "",
                    "published_at": r.get("published_at") or None,
                }
                fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
        written.append(path)
    return written


def load_inputs() -> dict[str, dict[str, Any]]:
    """All articles exactly as given to the extractor, keyed by article_id."""
    out: dict[str, dict[str, Any]] = {}
    for path in sorted(INPUT_DIR.glob("batch_*.jsonl")):
        for line in path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                rec = json.loads(line)
                rec["_batch"] = path.stem
                out[rec["article_id"]] = rec
    return out


def load_jsonl_by_id(path: Path) -> dict[str, dict[str, Any]]:
    if not path.exists():
        return {}
    out: dict[str, dict[str, Any]] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            rec = json.loads(line)
            out[rec["article_id"]] = rec
    return out


# ---------------------------------------------------------------- validation

def validate_record(rec: Any, articles: dict[str, dict[str, Any]]) -> list[str]:
    """Return a list of rejection reasons; empty means accepted."""
    if not isinstance(rec, dict):
        return ["record is not a JSON object"]
    errors: list[str] = []
    for key, typ in REQUIRED.items():
        if key not in rec:
            errors.append(f"missing field {key}")
        elif isinstance(rec[key], bool) and typ in ((int, float),):
            errors.append(f"{key} has wrong type bool")
        elif not isinstance(rec[key], typ):
            errors.append(f"{key} has wrong type {type(rec[key]).__name__}")
    if errors:
        return errors

    aid = rec["article_id"]
    if aid not in articles:
        return [f"unknown article_id {aid}"]
    text = norm(article_text(articles[aid]))
    text_lower = text.lower()
    is_crime = rec["is_crime_incident"]

    if not is_crime and not (rec["not_crime_reason"] or "").strip():
        errors.append("not_crime_reason required when is_crime_incident is false")
    if is_crime and rec["not_crime_reason"]:
        errors.append("not_crime_reason must be null when is_crime_incident is true")

    cat = rec["crime_category"]
    if cat is None:
        if is_crime:
            errors.append("crime_category required when is_crime_incident is true")
    elif cat not in ALLOWED_CATEGORIES:
        errors.append(f"crime_category not allowed: {cat!r}")

    if rec["crime_subtype"] and len(rec["crime_subtype"].split()) > 8:
        errors.append("crime_subtype longer than 8 words")
    summary = rec["summary_1line"]
    if is_crime and not (summary or "").strip():
        errors.append("summary_1line required when is_crime_incident is true")
    if summary and len(summary.split()) > 30:
        errors.append("summary_1line longer than 30 words")

    if rec["date_precision"] not in DATE_PRECISION:
        errors.append(f"date_precision not allowed: {rec['date_precision']!r}")
    date = rec["incident_date"]
    if date is not None:
        if not DATE_RE.match(date):
            errors.append(f"incident_date not YYYY-MM-DD: {date!r}")
        else:
            try:
                datetime.strptime(date, "%Y-%m-%d")
            except ValueError:
                errors.append(f"incident_date not a real date: {date!r}")
    if (date is None) != (rec["date_precision"] == "unknown"):
        errors.append("date_precision must be 'unknown' exactly when incident_date is null")

    if rec["official_action"] not in OFFICIAL_ACTION:
        errors.append(f"official_action not allowed: {rec['official_action']!r}")

    for marker in rec["rumour_markers"]:
        if not isinstance(marker, str) or norm(marker).lower() not in text_lower:
            errors.append(f"rumour marker not in text: {marker!r}")

    conf = rec["confidence"]
    if not 0.0 <= float(conf) <= 1.0:
        errors.append("confidence outside 0..1")

    ev = rec["evidence"]
    for key in EVIDENCE_KEYS:
        if key not in ev:
            errors.append(f"evidence.{key} missing")
            continue
        val = ev[key]
        if val is None:
            continue
        if not isinstance(val, str) or not norm(val):
            errors.append(f"evidence.{key} must be a non-empty string or null")
        elif norm(val) not in text:
            errors.append(f"evidence.{key} is not verbatim in the article text")
    if errors:
        return errors

    if is_crime and not ev["crime"]:
        errors.append("evidence.crime required when is_crime_incident is true")
    loc = rec["locality"]
    if loc:
        if not ev["location"]:
            errors.append("evidence.location required when locality is set")
        elif norm(loc).lower() not in norm(ev["location"]).lower():
            errors.append("evidence.location does not contain locality")
    if rec["date_precision"] in {"day", "month", "relative"} and not ev["date"]:
        errors.append("evidence.date required when date_precision is day/month/relative")
    return errors


def validate_file(path: Path, articles: dict[str, dict[str, Any]]) -> tuple[list[dict], list[dict]]:
    """Return (accepted records, rejected entries) for one output file."""
    accepted: list[dict] = []
    rejected: list[dict] = []
    seen: set[str] = set()
    for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        if not line.strip():
            continue
        try:
            rec = json.loads(line)
        except json.JSONDecodeError as exc:
            rejected.append({"file": path.name, "line": n, "article_id": None,
                             "reasons": [f"invalid JSON: {exc.msg}"]})
            continue
        aid = rec.get("article_id") if isinstance(rec, dict) else None
        reasons = validate_record(rec, articles)
        if not reasons and aid in seen:
            reasons = ["duplicate article_id in file"]
        if reasons:
            rejected.append({"file": path.name, "line": n, "article_id": aid, "reasons": reasons})
        else:
            seen.add(aid)
            accepted.append(rec)
    return accepted, rejected


def merge(paths: list[Path]) -> dict[str, Any]:
    articles = load_inputs()
    incidents = load_jsonl_by_id(INCIDENTS)
    failed = load_jsonl_by_id(FAILED)
    report_files = []
    for path in paths:
        acc, rej = validate_file(path, articles)
        for rec in acc:
            rec = dict(rec)
            rec["extraction_method"] = "llm"
            rec["extraction_status"] = "ok"
            rec["batch"] = articles[rec["article_id"]]["_batch"]
            incidents[rec["article_id"]] = rec
            failed.pop(rec["article_id"], None)
        for r in rej:
            if r["article_id"] and r["article_id"] not in incidents:
                failed[r["article_id"]] = {"article_id": r["article_id"], "extraction_status": "failed",
                                           "file": r["file"], "reasons": r["reasons"]}
        report_files.append({"file": path.name, "accepted": len(acc), "rejected": rej})
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    write_jsonl(INCIDENTS, incidents.values())
    write_jsonl(FAILED, failed.values())
    missing = sorted(set(articles) - set(incidents) - set(failed))
    report = {
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "input_articles": len(articles),
        "accepted_total": len(incidents),
        "failed_total": len(failed),
        "not_extracted": missing,
        "files": report_files,
    }
    REPORT.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    return report


def write_jsonl(path: Path, records: Any) -> None:
    with path.open("w", encoding="utf-8") as fh:
        for rec in records:
            fh.write(json.dumps(rec, ensure_ascii=False) + "\n")


def expand(patterns: list[str]) -> list[Path]:
    out: list[Path] = []
    for p in patterns:
        matches = sorted(glob.glob(p))
        if matches:
            out.extend(Path(m) for m in matches)
        else:
            out.append(Path(p))
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("batches", help="write input batches for articles not yet extracted")
    b.add_argument("--size", type=int, default=25)
    v = sub.add_parser("validate", help="validate output files, print rejects")
    v.add_argument("files", nargs="+")
    m = sub.add_parser("merge", help="validate and merge output files into incidents.jsonl")
    m.add_argument("files", nargs="+")
    args = ap.parse_args(argv)

    if args.cmd == "batches":
        for p in build_batches(args.size):
            print(p.relative_to(ROOT))
        return 0
    if args.cmd == "validate":
        articles = load_inputs()
        bad = 0
        for path in expand(args.files):
            acc, rej = validate_file(path, articles)
            bad += len(rej)
            print(f"{path.name}: accepted {len(acc)}, rejected {len(rej)}")
            for r in rej:
                print(f"  line {r['line']} {r['article_id']}: {'; '.join(r['reasons'])}")
        return 1 if bad else 0
    report = merge(expand(args.files))
    print(json.dumps({k: report[k] for k in ("input_articles", "accepted_total", "failed_total",
                                             "not_extracted")}, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
