# Pod 4 – Abstract Measure Definitions

**Pod:** 4 (Market Actor Tactics & Stock Transition)
**Projects:** 7 (Landlord Asset Management & Displacement Tactics), 8 (Renter & Buyer Stock Transition)
**Status:** Definitions and results. Values are recorded for M6 and M8, the ward groupings, the forecast comparison, and M7 (one-day window, 30 November to 1 December 2026). Fields marked "to confirm" are checked against the portal before the measure is final.

## Purpose

KinesisIQ engineering will rebuild these measures in the production repository. Each definition is written so it can be re-implemented from the source datasets alone, without this team's code.

Each measure has:
- **Definition:** what it represents, in plain language.
- **Formula:** how it is computed.
- **Unit:** the unit of the result.
- **Source:** the dataset and fields.
- **Population filter:** which records are eligible.
- **Null rules:** when the measure is undefined and must stay null, never zero.
- **Ward assignment:** how geography is resolved.
- **Integration note:** guidance for production reuse.

**General principle:** an unmeasured record is not evidence of zero activity. Where coverage is incomplete, the measure stays null.

## Shared geography rules

- **Wards:** City of Toronto 25-ward model (current since 2018-12-01). Exactly 25 ward identifiers are expected.
- **Assignment order:**
  1. Address match to the Address Points reference, or point-in-polygon where coordinates exist.
  2. Source ward field, only where it is unambiguously a 25-ward value.
  3. Unmapped. Pre-2018 ward labels are not reconciled and stay unmapped.
- Each record carries a `geo_method` label: `address_match`, `spatial_join`, `source_ward_field` or `unmapped`.

---

## Project 7 – Landlord Asset Management & Displacement Tactics

### M1 – `complaints_ps` (per ward, per month)

**Definition.** Number of Property Standards service requests made in a ward in a month. These are complaints about building condition. The public file does not say who made each complaint, so this measure does **not** count tenant-initiated requests.

**Formula.** Count of 311 records where `ServiceRequestType` contains "Property Standards", the ward is verified, and the creation date falls in the month (Toronto local time).

**Unit.** Integer count.

**Source.** Property Standards Service Requests (311). Fields: `ServiceRequestType`, `Creation Date`, `Ward`.

**Population filter.** Records with a verified ward. Records with "Unknown" as ward are excluded and reported as a count.

**Null rules.** A ward with no records is zero only when the dataset's ward coverage is at least 80%. Otherwise it is null.

**Ward assignment.** Source ward field (the ward name, with its number in brackets, is stripped to the name).

**Integration note.** Complaints may come from neighbours or inspectors, so this is a signal of building condition, not of tenant action.

### M2 – `major_alteration_permits` (per ward, per month)

**Definition.** Number of building permits for major alterations in a ward in a month. Used as the landlord-capital-work proxy in the brief.

**Formula.** Count of permits where `PERMIT_TYPE` = "Building Additions/Alterations" **and** `WORK` is not "Interior Alterations", with `APPLICATION_DATE` in the month.

**Unit.** Integer count.

**Source.** Building Permits (Active). Fields: `PERMIT_TYPE`, `WORK`, `APPLICATION_DATE`, `STREET_NUM`, `STREET_NAME`, `STREET_TYPE`.

**Population filter.** Applications dated in the analysis window (January to October 2026, to match M1). Permits with no address match are excluded and reported as a count.

**Null rules.** As M1.

**Ward assignment.** Address match on street number, street name, street type and street direction (`STREET_DIRECTION`, e.g. "CHARLES ST E"), against the Address Points reference. Addresses that map to two or more wards are dropped as ambiguous and reported as a count. `WARD_GRID` is not a ward and is not used.

**Integration note.** The definition of "major alteration" is a working definition. It must be confirmed or changed before results are reported. Change it here and recompute M2 and M3 if it changes.

### M3 – `complaint_permit_lag_test` (per ward panel)

**Definition.** Whether a rise in Property Standards complaints in one month is followed by more Major Alteration permits in later months. Reported as a correlation at each lag, using rates per 1,000 addresses so that ward size does not drive the result.

**Formula.**
1. For each ward and month, convert M1 and M2 to a rate per 1,000 addresses in the ward (address count from the Address Points reference).
2. For lag k in {0, 1, 2, 3} months: Pearson correlation between the complaint rate at month t and the permit rate at month t + k, across all ward-month pairs.
3. Robustness: repeat the calculation with Spearman's rank correlation, and again with the ward with the highest total rate removed (leave-one-ward-out).

