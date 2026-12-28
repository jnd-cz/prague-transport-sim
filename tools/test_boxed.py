# SPDX-License-Identifier: AGPL-3.0-or-later
"""tools/boxed.py: a file's list of records read by box (#715).

    python -I tools/test_boxed.py
"""
import json
import os
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import boxed  # noqa: E402

AREAS = [{"r": [[0, 0, 1.5], [10, 0, 1.5], [10, 10, None]], "c": "road", "h": [[[1, 1, 0.1], [2, 1, 0.1], [2, 2, 0.1]]]},
         {"r": [[100, 100, 2.0], [110, 100, 2.0], [110, 110, 2.25]], "c": "green"},
         {"r": [[10, 10, 0.30000000000000004], [20, 10, 3.0], [20, 20, 3.0]], "c": "sidewalk"}]
# (a survey line: its kind, its level, a third field, then x, y, z a point)
LINES = [[0, 0, 7, 0.0, 0.0, 1.0, 5.0, 0.0, 1.0], [1, 0, 7, 50.0, 50.0, None, 60.0, 50.0, 2.0], [0, 1, 7, 500.0, 500.0, 1.0, None, 500.0, 1.0]]


class Boxed(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)
        self.path = os.path.join(self.dir.name, "city.dtm.json")
        with open(self.path, "w", encoding="utf-8") as f:
            json.dump({"graph": "g1", "areas": AREAS}, f)
        self.env = mock.patch.dict(os.environ, {"TRAMDATA_CACHE": os.path.join(self.dir.name, "cache")})
        self.env.start()
        self.addCleanup(self.env.stop)
        boxed._KEPT.clear()

    def test_the_records_that_reach_the_box_in_the_files_order_as_json_gave_them(self):
        head, recs = boxed.read(self.path, "areas", boxed.ring_box, (5, 5, 15, 15))
        self.assertEqual(head, {"graph": "g1"})
        self.assertEqual(recs, [(0, AREAS[0]), (2, AREAS[2])])
        self.assertEqual(recs[1][1]["r"][0][2], 0.30000000000000004)        # (a float as it was written)
        self.assertEqual(boxed.read(self.path, "areas", boxed.ring_box, (10, 10, 10, 10))[1], [(0, AREAS[0]), (2, AREAS[2])])  # (a touch reaches)
        self.assertEqual(boxed.read(self.path, "areas", boxed.ring_box, (30, 30, 40, 40))[1], [])
        self.assertEqual([i for i, _ in boxed.read(self.path, "areas", boxed.ring_box)[1]], [0, 1, 2])
        self.assertEqual(boxed.load(self.path, "areas", boxed.ring_box, (105, 105, 106, 106)), {"graph": "g1", "areas": [AREAS[1]]})

    def test_index_from_loaded_data_preserves_the_original_survey(self):
        data = {"areas": AREAS, "graph": "g1"}
        dst = os.path.join(self.dir.name, "private")
        boxed.cut(self.path, "areas", boxed.ring_box, dst, data=data)
        self.assertIs(data["areas"], AREAS)
        self.assertEqual(boxed.read(self.path, "areas", boxed.ring_box, (5, 5, 15, 15), dst),
                         ({"graph": "g1"}, [(0, AREAS[0]), (2, AREAS[2])]))

    def test_the_file_is_parsed_once_and_again_when_it_is_written_again(self):
        boxed.read(self.path, "areas", boxed.ring_box, (0, 0, 1, 1))
        boxed._KEPT.clear()                                 # (another process)
        with mock.patch.object(boxed, "cut", side_effect=AssertionError("cut again")):
            self.assertEqual(len(boxed.read(self.path, "areas", boxed.ring_box, (0, 0, 1, 1))[1]), 1)
        with open(self.path, "w", encoding="utf-8") as f:
            json.dump({"graph": "g2", "areas": AREAS[1:]}, f)
        os.utime(self.path, ns=(1, os.stat(self.path).st_mtime_ns + 1_000_000_000))
        head, recs = boxed.read(self.path, "areas", boxed.ring_box, (0, 0, 200, 200))
        self.assertEqual((head, [i for i, _ in recs]), ({"graph": "g2"}, [0, 1]))

    def test_a_cut_another_process_made_meanwhile_is_taken(self):
        dst = boxed.folder(self.path)
        boxed.cut(self.path, "areas", boxed.ring_box, dst)
        boxed.cut(self.path, "areas", boxed.ring_box, dst)   # (the rename finds the folder there)
        self.assertEqual(sorted(os.listdir(os.path.dirname(dst))), [os.path.basename(dst)])   # (no folder left half made)
        self.assertEqual(len(boxed.read(self.path, "areas", boxed.ring_box)[1]), 3)

    def test_a_line_with_a_point_of_no_place_reaches_every_box(self):
        p = os.path.join(self.dir.name, "city.zps.json")
        with open(p, "w", encoding="utf-8") as f:
            json.dump({"kinds": ["wall", "stairs"], "lines": LINES}, f)
        d = boxed.load(p, "lines", boxed.line_box, (0, 0, 10, 10))
        self.assertEqual((d["kinds"], d["lines"]), (["wall", "stairs"], [LINES[0], LINES[2]]))   # (a height of none: by its points)
        self.assertEqual(boxed.load(p, "lines", boxed.line_box, (55, 45, 56, 55))["lines"], [LINES[1], LINES[2]])

    def test_without_a_cache_the_file_is_read_whole(self):
        with mock.patch.dict(os.environ):
            os.environ.pop("TRAMDATA_CACHE")
            self.assertIsNone(boxed.read(self.path, "areas", boxed.ring_box, (0, 0, 1, 1)))
            self.assertEqual(boxed.load(self.path, "areas", boxed.ring_box, (0, 0, 1, 1)), {"graph": "g1", "areas": AREAS})


if __name__ == "__main__":
    unittest.main()
