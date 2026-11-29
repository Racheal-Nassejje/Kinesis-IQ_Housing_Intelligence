# KinesisIQ Housing Intelligence – Pod 4

**Market Actor Tactics & Stock Transition**

- Project 7: landlord tactics (strategic neglect, AGIs, renovictions)
- Project 8: rental stock transition (long-term rentals becoming short-term or luxury stock)

This folder holds the Pod 4 work for both projects, from data download to findings. Data comes from the Toronto open data portal, downloaded with the shared CKAN client.

## Sources

| Source | Used for | Link | Update frequency | Time span |
|---|---|---|---|---|
| 311 Service Requests - Customer Initiated (311 Toronto) | Project 7: complaints per ward per month (Property Standards category) | open.toronto.ca/catalogue (search "service requests") | Monthly (listed as "Change Requested") | 1 January to 31 October 2026 (last refreshed 8 November 2026; November not yet in the file) |
| Building Permits (Active) | Project 7: Major Alteration permits | open.toronto.ca/dataset/building-permits-active-permits | To record | To record |
| LTB Orders (Ontario catalogue) | Project 7: L5 applications and eviction orders | data.ontario.ca/dataset/landlord-and-tenant-board-ltb-orders | To record | To record |
| Apartment Building Registration (RentSafeTO) | Project 7: building context | open.toronto.ca/dataset/apartment-building-registration | To record | To record |
| Apartment Building Evaluation (RentSafeTO) | Project 7: declining scores (neglect proxy) | open.toronto.ca/dataset/apartment-building-evaluation | To record | To record |
| Short-Term Rentals Registration | Project 8: rental stock | open.toronto.ca/dataset/short-term-rentals-registration | To record | To record |
| Demolition and Replacement of Rental Housing Units | Project 8: stock loss context | open.toronto.ca/dataset/demolition-and-replacement-of-rental-housing-units | To record | To record |
| Investigation Activity (Municipal Licensing and Standards) | Context for complaints | open.toronto.ca/dataset/municipal-licensing-and-standards-investigation-activity | To record | To record |

**Notes on the 311 source**
- The dataset title says "Customer Initiated," but the file does not record who made each request. Whether the label applies to this file is to be confirmed with the guide.
- The Property Standards search on the Toronto catalogue returned no dataset under that name, so the 311 file is found through "service requests."

## Rules everyone follows

| Rule | Detail |
|---|---|
| Event IDs | UUID5 from a fixed source key, so a re-run gives the same ID |
| Times | Stored in UTC. Dates are read as Toronto local midnight |
| Mandatory event fields | event_id, source, modality, event_time, site_id, text_input, payload, geo_json |
| Payload keys | One lowercase word per field, so measures can read them |
| Geography | Resolved to wards once per batch, never one geocoder call per row. Address pairs take precedence |
| Privacy | Names, representative names and exact unit numbers are masked before any extraction from LTB orders. Identifiers are one-way hashes |
| Measures | Each is a calculator that returns a value, with optional confidence and diagnostics. Dashboards call the measure, they do not repeat the formula |
| Dashboard | Only displays results. No data transformations or formulas in the interface |

## Definitions

**Major Alterations (working definition):** Permit type "Building Additions/Alterations," excluding work labelled "Interior Alterations."

## Planned measures

1. Property Standards 311 complaints per ward per month. The public file does not say who made each complaint, so "tenant-initiated" cannot be measured directly.
2. Major Alteration permits per ward per month, with a lag.
3. Whether complaints lead permits. Results are reported even when weak.
4. L5 applications and eviction orders per ward per month, after masking.
5. Declining RentSafeTO evaluation scores per ward, as a neglect proxy.
6. AGI and renoviction indicators per ward from masked LTB orders.
7. Rental stock per ward, and conversion over time if repeated snapshots exist. The goal is to predict neighbourhood shifts.

## Deliverables

