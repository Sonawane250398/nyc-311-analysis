#!/usr/bin/env python3
"""Session 4: strict repeat-complaint linkage analysis.

Method (per SCOPE.md Session 4):
- Location key: BBL where present, else normalized incident_address
  (uppercase, punctuation runs -> single space, whitespace collapsed/trimmed).
- Chain logic: within (loc_key, complaint_type) ordered by created_date
  (unique_key tiebreak), a request is a repeat if the immediately preceding
  request at that location+type was created within the prior 30 days
  (primary) or 90 days (variant). First-in-chain / out-of-window = initial.
- A repeat = recurrence at the same location for the same issue within the
  window; it can mean an unresolved problem OR a recurring condition at a
  busy location. Never a "failure" label.
"""
import duckdb, json, os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PQ = f"read_parquet('{ROOT}/data/parquet/**/*.parquet', hive_partitioning=true)"
OUT = os.path.join(ROOT, "data", "analysis")
os.makedirs(OUT, exist_ok=True)

con = duckdb.connect()
con.execute("PRAGMA memory_limit='4GB'")

# ---------- location key ----------
con.execute(f"""
CREATE OR REPLACE TEMP TABLE keyed AS
SELECT
  unique_key, created_date, closed_date, agency, complaint_type, status, borough,
  CASE
    WHEN bbl IS NOT NULL AND trim(bbl) <> '' THEN 'BBL:' || trim(bbl)
    WHEN incident_address IS NOT NULL AND trim(incident_address) <> '' THEN
      'ADDR:' || NULLIF(trim(regexp_replace(upper(incident_address), '[^A-Z0-9]+', ' ', 'g')), '')
    ELSE NULL
  END AS loc_key,
  CASE
    WHEN bbl IS NOT NULL AND trim(bbl) <> '' THEN 'bbl'
    WHEN incident_address IS NOT NULL AND trim(incident_address) <> '' THEN 'address'
    ELSE 'none'
  END AS key_source,
  incident_address AS raw_address
FROM {PQ}
""")

coverage = con.execute("""
SELECT count(*) AS total,
       sum(CASE WHEN key_source='bbl' THEN 1 ELSE 0 END) AS n_bbl,
       sum(CASE WHEN key_source='address' THEN 1 ELSE 0 END) AS n_addr,
       sum(CASE WHEN key_source='none' THEN 1 ELSE 0 END) AS n_none,
       sum(CASE WHEN loc_key IS NOT NULL THEN 1 ELSE 0 END) AS n_keyed
FROM keyed
""").fetchdf().to_dict("records")[0]

# ---------- chain linkage ----------
con.execute("""
CREATE OR REPLACE TEMP TABLE flagged AS
SELECT *,
  CASE WHEN prev_created IS NOT NULL AND gap_days <= 30 THEN 1 ELSE 0 END AS is_repeat30,
  CASE WHEN prev_created IS NOT NULL AND gap_days <= 90 THEN 1 ELSE 0 END AS is_repeat90,
  CASE WHEN prev_status = 'Closed' AND prev_closed IS NOT NULL AND prev_closed <= created_date
       THEN 1 ELSE 0 END AS prev_closed_before,
  CASE WHEN prev_status = 'Closed' AND prev_closed IS NOT NULL AND prev_closed <= created_date
       THEN epoch(created_date - prev_closed) / 86400.0 END AS closure_gap_days
FROM (
  SELECT *,
    LAG(created_date) OVER w AS prev_created,
    LAG(closed_date)  OVER w AS prev_closed,
    LAG(status)       OVER w AS prev_status,
    epoch(created_date - LAG(created_date) OVER w) / 86400.0 AS gap_days
  FROM keyed
  WHERE loc_key IS NOT NULL
  WINDOW w AS (PARTITION BY loc_key, complaint_type ORDER BY created_date, unique_key)
)
""")

headline = con.execute("""
SELECT count(*) AS n_keyed,
       sum(is_repeat30) AS repeats30,
       sum(is_repeat90) AS repeats90,
       count(*) - sum(is_repeat30) AS initials30,
       count(*) - sum(is_repeat90) AS initials90
FROM flagged
""").fetchdf().to_dict("records")[0]

