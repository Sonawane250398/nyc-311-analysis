#!/usr/bin/env python
"""Session 3: core descriptive analyses for the NYC 311 project.

Cleaning rules (per data/QUALITY-REPORT.md):
- Resolution-duration stats use only rows with status='Closed' and
  closed_date >= created_date.
- Headline stats exclude durations > 365 days; a sensitivity run keeps them.
- Ranked fastest/slowest lists require n >= 1,000.
Outputs: CSV extracts in data/analysis/ + session3_summary.json with every
figure used in ANALYSIS.md.
"""
import json
import os

import duckdb

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "data", "analysis")
os.makedirs(OUT, exist_ok=True)

SRC = "read_parquet('data/parquet/**/*.parquet', hive_partitioning=true)"
con = duckdb.connect()
con.execute("SET threads=4")

summary = {}

# ---------------------------------------------------------------- base sets
con.execute(f"""
CREATE TEMP VIEW base AS
SELECT *, epoch(closed_date - created_date) / 3600.0 AS dur_h
FROM {SRC}
""")
con.execute("""
CREATE TEMP VIEW valid_closed AS
SELECT * FROM base
WHERE status = 'Closed' AND closed_date IS NOT NULL AND closed_date >= created_date
""")
con.execute("""
CREATE TEMP VIEW headline AS
SELECT * FROM valid_closed WHERE dur_h <= 365.0 * 24
""")

n_total = con.execute("SELECT count(*) FROM base").fetchone()[0]
n_valid = con.execute("SELECT count(*) FROM valid_closed").fetchone()[0]
n_head = con.execute("SELECT count(*) FROM headline").fetchone()[0]
summary["counts"] = {
    "total_rows": n_total,
    "valid_closed": n_valid,
    "excluded_over_365d": n_valid - n_head,
    "headline_n": n_head,
    "future_closed_after_2025": con.execute(
        "SELECT count(*) FROM valid_closed WHERE closed_date > TIMESTAMP '2025-12-31 23:59:59'"
    ).fetchone()[0],
}

# ---------------------------------------------------------------- 1. volume
def dump(sql, name):
    df = con.execute(sql).df()
    df.to_csv(os.path.join(OUT, name + ".csv"), index=False)
    return df

vol_year = dump("""
SELECT year, count(*) AS n,
       round(100.0 * count(*) / sum(count(*)) OVER (), 2) AS share_pct
FROM base GROUP BY year ORDER BY year
""", "volume_by_year")
summary["volume_by_year"] = vol_year.to_dict("records")

vol_agency = dump("""
SELECT agency, any_value(agency_name) AS agency_name, count(*) AS n,
       round(100.0 * count(*) / sum(count(*)) OVER (), 2) AS share_pct
FROM base GROUP BY agency ORDER BY n DESC
""", "volume_by_agency")
summary["volume_by_agency"] = vol_agency.to_dict("records")

vol_borough = dump("""
SELECT coalesce(nullif(trim(borough), ''), '(missing)') AS borough, count(*) AS n,
       round(100.0 * count(*) / sum(count(*)) OVER (), 2) AS share_pct
FROM base GROUP BY 1 ORDER BY n DESC
""", "volume_by_borough")
summary["volume_by_borough"] = vol_borough.to_dict("records")

top15 = con.execute("""
SELECT complaint_type FROM base GROUP BY 1 ORDER BY count(*) DESC LIMIT 15
""").fetchall()
top15 = [r[0] for r in top15]
inlist = ",".join("'" + t.replace("'", "''") + "'" for t in top15)

top15_overall = dump(f"""
SELECT complaint_type, count(*) AS n,
       round(100.0 * count(*) / (SELECT count(*) FROM base), 2) AS share_pct
FROM base WHERE complaint_type IN ({inlist})
GROUP BY 1 ORDER BY n DESC
""", "top15_types_overall")
summary["top15_overall"] = top15_overall.to_dict("records")
summary["top15_share_pct"] = round(float(top15_overall["n"].sum()) / n_total * 100, 2)

trend = dump(f"""
SELECT complaint_type, year, count(*) AS n
FROM base WHERE complaint_type IN ({inlist})
GROUP BY 1, 2 ORDER BY 1, 2
""", "top15_type_trend")
piv = trend.pivot(index="complaint_type", columns="year", values="n").fillna(0)
piv["change_2020_2025_pct"] = round(
    (piv[2025] - piv[2020]) / piv[2020] * 100, 1)
summary["top15_trend"] = {}
for ct, row in piv.iterrows():
    summary["top15_trend"][ct] = {
        "2020": int(row[2020]), "2025": int(row[2025]),
        "change_pct": float(row["change_2020_2025_pct"]),
    }

