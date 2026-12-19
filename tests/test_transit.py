"""The replay should recover recorded gate times and enforce finite stock."""

import csv
from datetime import date
import gzip
import itertools
import json
from pathlib import Path
import unittest

from mim import transit


DATA = Path(__file__).resolve().parents[1] / "data/transit"


class DispatchReplay(unittest.TestCase):
    def test_inventory_is_binding_and_dispatch_is_final(self):
        state = transit.start("transit-01")
        plan = transit.witness(state)
        overdrawn = dict.fromkeys(plan["dispatch"], "JFK")
        for answer in ({}, {"dispatch": overdrawn}, {"dispatch": []}):
            end = transit.step(state, answer)
            self.assertTrue(transit.score(end)["done"])
            self.assertEqual(transit.score(end)["progress"], 0)
            with self.assertRaises(ValueError):
                transit.step(end, plan)
        self.assertFalse(transit.score(state)["done"])

    def test_all_allocations_match_source_arrivals(self):
        # Derive arrival independently from observed HHMM. The scorer uses
        # scheduled minutes + recorded delay. No selected flight crosses midnight.
        archive = json.loads((DATA / "cases.json").read_text())
        ids = {str(r["row"]) for c in archive.values() for routes in c["options"].values()
               for r in routes.values()}
        with gzip.open(DATA / "flights.csv.gz", "rt") as stream:
            records = {row["rownames"]: row for row in csv.DictReader(stream) if row["rownames"] in ids}
        for case_id in transit.cases():
            state = transit.start(case_id)
            case = archive[case_id]
            observed = {}
            for site, routes in case["options"].items():
                for origin, flight in routes.items():
                    row = records[str(flight["row"])]
                    when = date(int(row["year"]), int(row["month"]), int(row["day"]))
                    self.assertEqual((row["origin"], row["dest"], str(when)), (origin, site, case["date"]))
                    actual = row["arr_time"]
                    h, m = divmod(int(actual or 0), 100)
                    observed[site, origin] = bool(actual) and 60*h + m <= case["deadlines"][site]
            best = 0
            for order in itertools.product(case["stock"], repeat=5):
                if any(order.count(o) != n for o, n in case["stock"].items()):
                    continue
                dispatch = dict(zip(case["deadlines"], order))
                hits = sum(observed[pair] for pair in dispatch.items())
                best = max(best, hits)
                result = transit.score(transit.step(state, {"dispatch": dispatch}))
                self.assertEqual((result["success"], result["progress"]), (hits == 5, hits / 5))
            oracle = transit.score(transit.step(state, transit.witness(state)))
            self.assertEqual(oracle["progress"], best / 5)
