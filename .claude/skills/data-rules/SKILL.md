---
name: data-rules
description: Use before reading, aggregating, charting, seeding or quoting official NCRB crime numbers (official_crime_stats*.csv, telangana_crime_summary*.csv, notebook outputs) or before building news counts, comparisons or alerts. Prevents the double-counting and invented-data traps found in this repo.
---

# Data rules (short form)

The full rules, with the evidence for each, are in `docs/data-rules.md`; read it once per session. The checklist:

1. **Totals:** use the official `total_*` heads, the `Telangana (state total)` row, or the `counts_toward_total` flag (once added). **Never** sum every non-total row.
   - Check: 2001 statewide total IPC = 59,977, 2014 = 106,830, NDPS 2024 (state row) = 2,183. If you get 67,911, 141,983 or 4,366, you double-counted.
2. **Never add datasets together:** `CRIME_AGAINST_WOMEN` and `CYBER` overlap `IPC`/`BNS`/`SLL`. Show them side by side, not summed.
3. **Exclude `crime_category == "Total / subtotal"`** from category breakdowns.
4. **Years:** 2001–2014, 2017–2022 and 2024 only. Show gaps; never interpolate. Mark series breaks at 2014→2017 (coverage change) and 2024 (IPC→BNS).
5. **Geography:** official data stops at the police unit (36 units in 10 parent districts). Never draw it at locality level.
6. **Problem-sheet figures** come from a Telangana Police review: use `data/reference/official_reference.csv` with its source URLs, and label them "cited".
7. **News:** a missing date stays missing, `geo_precision` is always set, `is_crime = false` items are excluded from counts, and incidents (after dedupe) are labelled separately from articles (before dedupe).
8. **Accuracy metrics** come only from the human-verified gold set.

Before you commit anything that produces numbers, run `.venv\Scripts\python -m pytest tests/test_data_rules.py -q` once that test exists.