- ETL and mapping report, on the pipeline report template (Pod4_LTB_Dataset_Pipeline_Report.docx; pipeline script etl/run.py, command: python -m etl.run ltb_orders; tested 29 November 2026, 151 L5 orders matched to a ward)
- Measures and indicators report, with abstract definitions and business reasons
- Normalized data extraction and ML architecture, built from the local events table
- Findings report, including limitations and any dataset too sparse to support a story
- Dashboard with dynamic arguments: time window, place, resolution (weekly, monthly, yearly) and baseline period
- Presentation of results and early warning signals
- Cross-reference with events from other pods

## Results so far (January to October 2026)

| Measure | Result |
|---|---|
| M1: Property Standards complaints | 17,652 requests with a ward, across 25 wards × 10 months (250 ward-months). 1 request has ward "Unknown" and is excluded |
| M2: Major Alteration permits | 11,378 permits in the file. 1,105 applied January to October 2026; 1,071 of these have a ward (96.9%); 250 ward-months after filling zeros |
| M3: Lag test, counts | Correlation at lag 0 to 3 months: 0.421, 0.369, 0.346, 0.302 |
| M3: Lag test, rates per 1,000 addresses | Pearson at lag 0 to 3 months: 0.68, 0.677, 0.669, 0.638. Spearman: 0.586, 0.511, 0.498, 0.464 |
| M3: Without the most extreme ward (Toronto Centre) | Pearson at lag 0: 0.543. Positive at every lag |
| M4: L5 applications (LTB CSV, Toronto only, January to July 2026) | 808 L5 orders in the file, 181 in Toronto. 151 matched to a ward (83.4%). 175 ward-months after filling zeros; total 151. 30 Toronto orders unmatched and 627 outside Toronto, reported as counts |
| M4b: Eviction orders (L1, L2, L4; document type "Order" only; January to July 2026) | 33,743 eviction orders in the period. 10,056 in Toronto. 8,437 matched to a ward (83.9%). 175 ward-months after filling zeros; total 8,437. 1,619 Toronto orders unmatched. This is a broad count, not a renoviction count |
| M5: RentSafeTO watch-list share (layer 7; score below 70 or a drop of 10 points or more) | 141 of 3,611 buildings on the watch list (3.9%). Highest shares: Scarborough-Rouge Park 14.3% (28 scored), Scarborough Centre 9.6%, York South-Weston 9.2%, Toronto Centre 8.4%. Four wards have none. Scarborough North has 9 scored buildings |
| M5b: RentSafeTO watch-list events, lag test against permits | 71 events in January to October 2026. Pearson 0.081, 0.118, 0.130, 0.212 at lags 0 to 3 months. Spearman 0.179, 0.128, 0.067, −0.023. No clear link; weak and unstable |
| M6: STR registrations per ward (snapshot 28 November 2026) | 8,587 registrations, all with a ward, across 25 wards. Spadina-Fort York 2,616 (about 30%), Toronto Centre 938, University-Rosedale 804. Scarborough North 66, the fewest |
| M8: Rental homes demolished and replaced, per ward (City demolition records, refreshed 9 November 2026) | 7,145 homes demolished and 7,254 replaced across 174 records. Toronto Centre has the most demolished (1,628, about 23%) and a net gain of 111. Toronto-St. Paul's has 1,095 (net −18). Most wards have net change near zero. Five Scarborough and Etobicoke wards have no demolitions (counted as 0). Price-band split (homes with a band recorded, 7,079 of 7,145): high-end share of demolished homes is highest in Spadina-Fort York (28.9% of 173), University-Rosedale (16.6% of 548) and Beaches-East York (13.4% of 97). Toronto Centre has the most demolitions (1,628) but a high-end share of 4.9%. Scarborough-Agincourt shows 19.6%, but on only 56 homes |
| Forecast check: permits per ward per month (F1; train January to July, test August to October 2026) | 75 test ward-months. Ward average: MAE 2.21, RMSE 2.98. City average: MAE 2.80, RMSE 3.68. Last month: MAE 2.61, RMSE 3.33. The ward average is best, so the ward matters, but the forecast is rough |

