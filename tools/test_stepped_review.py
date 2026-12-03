# SPDX-License-Identifier: AGPL-3.0-or-later
"""Tests of tools/lint.js steppedCurves' rule in Python (tools/stepped_review.py stepped_places, #368, #672) on synthetic tracks:
python -P -E tools/test_stepped_review.py"""
import math
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import stepped_review as sr  # noqa: E402


def arc(r, a0, a1, step=1.0):
    n = max(2, int(abs(a1 - a0) * r / step))
    return [(r * math.sin(a0 + (a1 - a0) * k / n), r - r * math.cos(a0 + (a1 - a0) * k / n)) for k in range(n + 1)]


def kinked(r=500.0, corner=5.0, at=100.0, length=200.0):
    """A 500 m curve with an extra 5 degree corner at s=100: straight pieces turned at one point."""
    theta = math.radians(corner)
    pts, x, y, h = [(0.0, 0.0)], 0.0, 0.0, 0.0
    for k in range(1, int(length) + 1):
        h += 1 / r + (theta if k == int(at) else 0.0)
        x, y = x + math.cos(h), y + math.sin(h)
        pts.append((x, y))
    return pts


class Places(unittest.TestCase):
    # (lint.js steppedCurves' rule, which tools/di_network.py states the stepped-curve answers by, #672; against lint.js
    # itself in tools/test_stepped_review_page.py)
    def test_a_smooth_curve_has_no_step(self):
        self.assertEqual(sr.stepped_places(arc(127.0, 0, 1.2)), [])

    def test_a_straight_line_has_no_step(self):
        self.assertEqual(sr.stepped_places([(float(i), 0.0) for i in range(200)]), [])

    def test_a_corner_in_a_curve_is_flagged_there(self):
        got = sr.stepped_places(kinked())
        self.assertTrue(got)
        self.assertTrue(all(abs(q['s'] - 100) <= 4 for q in got), got)
        self.assertTrue(all(q['r5'] * sr.STEP_RATIO < q['r25'] < sr.STEP_CURVE for q in got))


if __name__ == '__main__':
    unittest.main()
