# NYC 311 (2020-2025) - Session 5: SLA Analysis, Re-scoped to the DSNY Graffiti Cohort

Generated 2026-12-25 from `data/parquet/` (19,670,947 requests) with DuckDB.
Script: `scripts/session5_analysis.py`. CSV extracts: `data/analysis/`
(`sla_dsny_by_year.csv`, `sla_dsny_by_type.csv`, `sla_dsny_by_borough.csv`;
machine-readable summary in `session5_summary.json`).

## Why this session is re-scoped

The original plan - "share of all requests closing after their `due_date`" -
is not computable citywide, because the field barely exists in this dataset:

- `due_date` is populated on **68,961 of 19,670,947 requests (0.35%)**.
- **68,945 are DSNY** (3.06% of DSNY's 2,250,271 requests) and **16 are DPR**
  (all complaint type "Maintenance or Facility", created 2020, all Closed).
- The other 18 agencies record no `due_date` at all.

Everything below is therefore an analysis of one narrow cohort - the DSNY
requests that carry a `due_date` - characterized first, before any finding,
because the cohort turns out to be a single program workflow, not a sample
of DSNY.

## 1. The cohort: what the 68,945 DSNY due_date rows actually are

**The cohort is DSNY's graffiti-abatement queue, and nothing else.**

- **Complaint type: 100% Graffiti** (descriptor also uniformly "Graffiti",
  facility_type uniformly "N/A"). DSNY handled 75,645 Graffiti requests in
  2020-2025 - 3.36% of its 2,250,271 requests - and 68,945 of them (91.14%)
  carry a `due_date`. None of DSNY's other 53 complaint types has a single
  populated `due_date`: not Missed Collection (303,014 requests across its
  two type labels), not Request Large Bulky Item Collection (632,148), not
  any enforcement or condition type.
- **Channel: 100% UNKNOWN.** Every DSNY Graffiti request in the dataset -
  all 75,645 - arrived through the UNKNOWN channel, and the cohort sits
  entirely inside it. DSNY overall is PHONE 1,278,674 (56.8%), ONLINE
  680,480 (30.2%), MOBILE 150,733 (6.7%), UNKNOWN 139,400 (6.2%). The
  cohort never touches DSNY's public intake channels.
- **Weekday-skewed entry:** 15.58% of cohort requests were created on a
  Saturday or Sunday, vs 21.76% for DSNY overall - consistent with staff
  or batch entry of graffiti reports rather than direct public filing.
- **Years:** coverage inside Graffiti is stable, not switched on late:
  2020: 4,170 of 4,668 Graffiti requests (89.3%) · 2021: 4,123 of 4,386
  (94.0%) · 2022: 11,939 of 12,979 (92.0%) · 2023: 12,477 of 13,595 (91.8%)
  · 2024: 19,622 of 21,694 (90.5%) · 2025: 16,614 of 18,323 (90.7%).
  Cohort growth mirrors graffiti volume itself.
- **Boroughs:** BROOKLYN 37,166 (53.9%), MANHATTAN 14,724 (21.4%),
  QUEENS 8,994 (13.0%), BRONX 6,945 (10.1%), STATEN ISLAND 1,116 (1.6%);
  no missing or "Unspecified" borough (DSNY overall has 8,884 such rows,
  none with a `due_date`). Coverage of each borough's DSNY volume ranges
  from 4.65% (Brooklyn) to 0.52% (Staten Island) - graffiti geography,
  not a uniform draw.
- **Statuses:** Closed 68,503 (99.36%), Open 429, Pending 13 - and zero
  In Progress or Assigned, states DSNY uses 11,059 times elsewhere. 21 of
  the Closed rows lack a valid `closed_date` and drop out of the timing
  analysis, leaving **n = 68,482** for everything in Section 3. For scale:
  that is 3.07% of DSNY's 2,233,262 valid closures.

**Limits, stated plainly:** this cohort can support claims about how
DSNY's graffiti program sets and meets its own target dates. It supports
no claim about DSNY as a whole, about sanitation service generally, or
about any other agency. Any "SLA" number below is a property of this one
workflow.

## 2. What `due_date` appears to mean in this data

The official NYC Open Data definition describes `due_date` as the date by
which the agency is expected to update the service request under its SLA.
Checked against the data, the field agrees with a *generated target date*
in the modern era and disagrees with a fixed SLA offset in the early era:

- **2023-2025: a mechanical created + 30 days.** In each of those years
  the modal and median gap from `created_date` to `due_date` is exactly
  30 days; 30,348 cohort rows sit at exactly 720.00 hours, and 44.4% of
  the whole cohort is at a 30-day gap (in 2024 alone, 12,177 of 19,622,
  62.1%). The gap preserves the creation time-of-day (0 due dates fall at
  midnight; due-date hours mirror creation hours), so the field is
  `created_date + offset`, not a calendar deadline.
- **A second, shorter target appears in 2024-2025:** 14,277 cohort rows
  have gaps of 5-9 days, 12,979 of them created in 2024-2025 (7,008 in
  2024; 5,971 in 2025), with the
  6-day gap alone at 3,823 rows in 2024 - a roughly one-week target
  applied to a subset alongside the 30-day one.
- **No business-day adjustment:** 32.7% of due dates fall on a Saturday
  or Sunday. The offset counts calendar days straight through weekends.
- **2020-2022: no fixed offset at all.** Median gap by created year:
  2020: 11,283.8 h with a modal gap of 470 days · 2021: 2,753.1 h, modal
  106 days · 2022: 2,736.2 h, modal 146 days - with a long right tail
  (cohort p90 gap 3,877.8 h; maximum 29,883.2 h, ~3.4 years; minimum
  120.0 h; no zero or negative gaps). Whatever produced `due_date` for
  the early cohorts set heterogeneous, often far-future dates -
  consistent with target dates being extended or rescheduled on a
  backlogged queue, or set to scheduled abatement dates, rather than
  stamped once from an SLA rule.
- **It is not the "next update" date in practice:** `due_date` never
  equals `resolution_action_updated_date` (0 of 68,945), and in 41,934
  rows (60.8%) the last recorded agency action is dated *after* the
  `due_date` had already passed (in 27,011 it falls before).

**Working interpretation used below:** `due_date` is the graffiti
program's own target date for the request - created + 30 days (sometimes
~1 week) in the 2023-2025 workflow, irregular and far-future in
2020-2022. "Late" therefore means exactly one thing: *closed after the
program's own recorded target date, inside this one workflow.*

