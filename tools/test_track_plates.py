# SPDX-License-Identifier: AGPL-3.0-or-later
"""The driver's signs placed by rule and by photo (tools/track_plates.py, tools/sign_facts.py, #1521):

    python -P -E tools/test_track_plates.py

The rules on made-up track; the page's receiver at the build's distance; the photographed signs of data/truth.json each
with what its reader needs, and each on a track of the city's graph the way it is read (skipped without the data or the
S-JTSK grid of raw/proj).
"""
import json
import os
import re
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))  # (python -P leaves tools/ out)
import sign_facts as SF  # noqa: E402
import track_plates as TP  # noqa: E402
from test_edge_limits import graph  # noqa: E402


def quiet(*_):
    pass


def pole(sid, x, y, label, span=None, web=None):
    """A labelled support as tools/features.py writes it: `span` (edge, m, lateral), None on a junction web's own."""
    e, m, lat = span or (None, None, None)
    return {"id": "catenary_pole:" + sid, "kind": "catenary_pole", "x": x, "y": y, "label": label, "edge": e, "span": m, "lat": lat, "web": web}


def rope(i, a, b, ends, holds):
    return {"id": f"catenary_rope:web@30,5:{i}", "kind": "catenary_rope", "x": 0, "y": 0, "web": "web@30,5", "line": [*a, *b], "ends": ends, "holds": holds}


def groups_of(recs):
    """The records as the feature file's groups, one a kind, column by column with None for what a record has not."""
    out = []
    for kind in sorted({o["kind"] for o in recs}):
        some = [o for o in recs if o["kind"] == kind]
        g = {"kind": kind, "mount": "ground", "source": "dtm-ti-wms", "xy": [v for o in some for v in (o["x"], o["y"])]}
        g.update({c: [o.get(c) for o in some] for c in sorted({c for o in some for c in o} - {"kind", "x", "y"})})
        out.append(g)
    return out


