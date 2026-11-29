# Data rules

Read this before computing, charting or quoting any official number. Each rule below was checked against the data on 2026-11-29. If you find a new trap, add it here in the same PR as the fix.

## Official NCRB data

Files:
- `data/official/official_crime_stats.csv`: long format, 62,640 rows; the cleaned copy is in `data/processed/cleaned/`
- `data/official/telangana_crime_summary.csv`: wide, 398 rows, one row per unit and year

| # | Rule | Why (verified) |
|---|---|---|
| R1 | **Never sum a parent head together with its sub-heads.** For totals use the official `total_ipc_crimes` / `total_cognizable_ipc_crimes` heads, or the `counts_toward_total` flag once workstream H adds it. | 2001–2013 store `rape` = `other_rape` + `custodial_rape`, `kidnapping_abduction` = its sub-heads, and `theft` = `auto_theft` + `other_theft`. 2014 has more such pairs. Summing non-total rows gives 2001 = 67,911 against the official 59,977, and 2014 = 141,983 against 106,830. |
| R2 | **Never add datasets together.** `CRIME_AGAINST_WOMEN` and `CYBER` are views that overlap `IPC`/`BNS`/`SLL`. | 2022: women-dataset `rape_women_above_18` = 814 = IPC `rape` 814; dowry deaths 137 = 137; cruelty by husband 9,996 = 9,996. |
| R3 | **Never sum every unit in the summary table.** Use the `Telangana (state total)` row for statewide numbers. | Summing all units doubles the figure: NDPS 2024 is 2,183, not 4,366. |
| R4 | **Rows with `crime_category == "Total / subtotal"` stay out of category breakdowns.** | Those rows are totals (184 rows). |
| R5 | **Missing years stay missing:** 2015, 2016 and 2023 are not in our data. Charts show gaps and never interpolate. | NCRB "Crime in India 2023" exists (released Sep 2025), but we have not ingested it. |
| R6 | **Series breaks must be marked on charts:** 2014→2017 (gap and coverage change: IPC only before, IPC + SLL + women + cyber after) and 2024 (IPC replaced by BNS). | The heads and coverage differ across these breaks, so growth across a break is not crime growth. |
| R7 | **Geography is coarse.** 36 police units map to the 10 pre-2016 parent districts; there are 33 districts today. Official data cannot be shown below police-unit level. | `PARENT_DISTRICT` in `scripts/build_official_dataset.py`. Rachakonda covers parts of Ranga Reddy and Nalgonda (Yadadri), and Railway Police is statewide. |
| R8 | **Model outputs (`crime_classification_outputs/`) are research results at chance level, not warnings.** Never present them as predictions of where crime will happen. | Macro AUC about 0.52, κ about 0 (ADR 0006). They are also built on R1/R2-inflated counts until workstream H regenerates them. |

## Problem-sheet figures

The numbers on the problem sheet are organised crime 25 → 451 (+1,704%), narcotics +46.10% (2,026 → 2,960), Cyberabad narcotics +90.98% (counts not printed in the source articles) and Warangal narcotics +142.31%. They come from a **Telangana Police half-yearly crime review** (review meeting chaired by the DGP on 28 Aug 2026; most figures compare 2023-24 with 2025-26), not from NCRB, and our data cannot reproduce them.
- Store them in `data/reference/official_reference.csv`, with a source URL on every row.
- Show them as "Cited: Telangana Police review" and never as our computation.
- Don't mix them into NCRB series.

## News data
| # | Rule |
|---|---|
| N1 | **A missing date stays missing.** Never fill it with the mode or with the fetch time. `published_at` is the publish date; `incident_date` is extracted and has its own `date_precision`. |
| N2 | **Location precision is explicit.** `geo_precision` is one of `locality`, `unit` or `district`. A district centroid must never be drawn as if it were the exact spot. |
| N3 | **Non-crime or out-of-state items** (road accidents, political speeches, other states) get `is_crime = false`. They are excluded from the map, counts and alerts, but kept in the raw data for audit. |
| N4 | **LLM-extracted fields are accepted only with an `evidence_quote` that appears verbatim** in the article text we stored. Anything else is rejected. |
| N5 | **Counts after dedupe are "incidents"; counts before dedupe are "articles".** Label every chart accordingly. |
| N6 | **News vs official comparisons state both periods.** Only compare like with like (category mix, share, direction) unless the periods overlap. |
| N7 | **Accuracy numbers are reported only against the human-verified gold set** (`data/annotated/`). A metric measured on LLM labels against LLM labels is not reported. |

## Checking
`tests/test_data_rules.py` (planned, workstream H) asserts:
- the statewide 2024 NDPS figure is 2,183 (R3)
- the `counts_toward_total` sums match the official total heads within 1% (R1)
- no category sum mixes datasets (R2)
