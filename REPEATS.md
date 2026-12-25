# NYC 311 (2020-2025) - Session 4: Repeat-Complaint Linkage Analysis

Generated 2026-12-25 from `data/parquet/` (19,670,947 requests) with DuckDB.
Script: `scripts/session4_analysis.py`. CSV extracts: `data/analysis/`
(`repeat_rate_by_type.csv`, `repeat_rate_by_agency.csv`,
`repeat_rate_by_borough.csv`, `top_repeat_locations.csv`,
`time_to_repeat_by_type.csv`, `repeat_after_closure_by_type.csv`;
machine-readable summary in `session4_summary.json`).

## Method (applied exactly)

- **Location key:** BBL where present; otherwise the normalized
  `incident_address` (uppercased, runs of non-alphanumeric characters
  replaced by a single space, whitespace collapsed and trimmed).
  **Key coverage:** 18,850,872 of 19,670,947 requests carry a key
  (95.83%) - 17,399,468 via BBL (88.45%) and 1,451,404 via the address
  fallback (7.38%). The remaining 820,075 requests (4.17%) have neither
  field and cannot be linked; they are excluded from every linkage figure
  below and counted separately wherever a share is stated.
- **Chain linkage:** requests are ordered within each (location key,
  complaint_type) pair by `created_date` (unique_key tiebreak). A request
  is a **30-day repeat** if the immediately preceding request at the same
  location for the same complaint type was created within the prior 30
  days; the **90-day repeat** variant uses a 90-day window. The first
  request in a chain, and any request whose predecessor falls outside the
  window, is an **initial**. A request is judged only against its most
  recent predecessor, never against any earlier one.
- **Repeat-after-closure:** among 30-day repeats, the earlier request is
  "already closed" when its recorded status is Closed and its
  `closed_date` is on or before the repeat's `created_date`. The
  closure-to-repeat gap is the repeat's `created_date` minus the earlier
  request's `closed_date`.
- **Rankings** of types/agencies require n >= 1,000 keyed requests.
- **Framing:** a repeat is a recurrence at the same location for the same
  issue within the window. It can mean a problem that was not resolved,
  or a genuinely recurring condition at a busy location (a loud venue, a
  building with chronic heating problems, a corner where cars habitually
  park illegally). Repeats are never labeled "failures" in this analysis.

This session supersedes Session 3's repeat preview (90.8% of requests
from locations filing 5+ times), which counted all complaint types over
the full six years at building level - an upper-bound concentration
measure. The figures below are the strict version: same location, same
type, in-window chain linkage.

## Headline findings

1. **Half of everything 311 receives is a repeat.** 9,603,748 of
   19,670,947 requests (48.8% of all requests; 50.9% of the 18,850,872
   location-keyed requests) are 30-day repeats - the same location had
   already filed the same complaint type within the prior 30 days.
   Under the 90-day window the count rises to 11,192,734 (56.9% of all
   requests; 59.4% of keyed). Keyed initial requests number 9,247,124
   (30-day framing) and 7,658,138 (90-day framing).
2. **Recurrence is fast.** The median gap between a repeat and its
   predecessor is 1.04 days; 48.6% of 30-day repeats arrive within 24
   hours of the previous request and 75.9% within 7 days. Repeat filing
   is mostly a same-week phenomenon, not a slow relapse.
3. **Housing conditions recur most.** HEAT/HOT WATER has the highest
   30-day repeat rate of any high-volume type: 79.0% of its 1,439,228
   keyed requests are repeats. Drug Activity is higher still at 83.9%
   (n = 86,951). The other large noise types sit at 66-74%
   (Noise - Residential 74.2%, Noise - Commercial 72.0%,
   Noise - Street/Sidewalk 66.6%), and Illegal Parking at 61.0% of
   2,476,796 keyed requests. At the low end, Request Large Bulky Item
   Collection (31.6%) and Water System (32.7%) mostly arrive as fresh
   requests - consistent with one-off service needs rather than
   recurring conditions.
4. **Repeats concentrate in very few locations.** 457,768 of 988,463
   distinct locations (46.3%) produce at least one 30-day repeat, and
   the top 1% of those repeat locations (4,578 locations) account for
   4,146,549 repeats - 43.2% of all 30-day repeats citywide. The single
   busiest location key, one Bronx street address, carries 237,173
   requests, 99.94% of them repeats (see Section 5 for what these
   extreme keys are and are not).
