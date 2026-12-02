# SPDX-License-Identifier: AGPL-3.0-or-later
"""tools/place_files.py: whose files a ground build reads, a line's or the city's (#715 step 4, stage C).

    python -P -E tools/test_place_files.py
"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ground_partition  # noqa: E402
import place_files as P  # noqa: E402
import wall_lines  # noqa: E402


class Files(unittest.TestCase):
    def test_a_lines_file_and_the_citys(self):
        self.assertEqual(P.data("r", 17, "zps.json"), os.path.join("r", "data", "line17.zps.json"))
        self.assertEqual(P.data("r", "17", "dtm.json"), os.path.join("r", "data", "line17.dtm.json"))
        self.assertEqual(P.data("r", P.CITY, "zps.json"), os.path.join("r", "data", "city.zps.json"))

    def test_a_held_place_is_given_where_a_lines_file_is_read(self):
        L, D = {"path": [], "tracks": []}, {"areas": [{"r": [[0, 0, 1], [1, 0, 1], [1, 1, 1]], "c": "road"}]}
        P.HELD["a tile"] = (L, D)
        try:
            self.assertIs(ground_partition.load("a tile")[0], L)
            self.assertIs(ground_partition.load("a tile")[1], D)
            self.assertEqual(wall_lines._dtm("a tile", "no such checkout"), D["areas"])
        finally:
            del P.HELD["a tile"]
        self.assertEqual(wall_lines._dtm("a tile", "no such checkout"), [])   # (no file of that name)


if __name__ == "__main__":
    unittest.main()
