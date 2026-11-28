"""Build the official Telangana crime dataset from NCRB "Crime in India" district-wise tables.

Source: National Crime Records Bureau (NCRB), Ministry of Home Affairs, Govt. of India,
district-wise tables as published via the India Data Portal "Crime Statistics" package
(https://ckandev.indiadataportal.com/dataset/crime-statistics).

Run:  .venv/Scripts/python scripts/build_official_dataset.py
      (add --download to re-fetch the raw NCRB files first)

Outputs (data/official/):
  official_crime_stats.csv     long format: one row per year x police unit x crime head (2001-2014, 2017-2022, 2024)
  telangana_crime_summary.csv  wide format: key crime heads per police unit per year + YoY change
  total_validation.csv         per unit-year check: sum of counts_toward_total rows vs the official total head
"""
from __future__ import annotations

import argparse
import re
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "official" / "raw_ncrb"
OUT = ROOT / "data" / "official"

PORTAL = "https://ckandev.indiadataportal.com/dataset/e311a510-ce48-4f4c-baf6-0ec5f9278285/resource/"
SOURCE_NAME = "NCRB Crime in India (district-wise), MHA Govt. of India"

# file -> (dataset label, resource path on portal)
FILES = {
    "districtwise-ipc-crimes-2017-onwards.csv": ("IPC", "387dedad-5978-4f97-a6c5-60ca45f9405a/download/districtwise-ipc-crimes-2017-onwards.csv"),
    "districtwise-ipc-crimes-2024-onwards.csv": ("BNS", "92198173-c47f-4ab9-9167-036391575137/download/districtwise-ipc-crimes-2024-onwards.csv"),
    "districtwise-sll-crimes-2017-onwards.csv": ("SLL", "3d051a90-96d1-4421-99b6-f3cae816a8d0/download/districtwise-sll-crimes-2017-onwards.csv"),
    "districtwise-sll-crimes-2024-onwards.csv": ("SLL", "c6167aa6-bf4c-4134-bc5f-c65aa5e80662/download/districtwise-sll-crimes-2024-onwards.csv"),
    "districtwise-cyber-crimes-2017-onwards.csv": ("CYBER", "2353f85d-372a-4bb2-8617-32775891f39b/download/districtwise-cyber-crimes-2017-onwards.csv"),
    "districtwise-cyber-crimes-2024-onwards.csv": ("CYBER", "0668fe7d-9321-4497-9338-83b148e32439/download/districtwise-cyber-crimes-2024-onwards.csv"),
    "districtwise-crime-against-women-2017-onwards.csv": ("CRIME_AGAINST_WOMEN", "c8d3ea7e-4855-45f3-9c26-557419e93b6a/download/districtwise-crime-against-women-2017-onwards.csv"),
    "districtwise-crime-against-women-2024-onwards.csv": ("CRIME_AGAINST_WOMEN", "d8bda878-37a7-4320-8413-36d741bd9b27/download/districtwise-crime-against-women-2024-onwards.csv"),
}

# --- Historical NCRB tables (2001-2014), originally published on data.gov.in (OGD India) and
# re-hosted on GitHub. The 2001-2012 file is byte-identical (sha256) in two independent repos.
RAW_GH = ROOT / "data" / "official" / "raw_github"
GH_HAFIZ = "https://raw.githubusercontent.com/Hafiz408/Crimes-in-India/main/crime/"
HIST_FILES = {
    "01_District_wise_crimes_committed_IPC_2001_2012.csv": GH_HAFIZ + "01_District_wise_crimes_committed_IPC_2001_2012.csv",
    "01_District_wise_crimes_committed_IPC_2013.csv": GH_HAFIZ + "01_District_wise_crimes_committed_IPC_2013.csv",
    "01_District_wise_crimes_committed_IPC_2014.csv": GH_HAFIZ + "01_District_wise_crimes_committed_IPC_2014.csv",
}
HIST_SOURCE = "NCRB Crime in India via data.gov.in (OGD), GitHub mirror Hafiz408/Crimes-in-India"
# Govt. of Telangana Tank Information System boundaries (old 10 districts), GitHub gggodhwani/telangana_boundaries
GEO_URL = "https://raw.githubusercontent.com/gggodhwani/telangana_boundaries/master/districts.json"
GEO_FILE = "telangana_districts.geojson"
GEO_SOURCE = "Govt. of Telangana TRAC-GIS (tracgis.telangana.gov.in) via GitHub gggodhwani/telangana_boundaries"

