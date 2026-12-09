# SPDX-License-Identifier: AGPL-3.0-or-later
"""The tree register's frame against the tree rows (tools/tree_fit.py, #1155): python -P -E tools/test_tree_fit.py.
Made-up streets: rows sampled every 9 m in three directions, a tree every 13 m on them with a metre of scatter, and
trees in a park by no row. On their rows the check passes; moved by the service's (-6.3, -7.5) m it stops the build and
names the shift back; too few trees by a row give no verdict."""
import math
import os
import sys
import unittest

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tree_fit as tf  # noqa: E402


def street(x0, y0, heading, length):
    """(the row's samples every 9 m, a tree every 13 m on it)"""
    h = math.radians(heading)
    along = lambda s: (x0 + s * math.sin(h), y0 + s * math.cos(h))  # noqa: E731
    return [along(s) for s in np.arange(0, length, 9.0)], [along(s) for s in np.arange(4, length, 13.0)]


def city(seed=1):
    rng = np.random.default_rng(seed)
    rows, trees = [], []
    for i in range(12):
        for heading, (x0, y0) in ((0, (i * 60, 0)), (90, (0, 1000 + i * 60)), (40, (2000 + i * 50, 0))):
            r, t = street(x0, y0, heading, 400)
            rows += r
            trees += t
    trees = np.array(trees) + rng.normal(0, 1.0, (len(trees), 2))
    park = rng.uniform((5000, 5000), (5600, 5600), (800, 2))   # (no row near: they say nothing)
    return np.vstack([trees, park]), np.array(rows)


class Fit(unittest.TestCase):
    def test_trees_on_their_rows_pass(self):
        trees, rows = city()
        fit = tf.row_fit(trees, rows)
        self.assertEqual(fit["near"], len(trees) - 800)
        self.assertGreater(fit["onRow"], 0.8)
        self.assertLess(fit["median"], 3.5)
        self.assertLessEqual(math.hypot(*fit["shift"]), 2)
        self.assertIsNone(tf.verdict(fit))
        said = []
        self.assertEqual(tf.check(trees, rows, said.append), fit)
        self.assertIn("% on it", said[0])

    def test_trees_in_the_services_other_frame_stop_the_build(self):
        trees, rows = city()
        moved = trees + (-6.3, -7.5)
        fit = tf.row_fit(moved, rows)
        self.assertLess(fit["onRow"], 0.4)
        self.assertEqual(fit["shift"], (6, 8))                     # (the way back, to the tried step)
        self.assertLess(fit["medianAt"], fit["median"] - tf.BETTER)
        with self.assertRaises(SystemExit) as e:
            tf.check(moved, rows, lambda *a: None)
        self.assertIn("(+6, +8) m", str(e.exception))
        self.assertIn("frame changed", str(e.exception))

    def test_too_few_trees_by_a_row_give_no_verdict(self):
        trees, rows = city()
        few = (trees + (-6.3, -7.5))[:60]
        self.assertLess(tf.row_fit(few, rows)["near"], tf.LEAST)
        self.assertIsNone(tf.verdict(tf.row_fit(few, rows)))
        self.assertIsNone(tf.row_fit([], rows))
        self.assertIsNone(tf.row_fit(trees, []))
        self.assertEqual(tf.row_fit(trees[-800:], rows)["near"], 0)   # (the park's alone)

    def test_a_small_offset_is_no_frame_error(self):
        # (a row drawn 2 m beside its trees, as some are, #649)
        trees, rows = city()
        self.assertIsNone(tf.verdict(tf.row_fit(trees + (2.0, 1.0), rows)))


if __name__ == "__main__":
    unittest.main()
