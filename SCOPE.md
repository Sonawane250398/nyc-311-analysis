# NYC 311 Service Requests — Portfolio Project Scope

**Goal:** a flagship data-analyst portfolio project on real, large-scale public data.
Target resume bullet (to be finalized only with numbers computed from the full pull):

> "Analyzed NYC 311 service requests (2020-2025) using Python and SQL; identified the
> top drivers of repeat complaints and response-time gaps across agencies and
> boroughs; published a live dashboard."

## Verified dataset facts (Session 1, 2026-12-25, all from live Socrata API queries)

- **Source:** NYC Open Data (Socrata), dataset `erm2-nwe9`, "311 Service Requests from
  2020 to Present", https://data.cityofnewyork.us/resource/erm2-nwe9.json
- **Total rows (all years in dataset): 23,595,816**
- **Rows for 2020-2025 (project window): 19,670,947**
- **Date coverage: 2020-01-01 to present (max created_date 2026-12-24 at check time).
  Zero rows before 2020.** NYC has re-scoped this dataset: despite the older
  "2010 to Present" name, `erm2-nwe9` no longer contains 2010-2019 data.
- **Per-year row counts (created_date):**
  2020: 2,942,025 · 2021: 3,220,883 · 2022: 3,169,961 · 2023: 3,224,727 ·
  2024: 3,457,597 · 2025: 3,655,762 · 2026 (partial, still updating): 3,924,869
- **Columns: 41 real fields** (+ 4 Socrata computed-region columns). No API key needed
  at low query volume.

### ⚠️ Correction to the draft bullet
The earlier draft said "30M+". The live data does not support that figure: the whole
dataset is 23.6M rows and the 2020-2025 window is **19.7M rows**. The final bullet
must use the verified count (e.g., "19.7M+ NYC 311 service requests, 2020-2025") or
the window must be extended. Do not publish "30M+".

### Fields that matter for this project
| Field | Type | Use |
|---|---|---|
| `unique_key` | text | Row identity; repeat-complaint linkage key candidate |
| `created_date` | timestamp | Request start; all time filtering |
| `closed_date` | timestamp | Resolution time = closed − created |
| `agency` / `agency_name` | text | Responding agency (NYPD, HPD, DSNY, DOT, DEP, DOB, DPR, TLC, …) |
| `complaint_type` | text | Top-level topic (Noise - Residential, HEAT/HOT WATER, Illegal Parking, …) |
| `descriptor`, `descriptor_2` | text | Sub-topic detail for driver analysis |
| `status` | text | Closed / Open / In Progress / Pending / … — closure-rate denominators |
| `due_date` | timestamp | Agency SLA-based expected update date; SLA-proxy analysis (see caveats) |
| `resolution_action_updated_date` | timestamp | Last agency action; staleness checks |
| `borough` | text | BROOKLYN / QUEENS / MANHATTAN / BRONX / STATEN ISLAND (+ "Unspecified") |
| `incident_zip`, `community_board`, `council_district`, `police_precinct` | text | Finer geography for repeat-location analysis |
| `facility_type` | text | City-facility requests (e.g., Precinct, School) vs street/address |
| `incident_address`, `street_name`, `bbl`, `latitude`, `longitude` | text/number | Repeat-complaint detection: same address / same BBL filing again |
| `open_data_channel_type` | text | Submission channel (Phone, Online, Mobile, …) |

### Known data caveats (verified or from official field definitions)
- `due_date` is when the agency is *expected to update* the SR under its SLA, not a
  guaranteed resolution deadline — any "SLA" framing must say so.
- `borough` includes an "Unspecified" value; some rows lack usable geography.
- Resolution-time analysis must filter to `status = 'Closed'` with a valid
  `closed_date >= created_date`; open/in-progress rows are right-censored.
- The dataset updates daily, so counts drift slightly between queries (observed:
  ±8 rows between two same-day count methods).