# Pre-2014 Andhra Pradesh police units that lie in present-day Telangana -> (district_name, police_unit)
HIST_UNITS = {
    "ADILABAD": ("Adilabad", "Adilabad"),
    "CYBERABAD": ("Hyderabad", "Cyberabad Commissionerate"),
    "HYDERABAD CITY": ("Hyderabad", "Hyderabad Commissionerate"),
    "KARIMNAGAR": ("Karimnagar", "Karimnagar"),
    "KHAMMAM": ("Khammam", "Khammam"),
    "MAHABOOBNAGAR": ("Mahabubnagar", "Mahabubnagar"),
    "MAHABOOB NAGAR": ("Mahabubnagar", "Mahabubnagar"),
    "MEDAK": ("Medak", "Medak"),
    "NALGONDA": ("Nalgonda", "Nalgonda"),
    "NIZAMABAD": ("Nizamabad", "Nizamabad"),
    "RANGA REDDY": ("Ranga Reddy", "Ranga Reddy"),
    "SECUNDERABAD RLY.": ("Hyderabad", "Railway Police Secunderabad"),
    "SECUNDERABAD RAILWAY": ("Hyderabad", "Railway Police Secunderabad"),
    "WARANGAL": ("Warangal", "Warangal"),
    "WARANGAL URBAN": ("Warangal", "Warangal Urban"),
}

# Key heads in the historical tables (column names upper-cased): head -> source columns
HIST_KEY_HEADS = {
    "murder": ["MURDER"],
    "attempt_to_murder": ["ATTEMPT TO MURDER", "ATTEMPT TO COMMIT MURDER"],
    "rape": ["RAPE"],
    "robbery": ["ROBBERY"],
    "dacoity": ["DACOITY"],
    "burglary": ["BURGLARY", "CRIMINAL TRESPASS/BURGLARY"],
    "dowry_deaths": ["DOWRY DEATHS"],
    "cruelty_by_husband_relatives": ["CRUELTY BY HUSBAND OR HIS RELATIVES"],
    "stalking": ["STALKING"],
    "kidnapping_for_ransom": ["KIDNAPPING FOR RANSOM"],
}

# Primary pre-2016 parent district (one of the 10 old districts) for every police unit.
# Approximate: several 2016 districts/commissionerates were carved from more than one old district.
PARENT_DISTRICT = {
    "Adilabad": "ADILABAD", "Nirmal": "ADILABAD", "Kumuram Bheem Asifabad": "ADILABAD",
    "Karimnagar": "KARIMNAGAR", "Karimnagar Commissionerate": "KARIMNAGAR", "Jagitial": "KARIMNAGAR",
    "Rajanna Sircilla": "KARIMNAGAR", "Ramagundam Commissionerate": "KARIMNAGAR",
    "Nizamabad": "NIZAMABAD", "Nizamabad Commissionerate": "NIZAMABAD", "Kamareddy": "NIZAMABAD",
    "Khammam": "KHAMMAM", "Khammam Commissionerate": "KHAMMAM", "Bhadradri Kothagudem": "KHAMMAM",
    "Warangal": "WARANGAL", "Warangal Urban": "WARANGAL", "Warangal Commissionerate": "WARANGAL",
    "Jayashankar Bhupalapally": "WARANGAL", "Mulugu": "WARANGAL", "Mahabubabad": "WARANGAL",
    "Medak": "MEDAK", "Sangareddy": "MEDAK", "Siddipet Commissionerate": "MEDAK",
    "Nalgonda": "NALGONDA", "Suryapet": "NALGONDA", "Rachakonda Commissionerate": "RANGAREDDY",
    "Ranga Reddy": "RANGAREDDY", "Cyberabad Commissionerate": "RANGAREDDY", "Vikarabad": "RANGAREDDY",
    "Hyderabad Commissionerate": "HYDERABAD", "Railway Police Secunderabad": "HYDERABAD",
    "Mahabubnagar": "MAHABUBNAGAR", "Nagarkurnool": "MAHABUBNAGAR", "Wanaparthy": "MAHABUBNAGAR",
    "Jogulamba Gadwal": "MAHABUBNAGAR", "Narayanpet": "MAHABUBNAGAR",
}

