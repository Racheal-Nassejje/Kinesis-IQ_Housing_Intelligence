"""
Pod 4 - Project 7: 311 Property Standards complaints pipeline.

What it does:
  1. Downloads the City of Toronto 311 Service Requests 2026 ZIP at run time
     (nothing is stored in the repository or in Drive).
  2. Keeps only the creation date, ward and service request type.
     Street names, postal codes, status and the extra column are dropped on load.
  3. Keeps Property Standards requests only, with a real ward and date.
  4. Saves two outputs:
       --counts  complaints per ward per month (Measure 1)
       --events  one event per complaint, in the KinesisIQ events schema
  5. Prints totals only, never rows.

Usage:
  python etl/complaints_run.py --counts complaints_monthly.csv --events complaints_events.jsonl

Expected totals (January to October 2026 file): 17,652 Property Standards requests with a ward,
25 wards x 10 months = 250 ward-month rows.
"""

import argparse
import io
import json
import re
import zipfile
from zoneinfo import ZoneInfo

import pandas as pd
import requests

# The download link copied from the City's 311 dataset page (same link as the notebook)
ZIP_URL = ("https://ckan0.cf.opendata.inter.prod-toronto.ca/dataset/2e54bc0e-4399-4076-b717-351df5918ae7"
           "/resource/99b7f283-7345-4f5a-a126-d078ed4f3419/download/311%20Service%20Requests%202026.zip")

# The 10 column names in the file (the first line of the CSV is a header we skip)
COLS = ["Creation Date", "Status", "Postal3", "Street1", "Street2", "Ward",
        "ServiceRequestType", "Division", "Section", "EXTRA"]

# Only these columns are kept. Everything else is dropped on load.
KEEP = ["Creation Date", "Ward", "ServiceRequestType"]


def download_csv() -> pd.DataFrame:
    """Download the ZIP, open the 2026 CSV inside it, and keep only the columns we need."""
    resp = requests.get(ZIP_URL, timeout=300)
    resp.raise_for_status()
    with zipfile.ZipFile(io.BytesIO(resp.content)) as z:
        # Find the CSV inside the ZIP, whatever folder it sits in
        name = next(n for n in z.namelist() if n.lower().endswith("sr2026.csv"))
        with z.open(name) as f:
            df = pd.read_csv(f, encoding="latin-1", engine="python", header=None,
                             skiprows=1, names=COLS, dtype=str)
    return df[KEEP].copy()


def clean_ward(ward_text) -> str:
    """Remove the ward number in brackets: 'Toronto Centre (13)' becomes 'Toronto Centre'."""
    return re.sub(r"\s*\(\d+\)$", "", str(ward_text)).strip()


def ward_number(ward_text) -> str:
    """Read the ward number from the brackets, two digits: 'Toronto Centre (13)' becomes '13'."""
    m = re.search(r"\((\d+)\)$", str(ward_text))
    return m.group(1).zfill(2) if m else None


def to_utc(local_time) -> str:
    """Turn a Toronto local time into UTC text. Bad values stay None."""
    if pd.isna(local_time):
        return None
    # Attach the Toronto time zone, then convert the time to UTC
    local = local_time.tz_localize(ZoneInfo("America/Toronto"), ambiguous="NaT", nonexistent="NaT")
    if pd.isna(local):
        return None
    return local.tz_convert("UTC").isoformat()


def map_complaint(row_number: int, ward_text, event_time, category: str) -> dict:
    """Make one events-schema record from one complaint. No addresses, no postal codes."""
    return {
        "event_id": f"311-{row_number:06d}",          # source name plus row number
        "source": "311",                              # pipeline name
        "anon_id": None,                              # no person ID in the file
        "site_id": ward_number(ward_text),            # ward number, two digits
        "zone": None,                                 # not defined for this dataset
        "event_time": event_time,                     # Toronto time of the request, in UTC
        "modality": "311 service request",            # kind of record
        "text_input": None,                           # no free text kept
        "payload": {"service_request_type": category},
        "consent_method": None,                       # open data, no consent step
        "consent_scope": None,
        "privacy_token": None,
        "geo_json": None,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Save Property Standards complaint counts and events.")
    parser.add_argument("--counts", required=True, help="output CSV path for the monthly ward counts")
    parser.add_argument("--events", required=True, help="output JSON lines path for the events")
    args = parser.parse_args()

    raw = download_csv()

    # Keep Property Standards requests only (same rule as the notebook, case does not matter)
    ps = raw[raw["ServiceRequestType"].str.contains("Property Standards", case=False, na=False)].copy()

    # Turn the creation date text into real dates (bad values become blank)
    ps["date"] = pd.to_datetime(ps["Creation Date"], errors="coerce")

    # Keep rows with a real ward and a valid date
    ps["WARD"] = ps["Ward"].map(clean_ward)
    ps = ps[ps["WARD"].notna() & (ps["WARD"] != "Unknown") & ps["date"].notna()].copy()

    # Counts output (Measure 1): complaints per ward per month
    ps["month"] = ps["date"].dt.strftime("%Y-%m")
    counts = ps.groupby(["WARD", "month"]).size().reset_index(name="complaints")
    counts.to_csv(args.counts, index=False)

    # Events output (KinesisIQ schema)
    ps = ps.reset_index(drop=True)
    events = [
        map_complaint(i, row["Ward"], to_utc(row["date"]), row["ServiceRequestType"])
        for i, row in ps.iterrows()
    ]
    with open(args.events, "w") as f:
        for e in events:
            f.write(json.dumps(e) + "\n")

    # Print totals only, never rows
    print("Property Standards requests with a ward:", int(counts["complaints"].sum()))
    print("Ward-month rows:", len(counts))
    print("Events:", len(events))
    print("Unique IDs:", len({e["event_id"] for e in events}))
    print("Saved counts:", args.counts)
    print("Saved events:", args.events)


if __name__ == "__main__":
    main()
