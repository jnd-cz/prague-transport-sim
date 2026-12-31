# SPDX-License-Identifier: AGPL-3.0-or-later
"""tools/ipr_track_scheme.py: IPR's network scheme read onto the track graph (#1095). Synthetic strokes and tracks only.

    python -P -E tools/test_ipr_track_scheme.py
"""
import os
import sys
import unittest

import numpy as np
from scipy.spatial import cKDTree

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ipr_track_scheme as S  # noqa: E402


def line(x0, y0, x1, y1, n=200):
    t = np.linspace(0, 1, n)[:, None]
    return np.hstack([x0 + (x1 - x0) * t, y0 + (y1 - y0) * t])


def ring(cx, cy, r, n=600):
    """(a straight line cannot show a slide along itself: the network's curves do, as a ring does here)"""
    a = np.linspace(0, 2 * np.pi, n, endpoint=False)
    return np.column_stack([cx + r * np.cos(a), cy + r * np.sin(a)])


class Strokes(unittest.TestCase):
    def test_classes_by_colour_and_width(self):
        doc = {"paths": [
            {"c": "#000000", "w": 0, "p": [[[0, 0], [1, 0]]]},        # a rail (hairline)
            {"c": "#0000ff", "w": 0.728, "p": [[[0, 1], [1, 1]]]},    # asphalt (p. 19's thick width)
            {"c": "#0000ff", "w": 0.346, "p": [[[0, 2], [1, 2]]]},    # asphalt with 49E1 (p. 18's thin width)
            {"c": "#000000", "w": 0.807, "p": [[[0, 3], [1, 3]]]},    # open track
            {"c": "#989898", "w": 0, "p": [[[0, 4], [1, 4]]]},        # a label's outline: not the legend's
            {"c": "#000000", "w": 0.312, "p": [[[0, 5], [1, 5]]]},    # open track on 49E1 (a thin black, #1100)
            {"c": "#000000", "w": 0.5, "p": [[[0, 6], [1, 6]]]},      # another width: no class
        ]}
        P, L = S.strokes(doc, dense=0.5)
        self.assertEqual(sorted(set(L)), ["asphalt", "asphalt_49e1", "open", "open_49e1", "rail"])
        self.assertEqual(len(P), 10)
        self.assertTrue(np.all(P[L == "asphalt"][:, 1] == 1))


    def test_only_what_is_on_the_page(self):
        # (each page's drawing holds the whole spread: the part off the page is the other page's, kept there)
        doc = {"size": [10, 10], "paths": [{"c": "#0000ff", "w": 0.728, "p": [[[-5, 5], [15, 5]]]}]}
        P, L = S.strokes(doc, dense=0.5)
        self.assertTrue(np.all((P[:, 0] >= 0) & (P[:, 0] <= 10)))
        self.assertEqual(len(P), 21)


class Fit(unittest.TestCase):
    def test_a_page_found_from_rough_termini_then_its_rails(self):
        true = np.array([[21.4, 0, -3000.0], [0, 21.4, -5000.0]])
        G = np.vstack([ring(0, 0, 1500, 1200), ring(1800, 1200, 600), line(-2000, -2000, 2000, -1000, 800)])
        inv = lambda X: (X - true[:, 2]) / 21.4  # noqa: E731
        rails = inv(G) + np.random.default_rng(1).normal(0, 0.05, G.shape)
        ctrl = [(inv(np.array(p)) + 2.0, np.array(p)) for p in ([-2000, -2000], [2000, -1000], [1800, 1800])]  # 2 pt off
        A = S.fit_page(ctrl, rails, cKDTree(G), G)
        self.assertAlmostEqual(A[0, 0], 21.4, delta=0.1)
        self.assertLess(np.abs(A[:, 2] - true[:, 2]).max(), 15)

    def test_a_local_displacement_is_taken_out(self):
        G = ring(1500, 0, 400)
        X = np.vstack([ring(1500, 0, 375), ring(1500, 0, 425)]) + [40.0, -30.0]   # colours either side, displaced
        f = S.shift_field(X, cKDTree(G), G, 900, (150, 100, 70))
        sh = f(np.array([1500.0]), np.array([0.0]))[0]
        self.assertLess(np.abs(sh - [-40.0, 30.0]).max(), 6)


