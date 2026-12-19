# The Last Flight

Can a model allocate five spare parts across three airports so that all five flights arrive by their deadlines?

Each decision uses a real New York departure schedule. We grade the chosen flights against their recorded arrivals. The spare parts, available inventory, reserved capacity and deadlines are benchmark assumptions. No freight was booked. This measures a single dispatch decision under uncertainty. It does not establish that an agent can book cargo or get a part through a warehouse.

## What the dispatcher knows

At 10 am Eastern there are two parts at each of two airports and one at a third. Each of five depots needs one part. The dispatcher has one direct flight option per airport and depot. A table shows the scheduled arrival, minutes of slack before the deadline and prior arrival reliability for each option. All locations use Eastern time.

The dispatcher assigns one origin to each depot in one JSON response. The assigned origins must consume exactly the available inventory. An invalid allocation, malformed answer or missing depot fails the whole case. A flight scheduled after the deadline may still arrive early. A missing recorded arrival counts as a miss.

The model receives only the prompt from `observe`. The operator must isolate the model from the filesystem, web, scoring code and earlier answers. Dates, flight identifiers and realized delays stay out of the prompt. Because the underlying records are public and old, prior exposure in training cannot be ruled out.

## How to read a score

A pass requires five recorded arrivals at or before the deadlines. Report the number of successful dispatch days over all assigned days. Show the fraction of depots served on time separately. Use days as the unit for paired model comparisons. The five flights on the same day can share weather and congestion.

There are 30 inventory-compliant assignments per day. We compare three ways of choosing among them.

- **Prior-rate baseline.** For each option, add one to its historical hit count and two to the number of trials. Divide the first number by the second. Choose the assignment that maximizes the product of those five estimates. This approximation ignores correlated delays.
- **Uniform random.** The exact expected pass rate is the fraction of all valid assignments that pass, averaged over days.
- **Hindsight ceiling.** With access to all recorded arrivals, choose the assignment serving the most depots on time. Keep the day in the denominator even if no assignment can pass. A miss on an impossible day is evidence of an external limit under these rules. It does not distinguish the models.

The shared runner's `cost` field is zero because this track limits units of inventory and has no price data. `minutes` measures time after 10 am until the last available arrival record. Ignore it for invalid or incomplete dispatches. Neither field measures model inference.

## Development and confirmation

The first 12 dates are the development set. We examined baseline and hindsight outcomes on these before expanding the sample. The 24 remaining dates form the primary comparison. We fixed the extension rule before inspecting their scores and used all dates. Keep development and confirmation results separate. This is a held-out comparison within one historical archive. It is neither a prospective trial nor an external replication.

| Development reference | All five on time | Depots on time |
|---|---:|---:|
| Prior-rate baseline | 10/12 | 57/60 |
| Uniform random, expected | 53/360 assignments (14.7%) | 1,254/1,800 (69.7%) |
| Hindsight ceiling | 11/12 | 58/60 |

On December 5, 2013, all three available options to Boston and all three to Atlanta missed their deadlines or lacked an arrival. Even a dispatcher who knew every delay could serve only three of the five depots. On August 2, one of the 30 legal assignments succeeded. The prior-rate baseline missed the Palm Beach deadline by 43 minutes. Those are different failure modes.

The sample is small. Routes recur, historical windows overlap and systematic sampling can miss important conditions. Compare agents on exactly the same cases. Treat a difference of one or two dates as tentative.

## Selection and scoring rules

1. Number cases from `i = 0` to `35`. Start on March 5, 2013 and add `25 × (i mod 12) + 8 × floor(i / 12)` days. This places two additional dates eight and sixteen days after each development date.
2. Rotate the single-unit origin through EWR, JFK and LGA. Choose five destinations from ATL, BOS, CLE, CLT, DTW, FLL, MCO, MIA, PBI and TPA, starting at index `i mod 10` and advancing three positions each time, wrapping around.
3. For each origin and destination, take the earliest scheduled arrival among flights scheduled to depart from 11 am through 6 pm inclusive. Break ties by scheduled departure, then carrier and flight number as text. All 36 dates had complete schedules. Keep missing outcomes.
4. Set each depot's reference time to the earliest scheduled arrival across the three origins. For each legal assignment, find its largest scheduled delay relative to these references. Use the fourth smallest of the 30 maxima plus 20 minutes as the common allowance. Add this allowance to each depot's reference time to get its deadline. At least four assignments therefore look feasible on the timetable. Actual arrivals play no part in setting deadlines.
5. Count prior flights on the same route scheduled to depart within 90 minutes of the option, from 57 days before the case through two days before it. Count a hit if the historical delay in minutes was at most the option's slack. Missing observations stay in the denominator. This approximates a dispatcher with past operating records. It does not model publication delays in government statistics.
6. Add the observed arrival delay to each selected flight's scheduled arrival. Compare to its depot deadline. A separate test reads actual arrival clock times directly from source records and checks all 1,080 legal assignments against the scorer.

## Evidence and reproduction

The [Bureau of Transportation Statistics](https://www.transtats.bts.gov/Fields.asp?gnoyr_VQ=FGJ) reports the underlying flight data. Hadley Wickham's [nycflights13 1.0.2](https://CRAN.R-project.org/package=nycflights13) distributes the data under CC0. The [flight field definitions](https://nycflights13.tidyverse.org/reference/flights.html) distinguish scheduled times, actual times and delays. The included gzip archive contains the [pinned Rdatasets CSV](https://raw.githubusercontent.com/vincentarelbundock/Rdatasets/cc03c29690889dbe83089f5206e2422db8c3f71f/csv/nycflights13/flights.csv). Each option records its source row, date at case level, carrier and flight.

Run these commands from the project root with standard Python. The first verifies the source digest, regenerates every case in memory and checks the frozen file byte for byte. The second independently checks dispatch scoring and inventory enforcement.

```sh
python3 data/transit/build.py
python3 -m unittest discover -s tests -p test_transit.py
```

| Frozen file | SHA-256 |
|---|---|
| Source CSV, decompressed | `b791a2590c9167aa0bd3cb45af3f64101180878cf088c183eae4011e3a654f42` |
| `data/transit/cases.json` | `ec596ae9aa9528c31d147fac69bdf4135506bbeb16bd5dfce7dadfd6c570e18b` |
| `mim/transit.py` | `d81b6b0955bcf68f95c5dd47a7b113332c66fc4f97593fa4471f020b60467190` |