# ---------- by type / agency / borough ----------
def grouped(col, fname):
    df = con.execute(f"""
    SELECT {col} AS grp, count(*) AS n_keyed,
           sum(is_repeat30) AS repeats30, sum(is_repeat90) AS repeats90,
           round(100.0 * sum(is_repeat30) / count(*), 2) AS repeat_rate30_pct,
           round(100.0 * sum(is_repeat90) / count(*), 2) AS repeat_rate90_pct
    FROM flagged GROUP BY {col} ORDER BY n_keyed DESC
    """).fetchdf()
    df.to_csv(os.path.join(OUT, fname), index=False)
    return df

by_type = grouped("complaint_type", "repeat_rate_by_type.csv")
by_agency = grouped("agency", "repeat_rate_by_agency.csv")
by_borough = grouped("borough", "repeat_rate_by_borough.csv")

# ---------- time-to-repeat ----------
ttr = con.execute("""
SELECT complaint_type,
       sum(is_repeat30) AS n_repeats30,
       round(median(CASE WHEN is_repeat30=1 THEN gap_days END), 2) AS median_gap30_days,
       round(quantile_cont(CASE WHEN is_repeat30=1 THEN gap_days END, 0.25), 2) AS p25_gap30_days,
       round(quantile_cont(CASE WHEN is_repeat30=1 THEN gap_days END, 0.75), 2) AS p75_gap30_days,
       sum(is_repeat90) AS n_repeats90,
       round(median(CASE WHEN is_repeat90=1 THEN gap_days END), 2) AS median_gap90_days
FROM flagged GROUP BY complaint_type ORDER BY n_repeats30 DESC
""").fetchdf()
ttr.to_csv(os.path.join(OUT, "time_to_repeat_by_type.csv"), index=False)

overall_gap = con.execute("""
SELECT round(median(CASE WHEN is_repeat30=1 THEN gap_days END), 3) AS median_gap30,
       round(median(CASE WHEN is_repeat90=1 THEN gap_days END), 3) AS median_gap90,
       round(100.0 * sum(CASE WHEN is_repeat30=1 AND gap_days <= 1 THEN 1 ELSE 0 END) / sum(is_repeat30), 2) AS rep30_within_1d_pct,
       round(100.0 * sum(CASE WHEN is_repeat30=1 AND gap_days <= 7 THEN 1 ELSE 0 END) / sum(is_repeat30), 2) AS rep30_within_7d_pct,
       round(100.0 * sum(CASE WHEN is_repeat90=1 AND gap_days <= 1 THEN 1 ELSE 0 END) / sum(is_repeat90), 2) AS rep90_within_1d_pct
FROM flagged
""").fetchdf().to_dict("records")[0]

# ---------- chronic locations ----------
con.execute("""
CREATE OR REPLACE TEMP TABLE loc_summary AS
SELECT loc_key,
       count(*) AS n_total,
       sum(is_repeat30) AS n_rep30,
       sum(is_repeat90) AS n_rep90,
       mode(complaint_type) AS dominant_type,
       mode(agency) AS dominant_agency,
       mode(borough) AS borough,
       mode(raw_address) AS modal_address
FROM flagged GROUP BY loc_key
""")

loc_stats = con.execute("""
SELECT count(*) AS n_locations,
       sum(CASE WHEN n_rep30 > 0 THEN 1 ELSE 0 END) AS n_locations_with_repeat30,
       sum(n_total) AS keyed_requests,
       round(median(n_total), 1) AS median_requests_per_location
FROM loc_summary
""").fetchdf().to_dict("records")[0]

conc = con.execute("""
WITH ranked AS (
  SELECT n_rep30, row_number() OVER (ORDER BY n_rep30 DESC, loc_key) AS rn
  FROM loc_summary WHERE n_rep30 > 0
), tot AS (SELECT count(*) AS nloc, sum(n_rep30) AS total_rep FROM ranked)
SELECT (SELECT nloc FROM tot) AS n_repeat_locations,
       (SELECT total_rep FROM tot) AS total_repeats30,
       sum(n_rep30) AS repeats_in_top1pct,
       ceil(0.01 * (SELECT nloc FROM tot)) AS top1pct_location_count
FROM ranked WHERE rn <= ceil(0.01 * (SELECT nloc FROM tot))
""").fetchdf().to_dict("records")[0]

