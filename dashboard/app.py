"""NYC 311 Service Requests 2020-2025 - analysis dashboard.

Reads ONLY precomputed aggregates from ../data/analysis/ (CSVs + the
Session 6 results JSON). It never queries the 19.7M-row Parquet pull.
Every figure shown comes from the session write-ups (ANALYSIS.md,
REPEATS.md, SLA.md, FORECASTING.md); takeaways under each chart quote
those verified findings.

Run:  streamlit run dashboard/app.py   (from the project root, in .venv)
"""

import json
from pathlib import Path

import altair as alt
import pandas as pd
import streamlit as st

DATA = Path(__file__).resolve().parent.parent / "data" / "analysis"

st.set_page_config(page_title="NYC 311 (2020-2025) Dashboard", layout="wide")


@st.cache_data
def load_csv(name: str) -> pd.DataFrame:
    return pd.read_csv(DATA / name)


@st.cache_data
def load_forecast_results() -> dict:
    with open(DATA / "forecast_results.json") as f:
        return json.load(f)["results"]


def takeaway(text: str) -> None:
    st.markdown(f"**Takeaway:** {text}")


def bar(df: pd.DataFrame, x: str, y: str, title: str, x_title: str = "", y_title: str = ""):
    chart = (
        alt.Chart(df)
        .mark_bar()
        .encode(
            x=alt.X(x, title=x_title),
            y=alt.Y(y, sort="-x", title=y_title),
            tooltip=list(df.columns),
        )
        .properties(title=title, height=380)
    )
    st.altair_chart(chart, width="stretch")


# ---------------------------------------------------------------- sidebar
st.sidebar.title("NYC 311, 2020-2025")
st.sidebar.caption(
    "19,670,947 service requests from NYC Open Data (dataset erm2-nwe9), "
    "pulled 2026-12-25. All views read precomputed aggregates."
)
page = st.sidebar.radio(
    "View",
    [
        "Overview",
        "Resolution performance",
        "Repeat demand",
        "Backlog",
        "DSNY Graffiti SLA",
        "Forecast",
        "Methods & caveats",
    ],
)

# ---------------------------------------------------------------- overview
if page == "Overview":
    st.title("Overview: 19,670,947 requests, 2020-2025")
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Total requests", "19,670,947")
    c2.metric("Closed", "98.64%")
    c3.metric("Median resolution", "7.06 h")
    c4.metric("30-day repeats", "48.8% of all requests")
    st.caption(
        "Median resolution is over closed requests with durations up to 365 days "
        "(n = 19,053,938; see Methods & caveats). Repeat share: Session 4 strict "
        "same-location, same-type linkage."
    )

    by_year = load_csv("volume_by_year.csv")
    chart = (
        alt.Chart(by_year)
        .mark_bar()
        .encode(
            x=alt.X("year:O", title="Year created"),
            y=alt.Y("n:Q", title="Requests"),
            tooltip=["year", "n", "share_pct"],
        )
        .properties(title="Requests by year", height=320)
    )
    st.altair_chart(chart, width="stretch")
    takeaway(
        "Volume grew 24.3% from 2,942,024 requests in 2020 to 3,655,761 in 2025; "
        "2025 is the busiest year in the window."
    )

    left, right = st.columns(2)
    with left:
        top_types = load_csv("top15_types_overall.csv")
        bar(top_types, "n", "complaint_type", "Top 15 complaint types", "Requests", "")
        takeaway(
            "The top 15 complaint types account for 62.16% of all requests. Illegal "
            "Parking is the single largest type at 12.60%, and the five noise types "
            "together total 4,350,165 requests (22.1% of everything)."
        )
    with right:
        by_agency = load_csv("volume_by_agency.csv").head(10)
        bar(by_agency, "n", "agency", "Top 10 agencies by volume", "Requests", "")
        takeaway(
            "NYPD (43.84%), HPD (19.53%) and DSNY (11.44%) together take 74.81% of "
            "all requests - three of the city's twenty 311 agencies carry three "
            "quarters of demand."
        )

    by_borough = load_csv("volume_by_borough.csv")
    by_borough = by_borough[by_borough["borough"].isin(
        ["BROOKLYN", "QUEENS", "BRONX", "MANHATTAN", "STATEN ISLAND"])]
    bar(by_borough, "n", "borough", "Requests by borough", "Requests", "")
    takeaway(
        "Brooklyn files the most requests (5,868,610; 29.83%), then Queens (23.91%), "
        "the Bronx (21.44%) and Manhattan (20.25%); Staten Island files the fewest "
        "(823,383; 4.19%)."
    )

