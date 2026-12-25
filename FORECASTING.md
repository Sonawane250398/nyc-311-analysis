# NYC 311 (2020-2025) - Session 6: Demand Forecasting

Generated 2026-12-25, implementing `FORECASTING-MODULE.md` exactly.
Scripts: `scripts/fetch_weather.py`, `scripts/session6_forecasting.py`.
Data out: `data/analysis/forecast_backtest_citywide.csv`,
`forecast_backtest_segments.csv`, `forecast_2026_jan.csv`,
`forecast_series_daily.csv`, `forecast_results.json`.
Every number below is copied from the run output; nothing is pre-stated.

## Method (as built)

- **Aggregates:** daily request counts from `created_date` over the
  19,670,947-row Parquet pull, via DuckDB: citywide plus segments.
- **Segment floor:** median daily count >= 20 (zeros-filled over
  2020-2025) AND >= 1,000 requests in 2025. **71 series** pass: citywide,
  **53 complaint types, 12 agencies, 5 boroughs** (the five named boroughs
  only; "Unspecified"/missing borough is not forecast). Everything below
  the floor is "not forecast," per the module.
- **Baselines first, before any model was fit:** seasonal naive lag-7
  (same weekday last week) and lag-364 (same day last year), both read
  directly from actuals.
- **Model:** LightGBM 4.7.0 gradient boosting (400 trees, learning rate
  0.05, 31 leaves), one model per series per origin. Features: lags
  1/7/14/28 days, rolling means 7/28 (strictly past values only),
  calendar (day of week, month, ISO week, day of year, weekend, trend),
  US federal holiday flags (holiday, day before, day after; Juneteenth
  from 2021), and same-day NOAA weather (tmax, tmin, tavg, precipitation,
  snowfall, snow depth).
- **Training window:** 2021-01-01 up to each forecast origin. 2020 is
  excluded from training (the module's COVID mitigation: pandemic-era
  volume and mix are distorted); 2020 data is used only as lag history.
  This choice is stated here rather than buried, per the module.
- **Backtest:** rolling origin over 2025 - 53 weekly origins starting
  2024-12-31, horizon 7 days, recursive features (a forecast day's lag
  features use actuals up to the origin, then the model's own earlier
  predictions). Every day of 2025 receives exactly one forecast.
  **Weather in the backtest is observed weather**, so these scores are an
  upper bound on operational accuracy (a live forecast would also carry
  weather-forecast error).
- **Metrics:** MAE and MAPE per series over the 365 days of 2025, MAPE
  computed over days with actual > 0 (zero-actual days counted and
  reported where they occur).

## Weather source and coverage

- **Station:** USW00094728, Central Park, NY (GHCN-Daily).
- **Source used:** NOAA GHCN open data on AWS S3 -
  `https://noaa-ghcn-pds.s3.amazonaws.com/csv/by_station/USW00094728.csv`
  (16,288,361 bytes, downloaded 2026-12-25; the NCEI access URL in
  `scripts/fetch_weather.py` is the documented fallback and was not
  needed). Units converted from GHCN tenths: temperatures to deg C,
  precipitation to mm (tenths of mm), snowfall/snow depth already mm.
  Rows failing GHCN quality flags (non-empty Q_FLAG) were dropped:
  83 rows across all years in the file.
- **Coverage over 2020-01-01..2025-12-31 (2,192 days):** tmax, tmin,
  tavg, precipitation and snowfall present on **100.0%** of days; snow
  depth on 99.95% (one day missing). No imputation was needed for the
  backtest window.
- **Forward-forecast weather:** the Jan 2026 forecast does NOT use
  observed 2026 weather (the raw file happens to contain some, but an
  operational forecast made at 2025-12-31 could not). It uses
  **climatology: the 2021-2025 mean of each weather variable for the
  same month-day**. This is stated on every row of
  `forecast_2026_jan.csv` (`weather_basis` column).

## Results - citywide (primary target)

| Forecaster | MAE | MAPE |
|---|---:|---:|
| Seasonal naive, lag-7 (same weekday last week) | 1,023.7 | 10.07% |
| Seasonal naive, lag-364 (same day last year) | 1,099.6 | 10.53% |
| **Gradient boosting (LightGBM)** | **814.8** | **8.11%** |