5. **Most repeats arrive after the earlier request was already closed.**
   For 5,666,572 of the 9,603,748 30-day repeats (59.0%), the earlier
   request was already recorded Closed when the repeat was filed, with
   a median closure-to-repeat gap of 2.97 days - the closest honest
   proxy in this data for "the problem came back after being marked
   done." Only 80,359 repeats (0.8%) were filed while the earlier
   request had never closed at all.
6. **The Bronx recurs; Staten Island does not.** The Bronx has the
   highest borough repeat rate at 62.2% of keyed requests, ahead of
   Manhattan (56.5%), Brooklyn (46.7%) and Queens (44.6%); Staten Island
   is lowest at 31.7%. By agency, NYPD (61.5% of 8,575,676 keyed) and
   HPD (60.6% of 3,842,292) carry the repeat load, while the big
   service-agency queues are mostly fresh requests: DSNY 26.3%,
   DOB 27.7%, DPR 29.6%, DOT 29.6%.

## 1. Headline counts

| Measure | 30-day window | 90-day window |
|---|---:|---:|
| Repeat requests | 9,603,748 | 11,192,734 |
| Share of all 19,670,947 requests | 48.8% | 56.9% |
| Share of 18,850,872 keyed requests | 50.9% | 59.4% |
| Initial requests (keyed) | 9,247,124 | 7,658,138 |
| Median gap to predecessor | 1.04 days | 2.08 days |

Unkeyed requests (no BBL, no usable address): 820,075 (4.17%) - excluded
from both columns. Widening the window from 30 to 90 days converts
1,588,986 initials into repeats (+16.5% on the repeat count), so most
recurrence is already captured by the 30-day window.

## 2. Repeat rate by complaint type

Top 15 types by keyed volume (rates are repeats / keyed requests):

| Complaint type | Keyed n | Repeat rate 30d | Repeat rate 90d |
|---|---:|---:|---:|
| Illegal Parking | 2,476,796 | 61.0% | 70.6% |
| Noise - Residential | 2,287,089 | 74.2% | 80.6% |
| HEAT/HOT WATER | 1,439,228 | 79.0% | 84.7% |
| Noise - Street/Sidewalk | 1,027,630 | 66.6% | 74.4% |
| Blocked Driveway | 934,179 | 38.1% | 51.2% |
| Request Large Bulky Item Collection | 632,148 | 31.6% | 44.4% |
| UNSANITARY CONDITION | 605,816 | 59.1% | 71.5% |
| Noise - Vehicle | 374,190 | 57.3% | 65.0% |
| Noise - Commercial | 359,050 | 72.0% | 79.1% |
| Abandoned Vehicle | 347,492 | 38.1% | 44.5% |
| PLUMBING | 343,427 | 53.9% | 65.8% |
| Street Condition | 325,094 | 41.2% | 50.9% |
| PAINT/PLASTER | 320,063 | 54.2% | 67.0% |
| Water System | 306,023 | 32.7% | 37.1% |
| Noise | 274,188 | 39.0% | 47.9% |

Types with repeat rates notably above the 50.9% keyed average
(n >= 1,000, beyond the top-15 table): Drug Activity 83.9%
(n = 86,951), Noise - Helicopter 79.5% (n = 170,851), Noise - Park
75.3% (n = 51,799), Maintenance or Facility 72.6% (n = 121,676),
Noise - House of Worship 71.3% (n = 9,957), Vendor Enforcement 70.2%
(n = 68,989), Encampment 70.0% (n = 165,077), Animal in a Park 66.7%
(n = 27,100), Traffic Signal Condition 65.0% (n = 1,094), Violation of
Park Rules 60.6% (n = 27,662). Full 275-type table:
`repeat_rate_by_type.csv`.

Two reading notes. First, the high-rate types are dominated by
conditions that are episodic by nature - noise, heat, encampments,
drug activity - where the same location plausibly generates the same
complaint again and again regardless of how the earlier request was
handled. Second, Blocked Driveway's jump from 38.1% (30d) to 51.2%
(90d) is the largest window sensitivity in the top 15: driveway
recurrence runs on a slower cycle than the other parking/noise types.

