#!/usr/bin/env python3
"""Session 5 (re-scoped): SLA-proxy analysis on the DSNY due_date cohort only.

Background (SCOPE.md / QUALITY-REPORT.md): due_date is populated on only
68,961 of 19,670,947 rows (0.35%); 68,945 are DSNY and 16 are DPR. A citywide
SLA analysis is not possible from this dataset. This session:
  A. characterizes the DSNY due_date cohort (types, years, boroughs,
     statuses, channels) and tests how representative it is of DSNY overall;
  B. checks what due_date appears to mean in the data (gap distribution
     vs created_date, modal gap by type, time-of-day pattern) against the
     official definition (SLA-based expected update/close date);
  C. within the cohort, for Closed rows with valid closed_date >= created_date,
     defines late = closed_date > due_date and reports late share overall,
     by year, by complaint type and by borough, plus median signed offset
     (closed - due) in hours, and medians for the late and on-time subsets.

Outputs: data/analysis/sla_dsny_by_year.csv, sla_dsny_by_type.csv,
sla_dsny_by_borough.csv, data/analysis/session5_summary.json, and a printed
digest used to write SLA.md.
"""
import duckdb, json, os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PQ = f"read_parquet('{ROOT}/data/parquet/**/*.parquet', hive_partitioning=true)"
OUT = os.path.join(ROOT, "data", "analysis")
os.makedirs(OUT, exist_ok=True)

con = duckdb.connect()
con.execute("PRAGMA memory_limit='4GB'")

S = {}  # summary digest

def q(sql):
    return con.execute(sql).fetchall()

def one(sql):
    return con.execute(sql).fetchone()

# ---------------------------------------------------------------- totals
S["total_rows"] = one(f"SELECT count(*) FROM {PQ}")[0]
S["due_populated_total"] = one(f"SELECT count(*) FROM {PQ} WHERE due_date IS NOT NULL")[0]
S["due_by_agency"] = q(f"""
  SELECT agency, count(*) FROM {PQ} WHERE due_date IS NOT NULL
  GROUP BY agency ORDER BY 2 DESC""")
S["dsny_total"] = one(f"SELECT count(*) FROM {PQ} WHERE agency='DSNY'")[0]
S["dsny_due"] = one(f"SELECT count(*) FROM {PQ} WHERE agency='DSNY' AND due_date IS NOT NULL")[0]
S["dpr_due"] = one(f"SELECT count(*) FROM {PQ} WHERE agency='DPR' AND due_date IS NOT NULL")[0]

# working temp tables
con.execute(f"""
CREATE OR REPLACE TEMP TABLE cohort AS
SELECT unique_key, created_date, closed_date, due_date, complaint_type, descriptor,
       status, borough, open_data_channel_type,
       extract('year' FROM created_date)::INT AS yr
FROM {PQ}
WHERE agency='DSNY' AND due_date IS NOT NULL""")
con.execute(f"""
CREATE OR REPLACE TEMP TABLE dsny_all AS
SELECT complaint_type, status, borough, open_data_channel_type,
       extract('year' FROM created_date)::INT AS yr,
       (due_date IS NOT NULL) AS has_due
FROM {PQ} WHERE agency='DSNY'""")
con.execute("""
CREATE OR REPLACE TEMP TABLE cohort_valid AS
SELECT *, (closed_date > due_date) AS is_late,
       epoch(closed_date - due_date)/3600.0 AS offset_h
FROM cohort
WHERE status='Closed' AND closed_date IS NOT NULL AND closed_date >= created_date""")

S["cohort_n"] = one("SELECT count(*) FROM cohort")[0]
S["cohort_valid_closed_n"] = one("SELECT count(*) FROM cohort_valid")[0]
S["cohort_status"] = q("SELECT status, count(*) FROM cohort GROUP BY 1 ORDER BY 2 DESC")
S["cohort_closed_missing_or_invalid"] = one("""
  SELECT count(*) FROM cohort WHERE status='Closed'
    AND (closed_date IS NULL OR closed_date < created_date)""")[0]

# ------------------------------------------------- A. cohort characterization
S["cohort_by_year"] = q("SELECT yr, count(*) FROM cohort GROUP BY 1 ORDER BY 1")
S["dsny_by_year"] = q("SELECT yr, count(*), sum(has_due::INT) FROM dsny_all GROUP BY 1 ORDER BY 1")
S["cohort_by_type"] = q("""
  SELECT c.complaint_type, c.n_cohort,
         d.n_type,
         round(100.0*c.n_cohort/d.n_type, 2) AS pct_of_type_with_due
  FROM (SELECT complaint_type, count(*) n_cohort FROM cohort GROUP BY 1) c
  JOIN (SELECT complaint_type, count(*) n_type FROM dsny_all GROUP BY 1) d
    ON c.complaint_type = d.complaint_type
  ORDER BY c.n_cohort DESC""")
S["dsny_types_without_due"] = q("""
  SELECT complaint_type, count(*) FROM dsny_all WHERE NOT has_due
    AND complaint_type NOT IN (SELECT DISTINCT complaint_type FROM cohort)
  GROUP BY 1 ORDER BY 2 DESC""")
