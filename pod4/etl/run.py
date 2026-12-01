"""ETL pipeline for the LTB orders dataset.

Maps each row of the LTB Order Catalogue CSV to the KinesisIQ events table.
Run from the folder that contains the etl/ folder:

    python -m etl.run ltb_orders --input ltb_orders.csv --addresses address_points.csv --out events_ltb_orders.csv

Address Points file (for the ward match), City of Toronto open data:
    https://ckan0.cf.opendata.inter.prod-toronto.ca/dataset/abedd8bc-e3dd-4d45-8e69-79165a76e4fa/resource/64d4e54b-738f-4cd9-a9e7-8050fac8a52f/download/Address%20Points%20-%204326.csv

Names and unit numbers are never loaded or written. Case file numbers are hashed.
"""
import argparse
import hashlib
import json
import re
from zoneinfo import ZoneInfo

import pandas as pd

SOURCE = "ltb_orders"
MODALITY = "ltb_order"
TARGET_CODE = "L5"
TORONTO_CITIES = {"TORONTO", "SCARBOROUGH", "ETOBICOKE", "NORTH YORK", "YORK", "EAST YORK"}

# Columns the pipeline is allowed to load (no name columns)
DOC_ID = "Document ID/Identifiant du document"
FILE_NO = "File Number/Numéro de dossier"
CODES = "Applications/Requêtes"
DOC_TYPE = "Document Type/Type de document"
ORDER_DATE = "Order Date/Date de l’ordonnance"
UNIT_ADDR = "Rental Unit Address/Adresse du logement locatif"
CPLX_ADDR = "Complex Address/Adresse du complexe"
USECOLS = [DOC_ID, FILE_NO, CODES, DOC_TYPE, ORDER_DATE, UNIT_ADDR, CPLX_ADDR]

TYPE_MAP = {"ROAD": "RD", "AVENUE": "AVE", "STREET": "ST", "DRIVE": "DR", "BOULEVARD": "BLVD",
            "CRESCENT": "CRES", "COURT": "CT", "LANE": "LN", "PLACE": "PL", "GARDENS": "GDNS",
            "SQUARE": "SQ", "TERRACE": "TER", "PARKWAY": "PKWY", "CIRCLE": "CIR", "TRAIL": "TRL"}
DIR_MAP = {"WEST": "W", "EAST": "E", "NORTH": "N", "SOUTH": "S"}


def sha(value, prefix):
    """Stable hashed id: the same input always gives the same output."""
    return prefix + hashlib.sha256(str(value).encode("utf-8")).hexdigest()[:16]


def has_target_code(codes):
    """True if the code appears in a list separated by ';', ',' or spaces."""
    return TARGET_CODE in set(re.split(r"[;,\s]+", str(codes).strip()))


def clean_address(unit, complex_addr):
    """Use the unit address unless it is blank or a placeholder; remove unit labels."""
    unit = "" if pd.isna(unit) else str(unit)
    complex_addr = "" if pd.isna(complex_addr) else str(complex_addr)
    text = complex_addr if (not unit.strip() or re.search(r"(?i)Multiple Rental", unit)) else unit
    text = re.sub(r"(?i)\b(unit|apt|apartment|suite|ste|room|rm)\.?\s*[\w-]+", "", text)
    text = re.sub(r"#\s*\w+", "", text)
    # A unit before a dash, e.g. "12-34 Main St" becomes "34 Main St" (same rule as the notebook)
    text = re.sub(r"^\s*\w+\s*-\s*(?=\d)", "", text)
    return re.sub(r"\s+", " ", text).strip()


def match_key(address):
    """'815 Kennedy Road, Scarborough, Ontario' -> '815 KENNEDY RD'."""
    street = address.split(",")[0].strip().upper()
    words = [DIR_MAP.get(TYPE_MAP.get(w, w), TYPE_MAP.get(w, w)) for w in street.split()]
    return " ".join(words)


DIRECTIONS = {"E", "W", "N", "S"}


def strip_direction(key):
    """'1744 DUNDAS ST W' -> '1744 DUNDAS ST'. Keys without a direction are returned unchanged."""
    parts = key.split()
    return " ".join(parts[:-1]) if len(parts) >= 3 and parts[-1] in DIRECTIONS else key


