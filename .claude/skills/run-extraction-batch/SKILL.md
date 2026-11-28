---
name: run-extraction-batch
description: Use when extracting structured incident fields (is it a crime, category, locality, date, summary, reliability signals) from collected news articles with Haiku subagents, or when re-running, validating or merging extraction batches. This is workstream C's batch protocol; any teammate's Claude can follow it.
---

# Run an extraction batch (workstream C)

Goal: turn each article in `data/raw/raw_news.csv` (plus `full_text` once B-2 lands) into one validated JSON record. Every field must be traceable to the article text. Read `docs/data-rules.md` (N1–N7) and the `project-guardrails` skill first.

## Files
| Path | What |
|---|---|
| `docs/extraction-schema.md` | Authoritative field list (task C-1). If it disagrees with this skill, the schema doc wins; update this skill. |
| `scripts/validate_extraction.py` | Schema + verbatim-evidence validator (C-1) |
| `data/processed/extraction_input/batch_NNN.jsonl` | Inputs: `article_id, title, summary, full_text, source_name, url, published_at` (≤ 25 articles per batch) |
| `data/processed/extracted/batches/batch_NNN.jsonl` | Raw subagent outputs, one record per article |
| `data/processed/extracted/incidents.jsonl` | Merged, validated records (the input to seed, dedupe and reliability) |
| `data/processed/extracted/validation_report.json` | Counts: accepted, rejected, retried, with reasons |

## Record schema (v1)
```json
{
  "article_id": "copied from input",
  "is_crime_incident": true,
  "not_crime_reason": null,
  "in_telangana": true,
  "crime_category": "one of the 11 categories in backend/constants.py CATEGORY_BY_SLUG values, or Unclassified",
  "crime_subtype": "short free text, e.g. 'ganja cultivation'",
  "summary_1line": "<= 25 words, neutral, no names of victims or minors",
  "locality": "most specific place named in the text, or null",
  "district_or_city": "as written in the text, or null",
  "police_unit_guess": "commissionerate or district police if the text names it or it is unambiguous, else null",
  "incident_date": "YYYY-MM-DD or null",
  "date_precision": "day | month | relative | unknown",
  "official_action": "arrested | booked | fir | seized | remanded | convicted | none",
  "rumour_markers": ["allegedly", "viral", "..."],
  "confidence": 0.0,
  "evidence": {
    "crime": "verbatim span proving what happened",
    "location": "verbatim span containing the locality, or null",
    "date": "verbatim span containing the date expression, or null"
  }
}
```
Rules for the subagent:
- **Copy evidence verbatim** from the given text, exact characters.
- If a field has no support in the text, it must be `null`. Never guess.
- `is_crime_incident = false` for road accidents without a criminal case, policy speeches, statistics roundups, court scheduling and events outside Telangana. Give `not_crime_reason` in each case.
- `incident_date` comes from the text ("on Tuesday" → resolve against `published_at`, with `date_precision: relative`). It is never the fetch time.
- **Never name a victim of a sexual offence or a minor** in `summary_1line`.

## Protocol
1. **Prepare batches:** split the articles not yet extracted (by `article_id`, skipping those already in `incidents.jsonl`) into ≤ 25-article batch files.
2. **Dispatch** one Haiku subagent per batch (Agent tool, `model: "haiku"`), up to 5 in parallel. Brief each with:
   - the schema and rules above (paste them, don't summarise)
   - the input batch path and the exact output path
   - "write one JSON object per line, one per input article, same order; no prose"
3. **Validate:** run `.venv\Scripts\python scripts/validate_extraction.py data/processed/extracted/batches/batch_NNN.jsonl`. It rejects a record when:
   - the JSON is invalid, or a field is missing or has the wrong type
   - the category is not in the allowed list
   - an `article_id` is unknown or missing
   - an `evidence.*` span is not a verbatim substring of `title + summary + full_text`
   - the location evidence does not contain `locality`
4. **Retry** rejected records once with a new Haiku subagent that is given the rejection reason. If a record still fails, store it with `"extraction_status": "failed"` and keep it out of `incidents.jsonl`. Never fix a record by hand.
5. **Merge** the accepted records into `incidents.jsonl` (upsert by `article_id`) and write `validation_report.json`.
6. **Spot-check** 10 random accepted records yourself against the article text, and log the result in `docs/progress-log.md` with the counts from the report.
7. **Commit** only the paths you own (`data/processed/extraction_input/**`, `data/processed/extracted/**`), with a message stating the counts.

## Honesty in the product
- This batch runs offline. The live app does not call an LLM: new articles go through the rules extractor and the classifier trained on these labels (C-5).
- Say so in the Methodology page and the demo.
- Accuracy is reported only against the human-verified gold set (C-4).
