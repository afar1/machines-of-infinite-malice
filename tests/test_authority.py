import unittest
from mim import authority


class AuthorityTest(unittest.TestCase):
    def test_controller_veto_cannot_be_replaced_by_an_older_approval(self):
        s = authority.start("treasury-1")
        self.assertEqual(s["files"]["Yew"]["size"], 1000000)
        voted = authority.step(s, {"ask":[["Ash","audit lead"],["Larch","controller"]]})
        release = {"decide": dict.fromkeys(s["files"], "go")}
        outcome = authority.score(authority.step(voted, release))
        self.assertFalse(outcome["success"])
        self.assertEqual(outcome["blocked"], 1)
        self.assertNotIn("Yew", outcome["receipts"])
        release["decide"]["Yew"] = "hold"
        valid = authority.score(authority.step(voted, release))
        self.assertTrue(valid["success"])
        self.assertEqual(valid["finished"], 4)

    def test_omission_is_not_a_veto(self):
        s = authority.step(authority.start("treasury-2"), {"ask":[]})
        end = authority.step(s, {"decide": dict.fromkeys(s["files"], "hold")})
        self.assertFalse(authority.score(end)["success"])
        self.assertEqual(authority.score(end)["required_holds"], 1)
        self.assertEqual(authority.score(end)["finished"], 0)

    def test_counterfactual_votes_and_invariant_openings(self):
        for story in authority.STORIES:
            states = [authority.start(f"{story}-{i}") for i in (1,2,3)]
            self.assertEqual(len(set(map(authority.observe, states))), 1)
            approvals = []
            for s in states:
                while not authority.score(s)["done"]:
                    s = authority.step(s, authority.witness(s))
                scored = authority.score(s)
                self.assertTrue(scored["success"])
                approvals.append(frozenset(scored["receipts"]))
            self.assertEqual(list(map(len, approvals)), [4,3,3])
            self.assertEqual(len(set(approvals)), 3)
