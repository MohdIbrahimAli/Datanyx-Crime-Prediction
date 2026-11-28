# Leakage audit report

Granularity `yearly`, horizon 1. 58 predictors. All checks must PASS before training (enforced by assertion).

| check | result | detail |
|---|---|---|
| No target, label, score or identifier column in predictors | PASS | 58 predictors |
| Time identifiers excluded | PASS |  |
| Location identifiers excluded | PASS |  |
| feat_lag1_count uses only buckets < t (recomputed) | PASS | 200 values compared |
| feat_lag2_count uses only buckets < t (recomputed) | PASS | 200 values compared |
| feat_lag3_count uses only buckets < t (recomputed) | PASS | 190 values compared |
| feat_roll3_mean uses only buckets < t (recomputed) | PASS | 230 values compared |
| feat_roll5_max uses only buckets < t (recomputed) | PASS | 230 values compared |
| feat_expanding_mean uses only buckets < t (recomputed) | PASS | 230 values compared |
| Neighbour sum uses previous-bucket neighbour counts only | PASS | 100 values compared, k=5 |
| No predictor equals the same-period count | PASS | max equality share 0.000 |
| No predictor is a near-copy of the risk score (|ρ| < 0.95) | PASS | max |ρ| = 0.42 (feat_trend_lag1_minus_lag2) |
| Baseline uses only buckets <= t-H | PASS |  |
| Risk-score reference fitted on training rows only | PASS | n=190, years [2002, 2022] |
| Thresholds fixed in CONFIG, not fitted on any data | PASS | (0.35, 0.7) |
| No duplicate (cell, bucket) rows | PASS |  |
| Partitions are chronological and non-overlapping | PASS | train: 2002-01-01–2022-01-01; validation: 2024-01-01–2024-01-01 |
| Split decided by timestamps (no random sampling) | PASS | partition_of() uses bucket_start only |
| No learned preprocessing (scaler / imputer / encoder) | PASS | tree models use raw values and native missing-value handling; class weights come from training labels |

## Excluded columns
| feature | reason |
|---|---|
| feat_year | time identifier |
| feat_years_since_start | time identifier |
| feat_bucket_index | time identifier |
| feat_cell_lat | location identifier |
| feat_cell_lon | location identifier |
| feat_h3_parent_r3 | location identifier |
| feat_h3_parent_r4 | location identifier |
| feat_cell_area_km2 | location identifier |
| feat_era | non-numeric (would need encoding) |

Also excluded: all `target_*` columns, identifiers (`h3_cell`, `bucket_start`, `bucket_end`, `freq`) and meta (`is_observed`, `coverage_fraction`).
