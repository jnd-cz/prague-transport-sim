# SPDX-License-Identifier: AGPL-3.0-or-later
"""The placement record's bench (tools/bench/placement_record.py, #1150): its two cuts as the record says them, and
the tile container's differences read back. python -P -E tools/test_placement_record.py. No data needed."""
import json
import os
import struct
import sys
import unittest

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "bench"))
import placement_record as pr  # noqa: E402
import tile_file  # noqa: E402

RECORDS = [
    pr.rec("dtmp:7", "manhole", "dtmpoints", 10.01, 20.02, 200.5),
    pr.rec("dtmp:3", "manhole", "dtmpoints", 30.05, 19.99, 200.47),
    pr.rec("osm:node/2", "bench", "osm", 11.0, 21.0, 200.6, 90.0, kind="park", on="x"),   # the kind's own `kind`, `on`
    pr.rec("signal@1", "tram_head", "rule", 12.0, 22.0, 201.0, 45.0, "dtmp:9"),           # on another record
    pr.rec("osm:node/3", "tram_stop_line", "rule:placement", 12.0, 22.0, 201.0, 45.0, "edge", (7, 12.34, -1), demand=1),
    pr.rec("osm:node/1", "tram_stop_line", "rule:placement", 13.0, 22.0, 201.0, 45.0, "edge", (2, 80.0, 1)),
    pr.rec("stop:car@1", "car_stop_line", "osm", None, None, None, None, "edge", (5, 3.2, 1)),
]


def unvarint(b, at, n):
    """n varints from b at `at`: (values, the position after them)."""
    out = []
    for _ in range(n):
        v = s = 0
        while True:
            c = b[at]
            at += 1
            v |= (c & 0x7F) << s
            s += 7
            if c < 0x80:
                break
        out.append(v)
    return out, at


def unzigzag(v):
    return [(x >> 1) ^ -(x & 1) for x in v]


def read_differences(blob):
    """The differences form read back, group by group: {kind: [(id, x, y, z, heading)]} (what the page's reader does)."""
    h, pay = tile_file.unpack(blob)
    out, at = {}, 0
    for g in h["groups"]:
        n, q = g["n"], g["q"]
        if "idPrefix" in g:
            pre = g["idPrefix"] if isinstance(g["idPrefix"], list) else [g["idPrefix"]]
            k = [0] * n
            if len(pre) > 1:
                k, at = unvarint(pay, at, n)
            d, at = unvarint(pay, at, n)
            last, ids = [0] * len(pre), []
            for i, v in zip(k, unzigzag(d)):
                last[i] += v
                ids.append(pre[i] + str(last[i]))
        else:
            ids = g.get("id", [None] * n)
        cols = []
        for _ in range(3):
            d, at = unvarint(pay, at, n)
            cols.append(np.cumsum(unzigzag(d)).tolist())
        hs = [None] * n
        if g.get("turned"):
            hv, at = unvarint(pay, at, n)
            hs = [None if v == 0 else (v - 1) / 10 for v in hv]
        out[g["kind"]] = [(ids[i], round(cols[0][i] * q, 3), round(cols[1][i] * q, 3), round(cols[2][i] * q, 3), hs[i])
                          for i in range(n)]
    return out


