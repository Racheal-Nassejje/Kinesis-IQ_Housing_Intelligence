# KinesisIQ Housing Intelligence: Pod 4

**Market Actor Tactics and Stock Transition**

Pod 4 covers two projects:

- **Project 7: Landlord Asset Management & Displacement Tactics.** L5 (Above Guideline Increase) applications, Property Standards complaints and Major Alteration permits, by City ward and month.
- **Project 8: Renter & Buyer Stock Transition.** Short-term rental (STR) registrations, and rental homes demolished and replaced.

All results are **provisional**. Data is open data from the City of Toronto and the Ontario Landlord and Tenant Board (LTB), and each script downloads its source when it runs.

## Files

| Path | What it is |
|---|---|
| `MEASURES.md` | Measure definitions, rules and results |
| `Pod4_Findings_Report_v2.docx` | Findings report (Projects 7 and 8) |
| `Pod4_Dataset_Pipeline_Report_p8_v7.docx` | Dataset pipeline report (template-based) |
| `Pod4_Presentation_v2.pptx` | Presentation |
| `pod4_HousingMeasures.ipynb` | Project 7 notebook (measures, forecast and ward groups) |
| `etl/` | Pipeline scripts that map each source to the KinesisIQ events schema |

## Scripts (`etl/`)

Run each script from the folder that contains `etl/`.

| Script | Source | Output |
|---|---|---|
| `str_run.py` | Short-term rental registrations (daily) | `--counts` (per ward and type) and `--events` |
| `demolition_run.py` | Demolition and replacement of rental housing units | `--out` (events) |
| `complaints_run.py` | 311 Service Requests 2026 (Property Standards only) | `--counts` (per ward and month) and `--events` |
| `permits_run.py` | Building permits and Address Points (Major Alteration only) | `--counts` (per ward and month) and `--events` |
| `run.py` | LTB Order Catalogue CSV (L5 orders) | `--input`, `--addresses`, `--out` |

Example for the LTB script:

```
python -m etl.run ltb_orders --input ltb_orders.csv --addresses address_points.csv --out events_ltb_orders.csv
```

## Results (provisional)

- **STR registrations:** 8,586 on 30 November 2026; 8,585 on 1 December 2026 (change of -1, treated as stable).
- **Demolition and replacement:** 174 records; 7,145 homes demolished, 7,254 replaced.
- **Property Standards complaints:** 17,652 requests with a ward, January to October 2026, across 25 wards.
- **Major Alteration permits:** 1,100 applications January to October 2026; 1,066 matched to a ward.
- **L5 applications:** January to July 2026, 181 Toronto orders; 154 matched to a ward (85.1%).
- **L5 forecast (test months May and June):** city average MAE 0.72; linear regression 0.73; ward average 0.78; last month 0.98. The forecast does not beat a simple average.
- **Complaint-to-permit lag test (M3):** complaints and permits move together in the same ward and month. The link is strongest in the same month and weakens with each month of lag, so complaints do not appear to come before permits.
- **Permit forecast check (August to October):** ward average MAE 2.21; city average 2.80; last month 2.61. The ward matters, but the forecast is rough.
- **Project 8 supervised model:** exploratory only. It does not beat the mean baseline (MAE 265 against 267), so it is not used for prediction.
- **RentSafeTO watch-list (M5):** 141 of 3,611 buildings (3.9%). The link to permits is weak and unstable, so it is a flag for inspection, not an early warning signal.
- **Ward groups:** two groups (silhouette 0.64): Spadina-Fort York and Toronto Centre form one group, with the highest complaint and permit rates. The other 23 wards form the second group.

## Privacy

- Names, representative names and unit numbers are never stored.
- Case and file numbers are hashed.
- Datasets are downloaded at run time. None are stored in this repository.
- Database passwords are not shared.

## Limitations

- L5 applications are counted from the application codes in the LTB CSV. Full NLP extraction from the PDF orders is future work. The notebook checks 20 PDF orders: names and unit numbers are masked, and reason flags and dollar amounts are counted. No order text is stored.
- The Major Alteration definition is a working definition (building additions and alterations, excluding interior alterations).
- The LTB file covers January to August 2026; the measures use January to July.
- STR has two snapshots so far, so change over time is not yet a trend.
- Demolition permit dates are missing for 113 of 174 records.
