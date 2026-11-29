# Final model comparison report

Selected: **Random Forest** (rule: pooled backtest+validation macro-F1; log-loss tie-break if |diff| < 0.02).

| model | selected | cv_macro_f1 (tuning) | backtest_macro_f1 | validation_macro_f1 | pooled_accuracy | pooled_balanced_accuracy | pooled_macro_f1 | pooled_weighted_f1 | pooled_high_recall | pooled_high_precision | pooled_kappa | pooled_mcc | pooled_log_loss | pooled_macro_auc | false_alerts_per_100 | missed_high | test_metrics |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Random Forest | True | 0.264 | 0.354 | 0.083 | 0.317 | 0.329 | 0.314 | 0.311 | 0.217 | 0.417 | -0.004 | -0.004 | 1.237 | 0.515 | 11.667 | 18 | not available (0 labelled 2026 rows) |
| XGBoost | False | 0.359 | 0.304 | 0 | 0.333 | 0.375 | 0.264 | 0.240 | 0 | 0 | 0.051 | 0.069 | 1.153 | 0.469 | 0 | 23 | not available (0 labelled 2026 rows) |

## Best hyperparameters
* Random Forest: `{'n_estimators': 300, 'max_depth': None, 'min_samples_split': 2, 'min_samples_leaf': 1, 'max_features': 'sqrt', 'class_weight': 'balanced_subsample'}`
* XGBoost: `{'max_depth': 4, 'learning_rate': 0.1, 'subsample': 1.0, 'colsample_bytree': 0.6, 'min_child_weight': 3, 'reg_alpha': 0.0, 'reg_lambda': 5.0, 'balanced_weights': False}`, trees = 6

## Identifier ablation (CV macro-F1)
| feature set | RF cv_macro_f1 | XGB cv_macro_f1 |
|---|---|---|
| chosen features | 0.264 | 0.250 |
| + location IDs | 0.205 | 0.237 |
| + time IDs | 0.234 | 0.221 |

## Conclusions
* **Neither model shows reliable predictive skill.** Out-of-sample Cohen's κ -0.00 and macro AUC 0.52 are close to chance (κ = 0, AUC = 0.5).
* **Selected model: Random Forest**. Pooled out-of-sample macro-F1 0.314 vs 0.264; High recall 0.22, High precision 0.42; κ -0.00; macro AUC 0.52.
* Against simple rules on the backtest, the selected model **is on par with** the persistence and momentum baselines (macro-F1 0.354 vs 0.342 / 0.342).
* False alerts: 11.7 per 100 cell-year predictions, with 18 missed High cell-years for Random Forest. See `false_alerts_by_area.csv` for the per-district breakdown with denominators.
* Weakest target year for Random Forest: 2024 (macro-F1 0.08); weakest district: Nizamabad (macro-F1 0.10, 6 predictions). Per-year and per-district numbers rest on 6–10 predictions each.
* Calibration: the fitted temperature is 10.00 (at the search bound), which flattens probabilities towards uniform. The data says the model's confidence is not justified.
* **Suitability:** the pipeline (target, leakage audit, chronological validation, area-level error analysis) is complete and reusable, but these models are **not suitable for deployment testing**. With 10 district cells and annual data there is too little signal for next-year relative risk. The next step is finer-grained data (incident locations and dates), plus a real held-out year to score.