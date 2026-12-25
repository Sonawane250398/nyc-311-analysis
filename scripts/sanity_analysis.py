"""Sanity analysis on data/sample.csv: distributions, closure validity, resolution times."""
import pandas as pd

df = pd.read_csv("data/sample.csv", parse_dates=["created_date", "closed_date"])
print(f"rows={len(df)} cols={len(df.columns)}")

print("\n== Status distribution ==")
print(df["status"].value_counts(dropna=False).to_string())

print("\n== Agency distribution (top 10) ==")
print(df["agency"].value_counts().head(10).to_string())

print("\n== Complaint type (top 10) ==")
print(df["complaint_type"].value_counts().head(10).to_string())

print("\n== Borough distribution ==")
print(df["borough"].value_counts(dropna=False).to_string())

closed = df[df["status"] == "Closed"]
valid = closed[closed["closed_date"].notna() & (closed["closed_date"] >= closed["created_date"])]
print(f"\nClosed rows: {len(closed)} ({len(closed)/len(df):.1%} of sample)")
print(f"Closed with valid closed_date (>= created_date): {len(valid)} ({len(valid)/len(closed):.1%} of closed)")
bad = closed[closed["closed_date"].notna() & (closed["closed_date"] < closed["created_date"])]
print(f"Closed with closed_date BEFORE created_date (data quirk): {len(bad)}")

valid = valid.assign(res_hours=(valid["closed_date"] - valid["created_date"]).dt.total_seconds() / 3600)
print("\n== Median resolution time (hours), selected complaint types ==")
for ct in ["Noise - Residential", "HEAT/HOT WATER", "Blocked Driveway", "Illegal Parking", "Street Condition"]:
    sub = valid[valid["complaint_type"] == ct]
    if len(sub):
        print(f"{ct:25s} n={len(sub):5d}  median={sub['res_hours'].median():8.2f} h  p90={sub['res_hours'].quantile(0.9):9.2f} h")

print("\n== Median resolution time (hours) by agency, n>=50 ==")
g = valid.groupby("agency")["res_hours"].agg(["median", "count"]).query("count >= 50").sort_values("median")
print(g.to_string())

print(f"\nOverall median resolution (valid closed): {valid['res_hours'].median():.2f} h")