## 3. Repeat rate by agency and borough

By agency (n >= 1,000 for all rows shown; full table in
`repeat_rate_by_agency.csv`):

| Agency | Keyed n | Repeat rate 30d | Repeat rate 90d |
|---|---:|---:|---:|
| EDC | 170,851 | 79.5% | 85.3% |
| NYPD | 8,575,676 | 61.5% | 69.7% |
| HPD | 3,842,292 | 60.6% | 70.4% |
| DHS | 210,837 | 56.8% | 64.1% |
| DCA | 27,833 | 52.8% | 59.5% |
| OSE | 70,952 | 45.3% | 56.6% |
| DOE | 7,970 | 40.9% | 48.5% |
| TLC | 171,685 | 40.2% | 49.6% |
| DEP | 915,718 | 30.5% | 36.2% |
| DOT | 756,487 | 29.6% | 37.8% |
| DPR | 741,161 | 29.6% | 36.1% |
| DOHMH | 480,029 | 29.2% | 37.9% |
| DCWP | 109,714 | 28.2% | 38.9% |
| DOB | 573,598 | 27.7% | 35.4% |
| DSNY | 2,193,917 | 26.3% | 35.2% |

EDC's rate is not a general agency pattern: EDC's keyed volume is
effectively a single complaint type, Noise - Helicopter (170,851 keyed
requests in both tables), so EDC's 79.5% is the helicopter-noise rate.
The substantive split is between the two enforcement/housing queues
(NYPD, HPD - around 60%) and the service/infrastructure agencies
(DSNY, DOB, DPR, DOT, DEP - 26-31%), whose work is more often a
one-time fix or collection.

By borough (keyed requests; full table in `repeat_rate_by_borough.csv`):

| Borough | Keyed n | Repeat rate 30d | Repeat rate 90d |
|---|---:|---:|---:|
| BRONX | 4,093,317 | 62.2% | 70.5% |
| MANHATTAN | 3,805,977 | 56.5% | 65.6% |
| BROOKLYN | 5,669,041 | 46.7% | 55.4% |
| QUEENS | 4,503,626 | 44.6% | 52.6% |
| STATEN ISLAND | 775,452 | 31.7% | 38.6% |
| Unspecified | 3,396 | 43.9% | 51.0% |

(A further 63 keyed rows have no borough value.) The Bronx's lead is
consistent with its housing stock driving the highest-recurrence types
(HEAT/HOT WATER, UNSANITARY CONDITION) and with the chronic-location
table below, which is Bronx-heavy.

## 4. Time-to-repeat

Gap = days from a repeat to its immediate predecessor in the chain
(30-day repeats; full table in `time_to_repeat_by_type.csv`):

| Complaint type | Repeats (30d) | Median gap | p25 | p75 |
|---|---:|---:|---:|---:|
| Noise - Residential | 1,697,473 | 0.16 d (~4 h) | 0.00 | 3.05 |
| Illegal Parking | 1,509,583 | 1.95 d | 0.30 | 7.08 |
| HEAT/HOT WATER | 1,136,698 | 0.87 d | 0.08 | 4.02 |
| Noise - Street/Sidewalk | 684,578 | 0.97 d | 0.03 | 6.07 |
| UNSANITARY CONDITION | 357,857 | 0.12 d | 0.00 | 7.57 |
| Blocked Driveway | 355,577 | 2.89 d | 0.17 | 11.61 |
| Noise - Commercial | 258,692 | 0.99 d | 0.03 | 6.02 |
| Noise - Vehicle | 214,338 | 0.87 d | 0.02 | 6.00 |
| Request Large Bulky Item Collection | 199,554 | 7.16 d | 3.82 | 14.19 |
| PLUMBING | 185,040 | 0.07 d | 0.00 | 6.88 |
| PAINT/PLASTER | 173,441 | 0.00 d | 0.00 | 7.17 |
| Noise - Helicopter | 135,766 | 0.21 d | 0.01 | 3.01 |
| Street Condition | 133,835 | 3.27 d | 0.46 | 10.74 |
| Abandoned Vehicle | 132,425 | 1.50 d | 0.12 | 7.10 |
| Encampment | 115,577 | 0.10 d | 0.00 | 2.10 |

