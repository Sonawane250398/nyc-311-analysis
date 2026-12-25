# NYC 311 (2020-2025) - Session 3: Core Descriptive Analyses

Generated 2026-12-25 from `data/parquet/` (19,670,947 requests) with DuckDB.
Script: `scripts/session3_analysis.py`. CSV extracts: `data/analysis/`.
All numbers below are computed from the loaded data; every median/percentile
carries its n.

## Cleaning rules (applied exactly, per data/QUALITY-REPORT.md)

- Resolution-duration stats use only rows with status = Closed and
  closed_date >= created_date: **19,348,919 rows** ("valid closed").
- Headline duration stats additionally exclude durations over 365 days:
  294,981 valid-closed rows excluded, leaving **n = 19,053,938**. Of the
  excluded rows, 122,028 have a closed_date after 2025-12-31 (future-dated
  closures; the quality report's counts of 294,885 long durations and 131,515
  future closures were taken over all rows carrying both dates, a slightly
  wider set than valid-closed).
- Sensitivity: with the over-365-day rows included, the overall median rises
  7.06 h -> 7.97 h (+13%), p90 rises 431.11 h -> 533.82 h (+24%), and the mean
  more than doubles, 224.39 h -> 537.39 h - the cap matters for the tail and
  the mean, barely for the median.
- Ranked "fastest/slowest" lists require n >= 1,000.
- "Open" means any status other than Closed in the pulled snapshot; ages of
  open requests are measured from created_date to 2025-12-31 (end of the
  analysis window), so they are minimum ages.
- Agency x year and type x year figures group by year created, not year closed.

## Headline findings

1. **Resolution speed differs by three orders of magnitude across agencies.**
   NYPD closes at a median of 0.88 h (n = 8,622,427; p90 5.10 h). TLC is the
   slowest agency at a median of 1,211.58 h - 50.5 days (n = 146,354;
   p90 3,842.56 h) - roughly 1,400x NYPD's median. By complaint type the same
   split appears: noise and parking types close in about an hour, while
   UNSANITARY CONDITION (median 268.29 h, 11.2 days; n = 603,403), PLUMBING
   (213.32 h; n = 342,248) and PAINT/PLASTER (192.16 h; n = 319,175) form the
   slow tail.
2. **Housing-condition complaints roughly doubled while overall volume grew
   24%.** Total requests rose from 2,942,024 (2020) to 3,655,761 (2025).
   HEAT/HOT WATER grew 91.5% (165,016 -> 315,948), UNSANITARY CONDITION 89.6%,
   PLUMBING 87.2% and PAINT/PLASTER 79.1%. Illegal Parking grew fastest of the
   top 15, up 197.1% (194,281 -> 577,257), and is now the single largest type
   at 12.60% of all requests.
3. **The typical request closes fast; the slow tail got slower.** Overall
   median resolution is 7.06 h but p90 is 431.11 h (18.0 days;
   n = 19,053,938). By year created, the median stayed in a 5.87-9.49 h band
   across 2020-2025, while p90 rose from 359.19 h (2020) to a peak of
   550.21 h (2023) and was still 401.43 h in 2025.
4. **Agencies are diverging, not converging.** Comparing requests created in
   2020 vs 2025: DSNY's median improved 45.2% (59.67 h -> 32.72 h) and HPD's
   improved 30.0% (113.09 h -> 79.19 h) even as HPD's volume grew 86%. Over
   the same span TLC's median worsened 190.2% (567.64 h -> 1,647.48 h,
   68.6 days), DOB's worsened 61.5% (171.67 h -> 277.18 h) and DOT's 48.1%
   (31.37 h -> 46.45 h).
5. **A hard core of requests never closes.** 267,087 requests (1.36% of all)
   are still not Closed, with a median age of 1,066 days (2.9 years) at
   2025-12-31; 216,737 of them (81.1%) are over a year old and 178,362
   (66.8%) over two years. 53,420 date from 2020. DPR (74,125) and DOT
   (62,830) hold the largest open counts. The not-closed share is 1.10-1.82%
   for every cohort year 2020-2025 - roughly constant despite older cohorts
   having had far longer to close.
6. **Instant (zero-duration) closures are concentrated in a few agencies.**
   Overall 444,908 of 19,348,919 valid closures (2.30%) have
   closed_date = created_date. DOHMH records 35.67% of its closures as
   zero-duration (164,594 of 461,421), followed by DOB 12.10% (68,410 of
   565,502), DOT 9.80% (120,009 of 1,224,937) and DEP 6.88% (70,452 of
   1,023,888). NYPD records zero zero-duration closures in 8,622,604 and HPD
   0.12% - so "instant closure" is an agency workflow/recording practice, not
   a citywide one.