class Rules(unittest.TestCase):
    def test_a_receiver_stands_before_the_switch_on_every_track_that_leads_there(self):
        # two tracks (0 and 1) joining into 2, 8 m before a switch; the sign 20 m before it is 12 m back on both
        G = graph([[(-40, 0), (0, 0)], [(-40, 10), (0, 0)], [(0, 0), (8, 0)]], passes=[[0, 1, 2, 0], [1, 1, 2, 0]])
        out = TP.receivers(G, [{"id": "switch:5", "at": [2, 8.0], "dir": 1}])
        self.assertEqual([(q["id"], q["edge"], q["dir"]) for q in out], [("receiver:switch:5", 0, 1), ("receiver:switch:5:1", 1, 1)])
        self.assertAlmostEqual(out[0]["m"], 28.0)
        self.assertAlmostEqual(out[1]["m"], G.length[1] - 12, places=2)
        # one passed the other way stands past the edge's far end; a speed switch has its number plate and no receiver
        self.assertEqual(TP.receivers(G, [{"id": "a", "at": [0, 0.0], "dir": -1}, {"id": "b", "at": [0, 0.0], "dir": -1, "speed": {"number": "R01"}}]),
                         [{"id": "receiver:a", "edge": 0, "m": 20.0, "dir": -1}])

    def test_two_switches_receivers_at_one_place_are_one_sign(self):
        G = graph([[(0, 0), (60, 0)]])
        out = TP.receivers(G, [{"id": "a", "at": [0, 50.0], "dir": 1}, {"id": "b", "at": [0, 52.0], "dir": 1}, {"id": "c", "at": [0, 25.0], "dir": -1}])
        self.assertEqual([(q["id"], q["m"], q["dir"]) for q in out], [("receiver:a", 30.0, 1), ("receiver:c", 45.0, -1)])

    def test_a_diamond_hangs_between_two_tracks_and_beside_a_single_one(self):
        G = graph([[(0, 0), (60, 0)], [(60, 3), (0, 3)], [(20, -30), (20, -5)]])
        e, m, x, y, twin = TP.diamond_at(G, [(0, 30.0, 4.0), (1, 30.0, 7.0), (2, 20.0, 12.0)])
        self.assertEqual((e, m, x, y, twin), (0, 30.0, 30.0, 1.5, [1, 30.0]))
        e, m, x, y, twin = TP.diamond_at(G, [(0, 30.0, 4.0)])
        self.assertEqual((e, x, y, twin), (0, 30.0, -TP.BESIDE, None))

    def test_an_insulator_photographed_with_a_sign_each_way_has_one_right_of_each_track(self):
        G = graph([[(0, 0), (60, 0)], [(60, 3), (0, 3)]])
        out = TP.own_diamonds(G, {"id": "x", "kind": "diode", "at": [30, 1.5], "each": True}, lambda a, b: (a, b), quiet)
        self.assertEqual([(q["edge"], q["dir"], q["at"]) for q in out], [(0, 1, [30.0, -TP.BESIDE]), (1, 1, [30.0, 3 + TP.BESIDE])])
        one = TP.own_diamonds(G, {"id": "x", "kind": "section", "at": [30, 1.5]}, lambda a, b: (a, b), quiet)
        self.assertEqual([(q["dir"], q["at"]) for q in one], [(0, [30.0, 1.5])])

    def test_a_supports_label_makes_the_insulator_and_a_fact_its_kind(self):
        G = graph([[(0, 0), (60, 0)]])
        groups = groups_of([pole("a", 10, 3, "ÚD 7", (0, 10.0, 3.0)), pole("b", 20, 3, "12 3", (0, 20.0, 3.0)), pole("c", 30, 3, None, (0, 30.0, 3.0))]) \
            + groups_of([pole("d", 40, 3, "ÚD 12", (0, 40.0, 3.0))])
        truth = {"trackSigns": {"facts": [{"id": "f", "kind": "diode", "label": "ÚD 12"}, {"id": "lost", "kind": "diode", "label": "ÚD 99"},
                                          {"id": "p", "kind": "restriction", "v": 10, "at": [5, 0], "heading": 0}]}}
        said = []
        plates, counts = TP.build(G, {"groups": groups}, {"switches": []}, truth, lambda a, b: (a, b), said.append)
        self.assertEqual([(p["id"], p["kind"], p.get("fact"), p.get("fixed")) for p in plates], [("ÚD 7", "section", None, None), ("ÚD 12", "diode", "f", ["kind"])])
        self.assertEqual(counts["insulator"], {"diode": 1, "section": 1})
        self.assertEqual(len(said), 1)
        self.assertIn("ÚD 99", said[0])

    def test_a_webs_pole_has_the_tracks_its_ropes_hold(self):
        # three tracks along x, 3 m apart; the pole's own rope crosses the farther two from its other end, a second one of the
        # web the nearest one, which this pole holds not (#1534 took the pole's edge, span and lat away)
        G = graph([[(0, 0), (60, 0)], [(60, 3), (0, 3)], [(0, 6), (60, 6)]])
        recs = [pole("a", 32, 9, "ÚD 36", web="web@30,5"), pole("b", 30, -4, None, web="web@30,5"),
                rope(0, (30, 1.5), (32, 9), [None, "catenary_pole:a"], [[1, 29.6, 1.55, 1], [2, 31.2, 4.66, 1]]),
                rope(1, (30, -4), (30, 1), ["catenary_pole:b", 3], [[0, 30.0, 4.0, 1]]), rope(2, (32, 9), (33, 12), ["catenary_pole:a", 4], None)]
        on, by = TP.insulators(G, {"groups": groups_of(recs)})["ÚD 36"]
        self.assertEqual(([(e, m) for e, m, _ in on], by), ([(1, 29.6), (2, 31.2)], "web"))
        self.assertAlmostEqual(on[1][2], 3.10, places=2)      # (m along the rope from this pole, not from the rope's first end)
        (p,), counts = TP.build(G, {"groups": groups_of(recs)}, {"switches": []}, {}, None, self.fail)
        self.assertEqual((p["edge"], p["m"], p["at"], p["twin"], p["by"]), (2, 31.2, [31.2, 4.5], [1, 28.8], "web"))

    def test_a_webs_pole_with_no_rope_read_has_the_nearest_track(self):
        G = graph([[(0, 0), (60, 0)], [(60, 3), (0, 3)]])
        said = []
        recs = [pole("a", 20, -16, "ÚD 102", web="web@30,5"), pole("b", 20, -40, "ÚD 103", web="web@30,5"),
                rope(0, (30, 1.5), (32, 9), [None, "catenary_pole:c"], [[1, 29.6, 1.55, 1]])]
        plates, counts = TP.build(G, {"groups": groups_of(recs)}, {"switches": []}, {}, None, said.append)
        self.assertEqual([(p["id"], p["edge"], p["m"], p["at"], p["twin"], p["by"]) for p in plates], [("ÚD 102", 0, 20.0, [20.0, 1.5], [1, 40.0], "near")])
        self.assertEqual((len(said), counts["insulator"]), (1, {"section": 1}))
        self.assertIn("ÚD 103", said[0])

    def test_a_support_with_a_span_left_keeps_it_unmarked(self):
        G = graph([[(0, 0), (60, 0)]])
        (p,), _ = TP.build(G, {"groups": groups_of([pole("a", 10, 3, "ÚD 7", (0, 10.0, 3.0))])}, {"switches": []}, {}, None, self.fail)
        self.assertNotIn("by", p)

    def test_a_fact_stands_on_the_track_that_runs_its_way(self):
        G = graph([[(0, 0), (60, 0)], [(60, 3), (0, 3)]])
        self.assertEqual(SF.place(G, 20, 1, 0)[::2], (0, 1))            # (east: the nearer track, its own way)
        self.assertEqual(SF.place(G, 20, 1, 180), (0, 20.0, -1))        # (west on it: against its points)
        self.assertIsNone(SF.place(G, 20, 1, 90))
        self.assertIsNone(SF.place(G, 20, -9, 0))

    def test_the_faces_key_says_what_the_sign_says(self):
        self.assertEqual(TP.face({"kind": "give", "types": "T KT", "arrow": "right"}), "give:T KT:right")
        self.assertEqual(TP.face({"kind": "risk", "length": 500}), "risk:500")
        self.assertEqual(TP.face({"kind": "zoneEnd", "v": 40}), "zoneEnd:40")
        self.assertEqual(TP.face({"kind": "priorityCrossing"}), "priorityCrossing")


