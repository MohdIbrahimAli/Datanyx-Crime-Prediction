# Model evaluation report

Evaluation set for Sections 20–29: **backtest 2018–2022 + validation 2024 (out-of-sample, NOT a test set)**.
The 2026 test partition has 0 labelled rows, so no test metrics exist and none are reported.

## Partitions
| partition | required window | labelled rows | cells | target years present | Low | Medium | High |
|---|---|---|---|---|---|---|---|
| train | 2001-01-01 → 2023-12-31 | 190 | 10 | 2002, 2003, 2004, 2005, 2006, 2007, 2008, 2009, 2010, 2011, 2012, 2013, 2014, 2017, 2018, 2019, 2020, 2021, 2022 | 66 | 67 | 57 |
| validation | 2024-01-01 → 2025-12-31 | 10 | 10 | 2024 | 0 | 3 | 7 |
| test | 2026-01-01 → latest available (no data) | 0 | 0 | none | 0 | 0 | 0 |

## Overall metrics (models and baselines)
| eval_set | model | n | accuracy | balanced_accuracy | macro_f1 | weighted_f1 | high_recall | high_precision | cohen_kappa | mcc | log_loss |
|---|---|---|---|---|---|---|---|---|---|---|---|
| backtest | Random Forest | 50 | 0.360 | 0.358 | 0.354 | 0.355 | 0.250 | 0.364 | 0.037 | 0.037 | 1.226 |
| validation | Random Forest | 10 | 0.100 | 0.071 | 0.083 | 0.175 | 0.143 | 1 | 0.032 | 0.109 | 1.295 |
| backtest | XGBoost | 50 | 0.400 | 0.392 | 0.304 | 0.310 | 0 | 0 | 0.091 | 0.110 | 1.112 |
| validation | XGBoost | 10 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 1.353 |
| backtest+validation | Random Forest | 60 | 0.317 | 0.329 | 0.314 | 0.311 | 0.217 | 0.417 | -0.004 | -0.004 | 1.237 |
| backtest+validation | XGBoost | 60 | 0.333 | 0.375 | 0.264 | 0.240 | 0 | 0 | 0.051 | 0.069 | 1.153 |
| backtest | baseline: majority class | 50 | 0.340 | 0.333 | 0.169 | 0.173 | 0 | 0 | 0 | 0 |  |
| backtest | baseline: persistence | 50 | 0.360 | 0.358 | 0.342 | 0.344 | 0.250 | 0.308 | 0.038 | 0.038 |  |
| backtest | baseline: cell_mode | 50 | 0.320 | 0.316 | 0.292 | 0.294 | 0.125 | 0.333 | -0.027 | -0.028 |  |
| backtest | baseline: momentum | 50 | 0.360 | 0.358 | 0.342 | 0.344 | 0.250 | 0.308 | 0.038 | 0.038 |  |
| validation | baseline: majority class | 10 | 0.300 | 0.500 | 0.154 | 0.138 | 0 | 0 | 0 | 0 |  |
| validation | baseline: persistence | 10 | 0.600 | 0.619 | 0.444 | 0.667 | 0.571 | 0.800 | 0.286 | 0.314 |  |
| validation | baseline: cell_mode | 10 | 0.400 | 0.476 | 0.370 | 0.511 | 0.286 | 1 | 0.221 | 0.333 |  |
| validation | baseline: momentum | 10 | 0.600 | 0.619 | 0.444 | 0.667 | 0.571 | 0.800 | 0.286 | 0.314 |  |

## Per-class metrics (all out-of-sample rows)
| model | eval_set | class | precision | recall | f1 | support |
|---|---|---|---|---|---|---|
| Random Forest | all | Low | 0.276 | 0.471 | 0.348 | 17 |
| Random Forest | all | Medium | 0.316 | 0.300 | 0.308 | 20 |
| Random Forest | all | High | 0.417 | 0.217 | 0.286 | 23 |
| XGBoost | all | Low | 0.326 | 0.824 | 0.467 | 17 |
| XGBoost | all | Medium | 0.353 | 0.300 | 0.324 | 20 |
| XGBoost | all | High | 0 | 0 | 0 | 23 |

