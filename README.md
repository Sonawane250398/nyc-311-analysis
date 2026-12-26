# NYC 311 Service Requests, 2020-2025: Repeat Demand, Response Times, and Demand Forecasting

A data analysis project over the full NYC 311 service request record for
2020-2025: 19,670,947 requests pulled from NYC Open Data, cleaned and stored
as partitioned Parquet, and analyzed with DuckDB and Python. The project
answers four questions: how resolution speed varies by agency, borough and
complaint type; how much of 311 demand is the same location filing the same
complaint again; what the one deadline-like field in the data can and cannot
say about on-time performance; and how well daily request volume can be
forecast. Headline results: 48.8% of all requests are repeats of the same
complaint at the same location within 30 days, agency median resolution
times span roughly a 1,400x range (NYPD 0.88 hours vs TLC 1,211.58 hours),
and a gradient boosting forecaster reached 8.11% MAPE on citywide daily
volume in a 12-month backtest, against 10.07% for a seasonal-naive
baseline. A 7-view Streamlit dashboard presents the findings.

**Live dashboard:** https://nyc-311-analysis25.streamlit.app (deployed
on Streamlit Community Cloud, Dec 25, 2026)

## Dataset

- **Source:** NYC Open Data (Socrata), dataset `erm2-nwe9`, "311 Service
  Requests from 2020 to Present",
  https://data.cityofnewyork.us/resource/erm2-nwe9.json
- **Window and size:** 19,670,947 requests created 2020-01-01 through
  2025-12-31 (per year: 2020: 2,942,024; 2021: 3,220,882; 2022: 3,169,960;
  2023: 3,224,723; 2024: 3,457,597; 2025: 3,655,761). The dataset itself
  now starts at 2020; it no longer contains 2010-2019 data.
- **Acquisition:** the Socrata bulk export endpoint is deprecated, so the
  pull used API pagination by month (half-open created_date intervals,
  ordered by unique_key), 23 analysis columns of the 41 available. No API
  key was used. Raw monthly CSVs (6.3 GB) are kept in `data/raw/`.
- **Storage and engine:** year-partitioned Parquet, 763 MB total
  (`data/parquet/year=YYYY/`), queried with DuckDB; pandas used for small
  result frames. Full data-quality report: `data/QUALITY-REPORT.md`
  (98.64% of requests Closed; 99.72% of Closed rows have a valid
  closed_date; 0 duplicate or NULL unique_keys).
- **Snapshot:** pulled 2026-12-25. The live dataset updates daily; counts
  in this repo describe the pulled snapshot, and per-year counts sit 0-4
  rows below same-day API counts because of that drift.

## Methods in brief

- **Cleaning rules (resolution time):** durations are computed only for
  rows with status = Closed and closed_date >= created_date
  (19,348,919 rows). Headline duration statistics additionally exclude
  durations over 365 days (294,981 rows, headline n = 19,053,938);
  including them moves the overall median from 7.06 h to 7.97 h and the
  p90 from 431.11 h to 533.82 h. Ranked fastest/slowest lists require
  n >= 1,000. Ages of never-closed requests are measured to 2025-12-31
  and are therefore minimum ages.
- **Repeat linkage (strict definition):** location key = BBL where
  present, otherwise the normalized incident_address (key present on
  95.83% of rows). Within each (location, complaint_type) pair, requests
  are ordered by created_date; a request is a 30-day repeat when the
  immediately preceding request at the same location for the same type
  was created within the prior 30 days (a 90-day variant is also
  computed). A repeat is a recurrence, never labeled a failure: it can
  mean an unresolved problem or a genuinely recurring condition. A
  repeat-after-closure is a 30-day repeat whose predecessor was already
  recorded Closed when the repeat was filed.