class Classify(unittest.TestCase):
    def test_each_track_takes_the_colour_on_its_own_side(self):
        x = np.arange(2.5, 500, 5.0)
        G = np.vstack([np.column_stack([x, np.full_like(x, 1.75)]), np.column_stack([x, np.full_like(x, -1.75)])])
        Tn = np.tile([1.0, 0.0], (len(G), 1))
        gi = np.array([0] * len(x) + [1] * len(x))
        X = np.vstack([np.column_stack([x, np.full_like(x, 26.0)]), np.column_stack([x, np.full_like(x, -26.0)])])
        L = np.array(["panels_bkv"] * len(x) + ["asphalt"] * len(x))
        c = S.classify(G, Tn, gi, X, L)
        self.assertTrue(np.all(c[gi == 0] == "panels_bkv"))
        self.assertTrue(np.all(c[gi == 1] == "asphalt"))

    def test_a_single_track_takes_either_side_and_none_far_away(self):
        x = np.arange(2.5, 100, 5.0)
        G = np.column_stack([x, np.zeros_like(x)])
        c = S.classify(G, np.tile([1.0, 0.0], (len(G), 1)), np.zeros(len(x), int),
                       np.column_stack([x[:10], np.full(10, -20.0)]), np.array(["grass"] * 10))
        self.assertTrue(np.all(c[:8] == "grass"))
        self.assertEqual(c[-1], "none")

    def test_of_two_colours_ending_at_one_point_the_first_drawn_is_taken(self):
        """The index hands equal points over in an order of its own, another one on another machine (#1618)."""
        x = np.arange(2.5, 500, 5.0)
        G, spot = np.column_stack([x, np.zeros_like(x)]), np.column_stack([x, np.full_like(x, -20.0)])
        c = S.classify(G, np.tile([1.0, 0.0], (len(G), 1)), np.zeros(len(x), int), np.vstack([spot, spot]),
                       np.array(["grass"] * len(x) + ["setts"] * len(x)))
        self.assertEqual(set(c), {"grass"})

    def test_runs_join_the_samples(self):
        r = S.runs_of(np.array([0, 0, 0, 1]), np.array([2.5, 7.5, 12.5, 2.5]), np.array(["grass", "grass", "setts", "open"]))
        self.assertEqual(r, {0: [[0.0, 10.0, "grass"], [10.0, 15.0, "setts"]], 1: [[0.0, 5.0, "open"]]})


class OverLidar(unittest.TestCase):
    def test_the_rails_over_the_ground_by_class_where_a_survey_gave_the_height(self):
        # one edge 100 m east, rails at 200.00 m; the ground 0.18 m under them east of x = 50, level with them west;
        # the last 20 m take their height from the lidar itself, and say nothing
        graph = {"edges": {"a": [0], "xy": [[0, 0, 100000, 0]]}}
        heights = {"step": 2.0, "z": [[200000] * 51], "src": [[[0.0, 80.0, "di"], [80.0, 100.0, "lidar"]]]}
        runs = {0: [[0.0, 50.0, "asphalt"], [50.0, 100.0, "open_49e1"]]}
        d = S.over_lidar(graph, runs, heights, lambda x, y: np.where(x > 50, 199.82, 200.0))
        self.assertEqual(sorted(d), ["asphalt", "open"])
        self.assertEqual((len(d["asphalt"]), len(d["open"])), (10, 6))
        self.assertAlmostEqual(max(map(abs, d["asphalt"])), 0.0, places=6)
        self.assertAlmostEqual(min(d["open"]), 0.18, places=6)

    def test_a_deck_the_lidar_lacks_is_left_out(self):
        graph = {"edges": {"a": [0], "xy": [[0, 0, 100000, 0]]}}
        heights = {"step": 2.0, "z": [[200000] * 51], "src": [[[0.0, 100.0, "dtmp"]]]}
        d = S.over_lidar(graph, {0: [[0.0, 100.0, "setts"]]}, heights, lambda x, y: np.where(x > 50, 188.0, 200.0))
        self.assertEqual(len(d["setts"]), 10)


if __name__ == "__main__":
    unittest.main()
