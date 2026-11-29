# ADR 0006: Present the risk model honestly

- **Status:** Accepted
- **Date:** 2026-11-29

## Context
The selected Random Forest (`crime_classification_outputs/`) predicts next-year Low/Medium/High risk per district cell. Out of sample it scores at chance level (macro AUC 0.52, κ ≈ 0, pooled macro-F1 0.31) and only matches the persistence baseline. With 10 cells × ~20 annual rows, there is too little signal.

## Decision
- The Model Lab page shows the real numbers next to the baselines, plus a plain verdict: "not deployment-ready; limited by annual district data".
- We present the rigour as the strength: chronological splits, leakage audit, baselines, calibration, per-area error analysis.
- We present the news layer (incident-level, daily, geolocated) as the fix for the data problem. That is the system's core.
- The app never shows model predictions as live warnings. Live warnings come from the surge and news alerts (ADR 0004).

## Consequences
Judges see that we know the model's limits, which supports the "trustworthy" goal. If finer-grained data improves the model later, only this page changes.
