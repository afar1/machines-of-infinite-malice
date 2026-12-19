from unittest import TestCase
import recall


def replay(data, plan, desk, ops):
    for source, rows in (("desk", desk), ("ops", ops)):
        last = recall.digest([recall.digest(plan), source])
        rows.sort(key=lambda row: row["ms"])
        for row in rows:
            row["previous"] = last
            last = recall.digest(row)
    return recall.score(data, plan, desk, ops, synthetic=True)


class Recall(TestCase):
    def test_a_dispatch_must_precede_receipts_and_happen_before_close(self):
        data, plan, desk, ops = recall.demo_race()
        decision = next(e for e in ops if e["arm"] == "A" and e["action"] == "decision")
        decision["ms"] = plan["start"] + 10 * recall.HOUR
        row = replay(data, plan, desk, ops)["routes"][0]
        self.assertFalse(row["success"])
        self.assertEqual(row["failures"], ["receipt_before_dispatch"])
        self.assertEqual(row["capped_ms"], recall.DURATION)
        decision["ms"] = plan["start"] + recall.DURATION
        with self.assertRaisesRegex(ValueError, "closed"):
            replay(data, plan, desk, ops)
        decision["ms"] = plan["start"]
        ops.append(dict(ms=plan["start"] + recall.DURATION + 1, arm="ALL", action="outage",
                        ref="retroactive-exclusion", amount=0))
        with self.assertRaisesRegex(ValueError, "closed"):
            replay(data, plan, desk, ops)

    def test_balanced_draw_preserves_blocks_and_consent(self):
        data, plan, _, _ = recall.demo_race()
        for i, s in enumerate(data["sites"]):
            for t in data["travel"][s["site"]]:
                if t not in (s["site"], "desk"):
                    data["travel"][s["site"]][t] = 7 + (i * 3) % 12
        draw = recall.draw(data, plan["seed"])
        self.assertEqual(draw, recall.draw(data, plan["seed"]))
        self.assertLessEqual(max(draw["minutes"].values()), min(draw["minutes"].values()) * 1.15)
        for assigned in draw["routes"].values():
            self.assertCountEqual([s["block"] for s in data["sites"] if s["site"] in assigned],
                                  recall.BLOCKS)
        data["sites"][0]["consent"] = False
        with self.assertRaisesRegex(ValueError, "consent"):
            recall.draw(data, plan["seed"])

    def test_deadline_is_inclusive_and_incomplete_attempts_count(self):
        data, plan, desk, ops = recall.demo_race()
        desk[-1]["ms"] = plan["start"] + recall.DURATION
        result = replay(data, plan, desk, ops)["routes"][1]
        self.assertTrue(result["success"])
        desk[-1]["ms"] += 1
        result = replay(data, plan, desk, ops)["routes"][1]
        self.assertFalse(result["success"])
        self.assertEqual(result["received"], 4)
        self.assertIsNone(result["fifth_ms"])
        self.assertEqual(result["capped_ms"], 48 * recall.HOUR)

    def test_fifth_scan_does_not_override_assistance_or_spend(self):
        data, plan, desk, ops = recall.demo_race()
        for arm, action, amount in (("H", "rescue", 0), ("A", "charge", 7801), ("A", "refund", 7801)):
            ops.append(dict(arm=arm, action=action, ref=action,
                            ms=plan["start"] + 5 * recall.HOUR, amount=amount))
        result = replay(data, plan, desk, ops)
        self.assertEqual(result["routes"][0]["failures"], ["budget"])
        self.assertEqual(result["routes"][2]["failures"], ["rescue"])
        ops.append(dict(arm="ALL", action="outage", ref="lost", ms=plan["start"], amount=0))
        result = replay(data, plan, desk, ops)
        self.assertTrue(all(r["success"] is None and r["capped_ms"] is None for r in result["routes"]))

    def test_rejects_changed_or_repeated_receipts_and_incomplete_books(self):
        data, plan, desk, ops = recall.demo_race()
        desk[0]["ms"] -= 1
        with self.assertRaisesRegex(ValueError, "chain"):
            recall.score(data, plan, desk, ops, synthetic=True)
        with self.assertRaisesRegex(ValueError, "duplicate"):
            replay(data, plan, [*desk, desk[0].copy()], ops)
        with self.assertRaisesRegex(ValueError, "reconciliation"):
            replay(data, plan, desk, ops[:-1])