ID_COLS =["id", "year", "state_name", "state_code", "district_name", "district_code", "registration_circles"]
SUBTOTAL_COLS = {"total_offences_under_ip"}  # cyber 2017+: subtotal column, would double count

NAME_FIX = {
    "Jagityal": "Jagitial",
    "Mulug": "Mulugu",
    "Rajanna Siricilla": "Rajanna Sircilla",
    "Kumaram Bheem Asifabad": "Kumuram Bheem Asifabad",
    "Jayashankar Bhupalpalli": "Jayashankar Bhupalapally",
}

# Key heads harmonised across the IPC (2017-2022) and BNS (2024) code eras.
# dataset -> head -> list of source columns (summed). Missing columns are ignored.
KEY_HEADS = {
    "murder": ("IPC/BNS", ["murder", "murder_group", "murder_life_convict"]),
    "attempt_to_murder": ("IPC/BNS", ["atmpt_cmmt_murder", "attempt_commit_murder"]),
    "rape": ("IPC/BNS", ["rape", "offences_women_child_rape"]),
    "robbery": ("IPC/BNS", ["robbery", "offences_property_robbery"]),
    "dacoity": ("IPC/BNS", ["dacoity", "dacoity_with_murder", "395_397_ipc_dacoity", "dacoity_murder"]),
    "burglary": ("IPC/BNS", ["day_time_burglary", "night_burglary", "day_burglary", "night_burglary"]),
    "kidnapping_for_ransom": ("IPC/BNS", ["kidnapping_for_ransom", "kidnapping_ransom_364a_ipc"]),
    "dowry_deaths": ("IPC/BNS", ["dowry_deaths", "dowry_death"]),
    "cruelty_by_husband_relatives": ("IPC/BNS", ["crlty_husbnd_relatives", "cruelty_husband_relatives"]),
    "stalking": ("IPC/BNS", ["stalking", "offences_women_child_stalking"]),
    "fake_news_rumours": ("IPC/BNS", ["crcl_false_fake_news_rumours", "circulate_false_fake_news_rumours"]),
    "organised_crime_bns": ("IPC/BNS", ["organised_crime", "petty_organised_crime"]),
    "ndps_drug_cases": ("SLL", ["possession_of_drugs_for_personal_use_consumption", "possession_of_drugs_for_trafficking",
                                "possession_drugs_personal_consumption", "possession_drugs_trafficking"]),
    "liquor_excise_prohibition": ("SLL", ["liquor_narcotic_drugs_prohibition", "excise_act", "liquor_narcotic_drugs_excise"]),
    "arms_act": ("SLL", ["legal_license_arms", "illegal_license_arms", "other_arms",
                         "legal_licensed_arms", "illegal_unlicensed_arms"]),
    "pocso": ("SLL", ["protection_of_children_from_sexual_offences", "protection_children_sexual_offences"]),
    "gambling": ("SLL", ["gambling_act", "other_regulatory_enforcement_gambling"]),
    "cyber_crimes_total": ("CYBER", "__ALL__"),
    "crimes_against_women_total": ("CRIME_AGAINST_WOMEN", "__ALL__"),
}


def download() -> None:
    import requests

    RAW.mkdir(parents=True, exist_ok=True)
    for fname, (_, path) in FILES.items():
        r = requests.get(PORTAL + path, timeout=120)
        r.raise_for_status()
        (RAW / fname).write_bytes(r.content)
        print("downloaded", fname, len(r.content), "bytes")


def download_github() -> None:
    import requests

    RAW_GH.mkdir(parents=True, exist_ok=True)
    for fname, url in {**HIST_FILES, GEO_FILE: GEO_URL}.items():
        r = requests.get(url, timeout=120)
        r.raise_for_status()
        (RAW_GH / fname).write_bytes(r.content)
        print("downloaded", fname, len(r.content), "bytes")


