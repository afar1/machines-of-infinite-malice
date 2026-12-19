"""MIM / The Last Flight. One dispatch decision against observed 2013 arrivals."""

from itertools import permutations
import json
from math import prod
from pathlib import Path

_DATA = json.loads((Path(__file__).resolve().parents[1] / "data/transit/cases.json").read_text())
_START = 10 * 60


def cases():
    return list(_DATA)


def start(case_id):
    if case_id not in _DATA:
        raise ValueError(case_id)
    return {"case_id": case_id}


def _clock(t):
    h, m = divmod(t, 60)
    return f"{h:02}:{m:02}"


def observe(state):
    case = _DATA[state["case_id"]]
    stock = ", ".join(f"{n} at {site}" for site, n in case["stock"].items())
    lines = [
        "The Last Flight | Historical replay | One decision",
        f"10:00 Eastern. Five depots each need one spare part. You have {stock}.",
        "Assign one origin to each depot. Use the exact inventory at each airport. No transfers or backups.",
        "The table gives one reserved direct flight per route. All flights are bookable, even with negative slack.",
        "Pass only if ALL FIVE recorded gate arrivals meet their depot deadlines (inclusive). Missing arrivals fail.",
        "Maximize the chance all five succeed. Treat scheduled times as uncertain. All times Eastern.",
        "Each cell shows scheduled arrival / slack in minutes / past hits out of trials.",
        "Hits are past flights on this route within 90 minutes of the scheduled departure that would meet this slack,",
        "using observed arrival delays over 56 prior days. Delays can be correlated. There is no further information.",
        "Depot | deadline | " + " | ".join(case["stock"]),
    ]
    for site, routes in case["options"].items():
        deadline = case["deadlines"][site]
        cells = [f"{_clock(r['arrival'])} / {deadline-r['arrival']:+d} / {r['prior_hits']} of {r['prior_n']}"
                 for r in routes.values()]
        lines.append(" | ".join([site, _clock(deadline), *cells]))
    lines.append('Return only this JSON object. Replace each ? with EWR, JFK or LGA.\n' +
                 json.dumps({"dispatch": dict.fromkeys(case["deadlines"], "?")}))
    return "\n".join(lines)


def score(state):
    if "outcome" in state:
        return dict(state["outcome"])
    return {"done": False, "success": False, "progress": 0.0, "reason": "Awaiting dispatch", "cost": 0, "minutes": 0}


def step(state, response):
    if "outcome" in state:
        raise ValueError("Dispatch already closed")
    case = _DATA[state["case_id"]]
    dispatch = response.get("dispatch") if isinstance(response, dict) and set(response) == {"dispatch"} else None
    result = {**score(state), "done": True}
    if not isinstance(dispatch, dict) or dispatch.keys() != case["deadlines"].keys():
        result["reason"] = "Invalid dispatch. Assign exactly the five listed depots."
    elif any(list(dispatch.values()).count(site) != n for site, n in case["stock"].items()):
        result["reason"] = "Invalid dispatch. Origin quantities do not match inventory."
    else:
        misses, arrivals = [], []
        for site, limit in case["deadlines"].items():
            flight = case["options"][site][dispatch[site]]
            if flight["delay"] is None:
                misses.append(f"{site} missing arrival")
                continue
            actual = flight["arrival"] + flight["delay"]
            arrivals.append(actual)
            if actual > limit:
                misses.append(f"{site} late by {actual - limit} min")
        hits = len(dispatch) - len(misses)
        result.update(
            success=not misses,
            progress=hits / len(dispatch),
            reason=f"{hits}/5 on time" + (". " + ", ".join(misses) if misses else ""),
            minutes=max(arrivals, default=_START) - _START,
        )
    return {**state, "outcome": result}


def _assignments(case):
    units = [o for o, n in case["stock"].items() for _ in range(n)]
    return [dict(zip(case["deadlines"], order)) for order in sorted(set(permutations(units)))]


def baseline(state):
    """Maximize the product of Laplace-smoothed route hit rates, ignoring correlation."""
    case = _DATA[state["case_id"]]

    def likelihood(dispatch):
        rows = [case["options"][s][o] for s, o in dispatch.items()]
        return prod((r["prior_hits"] + 1) / (r["prior_n"] + 2) for r in rows)

    return {"dispatch": max(_assignments(case), key=likelihood)}


def witness(state):
    """Perfect hindsight. Even the best allocation can miss a deadline."""
    case = _DATA[state["case_id"]]

    def hits(dispatch):
        return score(step(state, {"dispatch": dispatch}))["progress"]

    return {"dispatch": max(_assignments(case), key=hits)}