S["cohort_by_borough"] = q("""
  SELECT coalesce(nullif(trim(borough),''),'(missing)') b, count(*) FROM cohort GROUP BY 1 ORDER BY 2 DESC""")
S["dsny_by_borough"] = q("""
  SELECT coalesce(nullif(trim(borough),''),'(missing)') b, count(*),
         round(100.0*sum(has_due::INT)/count(*),2)
  FROM dsny_all GROUP BY 1 ORDER BY 2 DESC""")
S["cohort_by_status_vs_dsny"] = q("""
  SELECT d.status, d.n_dsny, coalesce(c.n_cohort,0),
         round(100.0*coalesce(c.n_cohort,0)/d.n_dsny,2)
  FROM (SELECT status, count(*) n_dsny FROM dsny_all GROUP BY 1) d
  LEFT JOIN (SELECT status, count(*) n_cohort FROM cohort GROUP BY 1) c
    ON d.status=c.status ORDER BY d.n_dsny DESC""")
S["cohort_by_channel"] = q("""
  SELECT coalesce(nullif(trim(open_data_channel_type),''),'(missing)') ch, count(*)
  FROM cohort GROUP BY 1 ORDER BY 2 DESC""")
S["dsny_by_channel"] = q("""
  SELECT coalesce(nullif(trim(open_data_channel_type),''),'(missing)') ch, count(*),
         round(100.0*sum(has_due::INT)/count(*),2)
  FROM dsny_all GROUP BY 1 ORDER BY 2 DESC""")
S["cohort_top_descriptors"] = q("""
  SELECT complaint_type, coalesce(nullif(trim(descriptor),''),'(missing)'), count(*)
  FROM cohort GROUP BY 1,2 ORDER BY 3 DESC LIMIT 15""")

# --------------------------------------- B. what does due_date look like?
gap = one("""
  SELECT count(*) n,
         sum(CASE WHEN due_date < created_date THEN 1 ELSE 0 END) n_negative,
         sum(CASE WHEN due_date = created_date THEN 1 ELSE 0 END) n_zero,
         round(median(epoch(due_date - created_date)/3600.0),2) med_h,
         round(quantile_cont(epoch(due_date - created_date)/3600.0, 0.25),2) p25_h,
         round(quantile_cont(epoch(due_date - created_date)/3600.0, 0.75),2) p75_h,
         round(quantile_cont(epoch(due_date - created_date)/3600.0, 0.90),2) p90_h,
         round(min(epoch(due_date - created_date)/3600.0),2) min_h,
         round(max(epoch(due_date - created_date)/3600.0),2) max_h
  FROM cohort""")
S["gap_hours"] = dict(zip(
    ["n","n_negative","n_zero","median_h","p25_h","p75_h","p90_h","min_h","max_h"], gap))
S["gap_days_hist"] = q("""
  SELECT date_diff('day', created_date, due_date) gap_d, count(*)
  FROM cohort GROUP BY 1 ORDER BY 2 DESC LIMIT 15""")
S["gap_hours_top"] = q("""
  SELECT round(epoch(due_date - created_date)/3600.0, 1) gap_h, count(*)
  FROM cohort GROUP BY 1 ORDER BY 2 DESC LIMIT 12""")
S["due_time_of_day"] = one("""
  SELECT sum(CASE WHEN due_date = date_trunc('day', due_date) THEN 1 ELSE 0 END) n_midnight,
         sum(CASE WHEN extract('minute' FROM due_date)=0 AND extract('second' FROM due_date)=0 THEN 1 ELSE 0 END) n_on_hour,
         sum(CASE WHEN due_date::DATE = created_date::DATE THEN 1 ELSE 0 END) n_same_date,
         sum(CASE WHEN (due_date - created_date) = (closed_date - created_date) THEN 1 ELSE 0 END) n_due_eq_closed_unused
  FROM cohort""")
S["due_hour_hist_top"] = q("""
  SELECT extract('hour' FROM due_date)::INT h, count(*) FROM cohort GROUP BY 1 ORDER BY 2 DESC LIMIT 6""")
S["modal_gap_by_type"] = q("""
  WITH g AS (
    SELECT complaint_type, date_diff('day', created_date, due_date) gap_d, count(*) n
    FROM cohort GROUP BY 1,2),
  r AS (SELECT *, row_number() OVER (PARTITION BY complaint_type ORDER BY n DESC) rn FROM g),
  t AS (SELECT complaint_type, count(*) n_type FROM cohort GROUP BY 1)
  SELECT r.complaint_type, t.n_type, r.gap_d, r.n,
         round(100.0*r.n/t.n_type,1) pct_at_mode
  FROM r JOIN t ON r.complaint_type=t.complaint_type
  WHERE r.rn=1 ORDER BY t.n_type DESC""")
