"""Session 6 - NYC 311 demand forecasting (per FORECASTING-MODULE.md).

- Daily aggregates from data/parquet via DuckDB (created_date only).
- Segments: complaint_type / agency / borough with median daily count
  >= 20 (zeros-filled, 2020-2025) AND >= 1,000 requests in 2025.
  Boroughs: the five named boroughs only (Unspecified/NULL excluded).
- Features: lags 1/7/14/28, rolling means 7/28 (strictly past), calendar,
  US federal holiday flags (+day before/after), NOAA Central Park weather
  (observed in backtest; 2021-2025 month-day climatology for Jan 2026).
- Baselines FIRST: seasonal naive lag-7 (same weekday last week) and
  lag-364 (same day last year), both from actuals.
- Model: LightGBM gradient boosting. Rolling-origin backtest over 2025:
  origins every 7 days from 2024-12-31, horizon 7, recursive features,
  training window 2021-01-01..origin (2020 excluded from training per the
  module's COVID mitigation; the choice is reported in FORECASTING.md).
- Forward forecast: 2026-01-01..2026-01-28, trained on 2021-2025.
Outputs: data/analysis/forecast_*.csv + forecast_results.json.
"""
import datetime as dt
import json
import time
from pathlib import Path

import duckdb
import lightgbm as lgb
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
ANALYSIS = ROOT / "data" / "analysis"
START = pd.Timestamp("2020-01-01")
END = pd.Timestamp("2025-12-31")
FWD_END = pd.Timestamp("2026-01-28")
TRAIN_START = pd.Timestamp("2021-01-01")
FLOOR_MEDIAN = 20
FLOOR_2025 = 1000

FEATURES = ["lag1", "lag7", "lag14", "lag28", "roll7", "roll28",
            "dow", "month", "weekofyear", "doy", "weekend", "trend",
            "is_holiday", "hol_before", "hol_after",
            "tmax_c", "tmin_c", "tavg_c", "prcp_mm", "snow_mm", "snwd_mm"]
LGB_PARAMS = dict(objective="regression", n_estimators=400,
                  learning_rate=0.05, num_leaves=31, min_child_samples=20,
                  subsample=0.9, colsample_bytree=0.9,
                  random_state=42, n_jobs=2, verbose=-1)


# ---------------------------------------------------------------- holidays
def _nth_weekday(y, m, weekday, n):
    d = dt.date(y, m, 1)
    return d + dt.timedelta(days=(weekday - d.weekday()) % 7 + 7 * (n - 1))


def _last_weekday(y, m, weekday):
    d = dt.date(y, 12, 31) if m == 12 else dt.date(y, m + 1, 1) - dt.timedelta(days=1)
    return d - dt.timedelta(days=(d.weekday() - weekday) % 7)


def federal_holidays(year):
    h = {
        dt.date(year, 1, 1): "New Year's Day",
        _nth_weekday(year, 1, 0, 3): "Martin Luther King Jr. Day",
        _nth_weekday(year, 2, 0, 3): "Washington's Birthday",
        _last_weekday(year, 5, 0): "Memorial Day",
        dt.date(year, 7, 4): "Independence Day",
        _nth_weekday(year, 9, 0, 1): "Labor Day",
        _nth_weekday(year, 10, 0, 2): "Columbus Day",
        dt.date(year, 11, 11): "Veterans Day",
        _nth_weekday(year, 11, 3, 4): "Thanksgiving Day",
        dt.date(year, 12, 25): "Christmas Day",
    }
    if year >= 2021:  # Juneteenth became a federal holiday in 2021
        h[dt.date(year, 6, 19)] = "Juneteenth National Independence Day"
    return h


HOLIDAYS = {}
for _y in range(2019, 2027):
    HOLIDAYS.update(federal_holidays(_y))
HOLIDAY_SET = set(HOLIDAYS)