class Record(unittest.TestCase):
    def test_a_kinds_own_fields_may_take_any_name(self):
        r = RECORDS[2]
        self.assertEqual((r["kind"], r["on"], r["p"]), ("bench", "ground", {"kind": "park", "on": "x"}))

    def test_the_json_and_arrays_forms_keep_every_drawn_record_in_its_group_in_mm_from_the_corner(self):
        for form in ("json", "arrays"):
            h, pay = tile_file.unpack(pr.section(RECORDS[:4], 0.0, 0.0, form))
            groups = {g["kind"]: g for g in h["groups"]}
            self.assertEqual(sorted(groups), ["bench", "manhole", "tram_head"])
            self.assertEqual(groups["tram_head"]["on"], "record")
            self.assertEqual(groups["tram_head"]["onId"], ["dtmp:9"])
            self.assertEqual((groups["bench"]["_kind"], groups["bench"]["_on"]), (["park"], ["x"]))
            if form == "arrays":
                self.assertEqual(groups["bench"]["arrays"], ["xy:i4", "z:i4", "h:i2"])
                self.assertEqual(struct.unpack_from("<2i", pay, 0), (11000, 21000))   # the bench's group comes first
            else:
                self.assertEqual(groups["bench"]["xy"], [11000, 21000])
                self.assertEqual(groups["bench"]["z"], [200600])
                self.assertEqual(groups["bench"]["h"], [900])
                self.assertNotIn("h", groups["manhole"])

    def test_the_differences_read_back_on_each_groups_lattice_row_by_row(self):
        got = read_differences(pr.section(RECORDS[:4], 0.0, 0.0, "differences"))
        # the survey's points on the cm, in rows (the lower y first), their ids as a prefix and a number's differences
        self.assertEqual(got["manhole"], [("dtmp:3", 30.05, 19.99, 200.47, None), ("dtmp:7", 10.01, 20.02, 200.5, None)])
        self.assertEqual(got["bench"], [("osm:node/2", 11.0, 21.0, 200.6, 90.0)])
        # a rule's record by the track on the mm; an id with no number kept as text
        self.assertEqual(got["tram_head"], [("signal@1", 12.0, 22.0, 201.0, 45.0)])

    def test_a_group_is_on_the_cm_only_where_its_source_gives_the_cm(self):
        survey = [pr.rec("dtmp:1", "manhole", "dtmpoints", 10.01, 20.02, 200.5), pr.rec("dtmp:2", "manhole", "dtmpoints", 30.0, 5.0, None)]
        self.assertEqual(pr.lattice(survey), 0.01)
        ruled = survey + [pr.rec("catenary_pole:rule:1", "manhole", "dtmpoints", 10.012, 20.02, 200.5)]
        self.assertEqual(pr.lattice(ruled), 0.001)
        self.assertEqual(pr.lattice([pr.rec("a", "manhole", "dtmpoints", 1.0, 2.0, 200.475)]), 0.001)
        # a rule's support off the cm, of a kind the rules don't read, reads back to the mm (it was rounded to the cm)
        pole = [pr.rec("catenary_pole:rule:-1.234,5.678", "catenary_pole", "rule:placement", 1.234, 5.678, 201.004)]
        self.assertEqual(read_differences(pr.section(pole, 0.0, 0.0))["catenary_pole"][0][1:4], (1.234, 5.678, 201.004))

    def test_two_prefixes_in_a_group_number_apart(self):
        recs = [pr.rec("dtmp:500", "manhole", "dtmpoints", 1.0, 1.0, 1.0), pr.rec("dtmp:ads:7", "manhole", "dtmpoints", 2.0, 1.0, 1.0),
                pr.rec("dtmp:502", "manhole", "dtmpoints", 3.0, 1.0, 1.0), pr.rec("dtmp:ads:5", "manhole", "dtmpoints", 4.0, 1.0, 1.0)]
        blob = pr.section(recs, 0.0, 0.0, "differences")
        self.assertEqual(tile_file.unpack(blob)[0]["groups"][0]["idPrefix"], ["dtmp:", "dtmp:ads:"])
        got = read_differences(blob)
        self.assertEqual([r[0] for r in got["manhole"]], ["dtmp:500", "dtmp:ads:7", "dtmp:502", "dtmp:ads:5"])

    def test_an_id_with_leading_zeros_stays_text(self):
        recs = [pr.rec("dtmp:007", "manhole", "dtmpoints", 1.0, 1.0, 1.0), pr.rec("dtmp:8", "manhole", "dtmpoints", 2.0, 1.0, 1.0)]
        got = read_differences(pr.section(recs, 0.0, 0.0, "differences"))
        self.assertEqual([r[0] for r in got["manhole"]], ["dtmp:007", "dtmp:8"])
        self.assertEqual(len(pr.stand_in(1.0, 2.0)), pr.ID_DIGITS)
        self.assertNotEqual(pr.stand_in(1.0, 2.0), pr.stand_in(1.0, 2.01))

    def test_without_ids_the_differences_carry_none(self):
        h, _ = tile_file.unpack(pr.section(RECORDS[:2], 0.0, 0.0, "differences, no ids"))
        self.assertNotIn("id", h["groups"][0])
        self.assertNotIn("idPrefix", h["groups"][0])

    def test_the_edge_cut_holds_only_what_a_rule_reads_in_the_order_of_its_edges(self):
        e = json.loads(pr.edge_cut(RECORDS))
        self.assertEqual(sorted(e), ["car_stop_line", "tram_stop_line"])
        self.assertEqual(e["tram_stop_line"]["id"], ["osm:node/1", "osm:node/3"])   # edge 2 before edge 7
        self.assertEqual(e["tram_stop_line"]["at"], [2, 8000, 1, 7, 1234, -1])
        self.assertEqual(e["tram_stop_line"]["demand"], [None, 1])
        self.assertEqual(e["car_stop_line"]["id"], ["stop:car@1"])

    def test_a_decks_height_is_its_corners_by_inverse_distance(self):
        ring = np.array([[0.0, 0.0, 10.0], [10.0, 0.0, 10.0], [10.0, 10.0, 12.0], [0.0, 10.0, 12.0]])
        self.assertAlmostEqual(pr.deck_z(ring, 5.0, 5.0), 11.0)
        self.assertEqual(pr.deck_z(ring, 0.0, 0.01), 10.0)


if __name__ == "__main__":
    unittest.main()