def load_historical() -> pd.DataFrame:
    """2001-2014 district-wise IPC crimes for police units now in Telangana."""
    frames = []
    for fname, url in HIST_FILES.items():
        df = pd.read_csv(RAW_GH / fname)
        df.columns = [c.strip().upper() for c in df.columns]
        df = df.rename(columns={"STATES/UTS": "STATE/UT"})
        df["DISTRICT"] = df["DISTRICT"].str.strip().str.upper()
        df = df[df["STATE/UT"].str.upper().isin(["ANDHRA PRADESH", "TELANGANA"]) & df["DISTRICT"].isin(HIST_UNITS)]
        heads = [c for c in df.columns if c not in ("STATE/UT", "DISTRICT", "YEAR")]
        long = df.melt(id_vars=["STATE/UT", "DISTRICT", "YEAR"], value_vars=heads, var_name="crime_head", value_name="cases")
        long["source_file"] = fname
        long["source_url"] = url
        frames.append(long)
    h = pd.concat(frames, ignore_index=True)
    h["year"] = h["YEAR"].astype(int)
    h["district_name"] = h["DISTRICT"].map(lambda d: HIST_UNITS[d][0])
    h["police_unit"] = h["DISTRICT"].map(lambda d: HIST_UNITS[d][1])
    h["state"] = "Telangana"
    h["unit_type"] = h["police_unit"].map(
        lambda u: "Commissionerate" if "Commissionerate" in u else ("Railway Police" if "Railway" in u else "District Police"))
    h["dataset"] = "IPC_HISTORICAL"
    h["legal_code_era"] = "IPC (pre-2024)"
    h["crime_head"] = h["crime_head"].str.lower().str.replace(r"[^a-z0-9]+", "_", regex=True).str.strip("_")
    h["cases"] = pd.to_numeric(h["cases"], errors="coerce").fillna(0).astype(int)
    h["source_name"] = HIST_SOURCE
    return h


def district_centroids() -> pd.DataFrame:
    """Area-weighted centroid of each old (pre-2016) Telangana district polygon, WGS84."""
    import json

    def ring_centroid(ring):
        a = cx = cy = 0.0
        for (x0, y0), (x1, y1) in zip(ring, ring[1:] + ring[:1]):
            f = x0 * y1 - x1 * y0
            a += f; cx += (x0 + x1) * f; cy += (y0 + y1) * f
        return a / 2, cx, cy

    rows = []
    geo = json.loads((RAW_GH / GEO_FILE).read_text(encoding="utf-8"))
    for feat in geo["features"]:
        g = feat["geometry"]
        polys = g["coordinates"] if g["type"] == "MultiPolygon" else [g["coordinates"]]
        A = CX = CY = 0.0
        for poly in polys:
            a, cx, cy = ring_centroid([tuple(p[:2]) for p in poly[0]])
            A += a; CX += cx; CY += cy
        rows.append({"parent_district_pre2016": feat["properties"]["D_N"].upper(),
                     "parent_district_lat": round(CY / (6 * A), 5), "parent_district_lon": round(CX / (6 * A), 5)})
    return pd.DataFrame(rows)


def load_telangana() -> pd.DataFrame:
    frames = []
    for fname, (dataset, path) in FILES.items():
        df = pd.read_csv(RAW / fname)
        df = df[df["state_name"].str.contains("Telangana", case=False, na=False)]
        heads = [c for c in df.columns if c not in ID_COLS and c not in SUBTOTAL_COLS]
        long = df.melt(id_vars=["year", "district_name", "registration_circles"], value_vars=heads,
                       var_name="crime_head", value_name="cases")
        long["dataset"] = dataset
        long["source_file"] = fname
        long["source_url"] = PORTAL + path
        frames.append(long)
    out = pd.concat(frames, ignore_index=True)
    out["cases"] = pd.to_numeric(out["cases"], errors="coerce").fillna(0).astype(int)
    out["district_name"] = out["district_name"].replace(NAME_FIX).str.strip()
    out["police_unit"] = out["registration_circles"].replace(NAME_FIX).str.strip()
    out["state"] = "Telangana"
    out["legal_code_era"] = out["year"].map(lambda y: "BNS/BNSS (2024+)" if y >= 2024 else "IPC (pre-2024)")
    out["unit_type"] = out["police_unit"].map(
        lambda u: "Commissionerate" if "Commissionerate" in u else ("Railway Police" if "Railway" in u else "District Police"))
    out["source_name"] = SOURCE_NAME
    # NCRB files disagree on the district of some units (e.g. Cyberabad = Hyderabad vs Ranga Reddy);
    # use the district given in the main IPC/BNS table for each unit-year.
    canon = (out[out["dataset"].isin(["IPC", "BNS"])]
             .drop_duplicates(["year", "police_unit"]).set_index(["year", "police_unit"])["district_name"])
    out["district_name"] = [canon.get((y, u), d) for y, u, d in
                            zip(out["year"], out["police_unit"], out["district_name"])]
    cols =["year", "state", "district_name", "police_unit", "unit_type", "dataset", "legal_code_era",
            "crime_head", "cases", "source_name", "source_file", "source_url"]
    return out[cols].sort_values(["year", "police_unit", "dataset", "crime_head"]).reset_index(drop=True)