**Unit.** Correlation coefficient (−1 to 1), with the number of pairs for each lag.

**Source.** M1, M2, and the address count per ward from the Address Points reference.

**Population filter.** Ward-months where both M1 and M2 are non-null.

**Null rules.** Null if fewer than 30 pairs are available for a lag.

**Confidence and diagnostics.** Return the number of pairs and the lag. Report every lag tested, the Spearman values and the leave-one-ward-out values, not only the best result.

**Integration note.** A correlation is not a cause. Both measures may rise together in busy wards. A weak or negative result is still reported. With ten months of data, results are provisional and need a significance test before they are reported as findings.

### M4 – `l5_applications` (per ward, per month)

**Definition.** Number of L5 (Above Guideline Increase) applications in a ward in a month, taken from the LTB Order Catalogue CSV.

**Formula.** Count of orders whose application-code field contains "L5" (codes may be separated by ";", "," or spaces), with the order date in the month, and whose address matches a ward. Ward-months with no matched orders are zero only when matched coverage is at least 80%, as in M1.

**Unit.** Integer count.

**Source.** LTB Order Catalogue (Ontario Data Catalogue), CSV. Fields used: `Applications/Requêtes`, `Order Date/Date de l’ordonnance`, `Rental Unit Address/Adresse du logement locatif`, `Complex Address/Adresse du complexe`. All other fields, including names, are not loaded.

**Population filter.** Addresses in the City of Toronto (Toronto, Scarborough, Etobicoke, North York, York, East York). Orders outside Toronto are excluded and reported as a count. Orders dated outside the analysis window are excluded.

**Null rules.** Zero only when matched coverage is at least 80%. Otherwise null.

**Ward assignment.** The unit address is used. Where it is blank or reads "Multiple Rental", the complex address is used. Unit labels (for example "Unit 4", "Apt 12", "#5") are removed before matching, and a unit number written before a dash (for example "12-34 Main St") is dropped so that "34 Main St" remains. Matching uses street number, street name, street type and direction against the Address Points reference, with full type and direction words shortened to the reference's codes. Addresses that map to two or more wards are dropped and reported as a count. Addresses that do not match are reported as a count, not guessed.

**Implementation.** `etl/run.py` (command: `python -m etl.run ltb_orders`). Tested 1 December 2026 on the January to August 2026 file. For January to July: 808 L5 orders, 181 in Toronto, 154 matched to a ward (85.1%). The script and the notebook agree (full file: 204 Toronto orders, 175 matched by the script after the 1 December fixes).

**Integration note.** Application codes are used as published. Coverage for January to July is 85.1%, above the 80% threshold. Orders are published two to three months after issue, so the most recent months may be incomplete. Eviction reasons, rents and arrears need NLP on the PDF orders, with masking first. That is a separate step and is not part of M4.

### M4b – `eviction_orders` (per ward, per month)

**Definition.** Number of eviction orders in a ward in a month, taken from the LTB Order Catalogue CSV. This is a broad count: it does not separate renovictions from other evictions.

**Formula.** Count of documents with document type "Order" whose application-code field contains L1, L2 or L4 (codes may be combined with ";"), with the order date in the month, and whose address matches a ward. Eviction codes are taken from the Tribunals Ontario form list: L1 (non-payment), L2 (end tenancy and evict), L4 (breach of settlement or order). L3, L9, L10 and L5 are excluded.

**Unit.** Integer count.

**Source.** LTB Order Catalogue (Ontario Data Catalogue), CSV. Fields used: `Document Type/Type de document`, `Applications/Requêtes`, `Order Date/Date de l’ordonnance`, `Rental Unit Address/Adresse du logement locatif`, `Complex Address/Adresse du complexe`.

**Population filter.** Document type "Order" only (excludes ExParte, Review and Amended documents, to avoid double-counting cases). City of Toronto addresses only. Orders outside the window are excluded. Orders outside Toronto and unmatched addresses are reported as counts.

**Null rules.** Zero only when matched coverage is at least 80%. Otherwise null.

**Ward assignment.** As M4.

**Integration note.** Counts orders, not cases. Renovictions cannot be separated from other evictions until the reason text is extracted from the PDF orders, with masking first. Coverage is 83.9% in the current file, and recent months may be incomplete, as for M4.

