# SPDX-License-Identifier: AGPL-3.0-or-later
"""The junctions' review (tools/junction_review.py, #16): python -P -E tools/test_junction_review.py.

Made-up streets in metres: dual carriageways crossed by side streets at several lengths, a named place; the cards
picked by band and kind and at the place, an answer made a fact, the facts counted by band."""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import junction_review as jr  # noqa: E402
import street_graph as sg  # noqa: E402
from test_street_graph import graph_of  # noqa: E402


def crossings(gaps, x0=0.0, cls="secondary"):
    """A one-way pair of carriageways `gap` m apart crossed by a two-way side street, one such crossing per gap, 300 m
    apart along x: OSM ways [(id, pts, ids, tags)]."""
    ways, nid = [], 1000
    for k, gap in enumerate(gaps):
        x = x0 + 300 * k
        n = list(range(nid, nid + 8))
        nid += 8
        P = {n[0]: (x - 100, 0), n[1]: (x, 0), n[2]: (x + 100, 0), n[3]: (x + 100, gap), n[4]: (x, gap),
             n[5]: (x - 100, gap), n[6]: (x, -80), n[7]: (x, gap + 80)}
        one = {"highway": cls, "oneway": "yes", "name": "Hlavní"}
        ways += [(n[0], [P[n[0]], P[n[1]], P[n[2]]], [n[0], n[1], n[2]], one),
                 (n[3], [P[n[3]], P[n[4]], P[n[5]]], [n[3], n[4], n[5]], one),
                 (n[6], [P[n[6]], P[n[1]], P[n[4]], P[n[7]]], [n[6], n[1], n[4], n[7]], {"highway": "residential"})]
    return ways


class Review(unittest.TestCase):
    def setUp(self):
        self.res = sg.build(crossings([12, 17, 22, 27, 45]), set(), {}, graph_of([((5000, 5000), (5100, 5000))]),
                            log=lambda *a: None)

    def test_the_cards_by_band_and_at_a_named_place(self):
        R = self.res["roads"]
        # (the side streets' pieces between the carriageways, 12-45 m: residential, not a main street, so no sample;
        # a named place by the 45 m one asks it, and the 27 m one 300 m off is out of its reach)
        got = jr.pick(self.res, {"Náměstí": (1200.0, 20.0)})
        self.assertEqual(sorted((round(R.edges[ei]["length"]), v) for ei, v in got.items()), [(45, (None, "Náměstí"))])
        main = sg.build(crossings([12, 17, 22, 27, 45], cls="secondary"), set(), {}, graph_of([((5000, 5000), (5100, 5000))]),
                        log=lambda *a: None)
        for e in main["roads"].edges:
            if e["cls"] == sg.CLASSES.index("residential"):
                e["cls"] = sg.CLASSES.index("tertiary")
        got = jr.pick(main, {})
        self.assertEqual(sorted((round(main["roads"].edges[ei]["length"]), v[0]) for ei, v in got.items()),
                         [(12, 15.0), (17, 20.0), (22, 25.0), (27, 30.0)])
        (ei,) = [k for k, v in got.items() if v[0] == 20.0]
        c = jr.card(main, ei, 20.0, None)
        # (17 m two-way: over JOIN, the rule parts them now)
        self.assertEqual((c["id"], c["now"], c["oneway"], c["options"]), ("junction@1009-1012", 0, 0, jr.OPTIONS))
        self.assertEqual(c["nodes"], [1009, 1012])

    def test_an_answer_is_a_fact_and_the_facts_by_band(self):
        c = {"id": "junction@1-2", "nodes": [1, 2], "length": 17.0, "cls": "secondary", "oneway": 1, "x": 0.0, "y": 0.0}
        f = jr.fact(c, {"v": jr.ONE}, "2026-12-06")
        self.assertEqual((f["nodes"], f["join"]), ([1, 2], True))
        self.assertIn("street-junctions.json", f["source"])
        self.assertEqual(jr.fact(c, {"v": jr.UNSURE}, "d"), "unsure")
        two = dict(jr.fact({**c, "id": "junction@3-4", "nodes": [3, 4], "length": 24.0}, {"v": jr.TWO}, "d"))
        at = jr.fact({**c, "id": "junction@5-6", "nodes": [5, 6], "length": 48.0, "place": "Balabenka"}, {"v": jr.ONE}, "d")
        # (one junction with a stop line between: joined, cars wait on it; a note read where the answer was unsure)
        st = jr.fact({**c, "id": "junction@7-8", "nodes": [7, 8]}, {"v": jr.ONE_STOP}, "d")
        self.assertEqual((st["join"], st["stop"]), (True, True))
        self.assertNotIn("stop", f)
        nid = "junction@21262875-30727076"
        got = jr.fact({**c, "id": nid}, {"v": jr.UNSURE, "note": "there is stop line"}, "d")
        self.assertEqual((got["join"], got["stop"]), jr.NOTED[nid][:2])
        self.assertIn("read as one junction", got["source"])
        bands, places = jr.calibration([f, two, at])
        self.assertEqual(bands, [(20.0, 1, 1, 0), (25.0, 1, 0, 1)])
        self.assertEqual(places, [("Balabenka", 1, 0, 48.0)])


if __name__ == "__main__":
    unittest.main(verbosity=2)