## Session 1 feasibility proof (done)
- Sample: first 5,000 requests of 2024 pulled via API → `data/sample.csv`
  (16 analysis columns). Scripts: `scripts/fetch_sample.py`, `scripts/sanity_analysis.py`;
  full output in `data/sanity_output.txt`.
- Engine used: **pandas 3.1.2 + DuckDB 2.0.1** in project venv (`.venv/`). Sample loads
  and computes cleanly.
- Sample findings (⚠️ pipeline proof only — the sample is Jan 1, 2024 only, a holiday,
  so NYPD/noise/fireworks are heavily over-represented; these are NOT project findings):
  - 99.5% of sampled requests Closed; **99.7% of closed rows have a valid closed_date**,
    0 rows with closed_date before created_date.
  - Top agencies in sample: NYPD 3,197 · HPD 868 · DSNY 259.
  - Median resolution varies enormously by type/agency even in this skewed sample:
    Noise - Residential 0.59 h vs HEAT/HOT WATER 31.0 h; NYPD 0.71 h vs DOB 672.7 h —
    confirms the response-time-gap analysis has real signal to find.

## Analysis questions the project will answer
1. **Response-time gaps:** How do median and p90 resolution times differ by agency,
   borough, and complaint type? Which agency × type combinations are the slowest, and
   are gaps widening or narrowing 2020 → 2025?
2. **Repeat-complaint drivers:** Which addresses / BBLs / ZIPs generate repeat requests
   for the same complaint type? What share of all requests are repeats within 30/90
   days at the same location, and which complaint types and agencies dominate repeats?
   (Repeat volume = unresolved root causes — the operational story of the project.)
3. **SLA-style performance:** What share of requests close after their `due_date`?
   Which agencies/types miss most, and how does on-time performance trend by year?
4. **Closure quality:** What share of requests never close, stay open longest, or get
   closed and then re-filed (reopen proxy via repeat filings)?

## Full-data acquisition strategy (Session 2)
- Window: 2020-01-01 → 2025-12-31 = **19,670,947 rows**, 41 columns.
- **Preferred: bulk export.** Socrata full-dataset CSV export
  (`/api/views/erm2-nwe9/rows.csv?accessType=DOWNLOAD`) in one download.
  Size estimate: the 16-column sample runs ~221 bytes/row (~4.4 GB at 19.7M rows);
  the full 41-column CSV will be larger (many sparse text columns) — plan for
  roughly 8-12 GB CSV, then convert once to Parquet (expected ~2-4 GB).
- **Fallback: API pagination.** `$limit=50000` (Socrata max) + `$offset`, ordered by
  `unique_key`, filtered by year — ~394 requests for the full window, or 6 yearly
  pulls of ~55-66 requests each. No key needed at this volume if paced; a free app
  token raises rate limits if throttling appears.
- **Engine: DuckDB** (already installed in `.venv`). Query the Parquet file directly
  with SQL, column pruning on; pandas only for small result frames and plotting.
  This keeps 19.7M rows fast on a laptop-class VM without a database server.
- Keep only the analysis columns listed above in the working Parquet to cut size.

## Session 2 results (done, 2026-12-25)
- **Acquisition:** the bulk export endpoint is deprecated (HTTP 410), so the pull
  used the fallback: Socrata API pagination by month (half-open created_date
  intervals, ordered by unique_key), 23 analysis columns only. Script:
  `scripts/pull_full.py`; raw monthly CSVs in `data/raw/` (6.3 GB, kept).
- **Loaded: 19,670,947 rows** - exactly the Session 1 total-count figure.
  Per-year: 2020: 2,942,024 · 2021: 3,220,882 · 2022: 3,169,960 · 2023: 3,224,723 ·
  2024: 3,457,597 · 2025: 3,655,761 (each 0-4 below the per-year API counts,
  inside the ±8 inter-query discrepancy noted above).
- **Parquet:** `data/parquet/year=YYYY/data_0.parquet`, 763 MB total, ZSTD,
  typed timestamps; query via DuckDB `read_parquet(..., hive_partitioning=true)`.
  Converter: `scripts/to_parquet.py` (per-year; a single partitioned COPY
  OOM-kills on this VM).