The housing-condition types (PAINT/PLASTER, PLUMBING, UNSANITARY
CONDITION) have median gaps at or near zero days - the typical repeat
is filed the same day as its predecessor, often within the hour. That
pattern is consistent with several households in one building filing
about the same building-wide condition on the same day (a BBL is a
whole building), and with batch filings; it should not be read as one
person re-filing instantly. Bulky Item Collection is the mirror image:
median 7.16 days, the slowest recurrence cycle among major types -
households booking repeat collections on a weekly rhythm.

## 5. Chronic locations

988,463 distinct location keys carry the 18,850,872 keyed requests
(median 4 requests per location). 457,768 locations (46.3%) have at
least one 30-day repeat. Concentration is steep:

- Top 1% of repeat locations (4,578 locations): 4,146,549 repeats =
  **43.2% of all 30-day repeats**.
- The top 20 locations by requests and the top 20 by repeats are
  nearly the same list (full table: `top_repeat_locations.csv`).

Top locations by total requests (modal address shown):

| # | Address (borough) | Dominant type / agency | Requests | Repeats (30d) | Repeat share |
|---|---|---|---:|---:|---:|
| 1 | 655 EAST 230 STREET (Bronx) | Noise - Residential / NYPD | 237,173 | 237,023 | 99.9% |
| 2 | 672 EAST 231 STREET (Bronx) | Noise - Residential / NYPD | 118,328 | 118,300 | 100.0% |
| 3 | 78-15 PARSONS BOULEVARD (Queens) | Noise - Vehicle / NYPD | 58,679 | 58,610 | 99.9% |
| 4 | 82-68 164 STREET (Queens) | Drug Activity / NYPD | 21,933 | 21,824 | 99.5% |
| 5 | BROADWAY, street-only key (Manhattan) | Noise - Street/Sidewalk / NYPD | 21,623 | 20,418 | 94.4% |
| 6 | 2176 TIEBOUT AVENUE (Bronx) | HEAT/HOT WATER / HPD | 21,287 | 20,986 | 98.6% |
| 7 | 957 WOODYCREST AVENUE (Bronx) | HEAT/HOT WATER / HPD | 20,753 | 20,295 | 97.8% |
| 8 | 1465 WASHINGTON AVENUE (Bronx) | Noise - Residential / NYPD | 16,606 | 16,419 | 98.9% |
| 9 | 674 EAST 231 STREET (Bronx) | Noise - Residential / NYPD | 16,589 | 16,562 | 99.8% |
| 10 | 1000 5 AVENUE / Central Park lot (Manhattan) | Noise - Park / DPR | 15,355 | 14,680 | 95.6% |
| 11 | JFK Airport lot (Queens) | Taxi Complaint / TLC | 14,815 | 14,391 | 97.1% |
| 12 | 661 EAST 230 STREET (Bronx) | Noise - Residential / NYPD | 14,491 | 14,483 | 99.9% |
| 13 | 177 SANDS STREET (Brooklyn) | Noise - Residential / NYPD | 13,372 | 13,254 | 99.1% |
| 14 | 191 UNION STREET (Brooklyn) | Illegal Parking / NYPD | 12,751 | 12,715 | 99.7% |
| 15 | 88-08 151 AVENUE (Queens) | Noise - Helicopter / EDC | 12,618 | 12,576 | 99.7% |

**How to read this table - three different things are mixed in it.**
(1) *Very large single lots:* the JFK Airport and Central Park/Met
BBLs each aggregate an entire site (79 and 74 distinct address strings
respectively), so their totals are site totals, not building totals.
(2) *Large residential buildings:* 2176 Tiebout Avenue and 957
Woodycrest Avenue are single Bronx residential addresses whose
requests are dominated by HEAT/HOT WATER - the classic chronic-building
pattern, at roughly 10 filings a day across six years. (3) *Extreme
single addresses:* 655 East 230 Street alone averages ~108 requests a
day for six years, and four of the top twelve keys - 655 and 661 East
230 Street, 672 and 674 East 231 Street - are lots on the same two
adjacent Bronx blocks, together carrying 386,581 requests (2.0% of
every request in the city), virtually all Noise - Residential.
Volumes of that size at one street corner go beyond what one
building's residents plausibly file; they
may reflect an exceptionally chronic site, an agency recording
practice that routes a wider area's complaints to a default address,
or both. This dataset cannot distinguish those explanations, and the
figures are reported as recorded, not as proof about the addresses
themselves. Street-only fallback keys (BROADWAY, 2 AVENUE) similarly
aggregate an entire street's filings and are not single locations.