The model cuts citywide MAPE by 1.96 points vs the lag-7 baseline
(19.5% relative) and MAE by 208.9 requests/day. Across the 70 segments,
the model posts the lowest MAPE of the three forecasters on **65**; it
beats the lag-7 baseline on 66 and the lag-364 baseline on 66. Median
MAPE across the 53 complaint-type segments: **model 18.24%** vs
lag-7 27.12% vs lag-364 29.92%.

## Results - agencies and boroughs

Columns: MAE and MAPE for lag-7, MAPE for lag-364, MAE and MAPE for the
model, and which forecaster has the lowest MAPE.

| Segment | Base-7 MAE | Base-7 MAPE | Base-364 MAPE | Model MAE | Model MAPE | Best |
|---|---:|---:|---:|---:|---:|---|
| DCWP | 11.0 | 23.51 | 28.36 | 8.1 | 17.05 | model |
| DEP | 143.0 | 22.15 | 23.46 | 123.5 | 20.72 | model |
| DHS | 25.1 | 21.30 | 22.16 | 16.4 | 13.59 | model |
| DOB | 54.8 | 22.00 | 19.69 | 55.5 | 27.37 | lag-364 |
| DOHMH | 30.2 | 14.75 | 16.20 | 21.4 | 10.22 | model |
| DOT | 88.6 | 16.66 | 17.01 | 66.1 | 11.95 | model |
| DPR | 81.5 | 30.17 | 42.64 | 62.5 | 23.25 | model |
| DSNY | 171.1 | 21.22 | 16.40 | 125.8 | 14.86 | model |
| EDC | 37.4 | 326.11 | 396.18 | 28.2 | 190.03 | model |
| HPD | 534.8 | 23.18 | 25.41 | 282.2 | 12.98 | model |
| NYPD | 647.3 | 13.92 | 17.86 | 598.9 | 13.47 | model |
| TLC | 27.1 | 29.07 | 30.50 | 20.9 | 21.92 | model |
| BRONX | 555.1 | 22.69 | 22.56 | 706.9 | 31.08 | lag-364 |
| BROOKLYN | 281.9 | 9.57 | 9.54 | 189.3 | 6.40 | model |
| MANHATTAN | 207.2 | 10.57 | 10.04 | 140.8 | 7.10 | model |
| QUEENS | 204.7 | 8.58 | 10.12 | 141.1 | 5.85 | model |
| STATEN ISLAND | 50.4 | 13.81 | 15.72 | 41.0 | 10.82 | model |

## Results - complaint types (53)

