# SPDX-License-Identifier: AGPL-3.0-or-later
"""Whether the city's track can be seen (tools/track_cover.py, #1407): python -P -E tools/test_track_cover.py.
No data needed."""
import os
import sys
import unittest

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tile_tracks as tt  # noqa: E402
import track_cover as tc  # noqa: E402


def graph(edges):
    """A graph of the edges' points (m), as data/city.graph.json holds them (mm, each point a step from the last)."""
    g = {"build": "cafe", "edges": {"a": [], "b": [], "xy": []}}
    for k, pts in enumerate(edges):
        flat, last = [], (0, 0)
        for x, y in pts:
            flat += [round(x * 1000) - last[0], round(y * 1000) - last[1]]
            last = (round(x * 1000), round(y * 1000))
        g["edges"]["a"].append(2 * k)
        g["edges"]["b"].append(2 * k + 1)
        g["edges"]["xy"].append(flat)
    return g


class Ground:
    """Ground triangles by rule: `rules` [(test(x, y), z(x, y), kind, area)], every rule whose test holds is a triangle
    there (a deck over the track, a road over a rail, the bed under both)."""
    def __init__(self, rules):
        self.rules = rules

    def levels(self, xs, ys):
        P, Z, K, C = [], [], [], []
        for i, (x, y) in enumerate(zip(np.asarray(xs).tolist(), np.asarray(ys).tolist())):
            for test, z, kind, area in self.rules:
                if test(x, y):
                    P.append(i)
                    Z.append(z(x, y))
                    K.append(kind)
                    C.append(area)
        return np.array(P, np.int64), np.array(Z, float), np.array(K, str), np.array(C, str)


TOR = 200.0
FILES = {"heights": {"step": 2.0, "z": [[round(TOR * 1000)] * 51]},
         "styles": {"styles": [[[0.0, 60.0, "embedded", "scheme"], [60.0, 100.0, "ballast", "lidar"]]]},
         "crosslevel": {"step": 2.0, "unit": 1e-5, "crossLevel": [None]},
         "cant": {"step": 2.0, "unit": 1e-5, "cant": [None]}}


def piece(xs, zs, tilt=0.0, m0=0.0):
    """One drawn piece of edge 0 along y = 0, as tools/tile_tracks.py writes it."""
    return (0, m0, np.array(xs, float), np.zeros(len(xs)), np.array(zs, float), np.full(len(xs), tilt))


def run(rules, pieces=None, edges=((0, 0), (100, 0)), heights=None, cant=None):
    return tc.measure(graph([list(edges)]), heights or FILES["heights"], FILES["styles"], FILES["crosslevel"],
                      cant or FILES["cant"], Ground(rules), pieces or [piece([0, 100], [TOR, TOR])])


BED = (lambda x, y: abs(y) <= 1.7, lambda x, y: TOR - 0.006, "bed", "road")
ROAD = (lambda x, y: True, lambda x, y: TOR - 0.05, "survey", "road")


class Samples(unittest.TestCase):
    def test_points_every_two_metres_with_the_left_normal(self):
        s, x, y, nx, ny = tc.samples([(0, 0), (10, 0), (10, 10)])
        self.assertEqual(s.tolist(), [0.5, 2.5, 4.5, 6.5, 8.5, 10.5, 12.5, 14.5, 16.5, 18.5])
        self.assertEqual((x[0], y[0], nx[0], ny[0]), (0.5, 0.0, -0.0, 1.0))      # along +x: left is +y
        self.assertEqual((x[-1], y[-1], nx[-1], ny[-1]), (10.0, 8.5, -1.0, 0.0))  # along +y: left is -x

    def test_a_repeated_point_is_no_segment(self):
        s, *_ = tc.samples([(0, 0), (0, 0), (4, 0)])
        self.assertEqual(s.tolist(), [0.5, 2.5])

    def test_the_highest_triangle_within_reach_wins_and_a_deck_over_it_does_not(self):
        levels = (np.array([0, 0, 0, 1]), np.array([199.9, 200.02, 205.0, 150.0]), np.array(["bed", "survey", "survey", "terrain"]),
                  np.array(["road", "sidewalk", "deck", ""]))
        z, kind, area = tc.highest(levels, 3, np.array([200.0, 200.0, 200.0]))
        self.assertEqual((z[0], kind[0], area[0]), (200.02, "survey", "sidewalk"))
        self.assertEqual((z[1], kind[1]), (-np.inf, ""))       # 50 m under: another level
        self.assertEqual(kind[2], "")                          # nothing there

    def test_the_style_by_its_sections(self):
        self.assertEqual(tc.style_at([[0, 10, "embedded", "x"], [10, 20, "grass", "y"]], np.array([5.0, 15.0, 25.0])).tolist(),
                         ["embedded", "grass", "-"])


