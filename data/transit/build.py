"""Rebuild the frozen allocation replay from public CC0 flight records."""
import csv
from collections import defaultdict
from datetime import date, timedelta
import gzip
import hashlib
from io import StringIO
from itertools import permutations
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SOURCE = "https://raw.githubusercontent.com/vincentarelbundock/Rdatasets/cc03c29690889dbe83089f5206e2422db8c3f71f/csv/nycflights13/flights.csv"
SHA256 = "b791a2590c9167aa0bd3cb45af3f64101180878cf088c183eae4011e3a654f42"
ORIGINS = ("EWR", "JFK", "LGA")
# Eastern time destinations with all three origin options in every schedule.
SITES = "ATL BOS CLE CLT DTW FLL MCO MIA PBI TPA".split()


def minutes(hhmm):
    hours, mins = divmod(int(hhmm), 100)
    return hours * 60 + mins


def records():
    raw = gzip.decompress((ROOT / "flights.csv.gz").read_bytes())
    if hashlib.sha256(raw).hexdigest() != SHA256:
        raise ValueError("Flight record digest mismatch")
    routes = defaultdict(list)
    for row in csv.DictReader(StringIO(raw.decode("utf-8"))):
        if row["dest"] in SITES:
            routes[row["origin"], row["dest"]].append({
                "date": date(2013, int(row["month"]), int(row["day"])),
                "row": int(row["rownames"]),
                "flight": row["carrier"] + row["flight"],
                "departure": minutes(row["sched_dep_time"]),
                "arrival": minutes(row["sched_arr_time"]),
                "delay": int(row["arr_delay"]) if row["arr_delay"] else None,
            })
    return routes


def freeze(routes, index):
    day = date(2013, 3, 5) + timedelta(days=25 * (index % 12) + 8 * (index // 12))
    sites = [SITES[(index + 3 * i) % len(SITES)] for i in range(5)]
    stock = {o: 1 if o == ORIGINS[index % 3] else 2 for o in ORIGINS}
    options = {}
    for site in sites:
        options[site] = {}
        for origin in ORIGINS:
            rows = routes[origin, site]
            eligible = [r for r in rows if r["date"] == day and 660 <= r["departure"] <= 1080]
            if len({(r["arrival"], r["departure"], r["flight"]) for r in eligible}) != len(eligible):
                raise ValueError("Scheduled flight identity must be unique")
            option = min(eligible, key=lambda r: (r["arrival"], r["departure"], r["flight"]))
            options[site][origin] = {k: v for k, v in option.items() if k != "date"}

    # Keep at least four schedules viable using timetables alone.
    earliest = {s: min(r["arrival"] for r in options[s].values()) for s in sites}
    units = [o for o in stock for _ in range(stock[o])]
    offsets = sorted(max(options[s][o]["arrival"] - earliest[s] for s, o in zip(sites, order))
                     for order in set(permutations(units)))
    deadlines = {s: earliest[s] + offsets[3] + 20 for s in sites}
    for site, row in options.items():
        for origin, option in row.items():
            history = [
                r["delay"] for r in routes[origin, site]
                if 2 <= (day - r["date"]).days <= 57
                and abs(r["departure"] - option["departure"]) <= 90
            ]
            option["prior_n"] = len(history)
            option["prior_hits"] = sum(
                d is not None and option["arrival"] + d <= deadlines[site] for d in history
            )
    return {"date": str(day), "stock": stock, "deadlines": deadlines, "options": options}


def dataset():
    routes = records()
    return {f"transit-{i+1:02d}": freeze(routes, i) for i in range(36)}


if __name__ == "__main__":
    target = ROOT / "cases.json"
    frozen = json.dumps(dataset(), indent=2) + "\n"
    if target.exists():
        if target.read_text() != frozen:
            raise ValueError("Regeneration differs from frozen cases")
        print("Validated every frozen timetable, prior and delay against the source.")
    else:
        target.write_text(frozen)