### M5 – `rentsafeto_watch_share` (per ward)

**Definition.** Share of scored apartment buildings in a ward that are on a watch list. A building is on the watch list if its latest score is below a threshold, or it dropped by a set amount since its previous evaluation. This is the neglect proxy in the brief.

**Formula.** Count of buildings on the watch list ÷ count of scored buildings in the ward. Defined only when the scored count is above zero.

**Unit.** Proportion (0 to 1).

**Source.** RentSafeTO 2023 to Current Evaluation (City of Toronto ArcGIS layer 7, table). The open data page for Apartment Building Evaluation is marked retired, so this layer is used instead. Fields: `RSN` (building ID), `WARD`, `CURRENT_BUILDING_EVAL_SCORE`, `EVALUATION_COMPLETED_ON` (date, `YYYY-MM-DD`), `MOST_CURRENT`. The layer has no field documentation, so field meanings follow its names and the City's public description of the scores.

**Population filter.** Latest evaluation per building. Buildings with no score are not counted as passing or failing. They are left out of the denominator.

**Null rules.** Null when the ward has no scored buildings. Zero is valid only when the ward has scored buildings and none are on the watch list.

**Analyst-set constants.** The threshold score and the drop size are analyst assumptions. They must be set, recorded and used in M5 and in any report.

**Integration note.** A watch-list flag is a building condition indicator, not evidence of demolition or displacement. Current run: 141 of 3,611 buildings on the watch list (3.9%). Four wards have no watch-list buildings. Scarborough North has only 9 scored buildings, so its share is unstable.

### M5b – `rentsafeto_watch_events` (per ward, per month)

**Definition.** Number of RentSafeTO evaluations in a ward in a month that meet a watch-list rule. This is the monthly series used for the lag test.

**Formula.** Count of evaluations, in the month of `EVALUATION_COMPLETED_ON`, where the score is below `WATCH_SCORE_THRESHOLD` or the score fell by `WATCH_DROP_POINTS` or more since the same building's previous evaluation. Every evaluation is checked, not only the latest one.

**Unit.** Integer count. Used as a rate per 1,000 addresses in the lag test, as in M3.

**Source.** As M5 (layer 7).

**Population filter.** Evaluations with a ward. Evaluations completed January to October 2026 for the lag test.

**Null rules.** Zero where there are no events, only when ward coverage is at least 80%, as in M1. Current coverage is 100%.

**Integration note.** Events are rare (71 in January to October 2026 across 250 ward-months). The lag test is weak (Pearson −0.02 to 0.21 across lags 0 to 3, Spearman −0.02 to 0.18). It shows no clear link between watch-list evaluations and later permits. The result must be reported as weak.

---

## Project 8 – Renter & Buyer Stock Transition

### M6 – `str_registrations` (per ward, per snapshot)

**Definition.** Number of registered short-term rentals in a ward at a snapshot date.

**Formula.** Count of registration records in the ward at the snapshot date.

**Unit.** Integer count.

**Source.** Short-Term Rentals Registration (City of Toronto, Municipal Licensing & Standards, table, refreshed daily). Fields used: `ward_name` (ward), `ward_number`, and `property_type`. The operator registration number, address, unit, postal code and `_id` are dropped on load and not stored, not even as a hash. Only ward and property-type counts are saved. The file has no registration date, so each snapshot is a count taken on the download date.

**Population filter.** Records with a verified ward.

**Null rules.** As M1.

**Integration note.** A single snapshot is a stock, not a change. The file's snapshot date must be recorded from the download, not assumed. Baseline snapshot 2026-11-30: 8,586 registrations, matching the source row count, across 124 ward-and-property-type rows (saved as `str_snapshot_2026-11-30.csv`). Spadina-Fort York has 2,616 (about 30%). An earlier snapshot dated 2026-11-28 was recorded only as a total of 8,587; its ward-level counts were not kept, so it cannot be used for M7. M7 becomes calculable at the next daily snapshot.

### M7 – `str_conversion_rate` (per ward, between snapshots)

**Definition.** Change in short-term rental count in a ward between two snapshots, relative to the earlier count.

**Formula.** (`str_registrations` at later snapshot − `str_registrations` at earlier snapshot) ÷ `str_registrations` at earlier snapshot. Defined only when the earlier count is above zero.