| Segment | Base-7 MAE | Base-7 MAPE | Base-364 MAPE | Model MAE | Model MAPE | Best |
|---|---:|---:|---:|---:|---:|---|
| APPLIANCE | 13.7 | 26.28 | 28.63 | 10.4 | 20.00 | model |
| Abandoned Vehicle | 30.4 | 19.37 | 18.93 | 19.1 | 11.64 | model |
| Air Quality | 8.9 | 44.26 | 44.07 | 7.1 | 33.42 | model |
| Animal-Abuse | 7.9 | 28.89 | 29.92 | 6.1 | 22.83 | model |
| Blocked Driveway | 43.2 | 9.22 | 8.35 | 31.9 | 6.81 | model |
| Building/Use | 17.5 | 33.97 | 36.80 | 14.6 | 28.18 | model |
| Consumer Complaint | 11.0 | 23.51 | 28.36 | 8.1 | 17.05 | model |
| DOOR/WINDOW | 25.4 | 23.06 | 22.76 | 15.8 | 14.36 | model |
| Damaged Tree | 48.2 | 63.15 | 68.96 | 39.6 | 53.34 | model |
| Dead Animal | 10.2 | 52.70 | 45.04 | 6.8 | 31.36 | model |
| Dead/Dying Tree | 9.7 | 48.61 | 42.12 | 7.1 | 36.88 | model |
| Derelict Vehicles | 20.5 | 20.41 | 24.40 | 13.2 | 12.95 | model |
| Dirty Condition | 32.6 | 22.75 | 22.47 | 20.8 | 13.65 | model |
| Drug Activity | 31.8 | 55.28 | 89.52 | 26.2 | 46.80 | model |
| ELECTRIC | 20.3 | 26.55 | 24.54 | 13.2 | 17.24 | model |
| Elevator | 14.8 | 32.19 | 30.08 | 11.6 | 25.63 | model |
| Encampment | 26.5 | 21.96 | 23.71 | 19.7 | 16.15 | model |
| FLOORING/STAIRS | 15.9 | 27.97 | 28.38 | 11.0 | 18.14 | model |
| Food Establishment | 8.8 | 27.12 | 25.51 | 6.9 | 21.12 | model |
| For Hire Vehicle Complaint | 21.9 | 53.47 | 64.33 | 16.7 | 40.55 | model |
| GENERAL | 17.7 | 21.96 | 23.32 | 13.1 | 16.17 | model |
| General Construction/Plumbing | 17.5 | 25.26 | 28.00 | 12.2 | 19.61 | model |
| Graffiti | 28.5 | 73.62 | 84.34 | 23.6 | 64.55 | model |
| HEAT/HOT WATER | 399.2 | 42.39 | 42.71 | 165.6 | 18.24 | model |
| Homeless Person Assistance | 21.3 | 26.81 | 28.37 | 13.4 | 16.45 | model |
| Illegal Dumping | 20.3 | 22.59 | 23.78 | 14.3 | 15.20 | model |
| Illegal Parking | 142.5 | 9.47 | 14.65 | 102.8 | 6.73 | model |
| Lead | 19.4 | 41.46 | 92.61 | 39.9 | 71.79 | lag-7 |
| Maintenance or Facility | 19.7 | 39.33 | 39.47 | 11.9 | 23.57 | model |
| Missed Collection | 57.5 | 205.98 | 83.21 | 32.5 | 115.03 | lag-364 |
| Noise | 28.9 | 20.68 | 19.41 | 17.9 | 12.56 | model |
| Noise - Commercial | 33.1 | 21.11 | 24.10 | 25.0 | 16.11 | model |
| Noise - Helicopter | 37.4 | 326.11 | 396.18 | 28.2 | 190.03 | model |
| Noise - Residential | 446.1 | 35.44 | 33.10 | 442.7 | 38.56 | lag-364 |
| Noise - Street/Sidewalk | 151.4 | 40.04 | 39.09 | 72.4 | 17.39 | model |
| Noise - Vehicle | 29.3 | 25.74 | 36.43 | 19.2 | 17.88 | model |
| Non-Emergency Police Matter | 12.9 | 20.13 | 20.74 | 10.5 | 15.97 | model |
| Obstruction | 12.0 | 26.85 | 29.17 | 9.7 | 20.64 | model |
| Overgrown Tree/Branches | 15.1 | 39.15 | 46.79 | 12.0 | 35.56 | model |
| PAINT/PLASTER | 29.8 | 22.59 | 26.99 | 20.1 | 14.52 | model |
| PLUMBING | 40.7 | 22.02 | 21.88 | 29.6 | 16.89 | model |
| Residential Disposal Complaint | 12.7 | 29.19 | 37.52 | 12.3 | 28.84 | model |
| Rodent | 16.2 | 22.47 | 43.05 | 12.5 | 18.07 | model |
| Root/Sewer/Sidewalk Condition | 8.0 | 37.97 | 33.59 | 6.0 | 29.13 | model |
| SAFETY | 10.0 | 34.92 | 37.67 | 7.3 | 27.02 | model |
| Sewer | 40.2 | 49.38 | 50.89 | 28.4 | 38.61 | model |
| Sidewalk Condition | 16.4 | 31.35 | 23.80 | 10.3 | 18.19 | model |
| Street Condition | 36.7 | 21.89 | 21.31 | 26.6 | 15.43 | model |
| Street Light Condition | 20.2 | 24.71 | 24.90 | 15.2 | 17.92 | model |
| Traffic Signal Condition | 51.5 | 37.95 | 36.16 | 35.4 | 25.92 | model |
| UNSANITARY CONDITION | 50.4 | 17.61 | 18.91 | 34.8 | 11.83 | model |
| WATER LEAK | 27.9 | 26.90 | 40.25 | 15.5 | 15.56 | model |
| Water System | 112.5 | 42.90 | 42.53 | 89.4 | 40.19 | model |

