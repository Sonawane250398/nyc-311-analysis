"""Full-data quality report over the Parquet dataset.

Computes every number in data/QUALITY-REPORT.md directly from
data/parquet/**/*.parquet via DuckDB and writes both a machine-readable
data/quality_results.json and the Markdown report. Quality checks only -
no headline analyses (response-time gaps, repeats, SLA) in this session.
"""
import json
import os
from datetime import date

import duckdb

ROOT = "/home/hatch/workspace/nyc311-project"
PQ = os.path.join(ROOT, "data", "parquet", "**", "*.parquet")
OUT_JSON = os.path.join(ROOT, "data", "quality_results.json")
OUT_MD = os.path.join(ROOT, "data", "QUALITY-REPORT.md")

EXPECTED = {2020: 2942025, 2021: 3220883, 2022: 3169961,
            2023: 3224727, 2024: 3457597, 2025: 3655762}
EXPECTED_TOTAL = 19670947

con = duckdb.connect()
con.execute("SET threads = 2")
con.execute("SET memory_limit = '3GB'")
con.execute(f"SET temp_directory = '{os.path.join(ROOT, 'data', 'tmp_duckdb')}'")
con.execute(f"""
CREATE VIEW sr AS
SELECT * FROM read_parquet('{PQ}', hive_partitioning = true)
""")

R = {}

R["total_rows"] = con.execute("SELECT count(*) FROM sr").fetchone()[0]
R["per_year"] = {int(y): n for y, n in con.execute(
    "SELECT year, count(*) FROM sr GROUP BY year ORDER BY year").fetchall()}
R["created_min"], R["created_max"] = con.execute(
    "SELECT min(created_date), max(created_date) FROM sr").fetchone()
R["null_created"] = con.execute(
    "SELECT count(*) FROM sr WHERE created_date IS NULL").fetchone()[0]

R["per_agency"] = con.execute("""
    SELECT agency, count(*) AS n FROM sr GROUP BY agency ORDER BY n DESC
""").fetchall()
R["n_agencies"] = len(R["per_agency"])

R["status_dist"] = con.execute("""
    SELECT coalesce(status, '(null)') AS s, count(*) AS n FROM sr
    GROUP BY s ORDER BY n DESC
""").fetchall()

# Closed-row date validity
R["closed_rows"] = con.execute(
    "SELECT count(*) FROM sr WHERE status = 'Closed'").fetchone()[0]
R["closed_with_date"] = con.execute(
    "SELECT count(*) FROM sr WHERE status = 'Closed' AND closed_date IS NOT NULL"
).fetchone()[0]
R["closed_valid"] = con.execute("""
    SELECT count(*) FROM sr
    WHERE status = 'Closed' AND closed_date IS NOT NULL AND closed_date >= created_date
""").fetchone()[0]
R["closed_null_date"] = R["closed_rows"] - R["closed_with_date"]
R["nonclosed_with_date"] = con.execute(
    "SELECT count(*) FROM sr WHERE status <> 'Closed' AND closed_date IS NOT NULL"
).fetchone()[0]

# Duration validity over all rows with both dates
R["both_dates"] = con.execute(
    "SELECT count(*) FROM sr WHERE closed_date IS NOT NULL AND created_date IS NOT NULL"
).fetchone()[0]
R["neg_dur"] = con.execute(
    "SELECT count(*) FROM sr WHERE closed_date < created_date").fetchone()[0]
R["zero_dur"] = con.execute(
    "SELECT count(*) FROM sr WHERE closed_date = created_date").fetchone()[0]
R["dur_gt_1yr"] = con.execute("""
    SELECT count(*) FROM sr
    WHERE closed_date IS NOT NULL AND created_date IS NOT NULL
      AND datediff('day', created_date, closed_date) > 365
""").fetchone()[0]
R["max_dur_days"] = con.execute("""
    SELECT max(datediff('day', created_date, closed_date)) FROM sr
    WHERE closed_date IS NOT NULL AND created_date IS NOT NULL
""").fetchone()[0]

