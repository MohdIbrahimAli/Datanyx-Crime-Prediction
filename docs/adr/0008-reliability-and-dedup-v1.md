# ADR 0008: Reliability and dedup v1 (extraction-aware)

- **Status:** Accepted
- **Date:** 2026-11-29
- **Supersedes in part:** ADR 0003 (its v0 rules stay as the fallback when extraction columns are absent)

## Context
ADR 0003 scored and deduplicated from titles and keyword guesses. Workstream C now supplies evidence-backed records (`docs/extraction-schema.md`) and workstream D a gazetteer (`backend.analytics.geocoding.resolve`). Both make the two steps more accurate. The public functions the seed calls are unchanged: `assign_clusters(df) -> list[int]`, `score_frame(df) -> DataFrame`, `score_incident(...)`, `label_for(score)`. v1 switches on automatically when the frame has a `summary_1line` column with at least one value. Otherwise the v0 code path runs as before.

## Decision

### Dedup v1 (`backend/nlp/deduplication.py`)
Only rows that are crime incidents in Telangana (`is_crime`, and `in_telangana` when present) can join a cluster. Not-crime rows stay singletons. Two rows are linked when **all** hold, and links are closed transitively with union-find:

| Gate | Rule |
|---|---|
| Category | Same `crime_category`, or both in the fraud family {Cyber crime, Economic, fraud & organised}. `Unclassified` never merges. |
| Time | Event date within 2 days. Event date is `incident_date` when present, else the published date. |
| Location | Resolve `locality`, else `district_or_city`, else `place_name` with `geocoding.resolve` (district as hint). Agree when: same resolved place, or a shared police unit (resolved unit or the extractor's `police_unit_guess`), or the same parent district when at least one side is only district- or unit-level. Hyderabad and Ranga Reddy count as one metro district for that last case, because "Hyderabad" in a story covers localities the gazetteer files under Ranga Reddy (Gachibowli, Malkajgiri). |
| Text | rapidfuzz `token_set_ratio` of `summary_1line` (title when missing, publisher suffix removed) is at least **60**. |
| No place at all | If either row has no resolvable place, location is neither agreed nor refuted, but the text must reach **75**. |
| Conflicting figures | If both summaries state the same kind of figure (money in Rs/lakh/crore, an age, a sentence in years) and no two values agree within 10%, the rows do not merge. "Rs 10.05 lakh" and "Rs 10 lakh" agree, "Rs 4.27 crore" and "Rs 2.28 crore" do not. |

Output (`cluster_frame`): `cluster_id`, `cluster_size`, `is_representative`, `canonical_index`. `assign_clusters` returns the ids only. The representative is the established outlet, else the longest text, else the first row.

Why the extra gates. The first run with only the four requested gates produced false merges that no threshold could fix: two different "retired techie lost Rs X crore to a trading scam" stories scored 83.8, and a two-year POCSO sentence scored 64 against the 20-year gym coach sentence. The figures gate was added after seeing them, so it is tuned on this data (see the evaluation).

### Reliability v1 (`backend/nlp/reliability.py`)
Same additive points and stored reasons as ADR 0003, with these changes. Every reason string includes its points.

| Signal | Points | Reason text |
|---|---|---|
| Established outlet (ADR 0003 list; `The Hindu - Hyderabad`, `Siasat.com` also count) | +35 | `Established outlet: The Hindu (+35)` |
| Other outlet | +15 | `Aggregator or lesser-known outlet: X (+15)` |
| Feed covers only Telangana | +10 | as v0 |
| Place precision `locality` or `unit` | +15 | `Specific place identified: Dhoolpet (+15)` |
| Place precision `district` only | +5 | `District-level location only (+5)` (v0 gave +15 for a district centroid, which overstated it; data rule N2) |
| `official_action` in arrested, booked, fir, seized, remanded | +15 | `Police action reported: arrested (+15)` |
| `official_action` convicted | +15 | `Official outcome reported: court conviction (+15)` |
| Independent outlets in the cluster (this article's own outlet included; a repeat of one outlet counts once) | 2 outlets +25, 3 or more +35 | `3 independent outlets: A, B, C (+35)` |
| `rumour_markers` containing anything other than a legal hedge | -20 | `Rumour wording: viral (-20)` |
| Only legal hedges (allegedly, alleged, alleges, alleging, allegation(s), suspect, suspected) **and** a strong official action | -5 | `Hedging wording beside a police action: allegedly (-5)` |

Hedging gets its own smaller penalty because the extractor lists "allegedly" for routine reports such as "man arrested for allegedly ...". With a flat -20, 15 of the 51 crime records came out unverified, including police-booked cases from an established outlet. When `official_action` or `rumour_markers` are not in the frame, the v0 word lists are searched in the title and summary instead.

Labels (unchanged): **confirmed** at 70 or more, **likely** 40 to 69, **unverified** below 40; score clipped to 0 to 100.

Not-crime and out-of-state rows (`is_crime` false) keep their score and reasons, get `reliability_label = None`, a first reason "Excluded from the map ...", and `reliability_excluded = True`. They never reach the map (data rule N3).

New output columns of `score_frame` in v1: `independent_publishers`, `reliability_excluded`. The v0 column names are unchanged.

## Evidence
Detail, cluster list and sweep: `docs/evaluation-dedup.md`. On the 65 extracted articles (51 crime in Telangana, 14 excluded):
- Pairs merged: 20; all 20 are inside the 7 in-scope duplicate groups found by the audit (precision 20/20, recall 20/20, 7 of 7 groups complete). Medchal POCSO stays excluded as not-crime. The v0 rule on the same frame merged 3 of the 20 pairs.
- This is not a held-out test: thresholds and the figure gate were chosen while looking at these 65 articles. Any score at the threshold plateau (59 to 61) gives the same clusters; 65 and above loses pairs. The weakest non-duplicate pair (an Instagram job scam in Kothapet against the Cyberabad mother-and-son arrest) scores 58.9, just under the threshold.
- Labels on the 51 crime records: confirmed 16, likely 28, unverified 7.

## Consequences
- The seed does not yet pass `official_action`, `rumour_markers`, `in_telangana` or `district_or_city`. Until the app session adds them to the incident frame, `score_frame` falls back to word-list matching for action and rumour, and clustering uses `locality`, `place_name`, `district` and `police_unit`. Seeding the current database gave confirmed 12, likely 35, unverified 4 and 20 articles in multi-article clusters (38 clusters among the 51 crime records).
- Syndicated copies from one newsroom under different outlet names count as independent outlets. We cannot detect that from metadata.
- Weights are still hand-set. They are not validated against `data/annotated/` (data rule N7), so the labels are a transparent heuristic, not a calibrated probability.
- The same-police-unit gate is broad for the Hyderabad commissionerate; the text, date and figure gates carry the precision there.