# ---------------------------------------------------------------- 2. resolution
def res_stats(view):
    return con.execute(f"""
    SELECT count(*) AS n,
           round(quantile_cont(dur_h, 0.5), 2) AS median_h,
           round(quantile_cont(dur_h, 0.9), 2) AS p90_h,
           round(avg(dur_h), 2) AS mean_h
    FROM {view}
    """).fetchone()

n_o, med_o, p90_o, mean_o = res_stats("headline")
n_s, med_s, p90_s, mean_s = res_stats("valid_closed")
summary["resolution_overall"] = {
    "headline": {"n": n_o, "median_h": med_o, "p90_h": p90_o, "mean_h": mean_o},
    "with_over_365d": {"n": n_s, "median_h": med_s, "p90_h": p90_s, "mean_h": mean_s},
}

res_agency = dump("""
SELECT agency, count(*) AS n,
       round(quantile_cont(dur_h, 0.5), 2) AS median_h,
       round(quantile_cont(dur_h, 0.9), 2) AS p90_h
FROM headline GROUP BY agency ORDER BY median_h
""", "resolution_by_agency")
summary["resolution_by_agency"] = res_agency.to_dict("records")

res_type = dump(f"""
SELECT complaint_type, count(*) AS n,
       round(quantile_cont(dur_h, 0.5), 2) AS median_h,
       round(quantile_cont(dur_h, 0.9), 2) AS p90_h
FROM headline WHERE complaint_type IN ({inlist})
GROUP BY 1 ORDER BY median_h
""", "resolution_by_type")
summary["resolution_by_type"] = res_type.to_dict("records")

res_borough = dump("""
SELECT coalesce(nullif(trim(borough), ''), '(missing)') AS borough, count(*) AS n,
       round(quantile_cont(dur_h, 0.5), 2) AS median_h,
       round(quantile_cont(dur_h, 0.9), 2) AS p90_h
FROM headline GROUP BY 1 ORDER BY median_h
""", "resolution_by_borough")
summary["resolution_by_borough"] = res_borough.to_dict("records")

agency_year = dump("""
SELECT agency, year, count(*) AS n,
       round(quantile_cont(dur_h, 0.5), 2) AS median_h,
       round(quantile_cont(dur_h, 0.9), 2) AS p90_h
FROM headline GROUP BY agency, year ORDER BY agency, year
""", "agency_year_trend")
summary["agency_year_trend"] = agency_year.to_dict("records")

# agency trend summary: median 2020 vs 2025 for agencies with n>=1000 in both years
tr = {}
for agency, grp in agency_year.groupby("agency"):
    g = grp.set_index("year")
    if 2020 in g.index and 2025 in g.index and g.loc[2020, "n"] >= 1000 and g.loc[2025, "n"] >= 1000:
        m20, m25 = float(g.loc[2020, "median_h"]), float(g.loc[2025, "median_h"])
        tr[agency] = {
            "median_2020": m20, "median_2025": m25,
            "change_pct": round((m25 - m20) / m20 * 100, 1) if m20 else None,
            "n2020": int(g.loc[2020, "n"]), "n2025": int(g.loc[2025, "n"]),
        }
summary["agency_trend_2020_vs_2025"] = tr

# overall median by year (headline set)
yr_med = dump("""
SELECT year, count(*) AS n,
       round(quantile_cont(dur_h, 0.5), 2) AS median_h,
       round(quantile_cont(dur_h, 0.9), 2) AS p90_h
FROM headline GROUP BY year ORDER BY year
""", "resolution_by_year")
summary["resolution_by_year"] = yr_med.to_dict("records")

# ---------------------------------------------------------------- 3. backlog / open
status_year = dump("""
SELECT year, status, count(*) AS n,
       round(100.0 * count(*) / sum(count(*)) OVER (PARTITION BY year), 2) AS share_pct
FROM base GROUP BY year, status ORDER BY year, n DESC
""", "status_by_year")
summary["status_by_year"] = status_year.to_dict("records")

open_share = con.execute("""
SELECT year,
       count(*) AS total,
       sum(CASE WHEN status <> 'Closed' THEN 1 ELSE 0 END) AS not_closed,
       round(100.0 * sum(CASE WHEN status <> 'Closed' THEN 1 ELSE 0 END) / count(*), 3) AS open_pct
FROM base GROUP BY year ORDER BY year
""").fetchall()
summary["open_share_by_year"] = [
    {"year": int(y), "total": int(t), "not_closed": int(nc), "open_pct": float(p)}
    for y, t, nc, p in open_share
]