7. **Demand is concentrated in repeat locations (preview).** 90.8% of all
   requests (17,860,860 of 19,670,947) come from locations that appear 5 or
   more times in 2020-2025; 479,522 of 989,033 distinct locations (48.5%) are
   such repeat locations. Method: location key = BBL when present, otherwise
   the upper-cased trimmed incident_address (key present on 95.83% of rows).
   This counts all complaint types over six years at building level, so it is
   an upper-bound concentration measure; the strict same-location, same-type,
   30/90-day linkage is Session 4.

## 1. Volume

- By year: 2020: 2,942,024 (14.96%) · 2021: 3,220,882 (16.37%) ·
  2022: 3,169,960 (16.11%) · 2023: 3,224,723 (16.39%) · 2024: 3,457,597
  (17.58%) · 2025: 3,655,761 (18.58%). 2025 is the busiest year; growth
  2020 -> 2025 is +24.3%.
- By agency (20 agencies): NYPD 8,623,531 (43.84%), HPD 3,842,334 (19.53%)
  and DSNY 2,250,271 (11.44%) together take 74.81% of all requests. Next:
  DOT 1,288,026 (6.55%), DEP 1,033,542 (5.25%), DPR 747,152 (3.80%),
  DOB 573,598 (2.92%), DOHMH 481,360 (2.45%). The smallest are 3-1-1 (1 row),
  DOITT (669) and OTI (719).
- By borough: BROOKLYN 5,868,610 (29.83%), QUEENS 4,702,667 (23.91%),
  BRONX 4,216,953 (21.44%), MANHATTAN 3,983,242 (20.25%),
  STATEN ISLAND 823,383 (4.19%); missing 0.20% and Unspecified 0.19%.
- The top 15 complaint types account for 62.16% of all requests. The five
  noise types together (Residential, Street/Sidewalk, Vehicle, Commercial,
  and generic Noise) total 4,350,165 requests, 22.1% of everything.
- Top-15 trend 2020 -> 2025: gainers - Illegal Parking +197.1%,
  Abandoned Vehicle +101.1%, HEAT/HOT WATER +91.5%, UNSANITARY CONDITION
  +89.6%, PLUMBING +87.2%, PAINT/PLASTER +79.1%, Water System +51.7%,
  Blocked Driveway +47.9%, Noise - Commercial +46.1%, Street Condition
  +33.4%, Noise +23.9%, Noise - Residential +13.8%. Decliners:
  Noise - Vehicle -46.8% (81,193 -> 43,223) and Noise - Street/Sidewalk
  -16.3% (206,734 -> 173,049).
- Taxonomy artifact, not a trend: "Request Large Bulky Item Collection"
  (632,148 requests overall) runs 282,109 in 2020 and 303,031 in 2021, falls
  to 47,008 in 2022, and is zero from 2023 on - the category was retired
  after 2022, so its "-100%" is a program/taxonomy change.

## 2. Resolution time (headline set, n = 19,053,938)

- Overall: median 7.06 h, p90 431.11 h (18.0 days), mean 224.39 h.
- By agency (ranked, n >= 1,000): fastest - NYPD median 0.88 h (p90 5.10 h;
  n = 8,622,427), DOHMH 4.85 h (p90 1,496.71 h; n = 384,526 - a bimodal
  pattern: a third of its closures are instant, the rest slow), DHS 5.47 h
  (p90 133.16 h; n = 208,168), OSE 15.03 h, DEP 20.88 h. Slowest - TLC
  1,211.58 h (50.5 days; p90 3,842.56 h; n = 146,354), OOS 1,008.25 h
  (n = 1,111), EDC 884.89 h (p90 4,316.74 h; n = 97,501), DFTA 339.74 h
  (n = 2,602), DOE 304.25 h (n = 7,467), DPR 284.31 h (p90 4,903.02 h,
  204 days - the longest p90 of any large agency; n = 548,599), DOB
  244.90 h (p90 3,159.49 h; n = 547,817). HPD, the second-largest agency,
  sits at 101.93 h (p90 967.04 h; n = 3,824,739); DSNY at 52.72 h
  (p90 242.03 h; n = 2,219,257).
- By top-15 type: fastest - Noise - Street/Sidewalk 0.62 h (n = 1,027,669),
  Noise - Commercial 0.63 h, Noise - Vehicle 0.64 h, Noise - Residential
  0.84 h, Illegal Parking 1.10 h (n = 2,477,914), Blocked Driveway 1.28 h.
  Slowest - UNSANITARY CONDITION 268.29 h (11.2 days; p90 1,454.33 h),
  PLUMBING 213.32 h (p90 1,395.55 h), PAINT/PLASTER 192.16 h
  (p90 1,167.40 h). HEAT/HOT WATER is mid-pack on median (42.67 h;
  n = 1,433,841) but has the tightest tail of the slow group
  (p90 94.38 h, 3.9 days).
