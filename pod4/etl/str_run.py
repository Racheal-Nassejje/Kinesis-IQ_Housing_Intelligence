"""
Pod 4 - Project 8: Short-Term Rental (STR) registration snapshot pipeline.

What it does:
  1. Downloads the City of Toronto Short-Term Rentals Registration CSV at run time
     (nothing is stored in the repository or in Drive).
  2. Keeps only ward and property-type columns. Addresses, unit numbers,
     operator registration numbers, postal codes and row IDs are dropped on load.
  3. Saves two outputs:
       --counts  registrations per ward and property type (the M6 snapshot)
       --events  one event per registration, in the KinesisIQ events schema
  4. Prints totals only, never rows.

Usage:
  python etl/str_run.py --counts str_snapshot.csv --events str_events.jsonl

Expected totals (30 November 2026 run): 8,586 registrations, 124 ward-and-type rows.
"""

import argparse
import json
from datetime import date, datetime
from io import StringIO
from zoneinfo import ZoneInfo

import pandas as pd
import requests

CKAN_API = "https://ckan0.cf.opendata.inter.prod-toronto.ca/api/3/action/package_show"
DATASET_ID = "short-term-rentals-registration"

# Only these columns are kept. Everything else is dropped on load.
KEEP = ["ward_number", "ward_name", "property_type"]


def download_csv() -> pd.DataFrame:
    """Find the CSV resource for the dataset and read it as text (no values changed)."""
    info = requests.get(CKAN_API, params={"id": DATASET_ID}, timeout=60).json()
    resources = info["result"]["resources"]
    csv_res = next(r for r in resources if r["format"].upper() == "CSV")
    text = requests.get(csv_res["url"], timeout=120).text
    return pd.read_csv(StringIO(text), dtype=str)


def build_counts(safe: pd.DataFrame, snapshot: str) -> pd.DataFrame:
    """Count registrations per ward and property type for this snapshot."""
    counts = (
        safe.groupby(["ward_number", "ward_name", "property_type"])
            .size()
            .reset_index(name="registrations")
    )
    counts["snapshot_date"] = snapshot
    return counts


def snapshot_to_utc(snapshot: str) -> str:
    """The snapshot date is the download date, so use Toronto midnight on that day, in UTC."""
    local = datetime.strptime(snapshot, "%Y-%m-%d").replace(tzinfo=ZoneInfo("America/Toronto"))
    return local.astimezone(ZoneInfo("UTC")).isoformat()


def map_str(row_number: int, row, snapshot_utc: str) -> dict:
    """Make one events-schema record from one registration row. No addresses, no operator numbers."""
    return {
        "event_id": f"str-{row_number:05d}",                     # source name plus row number
        "source": "str",                                         # pipeline name
        "anon_id": None,                                         # no operator ID is stored
        "site_id": str(row["ward_number"]).zfill(2),             # ward number, two digits
        "zone": None,                                            # not defined for this dataset
        "event_time": snapshot_utc,                              # snapshot date, not a registration date
        "modality": "short-term rental registration",            # kind of record
        "text_input": None,                                      # no free text kept
        "payload": {                                             # fields the measures read
            "property_type": str(row["property_type"]),
            "snapshot": True,
        },
        "consent_method": None,                                  # open data, no consent step
        "consent_scope": None,
        "privacy_token": None,
        "geo_json": None,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Save a dated STR registration snapshot.")
    parser.add_argument("--counts", required=True, help="output CSV path for the ward counts")
    parser.add_argument("--events", required=True, help="output JSON lines path for the events")
    args = parser.parse_args()

    snapshot = date.today().isoformat()
    raw = download_csv()
    safe = raw[KEEP].copy()
    del raw  # remove the full table from memory

    # Counts output (M6)
    counts = build_counts(safe, snapshot)
    counts.to_csv(args.counts, index=False)

    # Events output (KinesisIQ schema)
    snapshot_utc = snapshot_to_utc(snapshot)
    events = [map_str(i, row, snapshot_utc) for i, row in safe.reset_index(drop=True).iterrows()]
    with open(args.events, "w") as f:
        for e in events:
            f.write(json.dumps(e) + "\n")

    # Print totals only, never rows
    print("Snapshot:", snapshot)
    print("Total registrations:", int(counts["registrations"].sum()))
    print("Ward and property-type rows:", len(counts))
    print("Events:", len(events))
    print("Unique IDs:", len({e["event_id"] for e in events}))
    print("Saved counts:", args.counts)
    print("Saved events:", args.events)


if __name__ == "__main__":
    main()
