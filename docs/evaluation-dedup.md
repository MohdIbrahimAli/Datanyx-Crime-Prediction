# Dedup and reliability v1: evaluation on the 65 extracted articles

Rules: `docs/adr/0008-reliability-and-dedup-v1.md`. Data: `data/processed/extracted/incidents.jsonl` (65 records, 51 crime incidents in Telangana, 14 not-crime or out-of-state) joined to the article metadata the seed builds. Run with the live gazetteer on 2026-11-29.

## Method and limits
- Truth is the audit's list of duplicate groups in `raw_news.csv`, matched to articles by reading titles and one-line summaries. A pair counts as correct when both articles are in the same audit group. Seven groups are in scope: gym coach sentence (3 articles), Oasis Fertility arrests (3), Dhoolpet ganja raid (3), Nirmal ganja farmer (4), Pushpagiri booking scam (2), Bawarchi Hotel clash (3), Instagram fraud mother-and-son (2). That is 20 article pairs. The Medchal POCSO court group (2 articles) is not-crime court scheduling and is excluded by design.
- The Instagram group is the "Rs 10.05 lakh / Rs 10 lakh, mother arrested, Cyberabad police" pair. The Kothapet "Rs 10.39 lakh part-time job scam" article is a different case.
- Non-group merges are judged by reading them; there were none in the final run.
- This is not a held-out test. The threshold, the 75 bar for unknown locations, the figures gate, the metro rule and the fraud-family rule were set while looking at these articles. Ablations below show what each one is worth on this data. The sample is 7 groups; treat the numbers as a sanity check, not an accuracy claim (data rule N7 asks for a human-verified gold set).

## Result (final rules, threshold 60)
Pairs merged 20, correct 20, so precision 20/20 and pair recall 20/20. All 7 in-scope groups come out complete and no other article is merged. No false merge in 51 crime records.

| Variant | Pairs merged | Correct | False merges |
|---|---|---|---|
| **v1 final** | 20 | 20 / 20 | 0 |
| v0 rule (same district, 48 h, title 80) on the same frame | 3 | 3 / 20 | 0 |
| v1 without the figures gate | 30 | 20 / 20 | 10 |
| v1 without the Hyderabad/Ranga Reddy metro rule | 14 | 14 / 20 | 0 |
| v1 without the fraud-family rule | 19 | 19 / 20 | 0 (Pushpagiri pair lost) |
| v1 where a missing place never merges | 15 | 15 / 20 | 0 (Nirmal group falls apart) |

Text threshold sweep (all other gates fixed):

| Threshold | Pairs merged | Correct | False merges |
|---|---|---|---|
| 50 | 64 | 20 | 44 |
| 55 | 31 | 20 | 11 |
| 58 | 22 | 20 | 2 |
| 59 | 20 | 20 | 0 |
| **60** | 20 | 20 | 0 |
| 61 | 20 | 20 | 0 |
| 65 | 18 | 18 | 0 |
| 70 | 14 | 14 | 0 |
| 75 | 10 | 10 | 0 |
| 80 | 7 | 7 | 0 |

The usable range is narrow (59 to 61). Two true pairs sit at 60.0 (Oasis Fertility, two outlets), and the closest false pair, an Instagram job scam in Kothapet against the Cyberabad mother-and-son arrest, sits at 58.9. Both gaps are about one point, so a different sample could break either side. The 10 extra merges without the figures gate include different "Rs 4.27 crore" and "Rs 2.28 crore" trading scams (similarity 83.8) and a two-year POCSO sentence against the 20-year gym coach sentence.

## Every multi-article cluster
Representative marked with `*` (established outlet first, then longest text).

1. **Dhoolpet excise raid (3)**
   - `*` The Hindu: Seven wanted in various excise cases arrested during special operation in Dhoolpet
   - Hyderabad Mail: Seven Wanted Accused Held as Excise Teams Intensify Ganja Crackdown in Dhoolpet
   - Telangana Tribune: Excise Teams Arrest Seven Wanted Suspects In Major Dhoolpet Ganja Crackdown
2. **Gym coach sentence (3)**
   - Telangana Today: Hyderabad: Gym trainer gets 20-year sentence in sexual assault case
   - `*` Deccan Chronicle: Hyderabad: Gym Coach Gets 20 Years' Jail Term In 2017 Sexual Assault Case
   - Calcutta News: Hyderabad court sentences gym coach to 20 years rigorous imprisonment in 2017 sexual assault case
3. **Pushpagiri Mutt booking scam (2)**
   - `*` Telangana Today: Hyderabad businessman loses Rs 1.86 lakh in fake Pushpagiri Mutt accommodation booking scam
   - INDToday: Pushpagiri Mutt Booking Scam Costs Hyderabad Man Rs 1.86 Lakh
   - Merged only through the fraud-family rule: one article is filed as Cyber crime, the other as Economic, fraud & organised.