**What the lag test says.** The link is positive and strongest in the same month. It weakens with each month of lag. There is no sign that complaints come before permits.

**Significance (permutation test, lag 0, 1,000 shuffles).** The observed correlation is 0.68. Shuffling permit months within each ward gives correlations between 0.565 and 0.644 (95% range). None reached 0.68, so p < 0.001 (the smallest value this test can report with 1,000 shuffles). The shuffles stay high because busy wards are busy on both measures. Most of the link comes from which wards are busy. The month-by-month timing adds a smaller amount beyond that.

**Limitations**
- The public 311 file does not record who made each request, so "tenant-initiated" cannot be measured. The measure counts all Property Standards requests.
- The 311 file ends 31 October 2026. The permits file runs into November, but only January to October is used.
- Permit matching: 95.8% of Major Alteration permits matched to a ward. 1,733 addresses map to more than one ward and were dropped. 481 permits did not match and are reported as a count, not guessed.
- Ten months of data. Results are provisional.
- Correlation is not cause. Both measures may rise together in busy wards.
- The Major Alteration definition is a working definition.
- LTB: the file covers January to July 2026 for 2026 (some orders dated 2025 are excluded). Recent months may be incomplete, because orders are published two to three months after issue.
- LTB: L5 counts come from the catalogue CSV (application codes), which has no names or addresses. As a cross-check, 19 of 20 sampled L5 PDF orders mention Above Guideline Increase (the sample was checked in memory only; no text was saved). PII masking of the PDFs is rule-based and imperfect: the name-finder finds no person names in the masked text of the sampled PDFs, but some capitalised words remain unclassified, so no PDF text is stored.
- LTB: eviction reasons, rents and arrears from the PDFs belong to the Unstructured Data and NLP pod (brief, line 77). They are not Pod 4 deliverables and are not done here.
- LTB: ward coverage (83.4% for L5, 83.9% for eviction orders) is close to the 80% rule, so the zero-filling depends on it.
- LTB: eviction orders are a broad count. Renovictions are not yet separated, because the reason text is in the PDF orders and needs NLP with masking.
- ML: seven months of data gives 6 target months and 25 wards. The test set is 50 rows (2 months), so all model results are provisional.
- ML: the ward average beat the linear regression. Adding more months or inputs would be needed before a model could be trusted.
- ML: the two-ward cluster is too small to describe a type of ward; the k=2 score is driven by it.
- RentSafeTO: the brief's Apartment Building Evaluation dataset is marked retired on the open data portal. We use the City's live layer 7 instead (same building scores, updated daily).
- RentSafeTO: the layer has no field documentation. Score meanings follow the City's public description.
- RentSafeTO: the watch-list thresholds (70 and 10 points) are our choice. Tested with (60, 15) and (80, 5). The share levels change a lot (about 3% stricter, up to 60% looser in Scarborough-Rouge Park). The ranking is more stable: Scarborough-Rouge Park is first in all three, and rank agreement with the base is 0.78 (looser) and 0.60 (stricter). Report shares as relative comparisons, with the thresholds stated.
- STR: the file has no registration date, so we have one snapshot only (28 November 2026). It shows the stock of registrations, not change. Measure 7 needs a second snapshot taken later with the same steps.
- STR: operator registration numbers are hashed. Addresses and unit numbers are not loaded.
- Demolitions: permit dates are missing for 113 of 174 rows, holding 4,410 of 7,145 homes (about 62%). A trend over time can use only the 61 dated rows (2,735 homes), and must be labelled partial.
- Demolitions: one row (Willowdale, 66 homes) has the total but no price-band split, so Willowdale's band shares are understated.
- Demolitions: the source is updated quarterly, so the latest refresh may lag.
- Forecast: the test covers three months (75 ward-months), and the model is simple. The brief's machine-learning models (supervised and unsupervised) are not yet built.
- RentSafeTO: watch-list events are rare, so the lag test is weak. It shows no clear link with later permits.