# age of currently-open (not Closed) requests, measured at 2025-12-31
open_age = con.execute("""
SELECT count(*) AS n,
       round(quantile_cont(datediff('day', created_date, TIMESTAMP '2025-12-31'), 0.5), 1) AS median_age_days,
       round(quantile_cont(datediff('day', created_date, TIMESTAMP '2025-12-31'), 0.9), 1) AS p90_age_days,
       max(datediff('day', created_date, TIMESTAMP '2025-12-31')) AS max_age_days,
       sum(CASE WHEN datediff('day', created_date, TIMESTAMP '2025-12-31') > 365 THEN 1 ELSE 0 END) AS over_1y,
       sum(CASE WHEN datediff('day', created_date, TIMESTAMP '2025-12-31') > 730 THEN 1 ELSE 0 END) AS over_2y
FROM base WHERE status <> 'Closed'
""").fetchone()
summary["open_age"] = {
    "n_open": open_age[0], "median_age_days": open_age[1], "p90_age_days": open_age[2],
    "max_age_days": open_age[3], "over_1y": int(open_age[4]), "over_2y": int(open_age[5]),
}
open_by_status = dump("""
SELECT status, count(*) AS n,
       round(quantile_cont(datediff('day', created_date, TIMESTAMP '2025-12-31'), 0.5), 1) AS median_age_days
FROM base WHERE status <> 'Closed' GROUP BY status ORDER BY n DESC
""", "open_by_status")
summary["open_by_status"] = open_by_status.to_dict("records")
open_by_agency = dump("""
SELECT agency, count(*) AS n,
       round(quantile_cont(datediff('day', created_date, TIMESTAMP '2025-12-31'), 0.5), 1) AS median_age_days
FROM base WHERE status <> 'Closed' GROUP BY agency ORDER BY n DESC
""", "open_by_agency")
summary["open_by_agency"] = open_by_agency.to_dict("records")
open_by_year_created = con.execute("""
SELECT year, count(*) FROM base WHERE status <> 'Closed' GROUP BY year ORDER BY year
""").fetchall()
summary["open_by_year_created"] = {int(y): int(n) for y, n in open_by_year_created}

# ---------------------------------------------------------------- 4. zero-duration closures
zero_agency = dump("""
SELECT agency, count(*) AS n_valid_closed,
       sum(CASE WHEN dur_h = 0 THEN 1 ELSE 0 END) AS n_zero,
       round(100.0 * sum(CASE WHEN dur_h = 0 THEN 1 ELSE 0 END) / count(*), 2) AS zero_pct
FROM valid_closed GROUP BY agency ORDER BY zero_pct DESC
""", "zero_duration_by_agency")
summary["zero_duration_by_agency"] = zero_agency.to_dict("records")
z_all = con.execute("""
SELECT sum(CASE WHEN dur_h = 0 THEN 1 ELSE 0 END), count(*) FROM valid_closed
""").fetchone()
summary["zero_duration_overall"] = {
    "n_zero": int(z_all[0]), "n_valid_closed": int(z_all[1]),
    "zero_pct": round(100.0 * z_all[0] / z_all[1], 2),
}

# ---------------------------------------------------------------- 5. repeat preview
repeat = con.execute("""
WITH keyed AS (
  SELECT coalesce(nullif(trim(bbl), ''),
                  nullif(upper(trim(incident_address)), '')) AS loc_key
  FROM base
),
counts AS (
  SELECT loc_key, count(*) AS c FROM keyed WHERE loc_key IS NOT NULL GROUP BY 1
)
SELECT
  (SELECT count(*) FROM keyed WHERE loc_key IS NOT NULL) AS rows_with_key,
  (SELECT count(*) FROM counts WHERE c >= 5) AS locations_5plus,
  (SELECT sum(c) FROM counts WHERE c >= 5) AS requests_in_5plus,
  (SELECT count(*) FROM counts) AS distinct_locations
""").fetchone()
summary["repeat_preview"] = {
    "rows_with_key": int(repeat[0]),
    "key_coverage_pct": round(100.0 * repeat[0] / n_total, 2),
    "distinct_locations": int(repeat[3]),
    "locations_5plus": int(repeat[1]),
    "requests_in_5plus": int(repeat[2]),
    "share_of_all_requests_pct": round(100.0 * repeat[2] / n_total, 2),
    "share_of_keyed_requests_pct": round(100.0 * repeat[2] / repeat[0], 2),
}

with open(os.path.join(OUT, "session3_summary.json"), "w") as f:
    json.dump(summary, f, indent=1, default=str)
print(json.dumps(summary["counts"], indent=1))
print("overall:", summary["resolution_overall"])
print("repeat:", summary["repeat_preview"])
print("Wrote CSVs + session3_summary.json to", OUT)