- **Quality report:** `data/QUALITY-REPORT.md` (script `scripts/quality_report.py`,
  raw results `data/quality_results.json`). Headlines: 98.64% Closed; 99.72% of
  Closed rows have a valid closed_date; 0 duplicate or NULL unique_keys;
  46,219 negative and 450,736 zero durations; borough "Unspecified" 0.19% +
  missing 0.20%; 275 distinct complaint_types.
- **⚠️ Session 5 impact:** `due_date` is populated on only 0.35% of rows and is
  effectively DSNY-only (68,945 of 68,961 populated values). The SLA-proxy
  analysis needs re-scoping to DSNY or a different framing.
- **Session 3 note:** 131,515 rows have closed_date after 2025-12-31 (max
  2033-03-01); resolution-time work must filter/cap durations as the quality
  report describes.

## Session 3 results (done, 2026-12-25)
- **Deliverables:** `ANALYSIS.md` (findings write-up), `scripts/session3_analysis.py`,
  CSV extracts + `session3_summary.json` in `data/analysis/` (volume_by_year,
  volume_by_agency, volume_by_borough, top15 tables, resolution_by_agency,
  resolution_by_type, resolution_by_borough, agency_year_trend,
  resolution_by_year, status_by_year, zero_duration_by_agency, open tables).
- **Cleaning applied:** durations only on status=Closed with
  closed_date >= created_date (19,348,919 rows); headline stats exclude
  durations > 365 days (294,981 excluded, headline n = 19,053,938); ranked
  lists require n >= 1,000. Sensitivity: including the >365-day rows moves
  the overall median 7.06 h -> 7.97 h and p90 431.11 h -> 533.82 h.
- **Headlines:** overall median resolution 7.06 h vs p90 431.11 h (18.0 days);
  NYPD median 0.88 h vs TLC 1,211.58 h (50.5 days); housing-condition types
  roughly doubled 2020 -> 2025 (HEAT/HOT WATER +91.5%) while volume grew
  24.3%; DSNY median improved 45.2% and HPD 30.0% (2020 vs 2025 cohorts)
  while TLC worsened 190.2% and DOB 61.5%; 267,087 requests never closed
  (median age 1,066 days at 2025-12-31; 81.1% over a year old); zero-duration
  closures are 2.30% overall but 35.67% at DOHMH vs 0.00% at NYPD;
  repeat-location preview: 90.8% of requests come from locations filing 5+
  times (building-level key, all types, full window - strict linkage is
  Session 4).
- **Artifacts flagged:** "Request Large Bulky Item Collection" was retired
  after 2022 (zero from 2023), and DCA exists only in 2020 (renamed/folded
  into DCWP) - neither is a real demand trend.

## Session 4 results (done, 2026-12-25)
- **Deliverables:** `REPEATS.md` (findings write-up),
  `scripts/session4_analysis.py`, CSV extracts in `data/analysis/`
  (repeat_rate_by_type, repeat_rate_by_agency, repeat_rate_by_borough,
  top_repeat_locations, time_to_repeat_by_type,
  repeat_after_closure_by_type) + `session4_summary.json`.
- **Method:** strict chain linkage - location key = BBL else normalized
  incident_address (key on 95.83% of rows); a request is a repeat when
  the immediately preceding request at the same location with the same
  complaint_type was created within 30 days (primary) or 90 days
  (variant). A repeat is a recurrence at the same location for the same
  issue - unresolved problem or recurring condition - never a "failure."
