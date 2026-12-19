"""Scoring checks use hypothetical station observations, never live model results."""
from unittest import TestCase

from prospective import ride


def station(bikes, docks):
    return dict(num_bikes_available=bikes, num_docks_available=docks, last_reported=1000,
                is_installed=1, is_renting=1, is_returning=1)


def stop(s, count, lat, walk=0):
    return dict(id=s, lat=lat, lon=-79.39, walk=walk, current=count)


class LastDock(TestCase):
    def setUp(self):
        self.case = dict(people=4, max_walk=580,
                         bikes={"A": stop("1", 6, 43.65), "B": stop("2", 4, 43.65, 370)},
                         docks={"W": stop("3", 5, 43.668), "X": stop("4", 4, 43.668, 230)})
        self.truth = {
            "bikes": dict(received=1000, updated=1000,
                          stations={"1": station(3, 4), "2": station(4, 0)}),
            "docks": dict(received=1000, updated=1000,
                          stations={"3": station(3, 4), "4": station(0, 10)}),
        }

    def test_inventory_moves_after_selection(self):
        choice = ride.choose(self.case)
        self.assertEqual(choice, "AW")
        self.assertFalse(ride.grade(self.case, choice, self.truth)["success"])
        ceiling = ride.choose(self.case, self.truth)
        self.assertEqual(ceiling, "BW")
        self.assertTrue(ride.grade(self.case, ceiling, self.truth)["success"])
        # Four bikes and ten docks, but the walking budget rules this pair out.
        self.assertFalse(ride.grade(self.case, "BX", self.truth)["success"])
        self.truth["docks"]["stations"]["3"]["is_returning"] = 0
        self.assertFalse(ride.grade(self.case, ceiling, self.truth)["success"])

    def test_station_age_can_invalidate_an_otherwise_fresh_feed(self):
        status = self.truth["bikes"]
        self.assertTrue(ride.fresh(status))
        status["stations"]["1"]["last_reported"] = 819
        self.assertFalse(ride.valid("1", status))
        self.assertTrue(ride.valid("2", status))
        self.assertFalse(ride.valid("missing", status))
        status["updated"] = 939
        self.assertFalse(ride.fresh(status))
