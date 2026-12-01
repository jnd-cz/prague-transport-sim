# SPDX-License-Identifier: AGPL-3.0-or-later
"""Where each line's trips start and end (tools/trip_ends.py, #715): python -I tools/test_trip_ends.py"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # (python -I leaves tools/ out)
import trip_ends as T  # noqa: E402


class Ends(unittest.TestCase):
    def test_a_trips_first_and_last_stop_and_its_depot_marker(self):
        # (a pull-in marked 8 on its stop times; rows in any order)
        rows = [("a", 3, "05:12:00", "Z", "8"), ("a", 1, "05:00:00", "X", "1"), ("a", 2, "05:06:00", "Y", ""),
                ("b", 1, "06:00:00", "Z", ""), ("b", 2, "06:10:00", "X", "")]
        got = T.trip_ends(rows)
        self.assertEqual(got["a"], ((1, "05:00:00", "X"), (3, "05:12:00", "Z"), "8"))
        self.assertEqual(got["b"][2], "-")

    def test_service_days(self):
        self.assertEqual(T.days_of({"monday": "1", "friday": "1", "sunday": "1"}), "M...F.S")


if __name__ == "__main__":
    unittest.main()