# ------------------------------------------------------------------- setup
def load_daily(con, group_col=None):
    sel = "CAST(created_date AS DATE) AS d, COUNT(*) AS n"
    grp = ""
    if group_col:
        sel = f"{group_col} AS seg, " + sel
        grp = f"GROUP BY {group_col}, d"
    else:
        grp = "GROUP BY d"
    sql = f"""SELECT {sel} FROM read_parquet('data/parquet/**/*.parquet',
              hive_partitioning=true) {grp} ORDER BY 1"""
    return con.execute(sql).df()


def complete_series(daily_df, seg=None):
    idx = pd.date_range(START, END, freq="D")
    if seg is None:
        s = daily_df.set_index("d")["n"]
    else:
        s = daily_df[daily_df["seg"] == seg].set_index("d")["n"]
    return s.reindex(idx).fillna(0).astype(float)


def build_static(dates, weather_obs, weather_clim):
    """Calendar + holiday + weather features for an arbitrary date index."""
    df = pd.DataFrame(index=dates)
    df["dow"] = dates.day_of_week
    df["month"] = dates.month
    df["weekofyear"] = dates.isocalendar().week.astype(int)
    df["doy"] = dates.day_of_year
    df["weekend"] = (dates.day_of_week >= 5).astype(int)
    df["trend"] = (dates - TRAIN_START).days
    dts = [d.date() for d in dates]
    df["is_holiday"] = [1 if d in HOLIDAY_SET else 0 for d in dts]
    df["hol_before"] = [1 if d + dt.timedelta(days=1) in HOLIDAY_SET else 0
                        for d in dts]
    df["hol_after"] = [1 if d - dt.timedelta(days=1) in HOLIDAY_SET else 0
                       for d in dts]
    w = weather_obs.reindex(dates)
    clim_idx = pd.to_datetime(
        {"year": 2024, "month": dates.month, "day": dates.day})
    clim = weather_clim.reindex(clim_idx)
    for c in ["tmax_c", "tmin_c", "tavg_c", "prcp_mm", "snow_mm", "snwd_mm"]:
        vals = w[c].to_numpy(dtype=float).copy()
        miss = np.isnan(vals)
        if miss.any():
            vals[miss] = clim[c].to_numpy(dtype=float)[miss]
        df[c] = vals
    return df


def dyn_features(w, i):
    return [w[i - 1], w[i - 7], w[i - 14], w[i - 28],
            w[i - 7:i].mean(), w[i - 28:i].mean()]


def train_frame(s, static):
    """Actual-based feature frame for training rows (no leakage by
    construction: every feature of row t uses only days < t)."""
    f = pd.DataFrame(index=s.index)
    f["lag1"] = s.shift(1)
    f["lag7"] = s.shift(7)
    f["lag14"] = s.shift(14)
    f["lag28"] = s.shift(28)
    f["roll7"] = s.shift(1).rolling(7).mean()
    f["roll28"] = s.shift(1).rolling(28).mean()
    f = f.join(static)
    return f[FEATURES]


def metrics(actual, pred):
    actual = np.asarray(actual, dtype=float)
    pred = np.asarray(pred, dtype=float)
    err = np.abs(actual - pred)
    nz = actual > 0
    return {"n_days": int(len(actual)),
            "n_zero_actual_days": int((~nz).sum()),
            "mae": round(float(err.mean()), 3),
            "mape": round(float((err[nz] / actual[nz]).mean() * 100), 2)}