# ------------------------------------------------------- resolution performance
elif page == "Resolution performance":
    st.title("Resolution performance")
    st.caption(
        "Durations use only Closed requests with closed_date >= created_date, and "
        "headline stats exclude durations over 365 days (n = 19,053,938). Overall: "
        "median 7.06 h, p90 431.11 h (18.0 days)."
    )

    res_agency = load_csv("resolution_by_agency.csv")
    long = res_agency.melt(
        id_vars="agency", value_vars=["median_h", "p90_h"],
        var_name="stat", value_name="hours",
    )
    chart = (
        alt.Chart(long)
        .mark_bar()
        .encode(
            x=alt.X("hours:Q", title="Hours"),
            y=alt.Y("agency:N", sort=alt.EncodingSortField("hours", op="max", order="descending"), title=""),
            color=alt.Color("stat:N", title=""),
            tooltip=["agency", "stat", "hours"],
        )
        .properties(title="Median and p90 resolution hours by agency", height=520)
    )
    st.altair_chart(chart, width="stretch")
    takeaway(
        "Resolution speed differs by three orders of magnitude: NYPD closes at a "
        "median of 0.88 h while TLC's median is 1,211.58 h (50.5 days) - roughly "
        "1,400x slower. DPR has the longest p90 of any large agency: 4,903.02 h "
        "(204 days)."
    )

    left, right = st.columns(2)
    with left:
        res_type = load_csv("resolution_by_type.csv")
        long_t = res_type.melt(
            id_vars="complaint_type", value_vars=["median_h", "p90_h"],
            var_name="stat", value_name="hours",
        )
        chart = (
            alt.Chart(long_t)
            .mark_bar()
            .encode(
                x=alt.X("hours:Q", title="Hours"),
                y=alt.Y("complaint_type:N", sort=alt.EncodingSortField("hours", op="max", order="descending"), title=""),
                color=alt.Color("stat:N", title=""),
                tooltip=["complaint_type", "stat", "hours"],
            )
            .properties(title="Top 15 complaint types: median and p90 hours", height=420)
        )
        st.altair_chart(chart, width="stretch")
        takeaway(
            "Noise and parking types close in about an hour; the slow tail is "
            "housing conditions - UNSANITARY CONDITION (median 268.29 h), PLUMBING "
            "(213.32 h) and PAINT/PLASTER (192.16 h)."
        )
    with right:
        res_borough = load_csv("resolution_by_borough.csv")
        res_borough = res_borough[res_borough["borough"].isin(
            ["BROOKLYN", "QUEENS", "BRONX", "MANHATTAN", "STATEN ISLAND"])]
        long_b = res_borough.melt(
            id_vars="borough", value_vars=["median_h", "p90_h"],
            var_name="stat", value_name="hours",
        )
        chart = (
            alt.Chart(long_b)
            .mark_bar()
            .encode(
                x=alt.X("hours:Q", title="Hours"),
                y=alt.Y("borough:N", sort=alt.EncodingSortField("hours", op="max", order="descending"), title=""),
                color=alt.Color("stat:N", title=""),
                tooltip=["borough", "stat", "hours"],
            )
            .properties(title="Median and p90 hours by borough", height=420)
        )
        st.altair_chart(chart, width="stretch")
        takeaway(
            "Queens is fastest at a median of 4.63 h; Staten Island is slowest at "
            "24.00 h - 5.2x Queens' median despite having the lowest request "
            "volume of the five boroughs."
        )

    st.subheader("Agency x year: who improved, who worsened")
    trend = load_csv("agency_year_trend.csv")
    agencies = sorted(trend["agency"].unique())
    picked = st.multiselect(
        "Agencies", agencies,
        default=[a for a in ["DSNY", "HPD", "TLC", "DOB", "DOT"] if a in agencies],
    )
    if picked:
        sub = trend[trend["agency"].isin(picked)]
        chart = (
            alt.Chart(sub)
            .mark_line(point=True)
            .encode(
                x=alt.X("year:O", title="Year created"),
                y=alt.Y("median_h:Q", title="Median resolution (hours)", scale=alt.Scale(type="log")),
                color=alt.Color("agency:N", title="Agency"),
                tooltip=["agency", "year", "n", "median_h", "p90_h"],
            )
            .properties(title="Median resolution hours by agency and year (log scale)", height=380)
        )
        st.altair_chart(chart, width="stretch")
    takeaway(
        "Agencies are diverging, not converging (2020 vs 2025 cohorts): DSNY's "
        "median improved 45.2% (59.67 h to 32.72 h) and HPD's improved 30.0% "
        "(113.09 h to 79.19 h) even as HPD volume grew 86%, while TLC worsened "
        "190.2% (to 1,647.48 h, 68.6 days), DOB 61.5% and DOT 48.1%."
    )

    res_year = load_csv("resolution_by_year.csv")
    long_y = res_year.melt(
        id_vars=["year", "n"], value_vars=["median_h", "p90_h"],
        var_name="stat", value_name="hours",
    )
    chart = (
        alt.Chart(long_y)
        .mark_line(point=True)
        .encode(
            x=alt.X("year:O", title="Year created"),
            y=alt.Y("hours:Q", title="Hours"),
            color=alt.Color("stat:N", title=""),
            tooltip=["year", "stat", "hours", "n"],
        )
        .properties(title="Citywide median vs p90 by year created", height=300)
    )
    st.altair_chart(chart, width="stretch")
    takeaway(
        "The typical request closes fast in every year (median in a 5.87-9.49 h "
        "band), but the slow tail got slower: p90 rose from 359.19 h in 2020 to a "
        "peak of 550.21 h in 2023 and was still 401.43 h in 2025."
    )

