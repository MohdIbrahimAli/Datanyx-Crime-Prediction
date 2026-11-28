"""Shared constants: parent districts, tracked crime heads, reliability labels and category names."""
from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

# The ten pre-2016 parent districts used by the map, the H3 r5 cells and the model outputs.
PARENT_DISTRICTS: list[str] = [
    "Adilabad", "Khammam", "Ranga Reddy", "Hyderabad", "Karimnagar",
    "Warangal", "Mahabubnagar", "Nizamabad", "Medak", "Nalgonda",
]

STATE_TOTAL_UNIT = "Telangana (state total)"

RELIABILITY_LABELS: list[str] = ["confirmed", "likely", "unverified"]

# Heads shown in the UI (contract order).
TRACKED_HEADS: dict[str, str] = {
    "total_cognizable_ipc_crimes": "Total cognizable IPC crimes",
    "ndps_drug_cases": "Narcotics (NDPS) cases",
    "cyber_crimes_total": "Cyber crimes",
    "crimes_against_women_total": "Crimes against women",
    "murder": "Murder",
    "rape": "Rape",
    "organised_crime_bns": "Organised crime (BNS)",
    "pocso": "POCSO cases",
    "arms_act": "Arms Act cases",
    "gambling": "Gambling",
    "liquor_excise_prohibition": "Liquor / excise",
}

# Heads scanned by the official surge rule (ADR 0004).
ALERT_HEADS: list[str] = [
    "ndps_drug_cases", "cyber_crimes_total", "crimes_against_women_total", "murder", "rape",
    "organised_crime_bns", "pocso", "arms_act", "gambling", "total_cognizable_ipc_crimes",
]

DEFAULT_TREND_HEADS: list[str] = ["ndps_drug_cases", "cyber_crimes_total", "crimes_against_women_total"]

SUBTOTAL_CATEGORY = "Total / subtotal"
UNCLASSIFIED = "Unclassified"

# Column suffix used in the H3 aggregate files -> category name used in official_stats.
CATEGORY_BY_SLUG: dict[str, str] = {
    "crimes_against_sc_st": "Crimes against SC/ST",
    "cyber_crime": "Cyber crime",
    "domestic_dowry": "Domestic & dowry",
    "economic_fraud_organised": "Economic, fraud & organised",
    "narcotics_excise": "Narcotics & excise",
    "negligence_traffic": "Negligence & traffic",
    "other_regulatory": "Other / regulatory",
    "property_crime": "Property crime",
    "public_order_security": "Public order & security",
    "sexual_offences": "Sexual offences",
    "violent_bodily_harm": "Violent & bodily harm",
    "unclassified": UNCLASSIFIED,
}

MODEL_NAMES: dict[str, str] = {"random_forest": "Random Forest", "xgboost": "XGBoost"}

# Series breaks drawn on yearly official charts.
BREAKS: list[dict[str, object]] = [
    {"after_year": 2014, "before_year": 2017, "label": "No data 2015–16 · districts reorganised"},
    {"after_year": 2022, "before_year": 2024, "label": "No data 2023 · IPC → BNS"},
]

# Provisional rule for official_stats until the cleaned CSV carries counts_toward_total.
# Datasets that repeat heads of another dataset (CRIME_AGAINST_WOMEN, CYBER) are left out.
PROVISIONAL_DATASETS = ["IPC_HISTORICAL", "IPC", "BNS", "SLL"]
# Parent heads whose sub-heads are also stored (IPC_HISTORICAL). Dropping them makes each year's
# non-total sum equal the published total_ipc_crimes (2001-2013) / total_cognizable_ipc_crimes (2014) rows.
PARENT_HEADS_2001_2013 = ["rape", "kidnapping_abduction", "theft"]
PARENT_HEADS_2014 = [
    "assault_on_women_with_intent_to_outrage_her_modesty", "causing_death_by_negligence",
    "counterfeit_currency_bank_notes", "counterfeiting", "criminal_trespass_burglary", "dacoity",
    "grievous_hurt", "insult_to_the_modesty_of_women", "offences_against_state",
    "offences_promoting_enmity_between_different_groups", "rape", "rape_other_than_custodial",
    "riots", "riots_caste_conflict", "theft",
]