def run_series(name, s, static_full, static_fwd, dates_full):
    """Backtest + forward forecast for one daily series."""
    counts = s.to_numpy(dtype=float)
    n_act = len(counts)                       # 2020-01-01..2025-12-31
    tf = train_frame(s, static_full.iloc[:n_act])
    y = s
    train_mask = (tf.index >= TRAIN_START)
    tf_train = tf[train_mask]
    y_train = y[train_mask]

    # ---- baselines (actuals only), computed before any model fit
    s2025 = s.loc["2025-01-01":"2025-12-31"]
    b7 = s.shift(7).loc[s2025.index]
    b364 = s.shift(364).loc[s2025.index]

    # ---- rolling-origin backtest over 2025, weekly origins, horizon 7
    origins = pd.date_range("2024-12-31", "2025-12-30", freq="7D")
    preds = pd.Series(index=s2025.index, dtype=float)
    pos = {d: i for i, d in enumerate(s.index)}
    for origin in origins:
        oi = pos[origin]
        m = lgb.LGBMRegressor(**LGB_PARAMS)
        sel = tf_train.index <= origin
        m.fit(tf_train[sel], y_train[sel])
        w = counts.copy()
        for h in range(1, 8):
            ti = oi + h
            if ti >= n_act:
                break
            row = dyn_features(w, ti) + list(static_full.iloc[ti][FEATURES[6:]])
            p = float(m.predict(np.array([row]))[0])
            w[ti] = max(0.0, p)
            preds.iloc[ti - pos[pd.Timestamp("2025-01-01")]] = w[ti]

    res = {"baseline_lag7": metrics(s2025, b7),
           "baseline_lag364": metrics(s2025, b364),
           "model": metrics(s2025, preds)}
    bt = pd.DataFrame({"date": s2025.index, "actual": s2025.to_numpy(),
                       "baseline_pred": b7.to_numpy(),
                       "baseline_pred_364": b364.to_numpy(),
                       "model_pred": preds.to_numpy()})

    # ---- forward forecast 2026-01-01..2026-01-28 (climatology weather)
    m = lgb.LGBMRegressor(**LGB_PARAMS)
    m.fit(tf_train, y_train)
    w = np.concatenate([counts, np.zeros(28)])
    fwd_dates = pd.date_range("2026-01-01", FWD_END, freq="D")
    fwd = []
    for k, d in enumerate(fwd_dates):
        ti = n_act + k
        row = dyn_features(w, ti) + list(static_fwd.iloc[ti][FEATURES[6:]])
        p = max(0.0, float(m.predict(np.array([row]))[0]))
        w[ti] = p
        fwd.append(p)
    fwd = pd.DataFrame({"date": fwd_dates, "forecast": fwd})
    imp = None
    if name == "citywide":
        imp = {f: float(v) for f, v in
               zip(FEATURES, m.booster_.feature_importance("gain"))}
    return res, bt, fwd, imp


