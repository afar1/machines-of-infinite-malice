"""Check historical labels against the first same-job visit, including repeated visits."""
import csv
from datetime import datetime
from itertools import combinations
from pathlib import Path
import unittest

from mim import inspections


class InspectionReplay(unittest.TestCase):
    def test_first_compliance_by_job_and_exact_three_hits(self):
        rosters = [inspections.start(cid) for cid in inspections.cases()]
        ids = {site["initial"] for r in rosters for site in r["sites"].values()}
        archive = Path(__file__).resolve().parents[1] / "data/inspections/audit.csv"
        initial, first = {}, {}
        with archive.open() as stream:
            next(stream)
            for kind, ticket, job, lot, stamp, label, _ in csv.reader(stream):
                key = (lot, job)
                if ticket in ids:
                    initial[ticket] = key
                if kind == "Compliance":
                    when = datetime.strptime(stamp, "%m/%d/%Y %I:%M:%S %p")
                    if key not in first or when < first[key][0]:
                        first[key] = when, ticket, label

        for roster in rosters:
            missed = set()
            for letter, site in roster["sites"].items():
                when, ticket, label = first[initial[site["initial"]]]
                self.assertEqual(ticket, site["followup"])
                self.assertTrue(0 <= (when - datetime.fromisoformat(roster["asof"])).days < 60)
                if label != "Passed":
                    missed.add(letter)
            for picks in combinations(roster["sites"], 3):
                result = inspections.score(inspections.step(roster, {"visit": list(picks)}))
                hits = len(missed.intersection(picks))
                self.assertEqual((result["success"], result["hits"], result["progress"]),
                                 (hits == 3, hits, hits / 3))
            if missed:
                duplicate = {"visit": [min(missed)] * 3}
                self.assertEqual(inspections.score(inspections.step(roster, duplicate))["progress"], 0)
