"""
Pod 4 - Project 7: Major Alteration building permits pipeline.

What it does:
  1. Downloads the City of Toronto Building Permits (active permits) CSV and the
     Address Points CSV at run time (nothing is stored in the repository or in Drive).
  2. Keeps only the columns needed for the match: permit type, work, street number,
     street name, street type, street direction, application date. Owner, contractor
     and other columns are dropped on load.
  3. Keeps Major Alteration permits only: PERMIT_TYPE "Building Additions/Alterations",
     with WORK "Interior Alterations" removed (same rule as the notebook).
  4. Matches each permit to a ward by its address (street number, street name, type
     and direction). Addresses that point to two wards are dropped, not guessed.
  5. Keeps applications from 1 January to 31 October 2026.
  6. Saves two outputs:
       --counts  Major Alteration permits per ward per month (Measure 2)
       --events  one event per permit with a ward, in the KinesisIQ events schema
  7. Prints totals only, never rows.

Usage:
  python etl/permits_run.py --counts permits_monthly.csv --events permits_events.jsonl

Expected totals (January to October 2026 file, from the notebook):
  11,358 Major Alteration permits, 10,876 matched to a ward (95.8%),
  1,100 in January to October 2026, 1,066 of them with a ward.
"""

import argparse
import io
import json
from zoneinfo import ZoneInfo

import pandas as pd
import requests

PERMITS_URL = ("https://ckan0.cf.opendata.inter.prod-toronto.ca/dataset/108c2bd1-6945-46f6-af92-02f5658ee7f7"
               "/resource/dfce3b7b-4f17-4a9d-9155-5e390a5ffa97/download/building-permits-active-permits.csv")
ADDRESS_URL = ("https://ckan0.cf.opendata.inter.prod-toronto.ca/dataset/abedd8bc-e3dd-4d45-8e69-79165a76e4fa"
               "/resource/64d4e54b-738f-4cd9-a9e7-8050fac8a52f/download/Address%20Points%20-%204326.csv")

# Only these permit columns are kept. Everything else is dropped on load.
PERMIT_KEEP = ["PERMIT_TYPE", "WORK", "STREET_NUM", "STREET_NAME", "STREET_TYPE",
               "STREET_DIRECTION", "APPLICATION_DATE"]

# Only these address columns are kept
ADDRESS_KEEP = ["ADDRESS_NUMBER", "LINEAR_NAME_FULL", "WARD_NAME"]


def read_csv_from_url(url: str, keep: list) -> pd.DataFrame:
    """Download a CSV and keep only the listed columns. Values are read as text."""
    resp = requests.get(url, timeout=300)
    resp.raise_for_status()
    df = pd.read_csv(io.BytesIO(resp.content), encoding="latin-1",
                     low_memory=False, dtype=str, usecols=keep)
    return df[keep].copy()


def make_key(number: pd.Series, street: pd.Series) -> pd.Series:
    """Build one text key per address, e.g. '32 NINETEENTH ST'. Spaces trimmed, capitals used."""
    return (number.fillna("").str.strip() + " " + street.fillna("").str.strip()) \
        .str.upper().str.replace(r"\s+", " ", regex=True).str.strip()


def build_ward_lookup(addresses: pd.DataFrame) -> pd.DataFrame:
    """One ward per address key. Keys that point to two or more wards are dropped."""
    addresses = addresses.copy()
    addresses["key"] = make_key(addresses["ADDRESS_NUMBER"], addresses["LINEAR_NAME_FULL"])
    wards_per_key = addresses.groupby("key")["WARD_NAME"].nunique()
    ambiguous = wards_per_key[wards_per_key > 1].index
    clean = addresses[~addresses["key"].isin(ambiguous)].drop_duplicates("key")[["key", "WARD_NAME"]]
    return clean


def to_utc(date_value) -> str:
    """Turn an application date (Toronto local midnight) into UTC text. Bad dates stay None."""
    if pd.isna(date_value):
        return None
    local = date_value.tz_localize(ZoneInfo("America/Toronto"), ambiguous="NaT", nonexistent="NaT")
    if pd.isna(local):
        return None
    return local.tz_convert("UTC").isoformat()


def map_permit(row_number: int, ward_name: str, event_time: str) -> dict:
    """Make one events-schema record from one permit. No addresses, no owner or contractor."""
    return {
        "event_id": f"permit-{row_number:06d}",       # source name plus row number
        "source": "permit",                           # pipeline name
        "anon_id": None,                              # no person ID kept
        "site_id": None,                              # ward number is not in the Address Points file
        "zone": None,                                 # not defined for this dataset
        "event_time": event_time,                     # application date, in UTC
        "modality": "major alteration permit",        # kind of record
        "text_input": None,                           # no free text kept
        "payload": {"ward_name": ward_name},          # ward name only
        "consent_method": None,                       # open data, no consent step
        "consent_scope": None,
        "privacy_token": None,
        "geo_json": None,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Save Major Alteration permit counts and events.")
    parser.add_argument("--counts", required=True, help="output CSV path for the monthly ward counts")
    parser.add_argument("--events", required=True, help="output JSON lines path for the events")
    args = parser.parse_args()

    permits = read_csv_from_url(PERMITS_URL, PERMIT_KEEP)
    addresses = read_csv_from_url(ADDRESS_URL, ADDRESS_KEEP)

    # Keep Major Alteration permits only (same rule as the notebook)
    major = permits[permits["PERMIT_TYPE"] == "Building Additions/Alterations"].copy()
    major = major[major["WORK"] != "Interior Alterations"].copy()

    # Match each permit to a ward, using the street direction (E, W, N, S) in the key
    ward_lookup = build_ward_lookup(addresses)
    major["key"] = make_key(major["STREET_NUM"],
                            major["STREET_NAME"].fillna("") + " " +
                            major["STREET_TYPE"].fillna("") + " " +
                            major["STREET_DIRECTION"].fillna(""))
    matched = major.merge(ward_lookup, on="key", how="left")

    # Keep applications from 1 January to 31 October 2026, with bad dates left blank
    matched["date"] = pd.to_datetime(matched["APPLICATION_DATE"], errors="coerce")
    window = matched[(matched["date"] >= "2026-01-01") & (matched["date"] < "2026-11-01")].copy()

    # Keep only permits with a ward. Permits without a ward are counted, not guessed.
    ward_rows = window[window["WARD_NAME"].notna()].copy()

    # Counts output (Measure 2): permits per ward per month
    ward_rows["month"] = ward_rows["date"].dt.strftime("%Y-%m")
    counts = ward_rows.groupby(["WARD_NAME", "month"]).size().reset_index(name="permits")
    counts.to_csv(args.counts, index=False)

    # Events output (KinesisIQ schema)
    ward_rows = ward_rows.reset_index(drop=True)
    events = [
        map_permit(i, row["WARD_NAME"], to_utc(row["date"]))
        for i, row in ward_rows.iterrows()
    ]
    with open(args.events, "w") as f:
        for e in events:
            f.write(json.dumps(e) + "\n")

    # Print totals only, never rows
    print("Major Alteration permits (all dates):", len(major))
    print("Matched to a ward (all dates):", int(matched["WARD_NAME"].notna().sum()))
    print("Permits in Jan-Oct 2026:", len(window))
    print("Permits in Jan-Oct 2026 with a ward:", len(ward_rows))
    print("Ward-month rows:", len(counts))
    print("Events:", len(events))
    print("Unique IDs:", len({e["event_id"] for e in events}))
    print("Saved counts:", args.counts)
    print("Saved events:", args.events)


if __name__ == "__main__":
    main()
