"""
Pod 4 - Project 8: Short-Term Rental (STR) registration snapshot pipeline.

What it does:
  1. Downloads the City of Toronto Short-Term Rentals Registration CSV at run time
     (nothing is stored in the repository or in Drive).
  2. Keeps only ward and property-type columns. Addresses, unit numbers,
     operator registration numbers and row IDs are dropped on load.
  3. Counts registrations per ward and property type.
  4. Saves the counts as a dated CSV snapshot (counts only, no personal fields).

Usage:
  python etl/str_run.py --out str_snapshot.csv
"""

import argparse
from datetime import date
from io import StringIO

import pandas as pd
import requests

CKAN_API = "https://ckan0.cf.opendata.inter.prod-toronto.ca/api/3/action/package_show"
DATASET_ID = "short-term-rentals-registration"

# Only these columns are kept. Everything else is dropped on load.
KEEP = ["ward_number", "ward_name", "property_type"]


def download_csv() -> pd.DataFrame:
    """Find the CSV resource for the dataset and read it into a table."""
    info = requests.get(CKAN_API, params={"id": DATASET_ID}, timeout=60).json()
    resources = info["result"]["resources"]
    csv_res = next(r for r in resources if r["format"].upper() == "CSV")
    text = requests.get(csv_res["url"], timeout=120).text
    return pd.read_csv(StringIO(text), dtype=str)


def build_counts(raw: pd.DataFrame, snapshot: str) -> pd.DataFrame:
    """Keep the safe columns and count registrations per ward and property type."""
    safe = raw[KEEP].copy()
    counts = (
        safe.groupby(["ward_number", "ward_name", "property_type"])
            .size()
            .reset_index(name="registrations")
    )
    counts["snapshot_date"] = snapshot
    return counts


def main() -> None:
    parser = argparse.ArgumentParser(description="Save a dated STR registration snapshot.")
    parser.add_argument("--out", required=True, help="output CSV path for the counts")
    args = parser.parse_args()

    snapshot = date.today().isoformat()
    raw = download_csv()
    counts = build_counts(raw, snapshot)
    del raw  # remove the full table from memory

    counts.to_csv(args.out, index=False)
    # Print totals only, never rows
    print("Snapshot:", snapshot)
    print("Total registrations:", int(counts["registrations"].sum()))
    print("Ward and property-type rows:", len(counts))
    print("Saved:", args.out)


if __name__ == "__main__":
    main()
