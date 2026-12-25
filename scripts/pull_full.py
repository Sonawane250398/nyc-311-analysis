"""Full 2020-2025 pull of NYC 311 (erm2-nwe9) via Socrata API pagination.

Bulk export endpoint (/api/views/.../rows.csv) is deprecated (HTTP 410, verified
2026-12-25), so this uses the SCOPE.md fallback: $limit=50000 pages ordered by
unique_key, chunked by month (half-open created_date intervals) to keep offsets
shallow and make the pull resumable. No API key.

Output: one CSV per month in data/raw/ (month_YYYY-MM.csv), 23 analysis columns.
Each month is written to a .tmp file and renamed only on success, so a crash
never leaves a partial month marked complete. State in data/raw/pull_state.json.
"""
import http.client
import json
import os
import time
import urllib.parse
import urllib.request
import urllib.error

BASE = "https://data.cityofnewyork.us/resource/erm2-nwe9.csv"
ROOT = "/home/hatch/workspace/nyc311-project"
RAW = os.path.join(ROOT, "data", "raw")
STATE_PATH = os.path.join(RAW, "pull_state.json")
PAGE = 25000

FIELDS = [
    "unique_key", "created_date", "closed_date", "agency", "agency_name",
    "complaint_type", "descriptor", "descriptor_2", "status", "due_date",
    "resolution_action_updated_date", "borough", "incident_zip",
    "community_board", "council_district", "police_precinct", "facility_type",
    "incident_address", "street_name", "bbl", "latitude", "longitude",
    "open_data_channel_type",
]


def months():
    for year in range(2020, 2026):
        for m in range(1, 13):
            start = f"{year}-{m:02d}-01T00:00:00"
            end = (f"{year + 1}-01-01T00:00:00" if m == 12
                   else f"{year}-{m + 1:02d}-01T00:00:00")
            yield year, m, start, end


def fetch_page(start, end, offset, retries=6):
    """Fetch one page via curl (urllib reads kept getting cut mid-body with
    IncompleteRead on multi-MB responses; curl detects truncation via
    Content-Length and --retry resumes the page). Outer retry loop remains."""
    import subprocess
    import tempfile
    params = {
        "$select": ",".join(FIELDS),
        "$where": f"created_date >= '{start}' AND created_date < '{end}'",
        "$order": "unique_key",
        "$limit": str(PAGE),
        "$offset": str(offset),
    }
    url = BASE + "?" + urllib.parse.urlencode(params)
    delay = 5
    for attempt in range(retries):
        try:
            with tempfile.NamedTemporaryFile(suffix=".csv", delete=False) as tf:
                tmp = tf.name
            try:
                subprocess.run(
                    ["curl", "-sS", "--fail", "--retry", "4", "--retry-all-errors",
                     "--retry-delay", "5", "--max-time", "240",
                     "-A", "nyc311-project/1.0", "-o", tmp, url],
                    check=True, capture_output=True, timeout=1500)
                with open(tmp, "rb") as f:
                    return f.read()
            finally:
                if os.path.exists(tmp):
                    os.unlink(tmp)
        except Exception as e:
            print(f"  retry {attempt + 1} (offset={offset}, err={e}) sleeping {delay}s",
                  flush=True)
            time.sleep(delay)
            delay = min(delay * 2, 120)
    raise RuntimeError(f"failed page start={start} offset={offset}")


def load_state():
    if os.path.exists(STATE_PATH):
        with open(STATE_PATH) as f:
            return json.load(f)
    return {"done_months": [], "month_rows": {}}


def save_state(state):
    tmp = STATE_PATH + ".tmp"
    with open(tmp, "w") as f:
        json.dump(state, f, indent=1)
    os.replace(tmp, STATE_PATH)


def main():
    os.makedirs(RAW, exist_ok=True)
    state = load_state()
    for year, m, start, end in months():
        key = f"{year}-{m:02d}"
        out_path = os.path.join(RAW, f"month_{key}.csv")
        if key in state["done_months"] and os.path.exists(out_path):
            print(f"{key}: already done ({state['month_rows'][key]} rows), skip", flush=True)
            continue
        tmp_path = out_path + ".tmp"
        offset = 0
        month_rows = 0
        t0 = time.time()
        with open(tmp_path, "wb") as out:
            while True:
                data = fetch_page(start, end, offset)
                body = [ln for ln in data.split(b"\n") if ln.strip()]
                if not body:
                    break
                header, rows = body[0], body[1:]
                if offset == 0:
                    out.write(header + b"\n")
                for r in rows:
                    out.write(r + b"\n")
                month_rows += len(rows)
                if len(rows) < PAGE:
                    break
                offset += PAGE
                time.sleep(0.3)
        os.replace(tmp_path, out_path)
        if key not in state["done_months"]:
            state["done_months"].append(key)
        state["month_rows"][key] = month_rows
        save_state(state)
        print(f"{key}: {month_rows} rows in {time.time() - t0:.0f}s", flush=True)
    total = sum(state["month_rows"].values())
    print(f"ALL DONE. total rows pulled: {total}", flush=True)


if __name__ == "__main__":
    main()
