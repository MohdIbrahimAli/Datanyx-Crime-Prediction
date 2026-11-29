# ADR 0007: Build the app first, NLP and Kaggle later

- **Status:** Accepted
- **Date:** 2026-11-29

## Context
About 12 hours are left. `backend/nlp/*` is empty, and the extraction approach (rules + spaCy, an LLM API, or an open model on a Kaggle GPU) is undecided. Kaggle API access isn't set up on this machine yet.

## Decision
Build the presentable app first (database, API, UI). Its tables are shaped for NLP output, so the extraction work plugs in later without UI changes. The extraction approach and Kaggle setup get their own decision once the app is up.

## Consequences
- The demo is safe early. The NLP work then improves data quality rather than unblocking screens.
- Until then, news incidents use notebook 02's keyword classification and district-centroid geolocation.