# Borough distribution
R["borough_dist"] = con.execute("""
    SELECT coalesce(nullif(trim(borough), ''), '(missing)') AS b, count(*) AS n
    FROM sr GROUP BY b ORDER BY n DESC
""").fetchall()

# complaint_type cardinality + top 15
R["n_complaint_types"] = con.execute(
    "SELECT count(DISTINCT complaint_type) FROM sr").fetchone()[0]
R["top_types"] = con.execute("""
    SELECT complaint_type, count(*) AS n FROM sr
    GROUP BY complaint_type ORDER BY n DESC LIMIT 15
""").fetchall()

# Missingness (NULL or empty/whitespace) on key fields
MISS_FIELDS = ["borough", "incident_zip", "facility_type", "descriptor",
               "descriptor_2", "bbl", "incident_address", "agency",
               "complaint_type", "status", "closed_date", "due_date"]
R["missingness"] = {}
for f in MISS_FIELDS:
    if f in ("closed_date", "due_date"):
        n = con.execute(f"SELECT count(*) FROM sr WHERE {f} IS NULL").fetchone()[0]
    else:
        n = con.execute(
            f"SELECT count(*) FROM sr WHERE {f} IS NULL OR trim({f}) = ''").fetchone()[0]
    R["missingness"][f] = n

# unique_key duplicates
R["distinct_keys"] = con.execute(
    "SELECT count(DISTINCT unique_key) FROM sr").fetchone()[0]
R["null_keys"] = con.execute(
    "SELECT count(*) FROM sr WHERE unique_key IS NULL OR trim(unique_key) = ''"
).fetchone()[0]
R["dup_keys"] = con.execute("""
    SELECT count(*) FROM (SELECT unique_key FROM sr
                          GROUP BY unique_key HAVING count(*) > 1)
""").fetchone()[0]
R["rows_in_dup_keys"] = con.execute("""
    SELECT coalesce(sum(c), 0) FROM (SELECT count(*) AS c FROM sr
                                     GROUP BY unique_key HAVING count(*) > 1)
""").fetchone()[0]

# ZIP sanity: share of non-null ZIPs that are 5-digit numeric
R["zip_present"] = R["total_rows"] - R["missingness"]["incident_zip"]
R["zip_5digit"] = con.execute("""
    SELECT count(*) FROM sr
    WHERE incident_zip IS NOT NULL AND trim(incident_zip) <> ''
      AND length(trim(incident_zip)) = 5 AND trim(incident_zip) ~ '^[0-9]{5}$'
""").fetchone()[0]

with open(OUT_JSON, "w") as f:
    json.dump(R, f, indent=1, default=str)

# ---------- Markdown report ----------
def pct(n, d):
    return f"{100.0 * n / d:.2f}%" if d else "n/a"

def num(n):
    return f"{n:,}"

T = R["total_rows"]
L = []
L.append("# NYC 311 (2020-2025) - Full-Data Quality Report")
L.append("")
L.append(f"Generated {date.today().isoformat()} from `data/parquet/` (DuckDB over "
         f"Parquet, partitioned by year). Source: NYC Open Data dataset `erm2-nwe9`, "
         f"pulled via Socrata API pagination (bulk export endpoint is deprecated, "
         f"HTTP 410). All numbers below are computed from the loaded Parquet files.")
L.append("")
L.append("## Row counts vs live API counts (Dec 25, 2026)")
L.append("")
L.append("| Year | Loaded | Expected (API) | Drift |")
L.append("|---|---:|---:|---:|")
for y in sorted(EXPECTED):
    got = R["per_year"].get(y, 0)
    L.append(f"| {y} | {num(got)} | {num(EXPECTED[y])} | {got - EXPECTED[y]:+,} |")
L.append(f"| **Total** | **{num(T)}** | **{num(EXPECTED_TOTAL)}** | "
         f"**{T - EXPECTED_TOTAL:+,}** |")
L.append("")
L.append(f"created_date range in loaded data: {R['created_min']} to {R['created_max']}. "
         f"Rows with NULL created_date: {num(R['null_created'])}. "
         f"The dataset updates daily; small positive drift vs the Dec 25 counts is "
         f"late-arriving/backfilled records in the 2020-2025 window.")
