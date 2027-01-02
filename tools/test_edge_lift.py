# SPDX-License-Identifier: AGPL-3.0-or-later
"""The rails' height over their bed as a field over the graph (tools/edge_lift.py, #715): python -P -E tools/test_edge_lift.py"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import edge_lift as L  # noqa: E402
import track_styles as TS  # noqa: E402

OFF = {"embedded": 0, "panels": 0, "grass": 0.04, "ballast": 0.17}


def mm(x, d=0.17):
    """The offset d blended at x of its ramp, in mm."""
    x = min(1.0, x)
    return round(d * x * x * (3 - 2 * x) * 1000)


def line_rule(secs, n):
    return [round(TS.lift([{"s0": a, "s1": b, "style": s} for a, b, s in secs], OFF, k * 2.0) * 1000) for k in range(n)]


class Field(unittest.TestCase):
    def test_plain_track_is_the_lines_rule(self):
        # one edge of 200 m: ballast from 20 to 120 (ramps of 15 m), grass from 150 to 170 (20 m: ramps of 10)
        secs = [[20.0, 120.0, "ballast", "lidar"], [150.0, 170.0, "grass", "list"]]
        v, = L.field([0], [1], [200.0], [secs], OFF)
        self.assertEqual(v[:101], line_rule([s[:3] for s in secs], 101))
        self.assertEqual((v[10], v[13], v[35], v[80]), (0, mm(6 / 15), 170, mm(1.0, 0.04)))

    def test_a_section_over_a_node_is_one_stretch(self):
        # two edges in a row, 0-100 and 100-160 (the second drawn the other way): ballast from 40 of the first to the
        # second's 50 m from the node; along the route that is one section 40-150
        v0, v1 = L.field([0, 2], [1, 1], [100.0, 60.0], [[[40.0, 100.0, "ballast", ""]], [[10.0, 60.0, "ballast", ""]]], OFF)
        route = line_rule([(40.0, 150.0, "ballast")], 81)
        self.assertEqual(v0[:51], route[:51])
        self.assertEqual([v1[k] for k in (30, 25, 5, 2)], [route[50], route[55], route[75], 0])
        self.assertEqual(v0[50], 170)   # (the node: no ramp between the two edges)

    def test_a_section_written_short_of_its_edges_end_reaches_it(self):
        # an edge of 16.824 m whose section is written 0-16.8: its last sample, at its end, is in the section
        v0, v1 = L.field([0, 1], [1, 2], [16.824, 40.0], [[[0.0, 16.8, "ballast", ""]], [[0.0, 40.0, "ballast", ""]]], OFF)
        self.assertEqual((v0[-1], v1[0], L.stretches([[0.1, 16.8, "ballast", ""]], 16.824, OFF, 0.17)), (170, 170, [[0.0, 16.824]]))

    def test_two_tracks_merging_have_one_value_at_the_switch(self):
        # legs 0 and 1 end at node 9, the stem 2 leaves it. Leg 0 is ballast throughout, leg 1 paved to 6 m before the
        # switch, the stem ballast for 100 m and more: at the node the nearest end of the bed is leg 1's, 6 m back
        styles = [[[0.0, 80.0, "ballast", ""]], [[0.0, 74.0, "embedded", ""], [74.0, 80.0, "ballast", ""]], [[0.0, 200.0, "ballast", ""]]]
        v0, v1, v2 = L.field([0, 1, 9], [9, 9, 2], [80.0, 80.0, 200.0], styles, OFF)
        self.assertEqual((v0[40], v1[40], v2[0]), (mm(6 / 15),) * 3)
        self.assertEqual((v1[37], v1[38], v0[36], v2[4]), (0, mm(2 / 15), mm(14 / 15), mm(14 / 15)))
        self.assertEqual((v0[30], v2[10]), (170, 170))
        # each edge read as a line of its own gave leg 0 its full 170 mm at the node: a step of 110 mm into the stem

    def test_a_dead_end_is_no_end_of_the_bed(self):
        v, = L.field([0], [1], [60.0], [[[20.0, 60.0, "ballast", ""]]], OFF)
        self.assertEqual((v[10], v[14], v[30]), (0, mm(8 / 15), 170))

    def test_a_node_where_no_edge_goes_on_with_it_ends_the_bed(self):
        # ballast to a node where only paved track goes on: the ramp lies inside the ballast, as a line's does
        v0, v1 = L.field([0, 1], [1, 2], [60.0, 60.0], [[[0.0, 60.0, "ballast", ""]], [[0.0, 60.0, "embedded", ""]]], OFF)
        self.assertEqual((v0[30], v0[27], v0[20], v0[0], v1), (0, mm(6 / 15), 170, 170, None))

    def test_a_paved_leg_at_a_switch_lies_in_the_through_tracks_bed(self):
        # a paved leg (2) leaves ballast track (0, 1) at node 1: the through track keeps its bed, and the node's lift
        # tapers along the leg over 15 m, so that the bed steps on none of the three
        styles = [[[0.0, 60.0, "ballast", ""]], [[0.0, 60.0, "ballast", ""]], [[0.0, 60.0, "embedded", ""]]]
        v0, v1, v2 = L.field([0, 1, 1], [1, 2, 3], [60.0, 60.0, 60.0], styles, OFF, passes=[0, 1, 1, 0, 0, 1, 2, 0])
        self.assertEqual((v0[30], v1[0], v2[0]), (170, 170, 170))
        self.assertEqual((v2[3], v2[7], v2[8], v0[20], v1[10]), (mm(9 / 15), mm(1 / 15), 0, 170, 170))

    def test_a_paved_legs_last_metre_of_bed_is_no_end_of_the_through_tracks(self):
        # the same leg (2), paved from 1.4 m past the node (#1545, Motol, line 9 s 3056): the through track keeps its bed
        through = [[0.0, 60.0, "ballast", ""]]
        paved = L.field([0, 1, 1], [1, 2, 3], [60.0] * 3, [through, through, [[0.0, 60.0, "embedded", ""]]], OFF, passes=[0, 1, 1, 0, 0, 1, 2, 0])
        leg = [[0.0, 1.4, "ballast", ""], [1.4, 60.0, "embedded", ""]]
        self.assertEqual(L.field([0, 1, 1], [1, 2, 3], [60.0] * 3, [through, through, leg], OFF, passes=[0, 1, 1, 0, 0, 1, 2, 0]), paved)
        # (the leg drawn towards the node)
        v = L.field([0, 1, 3], [1, 2, 1], [60.0] * 3, [through, through, [[0.0, 58.6, "embedded", ""], [58.6, 60.0, "ballast", ""]]], OFF,
                    passes=[0, 1, 1, 0, 0, 1, 2, 1])
        self.assertEqual((v[0], v[1], v[2][30], v[2][22]), (paved[0], paved[1], 170, 0))
        # a leg with 3 m of bed is a bed that ends there, and so is a stub where no other lifted track goes on
        v = L.field([0, 1, 1], [1, 2, 3], [60.0] * 3, [through, through, [[0.0, 3.0, "ballast", ""]]], OFF, passes=[0, 1, 1, 0, 0, 1, 2, 0])
        self.assertEqual((v[0][30], v[2][0]), (mm(3 / 15),) * 2)
        v = L.field([0, 1], [1, 2], [60.0] * 2, [through, [[0.0, 1.4, "ballast", ""]]], OFF, passes=[0, 1, 1, 0])
        self.assertEqual((v[0][30], v[1][0]), (mm(1.4 / 15),) * 2)

    def test_two_lifted_legs_into_a_paved_stem_end_at_the_switch(self):
        # legs 0 and 1 (ballast) run into the paved stem 2 at node 1: no tram passes from one leg onto the other, so the
        # lifted track does not go on there and the bed comes up to the rails inside each leg, as a line's does
        styles = [[[0.0, 60.0, "ballast", ""]], [[0.0, 60.0, "ballast", ""]], [[0.0, 60.0, "embedded", ""]]]
        v0, v1, v2 = L.field([0, 5, 1], [1, 1, 3], [60.0, 60.0, 60.0], styles, OFF, passes=[0, 1, 2, 0, 1, 1, 2, 0])
        self.assertEqual((v0[30], v1[30], v0[27], v1[20], v2), (0, 0, mm(6 / 15), 170, None))
        # with no passes given, any two edges at a node count as passed between
        v0, v1, v2 = L.field([0, 5, 1], [1, 1, 3], [60.0, 60.0, 60.0], styles, OFF)
        self.assertEqual((v0[30], v1[30], v2[0]), (170, 170, 170))

    def test_a_paved_crossover_between_two_ballast_tracks(self):
        # two ballast tracks (edges 0-1 through node 1, edges 2-3 through node 4) and 20 m of unstyled crossover (4)
        # from node 1 to node 4: it lies in the two tracks' beds, the lift tapering from both of its ends
        bal = [[0.0, 60.0, "ballast", ""]]
        v = L.field([0, 1, 3, 4, 1], [1, 2, 4, 5, 4], [60.0, 60.0, 60.0, 60.0, 20.0], [bal, bal, bal, bal, []], OFF,
                    passes=[0, 1, 1, 0, 2, 1, 3, 0, 0, 1, 4, 0, 4, 1, 3, 0])
        self.assertEqual(v[4], [170, mm(13 / 15), mm(11 / 15), mm(9 / 15), mm(7 / 15), mm(5 / 15),
                                mm(7 / 15), mm(9 / 15), mm(11 / 15), mm(13 / 15), 170, 170])
        self.assertEqual((v[0][30], v[1][0], v[2][30], v[3][0], v[0][25]), (170,) * 5)

    def test_a_short_bed_between_two_switches_blends_over_half_its_length(self):
        # 8 m of grass on a leg between two nodes where paved track goes on, 4 m of it on each of two edges
        v0, v1 = L.field([0, 1, 5, 2], [1, 2, 0, 6], [4.0, 4.0, 50.0, 50.0],
                         [[[0.0, 4.0, "grass", ""]], [[0.0, 4.0, "grass", ""]], [], []], OFF)[:2]
        self.assertEqual((v0, v1), ([0, mm(0.5, 0.04), 40, 40], [40, mm(0.5, 0.04), 0, 0]))

    def test_the_edges_a_part_of_the_field_reads(self):
        # a row of edges of 20 m: within 30 m of edge 3 lie its neighbours and theirs
        a, b = list(range(8)), list(range(1, 9))
        self.assertEqual(L.around(a, b, [20.0] * 8, [3]), [1, 2, 3, 4, 5])


if __name__ == "__main__":
    unittest.main()