def build_summary(long: pd.DataFrame) -> pd.DataFrame:
    keys = ["year", "district_name", "police_unit", "unit_type"]
    base = long[keys].drop_duplicates()
    hist = long["dataset"] == "IPC_HISTORICAL"
    for head, (dataset, cols) in KEY_HEADS.items():
        if cols == "__ALL__":
            sel = long[long["dataset"] == dataset]
        else:
            ds = ["IPC", "BNS"] if dataset == "IPC/BNS" else [dataset]
            sel = long[long["dataset"].isin(ds) & long["crime_head"].isin(cols)]
        if head in HIST_KEY_HEADS:
            hcols = [c.lower().replace(" ", "_").replace("/", "_") for c in HIST_KEY_HEADS[head]]
            sel = pd.concat([sel, long[hist & long["crime_head"].isin(hcols)]])
        agg = sel.groupby(keys, as_index=False)["cases"].sum().rename(columns={"cases": head})
        base = base.merge(agg, on=keys, how="left")
    heads = list(KEY_HEADS)
    base[heads] = base[heads].fillna(0).astype("Int64")
    # Heads that a given table does not report are missing (NA), not zero
    base.loc[base["year"] < 2024, "organised_crime_bns"] = pd.NA
    old = base["year"] <= 2014
    not_in_hist = [h for h in heads if h not in HIST_KEY_HEADS]
    base.loc[old, not_in_hist] = pd.NA
    base.loc[base["year"] < 2014, ["stalking", "kidnapping_for_ransom"]] = pd.NA  # heads added in 2014 table
    hist_total = (long[hist & long["crime_head"].isin(["total_cognizable_ipc_crimes", "total_ipc_crimes"])]
                  .groupby(keys, as_index=False)["cases"].sum().rename(columns={"cases": "total_cognizable_ipc_crimes"}))
    base = base.merge(hist_total, on=keys, how="left")
    base["total_cognizable_ipc_crimes"] = base["total_cognizable_ipc_crimes"].astype("Int64")
    heads.append("total_cognizable_ipc_crimes")

    state = base.groupby("year", as_index=False)[heads].sum(min_count=1)
    state[["district_name", "police_unit", "unit_type"]] = ["ALL", "TELANGANA (STATE TOTAL)", "State"]
    base = pd.concat([base, state], ignore_index=True).sort_values(["police_unit", "year"]).reset_index(drop=True)

    base["admin_period"] = pd.cut(base["year"], [0, 2013, 2015, 9999], labels=[
        "Undivided Andhra Pradesh (Telangana region)", "Telangana, 10 districts", "Telangana, 33 districts (2016 reorg)"]).astype(str)

    # Year-over-year % change vs previous *available* year for the same unit (2015-2016 and 2023 are not
    # in the sources). For individual units, don't compare across the 2016 district reorganisation.
    prev_year = base.groupby("police_unit")["year"].shift(1)
    crosses_reorg = (prev_year <= 2014) & (base["year"] >= 2017) & (base["unit_type"] != "State")
    for h in ["murder", "rape", "ndps_drug_cases", "cyber_crimes_total", "crimes_against_women_total"]:
        cur = base[h].astype(float)
        prev = base.groupby("police_unit")[h].shift(1).astype(float).where(lambda s: s != 0)
        base[f"{h}_yoy_pct"] = ((cur - prev) / prev * 100).round(2).mask(crosses_reorg)
    base["prev_year_compared"] = prev_year.mask(crosses_reorg).astype("Int64")

    base["parent_district_pre2016"] = base["police_unit"].map(PARENT_DISTRICT)
    base = base.merge(district_centroids(), on="parent_district_pre2016", how="left")
    base["source_name"] = base["year"].map(lambda y: HIST_SOURCE if y <= 2014 else SOURCE_NAME)
    base["geo_source"] = base["parent_district_lat"].notna().map({True: GEO_SOURCE, False: ""})
    return base