class Measure(unittest.TestCase):
    def test_rails_over_their_bed_are_not_buried_and_the_bed_is_counted_by_style_and_area(self):
        r = run([BED, ROAD])
        self.assertEqual(r["buried"], [])
        self.assertEqual(r["samples"], 200)    # (every metre, both rails)
        self.assertEqual(r["bed"], {("embedded", "road"): 60.0, ("ballast", "road"): 40.0})

    def test_a_road_over_the_left_rail_buries_it_there_alone(self):
        over = (lambda x, y: 20 <= x <= 24 and 0.5 <= y <= 1.0, lambda x, y: TOR + 0.04, "survey", "road")
        r = run([BED, ROAD, over])
        self.assertEqual([(b["s"], b["rail"], b["over"], b["kind"], b["style"], b["cause"]) for b in r["buried"]],
                         [(m, "left", 0.028, "survey", "embedded", "ground") for m in (20.5, 21.5, 22.5, 23.5)])
        self.assertEqual(tc.places(r["buried"]), [(0, 20.5, 23.5, 4, 0.028, 20.5, 0.7)])

    def test_a_bridge_over_the_track_buries_nothing_and_a_track_on_a_deck_has_no_bed(self):
        bridge = (lambda x, y: 40 <= x <= 50, lambda x, y: TOR + 6, "survey", "road")
        hole = (lambda x, y: not 70 <= x <= 80, lambda x, y: TOR - 0.006, "bed", "tram")
        r = run([bridge, hole])
        self.assertEqual(r["buried"], [])
        self.assertEqual(r["bed"][("ballast", "none")], 10.0)

    def test_the_lean_lowers_one_rail_under_a_flat_road(self):
        # (a cant of 0.1 m: the left rail 0.048 m lower, the right one higher; a road level with the top of rail)
        cant = {"step": 2.0, "unit": 1e-5, "cant": [[10000] * 51]}
        flat = (lambda x, y: True, lambda x, y: TOR, "survey", "road")
        r = run([flat], [piece([0, 10], [TOR, TOR], -0.048)], [(0, 0), (10, 0)], cant=cant)
        self.assertEqual({b["rail"] for b in r["buried"]}, {"left"})
        self.assertAlmostEqual(r["buried"][0]["over"], 0.048 - 0.012, places=3)

    def test_rails_drawn_straight_over_a_crest_lie_under_their_bed_and_the_layers_points_keep_them_on_it(self):
        # (#1407, Plzeňská by Bertramka: the graph's points 26 m apart where the profile bends; the bed on the profile)
        z = [TOR - 0.0001 * (2 * k - 50) ** 2 for k in range(51)]
        heights = {"step": 2.0, "z": [[round(v * 1000) for v in z]]}
        bed = (lambda x, y: True, lambda x, y: float(np.interp(x, np.arange(51) * 2.0, z)) - 0.006, "bed", "road")
        r = run([bed], [piece([0, 100], [z[0], z[-1]])], heights=heights)
        self.assertGreater(len(r["buried"]), 100)
        self.assertEqual({b["cause"] for b in r["buried"]}, {"chord"})
        P = tt.edge_points([(0, 0), (100, 0)], z, 2.0, [], None)
        r = run([bed], [piece([p[0] for p in P], [p[2] for p in P])], heights=heights)
        self.assertEqual(r["buried"], [])

    def test_a_buried_rail_by_another_track_is_a_junctions(self):
        over = (lambda x, y: 20 <= x <= 21 and 0.5 <= y <= 1.0, lambda x, y: TOR + 0.04, "bed", "road")
        r = run([over], edges=((0, 0), (100, 0)))
        self.assertEqual([b["junction"] for b in r["buried"]], [False])
        g = graph([[(0, 0), (100, 0)], [(0, 2), (100, 2)]])
        two = tc.measure(g, {"step": 2.0, "z": FILES["heights"]["z"] * 2}, {"styles": FILES["styles"]["styles"] * 2},
                         {**FILES["crosslevel"], "crossLevel": [None, None]}, {**FILES["cant"], "cant": [None, None]},
                         Ground([over]), [piece([0, 100], [TOR, TOR])])
        self.assertEqual([b["junction"] for b in two["buried"]], [True])


class Table(unittest.TestCase):
    def test_style_rows_and_area_columns_in_km(self):
        t = tc.table({("embedded", "road"): 3000.0, ("embedded", ""): 1000.0, ("grass", "tram"): 1500.0, ("-", "none"): 200.0})
        self.assertEqual(t.splitlines()[0], "| style | road | tram | off the survey | other | total |")
        self.assertIn("| embedded | 3.0 |  | 1.0 |  | 4.0 |", t)
        self.assertIn("| no style |  |  |  | 0.2 | 0.2 |", t)


if __name__ == "__main__":
    unittest.main()