**Unit.** Proportion. Positive values mean growth.

**Source.** M6 at two or more snapshots.

**Population filter.** Wards with a verified ward at both snapshots.

**Null rules.** Null when only one snapshot exists. M7 now has two snapshots (30 November and 1 December 2026), so it is calculated, with the one-day limit stated in its results.

**Integration note.** Growth in registrations does not show that long-term rental homes were converted. The measure is a signal only, and the report must say so.

### M8 – `rental_homes_demolished` and `rental_homes_replaced` (per ward)

**Definition.** Number of rental homes demolished in a ward under rental demolition permits, and the number of rental homes replaced, from the City's demolition and replacement records. Used as the stock-loss measure for Project 8. Replacement ratio = replaced ÷ demolished.

**Formula.** Sum of `Total Rental Homes for Demolition` (and `Total Rental Homes Replaced`) by ward. `net_change` = replaced − demolished. `replacement_ratio` = replaced ÷ demolished, defined only where demolished is above zero.

**Unit.** Integer count of homes. `replacement_ratio` is a proportion (replaced ÷ demolished).

**Source.** Demolition and Replacement of Rental Housing Units (City of Toronto, City Planning, table, refreshed quarterly; last refreshed 9 November 2026). Fields used: `(Post 2018) Ward` (a two-digit ward number, matched to the ward name through the Address Points map), `Total Rental Homes for Demolition`, `Total Rental Homes Replaced`, and `Date the Rental Demolition Permit was Issued` (month/day/year). Addresses are not used.

**Population filter.** All rows with a ward (174 of 174 in the current file). Scope: demolition and conversion applications for six or more rental units, from 1 January 2017 onward (City Housing Data Hub definition).

**Null rules.** Zero where a ward has no rows, because coverage is 100%. `replacement_ratio` is null where demolished is zero.

**Ward assignment.** Source ward number, padded to two digits and mapped to the ward name.

**Integration note.** Permit dates are missing for 113 of 174 rows, which hold 4,410 of the 7,145 homes demolished (about 62%). A trend over time can therefore use only the 61 dated rows (2,735 homes) and must be labelled as partial. Ward totals use all rows. Citywide totals: 7,145 homes demolished, 7,254 replaced, replacement ratio about 1.02 (run of 30 November 2026).

---

## Forecast check (Project 7, permits)

### F1 – `permit_forecast_check` (per ward, per month)

**Definition.** How well simple forecasts predict the monthly count of Major Alteration permits per ward (M2). This is the forecast check the brief asks for, at baseline level.

**Formula.** Train on M2 for January to July 2026, and test on August to October 2026. Three forecasts: (a) each ward's July count, (b) each ward's average over January to July, (c) the city-wide average over January to July. Errors: MAE (mean absolute error) and RMSE (root mean squared error).

**Unit.** Permits per ward per month (errors in the same unit).

**Source.** M2.

**Population filter.** Ward-months in the test period (75 in the current run). Ward-months with no M2 value are excluded.

**Null rules.** As M2.

**Integration note.** Result: ward average MAE 2.21, RMSE 2.98; city average MAE 2.80, RMSE 3.68; last month MAE 2.61, RMSE 3.33. The ward average is best, so the ward matters, but the forecast is rough. The test covers three months and ten months of data, so it is provisional.

---

## Machine learning (Pod 4): L5 forecast

**Definition.** Predicted number of L5 orders in a ward next month, using this month's measures.

**Target.** `target_next`: the L5 count in the next month, for the same ward (M4 at month t+1).

**Inputs.** This month's `l5_orders` (M4), `complaints_rate` (M1, per 1,000 addresses) and `permits_rate` (M2, per 1,000 addresses).

**Split.** By time. Training on targets February to April 2026 (75 rows, 25 wards × 3 months). Testing on targets May and June 2026 (50 rows). No shuffling.

**Models compared.** (1) Linear regression on the three inputs. (2) Last month's count (this month's L5 count used as next month's forecast). (3) Ward average of the training targets. (4) City average of the training targets.

**Scores.** MAE and RMSE on the test rows. Lower is better.

**Result.** City average MAE 0.72, RMSE 0.83; linear regression MAE 0.73, RMSE 0.87; ward average MAE 0.78, RMSE 1.04; last month MAE 0.98, RMSE 1.50. The city average is best. Results are provisional (50 test rows).

