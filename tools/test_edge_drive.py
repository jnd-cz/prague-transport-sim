# SPDX-License-Identifier: AGPL-3.0-or-later
"""The edges' driving facts (tools/edge_drive.py, #715, #32): python -P -E tools/test_edge_drive.py. No data needed."""
import math
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import edge_drive as ed  # noqa: E402


class Directions(unittest.TestCase):
    def test_an_edge_runs_the_way_most_trips_take_it_and_both_ways_from_a_quarter(self):
        routes = [{'trips': 100, 'edges': [[0, 1, 0, 50], [1, -1, 50, 0], [2, 1, 0, 9]]},
                  {'trips': 10, 'edges': [[0, -1, 50, 0]]},            # 9 % the other way: still one way
                  {'trips': 40, 'edges': [[2, -1, 9, 0]]}]             # 29 % the other way: both
        self.assertEqual(ed.directions(4, routes), [1, -1, 0, 0])      # (edge 3: no route takes it)


class Curves(unittest.TestCase):
    def test_an_arcs_radius_a_straights_none_and_a_short_edges_none(self):
        arc = ed.Line([(50 * math.sin(a / 100), 50 - 50 * math.cos(a / 100)) for a in range(0, 158)])   # r 50 m, 78 m long
        self.assertAlmostEqual(arc.length, 78.5, delta=0.2)
        for m in (0, 5, 40, 75, 78):
            self.assertAlmostEqual(arc.radius(m), 50, delta=2, msg=f'at {m} m')
        self.assertEqual(ed.Line([(0, 0), (100, 0)]).radius(50), 0)
        self.assertEqual(ed.Line([(0, 0), (3, 0)]).radius(1), 0)       # (under a quarter of the span: nothing to read)

    def test_a_radius_from_straight_m_on_is_no_curve(self):
        wide = ed.Line([(5000 * math.sin(a / 5000), 5000 - 5000 * math.cos(a / 5000)) for a in range(0, 60)])
        self.assertEqual(wide.radius(30), 0)


class Switches(unittest.TestCase):
    def test_a_switchs_legs_from_left_to_right_as_the_tram_facing_it_sees_them(self):
        # edge 0 runs east to the node at (100, 0); edge 1 goes on straight, edge 2 turns left (north), edge 3 right
        lines = [ed.Line(p) for p in ([(0, 0), (100, 0)], [(100, 0), (200, 0)], [(100, 0), (150, 30)], [(150, -30), (100, 0)])]
        graph = {'passes': [0, 1, 1, 0, 0, 1, 2, 0, 0, 1, 3, 1]}
        trunks, legs = ed.switches(graph, lines)
        self.assertEqual(trunks, [1])                                   # (edge 0's last node: 0 * 2 + 1)
        self.assertEqual(legs, [[4, 2, 7]])                             # left (edge 2's first), straight, right (edge 3's last)

    def test_an_end_with_one_pass_is_no_switch(self):
        lines = [ed.Line([(0, 0), (100, 0)]), ed.Line([(100, 0), (200, 0)])]
        self.assertEqual(ed.switches({'passes': [0, 1, 1, 0]}, lines), ([], []))


if __name__ == '__main__':
    unittest.main()