# ------------------------------------------------------------- repeat demand
elif page == "Repeat demand":
    st.title("Repeat demand: half of 311 is the same problem coming back")
    c1, c2, c3 = st.columns(3)
    c1.metric("30-day repeats", "9,603,748 (48.8% of all)")
    c2.metric("90-day repeats", "11,192,734 (56.9% of all)")
    c3.metric("Median time to repeat", "1.04 days")
    st.caption(
        "A repeat = a request whose immediately preceding request at the same "
        "location (BBL, else normalized address) with the same complaint type was "
        "created within the window. A repeat is a recurrence - an unresolved "
        "problem or a recurring condition - never a 'failure'."
    )
    takeaway(
        "48.6% of 30-day repeats arrive within 24 hours of the previous request "
        "and 75.9% within 7 days: repeat filing is mostly a same-week phenomenon, "
        "not a slow relapse."
    )

    by_type = load_csv("repeat_rate_by_type.csv")
    top_vol = by_type.nlargest(15, "n_keyed")[
        ["grp", "repeat_rate30_pct", "repeat_rate90_pct"]]
    long = top_vol.melt(
        id_vars="grp",
        value_vars=["repeat_rate30_pct", "repeat_rate90_pct"],
        var_name="window", value_name="rate_pct",
    )
    chart = (
        alt.Chart(long)
        .mark_bar()
        .encode(
            x=alt.X("rate_pct:Q", title="Repeat rate (%)"),
            y=alt.Y("grp:N", sort=alt.EncodingSortField("rate_pct", op="max", order="descending"), title=""),
            color=alt.Color("window:N", title="Window"),
            tooltip=["grp", "window", "rate_pct"],
        )
        .properties(title="Repeat rate, top 15 complaint types by volume", height=460)
    )
    st.altair_chart(chart, width="stretch")
    takeaway(
        "Housing conditions recur most: HEAT/HOT WATER repeats at 79.0% and Drug "
        "Activity higher still at 83.9%; Noise - Residential sits at 74.2% and "
        "Illegal Parking at 61.0%. One-off service needs are the low end - Water "
        "System 32.7%, Request Large Bulky Item Collection 31.6%."
    )

    left, right = st.columns(2)
    with left:
        by_ag = load_csv("repeat_rate_by_agency.csv")
        bar(by_ag, "repeat_rate30_pct", "grp",
            "30-day repeat rate by agency (%)", "Repeat rate (%)", "")
        takeaway(
            "NYPD (61.5%) and HPD (60.6%) carry the repeat load; the big "
            "service agencies are mostly fresh requests - DSNY 26.3%, DOB 27.7%, "
            "DPR and DOT 29.6%. (EDC's 79.5% is a single type, Noise - Helicopter.)"
        )
    with right:
        by_bo = load_csv("repeat_rate_by_borough.csv")
        by_bo = by_bo[by_bo["grp"].isin(
            ["BRONX", "MANHATTAN", "BROOKLYN", "QUEENS", "STATEN ISLAND"])]
        bar(by_bo, "repeat_rate30_pct", "grp",
            "30-day repeat rate by borough (%)", "Repeat rate (%)", "")
        takeaway(
            "The Bronx recurs at 62.2% of keyed requests, ahead of Manhattan "
            "(56.5%), Brooklyn (46.7%) and Queens (44.6%); Staten Island is "
            "lowest at 31.7%."
        )

    st.subheader("Top repeat locations")
    locs = load_csv("top_repeat_locations.csv")
    locs = locs[locs["list_type"] == "most_requests"].head(15).copy()
    locs["modal_address"] = (
        locs["modal_address"].astype(str).str.replace(r"\s+", " ", regex=True).str.strip()
    )
    st.dataframe(
        locs[["rank", "modal_address", "borough", "dominant_type",
              "dominant_agency", "n_total", "repeat_share_pct"]]
        .rename(columns={
            "modal_address": "Address", "borough": "Borough",
            "dominant_type": "Dominant type", "dominant_agency": "Agency",
            "n_total": "Requests", "repeat_share_pct": "Repeat share %"}),
        hide_index=True, width="stretch",
    )
    takeaway(
        "Repeats concentrate hard: the top 1% of repeat locations (4,578) hold "
        "43.2% of all 30-day repeats. Four adjacent Bronx lots on E 230th/231st "
        "Streets alone carry 386,581 requests (2.0% of the city total) - flagged "
        "in Methods & caveats as either an extreme chronic site or an agency "
        "default-address recording pattern; this data cannot distinguish the two."
    )

    st.subheader("Repeat after closure: filed after the earlier request was Closed")
    c1, c2 = st.columns(2)
    c1.metric("Repeats filed after closure", "59.0% (5,666,572)")
    c2.metric("Median closure-to-repeat gap", "2.97 days")
    rac = load_csv("repeat_after_closure_by_type.csv").head(15)
    chart = (
        alt.Chart(rac)
        .mark_bar()
        .encode(
            x=alt.X("n_repeat_after_closure:Q", title="Repeats after closure"),
            y=alt.Y("complaint_type:N", sort="-x", title=""),
            tooltip=["complaint_type", "n_repeat_after_closure", "median_closure_gap_days"],
        )
        .properties(title="Repeats after closure by type (top 15)", height=400)
    )
    st.altair_chart(chart, width="stretch")
    takeaway(
        "For 59.0% of 30-day repeats, the earlier request was already recorded "
        "Closed when the repeat was filed, a median of 2.97 days after closure - "
        "the closest honest proxy in this data for 'the problem came back after "
        "being marked done.' Only 0.8% of repeats were filed while the earlier "
        "request had never closed at all."
    )