## AUC (one-vs-rest)
| model | eval_set | auc_Low | auc_Medium | auc_High | auc_macro | auc_weighted |
|---|---|---|---|---|---|---|
| Random Forest | all | 0.527 | 0.512 | 0.505 | 0.515 | 0.514 |
| Random Forest | backtest | 0.578 | 0.453 | 0.463 | 0.498 | 0.499 |
| Random Forest | validation |  | 0.952 | 1 | 0.976 | 0.986 |
| XGBoost | all | 0.514 | 0.499 | 0.392 | 0.469 | 0.462 |
| XGBoost | backtest | 0.652 | 0.478 | 0.386 | 0.505 | 0.508 |
| XGBoost | validation |  | 0.500 | 0.643 | 0.571 | 0.600 |

## False alerts
| model | predictions | alerts | correct_alerts | false_alerts | missed_high | false_alerts_per_100_predictions | false_alert_rate_per_nonhigh | alert_precision | alert_recall |
|---|---|---|---|---|---|---|---|---|---|
| Random Forest | 60 | 12 | 5 | 7 | 18 | 11.667 | 0.189 | 0.417 | 0.217 |
| XGBoost | 60 | 0 | 0 | 0 | 23 | 0 | 0 |  | 0 |

## Unusual vs normal periods
| model | period_type | n_predictions | accuracy | macro_f1 | high_recall | false_high_alerts | missed_high |
|---|---|---|---|---|---|---|---|
| Random Forest | normal | 58 | 0.328 | 0.325 | 0.217 | 7 | 18 |
| Random Forest | unusual cell-year | 2 |  |  |  | 0 | 0 |
| XGBoost | normal | 58 | 0.328 | 0.263 | 0 | 0 | 23 |
| XGBoost | unusual cell-year | 2 |  |  |  | 0 | 0 |

## Calibration
| model | probabilities | eval_rows | brier_multiclass | log_loss | ece_top_label |
|---|---|---|---|---|---|
| Random Forest | uncalibrated | validation 2024 | 0.838 | 1.295 | 0.439 |
| Random Forest | temperature T=10.00 | validation 2024 | 0.673 | 1.108 | 0.253 |
| Random Forest | uncalibrated | backtest+validation | 0.758 | 1.237 | 0.213 |
| XGBoost | uncalibrated | validation 2024 | 0.847 | 1.353 | 0.476 |
| XGBoost | temperature T=4.99 | validation 2024 | 0.696 | 1.143 | 0.360 |
| XGBoost | uncalibrated | backtest+validation | 0.703 | 1.153 | 0.165 |

## Limitations
1. **No 2026 test evaluation.** The selected yearly table has 0 labelled rows in 2026, and validation covers only 2024 (2025 is unpublished). All reliability analysis uses 60 out-of-sample cell-years per model, and backtest scores are optimistic because they also guided tuning.
2. **Tiny sample.** 10 cells × ~20 labelled years. Per-cell and per-year metrics rest on 5–10 predictions, so a single error moves them by 10–20 points. Treat differences under ~0.1 macro-F1 as noise.
3. **Spatial resolution.** Cells are parent-district centroids, not crime locations, so risk is district-level. H3 maps only show which district a number belongs to.
4. **Temporal resolution.** Annual only: no next-day/next-week horizon, and no monthly or seasonal analysis.
5. **Target meaning.** The label ranks a cell's growth over its own recent baseline. It reflects relative change in *recorded* crime, which also moves with reporting practice, district reorganisation (2016–2017) and the 2024 IPC→BNS change, not only with actual crime.
6. **Distribution shift.** Validation labels are skewed towards Medium/High compared with training, and reporting gaps (2015–2016, 2023) stretch baselines over several years.
7. **Probabilities** are model scores, not calibrated probabilities, and the risk score itself is a percentile rank, not a probability.
8. **Not a deployment claim.** Retrospective scores do not show that the system would prevent or reduce crime.