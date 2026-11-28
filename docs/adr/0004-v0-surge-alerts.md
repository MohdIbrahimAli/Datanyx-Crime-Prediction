# ADR 0004: Surge alerts from official data and news volume (v0)

- **Status:** Accepted
- **Date:** 2026-11-29

## Context
The problem statement opens with surges: "Some crimes do not rise gradually. They surge." The city needs to know "when a trend is starting". We need alerts that work on the data we have now: yearly NCRB counts per police unit (`telangana_crime_summary_clean.csv`) and 65 news articles.

## Decision
**Official surge alerts** (`backend/analytics/alerts.py`), for each police unit × tracked head (`ndps_drug_cases`, `cyber_crimes_total`, `crimes_against_women_total`, `murder`, `rape`, `organised_crime_bns`, `pocso`, `arms_act`, `gambling`, `total_cognizable_ipc_crimes`):
- Compare each year with the previous available year and with the mean of up to 3 prior available years.
- Flag when change ≥ +50 % **and** the current value ≥ 20 cases (so 2 → 5 isn't flagged).
- Severity: **high** if change ≥ +100 % or z-score ≥ 3; otherwise **medium**.
- z-score = (value − prior mean) / max(prior std, 1).
- Each alert stores `first_flagged` = the earliest year that unit × head was flagged. This lets the demo show "the system would have warned in 2021", ahead of the review the problem sheet cites.

**News volume alerts:** a district gets an alert when it has ≥ 3 news incidents in the latest 7 days of data and that is at least double its daily average × 7 over the whole news window. Severity is medium, high if ≥ 5.

### Amendment (build day)
- The first version made 208 of 254 official alerts "high", because a std floor of 1 makes z-scores explode on small counts. Too many red alerts undermine trust. Now **high** needs a change ≥ +100 % **and** a value ≥ 50 **and** z ≥ 3, with the z denominator = max(std, 10 % of the prior mean, 1). Otherwise the alert is medium. Result: 68 high and 186 medium overall; for 2024, 21 high and 35 medium.
- Years are never compared across an `admin_period` change (the 2014 → 2017 reorganisation), and zero baselines are skipped.
- Check: Cyberabad NDPS is flagged high in 2021 (58 → 208), three years before the 2024 surge (198 → 461).

## Consequences
- The alerts are explainable ("NDPS cases in Cyberabad rose 133 % vs 2022").
- Annual data means official alerts are retrospective. The news alerts are the near-real-time part, and they get stronger as ingestion runs longer.