- **Headlines:** 9,603,748 requests are 30-day repeats = 48.8% of all
  requests (50.9% of keyed); 90-day repeats 11,192,734 (56.9% of all).
  Median time-to-repeat 1.04 days; 48.6% of repeats arrive within 24 h
  of the predecessor. Highest repeat rates: HEAT/HOT WATER 79.0%,
  Drug Activity 83.9%, Noise - Residential 74.2%; by agency NYPD 61.5%
  and HPD 60.6% vs DSNY 26.3%; by borough Bronx 62.2% vs Staten Island
  31.7%. Concentration: top 1% of repeat locations (4,578) hold 43.2%
  of all repeats; four adjacent Bronx lots on E 230th/231st Streets
  alone carry 386,581 requests (2.0% of the city total) - flagged in
  REPEATS.md as either an extreme chronic site or an agency
  default-address recording pattern, indistinguishable from this data.
  Repeat-after-closure: 59.0% of 30-day repeats (5,666,572) were filed
  after the earlier request was already Closed, median 2.97 days after
  closure - the "problem came back after being marked done" proxy.
  This replaces Session 3's 90.8% upper-bound concentration preview.

## Session 5 results (done, 2026-12-25, re-scoped to DSNY)
- **Deliverables:** `SLA.md` (findings write-up), `scripts/session5_analysis.py`,
  CSV extracts in `data/analysis/` (`sla_dsny_by_year.csv`, `sla_dsny_by_type.csv`,
  `sla_dsny_by_borough.csv`) + `session5_summary.json`.
