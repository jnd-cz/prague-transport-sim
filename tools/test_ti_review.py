# SPDX-License-Identifier: AGPL-3.0-or-later
"""tools/ti_review.py: the sample kinds of the map service's answers, the cards and the tally (#277).

    python -P -E tools/test_ti_review.py
"""
import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ti_review as R  # noqa: E402


def rec(kind, owner, desc="", phase="tram", e=-740000.0, n=-1040000.0):
    return {"e": e, "n": n, "phase": phase, "features": [{"layer": "sdil_st_ti_podp_zar", "podpernezarizeni_t": kind,
                                                          "nazevvlastnika": owner, "popisobjektu": desc}]}


class Frame:
    def from_jtsk(self, e, n):
        return e + 740000.0, n + 1040000.0


class Kinds(unittest.TestCase):
    def test_kinds(self):
        self.assertEqual(R.kind(rec("hák", "Technologie hlavního města Prahy")), "hook")
        self.assertEqual(R.kind(rec("sloup trakčního vedení", "HLAVNÍ MĚSTO PRAHA")), "traction-city")
        self.assertEqual(R.kind(rec("sloup trakčního vedení", "Správa železnic, státní organizace")), "traction-sz")
        self.assertEqual(R.kind(rec("sloup trakčního vedení", "Dopravní podnik hl. m. Prahy", "JDCT (tram) - ÚD 7", "trolleybus")), "ud-nb")
        self.assertIsNone(R.kind(rec("sloup trakčního vedení", "Dopravní podnik hl. m. Prahy", "JDCT (tram) - ÚD 7", "tram")))
        self.assertEqual(R.kind(rec("stožár příhradový", "Letiště Praha, a. s.")), "lattice-airport")
        self.assertEqual(R.kind(rec("stožár příhradový", "PREdistribuce, a.s.")), "lattice-power")
        self.assertEqual(R.kind(rec("sloup elektrického veřejného osvětlení", "HLAVNÍ MĚSTO PRAHA")), "lighting")
        self.assertEqual(R.kind(rec("sloup jiný", "CETIN a.s.")), "cetin")
        self.assertEqual(R.kind(rec("sloup jiný", "Správa železnic, státní organizace")), "sz-other")
        self.assertIsNone(R.kind({"features": []}))

    def test_cards_and_tally(self):
        recs = {f"{i}": rec("hák", "THMP", e=-740000.0 + i) for i in range(20)}
        recs["x"] = rec("sloup jiný", "CETIN a.s.")
        found, pools = R.cards(recs, Frame(), n=3)
        self.assertEqual(pools, {"hook": 20, "cetin": 1})
        self.assertEqual([c["sample"] for c in found], ["hook"] * 3 + ["cetin"])
        self.assertEqual(found, R.cards(recs, Frame(), n=3)[0])          # (seeded: the same sample again)
        with tempfile.TemporaryDirectory() as root:
            os.makedirs(os.path.join(root, "reports", "review"))
            os.makedirs(os.path.join(root, "reports", "reviews"))
            with open(os.path.join(root, R.SET), "w", encoding="utf-8") as f:
                json.dump({"findings": found}, f)
            a, b = found[0]["id"], found[1]["id"]
            items = {"1": {"kind": R.KIND, "id": a, "v": "old", "t": 1}, "2": {"kind": R.KIND, "id": a, "v": R.KINDS["hook"][1][0], "t": 2},
                     "3": {"kind": R.KIND, "id": b, "v": R.UNSURE, "t": 1}, "4": {"kind": "other", "id": b, "v": "x", "t": 3}}
            with open(os.path.join(root, "reports", "reviews", "line17.json"), "w", encoding="utf-8") as f:
                json.dump({"items": items}, f)
            self.assertEqual(R.tally(root), {"hook": {R.KINDS["hook"][1][0]: 1, R.UNSURE: 1}})


if __name__ == "__main__":
    unittest.main()