def ward_lookup(addresses_csv):
    """Address key -> ward name, two ways.
    1. Exact key (with direction). Keys that point to two wards are dropped.
    2. Key without direction. Used only when every matching address is in one ward.
    Nothing is guessed: a street split across wards stays unmatched."""
    ap = pd.read_csv(addresses_csv, encoding="latin-1", dtype=str,
                     usecols=["ADDRESS_NUMBER", "LINEAR_NAME_FULL", "WARD_NAME"])
    ap["key"] = (ap["ADDRESS_NUMBER"].fillna("") + " " + ap["LINEAR_NAME_FULL"].fillna("")) \
        .str.upper().str.replace(r"\s+", " ", regex=True).str.strip()

    # Pass 1: exact key
    wards_per_key = ap.groupby("key")["WARD_NAME"].nunique()
    ambiguous = wards_per_key[wards_per_key > 1].index
    clean = ap[~ap["key"].isin(ambiguous)].drop_duplicates("key")
    exact = clean.set_index("key")["WARD_NAME"]

    # Pass 2: key without direction, kept only when it points to one ward
    ap["key_nodir"] = ap["key"].apply(strip_direction)
    wards_per_nodir = ap.groupby("key_nodir")["WARD_NAME"].nunique()
    one_ward = wards_per_nodir[wards_per_nodir == 1].index
    nodir = ap[ap["key_nodir"].isin(one_ward)].drop_duplicates("key_nodir")
    nodir = nodir.set_index("key_nodir")["WARD_NAME"]
    return exact, nodir


def to_utc(order_date):
    """A dated order: 00:00 in Toronto time, stored in UTC."""
    d = pd.to_datetime(order_date, errors="coerce")
    if pd.isna(d):
        return None
    local = d.to_pydatetime().replace(tzinfo=ZoneInfo("America/Toronto"))
    return local.astimezone(ZoneInfo("UTC")).strftime("%Y-%m-%dT%H:%M:%SZ")


def run(input_csv, addresses_csv, out_csv):
    raw = pd.read_csv(input_csv, encoding="utf-8-sig", on_bad_lines="skip", dtype=str, usecols=USECOLS)
    wards, wards_nodir = ward_lookup(addresses_csv)

    addr = raw.apply(lambda r: clean_address(r[UNIT_ADDR], r[CPLX_ADDR]), axis=1)
    city = addr.apply(lambda a: a.split(",")[1].strip().upper() if a.count(",") >= 1 else "")
    in_toronto = city.isin(TORONTO_CITIES)
    keys = addr.apply(match_key)
    # Exact match first; if none, the match without direction (one ward only)
    site = keys.map(wards).fillna(keys.map(wards_nodir))
    site = site.where(in_toronto, "outside_toronto").fillna("unmatched")

    is_l5 = raw[CODES].apply(has_target_code)
    events = pd.DataFrame({
        "event_id": raw[DOC_ID].apply(lambda v: sha(v, "ltb_")),
        "source": SOURCE,
        "anon_id": raw[FILE_NO].apply(lambda v: sha(v, "fn_")),
        "site_id": site,
        "zone": None,
        "event_time": raw[ORDER_DATE].apply(to_utc),
        "modality": MODALITY,
        "text_input": None,
        "payload": [json.dumps({"l5": bool(l5), "codes": str(c), "doctype": str(t)})
                    for l5, c, t in zip(is_l5, raw[CODES], raw[DOC_TYPE])],
        "consent_method": "public_data",
        "consent_scope": "analytics,research",
        "privacy_token": "public",
        "geo_json": None,
    })
    events.to_csv(out_csv, index=False)

    # Summary: counts only
    l5_toronto = is_l5 & in_toronto
    print("Rows read:", len(raw))
    print("Rows with a valid event_time:", events["event_time"].notna().sum())
    print("L5 rows:", int(is_l5.sum()), "| L5 in Toronto:", int(l5_toronto.sum()))
    print("L5 in Toronto matched to a ward:", int((l5_toronto & (site != "unmatched")).sum()))
    print("Duplicate event_id values:", int(events["event_id"].duplicated().sum()))
    print("Written:", out_csv)


def main():
    p = argparse.ArgumentParser(description="Run an ETL pipeline")
    p.add_argument("dataset", choices=[SOURCE])
    p.add_argument("--input", required=True, help="the LTB orders CSV")
    p.add_argument("--addresses", required=True, help="the address points CSV")
    p.add_argument("--out", default="events_ltb_orders.csv", help="where to save the events table")
    a = p.parse_args()
    run(a.input, a.addresses, a.out)


if __name__ == "__main__":
    main()