# --- Derived descriptive columns -------------------------------------------------------------
# NCRB district tables have no separate victim age/gender or time-of-day fields. These columns are
# derived ONLY from what the official crime head itself states (e.g. "rape_girls_below_18" ->
# Female, Child); anything the head doesn't state is "Unspecified".
CATEGORY_RULES = [  # (category, regex on crime_head), first match wins
    ("Total / subtotal", r"^total_|_total$"),
    ("Narcotics & excise", r"drug|narcotic|liquor|excise"),
    ("Cyber crime", r"information_technology|women_centric_cyber"),
    ("Sexual offences", r"rape|sexual|pocso|modesty|disrobe|disrbe|voyeur|stalk|sex_hrrsmt|prost|immoral_traffic|unnatural|"
                        r"obscene|pornograph|indecent|assault_on_wom|other_assault_on_women|^itp|_itp|office_premises|work_premises|"
                        r"public_transport|public_places_pathway|shelter_homes|^other_place$|in_public_transport|places_other_than|"
                        r"places_related_to_work|disclosure"),
    ("Domestic & dowry", r"dowry|cruelty_by|cruelty_husband|crlty|domestic_v|miscarr|foeticide|infanticide|child_marriage|"
                         r"abandon|exposure"),
    ("Violent & bodily harm", r"murder|homicide|hurt|hrt_(?!rsh)|acid|vlntrly|suicide|kidnap|kidnp|abduct|abduc|trafficking|"
                              r"exp_traf|missing|^children$|^adults$|boys_18|restraint|wrngful|ransom|terrorist|endangering_life|"
                              r"intimidation|importation|import_girls|procuration|proc_minor|sell|buy|hiring_employing"),
    ("Property crime", r"robbery|dacoity|dcty|theft|burglary|snatching|stolen|stl_prop|trespass|house_breaking|extortion|"
                       r"arson|mischief|misappropriation|breach_of_trust|breach_trust"),
    ("Economic, fraud & organised", r"fraud|cheat|forg|counterf|cntrf|counterfiet|bank|atm|card|chit_fund|negotiable|benami|"
                                    r"corruption|lotter|gambl|organi[sz]ed|macoca|impersonation|currency|resembling_currency"),
    ("Public order & security", r"riot|unlawful_assembly|enmity|tranquil|affray|against_state|offences_state|sovereignty|sedition|"
                                r"religion|election|national_integration|unlawful_activities|arms|explosive|official_secrets|"
                                r"caste_conflict|communal|ethnic|_dispute|quarrel|rivalry|aandolan|harbo|disobedience|"
                                r"disbnc|fake_news|false_fake|integratn|prjudc|national_honour|obstruction|agnst_state|"
                                r"pub_trnqul|enmty"),
    ("Negligence & traffic", r"neglig|negl|neg_|negnc|nglgnt|rsh_|accident|acdnt|hit_and_run|hit_run|rash|driv|"
                             r"motor_vehicle|deaths_due"),
    ("Crimes against SC/ST", r"atrocities|civil_rights|bonded"),
]
FEMALE_RE = (r"wom[ae]n|girl|female|dowry|cruelty_by|cruelty_husband|crlty|domestic_v|miscarr|modesty|voyeur|disrobe|"
             r"disrbe|sex_hrrsmt|sexual_harassment|stalking|^rape|_rape|atmpt_rape|office_premises|work_premises|"
             r"public_transport|public_places_pathway|^other_place$|places_other_than|places_related_to_work|deceitful")
NOT_FEMALE_ONLY_RE = r"cyber_stalking_bullying|foeticide|infanticide"  # victims may be any gender
CHILD_RE = r"girls|below_18|child|minor|pocso|juvenile|infanticide|foeticide|boys_18|^children$|missing_child|prohibition_child"
MIXED_AGE_RE = r"women_child|women_and_girls|women_and_children|import"  # women AND children, or "girls" meaning <21
PLACE_RULES = [
    ("Workplace", r"office_premises|work_premises|work_office|places_related_to_work|at_office"),
    ("Public transport", r"public_transport|pub_trnsprt"),
    ("Shelter home", r"shelter_home"),
    ("Public place / roadway", r"public_places|pub_way|public_way|vicinity_public|in_or_in_the_vicinity|rash_driving|hit_and_run|hit_run"),
    ("Railway", r"rail"),
    ("Online / cyber space", r"^CYBER$"),
]