**Notebook.** Forecast cell in `fixed2_pod4_HousingMeasures.ipynb`.

## Unsupervised: ward grouping (Pod 4)

**Features per ward.** Total L5 orders January to July 2026 (M4), average complaint rate (M1), average permit rate (M2). Scaled before clustering.

**Method.** K-means. Groups from 2 to 5 compared with the silhouette score (k=2 0.64, k=3 0.40, k=4 0.38, k=5 0.37).

**Result.** k=2 separates Spadina-Fort York and Toronto Centre from the other 23 wards; the score is driven by these two outliers. k=2 (used): Spadina-Fort York and Toronto Centre form one group with the highest complaint and permit rates; the other 23 wards form the second group.

## Unsupervised: STR ward grouping (Project 8)

**Definition.** Group label for each ward, based on the mix of short-term rental registration types in the ward at a snapshot.

**Features per ward.** Share of each property type: the M6 count for that type divided by the M6 total for the ward. Shares are scaled before clustering.

**Method.** K-means (random seed 0, 10 starts). Groups from 2 to 5 compared with the silhouette score: k=2 0.64, k=3 0.40, k=4 0.38, k=5 0.37 (L5 total, complaint rate and permit rate per ward, 1 December). k=2 is used because it scores clearly highest.

**Result (snapshot 2026-11-30).** Group 0, 7 central wards: condominiums 37%, apartments 10%, single or semi-detached houses 38%. Group 1, 18 wards: single or semi-detached houses 75%, condominiums 10%.

**Integration note.** Descriptive only. This uses one snapshot, so the groups show today's mix, not a trend. Scaling gives rarer property types more weight, so a few-point change in condominium share can move a ward between groups. Recompute the groups whenever a new snapshot is added.

## Analyst-set constants

| Constant | Value | Reason |
|---|---|---|
| `MIN_GEO_COVERAGE` | 0.80 | Coverage gate below which zero-filling is suppressed |
| `MIN_PAIRS_LAG_TEST` | 30 | Minimum ward-month pairs for M3 |
| `LAG_MONTHS_TESTED` | 0 to 3 | Lags tested in M3 |
| `WATCH_SCORE_THRESHOLD` | 70 | M5 and M5b watch-list score. Chosen by the team. Tested with 60 (stricter) and 80 (looser) |
| `WATCH_DROP_POINTS` | 10 | M5 and M5b watch-list drop. Chosen by the team. Tested with 15 (stricter) and 5 (looser) |
| `MAJOR_ALTERATION_RULE` | Working definition (see M2) | Pending confirmation |

Any re-implementation must record which constants were changed and recompute the affected measures.


## Results added 1 December 2026

**M7 (str_conversion_rate, change in registrations).** Snapshots: 30 November 2026 (8,586 registrations) and 1 December 2026 (8,585). Citywide change: -1. Seven of 124 ward-and-property-type rows changed, each by exactly 1. Ward net changes: Toronto-Danforth +1, Don Valley North -1, Scarborough-Rouge Park -1; all other wards unchanged. The window is one day, so the result is reported as stable and not as a trend.

**Project 8 supervised model (exploratory).** Unit: 20 wards with demolition records. Target: homes demolished per ward (7,145 in total, matching the source). Input: share of apartments and condominiums in the ward's STR registrations. Correlation between the input and the target: 0.51. Leave-one-out test: mean absolute error 265 for the linear model against 267 for the mean baseline; root-mean-square error 456 against 397. The model does not beat the baseline and is not used for prediction. Limits: 20 rows, one STR snapshot with no time dimension, and ward 13 is taken as Toronto Centre (to be confirmed on the City ward map).


## Update 1 December 2026 (L5 matching and forecast)

- L5 matching: 154 of 181 Toronto L5 orders matched to a ward for January to July 2026 (85.1%); 27 unmatched, reported and not allocated.
- Matching rules now used by `etl/run.py`: unit number before a dash removed; 'Multiple Rental' addresses use the complex address; a match without street direction counts only when it points to one ward.
- Monthly matched L5 totals: January 17, February 14, March 16, April 30, May 22, June 17, July 38 (total 154).
- L5 forecast (50 test rows): city average is best (MAE 0.72); linear regression 0.73; ward average 0.78; last month 0.98. The forecast does not beat a simple average.
- Ward groups: two groups (silhouette 0.64) are used.
- Action: the coordinator confirms the change before submission.
