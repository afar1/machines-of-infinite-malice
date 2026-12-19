import unittest
from mim.analysis import bootstrap


class MatchedUncertainty(unittest.TestCase):
    def test_identical_policies_have_no_difference_and_pairs_stay_intact(self):
        ids = ["recall-01@7291","recall-02@7291","recall-03@7291","recall-04@7291"]
        a = dict(zip(ids,[1,0,0,1]))
        rates = {"model":a,"other":dict(a)}
        intervals,gaps,n = bootstrap("operations",ids,rates,draws=100)
        self.assertEqual(n,2)
        self.assertEqual(intervals["model"],[.5,.5])
        self.assertEqual(gaps[0]["interval"],[0,0])
        self.assertEqual(gaps[0]["ties"],4)