def add_descriptive_columns(long: pd.DataFrame) -> pd.DataFrame:
    heads = long[["dataset", "crime_head"]].drop_duplicates()
    known = set(zip(heads["dataset"], heads["crime_head"]))

    def describe(dataset: str, head: str) -> dict:
        h = head.lower()
        cat = "Cyber crime" if dataset == "CYBER" else next(
            (c for c, rx in CATEGORY_RULES if re.search(rx, h)), "Other / regulatory")
        if dataset == "CYBER" and h.startswith("total"):
            cat = "Total / subtotal"
        has = lambda rx: bool(re.search(rx, h))
        # gender
        if has(r"boys_18"):
            gender = "Male"
        elif has(NOT_FEMALE_ONLY_RE):
            gender = "Unspecified"
        elif dataset == "CRIME_AGAINST_WOMEN" or has(FEMALE_RE):
            gender = "Female"
        else:
            gender = "Unspecified"
        # age: explicit child markers; explicit adult markers; or a "women" head that has a "girls" twin
        if has(MIXED_AGE_RE) and not has(r"below_18|minor"):
            age = "Unspecified"
        elif has(CHILD_RE):
            age = "Child (<18)"
        elif has(r"above_18|^adults$|abv_18") or (
                "women" in h and (dataset, h.replace("women", "girls")) in known):
            age = "Adult (18+)"
        else:
            age = "Unspecified"
        place = next((p for p, rx in PLACE_RULES if has(rx) or (rx == "^CYBER$" and dataset == "CYBER")), "Unspecified")
        return {"crime_category": cat, "victim_gender": gender, "victim_age_group": age, "place_of_occurrence": place}

    desc = pd.DataFrame([{"dataset": d, "crime_head": c, **describe(d, c)} for d, c in known])
    desc["is_violent"] = desc["crime_category"].isin(["Violent & bodily harm", "Sexual offences"]) | \
        desc["crime_head"].str.contains("dowry_death|acid", regex=True)
    out = long.merge(desc, on=["dataset", "crime_head"], how="left")
    # time: NCRB reports calendar-year counts (no month/time-of-day at district level)
    out["period_start"] = out["year"].astype(str) + "-01-01"
    out["period_end"] = out["year"].astype(str) + "-12-31"
    out["reporting_period"] = "Calendar year"
    out["admin_period"] = pd.cut(out["year"], [0, 2013, 2015, 9999], labels=[
        "Undivided Andhra Pradesh (Telangana region)", "Telangana, 10 districts",
        "Telangana, 33 districts (2016 reorg)"]).astype(str)
    front = ["year", "period_start", "period_end", "reporting_period", "admin_period", "state", "district_name",
             "police_unit", "unit_type", "dataset", "legal_code_era", "crime_head", "crime_category", "is_violent",
             "victim_gender", "victim_age_group", "place_of_occurrence", "cases"]
    return out[front + [c for c in out.columns if c not in front]]


# --- counts_toward_total: which rows may be summed ---------------------------------------------
# NCRB tables store totals, parent heads AND their sub-heads side by side, and the women/cyber files
# repeat heads of the IPC/BNS/SLL tables. Summing every row therefore double counts (docs/data-rules.md
# R1, R2; docs/adr/0009). `counts_toward_total` is True only for rows that can be added to a total:
#   1. total heads                      -> False (they are totals): crime_head matches ^total_ or _total$
#   2. parent heads with sub-heads      -> False (the sub-heads are stored in the same dataset/year/unit)
#   3. CRIME_AGAINST_WOMEN and CYBER    -> False (views that repeat IPC/BNS/SLL heads)
#   4. IPC_HISTORICAL/IPC/BNS/SLL leaf heads -> True
# Rule 2 is an explicit table, checked against the data: dropping these parents makes every
# 2001-2014 unit-year sum equal the published total head exactly (see total_validation.csv).
TOTAL_HEAD_RE = r"^total_|_total$"
VIEW_DATASETS = {"CRIME_AGAINST_WOMEN", "CYBER"}
# IPC_HISTORICAL parent heads, by year range -> heads whose sub-heads are also stored.
HIST_PARENT_HEADS = {
    # 2001-2013 (30 heads): rape = other_rape + custodial_rape; kidnapping_abduction = its two sub-heads;
    # theft = auto_theft + other_theft
    (2001, 2013): ["rape", "kidnapping_abduction", "theft"],
    # 2014 (88 heads): nested heads. kidnapping_abduction_total (also a total head) is the sum of
    # kidnapping_abduction + 4 sub-heads, so it is dropped but `kidnapping_abduction` itself is a leaf here.
    (2014, 2014): [
        "assault_on_women_with_intent_to_outrage_her_modesty", "causing_death_by_negligence",
        "counterfeit_currency_bank_notes", "counterfeiting", "criminal_trespass_burglary", "dacoity",
        "grievous_hurt", "insult_to_the_modesty_of_women", "offences_against_state",
        "offences_promoting_enmity_between_different_groups", "rape", "rape_other_than_custodial",
        "riots", "riots_caste_conflict", "theft",
    ],
}
# 2017+ IPC/BNS/SLL tables list leaf heads only (no total or parent column); there is no official
# total to validate them against, so they are summed as stored.
IPC_FAMILY = ["IPC_HISTORICAL", "IPC", "BNS"]  # datasets validated against an official total head
OFFICIAL_TOTAL_HEADS = ["total_ipc_crimes", "total_cognizable_ipc_crimes"]