## 3. Late vs on-time inside the cohort (n = 68,482 valid closures)

Late = `closed_date > due_date`.

- **Overall: 40,094 of 68,482 closed late - 58.55%.** The median signed
  offset (closed − due) is **+714.30 h (+29.8 days)**. Among late rows the
  median lateness is 935.88 h (39.0 days); among on-time rows the median
  earliness is 585.74 h (24.4 days); the p90 offset is +7,593.57 h
  (316 days). Sensitivity: excluding 754 closures dated after 2025-12-31
  (future-dated closures flagged in the quality report), the late share
  is 58.27% (39,464 of 67,728) - the headline does not rest on them.

### By year created - a regime break between 2022 and 2023

| Year | n | Late | % late | Median offset (h) | Median late (h) | Median early (h) |
|---|---:|---:|---:|---:|---:|---:|
| 2020 | 4,092 | 3,965 | 96.90% | +4,286.32 | 4,334.32 | 225.68 |
| 2021 | 4,086 | 3,949 | 96.65% | +7,981.52 | 8,193.57 | 418.48 |
| 2022 | 11,849 | 10,975 | 92.62% | +3,853.74 | 4,161.57 | 634.26 |
| 2023 | 12,460 | 5,466 | 43.87% | −297.34 | 868.10 | 591.49 |
| 2024 | 19,575 | 8,637 | 44.12% | −250.90 | 716.08 | 546.90 |
| 2025 | 16,420 | 7,102 | 43.25% | −330.47 | 716.01 | 612.14 |

