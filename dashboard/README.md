# NYC 311 Dashboard (Session 7)

Streamlit app over the precomputed aggregates in `data/analysis/`. It never
queries the 19.7M-row Parquet pull, so it starts fast and every figure it
shows is traceable to a session write-up (ANALYSIS.md, REPEATS.md, SLA.md,
FORECASTING.md).

## Run locally

From the project root (`~/workspace/nyc311-project/`), using the project venv:

```sh
.venv/bin/streamlit run dashboard/app.py
```

Then open the Local URL Streamlit prints (default http://localhost:8501).
Streamlit 1.69.0 is installed in `.venv` (Session 7); if the venv is ever
rebuilt, reinstall with `.venv/bin/pip install streamlit`.

Headless check:

```sh
.venv/bin/streamlit run dashboard/app.py --server.headless true --server.port 8765
curl http://localhost:8765/   # HTTP 200
```

## Views

1. **Overview** - 19,670,947 requests (2020-2025), volume by year, top
   complaint types, agency mix, borough mix.
2. **Resolution performance** - median/p90 resolution hours by agency, top
   complaint types and borough, agency x year trend (log scale), citywide
   median vs p90 by year.
3. **Repeat demand** - 48.8% 30-day repeat headline, repeat rates by
   type/agency/borough, top repeat locations, repeat-after-closure
   (59.0%, median 2.97 days).
4. **Backlog** - 267,087 never-closed requests: age profile, by agency and
   status, not-closed share by cohort year, zero-duration closure proxy.
5. **DSNY Graffiti SLA** - the due_date cohort view, labeled as the DSNY
   Graffiti program only (created + 30-day target; ~43-44% late in
   2023-2025). There is deliberately **no citywide "% closed after
   due_date" KPI anywhere in the app** - the field covers one program at
   one agency (0.35% of rows).
6. **Forecast** - citywide 2025 backtest (actual vs lag-7 baseline vs
   model), per-segment MAE/MAPE table for all 71 series, segment explorer,
   and the Jan 1-28, 2026 forward forecast, with the observed-weather
   (backtest = upper bound) and climatology (forward) caveats shown in
   the UI.
7. **Methods & caveats** - cleaning rules, the repeat definition, the
   due_date limitation, the E 230th St recording-pattern flag, agency
   recording-practice differences, taxonomy artifacts, forecast limits.

Every chart carries a one-line takeaway quoting the verified session
findings.

## Deployment (not done in Session 7)

The app deploys to **Streamlit Community Cloud** once the project repo is
on GitHub: point a new Streamlit Cloud app at `dashboard/app.py` in the
repo, with `data/analysis/` committed alongside it (the app resolves the
data directory relative to its own path). A `requirements.txt` with
`streamlit`, `pandas` and `altair` will be needed at deploy time. No push
or deployment was performed in this session.
