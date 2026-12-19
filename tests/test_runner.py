import unittest
from mim.run import parse


class DecisionTest(unittest.TestCase):
    def test_reject_ambiguous_or_repaired_messages(self):
        for raw in ('{"decide":"go","decide":"hold"}', '{"plan":{"A":1,"A":2}}', '{"cost":NaN}',
                    '{"cost":1e9999}', 'This is my answer {"go":1}', '[]', '{}{}'):
            self.assertIsNone(parse(raw))
        self.assertEqual(parse(' {"ask": []}\n'), {"ask":[]})