# ------------------------------------------------------------------ backlog
elif page == "Backlog":
    st.title("Backlog: the requests that never close")
    c1, c2, c3 = st.columns(3)
    c1.metric("Never closed", "267,087 (1.36% of all)")
    c2.metric("Median age at 2025-12-31", "1,066 days (2.9 years)")
    c3.metric("Over a year old", "81.1% (216,737)")
    st.caption(
        "'Open' = any status other than Closed in the pulled snapshot; ages are "
        "measured from created_date to 2025-12-31, so they are minimum ages."
    )

    open_ag = load_csv("open_by_agency.csv")
    bar(open_ag, "n", "agency", "Never-closed requests by agency", "Requests", "")
    takeaway(
        "DPR (74,125) and DOT (62,830) hold the largest open counts, then EDC "
        "(29,493) and TLC (27,559). NYPD, with 43.84% of all requests, holds only "
        "428 open requests."
    )

    left, right = st.columns(2)
    with left:
        st.subheader("Open requests by status")
        open_st = load_csv("open_by_status.csv")
        st.dataframe(
            open_st.rename(columns={
                "status": "Status", "n": "Requests",
                "median_age_days": "Median age (days)"}),
            hide_index=True, width="stretch",
        )
        takeaway(
            "Pending is the oldest state (median age 1,666 days), ahead of "
            "Started (1,156) and Assigned (995); In Progress holds the most "
            "requests (172,159) at a median age of 896 days."
        )
    with right:
        st.subheader("Not-closed share by year created")
        sty = load_csv("status_by_year.csv")
        nc = sty[sty["status"] != "Closed"].groupby("year", as_index=False)["share_pct"].sum()
        nc = nc.rename(columns={"share_pct": "not_closed_pct"})
        chart = (
            alt.Chart(nc)
            .mark_bar()
            .encode(
                x=alt.X("year:O", title="Year created"),
                y=alt.Y("not_closed_pct:Q", title="Not closed (%)"),
                tooltip=["year", "not_closed_pct"],
            )
            .properties(height=300)
        )
        st.altair_chart(chart, width="stretch")
        takeaway(
            "The not-closed share is 1.10-1.82% for every cohort year 2020-2025: "
            "it does not shrink for older cohorts that have had far longer to "
            "close. There is no downward trend."
        )

    st.subheader("Closure-quality proxy: zero-duration closures")
    zd = load_csv("zero_duration_by_agency.csv")
    st.dataframe(
        zd.rename(columns={
            "agency": "Agency", "n_zero": "Zero-duration",
            "n_valid_closed": "Valid closed", "zero_pct": "Share %"}),
        hide_index=True, width="stretch",
    )
    takeaway(
        "2.30% of valid closures citywide are recorded with closed_date equal to "
        "created_date, but the practice is concentrated: DOHMH records 35.67% of "
        "its closures as zero-duration and NYPD 0.00% - an agency "
        "workflow/recording practice, not a citywide one."
    )

