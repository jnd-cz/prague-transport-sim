# SPDX-License-Identifier: AGPL-3.0-or-later
"""The placement record's bench (tools/bench/placement_record.py, #1150): its two cuts as the record says them.
python -P -E tools/test_placement_record.py. No data needed."""
import json
import os
import struct
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "bench"))
import placement_record as pr  # noqa: E402
import tile_file  # noqa: E402

RECORDS = [
    pr.rec("dtmp:1", "manhole", "dtmpoints", 10.0, 20.0, 200.5),
    pr.rec("osm:node/2", "bench", "osm", 11.0, 21.0, 200.6, 90.0, kind="park", on="x"),   # the kind's own `kind`, `on`
    pr.rec("signal@1", "tram_head", "rule", 12.0, 22.0, 201.0, 45.0, "dtmp:9"),           # on another record
    pr.rec("osm:node/3", "tram_stop_line", "rule:placement", 12.0, 22.0, 201.0, 45.0, "edge", (7, 12.34, -1), demand=1),
    pr.rec("stop:car@1", "car_stop_line", "osm", None, None, None, None, "edge", (5, 3.2, 1)),
]


class Record(unittest.TestCase):
    def test_a_kinds_own_fields_may_take_any_name(self):
        r = RECORDS[1]
        self.assertEqual((r["kind"], r["on"], r["p"]), ("bench", "ground", {"kind": "park", "on": "x"}))

    def test_the_tile_section_keeps_every_drawn_record_in_its_group_in_mm_from_the_corner(self):
        for binary in (False, True):
            h, pay = tile_file.unpack(pr.section(RECORDS[:3], 0.0, 0.0, binary))
            groups = {g["kind"]: g for g in h["groups"]}
            self.assertEqual(sorted(groups), ["bench", "manhole", "tram_head"])
            self.assertEqual(groups["tram_head"]["on"], "record")
            self.assertEqual(groups["tram_head"]["onId"], ["dtmp:9"])
            self.assertEqual((groups["bench"]["_kind"], groups["bench"]["_on"]), (["park"], ["x"]))
            if binary:
                self.assertEqual(groups["bench"]["arrays"], ["xy:i4", "z:i4", "h:i2"])
                self.assertEqual(struct.unpack_from("<2i", pay, 0), (11000, 21000))   # bench's group comes first
            else:
                self.assertEqual(groups["bench"]["xy"], [11000, 21000])
                self.assertEqual(groups["bench"]["z"], [200600])
                self.assertEqual(groups["bench"]["h"], [900])
                self.assertNotIn("h", groups["manhole"])

    def test_the_edge_cut_holds_only_what_a_rule_reads_at_its_edge(self):
        e = json.loads(pr.edge_cut(RECORDS))
        self.assertEqual(sorted(e), ["car_stop_line", "tram_stop_line"])
        self.assertEqual(e["tram_stop_line"]["at"], [7, 1234, -1])
        self.assertEqual(e["tram_stop_line"]["demand"], [1])
        self.assertEqual(e["car_stop_line"]["id"], ["stop:car@1"])


if __name__ == "__main__":
    unittest.main()
