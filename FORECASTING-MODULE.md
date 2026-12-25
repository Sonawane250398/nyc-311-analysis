# NYC 311 — Demand Forecasting Module (Addendum to SCOPE.md)

**Status:** BUILT 2026-12-25 as Session 6 - see `FORECASTING.md` for
method, results, and limitations, and `data/analysis/forecast_results.json`
for the full run output. Headline: citywide 2025 backtest MAPE 8.11%
(model) vs 10.07% (seasonal-naive lag-7); median complaint-type MAPE
18.24% vs 27.12%. This module extends the project's analysis
questions with a predictive one. It does not change the dataset, the acquisition
strategy, or the session plan in SCOPE.md; it slots in as described in
"Where it fits" below.

**Design reference:** Uber-style demand forecasting — the approach Uber
describes for predicting rider demand under weather, events, and holiday
effects. The transfer to 311: city service requests are also human demand with
strong calendar rhythms and weather sensitivity (heat complaints in a heat
wave, noise on warm weekends, snow complaints after storms). The method
transfers; the domain is new.

---

## 1. Objective

Forecast daily 311 request volume so the project answers **"how much demand is
coming, and why"** instead of only "what happened."

- **Primary target:** total requests per day (citywide).
- **Segment targets:** daily volume by major `complaint_type`, by `agency`, and
  by `borough` — for segments with enough daily volume to forecast credibly
  (a segment floor, e.g. a minimum median daily count, will be set from the
  data in Session 2's quality report; thin segments are reported as
  "not forecast" rather than forced).
- **Horizon:** the model is validated by backtest (Section 3); the dashboard
  shows backtest performance, not a live forward forecast, so every accuracy
  claim is tied to held-out data.
- **"Why" is part of the deliverable:** feature attribution (which features —
  weather, calendar, lag — drive forecast movement on notable days) so a spike
  in the forecast comes with an explanation, not just a number.

## 2. Data inputs

### From the 311 pull (Session 2 output)
- Daily counts built from `created_date`, aggregated from the 2020-2025
  Parquet (19,670,947 rows) via DuckDB: one row per date per segment
  (citywide, per complaint_type, per agency, per borough).
- No new 311 fields are needed; the module consumes aggregates, not raw rows.