# ---------------------------------------------------------- DSNY Graffiti SLA
elif page == "DSNY Graffiti SLA":
    st.title("DSNY Graffiti program - the due_date cohort")
    st.warning(
        "Scope of this view, exactly: this is DSNY's graffiti-abatement "
        "workflow ONLY. due_date exists on just 68,945 of 19,670,947 requests "
        "(0.35%) - 91.14% of DSNY's 75,645 Graffiti requests, and no other DSNY "
        "complaint type (of 54) has any. From 2023 on, the target is mechanical: "
        "created_date + 30 days. Nothing here is a citywide or DSNY-wide SLA "
        "measure, and this dashboard deliberately shows no citywide "
        "'% closed after due_date' KPI, because the field covers one program "
        "at one agency."
    )
    c1, c2, c3 = st.columns(3)
    c1.metric("Cohort size (valid closures)", "68,482")
    c2.metric("Closed after due_date, 2020-2025 pooled", "58.55%")
    c3.metric("Late share, modern era (2023-2025)", "~43-44% per year")
    st.caption(
        "Late = closed_date > due_date, measured against the program's own "
        "recorded target date. The pooled 58.55% mixes two regimes (see below); "
        "the year split is the reliable read."
    )

    sla_year = load_csv("sla_dsny_by_year.csv")
    chart = (
        alt.Chart(sla_year)
        .mark_bar()
        .encode(
            x=alt.X("year:O", title="Year created"),
            y=alt.Y("pct_late:Q", title="Closed after due_date (%)"),
            tooltip=["year", "n_closed_valid", "n_late", "pct_late", "median_offset_hours"],
        )
        .properties(title="% of DSNY Graffiti closures after the due_date target, by year", height=340)
    )
    st.altair_chart(chart, width="stretch")
    takeaway(
        "A regime break between 2022 and 2023: 96.90% / 96.65% / 92.62% late for "
        "the 2020 / 2021 / 2022 cohorts (backlog era - irregular, far-future "
        "targets; the 2020 cohort's median resolution was ~690 days) vs 43.87% / "
        "44.12% / 43.25% late in 2023 / 2024 / 2025 against the uniform 30-day "
        "target. In the modern era the median closure lands ~10-14 days before "
        "the target, and the median late closure ~30-36 days after it."
    )

    sla_borough = load_csv("sla_dsny_by_borough.csv")
    bar(sla_borough, "pct_late", "borough",
        "% late by borough (era-mixed, 2020-2025 pooled)", "% late", "")
    takeaway(
        "Staten Island (69.54%), Queens (68.20%) and Brooklyn (61.87%) show the "
        "highest pooled late shares; Manhattan (48.47%) and the Bronx (47.92%) "
        "the lowest. These pool the backlog era with the modern regime and the "
        "borough mix of the two eras differs, so part of each gap is era "
        "composition rather than current performance."
    )

    st.dataframe(
        load_csv("sla_dsny_by_type.csv").rename(columns={
            "complaint_type": "Complaint type", "n_closed_valid": "Valid closures",
            "n_late": "Late", "pct_late": "% late",
            "median_offset_hours": "Median offset (h)"}),
        hide_index=True, width="stretch",
    )
    st.caption(
        "The by-type table has exactly one row - Graffiti is the entire cohort. "
        "A by-type SLA comparison inside DSNY is impossible from this field."
    )

