# SPDX-License-Identifier: AGPL-3.0-or-later
"""tools/dtmp_lines.py: the boxes asked round the bridges, the snapshot's pages read and checked (#1018)."""
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import dtmp_lines as dl  # noqa: E402
from dtm_di import sha, write_json  # noqa: E402
from geo import Frame  # noqa: E402


def feature(oid, code, path, changed=1700000000000):
    return {"attributes": {"OBJECTID": oid, "CTMTP_KOD": code, "DAT_ZMENA": changed}, "geometry": {"paths": [path]}}


def snapshot(folder, pages, ids=None):
    """A snapshot folder as acquire() leaves it: places, ids, the pages, the provenance with their hashes."""
    raw = Path(folder)
    write_json(raw / "places.json", {"boxes": [[0, 0, 10, 10]]})
    write_json(raw / "ids.json", {"objectIds": sorted(f["attributes"]["OBJECTID"] for p in pages for f in p) if ids is None else ids})
    rows = []
    for k, p in enumerate(pages):
        name = f"page-{k:03}.json"
        write_json(raw / name, {"features": p})
        rows.append({"file": name, "sha256": sha(raw / name)})
    write_json(raw / "provenance.json", {"acquired": "2026-12-07T12:00:00+00:00", "pages": rows,
                                         "ids_sha256": sha(raw / "ids.json"), "places_sha256": sha(raw / "places.json")})
    return raw


class Boxes(unittest.TestCase):
    def test_one_box_per_piece_rounded_out(self):
        b = dl.boxes([[(0, 0), (100, 0)], [(103, 4), (140, 4)], [(1000, 1000), (1000, 1040)]], reach=30, grid=10)
        self.assertEqual(b, [(-30.0, -30.0, 170.0, 40.0), (970.0, 970.0, 1030.0, 1070.0)])

    def test_same_lines_same_boxes_in_any_order(self):
        ls = [[(0, 0), (50, 0)], [(500, 0), (500, 80)], [(20, 900), (25, 905)]]
        self.assertEqual(dl.boxes(ls), dl.boxes(ls[::-1]))

    def test_a_box_inside_another_is_left_out(self):
        # (an L's bounds hold the small piece in its corner)
        b = dl.boxes([[(0, 0), (400, 0), (400, 400)], [(100, 300), (110, 300)]], reach=30, grid=10)
        self.assertEqual(b, [(-30.0, -30.0, 430.0, 430.0)])

    def test_no_lines_no_boxes(self):
        self.assertEqual(dl.boxes([]), [])


class Read(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        F = Frame()
        (e, e2), (n, n2) = F.to_jtsk([100.0, 110.0], [200.0, 200.0])
        self.path = [[float(e), float(n), 190.5], [float(e2), float(n2), 190.7]]

    def test_lines_in_the_citys_frame_with_their_heights_and_kind(self):
        raw = snapshot(self.tmp.name, [[feature(1, 71800, self.path), feature(2, 61530, [p[:2] for p in self.path])]])
        ls = dl.parse(raw)
        self.assertEqual([(ln["id"], ln["kind"]) for ln in ls], [(1, "road"), (2, "railing")])
        self.assertAlmostEqual(ls[0]["coords"][0][0], 100.0, places=6)
        self.assertAlmostEqual(ls[0]["coords"][1][1], 200.0, places=6)
        self.assertEqual([p[2] for p in ls[0]["coords"]], [190.5, 190.7])
        self.assertEqual([p[2] for p in ls[1]["coords"]], [None, None])  # (a line without heights stays one)
        self.assertEqual(ls[0]["changed"], 1700000000000)
        rows = dl.report(ls)
        self.assertEqual(rows[(71800, "road")][0], 1)
        self.assertAlmostEqual(rows[(71800, "road")][1], 10.0, places=3)
        self.assertEqual(rows[(71800, "road")][3], 2)
        self.assertEqual(rows[(61530, "railing")][3], 0)

    def test_a_changed_page_stops_the_read(self):
        raw = snapshot(self.tmp.name, [[feature(1, 71800, self.path)]])
        page = json.loads((raw / "page-000.json").read_text(encoding="utf-8"))
        page["features"][0]["geometry"]["paths"][0][0][2] = 195.0
        write_json(raw / "page-000.json", page)
        with self.assertRaisesRegex(ValueError, "hash mismatch"):
            dl.parse(raw)

    def test_a_code_not_asked_or_a_line_twice_stops_the_read(self):
        with self.assertRaisesRegex(ValueError, "code not asked"):
            dl.parse(snapshot(self.tmp.name, [[feature(1, 55010, self.path)]]))
        with self.assertRaisesRegex(ValueError, "duplicate"):
            dl.parse(snapshot(self.tmp.name, [[feature(1, 71800, self.path)], [feature(1, 71800, self.path)]], ids=[1]))

    def test_pages_short_of_the_id_list_stop_the_read(self):
        with self.assertRaisesRegex(ValueError, "ID inventory"):
            dl.parse(snapshot(self.tmp.name, [[feature(1, 71800, self.path)]], ids=[1, 2]))

    def test_every_code_has_a_kind_and_the_query_names_them_all(self):
        self.assertTrue(all(str(c) in dl.WHERE for c in dl.CODES))
        self.assertNotIn(55010, dl.CODES)  # (the track axes are tools/dtmp_tracks.py's)


if __name__ == "__main__":
    unittest.main()
