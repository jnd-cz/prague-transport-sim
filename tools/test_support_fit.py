# SPDX-License-Identifier: AGPL-3.0-or-later
"""tools/support_fit.py: a bridge's supports on their row, a gate's feet square to the track (#1234)."""
import os
import sys
import unittest

import shapely

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import catenary  # noqa: E402
import support_fit as S  # noqa: E402

TRACK = [[(0.0, 0.0), (200.0, 0.0)]]
DECK = catenary.Decks([shapely.box(-5, -7, 205, 7)])
BRIDGE = [[[0, 200]]]


def pts(*at, source="dtm-ti-wms"):
    return [(float(x), float(y), False, {"sid": f"{x},{y}", "source": source}) for x, y in at]


class Fit(unittest.TestCase):
    def test_a_pole_on_a_surveyed_lamp_stays_there(self):
        p = pts((20, 5.0), (50, 5.1), (80, 4.9), (110, 5.0)) + [(140.0, 5.6, False, {"sid": "l", "source": "truth", "surveyed": True})]
        self.assertEqual(S.fit(p, TRACK, BRIDGE, DECK)[0][-1][:2], (140.0, 5.6))

    def test_a_bridges_supports_go_onto_their_row(self):
        p = pts((20, 5.0), (50, 5.1), (80, 4.9), (110, 5.0)) + pts((140, 5.6), (170, 3.0), source="truth")
        out, rep = S.fit(p, TRACK, BRIDGE, DECK)
        self.assertEqual([round(q[1], 2) for q in out], [5.0, 5.0, 5.0, 5.0, 5.0, 3.0])   # (the row DPP's, 2 m in; the last too far)
        self.assertEqual([(i, why) for i, why, *_ in rep["left"]], [(5, "far off its row")])
        self.assertEqual([q[3]["sid"] for q in out], [q[3]["sid"] for q in p])

    def test_no_row_where_they_disagree_and_none_off_a_bridge(self):
        p = pts((20, 6.5), (50, 5.5), (80, 4.5), (110, 6.9))
        self.assertEqual(S.fit(p, TRACK, BRIDGE, DECK)[0], p)
        p = pts((20, 5.0), (50, 5.2), (80, 4.8), (110, 5.0))
        self.assertEqual(S.fit(p, TRACK, [[]], DECK)[0], p)

    def test_a_lamp_post_neither_makes_the_row_nor_moves(self):
        p = pts((20, 5.0), (50, 5.1), (80, 5.0), source=S.LAMP) + pts((110, 5.3))
        self.assertEqual(S.fit(p, TRACK, BRIDGE, DECK)[0], p)

    def test_a_seam_between_decks_is_no_edge(self):
        t = S.Tracks(TRACK)
        for gap, want in ((1.0, 9.0), (2.0, 4.0)):
            decks = catenary.Decks([shapely.box(0, -4, 200, 4), shapely.box(0, 4 + gap, 200, 9)])
            self.assertAlmostEqual(S.deck_lat(decks, t, 0, 100, 1), want)
        self.assertIsNone(S.deck_lat(catenary.Decks([shapely.box(0, 5, 200, 9)]), t, 0, 100, 1))   # (the track on none)


GATES = {"stretches": [{"kind": "arch", "name": "here", "line": [[0, 0], [200, 0]]}], "twins": [{"x": 100, "y": 0}], "lone": [{"x": 150, "y": 5}]}


class Gates(unittest.TestCase):
    def test_two_feet_across_are_one_gate_square_at_dpps(self):
        p = pts((50, 5)) + pts((52, -5.4), source="truth") + pts((101, 5), (99, -5), (150, 5))
        held, was = S.fit(p, TRACK, [[]], None, GATES)   # (the placed foot 2 m off: it stays, and so does its other, until answered)
        self.assertEqual([q[:2] for q in held[:2]], [(50, 5), (52, -5.4)])
        self.assertEqual([(i, what) for i, _, what in was["held"]], [(1, "a foot of a gate, here")])
        self.assertEqual((held[1][3]["gate"], held[1][3]["across"]), ("arch", [50, 5]))
        out, rep = S.fit(p, TRACK, [[]], None, {**GATES, "placed": [{"x": 52, "y": -5.4, "fit": True}]})
        self.assertEqual([g["kind"] for g in rep["gates"]], ["arch", "twin", "arch"])
        feet = [[tuple(round(v, 2) for v in q) for q in g["feet"]] for g in rep["gates"]]
        self.assertEqual(feet[0], [(50.0, 5.0), (50.0, -5.2)])     # (DPP's foot stands; the width the median of 10.4 and 10)
        self.assertEqual(feet[1], [(100.0, 5.0), (100.0, -5.0)])
        self.assertEqual(feet[2], [(150.0, 5.0), (150.0, -5.2)])   # (the foot no source has)
        self.assertEqual(len(out), 6)
        self.assertEqual([q[3].get("gate") for q in out], ["arch", "arch", "twin", "twin", "arch", "arch"])

    def test_on_a_bridge_a_gates_feet_stand_on_the_rows(self):
        p = [q for x in (20, 60, 100, 140) for q in pts((x, 6.7), (x + 0.6, -6.7))] + pts((180, 6.1), (181, -6.4), source="truth")
        out, _ = S.fit(p, TRACK, BRIDGE, DECK, {**GATES, "twins": [], "lone": []})
        self.assertEqual([(round(x, 2), round(y, 2)) for x, y, *_ in out[-2:]], [(180.5, 6.7), (180.5, -6.7)])

    def test_feet_too_far_along_or_apart_are_no_gate(self):
        p = pts((50, 5), (54, -5), (100, 8), (100, -8))
        out, rep = S.fit(p, TRACK, [[]], None, {**GATES, "lone": []})
        self.assertEqual((out, rep["gates"]), (p, []))

    def test_a_foot_placed_beside_dpps_is_left_out_and_a_straight_mast_is_no_foot(self):
        p = pts((50, 5), (50, -5)) + pts((52.5, 5.2), (80, 5), (80, -5), source="truth") + pts((110, 5), (110, -5))
        gates = {**GATES, "lone": [], "poles": [{"sid": "110,5"}, {"sid": "110,-5"}]}
        for stays in ({}, {"placed": [{"x": 52.5, "y": 5.2, "fit": False}]}):   # (the maintainer's: kept until the answer lets it go)
            out, rep = S.fit(p, TRACK, [[]], None, {**gates, **stays})
            self.assertEqual((rep["twice"], out[2][:2], rep["held"][0][:2]), ([], (52.5, 5.2), (2, (50, 5))))
        out, rep = S.fit(p, TRACK, [[]], None, {**gates, "placed": [{"x": 52.5, "y": 5.2, "fit": True}]})
        self.assertEqual((rep["twice"], len(rep["gates"]), len(out)), ([2], 2, 6))
        self.assertEqual([q[3].get("gate") for q in out], ["arch"] * 4 + [None] * 2)

    def test_a_gates_feet_name_each_other(self):
        out, _ = S.fit(pts((50, 5), (50, -5)), TRACK, [[]], None, {**GATES, "lone": []})
        self.assertEqual([q[3]["across"] for q in out], [[50.0, -5.0], [50.0, 5.0]])

    def test_a_pole_the_facts_give_an_arm_is_marked(self):
        out, _ = S.fit(pts((20, 5), (50, 5)), TRACK, [[]], None, None, {"poles": [{"sid": "50,5"}]})
        self.assertEqual([q[3].get("alone") for q in out], [None, True])


if __name__ == "__main__":
    unittest.main()