## 6. Repeat-after-closure

Of the 9,603,748 30-day repeats, classified by the state of the
immediately preceding request when the repeat was created:

| State of earlier request | Repeats | Share |
|---|---:|---:|
| Already Closed (closed_date <= repeat's created_date) | 5,666,572 | 59.0% |
| Recorded Closed, but closure dated after the repeat was created (or closed_date missing) | 3,856,817 | 40.2% |
| Never Closed (status other than Closed in the snapshot) | 80,359 | 0.8% |

For the already-closed group - **the problem came back after being
marked done**, in the limited sense that a new request for the same
issue at the same location was filed after the earlier one was closed -
the median time from closure to the repeat filing is **2.97 days**.
By type (n >= 1,000; full table in `repeat_after_closure_by_type.csv`):

| Complaint type | Repeats after closure | Median closure-to-repeat gap |
|---|---:|---:|
| Illegal Parking | 1,313,946 | 2.75 d |
| Noise - Residential | 1,051,666 | 1.78 d |
| Noise - Street/Sidewalk | 521,685 | 2.37 d |
| HEAT/HOT WATER | 460,711 | 3.63 d |
| Blocked Driveway | 296,966 | 4.91 d |
| Noise - Commercial | 198,622 | 2.34 d |
| Request Large Bulky Item Collection | 161,867 | 5.60 d |
| Noise - Vehicle | 159,976 | 2.12 d |
| Abandoned Vehicle | 110,716 | 2.63 d |
| Non-Emergency Police Matter | 83,975 | 2.04 d |
| Street Condition | 78,761 | 5.34 d |
| Water System | 72,278 | 1.98 d |
| UNSANITARY CONDITION | 65,649 | 7.06 d |
| Encampment | 61,871 | 1.33 d |
| Noise | 51,319 | 5.87 d |

The middle bucket (40.2%) deserves care: those earlier requests are
Closed in the snapshot, but their closure is dated after the repeat
arrived - so at filing time the earlier request was still in handling
(or its closure date was never recorded; 53,922 Closed rows citywide
lack a closed_date). They are neither "came back after closure" nor
"filed while open" in a clean sense and are kept separate for that
reason. UNSANITARY CONDITION has the longest median return time after
closure (7.06 days) and Encampment the shortest (1.33 days) among the
top 15 - but for episodic conditions (noise, encampments, parking) a
fast post-closure repeat is at least as consistent with the condition
simply occurring again as with the earlier handling having missed it.

## Caveats

- **Left-censoring at the window start.** Chains that began before
  2020-01-01 are invisible: a request filed in early January 2020 whose
  predecessor was filed in December 2019 is counted as an initial.
  Repeat rates for the first 30 (90) days of 2020 are therefore
  understated; the effect is negligible at the six-year scale.
- **A BBL is a tax lot, i.e. a whole building.** "Same location" for
  housing types usually means the same building, not the same
  household; same-day repeat clusters partly reflect multiple
  households filing about one building-wide condition.
- **Location count differs slightly from Session 3's preview** (988,463
  here vs 989,033 there): Session 4's address key additionally
  normalizes punctuation and collapses whitespace, merging ~570
  spelling variants of the same address into one key.
- **Coverage:** 4.17% of requests carry neither BBL nor a usable
  address and are excluded from linkage; if unkeyed requests recur at
  different rates than keyed ones, the citywide repeat share shifts
  accordingly. The 48.8%-of-all-requests headline treats unkeyed
  requests as non-repeats and is therefore a floor.
- **Snapshot state:** status and closed_date are as recorded in the
  pulled snapshot (Dec 25, 2026 pull of the 2020-2025 window); later
  agency updates to these records are not reflected.