L.append("")
L.append("## Rows by agency")
L.append("")
L.append("| Agency | Rows | Share |")
L.append("|---|---:|---:|")
for a, n in R["per_agency"]:
    L.append(f"| {a} | {num(n)} | {pct(n, T)} |")
L.append(f"\nDistinct agency codes: {R['n_agencies']}.")
L.append("")
L.append("## Status distribution")
L.append("")
L.append("| Status | Rows | Share |")
L.append("|---|---:|---:|")
for s, n in R["status_dist"]:
    L.append(f"| {s} | {num(n)} | {pct(n, T)} |")
L.append("")
L.append("## Closed-date validity")
L.append("")
L.append(f"- Rows with status = Closed: {num(R['closed_rows'])} ({pct(R['closed_rows'], T)} of all rows)")
L.append(f"- Closed rows with a closed_date present: {num(R['closed_with_date'])} ({pct(R['closed_with_date'], R['closed_rows'])} of Closed)")
L.append(f"- Closed rows with closed_date >= created_date (fully valid): {num(R['closed_valid'])} ({pct(R['closed_valid'], R['closed_rows'])} of Closed)")
L.append(f"- Closed rows missing closed_date: {num(R['closed_null_date'])}")
L.append(f"- Non-Closed rows that nevertheless carry a closed_date: {num(R['nonclosed_with_date'])}")
L.append(f"- Rows with both dates present: {num(R['both_dates'])}")
L.append(f"- Negative durations (closed_date < created_date): {num(R['neg_dur'])} ({pct(R['neg_dur'], R['both_dates'])} of rows with both dates)")
L.append(f"- Zero durations (closed_date = created_date): {num(R['zero_dur'])} ({pct(R['zero_dur'], R['both_dates'])})")
L.append(f"- Durations over 365 days: {num(R['dur_gt_1yr'])} ({pct(R['dur_gt_1yr'], R['both_dates'])}); max duration {num(R['max_dur_days'])} days")
L.append("")
L.append("## Borough distribution")
L.append("")
L.append("| Borough | Rows | Share |")
L.append("|---|---:|---:|")
for b, n in R["borough_dist"]:
    L.append(f"| {b} | {num(n)} | {pct(n, T)} |")
L.append("")
L.append("## Complaint types")
L.append("")
L.append(f"Distinct complaint_type values: {R['n_complaint_types']}. Top 15:")
L.append("")
L.append("| Complaint type | Rows | Share |")
L.append("|---|---:|---:|")
for t, n in R["top_types"]:
    L.append(f"| {t} | {num(n)} | {pct(n, T)} |")
L.append("")
L.append("## Missingness on key fields (NULL or empty)")
L.append("")
L.append("| Field | Missing rows | Share |")
L.append("|---|---:|---:|")
for f in MISS_FIELDS:
    n = R["missingness"][f]
    L.append(f"| {f} | {num(n)} | {pct(n, T)} |")
L.append("")
L.append(f"Of the {num(R['zip_present'])} rows with a non-empty incident_zip, "
         f"{num(R['zip_5digit'])} ({pct(R['zip_5digit'], R['zip_present'])}) are clean "
         f"5-digit ZIP codes.")
L.append("")
L.append("## unique_key integrity")
L.append("")
L.append(f"- Total rows: {num(T)}")
L.append(f"- Distinct unique_key values: {num(R['distinct_keys'])}")
L.append(f"- Rows with NULL/empty unique_key: {num(R['null_keys'])}")
L.append(f"- unique_key values appearing more than once: {num(R['dup_keys'])}")
L.append(f"- Rows belonging to duplicated keys: {num(R['rows_in_dup_keys'])}")
L.append("")

with open(OUT_MD, "w") as f:
    f.write("\n".join(L) + "\n")

print(f"wrote {OUT_JSON}")
print(f"wrote {OUT_MD}")
print(f"total rows: {T}")