- **SLA scope:** `due_date` is populated on only 0.35% of all requests
  (68,961 rows): 68,945 DSNY rows that are 100% Graffiti (the graffiti
  abatement program's own target dates, created_date + 30 days from
  2023 on) plus 16 DPR rows set aside. The SLA analysis covers that
  cohort only. No citywide on-time rate is computed, because no other
  agency records a due date and this project does not invent targets.
- **Forecasting:** daily counts for 71 series (citywide, 53 complaint
  types, 12 agencies, 5 boroughs; segment floor of median daily volume
  >= 20 and >= 1,000 requests in 2025). Seasonal-naive baselines (lag-7
  and lag-364) were computed before any model was fit. The model is
  LightGBM gradient boosting with lag, rolling-mean, calendar, US
  federal holiday, and NOAA Central Park weather features, trained on
  2021-2025 (2020 excluded from training as a COVID-era distortion, used
  only as lag history). Evaluation is a rolling-origin backtest over
  2025: 53 weekly origins, 7-day horizon, MAE and MAPE per series.

## Headline findings

1. **Half of 311 demand is repeat demand.** 9,603,748 requests (48.8% of
   all requests; 50.9% of location-keyed requests) are 30-day repeats
   under the strict linkage. The median gap to the predecessor is 1.04
   days, and 48.6% of repeats arrive within 24 hours. The top 1% of
   repeat locations (4,578) hold 43.2% of all repeats. Highest rates:
   HEAT/HOT WATER 79.0%, Noise - Residential 74.2%; by agency NYPD 61.5%
   and HPD 60.6% vs DSNY 26.3%; by borough Bronx 62.2% vs Staten Island
   31.7%. (`REPEATS.md`)
2. **Most repeats arrive after the earlier request was closed.** For
   59.0% of 30-day repeats (5,666,572), the earlier request was already
   recorded Closed when the repeat was filed, a median of 2.97 days
   after closure: the closest proxy in this data for "the problem came
   back after being marked done." (`REPEATS.md`)
3. **Resolution speed differs by about 1,400x across agencies.** NYPD's
   median resolution is 0.88 h (p90 5.10 h); TLC's is 1,211.58 h
   (50.5 days). The citywide median is 7.06 h against a p90 of 431.11 h
   (18.0 days): the typical request closes fast, the slow tail is very
   slow. Agencies diverged over the window: DSNY's median improved
   45.2% and HPD's 30.0% (2020 vs 2025 cohorts) while TLC's worsened
   190.2% and DOB's 61.5%. (`ANALYSIS.md`)
4. **Housing-condition complaints roughly doubled while total volume
   grew 24.3%.** 2020 to 2025: HEAT/HOT WATER +91.5%, UNSANITARY
   CONDITION +89.6%, PLUMBING +87.2%, PAINT/PLASTER +79.1%. Illegal
   Parking grew fastest of the top 15 (+197.1%) and is now the largest
   single type at 12.60% of all requests. (`ANALYSIS.md`)
5. **A hard core of requests never closes.** 267,087 requests (1.36%)
   were still not Closed at 2025-12-31, with a median age of 1,066 days;
   81.1% are over a year old. The not-closed share is 1.10-1.82% for
   every cohort year, so it does not shrink as cohorts age. Separately,
   zero-duration closures (closed_date = created_date) are 2.30% of
   valid closures overall but 35.67% at DOHMH vs 0.00% at NYPD, which
   marks them as an agency recording practice, not a citywide one.
   (`ANALYSIS.md`)
6. **On-time performance is measurable for exactly one program.** In
   the DSNY Graffiti cohort (n = 68,482 valid closures), 58.55% closed
   after their due_date across 2020-2025. Split by era: 92.62-96.90%
   late for the 2020-2022 backlog cohorts (irregular, far-future target
   dates) vs 43.25-44.12% late for 2023-2025 against the uniform 30-day
   target. (`SLA.md`)
