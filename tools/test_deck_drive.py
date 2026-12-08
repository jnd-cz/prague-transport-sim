# SPDX-License-Identifier: AGPL-3.0-or-later
"""tools/deck_drive.py: ways driven over the decks as the page reads them, their events and places (#1018)."""
import os
import sys
import unittest

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import deck_drive as dd  # noqa: E402
import zps_decks as zd  # noqa: E402


def area(pts, cls="road", level=1):
    return {"c": cls, "l": level, "r": [list(p) for p in pts]}


def flat(z):
    return lambda x, y: np.full(np.shape(x), z)


ROAD = [[0.0, 0.0], [60.0, 0.0]]
UP = lambda s: np.ones(len(s), bool)  # noqa: E731


class Drive(unittest.TestCase):
    def kinds(self, ev):
        return {e["what"] for e in ev}

    def test_a_level_deck_is_driven_clean(self):
        decks = zd.PageDecks([area([(0, -5, 210), (60, -5, 210), (60, 5, 210), (0, 5, 210)])])
        ev, m = dd.drive(decks, ROAD, 4.0, flat(200.0), dd.GRADE, "car", 1, UP)
        self.assertEqual(ev, [])
        self.assertGreater(m, 55)

    def test_a_deck_tilted_across_and_stepped_along(self):
        """One side 1 m over the other (12 % across 8 m), and a corner 0.6 m out of line mid-way."""
        decks = zd.PageDecks([area([(0, -5, 210), (30, -5, 210.6), (60, -5, 210), (60, 5, 211), (0, 5, 211)])])
        ev, _ = dd.drive(decks, ROAD, 4.0, flat(200.0), dd.GRADE, "car", 1, UP)
        self.assertIn("tilt", self.kinds(ev))

    def test_a_hole_over_a_drop(self):
        decks = zd.PageDecks([area([(0, -5, 210), (25, -5, 210), (25, 5, 210), (0, 5, 210)]),
                              area([(31, -5, 210), (60, -5, 210), (60, 5, 210), (31, 5, 210)])])
        ev, _ = dd.drive(decks, ROAD, 4.0, flat(200.0), dd.GRADE, "car", 1, UP)
        self.assertEqual([e["what"] for e in ev if e["what"] == "gap"], ["gap"])

    def test_a_street_under_a_bridge_is_not_on_it(self):
        decks = zd.PageDecks([area([(20, -10, 207), (40, -10, 207), (40, 10, 207), (20, 10, 207)])])
        ev, m = dd.drive(decks, ROAD, 4.0, flat(200.0), dd.GRADE, "car", 1)
        self.assertEqual((ev, m), ([], 0.0))

    def test_a_tram_reads_the_deck_at_its_rails(self):
        """The track at 200 m under a flyover at 206 m: not on it; its own bed at 200.05 m: on it."""
        decks = zd.PageDecks([area([(20, -10, 206), (40, -10, 206), (40, 10, 206), (20, 10, 206)]),
                              area([(0, -2, 200.05), (60, -2, 200.05), (60, 2, 200.05), (0, 2, 200.05)], cls="tram")])
        ev, m = dd.drive(decks, ROAD, dd.TRACK_HW, flat(200.0), dd.GRADE, "tram", 7,
                         level=lambda s: np.full(len(s), 200.0))
        self.assertEqual(ev, [])
        self.assertGreater(m, 55)

    def test_a_trams_deck_off_its_rails(self):
        """The bed 0.3 m over the rails: `off`; a track's grade is its rails', so a steep deck at its rails is clean."""
        decks = zd.PageDecks([area([(0, -2, 200.3), (60, -2, 200.3), (60, 2, 200.3), (0, 2, 200.3)], cls="tram")])
        ev, _ = dd.drive(decks, ROAD, dd.TRACK_HW, flat(200.0), dd.GRADE, "tram", 7, level=lambda s: np.full(len(s), 200.0))
        self.assertEqual(self.kinds(ev), {"off"})
        self._steep()

    def test_the_metres_a_deck_stands_over_and_under_its_rails(self):
        """A bed 3 cm over the rails for 30 m and 6 cm under them for 30 m: no event (OFF is 10 cm), counted in
        metres of track, the places over listed."""
        decks = zd.PageDecks([area([(0, -2, 200.03), (30.5, -2, 200.03), (30.5, 2, 200.03), (0, 2, 200.03)], cls="tram"),
                              area([(30, -2, 199.94), (60, -2, 199.94), (60, 2, 199.94), (30, 2, 199.94)], cls="tram")])
        rails = {}
        ev, m = dd.drive(decks, ROAD, dd.TRACK_HW, flat(190.0), dd.GRADE, "tram", 7, level=lambda s: np.full(len(s), 200.0),
                         rails=rails)
        self.assertEqual(ev, [])
        self.assertAlmostEqual(rails["over"], 29, delta=1.5)
        self.assertAlmostEqual(rails["under"], 29, delta=1.5)
        self.assertEqual((rails["over_deep"], rails["under"] - rails["under_deep"]), (0.0, 0.0))
        self.assertAlmostEqual(rails["worst"], 0.03, places=6)
        self.assertEqual(len(rails["at"]), int(rails["over"]))
        self.assertEqual({e["area"] for e in rails["at"]}, {0})

    def _steep(self):
        steep = zd.PageDecks([area([(0, -2, 200.0), (60, -2, 212.0), (60, 2, 212.0), (0, 2, 200.0)], cls="tram")])
        ev, _ = dd.drive(steep, ROAD, dd.TRACK_HW, flat(190.0), dd.GRADE, "tram", 7, level=lambda s: 200.0 + 0.2 * s)
        self.assertEqual(ev, [])


class Places(unittest.TestCase):
    def test_events_near_each_other_are_one_place(self):
        ev = [{"x": 0.0, "y": 0.0, "kind": "car", "what": "tilt", "v": 0.1, "way": 1, "area": 3},
              {"x": 20.0, "y": 0.0, "kind": "tram", "what": "step", "v": 0.2, "way": 9, "area": 4},
              {"x": 500.0, "y": 0.0, "kind": "car", "what": "steep", "v": 0.2, "way": 2, "area": 5}]
        pl = dd.places(ev)
        self.assertEqual([p["events"] for p in pl], [2, 1])
        self.assertEqual((pl[0]["car"], pl[0]["tram"], pl[0]["count"]), ([1], [9], {"car tilt": 1, "tram step": 1}))


if __name__ == "__main__":
    unittest.main()