## Where the model loses (reported, not hidden)

Against the primary (lag-7) baseline the model loses on MAPE on 4 of 70
segments, and on 5 segments some baseline has the lowest MAPE:

- **Lead** (type): the clear loss. Model MAE 39.9 / MAPE 71.79% vs lag-7
  19.4 / 41.46% (it still beats lag-364's 92.61% MAPE). A low-volume,
  spiky series (2025 median 41/day, min 11) where the boosted trees
  over-react to lag spikes.
- **BRONX** (borough): model MAE 706.9 / MAPE 31.08% vs lag-7 555.1 /
  22.69% and lag-364 22.56%. The only borough the model loses, on both
  metrics - Bronx demand has the strongest repeat-location concentration
  in the city (Session 4: 62.2% repeat rate), a dynamic the daily
  aggregate features do not capture.
- **DOB** (agency): model MAPE 27.37% vs lag-7 22.00% and lag-364
  19.69%; MAE is a near-tie (55.5 vs 54.8).
- **Noise - Residential** (type): model MAPE 38.56% vs lag-7 35.44% and
  lag-364 33.10%, but model MAE is slightly *better* than lag-7
  (442.7 vs 446.1) - a MAPE-only loss, driven by low-volume days.
- **Missed Collection** (type): beats lag-7 (115.03% vs 205.98%) but
  loses to lag-364 (83.21%). See the MAPE flag below - this series has
  55 zero days in 2025, so all three MAPEs are distorted; on MAE the
  model is clearly best (32.5 vs 57.5 lag-7).

## MAPE distortion flags (per the module: flagged, not dropped)

- **EDC / Noise - Helicopter** (the same requests in two segment
  families - EDC's entire 170,859-request volume is Noise - Helicopter,
  and every Noise - Helicopter request sits at EDC): 2025 median is
  54/day with 4 zero days and a minimum of 0, so MAPE denominators are
  tiny on quiet days and all MAPEs explode (326-396% baselines,
  190% model). Read MAE instead: 37.4 -> 28.2 requests/day.
- **Missed Collection:** 55 zero days in 2025 (an intermittent,
  storm-driven DSNY type; median 130/day on active days). MAPE is
  computed only over non-zero days and is still inflated; MAE is the
  readable metric (57.5 -> 32.5).
- **Graffiti** (median 49/day, min 6) and **Lead** (median 41/day):
  MAPEs are elevated by small denominators for every forecaster;
  compare MAE alongside.

A second identity worth knowing: the **DCWP** agency series and the
**Consumer Complaint** type series are identical from 2021 onward
(DCWP's whole volume is Consumer Complaint; the type's only other
agency, DCA, appears solely in 2020, before the training window),
which is why their scores match exactly.

## Why the forecast moves (feature attribution, citywide model)

Gain share of the final citywide model (trained 2021-2025): lag-1
**42.1%**, lag-14 8.0%, day-of-week 7.1%, rolling-7 mean 6.3%, lag-7
5.0%, trend 4.5%, precipitation 4.3%, mean temperature 3.8%,
rolling-28 mean 3.3%, max temperature 3.2% (remaining features share
the rest). Yesterday's volume dominates; weather's combined share
(precipitation + temperatures + snow features) is roughly a tenth of
total gain - real but secondary to calendar and momentum.

**Largest citywide misses of 2025** (all over-predictions):

| Date | Actual | Predicted | Abs % err | Context (observed) |
|---|---:|---:|---:|---|
| Sun 2025-01-26 | 7,819 | 12,021 | 53.7% | tmax 6.1 C, dry; cold late-January Sunday |
| Sat 2025-01-18 | 7,908 | 12,027 | 52.1% | tmax 7.8 C, 2.3 mm precip; MLK holiday weekend |
| Sun 2025-01-19 | 7,770 | 11,405 | 46.8% | tmax 5.0 C, 41.0 mm snow; MLK holiday weekend |
| Tue 2025-01-14 | 10,084 | 13,935 | 38.2% | tmax 1.7 C, dry |
| Wed 2025-10-29 | 8,581 | 11,600 | 35.2% | tmax 13.3 C, 0.5 mm precip |

Four of the five worst days are January 2025 weekend/holiday-weekend
days when actual demand fell far below what momentum and calendar
features implied - the late-January cold stretch suppressed weekend
volume more than the model's learned weather response. January 2025 as
a whole was a high-volume month (11,234/day vs 9,266 in January 2024),
so these are day-level demand drops, not a level shift. Consistent
with the module's honesty note, unmodeled day-specific effects (events,
extreme-cold behavior change) are the named residual cause; no event
features exist in v1 to absorb them.