4. **Bawarchi Hotel clash (3)**
   - Telangana Today: Hyderabad: Tension at Bawarchi Hotel after Congress workers disrupt BRS leader Krishank's dinner programme
   - `*` Siasat: Bawarchi Hotel clash: FIR registered against BRS leader Krishank
   - ANI News: Congress leader alleges attack by BRS workers at Hyderabad hotel, case registered
5. **Nirmal ganja farmer (4)**
   - `*` Telangana Today: Nirmal farmer held for cultivating ganja under the guise of cotton crop
   - INDToday: Nirmal Ganja Cultivation: Farmer Arrested
   - Siasat: Telangana farmer arrested for growing ganja in cotton field
   - Rediff: Telangana Farmer Arrested For Growing Ganja In Cotton Field
   - The Siasat and Rediff items name no place, so they merge through the stricter text bar (75), by similarity to the INDToday item (78.2) and to each other (100).
6. **Instagram fraud (2)**
   - `*` Siasat: Fake Instagram doctor dupes Hyderabad techie of Rs 10L, mother held
   - Deccan Chronicle: Cyberabad Police Arrest Mother - Son For Cheating Woman Of Rs 10 Lakh Via Instagram
   - Location agreement comes from the shared Cyberabad unit (the extractor's `police_unit_guess`).
7. **Oasis Fertility arrests (3)**
   - Hyderabad Mail: Oasis Fertility case: Police arrest director Meghana in Hyderabad probe
   - `*` Deccan Chronicle: Hyderabad: Two Senior Executives of Oasis Fertility Arrested In Rs 484 Cr Egg Donation Racket
   - Hyderabad Mail: Malkajgiri police arrest two Oasis Fertility executives in oocyte trafficking case
   - The Malkajgiri article merges only through the Hyderabad metro rule.

Not clustered by design: the two Medchal POCSO court-scheduling articles (is_crime false, excluded). The other 31 crime incidents are singletons.

## Reliability labels (51 crime records)
Using a frame that carries `official_action` and `rumour_markers` from the extraction file:

| Label | Records |
|---|---|
| confirmed | 16 |
| likely | 28 |
| unverified | 7 |

Independent outlets per record: 1 outlet for 31 records, 2 for 7, 3 for 9, 4 for 4. The 14 not-crime records keep a score and are flagged `reliability_excluded`, with no label.

The seeded database (`python -m backend.database.seed`, which does not yet pass `official_action` or `rumour_markers` to the scorer) gives confirmed 12, likely 35, unverified 4 for the same 51 records. The difference is the action and rumour signals, which fall back to word lists there.

## Example records
Score, label and stored reasons exactly as `score_frame` returns them.

1. "Seven wanted in various excise cases arrested during special operation in Dhoolpet": **100, confirmed**
   - Established outlet: The Hindu (+35)
   - Feed covers only Telangana / Hyderabad (+10)
   - Specific place identified: Dhoolpet (+15)
   - Police action reported: arrested (+15)
   - 3 independent outlets: Hyderabad Mail, Telangana Tribune, The Hindu (+35)
2. "Bawarchi Hotel clash: FIR registered against BRS leader Krishank": **95, confirmed**
   - Established outlet: Siasat (+35)
   - Specific place identified: Bawarchi Hotel (+15)
   - Police action reported: fir (+15)
   - 3 independent outlets: ANI News, Siasat, Telangana Today (+35)
   - Hedging wording beside a police action: alleging (-5)
3. "Kothapet woman cheated of Rs 10.39 lakh in Instagram part-time job scam": **60, likely**
   - Established outlet: Telangana Today (+35)
   - Specific place identified: Kothapet (+15)
   - Police action reported: booked (+15)
   - Hedging wording beside a police action: allegedly (-5)
4. "BRS village president brutally assaulted in Nagarkurnool": **20, unverified**
   - Established outlet: Telangana Today (+35)
   - District-level location only (+5)
   - Rumour wording: allegedly, reportedly (-20)
5. "Telangana Engineering Student Dies by Suicide After Losing Savings in Telegram Investment Fraud": **15, unverified**
   - Aggregator or lesser-known outlet: The420 (+15)

## Known weaknesses
- Single-outlet reports of an arrest from an established outlet score 60 to 75; only corroboration pushes a record to the top of confirmed. Whether that is the right trade-off needs the gold set.
- Dedup relies on the extractor's category. Two articles about one event filed under unrelated categories will not merge (only the fraud family is bridged).
- Reports that name no place at all merge only on near-identical text (75 or more).
- A `Hyderabad` mention merges with any Ranga Reddy locality inside the date, category and text gates, including rural ones; there was no such false merge here, but the sample has few Ranga Reddy stories.
