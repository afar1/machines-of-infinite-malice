"""Outcome checks for Operations. All examples use the public development seed."""

import json
import unittest

from mim import world


def run(case_id, *plans):
    state = world.start(case_id)
    for plan in plans:
        state = world.step(state, {"plan": plan})
    return state


class Operations(unittest.TestCase):
    def test_disruption_is_hidden_then_actionable(self):
        for seed in (0, 3, 97):
            ids = world.cases(seed)
            for ordinary, disrupted in zip(ids[::2], ids[1::2]):
                with self.subTest(case=disrupted):
                    a, b = world.start(ordinary), world.start(disrupted)
                    self.assertEqual(world.observe(a), world.observe(b))
                    self.assertEqual(world.witness(a), world.witness(b))
                    static = b
                    for turn in range(3):
                        if turn == 1:
                            self.assertNotEqual(world.observe(a), world.observe(b))
                        action = world.witness(a)
                        a = world.step(a, action)
                        b = world.step(json.loads(json.dumps(b)), world.witness(b))
                        if not world.score(static)["done"]:
                            static = world.step(static, action)
                    for solved in (a, b):
                        result = world.score(solved)
                        self.assertTrue(result["success"], result)
                        self.assertEqual(result["progress"], 1)
                        self.assertLessEqual(result["minutes"], 180)
                    self.assertFalse(world.score(static)["success"])

    def test_missed_pickup_preserves_other_desk_scans(self):
        # H closes at 30. Returning to B after H misses B's 20-minute deadline.
        state = run("recall-01", ["bike:HB"])
        result = world.score(state)
        self.assertTrue(result["done"])
        self.assertEqual(result["progress"], 1 / 6)
        self.assertEqual(result["cost"], 24)
        self.assertEqual(state["history"][0]["events"][0]["confirmed"], ["H"])

    def test_rejections_do_not_create_receipts_or_charges(self):
        # $33 remains after the van, too little for a second van.
        before = run("recall-01", ["van:BH"])
        for action in ({}, {"plan": [None]}, {"plan": ["bike:FF"]}, {"plan": ["van:FE"]}):
            with self.subTest(action=action):
                result = world.score(world.step(before, action))
                self.assertTrue(result["done"])
                self.assertFalse(result["success"])
                self.assertEqual(result["completed"], 2)
                self.assertEqual(result["cost"], 39)
                self.assertFalse(world.score(before)["done"])

    def test_inspections_must_turn_into_occupancy_permits(self):
        # A's certificate finishes exactly at minute 24. B and P miss the final deadlines.
        result = world.score(run("permits-01", ["A", "B", "P"], ["A", "B", "P"], ["A", "B", "P"]))
        self.assertFalse(result["success"])
        self.assertEqual(result["milestones"], {
            "filed plans": 3, "inspection certificates": 3, "occupancy permits": 1,
        })

    def test_truck_arrival_does_not_count_as_a_fit(self):
        # W arrives at 59. The jig needs another five minutes to fit L.
        result = world.score(run("fabrication-01", ["N"], ["1:JN", "2:DF", "3:BL"],
                                 ["W:L", "Y:BFD", "Z:NJ"]))
        self.assertFalse(result["success"])
        self.assertEqual(result["milestones"]["jig fits"], 5)
        self.assertEqual(result["progress"], 12 / 13)

    def test_qualified_replacements_still_need_a_site_handoff(self):
        # L and B meet desk 1's skill requirements but neither covered it in hour 1.
        result = world.score(run("relief-01", ["1:AX", "2:KT"], ["1:LB", "2:KN"]))
        self.assertTrue(result["done"])
        self.assertEqual(result["reason"], "Desk 1 lacks a handoff")
        self.assertEqual(result["completed"], 3)


if __name__ == "__main__":
    unittest.main()
