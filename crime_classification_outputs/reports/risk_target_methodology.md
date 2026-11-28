# Risk-target methodology

* Unit: H3 res-5 cell (parent-district centroid) × next year (horizon 1).
* Method: **baseline_growth**. g_t = ln(y_t / b_t) / Δ_t, where b_t is the mean published count in buckets [t-H-3+1, t-H] and Δ_t
  the distance from their centre to t. Score s = F̂_train(g_t), the empirical CDF over 190 training cell-years
  (2002–2022), so s ∈ [0, 1].
* Labels: Low s ≤ 0.35; Medium 0.35 < s ≤ 0.7; High s > 0.7. Thresholds come from CONFIG, not fitted.
* Meaning: relative risk (growth over the cell's own baseline vs the training distribution). Not absolute intensity, not a probability.
* Rejected: min–max scaling (unstable, out-of-range for later years); exceedance probability (no defensible predictive distribution
  with ~20 points per cell). Absolute-intensity percentile kept for comparison only.

## Rows without a label
| reason | rows without a label |
|---|---|
| target bucket not published | 30 |
| no published history in the baseline window | 10 |

## Candidate comparison
| method | partition | Low | Medium | High | V(label, cell) | V(label, year) |
|---|---|---|---|---|---|---|
| baseline_growth | train | 66 | 67 | 57 | 0.240 | 0.500 |
| baseline_growth | validation | 0 | 3 | 7 | 1 |  |
| absolute_intensity | train | 66 | 67 | 57 | 0.650 | 0.400 |
| absolute_intensity | validation | 0 | 1 | 9 | 1 |  |

## Label counts by partition
| partition | Low | Medium | High | majority / minority |
|---|---|---|---|---|
| train | 66 | 67 | 57 | 1.180 |
| validation | 0 | 3 | 7 | 2.330 |