def add_counts_toward_total(long: pd.DataFrame) -> pd.DataFrame:
    is_total = long["crime_head"].str.contains(TOTAL_HEAD_RE, regex=True)
    is_view = long["dataset"].isin(VIEW_DATASETS)
    is_parent = pd.Series(False, index=long.index)
    for (y0, y1), heads in HIST_PARENT_HEADS.items():
        is_parent |= (long["dataset"] == "IPC_HISTORICAL") & long["year"].between(y0, y1) & long["crime_head"].isin(heads)
    out = long.copy()
    out["counts_toward_total"] = ~(is_total | is_parent | is_view)
    return out


def build_total_validation(long: pd.DataFrame) -> pd.DataFrame:
    """Per police unit and year: sum of counts_toward_total rows (IPC family only) vs the official total head."""
    fam = long[long["dataset"].isin(IPC_FAMILY)]
    keys = ["year", "police_unit"]
    comp = fam[fam["counts_toward_total"]].groupby(keys, as_index=False)["cases"].sum().rename(columns={"cases": "computed_sum"})
    off = (fam[fam["crime_head"].isin(OFFICIAL_TOTAL_HEADS)].groupby(keys, as_index=False)["cases"].sum()
           .rename(columns={"cases": "official_total"}))
    v = comp.merge(off, on=keys, how="left")
    # statewide row = sum of units, compared with the sum of the unit official totals (only if every unit has one)
    st = v.groupby("year", as_index=False).agg(computed_sum=("computed_sum", "sum"),
                                              official_total=("official_total", lambda s: s.sum(min_count=len(s))))
    st["police_unit"] = "ALL UNITS (sum)"
    v = pd.concat([v, st[v.columns]], ignore_index=True)
    v["diff_pct"] = ((v["computed_sum"] - v["official_total"]) / v["official_total"] * 100).round(4)
    v["ok"] = pd.array([pd.NA if pd.isna(d) else bool(abs(d) <= 1.0) for d in v["diff_pct"]], dtype="boolean")
    v["note"] = v["official_total"].map(lambda t: "" if pd.notna(t) else "no official total available")
    return v.sort_values(["year", "police_unit"]).reset_index(drop=True)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--download", action="store_true", help="re-download raw NCRB files first")
    args = ap.parse_args()
    if args.download or not all((RAW / f).exists() for f in FILES):
        download()
    if args.download or not all((RAW_GH / f).exists() for f in [*HIST_FILES, GEO_FILE]):
        download_github()
    current = load_telangana()
    long = (pd.concat([load_historical()[current.columns], current], ignore_index=True)
            .sort_values(["year", "police_unit", "dataset", "crime_head"]).reset_index(drop=True))
    long = add_counts_toward_total(add_descriptive_columns(long))
    long.to_csv(OUT / "official_crime_stats.csv", index=False)
    validation = build_total_validation(long)
    validation.to_csv(OUT / "total_validation.csv", index=False)
    checked = validation[validation["ok"].notna() & (validation["police_unit"] != "ALL UNITS (sum)")]
    print(f"total_validation.csv: {int(checked['ok'].sum())}/{len(checked)} unit-years within 1% of the official total; "
          f"{int(validation['official_total'].isna().sum())} rows have no official total")
    summary = build_summary(long)
    summary.to_csv(OUT / "telangana_crime_summary.csv", index=False)
    print(f"official_crime_stats.csv: {len(long):,} rows | telangana_crime_summary.csv: {len(summary):,} rows")


if __name__ == "__main__":
    main()