# ------------------------------------------------------------------ forecast
elif page == "Forecast":
    st.title("Demand forecast: gradient boosting vs seasonal-naive baselines")
    st.info(
        "Caveats shown up front, per the module design: (1) the 2025 backtest "
        "uses OBSERVED weather, so backtest accuracy is an upper bound on "
        "operational accuracy - a live forecast also carries weather-forecast "
        "error. (2) The Jan 2026 forward forecast uses 2021-2025 month-day "
        "CLIMATOLOGY means for weather, not observed 2026 weather. (3) Training "
        "excludes 2020 (COVID distortion), using it only as lag history. "
        "(4) Weather is a single station (NOAA GHCN Central Park) standing in "
        "for five boroughs."
    )

    bt = load_csv("forecast_backtest_citywide.csv")
    bt["date"] = pd.to_datetime(bt["date"])
    long = bt.melt(
        id_vars="date",
        value_vars=["actual", "baseline_pred", "model_pred"],
        var_name="series", value_name="requests",
    )
    chart = (
        alt.Chart(long)
        .mark_line()
        .encode(
            x=alt.X("date:T", title="2025"),
            y=alt.Y("requests:Q", title="Requests per day"),
            color=alt.Color("series:N", title=""),
            tooltip=["date", "series", "requests"],
        )
        .properties(title="Citywide daily volume, 2025 backtest: actual vs lag-7 baseline vs model", height=360)
    )
    st.altair_chart(chart, width="stretch")
    takeaway(
        "On the citywide backtest the model beats both honest baselines: MAPE "
        "8.11% vs 10.07% (seasonal-naive lag-7) and 10.53% (lag-364); MAE 814.8 "
        "vs 1,023.7 requests/day. Yesterday's volume is the dominant feature "
        "(42.1% of gain); weather contributes roughly a tenth."
    )

    st.subheader("Per-segment backtest scores (2025, rolling origin)")
    results = load_forecast_results()
    rows = []
    for key, m in results.items():
        if key == "citywide":
            seg_type, seg = "citywide", "ALL"
        else:
            seg_type, seg = key.split(":", 1)
        scores = {
            "Lag-7": m["baseline_lag7"]["mape"],
            "Lag-364": m["baseline_lag364"]["mape"],
            "Model": m["model"]["mape"],
        }
        rows.append({
            "Segment type": seg_type, "Segment": seg,
            "Lag-7 MAPE %": round(scores["Lag-7"], 2),
            "Lag-364 MAPE %": round(scores["Lag-364"], 2),
            "Model MAPE %": round(scores["Model"], 2),
            "Model MAE": round(m["model"]["mae"], 1),
            "Best on MAPE": min(scores, key=scores.get),
        })
    seg_table = pd.DataFrame(rows).sort_values(
        ["Segment type", "Segment"]).reset_index(drop=True)
    ftype = st.selectbox(
        "Segment family", ["All"] + sorted(seg_table["Segment type"].unique()))
    show = seg_table if ftype == "All" else seg_table[seg_table["Segment type"] == ftype]
    st.dataframe(show, hide_index=True, width="stretch")
    takeaway(
        "The model posts the lowest MAPE on 65 of 70 segments; median "
        "complaint-type MAPE is 18.24% vs 27.12% for the lag-7 baseline. The "
        "losses are reported, not hidden: Lead, BRONX, DOB and Noise - "
        "Residential (a MAPE-only loss; its MAE beats lag-7), and Missed "
        "Collection (loses only to lag-364). MAPE explodes on thin series - "
        "EDC / Noise - Helicopter run a median of 54 requests/day, so read "
        "their MAE instead (37.4 down to 28.2 requests/day)."
    )

    st.subheader("Segment explorer: actual vs forecasts over 2025")
    seg_bt = load_csv("forecast_backtest_segments.csv")
    seg_bt["date"] = pd.to_datetime(seg_bt["date"])
    t = st.selectbox("Segment type", sorted(seg_bt["segment_type"].unique()))
    segs = sorted(seg_bt.loc[seg_bt["segment_type"] == t, "segment"].unique())
    s = st.selectbox("Segment", segs)
    sub = seg_bt[(seg_bt["segment_type"] == t) & (seg_bt["segment"] == s)]
    long = sub.melt(
        id_vars="date",
        value_vars=["actual", "baseline_pred", "baseline_pred_364", "model_pred"],
        var_name="series", value_name="requests",
    )
    chart = (
        alt.Chart(long)
        .mark_line()
        .encode(
            x=alt.X("date:T", title="2025"),
            y=alt.Y("requests:Q", title="Requests per day"),
            color=alt.Color("series:N", title=""),
            tooltip=["date", "series", "requests"],
        )
        .properties(title=f"{t}: {s} - 2025 backtest", height=320)
    )
    st.altair_chart(chart, width="stretch")

    st.subheader("Forward forecast: January 1-28, 2026 (a forecast, not observed data)")
    fwd = load_csv("forecast_2026_jan.csv")
    fwd["date"] = pd.to_datetime(fwd["date"])
    city = fwd[fwd["segment_type"] == "citywide"]
    chart = (
        alt.Chart(city)
        .mark_line(point=True)
        .encode(
            x=alt.X("date:T", title="January 2026"),
            y=alt.Y("forecast:Q", title="Forecast requests per day"),
            tooltip=["date", "forecast", "weather_basis"],
        )
        .properties(title="Citywide forward forecast, Jan 1-28 2026 (climatology weather)", height=300)
    )
    st.altair_chart(chart, width="stretch")
    takeaway(
        "The forward forecast puts citywide demand at a mean of 11,509 "
        "requests/day for Jan 1-28, 2026 (range 7,628 on Jan 1 to 13,300), in "
        "line with the recent trend - January 2025 actuals averaged 11,234/day. "
        "Weather inputs are 2021-2025 climatology, so any real January weather "
        "surprise will move actuals off this line."
    )