## Forward forecast: January 1-28, 2026

`data/analysis/forecast_2026_jan.csv` - 1,988 rows (71 series x 28
days), produced by the same per-series models retrained on
2021-01-01..2025-12-31 and stepped forward recursively. **This is a
forecast, not observed data.** Weather inputs are the 2021-2025
month-day climatology means (see above), holidays are the actual 2026
federal calendar (New Year's Day Jan 1; MLK Day Jan 19).

Citywide: mean **11,509 requests/day**, range 7,628 (Jan 1) to 13,300.
For scale only: January 2025 actuals averaged 11,234/day and December
2025 averaged 10,715/day, so the forward level is in line with the
2023-2025 growth trend the trend feature extrapolates - it is not a
claim about January 2026, and any month-level surprise (weather,
events, taxonomy changes) will move actuals off it.

## Limitations (restated from the module, plus build findings)

- **Observed-weather backtest:** reported accuracy is an upper bound on
  operational accuracy; a live forecast adds weather-forecast error.
- **No event features in v1:** no defensible free daily NYC events
  calendar exists for 2020-2025; the largest misses concentrate on
  exactly such days (see above).
- **Single weather station:** Central Park stands in for five boroughs;
  hyperlocal weather (coastal flooding, snow gradients) is missed,
  a stated limit for borough segments - Staten Island most of all.
- **COVID-era choice:** training excludes 2020 (kept only as lag
  history). The alternative (keep 2020 with a period indicator) was
  not run; the effect of the choice on backtest error is therefore
  stated as a choice, not measured.
- **Taxonomy changes:** agencies rename/split/retire complaint types
  over six years (Sessions 2-3 flagged e.g. the retired "Request Large
  Bulky Item Collection," which falls below the floor and is not
  forecast). A segment can jump because its definition changed.
- **MAPE on thin segments** distorts even above the floor; flagged
  cases are listed above and MAE is provided everywhere.
- **Right edge:** the dataset updates daily; the backtest ends
  2025-12-31 per the project window, avoiding the live edge.

## Resume bullet (filled from the verified backtest; project doc only)

> "Forecasted daily NYC 311 service demand across 53 complaint
> categories with 18.2% MAPE on a 12-month rolling-origin backtest
> (vs 27.1% for a seasonal-naive baseline), using gradient boosting on
> lag, calendar, holiday, and NOAA weather features over 19.7M
> requests (2020-2025)."

Attribution note: 18.2% / 27.1% are the **median** MAPEs across the 53
complaint-type segments (model vs lag-7 baseline). On the primary
citywide target the same backtest gives **8.11% vs 10.07%**.

Supporting sub-bullet (also from the module, now factual):

> "Built the evaluation harness first - seasonal-naive baseline,
> leakage-free rolling-origin splits, per-segment MAE/MAPE - so model
> improvements are measured against an honest floor, not asserted."

## Files

- `scripts/fetch_weather.py` - GHCN download + daily weather build
  (`data/weather/weather_daily.csv`, `data/weather/weather_stats.json`).
- `scripts/session6_forecasting.py` - aggregates, features, backtest,
  forward forecast (full run ~32 min on this VM).
- `data/analysis/forecast_backtest_citywide.csv` - date, actual,
  baseline_pred (lag-7), model_pred for all 365 days of 2025.
- `data/analysis/forecast_backtest_segments.csv` - same per segment,
  plus the lag-364 baseline column.
- `data/analysis/forecast_2026_jan.csv` - Jan 1-28, 2026 forward
  forecast, all 71 series, weather basis labeled per row.
- `data/analysis/forecast_series_daily.csv` - daily counts for all 71
  series (dashboard input).
- `data/analysis/forecast_results.json` - full metrics, segment list,
  feature importance, top misses, run metadata.
