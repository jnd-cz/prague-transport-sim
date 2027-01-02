# SPDX-License-Identifier: AGPL-3.0-or-later
"""tools/ties.py: of candidates as near, the first by where they lie, whatever else the tree holds (#812).
    python -P -E tools/test_ties.py"""
import contextlib
import os
import sys
import unittest
from unittest.mock import patch

import numpy as np
import shapely

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ties  # noqa: E402

# (two wall edges sharing the vertex (0, 0), a corner on it: 0 m from both)
EDGES = np.array([[[-3.0, -1.0], [0.0, 0.0]], [[0.0, 0.0], [-2.0, 3.0]]])


def clutter(n, seed):
    """n short edges within 30 m of the corner, none within 4 m: what else a larger box puts in the tree."""
    p = np.random.default_rng(seed).uniform(-30, 30, (3 * n + 10, 2))
    p = p[np.hypot(*p.T) > 4][:n]
    return np.stack([p, p + 0.5], 1)


@contextlib.contextmanager
def other_order():
    """shapely's trees as another compiler's sort could leave them (#1618): every answer the other way round, and of
    several equally near the last."""
    query, near = shapely.STRtree.query, shapely.STRtree.query_nearest

    def backwards(self, *args, **kwargs):
        return query(self, *args, **kwargs)[..., ::-1]

    def last(self, geometry, max_distance=None, return_distance=False, exclusive=False, all_matches=True):
        hits, d = near(self, geometry, max_distance=max_distance, return_distance=True, exclusive=exclusive)
        hits, d = hits[..., ::-1], d[::-1]
        if not all_matches:
            k = slice(0, 1) if hits.ndim == 1 else np.sort(np.unique(hits[0], return_index=True)[1])
            hits, d = hits[..., k], d[k]
        return (hits, d) if return_distance else hits
    with patch.object(shapely.STRtree, "query", backwards), patch.object(shapely.STRtree, "query_nearest", last):
        yield


class Tree(unittest.TestCase):
    """ties.STRtree (#1618): the same answers in the same order whatever order shapely's tree gives them in."""

    P = np.random.default_rng(1).integers(0, 6, (300, 2)).astype(float)    # (about 8 points at each place)
    Q = shapely.points(np.random.default_rng(2).uniform(0, 5, (40, 2)))

    def answers(self, make):
        t = make(shapely.points(self.P))
        return [np.asarray(v).tolist() for v in (
            t.query(self.Q, predicate="dwithin", distance=1.5), t.query(self.Q[0], predicate="dwithin", distance=1.5),
            t.query(self.Q[1].buffer(1)), t.query_nearest(self.Q), t.query_nearest(self.Q, all_matches=False),
            t.query_nearest(self.Q[3], all_matches=False), *t.query_nearest(self.Q, return_distance=True, max_distance=0.4),
            t.nearest(self.Q), t.nearest(self.Q[5]), t.query(shapely.Point(99, 99)), t.query_nearest(self.Q, max_distance=1e-9),
            t.query_nearest(self.Q[:3], max_distance=1e-9, all_matches=False))]

    def test_another_order_of_the_tree_gives_the_same_answers(self):
        own, plain = self.answers(ties.STRtree), self.answers(shapely.STRtree)
        with other_order():
            self.assertEqual(self.answers(ties.STRtree), own)
            self.assertNotEqual(self.answers(shapely.STRtree)[0], plain[0])

    def test_the_hits_are_shapelys_in_the_order_given_and_the_nearest_the_first_given(self):
        t, s = ties.STRtree(shapely.points(self.P)), shapely.STRtree(shapely.points(self.P))
        i, k = t.query(self.Q, predicate="dwithin", distance=1.5)
        self.assertEqual(list(zip(i.tolist(), k.tolist())), sorted(zip(*s.query(self.Q, predicate="dwithin", distance=1.5).tolist())))
        d = np.array([shapely.distance(q, shapely.points(self.P)) for q in self.Q])
        self.assertEqual(t.nearest(self.Q).tolist(), d.argmin(1).tolist())
        self.assertEqual(t.query_nearest(self.Q, all_matches=False).tolist(), [list(range(40)), d.argmin(1).tolist()])
        self.assertIsNone(ties.STRtree([]).nearest(shapely.Point(0, 0)))


class Sent(unittest.TestCase):
    def test_a_tree_sent_to_a_worker_keeps_its_order(self):
        import pickle
        tree = pickle.loads(pickle.dumps(ties.STRtree(shapely.points([[0, 0], [1, 1]]))))
        self.assertIs(type(tree), ties.STRtree)
        self.assertEqual(len(tree.query(shapely.box(-1, -1, 2, 2))), 2)


