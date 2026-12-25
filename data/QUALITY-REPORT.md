# NYC 311 (2020-2025) - Full-Data Quality Report

Generated 2026-12-25 from `data/parquet/` (DuckDB over Parquet, partitioned by year). Source: NYC Open Data dataset `erm2-nwe9`, pulled via Socrata API pagination (bulk export endpoint is deprecated, HTTP 410). All numbers below are computed from the loaded Parquet files.

## Row counts vs live API counts (Dec 25, 2026)

| Year | Loaded | Expected (API) | Drift |
|---|---:|---:|---:|
| 2020 | 2,942,024 | 2,942,025 | -1 |
| 2021 | 3,220,882 | 3,220,883 | -1 |
| 2022 | 3,169,960 | 3,169,961 | -1 |
| 2023 | 3,224,723 | 3,224,727 | -4 |
| 2024 | 3,457,597 | 3,457,597 | +0 |
| 2025 | 3,655,761 | 3,655,762 | -1 |
| **Total** | **19,670,947** | **19,670,947** | **+0** |

created_date range in loaded data: 2020-01-01 00:00:00 to 2025-12-31 23:59:28. Rows with NULL created_date: 0. Note on drift: the loaded total matches the Session 1 total-count query exactly (19,670,947). The Session 1 per-year API counts summed to 19,670,955 - 8 more than that same day's total count (the +/-8 inter-query discrepancy already noted in SCOPE.md). Loaded per-year counts sit 0-4 rows below the per-year API counts, inside that same discrepancy band; the dataset is live and records are occasionally updated or withdrawn between queries.

## Rows by agency

| Agency | Rows | Share |
|---|---:|---:|
| NYPD | 8,623,531 | 43.84% |
| HPD | 3,842,334 | 19.53% |
| DSNY | 2,250,271 | 11.44% |
| DOT | 1,288,026 | 6.55% |
| DEP | 1,033,542 | 5.25% |
| DPR | 747,152 | 3.80% |
| DOB | 573,598 | 2.92% |
| DOHMH | 481,360 | 2.45% |
| DHS | 262,932 | 1.34% |
| TLC | 175,160 | 0.89% |
| EDC | 170,859 | 0.87% |
| DCWP | 110,100 | 0.56% |
| OSE | 70,955 | 0.36% |
| DCA | 27,905 | 0.14% |
| DOE | 8,117 | 0.04% |
| DFTA | 2,605 | 0.01% |
| OOS | 1,111 | 0.01% |
| OTI | 719 | 0.00% |
| DOITT | 669 | 0.00% |
| 3-1-1 | 1 | 0.00% |

Distinct agency codes: 20.

## Status distribution

| Status | Rows | Share |
|---|---:|---:|
| Closed | 19,403,860 | 98.64% |
| In Progress | 172,159 | 0.88% |
| Pending | 58,598 | 0.30% |
| Open | 18,693 | 0.10% |
| Assigned | 12,152 | 0.06% |
| Unspecified | 2,744 | 0.01% |
| Started | 2,740 | 0.01% |
| Cancel | 1 | 0.00% |

## Closed-date validity

- Rows with status = Closed: 19,403,860 (98.64% of all rows)
- Closed rows with a closed_date present: 19,349,938 (99.72% of Closed)
- Closed rows with closed_date >= created_date (fully valid): 19,348,919 (99.72% of Closed)
- Closed rows missing closed_date: 53,922
- Non-Closed rows that nevertheless carry a closed_date: 60,091
- Rows with both dates present: 19,410,029
- Negative durations (closed_date < created_date): 46,219 (0.24% of rows with both dates)
- Zero durations (closed_date = created_date): 450,736 (2.32%)
- Durations over 365 days: 294,885 (1.52%); max duration 3,930 days

## Borough distribution

| Borough | Rows | Share |
|---|---:|---:|
| BROOKLYN | 5,868,610 | 29.83% |
| QUEENS | 4,702,667 | 23.91% |
| BRONX | 4,216,953 | 21.44% |
| MANHATTAN | 3,983,242 | 20.25% |
| STATEN ISLAND | 823,383 | 4.19% |
| (missing) | 38,433 | 0.20% |
| Unspecified | 37,659 | 0.19% |

## Complaint types

Distinct complaint_type values: 275. Top 15:

| Complaint type | Rows | Share |
|---|---:|---:|
| Illegal Parking | 2,478,000 | 12.60% |
| Noise - Residential | 2,287,530 | 11.63% |
| HEAT/HOT WATER | 1,439,231 | 7.32% |
| Noise - Street/Sidewalk | 1,027,860 | 5.23% |
| Blocked Driveway | 934,597 | 4.75% |
| Request Large Bulky Item Collection | 632,148 | 3.21% |
| UNSANITARY CONDITION | 605,816 | 3.08% |
| Street Condition | 410,509 | 2.09% |
| Noise - Vehicle | 374,275 | 1.90% |
| Water System | 364,688 | 1.85% |
| Noise - Commercial | 359,091 | 1.83% |
| Abandoned Vehicle | 348,152 | 1.77% |
| PLUMBING | 343,428 | 1.75% |
| PAINT/PLASTER | 320,063 | 1.63% |
| Noise | 301,409 | 1.53% |

## Missingness on key fields (NULL or empty)

| Field | Missing rows | Share |
|---|---:|---:|
| borough | 38,433 | 0.20% |
| incident_zip | 289,397 | 1.47% |
| facility_type | 18,178,433 | 92.41% |
| descriptor | 158,535 | 0.81% |
| descriptor_2 | 11,170,342 | 56.79% |
| bbl | 2,271,479 | 11.55% |
| incident_address | 820,082 | 4.17% |
| agency | 0 | 0.00% |
| complaint_type | 0 | 0.00% |
| status | 0 | 0.00% |
| closed_date | 260,918 | 1.33% |
| due_date | 19,601,986 | 99.65% |

Of the 19,381,550 rows with a non-empty incident_zip, 19,381,527 (100.00%) are clean 5-digit ZIP codes.

## unique_key integrity

- Total rows: 19,670,947
- Distinct unique_key values: 19,670,947
- Rows with NULL/empty unique_key: 0
- unique_key values appearing more than once: 0
- Rows belonging to duplicated keys: 0

## Caveats for later sessions (computed with the figures above)

- **due_date is effectively a DSNY-only field.** Only 68,961 rows (0.35%) have a
  due_date at all; 68,945 of them are DSNY requests (3.06% of DSNY's 2,250,271
  rows) and the remaining 16 are DPR. The Session 5 SLA-proxy analysis as scoped
  (share of all requests closing after due_date) is therefore only feasible for
  DSNY unless the framing changes.
- **Future-dated closures exist:** 131,515 rows carry a closed_date after
  2025-12-31; the maximum closed_date is 2033-03-01. Together with the 46,219
  negative and 450,736 zero durations, resolution-time analysis (Session 3)
  must filter to closed_date >= created_date and should cap or exclude
  implausibly long durations (max observed: 3,930 days).
- **Repeat-linkage coverage (Session 4):** bbl is present on 88.45% of rows and
  incident_address on 95.83%, so address/BBL-based repeat detection has good
  but not complete coverage.
- **facility_type is 92.41% empty and descriptor_2 is 56.79% empty** - both are
  populated only for relevant request categories, not data loss.

