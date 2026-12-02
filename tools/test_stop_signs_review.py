# SPDX-License-Identifier: AGPL-3.0-or-later
"""A stop sign fact's state against the sign the sources give (#670), and whether its point is a pole (#685), as a
line's build applies the maintainer's signs: python -P -E tools/test_stop_signs_review.py."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import stop_signs_review as R  # noqa: E402


class State(unittest.TestCase):
    def fact(self, how, x=0.0, y=0.0, pin=None):
        return {"stop": "A", "towards": "B", "x": x, "y": y, "how": how, **({"pin": pin} if pin else {})}

    def test_a_correction_against_the_sign_the_sources_give(self):
        placed = self.fact("placed on the map")
        self.assertEqual(R.sign_state(placed, ("dtmpoints", 0.6, 0.6)),
                         {"id": "A → B", "state": "matches", "how": "placed on the map", "now": "dtmpoints", "off": 0.85,
                          "at": [0.0, 0.0], "src": [0.6, 0.6]})
        # in the plane, within 2 m of the DTM's sign (maintainer, 2026-11-18): 1.6 m along or across matches, 2.5 m holds
        self.assertEqual(R.sign_state(placed, ("dtmpoints", 0.0, 1.6))["state"], "matches")
        self.assertEqual(R.sign_state(placed, ("dtmpoints", 2.5, 0.0))["state"], "holds")
        # only the DTM's: OSM's stop position on the track's centre line never retires the maintainer's sign
        self.assertEqual(R.sign_state(placed, ("osm", 0.3, 0.0))["state"], "holds")
        self.assertEqual(R.sign_state(self.fact(R.OPTIONS[1]), ("osm", 0.3, 0.0))["state"], "holds")
        self.assertEqual(R.sign_state(placed, None), {"id": "A → B", "state": "holds", "how": "placed on the map", "now": None,
                                                      "off": None, "at": [0.0, 0.0], "src": None})
        # placed 1.6 m from the DTM's sign the card showed (its pin): the maintainer set theirs apart, it holds (Královka)
        self.assertEqual(R.sign_state(self.fact(R.PLACED, pin=[1.6, 0.0]), ("dtmpoints", 1.6, 0.05))["state"], "holds")
        # with the pin recorded: the source still there holds, gone elsewhere changed
        pinned = self.fact("placed on the map", pin=[5.0, 0.0])
        self.assertEqual(R.sign_state(pinned, ("osm", 5.4, 0.0))["state"], "holds")
        self.assertEqual(R.sign_state(pinned, ("osm", 9.0, 0.0))["state"], "changed")

    def test_a_confirmation_agrees_or_the_source_moved(self):
        for how in R.CONFIRMS:
            self.assertEqual(R.sign_state(self.fact(how), ("dtmpoints", 0.2, -0.1))["state"], "agrees", how)
            self.assertEqual(R.sign_state(self.fact(how), ("osm", 3.0, 0.0))["state"], "moved", how)
            self.assertEqual(R.sign_state(self.fact(how), None)["state"], "moved", how)


class Pole(unittest.TestCase):
    def test_a_placed_sign_or_a_dtm_signs_point_is_a_pole(self):
        dtm = [(10.0, 2.0)]
        f = lambda how, x, y: {"stop": "A", "towards": "B", "x": x, "y": y, "how": how}  # noqa: E731
        self.assertTrue(R.pole(f(R.PLACED, 50.0, 3.0), dtm))
        self.assertTrue(R.pole(f(R.BY_SOURCE["DTM"], 10.0, 2.0), dtm))
        self.assertTrue(R.pole(f(R.OPTIONS[0], 10.1, 2.1), dtm))  # (at the pin, the pin the DTM's)
        # OSM's stop position on the track's centre line, the GTFS point: no pole
        self.assertFalse(R.pole(f(R.OPTIONS[0], 30.0, 0.0), dtm))
        self.assertFalse(R.pole(f(R.BY_SOURCE["OSM"], 30.0, 0.0), dtm))
        self.assertFalse(R.pole(f(R.OPTIONS[1], 12.0, 2.0), dtm))


if __name__ == "__main__":
    unittest.main()
