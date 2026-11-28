# ADR 0003: Rule-based reliability and dedup (v0)

- **Status:** Accepted (to be replaced by the NLP pipeline)
- **Date:** 2026-11-29

## Context
The problem statement requires "separating confirmed incidents from rumours" and "removing duplicate stories". The NLP pipeline isn't built yet, but the demo has to show reliability now. Judges score trust: the result must "avoid spreading unverified claims".

## Decision
Score each news incident from 0 to 100 with transparent rules, and store the reasons so the UI can show *why*:

| Signal | Points |
|---|---|
| Publisher tier: established outlet (The Hindu, Times of India, New Indian Express, Telangana Today, Deccan Chronicle, Siasat) | +35 |
| Publisher tier: aggregator / unknown (Google News search, GDELT) | +15 |
| Feed only covers Telangana / Hyderabad | +10 |
| A specific Telangana place was found (geo_status valid) | +15 |
| Strong crime evidence: an official-action term (arrested, booked, FIR, case registered, seized, remanded) | +15 |
| Corroboration: another article from a different publisher, same district + category within 48 h | +25 |
| Rumour wording in the title (allegedly, rumour, viral, unconfirmed, fake news, claims) | −20 |

Labels: **confirmed** ≥ 70, **likely** 40–69, **unverified** < 40. Clipped to 0–100.

**Dedup v0:** two articles join one `cluster_id` when they share a district and category, were published within 48 h of each other, and their titles score ≥ 80 on rapidfuzz `token_set_ratio`.

### Amendment (build day)
Applied literally, the corroboration rule credited unrelated stories, such as two different road accidents in the same district. Corroboration now also needs a title similarity ≥ 60 (`CORROBORATION_MIN_TITLE_SIMILARITY` in `backend/nlp/reliability.py`). It skips `Unclassified` incidents and incidents with no district. Titles have trailing " - Publisher" suffixes stripped before any similarity check. Result on the 65 articles: 10 confirmed, 47 likely, 8 unverified, and 3 multi-source clusters.

## Consequences
- Every score can be explained in one line in the UI, which builds trust with police users.
- Weights are hand-set, not learned. The NLP phase will replace them with a calibrated model checked against `data/annotated/annotated_test_data.csv`.