### External features
| Feature group | Source | Notes |
|---|---|---|
| Weather | NOAA daily summaries, Central Park station (NYC's standard reference station), via NOAA's free public access (NCEI / GHCN-Daily) | Daily max/min/mean temperature, precipitation, snowfall, snow depth. Free and public; no key required for the standard download/API paths used here. |
| Holidays | US federal holiday calendar (deterministic, computed in code) | Plus a "day before / day after holiday" flag — city-service demand shifts around holidays, not only on them. |
| Calendar / seasonality | Derived from date | Day of week, month, week of year, day-of-year trend, weekend flag. |
| Major events | Proxies only — see honesty note | Included: none at v1. |

**Honesty note on events:** Uber's models use rich event feeds. There is no
single free, clean, machine-readable NYC events calendar covering 2020-2025
that can be joined reliably at daily grain. Rather than scrape something
fragile and claim event-awareness the model does not have, v1 **excludes**
event features and says so. If a defensible source is found later (e.g. a
curated list of the ~10 largest recurring events: New Year's Eve, July 4th,
NYC Marathon, Thanksgiving), it can be added as a small hand-verified feature
table — labeled as such. Unmodeled event days will appear as backtest errors,
and the write-up will name that as a known cause rather than hiding it.

## 3. Method

1. **Honest baseline first.** Seasonal naive: forecast = same weekday last
   week, and same-day-last-year variants. The baseline is computed and
   reported before any model is fit. A model that cannot beat the baseline is
   reported as such — the baseline numbers are the floor the project stands
   on, not an embarrassment to skip.
2. **Primary model: gradient boosting** (LightGBM or XGBoost — whichever is
   already available in the project venv at build time) on tabular features:
   lag counts (1, 7, 14, 28 days), rolling means (7/28-day), calendar features,
   holiday flags, and same-day weather (temperature, precipitation, snowfall).
   - **Why boosting over a Prophet-style decomposition as the primary:** the
     interesting signal here is interaction effects (rain × weekend × complaint
     type) and sharp weather responses, which tree models capture without
     manual specification; a single global model per segment with shared
     features is also simpler to backtest uniformly across dozens of segments.
   - A Prophet-style decomposition may be run on the citywide series only, as
     a *visual* aid (trend/seasonality components for the write-up), clearly
     labeled as illustrative, not as the scored model.
3. **Validation: rolling-origin backtest over the final year (2025).**
   Multiple forecast origins within 2025, each trained only on data before
   that origin, forecasting forward — no future information leaks into any
   training window. Weather inputs for backtest days use *actual observed*
   weather (this is a demand model evaluation, not a weather-forecast
   evaluation); the write-up must state that a true operational forecast would
   additionally carry weather-forecast error.
4. **Metrics: MAE and MAPE, reported per segment** (citywide, and each
   complaint_type / agency / borough segment that clears the volume floor),
   for both baseline and model, side by side. MAPE is reported alongside MAE
   because MAPE distorts on low-volume segments — segments where MAPE is
   misleading are flagged, not silently dropped.
5. **No accuracy figures exist yet.** Any number in this module's future
   reporting comes out of the backtest run and is quoted from its output.
   Nothing in this document pre-states a result.

## 4. Where it fits

- **After Session 2** (full pull + Parquet + quality report): the module needs
  the complete daily aggregates and the quality report's segment volumes to
  set the forecast floor.
- **Alongside Sessions 3-5** (descriptive analyses): it is independent of the
  response-time, repeat-complaint, and SLA analyses and can be built in
  parallel once daily aggregates exist. Natural slot: its own session between
  the descriptive analyses and the dashboard (i.e., a new Session 6, pushing
  dashboard and write-up one slot later — SCOPE.md's session list is owned by
  the main project plan and is not edited here).
- **Dashboard gain:** a forecast view showing **actual vs predicted daily
  volume across the backtest year**, per selectable segment, with the model's
  MAE/MAPE and the baseline's shown next to it, plus callouts on the largest
  misses (named with their likely unmodeled causes — e.g. a storm or event
  day). This turns the dashboard from a rear-view report into a planning
  artifact: "what next month's demand looks like, and how much to trust that."

## 5. Resume bullet this module supports (TEMPLATE — not a claim)

> ⚠️ **Template only.** The bracketed values do not exist yet. This bullet may
> be used only after the backtest has run and each bracket is filled with a
> number copied from its output.

> "Forecasted daily NYC 311 service demand across [N] complaint categories
> with [X]% MAPE on a 12-month rolling-origin backtest (vs [Y]% for a
> seasonal-naive baseline), using gradient boosting on lag, calendar, holiday,
> and NOAA weather features over 19.7M requests (2020-2025)."

Supporting sub-bullet, also template:

> "Built the evaluation harness first — seasonal-naive baseline, leakage-free
> rolling-origin splits, per-segment MAE/MAPE — so model improvements are
> measured against an honest floor, not asserted."

## 6. Risks and limits

- **COVID-era 2020 anomalies.** 2020 volume and mix are pandemic-distorted
  (lockdown-era complaint patterns, channel shifts). A model trained across
  2020 learns some relationships that no longer hold. Mitigation to evaluate
  at build time: train on 2021+ for the scored backtest, or keep 2020 with a
  period indicator — the choice and its effect on backtest error must be
  reported, not buried.
- **Complaint-type taxonomy changes.** NYC agencies rename, split, and retire
  complaint types and descriptors over six years; a segment can "jump" because
  its definition changed, not because demand did. The Session 2 quality report
  should flag types with suspicious level shifts; affected segments are
  annotated in results or excluded with a stated reason.
- **Weather-station representativeness.** One station (Central Park) stands in
  for five boroughs. It misses hyperlocal weather (e.g. coastal flooding in
  the Rockaways, snow gradients) and any microclimate-driven complaint
  patterns. Acceptable for a citywide daily model; a stated limit for
  borough-level segments, especially Staten Island.
- **Weather is observed, not forecast, in the backtest** (see Section 3.3):
  reported accuracy is an upper bound on operational accuracy.
- **No event features in v1** (see Section 2): the largest single-day errors
  will likely concentrate on event and extreme-weather days; results must be
  presented with that context.
- **Right-censoring does not apply here** (volume uses `created_date` only),
  but daily dataset updates mean the most recent days' counts can still be
  revised slightly by NYC; the backtest window ends at 2025-12-31 per the
  project window, avoiding the live edge.
