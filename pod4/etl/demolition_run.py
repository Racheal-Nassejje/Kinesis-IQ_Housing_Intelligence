"""
Pod 4 - Project 8: Rental demolition and replacement pipeline.

What it does:
  1. Downloads the City of Toronto "Demolition and Replacement of Rental Housing Units"
     CSV at run time (nothing is stored in the repository or in Drive).
  2. Keeps only the ward, home counts and permit date. Addresses, file numbers,
     links and _id are dropped on load.
  3. Maps each row to the KinesisIQ events schema (one event per row, counts only).
  4. Checks the totals and saves the events as JSON lines.

Usage:
  python etl/demolition_run.py --out demolition_events.jsonl

Expected totals (30 November 2026 run): 174 events, 61 with a permit date,
7,145 homes demolished, 7,254 homes replaced.
"""

import argparse
import json
from datetime import datetime
from io import StringIO
from zoneinfo import ZoneInfo

import pandas as pd
import requests

CKAN_API = "https://ckan0.cf.opendata.inter.prod-toronto.ca/api/3/action/package_show"
DATASET_ID = "demolition-and-replacement-of-rental-housing-units"

# Only these columns are kept. Everything else is dropped on load.
KEEP = [
    "(Post 2018) Ward",                                 # ward number
    "Total Rental Homes for Demolition",                # homes demolished
    "Total Rental Homes Replaced",                      # homes replaced
    "Date the Rental Demolition Permit was Issued",     # permit date (may be blank)
]


def download_csv() -> pd.DataFrame:
    """Find the CSV resource for the dataset and read it as text (no values changed)."""
    info = requests.get(CKAN_API, params={"id": DATASET_ID}, timeout=60).json()
    csv_res = next(r for r in info["result"]["resources"] if r["format"].upper() == "CSV")
    text = requests.get(csv_res["url"], timeout=120).text
    return pd.read_csv(StringIO(text), dtype=str)


def to_utc(date_text):
    """Turn a date like 09/21/2017 (Toronto local midnight) into UTC text. Missing dates stay None."""
    try:
        local = datetime.strptime(date_text, "%m/%d/%Y").replace(tzinfo=ZoneInfo("America/Toronto"))
        return local.astimezone(ZoneInfo("UTC")).isoformat()
    except (TypeError, ValueError):
        return None  # blank or unreadable date: never guess a date


def map_demo(row_number, row):
    """Make one events-schema record from one demolition row. Counts only, no addresses."""
    return {
        "event_id": f"demolition-{row_number:04d}",
        "source": "demolition",
        "anon_id": None,
        "site_id": str(row["(Post 2018) Ward"]).zfill(2),
        "zone": None,
        "event_time": to_utc(row["Date the Rental Demolition Permit was Issued"]),
        "modality": "rental demolition permit",
        "text_input": None,
        "payload": {
            "homes_demolished": int(row["Total Rental Homes for Demolition"]),
            "homes_replaced": int(row["Total Rental Homes Replaced"]),
        },
        "consent_method": None,
        "consent_scope": None,
        "privacy_token": None,
        "geo_json": None,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Save demolition events in the KinesisIQ schema.")
    parser.add_argument("--out", required=True, help="output JSON lines file")
    args = parser.parse_args()

    raw = download_csv()
    safe = raw[KEEP].copy()
    del raw  # remove the full table from memory

    events = [map_demo(i, row) for i, row in safe.reset_index(drop=True).iterrows()]

    # Print totals only, never rows
    print("Events:", len(events))
    print("Unique IDs:", len({e["event_id"] for e in events}))
    print("Events with a permit date:", sum(e["event_time"] is not None for e in events))
    print("Homes demolished:", sum(e["payload"]["homes_demolished"] for e in events))
    print("Homes replaced:", sum(e["payload"]["homes_replaced"] for e in events))

    with open(args.out, "w") as f:
        for e in events:
            f.write(json.dumps(e) + "\n")
    print("Saved:", args.out)


if __name__ == "__main__":
    main()
