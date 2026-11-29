# API contract (v1)

Backend and frontend both build to this file. Change it here first, then in code.
Base URL in dev: `http://127.0.0.1:8000`. Every JSON route is under `/api`. Dates are ISO-8601 strings. Missing values are `null`, never `NaN`.

## Data rules (must hold everywhere)
- **`telangana_crime_summary_clean.csv` has a `Telangana (state total)` row per year.** Statewide numbers come from that row. Never sum all units, or totals double.
- `official_crime_stats_clean.csv` has `crime_category == "Total / subtotal"` rows. Exclude them from any category breakdown.
- Official years: 2001–2014, 2017–2022, 2024 (2015, 2016, 2023 don't exist). Charts must not invent the missing years: return only years that exist.
- The map's district polygons (`data/official/raw_github/telangana_districts.geojson`, property `D_N`, uppercase) are the **10 pre-2016 parent districts**. These match `parent_district_pre2016` in the summary file and `cell_name` in the model outputs, and each has one H3 r5 cell.
- News incidents come from `spatiotemporal_outputs/crime_h3_indexed.csv` where `source == "news"` (65 rows, 53 with `geo_status == "valid"`), joined to `data/processed/cleaned/raw_news_clean.csv` on title or URL for `url`, `summary`, `region_scoped_feed`, `crime_keywords`.

- **No double counting in `official_crime_stats_clean.csv`.** 2001–2014 rows store parent heads and their sub-heads (rape = other_rape + custodial_rape), and from 2017 the CRIME_AGAINST_WOMEN and CYBER datasets repeat IPC/SLL heads. Never sum across datasets or across parent + child heads. When the column `counts_toward_total` exists, filter on it. Until then, category breakdowns use only the `IPC_HISTORICAL`/`IPC` datasets and say `provisional: true`. Statewide totals always come from the summary state-total row.
- **Series breaks:** official charts mark a break at 2014 → 2017 (2015/2016 missing, district reorganisation, coverage change) and at 2024 (IPC → BNS legal code). 2023 is missing. Routes that return yearly series include `breaks: [{after_year: 2014, before_year: 2017, label: "No data 2015–16 · districts reorganised"}, {after_year: 2022, before_year: 2024, label: "No data 2023 · IPC → BNS"}]`.
- **Not-crime stories:** incidents with `is_crime == false` are excluded from the map, counts, KPIs and alerts (still kept in the DB).
- **Cited vs computed:** numbers from the problem sheet / Telangana Police review are served by `/api/official-reference` and labelled "Cited: Telangana Police review". They are never mixed with our computed numbers. UI copy never hardcodes metric values. Model Lab numbers will change when notebooks are regenerated.

## Shared objects

```jsonc
// IncidentSummary
{ "id": 12, "title": "...", "publisher": "The Hindu", "url": "https://...",
  "crime_category": "Narcotics & excise", "place_name": "Ranga Reddy", "district": "Ranga Reddy",
  "lat": 17.3, "lon": 78.4, "h3_cell": "8560a247fffffff", "occurred_at": "2026-11-26T11:57:35Z",
  "reliability_score": 75, "reliability_label": "confirmed", // confirmed | likely | unverified
  "cluster_id": 4, "source_count": 2 }

// IncidentSummary also has (nullable until the extraction workstream fills them):
//   "locality", "police_unit", "geo_precision" (locality|unit|district), "incident_date", "date_precision",
//   "summary_1line", "cluster_size", "is_crime", "extraction_method" (llm|rules)

// IncidentDetail = IncidentSummary + 
{ "summary": "...", "crime_detail": "...", "evidence_quote": "... or null",
  "reliability_reasons": ["Established publisher (+35)", "Corroborated by Telangana Today within 48h (+25)"],
  "sources": [{ "publisher": "...", "url": "...", "published_at": "...", "region_scoped_feed": true }],
  "related": [ /* IncidentSummary, same cluster_id, excluding itself */ ] }

// Alert
{ "id": 3, "kind": "official_surge",            // official_surge | news_volume
  "severity": "high",                           // high | medium
  "scope": "police_unit",                       // police_unit | district
  "scope_name": "Cyberabad Commissionerate", "district": "Ranga Reddy", "lat": 17.4, "lon": 78.3,
  "crime_key": "ndps_drug_cases", "crime_label": "Narcotics (NDPS) cases",
  "period": "2024",                             // year, or "2026-11-22..2026-11-28" for news
  "baseline": 198, "value": 461, "change_pct": 132.8, "zscore": 3.4,
  "first_flagged": 2021,                        // earliest year this unit×head was flagged (null for news)
  "message": "Narcotics (NDPS) cases in Cyberabad Commissionerate rose 133% (198 → 461) vs 2022." }

// WatchZone
{ "id": 1, "name": "Cyberabad narcotics", "district": "Ranga Reddy", "h3_cell": null,
  "categories": ["Narcotics & excise"], "created_at": "...", "alert_count": 2, "incident_count": 5 }
```

## Routes

| Method & path | Query / body | Returns |
|---|---|---|
| `GET /api/health` | | `{status:"ok", built_at, last_ingested_at, new_today, official_basis, counts:{table: rows}}`. `official_basis` = `counts_toward_total` or `provisional` (which double-count rule built the DB). `last_ingested_at` = max `fetched_at` of news sources. `new_today` = incidents first fetched on that date (Asia/Kolkata) |
| `GET /api/official-reference` | | `[{metric, area, period_from, period_to, value_from, value_to, change_pct, source_name, source_url, note}]` from `data/reference/official_reference.csv`, or `[]` if the file is missing |
| `GET /api/overview` | | see below |
| `GET /api/filters` | | `{districts:[10 names], police_units:[...], categories:[...], reliability_labels:[...], official_years:[int], news_date_range:{min,max}, tracked_heads:[{key,label}]}` |
| `GET /api/incidents` | `district, category, reliability` (comma list), `date_from, date_to` (YYYY-MM-DD), `geolocated` (bool), `q` (title search), `limit` (default 500) | `{total, items:[IncidentSummary]}`, newest first |
| `GET /api/incidents/{id}` | | `IncidentDetail` or 404 |
| `GET /api/map/hexes` | `source=news\|official` (default news), `year` (official only, default latest), `category` | GeoJSON FeatureCollection. Polygon from `h3.cell_to_boundary` in **[lon, lat]** order. properties `{h3_cell, name, count, top_category, categories:{cat:n}}` |
| `GET /api/map/districts` | `year` (default latest), `head` (default `total_cognizable_ipc_crimes`, falls back to `crimes_against_women_total` if null for that year) | GeoJSON of the 10 districts, properties `{district (Title Case), official_value, head, year, news_count, alert_count}` |
| `GET /api/trends/official` | `unit` (default `Telangana (state total)`), `heads` (comma list of tracked keys, default `ndps_drug_cases,cyber_crimes_total,crimes_against_women_total`) | `{unit, heads:[{key,label}], series:[{year, <key>: n\|null}], breaks:[...]}` |
| `GET /api/trends/categories` | `district` (optional, parent district), `from_year` | from `official_stats` per the double-counting rule: `{categories:[...], series:[{year, <category>: cases}], breaks:[...], provisional: bool, note}` |
| `GET /api/trends/surges` | `from_year` (default 2022), `to_year` (default 2024), `head` (optional), `min_value` (default 20), `limit` (default 15) | `[{police_unit, head, head_label, from_value, to_value, change_pct}]` sorted by change_pct desc, state-total row excluded |
| `GET /api/trends/news-vs-official` | | `{official_year, rows:[{category, news_count, news_share_pct, official_cases, official_share_pct}], note}` |
| `GET /api/alerts` | `severity, kind, scope_name, year, watched_only` (bool), `limit` | `{total, items:[Alert]}` sorted severity, then period desc, then change_pct desc |
| `GET /api/watch-zones` | | `[WatchZone]` |
| `POST /api/watch-zones` | `{name, district, h3_cell?, categories?:[]}` | `WatchZone` (201). 422 if district not in the 10 |
| `DELETE /api/watch-zones/{id}` | | 204 |
| `GET /api/models` | | see below |
| `GET /api/models/{name}` | name = `random_forest` \| `xgboost` | `{model, class_metrics:[{eval_set,class,precision,recall,f1,support}], auc:[...], calibration:[...], period_performance:[...], plots:[Artifact]}` |
| `GET /api/models/predictions` | `model` (default selected), `eval_set` (`backtest`\|`validation`\|all) | `[{h3_cell, cell_name, target_year, eval_set, actual, predicted, p_low, p_medium, p_high, risk_score, correct}]` |
| `GET /api/models/features` | `top` (default 20), `sort` (`rf_impurity`\|`xgb_gain`\|`xgb_mean_abs_shap_high`) | `[{feature, label, group, rf_impurity, xgb_gain, xgb_mean_abs_shap_high, rf_impurity_rank, xgb_gain_rank}]` |
| `GET /api/models/area-performance` | `model` | `[{cell_name, h3_cell, lat, lon, n_predictions, accuracy, macro_f1, high_recall, high_precision, false_alerts_per_100, missed_high}]` |
| `GET /api/artifacts` | `stage=cleaning\|spatial\|model` | `[Artifact]` with `Artifact = {id, stage, kind:"plot"\|"map", title, caption, url}` |
| `GET /api/docs` | | `[{slug, title, kind:"adr"\|"report"\|"plan"}]` |
| `GET /api/docs/{slug}` | | `{slug, title, kind, markdown}` |

Static files: `/static/cleaning/*` → `reports/figures/`, `/static/spatial/*` → `spatiotemporal_outputs/plots/` (includes `h3_crime_map.html`), `/static/model/*` → `crime_classification_outputs/plots/`.

### `GET /api/overview`
```jsonc
{ "updated_at": "...",
  "kpis": { "news_incidents": 65, "geolocated": 53, "confirmed": 0, "likely": 0, "unverified": 0,
            "clusters": 0, "active_alerts": 0, "high_alerts": 0, "districts_covered": 0,
            "official_records": 62640, "official_year_span": "2001–2024", "publishers": 0 },
  // DEPRECATED: the UI uses /api/official-reference instead (cited, with source). Kept for backward compatibility.
  "problem_hook": [   // quoted from problem statement 1702, shown as "reported", not our data
    {"label": "Organised crime cases", "value": "25 → 451", "note": "over three years"},
    {"label": "Narcotics cases, Telangana", "value": "+46.10%", "note": ""},
    {"label": "Narcotics, Cyberabad", "value": "+90.98%", "note": ""},
    {"label": "Narcotics, Warangal", "value": "+142.31%", "note": ""} ],
  "surges": [         // computed from OUR data (state-total row for statewide)
    {"label": "NDPS drug cases, Telangana", "scope": "state", "from_year": 2018, "from_value": 311, "to_year": 2024, "to_value": 2183, "change_pct": 601.9},
    {"label": "Cyber crimes, Telangana", ...1205 → 27230...},
    {"label": "NDPS cases, Cyberabad", ...2022 198 → 2024 461...},
    {"label": "NDPS cases, Warangal", ...2022 82 → 2024 151...} ],
  "latest_alerts": [Alert x5], "latest_incidents": [IncidentSummary x6] }
```

### `GET /api/models`
```jsonc
{ "selected": "random_forest",
  "models": [{ "name": "random_forest", "label": "Random Forest", "selected": true, "params": {...},
               "metrics": { /* every numeric column of model_comparison.csv, snake_case keys */ } }],
  "eval_table": [ /* rows of classification_metrics.csv incl. baselines: {eval_set, model, n, accuracy, balanced_accuracy, macro_f1, weighted_f1, cohen_kappa, mcc} */ ],
  "partitions": [{ "partition": "train", "window": "2001–2023", "rows": 190, "low": 66, "medium": 67, "high": 57 }, ...],
  "verdict": { "deployable": false, "headline": "Rigorous pipeline, not yet predictive",
               "points": ["Out-of-sample AUC 0.52 and κ≈0: at chance level", "Matches persistence baseline on backtest", "Cause: only 10 districts × ~20 yearly rows", "Fix: incident-level news data (this app's live layer)"] } }
```

## Tracked heads (labels)
`total_cognizable_ipc_crimes` Total cognizable IPC crimes · `ndps_drug_cases` Narcotics (NDPS) cases · `cyber_crimes_total` Cyber crimes · `crimes_against_women_total` Crimes against women · `murder` Murder · `rape` Rape · `organised_crime_bns` Organised crime (BNS) · `pocso` POCSO cases · `arms_act` Arms Act cases · `gambling` Gambling · `liquor_excise_prohibition` Liquor / excise