## Machine learning (Pod 4): L5 applications next month, by ward

**Target:** L5 orders in the next month, per ward. **Inputs:** this month's L5 orders, Property Standards complaint rate and permit rate (per 1,000 addresses).
**Split by time:** training on targets February to April 2026 (75 rows, 25 wards × 3 months); testing on targets May and June (50 rows).

| Model | MAE | RMSE |
|---|---|---|
| This month's count used as next month's forecast ("last month" baseline) | 1.84 | 2.44 |
| Ward average (baseline) | 1.28 | 1.69 |
| City average (baseline) | 1.42 | 1.69 |
| Linear regression (supervised) | 1.63 | 1.85 |

Result: the ward average is the best of the four. The linear regression does not beat it on this data. With 75 training rows and three inputs, the learned weights are unreliable, so the result is provisional.

**Unsupervised: grouping wards** (features: total L5 Jan to Jul, average complaint rate, average permit rate; scaled; k-means)
- Silhouette scores: k=2 0.64, k=3 0.41, k=4 0.40, k=5 0.39.
- k=2 separates two wards (Spadina-Fort York and Toronto Centre: high complaints 8.2 and permits 0.95) from the other 23 wards. The high score mostly reflects these two outliers, so it is not a clean two-type split.
- k=3 (used for description): 13 wards with low L5 (2.6 per ward), 10 wards with high L5 (10.7 per ward), and the two downtown wards above.

## Decisions

| Date | Decision |
|---|---|
| 2026-11-27 | Pod 4 covers Projects 7 and 8 only |
| 2026-11-27 | All work goes in the group repository |
| 2026-11-27 | Downloads use the shared CKAN client |
| 2026-11-27 | Major Alterations defined as above (working definition) |
| 2026-11-27 | Eviction forecasting work moved to `archive/` |

## Status

- [ ] Old eviction work moved to `archive/`
- [ ] Raw names file removed from the shared folder and this repository
- [x] Project 7: Major Alteration permits mapped to wards (95.8%; 481 unmatched reported)
- [x] Project 7: 311 and permit measures by ward and month (M1, M2)
- [x] Project 7: lag test run (M3), with robustness checks
- [x] Project 7: significance test for M3 (permutation test)
- [x] Project 7: L5 applications counted by ward and month from the LTB CSV (M4), re-run in the fixed notebook; totals match (808 orders, 181 Toronto, 151 matched, 175 ward-months)
- [~] Project 7: L5 cross-check from the PDFs (19 of 20 sampled mention AGI; masking rule-based, no text stored)
- [-] Eviction reasons, rents and arrears from the PDFs: outside Pod 4 scope (NLP pod)
- [x] Project 7: eviction order counts by ward and month (M4b; codes L1, L2, L4; Order documents only)
- [x] Project 7: RentSafeTO watch-list share per ward (M5) and monthly series with lag test (M5b)
- [x] Project 7: test other watch-list thresholds (60/15 and 80/5)
- [x] Project 7: baseline forecast check for permits (F1). Ward average is best of three
- [x] Pod 4: supervised model (linear regression vs three baselines), trained and tested by time; ward average is best
- [x] Pod 4: unsupervised grouping of wards (k-means; k=2 driven by two outliers)
- [x] Pod 4: Dataset Pipeline Report drafted (team and members omitted; pipeline command tested)
- [x] Pod 4: ETL script for the LTB dataset (etl/run.py), tested on the uploaded file
- [ ] Pod 4: events-table mapping (needs the KinesisIQ events schema)
- [ ] Pod 4: findings report and presentation
- [x] Project 8: STR registrations per ward, snapshot 28 November 2026 (M6)
- [ ] Project 8: second STR snapshot, to measure change (M7)
- [x] Project 8: rental homes demolished and replaced per ward (M8), with the dated-trend limitation
- [x] Project 8: price-band split per ward (high-end share, M8). Small wards are unstable, so report with counts
- [ ] Project 8: rental stock measure
- [ ] Measure definitions written
- [ ] Reports and presentation