class Facts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with open(os.path.join(ROOT, "data", "truth.json"), encoding="utf-8") as f:
            cls.truth = json.load(f)

    def test_the_receiver_is_the_pages(self):
        with open(os.path.join(ROOT, "src", "switchRadio.js"), encoding="utf-8") as f:
            m = re.search(r"\bRECEIVER = ([\d.]+)", f.read())
        self.assertEqual(float(m.group(1)), TP.RECEIVER)

    def test_every_photographed_sign_says_what_its_reader_needs(self):
        ids = set()
        for f in SF.facts(self.truth):
            self.assertNotIn(f["id"], ids)
            ids.add(f["id"])
            self.assertRegex(f["source"], r"the maintainer's photo of 2026-\d\d-\d\d", f["id"])
            self.assertTrue(f.get("place"), f["id"])
            self.assertTrue("at" in f or "label" in f, f["id"])
            if f["kind"] in SF.SPEED:
                self.assertTrue({"v", "heading", "osm", "at"} <= set(f), f["id"])

    def test_every_photographed_sign_finds_its_track(self):
        import edge_limits
        import geo
        path = os.path.join(ROOT, "data", "city.graph.json")
        if not os.path.exists(path) or not geo.have_grid():
            self.skipTest("no data/city.graph.json or no raw/proj grid")
        with open(path, encoding="utf-8") as f:
            G = edge_limits.Graph(json.load(f))
        said, known = [], [f for f in SF.facts(self.truth) if f.get("heading") is not None]
        placed = SF.placed(G, known, geo.Frame().xy, said.append)
        self.assertEqual((said, len(placed)), ([], len(known)))


if __name__ == "__main__":
    unittest.main()