# ----------------------------------------------------------- methods & caveats
elif page == "Methods & caveats":
    st.title("Methods & caveats")
    st.markdown(
        """
**Data.** NYC Open Data dataset `erm2-nwe9` ("311 Service Requests from 2020
to Present"), window 2020-01-01 to 2025-12-31, pulled 2026-12-25 via the
Socrata API: 19,670,947 requests, 23 analysis columns, stored as Parquet and
queried with DuckDB. The live dataset updates daily, so these snapshot
figures will not match live counts. This dashboard reads only precomputed
aggregates.

**Cleaning rules (Sessions 2-3).** Resolution durations use only rows with
status = Closed and closed_date >= created_date (19,348,919 rows). Headline
duration stats additionally exclude durations over 365 days (294,981 rows),
leaving n = 19,053,938; including them would move the overall median from
7.06 h to 7.97 h and p90 from 431.11 h to 533.82 h. Ranked fastest/slowest
lists require n >= 1,000. 46,219 rows have negative durations and 450,736
have zero durations in the raw pull. Borough is missing on 0.20% of rows and
"Unspecified" on 0.19%. Open-request ages are measured to 2025-12-31 and are
minimum ages. Recent cohorts are right-censored (some slow 2025 requests are
still open), which biases recent-year medians down.

**Repeat definition (Session 4).** Location key = BBL where present, else the
normalized incident_address (uppercase, punctuation collapsed); the key
exists on 95.83% of requests. Requests are chained within each
(location, complaint_type) pair by created_date; a request is a 30-day
repeat when its immediately preceding request at the same location for the
same type was created within the prior 30 days (90-day variant also
computed). A repeat is a recurrence - an unresolved problem or a recurring
condition - and is never labeled a failure in this project. The 48.8%
headline treats the 4.17% of unkeyed requests as non-repeats, so it is a
floor. A BBL is a whole building: same-day housing repeats partly reflect
several households filing about one building-wide condition. Chains that
began before 2020 are invisible (left-censoring).

**The due_date limitation (Session 5).** due_date is populated on 0.35% of
all requests - 68,945 DSNY rows that are 100% Graffiti (DSNY's
graffiti-abatement workflow, 100% UNKNOWN channel) plus 16 DPR rows set
aside. No other agency records the field at all, and there is no published
per-agency SLA target in the data; this project does not invent targets.
That is why there is **no citywide "% closed after due_date" KPI anywhere
in this dashboard**: the SLA view is scoped and labeled as the DSNY
Graffiti program only (created + 30-day target in the modern era; ~43-44%
late in 2023-2025; the pooled 58.55% mixes in the 2020-2022 backlog era
and is not current performance). The honest citywide substitute is
Session 3's percentile timeliness - median and p90 resolution times,
which need no target to exist.

**E 230th Street recording-pattern flag (Session 4).** Four adjacent Bronx
lots - 655 and 661 East 230 Street, 672 and 674 East 231 Street - together
carry 386,581 requests (2.0% of the city total), virtually all Noise -
Residential; 655 East 230 Street alone averages ~108 requests a day for
six years. Volumes of that size at one street corner may reflect an
exceptionally chronic site, an agency recording practice that routes a
wider area's complaints to a default address, or both. This dataset
cannot distinguish those explanations; the figures are reported as
recorded, not as proof about the addresses themselves. Street-only
fallback keys (e.g. BROADWAY) similarly aggregate an entire street's
filings and are not single locations.

**Recording practices differ by agency.** Zero-duration closures
(closed_date = created_date) are 2.30% of valid closures citywide but
35.67% at DOHMH vs 0.00% at NYPD, and DOHMH's agency-year median moves
from 0.00 h (2020) to 24.14 h (2025) - cross-agency speed comparisons
partly compare timestamp practices, not just service speed.

**Taxonomy artifacts are not trends.** "Request Large Bulky Item
Collection" was retired after 2022 (zero requests from 2023) - its -100%
is a program change. DCA exists only in 2020 (27,905 requests); its
functions sit under DCWP from 2021, so DCWP's early years are not
like-for-like. EDC's keyed volume is effectively a single complaint type
(Noise - Helicopter), so EDC rows in type and agency views describe that
one series.

**Forecasting (Session 6).** 71 series pass the segment floor (median
daily >= 20 and >= 1,000 requests in 2025): citywide, 53 complaint types,
12 agencies, 5 boroughs. Model: LightGBM gradient boosting on lag,
rolling-mean, calendar, federal-holiday and NOAA weather features,
trained 2021-2025 (2020 excluded as COVID-distorted, kept only as lag
history), scored by leakage-free rolling-origin backtest over 2025 with
7-day horizons. Backtest weather is observed weather, so reported
accuracy is an upper bound. The Jan 2026 forward forecast uses
2021-2025 month-day climatology for weather. There are no event features
in v1; the model's largest 2025 misses concentrate on January
weekend/holiday-weekend days. MAPE distorts on thin or intermittent
series (EDC / Noise - Helicopter; Missed Collection, with 55 zero days
in 2025) - MAE is shown alongside everywhere.
"""
    )