The 2020-2022 "lateness" is a backlog artifact, not a near-miss against a
deadline: the 2020 cohort's median resolution time was 16,550.8 h
(~690 days) and 4,082 of its 4,092 valid closures were recorded in a
later calendar year than the request was created - the early graffiti
queue sat for years and was cleared in bulk. Median resolution collapses
across the break (2022 cohort: 6,191.8 h; 2023: 807.0 h; 2025: 422.7 h,
~17.6 days), at the same time as `due_date` becomes the uniform +30-day
target (Section 2). From 2023 on, the workflow is in a stable regime:
**~43-44% of graffiti requests close after their 30-day target**, the
median closure lands ~10-14 days *before* the target, and the median
late closure lands ~30-36 days after it.

### By complaint type

There is nothing to rank: the cohort contains exactly one complaint
type. `sla_dsny_by_type.csv` has a single row - Graffiti, n = 68,482,
58.55% late. A by-type SLA comparison inside DSNY is impossible from
this field.

### By borough (all five boroughs have n >= 500)

| Borough | n | Late | % late | Median offset (h) | Median late (h) | Median early (h) |
|---|---:|---:|---:|---:|---:|---:|
| STATEN ISLAND | 1,113 | 774 | 69.54% | +715.91 | 716.80 | 516.43 |
| QUEENS | 8,955 | 6,107 | 68.20% | +716.20 | 1,203.50 | 560.55 |
| BROOKLYN | 36,862 | 22,805 | 61.87% | +715.29 | 889.57 | 584.60 |
| MANHATTAN | 14,661 | 7,106 | 48.47% | −131.28 | 935.88 | 608.24 |
| BRONX | 6,891 | 3,302 | 47.92% | −89.87 | 1,142.32 | 563.71 |

Brooklyn, Queens and Staten Island have median offsets of ~+715-716 h -
the typical closure in those boroughs lands a full target cycle (~30
days) after the due date - while Manhattan and the Bronx medians are
negative (typical closure before the target). Read with care: these
borough figures pool the 2020-2022 backlog era with the 2023-2025
regime, and the borough mix of the two eras differs, so part of each
borough gap is era composition rather than current performance.

## 4. Citywide SLA analysis: not possible from this dataset

A citywide on-time/SLA rate cannot be computed, for a simple structural
reason: **the only deadline-like field in the dataset is populated on
0.35% of rows, for one complaint type at one agency** (plus 16 DPR
rows). Eighteen of twenty agencies record no `due_date` whatsoever, and
DSNY records it for none of its other 53 complaint types. There is no
published per-agency SLA target in the data either, and this project
does not invent targets for agencies that never recorded one - any
"citywide % on time" figure built from this dataset would be fabricated.

The honest substitute is what Session 3 already produced: percentile
timeliness without a deadline - median and p90 resolution time by
agency, complaint type, borough and year (`ANALYSIS.md`,
`data/analysis/resolution_by_*.csv`). Those numbers describe how long
service actually takes, agency by agency, without pretending a target
exists.

**Downstream consequence for Session 6:** the dashboard plan's KPI
"% closed after due_date" cannot be a citywide KPI. It must either be
scoped and labeled as the DSNY Graffiti cohort figure (58.55%,
n = 68,482, target = the program's own due_date) or dropped from the
header.

## Caveats

- **Era mixing:** pooled cohort figures (58.55% late; the borough
  table) combine the 2020-2022 backlog era - irregular far-future due
  dates, multi-year resolution - with the 2023-2025 fixed-target
  regime. Year-split figures are the reliable read; pooled figures
  describe the six-year record, not current performance.
- **"Late" is measured against the program's own recorded target,**
  whose meaning shifted across eras (Section 2). It is not a statutory
  or published SLA breach measure.
- **Right-censoring:** 442 cohort requests (429 Open, 13 Pending) are
  excluded from the late analysis because they have not closed; the
  2025 cohort in particular may still accumulate late closures.
- **Future-dated closures:** 754 cohort closures carry a `closed_date`
  after 2025-12-31 (maximum offset +91,358.51 h). They are included in
  the headline and excluded in the sensitivity figure (58.27%); they
  barely move any result.
- **Snapshot state:** statuses and dates are as recorded in the
  Dec 25, 2026 pull; later agency updates are not reflected.
