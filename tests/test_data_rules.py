"""Data-rule checks on the official NCRB files (docs/data-rules.md R1-R3, ADR 0009)."""
from __future__ import annotations

from pathlib import Path

import pandas as pd
import pytest

OFFICIAL = Path(__file__).resolve().parents[1] / "data" / "official"
STATE_TOTAL_UNIT = "TELANGANA (STATE TOTAL)"
OFFICIAL_TOTAL_HEADS = ["total_ipc_crimes", "total_cognizable_ipc_crimes"]


@pytest.fixture(scope="module")
def long() -> pd.DataFrame:
    return pd.read_csv(OFFICIAL / "official_crime_stats.csv")


@pytest.fixture(scope="module")
def summary() -> pd.DataFrame:
    return pd.read_csv(OFFICIAL / "telangana_crime_summary.csv")


def test_row_count_unchanged(long):
    assert len(long) == 62_640


def test_ndps_2024_state_total_is_2183(summary):
    """R3: use the state-total row, never the sum of all units (which doubles it to 4,366)."""
    state = summary[(summary["police_unit"] == STATE_TOTAL_UNIT) & (summary["year"] == 2024)]
    assert len(state) == 1
    assert int(state["ndps_drug_cases"].iloc[0]) == 2183


@pytest.mark.parametrize("year", range(2001, 2015))
def test_counts_toward_total_matches_official_total(long, year):
    """R1: statewide sum of counts_toward_total rows equals the official total head within 1%."""
    h = long[(long["dataset"] == "IPC_HISTORICAL") & (long["year"] == year)]
    official = h[h["crime_head"].isin(OFFICIAL_TOTAL_HEADS)]["cases"].sum()
    computed = h[h["counts_toward_total"]]["cases"].sum()
    assert official > 0
    assert abs(computed - official) / official <= 0.01, (year, computed, official)


def test_views_never_count(long):
    """R2: women and cyber files repeat IPC/BNS/SLL heads."""
    views = long[long["dataset"].isin(["CRIME_AGAINST_WOMEN", "CYBER"])]
    assert len(views) > 0
    assert not views["counts_toward_total"].any()


def test_total_heads_never_count(long):
    totals = long[long["crime_head"].str.contains(r"^total_|_total$", regex=True)]
    assert len(totals) > 0
    assert not totals["counts_toward_total"].any()


def test_validation_file_all_checkable_unit_years_pass():
    v = pd.read_csv(OFFICIAL / "total_validation.csv")
    checked = v[v["official_total"].notna()]
    assert len(checked) > 0
    assert checked["ok"].all()
    # post-2017 years have no official total in the long table: must be marked, not invented
    unchecked = v[v["official_total"].isna()]
    assert (unchecked["note"] == "no official total available").all()
