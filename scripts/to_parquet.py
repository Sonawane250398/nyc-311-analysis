"""Convert the raw monthly CSVs (data/raw/month_*.csv) to Parquet under
data/parquet/year=YYYY/data_0.parquet, one year at a time (the single-shot
partitioned COPY over all 19.7M rows OOM-killed on this VM; per-year keeps
peak memory bounded). DuckDB settings: 2 threads, 3 GB memory limit, spill
to data/tmp.

Prints per-year Parquet row counts for comparison against the API counts.
"""
import os
import shutil

import duckdb

ROOT = "/home/hatch/workspace/nyc311-project"
RAW_DIR = os.path.join(ROOT, "data", "raw")
OUT_DIR = os.path.join(ROOT, "data", "parquet")
TMP_DIR = os.path.join(ROOT, "data", "tmp_duckdb")

if os.path.exists(OUT_DIR):
    shutil.rmtree(OUT_DIR)
os.makedirs(OUT_DIR, exist_ok=True)
os.makedirs(TMP_DIR, exist_ok=True)

con = duckdb.connect()
con.execute("SET threads = 2")
con.execute("SET memory_limit = '3GB'")
con.execute("SET preserve_insertion_order = false")
con.execute(f"SET temp_directory = '{TMP_DIR}'")

CASTS = """
    unique_key,
    CAST(created_date AS TIMESTAMP)                    AS created_date,
    CAST(closed_date AS TIMESTAMP)                     AS closed_date,
    agency, agency_name, complaint_type, descriptor, descriptor_2, status,
    CAST(due_date AS TIMESTAMP)                        AS due_date,
    CAST(resolution_action_updated_date AS TIMESTAMP)  AS resolution_action_updated_date,
    borough, incident_zip, community_board, council_district, police_precinct,
    facility_type, incident_address, street_name, bbl,
    CAST(latitude AS DOUBLE)                           AS latitude,
    CAST(longitude AS DOUBLE)                          AS longitude,
    open_data_channel_type
"""

total = 0
for year in range(2020, 2026):
    glob = os.path.join(RAW_DIR, f"month_{year}-*.csv")
    year_dir = os.path.join(OUT_DIR, f"year={year}")
    os.makedirs(year_dir, exist_ok=True)
    out_file = os.path.join(year_dir, "data_0.parquet")
    con.execute(f"""
    COPY (
        SELECT {CASTS}
        FROM read_csv('{glob}', header = true, all_varchar = true,
                      union_by_name = true)
    ) TO '{out_file}' (FORMAT PARQUET, COMPRESSION ZSTD)
    """)
    n = con.execute(f"SELECT count(*) FROM read_parquet('{out_file}')").fetchone()[0]
    print(f"{year}: {n} rows -> {out_file}", flush=True)
    total += n
print(f"parquet total rows: {total}")

# Verify hive-partitioned read across all years
n_all = con.execute(f"""
    SELECT count(*) FROM read_parquet('{OUT_DIR}/**/*.parquet', hive_partitioning = true)
""").fetchone()[0]
print(f"hive read total: {n_all}")