top_total = con.execute("""
SELECT 'most_requests' AS list_type, row_number() OVER (ORDER BY n_total DESC, loc_key) AS rank,
       loc_key, borough, modal_address, dominant_type, dominant_agency, n_total, n_rep30, n_rep90,
       round(100.0 * n_rep30 / n_total, 2) AS repeat_share_pct
FROM loc_summary ORDER BY n_total DESC, loc_key LIMIT 20
""").fetchdf()
top_rep = con.execute("""
SELECT 'most_repeats' AS list_type, row_number() OVER (ORDER BY n_rep30 DESC, loc_key) AS rank,
       loc_key, borough, modal_address, dominant_type, dominant_agency, n_total, n_rep30, n_rep90,
       round(100.0 * n_rep30 / n_total, 2) AS repeat_share_pct
FROM loc_summary ORDER BY n_rep30 DESC, loc_key LIMIT 20
""").fetchdf()
import pandas as pd
pd.concat([top_total, top_rep]).to_csv(os.path.join(OUT, "top_repeat_locations.csv"), index=False)

# ---------- repeat-after-closure ----------
rac = con.execute("""
SELECT sum(is_repeat30) AS repeats30,
       sum(CASE WHEN is_repeat30=1 AND prev_closed_before=1 THEN 1 ELSE 0 END) AS rac_n,
       sum(CASE WHEN is_repeat30=1 AND prev_status='Closed' AND prev_closed_before=0 THEN 1 ELSE 0 END) AS prior_closed_after_or_missing,
       sum(CASE WHEN is_repeat30=1 AND (prev_status IS NULL OR prev_status <> 'Closed') THEN 1 ELSE 0 END) AS prior_not_closed,
       round(median(CASE WHEN is_repeat30=1 AND prev_closed_before=1 THEN closure_gap_days END), 2) AS median_closure_gap_days
FROM flagged
""").fetchdf().to_dict("records")[0]

rac_by_type = con.execute("""
SELECT complaint_type, count(*) AS n_repeat_after_closure,
       round(median(closure_gap_days), 2) AS median_closure_gap_days,
       round(quantile_cont(closure_gap_days, 0.25), 2) AS p25_days,
       round(quantile_cont(closure_gap_days, 0.75), 2) AS p75_days
FROM flagged WHERE is_repeat30=1 AND prev_closed_before=1
GROUP BY complaint_type HAVING count(*) >= 1000
ORDER BY n_repeat_after_closure DESC LIMIT 15
""").fetchdf()
rac_by_type.to_csv(os.path.join(OUT, "repeat_after_closure_by_type.csv"), index=False)

summary = {
    "coverage": {k: (int(v) if v is not None else None) for k, v in coverage.items()},
    "headline": {k: int(v) for k, v in headline.items()},
    "overall_gap_days": {k: float(v) for k, v in overall_gap.items()},
    "location_stats": {k: (int(v) if k != "median_requests_per_location" else float(v)) for k, v in loc_stats.items()},
    "concentration": {k: int(v) for k, v in conc.items()},
    "repeat_after_closure": {k: (int(v) if k != "median_closure_gap_days" else float(v)) for k, v in rac.items()},
    "top_types_by_volume": by_type.head(15).to_dict("records"),
    "high_repeat_rate_types_n1000": by_type[(by_type.n_keyed >= 1000)].sort_values("repeat_rate30_pct", ascending=False).head(15).to_dict("records"),
    "agencies": by_agency.to_dict("records"),
    "boroughs": by_borough.to_dict("records"),
    "rac_by_type": rac_by_type.to_dict("records"),
}
with open(os.path.join(OUT, "session4_summary.json"), "w") as f:
    json.dump(summary, f, indent=2, default=str)
print(json.dumps(summary, indent=2, default=str))
