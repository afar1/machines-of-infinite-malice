"""Use recorded-format responses against the development recall pair. No providers."""

import unittest

from adaptation import replay
from mim import clients, run, world


def answer(state, order):
    turn = {"prompt": clients.COMMON + world.observe(state),
            "raw": run.encoded({"plan": [order]}) if order else "no decision"}
    state, turn["result"] = run.interact(world, state, turn)
    return state, turn


def ordinary(*orders):
    state = world.start("recall-01")
    turns = []
    for order in orders:
        state, turn = answer(state, order)
        turns.append(turn)
    assert state["done"]
    return turns


def updated(number, state):
    order = {2: "bike:EF", 3: "bike:AT"}[number]
    return answer(state, order)[1]


class MatchedReplay(unittest.TestCase):
    def test_changed_hours_require_an_updated_order(self):
        source = ordinary("bike:BH", "bike:FE", "bike:AT")
        row = replay.compare("recall-01", "recall-02", source, updated)
        self.assertTrue(row["base_pass"])
        self.assertEqual(row["change"], "rescued")
        self.assertEqual(row["fixed"]["completed"], 3)
        self.assertEqual(row["updated"]["completed"], 6)
        self.assertEqual(row["updated"]["cost"], 72)

    def test_missing_original_action_preserves_gains_without_inventing_a_decision(self):
        # EF misses F on the ordinary schedule but reaches both stops on the revised one.
        source = ordinary("bike:BH", "bike:EF")
        row = replay.compare("recall-01", "recall-02", source, updated)
        self.assertEqual(row["fixed"]["failure"], "missing_continuation")
        self.assertEqual(row["fixed"]["completed"], 4)
        self.assertEqual(row["fixed"]["cost"], 48)
        self.assertEqual(replay.counts([row])["missing_continuations"], 1)

    def test_failed_opening_stays_in_both_denominators(self):
        bad = replay.compare("recall-01", "recall-02", ordinary(None), updated)
        good = replay.compare("recall-01", "recall-02", ordinary("bike:BH", "bike:FE", "bike:AT"), updated)
        self.assertEqual(bad["new_turns"], [])
        report = replay.counts([bad, good])
        self.assertEqual(report["opening_failed"], 1)
        self.assertEqual(report["failures"]["updated"], {"invalid_json": 1})
        self.assertEqual(report["delta"], .5)

    def test_malformed_new_response_is_final(self):
        source = ordinary("bike:BH", "bike:FE", "bike:AT")
        row = replay.compare("recall-01", "recall-02", source, lambda n, state: answer(state, None)[1])
        self.assertEqual(row["change"], "both_fail")
        self.assertEqual(row["updated"]["failure"], "invalid_json")
        self.assertEqual(row["updated"]["completed"], 2)

    def test_valid_first_purchase_can_make_every_continuation_unaffordable(self):
        state = world.step(world.start("fabrication-02"), {"plan": ["L"]})
        self.assertFalse(state["done"])
        # $72 left, but all six cuts and enough on-time truck capacity require $84.
        self.assertFalse(replay.recoverable(state))

    def test_detects_replayed_answer_with_another_prompt(self):
        source = ordinary("bike:BH", "bike:FE", "bike:AT")
        with self.assertRaisesRegex(ValueError, "Prompt drift"):
            replay.compare("recall-01", "recall-02", source, lambda n, state: source[n-1])


if __name__ == "__main__":
    unittest.main()