- By borough: QUEENS is fastest at median 4.63 h (p90 339.10 h;
  n = 4,527,350), then MANHATTAN 5.79 h (p90 583.14 h), BROOKLYN 7.26 h,
  BRONX 9.73 h. STATEN ISLAND is slowest at 24.00 h (p90 366.49 h;
  n = 792,927) - 5.2x Queens' median despite the lowest volume of the five
  boroughs. Unspecified borough is slower still (53.20 h; n = 34,353).
- Agency x year (median, requests created in that year): improvers -
  DSNY 59.67 h (2020) -> 32.72 h (2025), HPD 113.09 -> 79.19 h,
  DPR 216.93 -> 193.10 h. Worseners - TLC 567.64 -> 1,647.48 h,
  DCWP 28.18 -> 99.16 h, DOB 171.67 -> 277.18 h, DOT 31.37 -> 46.45 h,
  DEP 16.97 -> 21.55 h, NYPD 0.58 -> 1.26 h (still ~1 hour). Two flagged
  cases: DOHMH's median goes from 0.00 h (2020, when instant closures
  dominated) to 24.14 h (2025) - a recording-practice shift as much as a
  speed change; EDC's 2025-cohort median is 7,633.68 h (318 days;
  n = 9,474), consistent with EDC working through aged cases (it also
  carries 29,493 open requests) rather than with typical 2025 service.

## 3. Backlog / open picture

- Status mix overall: Closed 98.64%, In Progress 0.88%, Pending 0.30%,
  Open 0.10%, Assigned 0.06%, Started 0.01%, Unspecified 0.01%.
- Not-closed share by year created: 2020: 1.82% (53,420 of 2,942,024) ·
  2021: 1.35% (43,472) · 2022: 1.10% (34,992) · 2023: 1.44% (46,478) ·
  2024: 1.11% (38,418) · 2025: 1.38% (50,307). No downward trend: the
  never-closed share does not shrink for older cohorts.
- The 267,087 open requests by status: In Progress 172,159 (median age
  896 days), Pending 58,598 (median age 1,666 days - the oldest state),
  Open 18,693 (593 days), Assigned 12,152 (995 days), Started 2,740
  (1,156 days), Unspecified 2,744 (968 days).
- By agency, open counts concentrate in DPR 74,125 (median age 978 days),
  DOT 62,830 (1,594 days), EDC 29,493 (750 days), TLC 27,559 (1,384 days),
  DOHMH 19,939 (1,281 days) and DSNY 16,938 (1,224 days). NYPD, with 43.84%
  of all requests, holds only 428 open requests.

## 4. Closure-quality proxy: zero-duration closures

Share of valid closures (status Closed, closed_date >= created_date) whose
closed_date equals created_date exactly - a proxy for closures recorded
without any elapsed handling time:

| Agency | Zero-duration | Valid closed | Share |
|---|---:|---:|---:|
| DOHMH | 164,594 | 461,421 | 35.67% |
| DOB | 68,410 | 565,502 | 12.10% |
| DOT | 120,009 | 1,224,937 | 9.80% |
| DEP | 70,452 | 1,023,888 | 6.88% |
| DSNY | 14,000 | 2,233,262 | 0.63% |
| DPR | 2,754 | 673,024 | 0.41% |
| HPD | 4,637 | 3,829,564 | 0.12% |
| NYPD | 0 | 8,622,604 | 0.00% |
| All agencies | 444,908 | 19,348,919 | 2.30% |

All other agencies are at 0.04% or below (DHS records exactly 1). The 2.30%
overall matches the quality report's 2.32% (its denominator was all rows
with both dates).

## 5. Repeat-complaint preview

Headline figure: **90.8% of all requests come from locations that filed 5 or
more requests during 2020-2025** (17,860,860 of 19,670,947; 94.75% of the
18,850,872 requests carrying a location key). There are 989,033 distinct
locations, of which 479,522 (48.5%) filed 5+ times. Method: one count per
request at its location key (BBL, else normalized incident_address), all
complaint types, full six-year window. Because a BBL is a whole building and
the window is long, this is a concentration measure and an upper bound on
"repeat problems" - Session 4 computes the strict version (same location and
complaint type within 30/90 days).

## Caveats

- Agency rename: DCA appears only in 2020 (27,905 requests); its functions
  sit under DCWP from 2021 on, so DCA has no 2020-vs-2025 trend and DCWP's
  early years are not like-for-like.
- Recent cohorts are right-censored (some slow 2025 requests are still
  open), which biases recent-year medians down; the worsening trends above
  appear despite that bias.
- Zero-duration and sub-hour closures partly reflect agency timestamp
  practices (e.g., batch or auto-closure), not literal response speed;
  cross-agency comparisons should be read with that in mind.
