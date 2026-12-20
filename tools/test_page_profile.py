# SPDX-License-Identifier: AGPL-3.0-or-later
"""Test the profiling probe without needing Chromium."""
from collections import Counter
import os
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from page_profile import measure  # noqa: E402


class Probe(unittest.TestCase):
    def test_separate_stepping_scripts_from_other_evaluations(self):
        class Page:
            def evaluate(self, expression):
                return expression

        totals, sites = Counter(), Counter()
        with patch("page_profile.time.monotonic", side_effect=[1, 2, 4, 6]), \
                measure(Page, "evaluate", "evaluate", totals, sites):
            page = Page()
            page.evaluate("() => window.ride.step(0.05)")
            page.evaluate(expression="() => window.ride.game.score")
        self.assertEqual(totals, {"drive": 1, "evaluate": 2})

    def test_call_and_error_propagate_and_patch_is_scoped(self):
        class Page:
            def evaluate(self, n):
                return 1 / n

        totals, sites = Counter(), Counter()
        original = Page.evaluate
        with patch("page_profile.time.monotonic", side_effect=[1, 2, 4, 6]), \
                measure(Page, "evaluate", "evaluate", totals, sites):
            self.assertEqual(Page().evaluate(n=2), 0.5)
            with self.assertRaises(ZeroDivisionError):
                Page().evaluate(0)
        self.assertIs(Page.evaluate, original)
        self.assertEqual(totals, {"evaluate": 3})
        self.assertEqual(sorted(sites.values()), [1, 2])


if __name__ == "__main__":
    unittest.main()