# does due_date fall on business days / weekends?
S["due_weekend_share"] = one("""
  SELECT round(100.0*sum(CASE WHEN extract('dow' FROM due_date) IN (0,6) THEN 1 ELSE 0 END)/count(*),2),
         round(100.0*sum(CASE WHEN extract('dow' FROM created_date) IN (0,6) THEN 1 ELSE 0 END)/count(*),2)
  FROM cohort""")
# relation of due_date to resolution_action_updated_date (from source)
S["due_vs_action_updated"] = one(f"""
  SELECT count(*) n_both,
         sum(CASE WHEN due_date = resolution_action_updated_date THEN 1 ELSE 0 END) n_equal,
         sum(CASE WHEN due_date > resolution_action_updated_date THEN 1 ELSE 0 END) n_due_after,
         sum(CASE WHEN due_date < resolution_action_updated_date THEN 1 ELSE 0 END) n_due_before
  FROM {PQ}
  WHERE agency='DSNY' AND due_date IS NOT NULL AND resolution_action_updated_date IS NOT NULL""")

# ------------------------------------------------------- C. late analysis
ov = one("""
  SELECT count(*) n,
         sum(is_late::INT) n_late,
         round(100.0*sum(is_late::INT)/count(*),2) pct_late,
         round(median(offset_h),2) med_offset_h,
         round(quantile_cont(offset_h,0.25),2) p25_h,
         round(quantile_cont(offset_h,0.75),2) p75_h,
         round(quantile_cont(offset_h,0.90),2) p90_h
  FROM cohort_valid""")
S["late_overall"] = dict(zip(
    ["n","n_late","pct_late","median_offset_h","p25_h","p75_h","p90_h"], ov))
S["late_subset_medians"] = one("""
  SELECT round(median(offset_h) FILTER (WHERE is_late),2),
         round(median(-offset_h) FILTER (WHERE NOT is_late),2),
         round(quantile_cont(offset_h,0.90) FILTER (WHERE is_late),2),
         round(max(offset_h),2),
         sum(CASE WHEN offset_h = 0 THEN 1 ELSE 0 END)
  FROM cohort_valid""")

by_year = q("""
  SELECT yr, count(*) n, sum(is_late::INT) n_late,
         round(100.0*sum(is_late::INT)/count(*),2) pct_late,
         round(median(offset_h),2) med_off,
         round(median(offset_h) FILTER (WHERE is_late),2) med_late,
         round(median(-offset_h) FILTER (WHERE NOT is_late),2) med_early,
         round(quantile_cont(offset_h,0.90),2) p90_off
  FROM cohort_valid GROUP BY 1 ORDER BY 1""")
by_type = q("""
  SELECT complaint_type, count(*) n, sum(is_late::INT) n_late,
         round(100.0*sum(is_late::INT)/count(*),2) pct_late,
         round(median(offset_h),2) med_off,
         round(median(offset_h) FILTER (WHERE is_late),2) med_late,
         round(median(-offset_h) FILTER (WHERE NOT is_late),2) med_early,
         round(quantile_cont(offset_h,0.90),2) p90_off
  FROM cohort_valid GROUP BY 1 ORDER BY n DESC""")
by_borough = q("""
  SELECT coalesce(nullif(trim(borough),''),'(missing)') b, count(*) n, sum(is_late::INT) n_late,
         round(100.0*sum(is_late::INT)/count(*),2) pct_late,
         round(median(offset_h),2) med_off,
         round(median(offset_h) FILTER (WHERE is_late),2) med_late,
         round(median(-offset_h) FILTER (WHERE NOT is_late),2) med_early,
         round(quantile_cont(offset_h,0.90),2) p90_off
  FROM cohort_valid GROUP BY 1 ORDER BY n DESC""")
S["late_by_year"] = by_year
S["late_by_type_all"] = by_type
S["late_by_borough"] = by_borough

# cohort share of DSNY valid-closed (for framing how much of DSNY this covers)
S["dsny_valid_closed"] = one(f"""
  SELECT count(*) FROM {PQ} WHERE agency='DSNY' AND status='Closed'
    AND closed_date IS NOT NULL AND closed_date >= created_date""")[0]

# ------------------------------------------------------------------ CSVs
def write_csv(path, header, rows):
    import csv
    with open(path, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(header)
        w.writerows(rows)

write_csv(os.path.join(OUT, "sla_dsny_by_year.csv"),
          ["year", "n_closed_valid", "n_late", "pct_late", "median_offset_hours",
           "median_late_hours", "median_early_hours", "p90_offset_hours"], by_year)
write_csv(os.path.join(OUT, "sla_dsny_by_type.csv"),
          ["complaint_type", "n_closed_valid", "n_late", "pct_late", "median_offset_hours",
           "median_late_hours", "median_early_hours", "p90_offset_hours"], by_type)
write_csv(os.path.join(OUT, "sla_dsny_by_borough.csv"),
          ["borough", "n_closed_valid", "n_late", "pct_late", "median_offset_hours",
           "median_late_hours", "median_early_hours", "p90_offset_hours"], by_borough)

with open(os.path.join(OUT, "session5_summary.json"), "w") as f:
    json.dump(S, f, indent=2, default=str)

print(json.dumps(S, indent=2, default=str))
