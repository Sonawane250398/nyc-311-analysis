"""Session 6 - fetch and process NOAA GHCN daily weather for Central Park.

Station: USW00094728 (NYC Central Park, NY US).
Source used (primary): NOAA GHCN open data on AWS S3 -
  https://noaa-ghcn-pds.s3.amazonaws.com/csv/by_station/USW00094728.csv
Fallback: NCEI GHCN-Daily access -
  https://www.ncei.noaa.gov/data/global-historical-climatology-network-daily/access/USW00094728.csv

GHCN units: TMAX/TMIN in tenths of deg C; PRCP in tenths of mm;
SNOW/SNWD in mm. Rows with a non-empty Q_FLAG are dropped (failed QC).
Output: data/weather/weather_daily.csv with one row per date.
"""
import json
import urllib.request
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
WDIR = ROOT / "data" / "weather"
RAW = WDIR / "USW00094728_aws.csv"
URLS = [
    ("AWS S3 GHCN open data",
     "https://noaa-ghcn-pds.s3.amazonaws.com/csv/by_station/USW00094728.csv"),
    ("NCEI GHCN-Daily access",
     "https://www.ncei.noaa.gov/data/global-historical-climatology-network-daily/access/USW00094728.csv"),
]
ELEMENTS = ["TMAX", "TMIN", "PRCP", "SNOW", "SNWD"]


def main():
    WDIR.mkdir(parents=True, exist_ok=True)
    source = None
    if RAW.exists() and RAW.stat().st_size > 1_000_000:
        source = "AWS S3 GHCN open data (previously downloaded, reused)"
        print(f"Reusing {RAW} ({RAW.stat().st_size:,} bytes)")
    else:
        for name, url in URLS:
            try:
                print(f"Downloading from {name}: {url}")
                urllib.request.urlretrieve(url, RAW)
                source = f"{name}: {url}"
                break
            except Exception as e:  # noqa: BLE001
                print(f"  failed: {e}")
        if source is None:
            raise SystemExit("All weather download sources failed")

    df = pd.read_csv(RAW, dtype=str, keep_default_na=False)
    df = df[df["ELEMENT"].isin(ELEMENTS)].copy()
    df["DATA_VALUE"] = pd.to_numeric(df["DATA_VALUE"], errors="coerce")
    n_flagged = int((df["Q_FLAG"].str.strip() != "").sum())
    df = df[df["Q_FLAG"].str.strip() == ""]
    df["date"] = pd.to_datetime(df["DATE"], format="%Y%m%d")
    wide = df.pivot_table(index="date", columns="ELEMENT",
                          values="DATA_VALUE", aggfunc="first")
    out = pd.DataFrame(index=wide.index)
    out["tmax_c"] = wide.get("TMAX") / 10.0
    out["tmin_c"] = wide.get("TMIN") / 10.0
    out["tavg_c"] = (out["tmax_c"] + out["tmin_c"]) / 2.0
    out["prcp_mm"] = wide.get("PRCP") / 10.0
    out["snow_mm"] = wide.get("SNOW")
    out["snwd_mm"] = wide.get("SNWD")
    out = out.reset_index().rename(columns={"index": "date"})
    out["date"] = pd.to_datetime(out["date"]).dt.date
    out.to_csv(WDIR / "weather_daily.csv", index=False)

    # Coverage over the project window + Jan 2026 (climatology source years)
    o = out.copy()
    o["date"] = pd.to_datetime(o["date"])
    window = o[(o["date"] >= "2020-01-01") & (o["date"] <= "2025-12-31")]
    n_days = (pd.Timestamp("2025-12-31") - pd.Timestamp("2020-01-01")).days + 1
    cov = {c: int(window[c].notna().sum()) for c in
           ["tmax_c", "tmin_c", "tavg_c", "prcp_mm", "snow_mm", "snwd_mm"]}
    stats = {
        "station": "USW00094728 (Central Park, NY)",
        "source": source,
        "raw_file": str(RAW),
        "raw_bytes": RAW.stat().st_size,
        "qflag_rows_dropped_all_years": n_flagged,
        "window": "2020-01-01..2025-12-31",
        "window_days": n_days,
        "coverage_counts": cov,
        "coverage_pct": {k: round(100.0 * v / n_days, 2) for k, v in cov.items()},
        "date_min": str(o["date"].min().date()),
        "date_max": str(o["date"].max().date()),
    }
    (WDIR / "weather_stats.json").write_text(json.dumps(stats, indent=2))
    print(json.dumps(stats, indent=2))


if __name__ == "__main__":
    main()
