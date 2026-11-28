# Extraction schema (v1)

Owner: workstream C. Batch protocol: `.claude/skills/run-extraction-batch/SKILL.md`. Validator: `scripts/validate_extraction.py`. If this file and the skill disagree, this file wins.

Each news article becomes exactly one JSON record (one line in a `.jsonl` file). The validator rejects any record that breaks a rule below. A rejected record is retried once and never fixed by hand.

## Record
```json
{
  "article_id": "copied from input",
  "is_crime_incident": true,
  "not_crime_reason": null,
  "in_telangana": true,
  "crime_category": "Narcotics & excise",
  "crime_subtype": "ganja cultivation",
  "summary_1line": "Farmer held for growing ganja plants between cotton crops in Nirmal.",
  "locality": "Nirmal",
  "district_or_city": "Nirmal",
  "police_unit_guess": null,
  "incident_date": null,
  "date_precision": "unknown",
  "official_action": "arrested",
  "rumour_markers": [],
  "confidence": 0.9,
  "evidence": {
    "crime": "Nirmal farmer held for cultivating ganja under the guise of cotton crop",
    "location": "Nirmal farmer held",
    "date": null
  }
}
```

## Fields and rules
| Field | Type | Rule |
|---|---|---|
| `article_id` | string | Must be the id of an article in the input batch. One record per article; a second record with the same id is rejected. |
| `is_crime_incident` | bool | `false` for: road accidents with no criminal case, speeches or policy statements, statistics roundups, court scheduling, awareness drives, and events outside Telangana. |
| `not_crime_reason` | string or null | Required (non-empty) when `is_crime_incident` is `false`, otherwise null. |
| `in_telangana` | bool | `false` when the text places the event outside Telangana. |
| `crime_category` | string or null | One of the allowed categories below. It may be null only when `is_crime_incident` is `false`. |
| `crime_subtype` | string or null | Short free text, at most 8 words. |
| `summary_1line` | string or null | Neutral, at most 30 words (aim for 25). It must not name a victim of a sexual offence or a minor. Required when `is_crime_incident` is `true`. |
| `locality` | string or null | The most specific place named in the text. If set, `evidence.location` must contain it (case-insensitive). |
| `district_or_city` | string or null | As written in the text. |
| `police_unit_guess` | string or null | Only if the text names the unit or it is unambiguous; otherwise null. |
| `incident_date` | `YYYY-MM-DD` or null | The date the incident happened, taken from the text. Never the fetch time. Relative phrases ("on Tuesday") are resolved against `published_at`. |
| `date_precision` | enum | `day` \| `month` \| `relative` \| `unknown`. Must be `unknown` exactly when `incident_date` is null. |
| `official_action` | enum | `arrested` \| `booked` \| `fir` \| `seized` \| `remanded` \| `convicted` \| `none` |
| `rumour_markers` | list of strings | Words from the text that signal an unconfirmed claim ("allegedly", "rumour", "viral", "unconfirmed", "claims"). Each must appear in the text (case-insensitive). |
| `confidence` | number | 0.0 to 1.0, the extractor's own confidence. |
| `evidence.crime` | string or null | A verbatim span showing what happened. Required when `is_crime_incident` is `true`. |
| `evidence.location` | string or null | A verbatim span containing `locality`. Required when `locality` is set. |
| `evidence.date` | string or null | A verbatim span containing the date expression. Required when `date_precision` is `day`, `month` or `relative`. |

### What "verbatim" means
Each non-null `evidence.*` must be a substring of the article's `title + "\n" + summary + "\n" + full_text`, exactly as the extractor received them in `data/processed/extraction_input/`. Before comparing, the validator applies only:
- Unicode NFKC normalisation
- straight quotes in place of curly ones
- collapsing runs of whitespace to one space

Case must match. Anything else is a rejection.

## Allowed `crime_category` values
These match the NCRB-aligned categories in `backend/constants.py` (`CATEGORY_BY_SLUG`), so news and official counts can be compared.

| Value | Typical news examples |
|---|---|
| `Violent & bodily harm` | murder, attempt to murder, assault, stabbing, kidnapping, robbery with violence |
| `Sexual offences` | rape, POCSO, molestation, stalking |
| `Domestic & dowry` | dowry harassment or death, cruelty by husband or relatives |
| `Property crime` | theft, burglary, chain snatching, house-breaking |
| `Economic, fraud & organised` | cheating, bribery (ACB), scams, illegal money-lending, organised gangs |
| `Cyber crime` | online fraud, investment, trading or job scams, sextortion, hacking |
| `Narcotics & excise` | ganja, drugs, NDPS seizures, illicit liquor |
| `Public order & security` | rioting, group clashes, arms, explosives |
| `Crimes against SC/ST` | atrocities under the SC/ST Act |
| `Negligence & traffic` | rash driving or negligence **with a case registered** |
| `Other / regulatory` | gambling, child marriage case, illegal sand mining, food adulteration case |
| `Unclassified` | a crime that fits none of the above |

## Mapping to the API incident fields
How the seed (workstream A) fills the incident fields in `docs/api-contract.md` from a record in `incidents.jsonl`:

| API field (`docs/api-contract.md`) | Source in the extraction record | Notes |
|---|---|---|
| `is_crime` | `is_crime_incident AND in_telangana` | Out-of-state events are treated as not-crime for this map (data rule N3) |
| `crime_category` | `crime_category` | Same value set as the official categories |
| `crime_detail` | `crime_subtype` | |
| `summary_1line` | `summary_1line` | |
| `locality` | `locality` | Text as written; geocoding (workstream D) resolves it |
| `place_name` | `locality`, else `district_or_city` | |
| `police_unit` | geocoder's unit for `locality` if resolved, else `police_unit_guess` | The geocoder wins because it uses the gazetteer |
| `geo_precision` | set by geocoding (D): `locality` \| `unit` \| `district` | Not produced by extraction |
| `incident_date` | `incident_date` | Null stays null (data rule N1) |
| `date_precision` | `date_precision` | |
| `occurred_at` | unchanged: article `published_at` | Publish time; `incident_date` is the event date |
| `evidence_quote` | `evidence.crime` | Verbatim from the article |
| `extraction_method` | `extraction_method` (`llm` here, `rules` for live articles) | |
| `reliability_*` | computed by `backend/nlp/reliability.py` (workstream E) from `official_action`, `rumour_markers`, publisher and corroboration | Not produced by extraction |
| `cluster_id`, `cluster_size` | computed by `backend/nlp/deduplication.py` (E) | Not produced by extraction |

## Article text sources
The validator builds each article's text from the input batch (`data/processed/extraction_input/batch_NNN.jsonl`). The batch builder fills `full_text` from `data/raw/full_text.jsonl` (`article_id, full_text, status`, written by workstream B) when that file exists and `status == "ok"`; otherwise `full_text` is empty. Evidence is therefore always checked against exactly the text the extractor saw.

## Merged output
`scripts/validate_extraction.py --merge` adds these fields to each accepted record, then upserts it by `article_id` into `data/processed/extracted/incidents.jsonl`:
- `extraction_method`: `llm`
- `extraction_status`: `ok`
- `batch`: the input batch name

Records still rejected after one retry go to `data/processed/extracted/failed.jsonl` with their reasons, and they stay out of `incidents.jsonl`.