class Ties(unittest.TestCase):
    def test_a_fourth_power_is_two_products(self):
        for x in np.random.default_rng(2).uniform(0.1, 60, 500).tolist():
            self.assertEqual(ties.fourth(x), (x * x) * (x * x))
            self.assertAlmostEqual(ties.fourth(x) / x ** 4, 1, places=14)

    def test_a_length_of_two_numbers_is_the_length_of_two_arrays(self):
        x, y = np.random.default_rng(1).uniform(-500, 500, (2, 2000))
        self.assertEqual([ties.length(a, b) for a, b in zip(x.tolist(), y.tolist())], ties.hypot(x, y).tolist())

    def test_a_tie_goes_the_same_way_whatever_else_the_tree_holds(self):
        old, new = set(), set()
        for n in (0, 9, 30, 90):  # (9: query_nearest(all_matches=False) takes the other edge, shapely 2.2 / GEOS 3.14)
            segs = np.concatenate([EDGES, clutter(n, n + 1000)])
            tree = shapely.STRtree(shapely.linestrings(segs))
            P = shapely.points([[0.0, 0.0]])
            old.add(tuple(segs[tree.query_nearest(P, all_matches=False)[1][0]].ravel()))
            pi, ti = ties.nearest(tree, ties.segments(segs[:, 0], segs[:, 1]), P)
            new.add(tuple(segs[ti[0]].ravel()))
            # (and a stable sort by distance leaves the hits in the tree's order: the rank is the key that settles it)
            q, si = tree.query(P, predicate="dwithin", distance=0.5)
            d = shapely.distance(shapely.linestrings(segs[si]), P)
            k = ties.firsts(q, ties.segments(segs[:, 0], segs[:, 1])[si], d)
            self.assertEqual(tuple(segs[si[k[0]]].ravel()), tuple(EDGES[0].ravel()))
        self.assertGreater(len(old), 1, "the tree's order no longer moves the old pick: the case needs another layout")
        self.assertEqual(new, {tuple(EDGES[0].ravel())})  # (the first by its ends' coordinates: x -3 before 0)

    def test_a_segment_laid_the_other_way_is_told_apart(self):
        a = np.array([[0.0, 0.0], [5.0, 0.0]])
        b = np.array([[5.0, 0.0], [0.0, 0.0]])
        self.assertEqual(sorted(ties.segments(a, b).tolist()), [0, 1])
        g = shapely.linestrings(np.stack([a, b], 1))
        self.assertEqual(sorted(ties.by_place(g).tolist()), [0, 1])

    def test_keys_tell_apart_segments_over_one_another(self):
        a = np.zeros((2, 2))
        b = np.ones((2, 2))
        self.assertEqual(ties.segments(a, b, np.array([231.47, 231.31])).tolist(), [1, 0])

    def test_firsts_per_point(self):
        pi = np.array([2, 0, 2, 0, 1])
        key = np.array([5, 9, 1, 3, 7])
        k = ties.firsts(pi, key)
        self.assertEqual(pi[k].tolist(), [0, 1, 2])
        self.assertEqual(key[k].tolist(), [3, 7, 1])
        self.assertEqual(len(ties.firsts(np.zeros(0, int), np.zeros(0))), 0)

    def test_nearest_keeps_max_distance_and_the_distances(self):
        segs = np.array([[[0.0, 0.0], [1.0, 0.0]], [[0.0, 5.0], [1.0, 5.0]]])
        tree = shapely.STRtree(shapely.linestrings(segs))
        (pi, ti), d = ties.nearest(tree, ties.segments(segs[:, 0], segs[:, 1]), shapely.points([[0.5, 1.0], [0.5, 20.0]]),
                                   max_distance=2.0, return_distance=True)
        self.assertEqual(pi.tolist(), [0])
        self.assertEqual(ti.tolist(), [0])
        self.assertAlmostEqual(float(d[0]), 1.0)

    def test_across_picks_the_edge_the_triangle_lies_along(self):
        # (two edges meeting at (0, 0); a corner 0.7 m past the vertex, its triangle's centre nearly on the first edge's
        # line run on: both edges are as near the corner, the first edge's line runs 0.05 m from the centre, as at the
        # sidewalk under Letná's wall, line 17 (-176.28, 582.61), #812)
        a = np.array([[-0.49, 0.27], [0.0, 0.0]])
        b = np.array([[0.0, 0.0], [0.04, 0.12]])
        c = np.array([0.602, -0.389])
        d = ties.across(np.full(2, c[0]), np.full(2, c[1]), a, b)
        self.assertLess(d[0], 0.06)
        self.assertGreater(d[1], 0.6)
        self.assertEqual(int(np.argmin(d)), 0)
        # (a zero-length segment: the distance to its point)
        z = ties.across(np.array([3.0]), np.array([4.0]), np.zeros((1, 2)), np.zeros((1, 2)))
        self.assertAlmostEqual(float(z[0]), 5.0)

    def test_a_length_is_rounded_one_way(self):
        # (each of its steps is the nearest double by IEEE 754: the exact value of a product, a sum and a root, rounded)
        from fractions import Fraction
        rng = np.random.default_rng(1618)
        x, y = rng.uniform(-50, 50, 500), rng.uniform(-50, 50, 500)
        got = ties.hypot(x, y)
        for a, b, g in zip(x.tolist(), y.tolist(), got.tolist()):
            q = float(Fraction(float(Fraction(a) ** 2)) + Fraction(float(Fraction(b) ** 2)))
            lo, hi = np.nextafter(g, 0), np.nextafter(g, 1e9)
            err = lambda r, q=q: abs(Fraction(float(r)) ** 2 - Fraction(q))   # noqa: E731
            self.assertLessEqual(err(g), min(err(lo), err(hi)))
        self.assertTrue(np.allclose(got, np.hypot(x, y), rtol=1e-15, atol=0))
        self.assertEqual(float(ties.hypot(3.0, 4.0)), 5.0)

    def test_a_half_goes_one_way(self):
        for v, want in ((28.5, 28), (29.5, 30), (240.5, 240), (-0.5, 0), (12.4, 12), (12.6, 13)):   # (Python's half: to the even)
            for w in (v, np.nextafter(v, 1e9), np.nextafter(v, -1e9), v + 1e-10, v - 1e-10):
                self.assertEqual(ties.whole(w), want)

    def test_empty(self):
        self.assertEqual(len(ties.rank(np.zeros(0))), 0)
        self.assertEqual(len(ties.by_place([])), 0)


if __name__ == "__main__":
    unittest.main()