- **Re-scope outcome:** the SLA analysis ran on the only cohort that exists -
  the 68,945 DSNY rows carrying a `due_date` (plus 16 DPR rows, all
  "Maintenance or Facility" 2020, set aside). The cohort is **100% Graffiti
  and 100% UNKNOWN channel**: it is DSNY's graffiti-abatement workflow
  (91.14% of DSNY's 75,645 Graffiti requests carry a due_date; none of
  DSNY's other 53 complaint types has any). It is not a sample of DSNY and
  supports no agency-wide or citywide claim.
- **What due_date means in the data:** from 2023 on it is a mechanical
  target - created_date + 30 days exactly (modal and median gap 30 days;
  a secondary 5-9 day cluster in 2024-2025), calendar days with no
  business-day adjustment (32.7% of due dates fall on weekends). In
  2020-2022 the gaps are irregular and far-future (modal 470 / 106 / 146
  days by year), consistent with targets extended on a backlogged queue.
- **Late findings (late = closed_date > due_date; n = 68,482 valid
  closures):** 58.55% late overall, median offset +714.30 h. Regime break
  by cohort year: 96.90% / 96.65% / 92.62% late for 2020 / 2021 / 2022
  (backlog era - the 2020 cohort's median resolution was ~690 days) vs
  43.87% / 44.12% / 43.25% for 2023 / 2024 / 2025 against the uniform
  30-day target. By borough: Staten Island 69.54%, Queens 68.20%,
  Brooklyn 61.87%, Manhattan 48.47%, Bronx 47.92% (era-mixed; see SLA.md).
  By type is a single row - Graffiti is the whole cohort.
- **Citywide SLA is not possible from this dataset** (due_date on 0.35%
  of rows, one type at one agency; no targets recorded for anyone else,
  and none invented). Session 3's percentile timeliness is the honest
  substitute. Dashboard consequence: the "% closed after due_date" KPI
  must be scoped to the DSNY Graffiti cohort or dropped.

## Session 6 results (done, 2026-12-25) - demand forecasting module
- **Deliverables:** `FORECASTING.md` (write-up), `scripts/fetch_weather.py`,
  `scripts/session6_forecasting.py`, outputs in `data/analysis/`
  (`forecast_backtest_citywide.csv`, `forecast_backtest_segments.csv`,
  `forecast_2026_jan.csv`, `forecast_series_daily.csv`,
  `forecast_results.json`). Built exactly per `FORECASTING-MODULE.md`.
- **Setup:** daily aggregates from the Parquet pull; segment floor median
  daily >= 20 (zeros-filled) AND >= 1,000 requests in 2025 -> **71 series**
  (citywide + 53 complaint types + 12 agencies + 5 boroughs). Weather:
  NOAA GHCN Central Park (USW00094728) via AWS S3 open data; coverage
  100.0% of 2020-2025 days for temperature/precipitation/snowfall
  (snow depth 99.95%). Training window 2021-2025 (2020 excluded from
  training as the module's COVID mitigation, used only as lag history).
- **Backtest (rolling origin over 2025, weekly origins, horizon 7,
  observed weather - an upper bound on operational accuracy):** citywide
  MAPE **model 8.11%** vs seasonal-naive lag-7 **10.07%** and lag-364
  **10.53%** (MAE 814.8 vs 1,023.7 / 1,099.6). Model has the lowest MAPE
  on 65 of 70 segments; median type-segment MAPE 18.24% vs 27.12%
  (lag-7). Reported losses: Lead, BRONX, DOB, Noise - Residential (MAPE;
  its MAE beats lag-7), Missed Collection (loses only to lag-364).
  MAPE-distortion flags: EDC / Noise - Helicopter (the same 170,859
  requests in two families; median 54/day, MAPE meaningless - MAE
  37.4 -> 28.2) and Missed Collection (55 zero days in 2025).
- **Forward forecast:** Jan 1-28, 2026 for all 71 series in
  `forecast_2026_jan.csv`, clearly labeled a forecast; weather inputs
  are 2021-2025 month-day climatology means, NOT observed 2026 weather.
  Citywide mean 11,509/day (Jan 2025 actual mean: 11,234/day).

## Session 7 results (done, 2026-12-25) - dashboard
- **Deliverable:** Streamlit app at `dashboard/app.py` (+ `dashboard/README.md`
  with run instructions). Streamlit 1.69.0 installed into the project venv.
  The app reads ONLY the precomputed CSVs in `data/analysis/` plus
  `forecast_results.json` - it never queries the 19.7M-row Parquet pull.
- **Views (7):** Overview (19,670,947 total; volume by year; top types;
  agency and borough mix) · Resolution performance (median/p90 by agency,
  type, borough; agency x year trend on a log scale; citywide median vs p90
  by year) · Repeat demand (48.8% headline; rates by type/agency/borough;
  top repeat locations; repeat-after-closure 59.0%, median 2.97 days) ·
  Backlog (267,087 never-closed; by agency and status; not-closed share by
  cohort year; zero-duration closure proxy) · DSNY Graffiti SLA (due_date
  cohort, labeled as that program only - created + 30-day target, ~43-44%
  late in 2023-2025; **no citywide "% closed after due_date" KPI anywhere
  in the app**, per the Session 5 hard rule) · Forecast (citywide 2025
  backtest actual vs lag-7 vs model; per-segment MAE/MAPE for all 71
  series; segment explorer; Jan 1-28, 2026 forward forecast, with the
  observed-weather and climatology caveats shown in the UI) · Methods &
  caveats (cleaning rules, repeat definition, due_date limitation,
  E 230th St recording-pattern flag, agency recording practices, taxonomy
  artifacts, forecast limits). Every chart carries a one-line takeaway
  quoting the verified session findings.
- **Verification:** all 7 views executed exception-free under Streamlit's
  AppTest (one Altair tooltip bug found and fixed), then the app was
  started headless on port 8765: HTTP 200 on /, clean startup log, server
  stopped after the check. **Not deployed and not pushed to GitHub** -
  Streamlit Community Cloud deployment happens once the repo is on
  GitHub (noted in `dashboard/README.md`).

## Session 8 results (done, 2026-12-25) - final write-up
- **Deliverables:** `README.md` at the project root (GitHub-ready):
  project summary, dataset and acquisition record, methods in brief
  (cleaning rules, strict repeat-linkage definition, DSNY-Graffiti-only
  SLA scope, forecasting method with baselines and rolling-origin
  backtest), the headline findings from Sessions 3-6, dashboard run
  instructions, a repo map, and a limitations section (due_date
  coverage, the E 230th St recording-pattern flag, taxonomy artifacts,
  forecast weather caveats). Every figure was cross-checked against
  its session doc before writing; no conflicts were found among the
  figures used. The README ends with 3 draft resume bullets (marked
  DRAFT, not added to any resume): an analysis bullet (19.7M rows,
  48.8% repeat demand, 59.0% repeat-after-closure at a median 2.97
  days), a forecasting bullet (citywide MAPE 8.11% vs 10.07% baseline;
  median category MAPE 18.2% vs 27.1%), and a dashboard bullet
  (7-view Streamlit app) - chosen over an SLA/data-quality bullet
  because it evidences an end-to-end deliverable, with the reasoning
  stated in the README.
- **Project complete.** All 8 sessions are done: the full 2020-2025
  pull (19,670,947 requests) sits in 763 MB of partitioned Parquet,
  the four analysis questions in this scope have verified answers in
  `ANALYSIS.md`, `REPEATS.md` and `SLA.md`, the forecasting module
  beat its seasonal-naive baselines on a leakage-free 2025 backtest,
  and a verified 7-view Streamlit dashboard presents the findings
  with their caveats attached. What remains outside the session plan
  is publication, not analysis: pushing the repo to GitHub, deploying
  the dashboard to Streamlit Community Cloud, and deciding which of
  the draft bullets (here and in FORECASTING.md) go on the resume.

## Dashboard plan (tool decided in the dashboard session)
Must show, all computed from the full pull:
- KPI header: total requests, % closed, median resolution time, % closed after due_date. ⚠️ Session 5: the due_date KPI is only computable for the DSNY Graffiti cohort (58.55%, n = 68,482) - scope and label it as such, or drop it; it is not a citywide figure.
- Resolution-time explorer: median/p90 by agency, borough, complaint type (filterable).
- Repeat-complaint view: repeat share by type/agency, top repeat locations (ZIP/address).
- Trend view: yearly/monthly volume and response-time trends 2020-2025.
- Forecast view (Session 6): actual vs predicted daily volume across the
  2025 backtest year per selectable segment, model vs baseline MAE/MAPE
  shown side by side, largest-miss callouts, plus the labeled Jan 2026
  forward forecast. Fed by `data/analysis/forecast_backtest_*.csv` and
  `forecast_2026_jan.csv` - never by live queries over the raw pull.
- Candidates: Streamlit app or a web Space page fed by pre-aggregated tables
  (aggregates computed in DuckDB; the dashboard never queries raw 19.7M rows live).

## Session plan
1. **Session 1 (done):** scope + dataset verification + 5,000-row sample sanity check.
2. **Session 2 (done, 2026-12-25):** full 2020-2025 pull, Parquet conversion,
   data-quality report on the full data. Details below.
3. **Session 3 (done, 2026-12-25):** core descriptive analyses - volume,
   response-time gaps (agency × borough × type × year), backlog/open picture,
   zero-duration closure proxy, repeat-location preview. See `ANALYSIS.md`.
4. **Session 4 (done, 2026-12-25):** repeat-complaint analysis (same location + type within 30/90 days). See `REPEATS.md`.
5. **Session 5 (done, 2026-12-25):** SLA analysis, re-scoped to the DSNY
   due_date cohort (which proved to be 100% Graffiti / UNKNOWN channel);
   citywide SLA documented as not possible from this dataset. See `SLA.md`.
6. **Session 6 (done, 2026-12-25):** demand forecasting module
   (FORECASTING-MODULE.md) - baselines, gradient boosting, rolling-origin
   2025 backtest, Jan 2026 forward forecast. See `FORECASTING.md`. This
   session was inserted per the module, pushing dashboard and write-up
   one slot later.
7. **Session 7 (done, 2026-12-25):** dashboard build (Streamlit, 7 views
   incl. the Session 6 forecast view); verified running locally, not yet
   deployed - deployment follows the GitHub push. See Session 7 results.
8. **Session 8 (done, 2026-12-25):** final write-up (root `README.md`);
   3 draft resume bullets finalized using only computed numbers. See
   Session 8 results above. Project complete.
