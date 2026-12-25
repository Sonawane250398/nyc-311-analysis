"""Fetch a 5,000-row sample of 2024 NYC 311 requests via the Socrata API (no key needed)."""
import urllib.request
import urllib.parse

BASE = "https://data.cityofnewyork.us/resource/erm2-nwe9.json"
FIELDS = [
    "unique_key", "created_date", "closed_date", "agency", "agency_name",
    "complaint_type", "descriptor", "borough", "status", "facility_type",
    "incident_zip", "due_date", "resolution_action_updated_date",
    "open_data_channel_type", "latitude", "longitude",
]
params = {
    "$select": ",".join(FIELDS),
    "$where": "created_date between '2024-01-01T00:00:00' and '2024-12-31T23:59:59'",
    "$order": "created_date ASC",
    "$limit": "5000",
}
url = BASE + "?" + urllib.parse.urlencode(params)
out = "/home/hatch/workspace/nyc311-project/data/sample_raw.json"
urllib.request.urlretrieve(url, out)
print("saved", out)