7. **Daily demand is forecastable, and the model beats the honest
   baseline.** Citywide 2025 backtest: model MAPE 8.11% vs 10.07%
   (lag-7) and 10.53% (lag-364); MAE 814.8 vs 1,023.7 requests/day.
   Median complaint-type MAPE 18.24% vs 27.12% (lag-7). The model has
   the lowest MAPE on 65 of 70 segments; its losses (Lead, BRONX, DOB,
   Noise - Residential, Missed Collection) are reported in
   `FORECASTING.md`, not hidden. (`FORECASTING.md`)

## Running the dashboard

The Streamlit app reads only the precomputed CSVs in `data/analysis/`
plus `forecast_results.json`; it never queries the Parquet pull, so it
starts fast and every figure traces to a session write-up.

```sh
.venv/bin/streamlit run dashboard/app.py
```

Then open the Local URL Streamlit prints (default
http://localhost:8501). Streamlit 1.69.0 is installed in the project
venv; if the venv is rebuilt, reinstall with
`.venv/bin/pip install streamlit`. See `dashboard/README.md` for the
headless check and view-by-view notes.

Views (7): Overview; Resolution performance; Repeat demand; Backlog;
DSNY Graffiti SLA (labeled as that program only; there is deliberately
no citywide "% closed after due_date" KPI); Forecast (2025 backtest and
the Jan 1-28, 2026 forward forecast, with weather caveats shown); and
Methods & caveats. The app is deployed on Streamlit Community Cloud
(Dec 25, 2026): https://nyc-311-analysis25.streamlit.app

## Repo map

| Path | Contents |
|---|---|
| `SCOPE.md` | Project scope, verified dataset facts, session-by-session record |
| `ANALYSIS.md` | Session 3: volume, resolution-time gaps, backlog, zero-duration closures |
| `REPEATS.md` | Session 4: strict repeat-complaint linkage analysis |
| `SLA.md` | Session 5: due_date analysis, re-scoped to the DSNY Graffiti cohort |
| `FORECASTING-MODULE.md` | Session 6 design spec (written before the build) |
| `FORECASTING.md` | Session 6: forecasting method, backtest results, forward forecast |
| `dashboard/app.py` | Streamlit dashboard (7 views) |
| `dashboard/README.md` | Dashboard run instructions and deployment notes |
| `scripts/fetch_sample.py`, `scripts/sanity_analysis.py` | Session 1 sample pull and sanity check |
| `scripts/pull_full.py` | Session 2 full pull (Socrata API, monthly pagination) |
| `scripts/to_parquet.py` | Session 2 CSV to partitioned Parquet conversion |
| `scripts/quality_report.py` | Session 2 full-data quality report |
| `scripts/session3_analysis.py` | Session 3 descriptive analyses |
| `scripts/session4_analysis.py` | Session 4 repeat linkage |
| `scripts/session5_analysis.py` | Session 5 DSNY Graffiti SLA analysis |
| `scripts/fetch_weather.py` | Session 6 NOAA GHCN weather download and daily build |
| `scripts/session6_forecasting.py` | Session 6 backtest and forward forecast |
| `data/sample.csv`, `data/sanity_output.txt` | Session 1 sample and its output |
| `data/raw/` | Raw monthly CSVs from the pull (6.3 GB) and pull logs |
| `data/parquet/` | Year-partitioned Parquet working dataset (763 MB) |
| `data/QUALITY-REPORT.md`, `data/quality_results.json` | Session 2 quality report |
| `data/weather/` | NOAA GHCN Central Park raw file and daily weather table |
| `data/analysis/` | All computed extracts: volume/resolution/repeat/SLA CSVs, `session3_summary.json` to `session5_summary.json`, and the forecast outputs (`forecast_backtest_citywide.csv`, `forecast_backtest_segments.csv`, `forecast_2026_jan.csv`, `forecast_series_daily.csv`, `forecast_results.json`) |

## Limitations

- **due_date coverage.** The only deadline-like field is populated on
  0.35% of requests, for one complaint type at one agency (plus 16 DPR
  rows). Per the official field definition it is the date the agency is
  expected to *update* the request under its SLA, not a guaranteed
  resolution deadline. No citywide or agency-wide on-time rate exists in
  this data, and none is claimed anywhere in this project.
- **The E 230th St flag.** Four adjacent Bronx lots (655 and 661 East
  230 Street, 672 and 674 East 231 Street) carry 386,581 requests, 2.0%
  of the city total, virtually all Noise - Residential; one address
  alone averages about 108 requests a day for six years. That volume
  may reflect an exceptionally chronic site, an agency recording
  practice that routes a wider area's complaints to a default address,
  or both. This dataset cannot distinguish the two, so the figures are
  reported as recorded, not as proof about the addresses.
- **Taxonomy artifacts are not trends.** "Request Large Bulky Item
  Collection" was retired after 2022 (zero requests from 2023), and
  DCA exists only in 2020 (its functions sit under DCWP from 2021), so
  neither series is a real demand change. Agency recording practices
  also differ sharply (zero-duration closures: DOHMH 35.67% vs NYPD
  0.00%), so cross-agency speed comparisons partly reflect timestamp
  practices, not only response speed.
- **Repeat linkage coverage.** 4.17% of requests carry neither a BBL
  nor a usable address and cannot be linked; the 48.8% headline treats
  them as non-repeats and is therefore a floor. A BBL is a whole
  building, so same-day repeat clusters for housing types partly
  reflect several households filing about one building-wide condition.
  Chains that began before 2020-01-01 are invisible (left-censoring),
  which slightly understates early-2020 repeat rates.
- **Resolution-time censoring.** Recent cohorts are right-censored
  (some slow 2025 requests are still open), which biases recent-year
  medians down; the worsening agency trends appear despite that bias.
  Headline durations cap at 365 days, as documented in Methods.
- **Forecast weather caveats.** Backtest weather is *observed* weather,
  so the reported accuracy is an upper bound on operational accuracy; a
  live forecast would also carry weather-forecast error. The Jan 2026
  forward forecast uses 2021-2025 month-day climatology means, not
  observed 2026 weather. Weather comes from a single station (Central
  Park) standing in for five boroughs, and v1 has no event features;
  the largest 2025 misses are January weekend and holiday-weekend days,
  where unmodeled day-specific effects dominate. MAPE also distorts on
  thin segments (flagged in `FORECASTING.md`); MAE is reported
  everywhere alongside it.
- **Snapshot state.** Statuses and dates are as recorded in the
  2026-12-25 pull; later agency updates to these records are not
  reflected.

## Draft resume bullets (DRAFT - not yet added to any resume)

Choice for bullet (c): the dashboard/engineering bullet. It is the
stronger of the two candidates because it evidences an end-to-end,
runnable deliverable built on the project's own data stack, while the
SLA finding's real strength (showing that a citywide on-time rate
cannot be computed from this data) is a caveat that reads weakly as a
one-line resume claim.

- Analyzed 19.7M NYC 311 service requests (2020-2025) in Python and SQL (DuckDB over partitioned Parquet), using strict same-location, same-complaint-type record linkage to show that 48.8% of all requests are 30-day repeats, and that 59.0% of repeats were filed a median of 2.97 days after the earlier request had already been closed.
- Forecasted daily NYC 311 demand with LightGBM gradient boosting on lag, calendar, holiday, and NOAA weather features, reaching 8.11% MAPE citywide on a 12-month rolling-origin backtest vs 10.07% for a seasonal-naive baseline, with a median complaint-category MAPE of 18.2% vs 27.1%.
- Built and deployed a 7-view Streamlit dashboard over precomputed aggregates from the 19.7M-row dataset, covering resolution performance, repeat demand, backlog, a program-scoped SLA view, and backtested forecasts, with methods and data caveats documented in the app itself (live: https://nyc-311-analysis25.streamlit.app).