def main():
    t0 = time.time()
    con = duckdb.connect()

    # ---------------- daily aggregates
    city = complete_series(load_daily(con))
    assert int(city.sum()) == 19_670_947, int(city.sum())
    series = {("citywide", "ALL"): city}
    seg_rows = []
    for kind, col in [("complaint_type", "complaint_type"),
                      ("agency", "agency"),
                      ("borough", "borough")]:
        daily = load_daily(con, col)
        for seg in sorted(daily["seg"].dropna().unique()):
            if kind == "borough" and seg not in (
                    "BROOKLYN", "QUEENS", "MANHATTAN", "BRONX",
                    "STATEN ISLAND"):
                continue
            s = complete_series(daily, seg)
            med = float(s.median())
            tot25 = float(s.loc["2025-01-01":"2025-12-31"].sum())
            if med >= FLOOR_MEDIAN and tot25 >= FLOOR_2025:
                series[(kind, seg)] = s
                seg_rows.append({"segment_type": kind, "segment": seg,
                                 "median_daily": med, "total_2025": tot25})
    print(f"{len(series)} series pass the floor "
          f"(median daily >= {FLOOR_MEDIAN}, 2025 total >= {FLOOR_2025})")

    # long daily table for the future dashboard
    long = []
    for (kind, seg), s in series.items():
        long.append(pd.DataFrame({"segment_type": kind, "segment": seg,
                                  "date": s.index, "count": s.to_numpy()}))
    pd.concat(long).to_csv(ANALYSIS / "forecast_series_daily.csv",
                           index=False)

    # ---------------- weather + static features
    wdf = pd.read_csv(ROOT / "data" / "weather" / "weather_daily.csv",
                      parse_dates=["date"])
    wobs = wdf.set_index("date")[["tmax_c", "tmin_c", "tavg_c",
                                  "prcp_mm", "snow_mm", "snwd_mm"]]
    clim_src = wobs.loc["2021-01-01":"2025-12-31"].copy()
    clim_src["key"] = pd.to_datetime(
        {"year": 2024, "month": clim_src.index.month,
         "day": clim_src.index.day})
    clim = clim_src.groupby("key").mean()
    all_dates = pd.date_range(START, FWD_END, freq="D")
    # Observed weather is used only through 2025-12-31; Jan-2026 rows fall
    # back to the climatology fill inside build_static (the raw GHCN file
    # happens to contain 2026 observations, but an operational Jan-2026
    # forecast could not have used them).
    static_full = build_static(all_dates, wobs.loc[:END], clim)
    static_fwd = static_full  # Jan-2026 rows already use climatology fill

    # ---------------- run all series
    results, fwd_frames, bt_frames = {}, [], []
    importance = None
    for (kind, seg), s in sorted(series.items()):
        key = "citywide" if kind == "citywide" else f"{kind}:{seg}"
        res, bt, fwd, imp = run_series(key, s, static_full, static_fwd,
                                       all_dates)
        results[key] = res
        if imp:
            importance = imp
        if kind == "citywide":
            bt_out = bt[["date", "actual", "baseline_pred", "model_pred"]]
            bt_out.to_csv(ANALYSIS / "forecast_backtest_citywide.csv",
                          index=False)
            city_bt = bt
        else:
            b = bt.copy()
            b.insert(0, "segment", seg)
            b.insert(0, "segment_type", kind)
            bt_frames.append(b)
        f = fwd.copy()
        f.insert(0, "segment", seg)
        f.insert(0, "segment_type", kind)
        f["weather_basis"] = "climatology_2021_2025_monthday_mean"
        fwd_frames.append(f)
        print(f"{key:45s} base7 MAPE {res['baseline_lag7']['mape']:6.2f}  "
              f"model MAPE {res['model']['mape']:6.2f}")

    pd.concat(bt_frames).to_csv(
        ANALYSIS / "forecast_backtest_segments.csv", index=False)
    pd.concat(fwd_frames).to_csv(ANALYSIS / "forecast_2026_jan.csv",
                                 index=False)

    # ---------------- citywide largest misses (with weather context)
    cb = city_bt.copy()
    cb["abs_pct_err"] = (cb["actual"] - cb["model_pred"]).abs() / cb["actual"] * 100
    top_miss = []
    for _, r in cb.nlargest(5, "abs_pct_err").iterrows():
        wrow = wobs.loc[r["date"]]
        top_miss.append({
            "date": str(r["date"].date()), "actual": int(r["actual"]),
            "model_pred": round(float(r["model_pred"]), 1),
            "abs_pct_err": round(float(r["abs_pct_err"]), 1),
            "dow": r["date"].strftime("%a"),
            "is_holiday": bool(HOLIDAYS.get(r["date"].date())),
            "tmax_c": float(wrow["tmax_c"]), "prcp_mm": float(wrow["prcp_mm"]),
            "snow_mm": float(wrow["snow_mm"])})

    meta = {
        "floor": {"median_daily_min": FLOOR_MEDIAN,
                  "total_2025_min": FLOOR_2025},
        "n_series": len(series),
        "segments_selected": seg_rows,
        "training_window": "2021-01-01..origin (2020 excluded: COVID)",
        "backtest": "rolling origin, weekly origins from 2024-12-31, "
                    "horizon 7 days, recursive features, observed weather",
        "forward_weather": "2021-2025 mean weather for the same month-day "
                           "(climatology); no weather forecast used",
        "lgb_params": {k: v for k, v in LGB_PARAMS.items()},
        "citywide_feature_importance_gain": importance,
        "citywide_top_miss_days": top_miss,
        "runtime_sec": round(time.time() - t0, 1),
    }
    (ANALYSIS / "forecast_results.json").write_text(json.dumps(
        {"meta": meta, "results": results}, indent=2, default=str))
    print(json.dumps(meta, indent=2, default=str))
    print("DONE")


if __name__ == "__main__":
    main()
