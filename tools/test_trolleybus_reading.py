# SPDX-License-Identifier: AGPL-3.0-or-later
"""The trolleybus routes read from the orthophoto (tools/trolleybus_reading.py, #1543): each street taken once, the rules a record of
each set is held to, two readers against each other, the readings by place and the pack. python -P -E tools/test_trolleybus_reading.py."""
import copy
import math
import os
import sys
import tempfile
import unittest

import numpy as np
import shapely

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # (python -P leaves it out)
import support_reading as SR  # noqa: E402
import trolleybus_reading as T  # noqa: E402


def mast(i, u, v, **more):
    return {"id": i, "k": "mast", "at": [u, v], "hold": "arm", "by": ["foot", "shadow"], "sure": "high", "with": [], "note": "", **more}


def wire(n=1, supports=(), **more):
    return {"n": n, "q": "clear", "why": "", "wire": [[0, 54, "both"]], "ends": [], "supports": list(supports), "loose": [], "nodes": [], "note": "", **more}


def stop(n=2001, **more):
    return {"n": n, "q": "clear", "why": "", "stand": "bay", "bay": [6, 18, 44, 55, "high"], "kerb": [-5.2, "high"], "paint": [16, 48, "high"],
            "shelters": [[30.5, -9.6, 34.6, -8.0, "high"]], "sign": [46.2, -6.0, "low"], "buslane": ["no", "?"], "wire": "yes", "note": "", **more}


def loop(n=3001, **more):
    return {"n": n, "q": "clear", "why": "", "form": "loop", "in": [12, -40], "out": None, "way": [[12, -40], [30, -20]], "stands": [[40, -10, 58, -4, 3.2, "high"]],
            "platforms": [], "shelters": [], "masts": [[44, -13, "high"]], "wire": "part", "note": "", **more}


def strip(n=1001, **row):
    return {"n": n, "rows": {"a": {"q": "clear", "why": "", "wire": [], "masts": [], "note": "", **row}}, "note": ""}


def plan():
    return {"pictures": [
        {"n": 1, "set": "wire", "at": [100.0, 200.0], "heading": [1.0, 0.0], "size": [T.WIDE, T.HIGH, SR.SCALE], "lines": ["58"], "late": False},
        {"n": 2, "set": "wire", "at": [150.0, 200.0], "heading": [1.0, 0.0], "size": [T.WIDE, T.HIGH, SR.SCALE], "lines": ["58"], "late": False},
        {"n": 1001, "set": "strip", "rows": [{"at": [500.0, 0.0], "heading": [1.0, 0.0], "m": 120}], "lines": ["51"], "late": True},
        {"n": 2001, "set": "stop", "at": [0.0, 0.0], "heading": [0.0, 1.0], "size": [T.STOP_WIDE, T.STOP_HIGH, T.STOP_SCALE], "lines": ["58"], "late": False,
         "stop": "U1Z1P", "name": "Prosecká", "code": "A"},
        {"n": 3001, "set": "loop", "at": [0.0, 0.0], "heading": [1.0, 0.0], "size": [T.LOOP_WIDE, T.LOOP_HIGH, T.LOOP_SCALE], "lines": ["58"], "late": False, "name": "Palmovka"}]}


class Plan(unittest.TestCase):
    def test_each_street_once(self):
        """The way back in the same street and a second line along it have no pictures of their own; the tram's is left to the tram."""
        there = np.array([[0.0, 0.0], [1000.0, 0.0]])
        shapes = {"L58V1": {"line": "58", "trips": 9, "xy": there}, "L58V2": {"line": "58", "trips": 9, "xy": there[::-1] + (0, 6)},
                  "L59V1": {"line": "59", "trips": 9, "xy": np.array([[600.0, 0.0], [1000.0, 0.0], [1000.0, 300.0]])}}
        wired = shapely.box(0, -5, 500, 15)
        got = T.pieces(shapes, wired, lambda x, y: x > 900 and y < 50, log=lambda *_: None)
        self.assertEqual(sum(q["shape"] == "L58V1" for q in got), 20)
        self.assertFalse([q for q in got if q["shape"] == "L58V2"])
        self.assertTrue(all(q["geom"].bounds[3] > 0 for q in got if q["shape"] == "L59V1"))
        self.assertEqual([q["is"] for q in got if q["shape"] == "L58V1"], ["wire"] * 11 + ["strip"] * 7 + ["tram"] * 2)

    def test_frame(self):
        at, h = T.aimed(shapely.LineString([(0, 0), (100, 0)]), 50, 12, shift=10)
        self.assertEqual((at, h), ([60.0, 0.0], [1.0, 0.0]))

    def test_draws(self):
        p = {"pictures": [{"n": n, "set": s} for s, a, k in (("wire", 1, 100), ("strip", 1001, 5), ("stop", 2001, 60), ("loop", 3001, 21)) for n in range(a, a + k)]}
        d = T.draws(p)
        self.assertEqual({k: (len(v["calibration"]), len(v["second"])) for k, v in d.items()}, {"wire": (20, 8), "strip": (5, 0), "stop": (20, 4), "loop": (20, 1)})
        self.assertFalse(set(d["wire"]["calibration"]) & set(d["wire"]["second"]))
        self.assertEqual(d, T.draws(p))


class Check(unittest.TestCase):
    def test_sample(self):
        """Repeatable by its seed, each line of the wire there, none of what two readers had or of what was added."""
        p = {"pictures": [{"n": n, "set": "wire", "lines": [str(51 + n % 2)]} for n in range(1, 60)] + [{"n": 99, "set": "wire", "lines": ["51"], "added": True}]
             + [{"n": n, "set": s, "lines": ["58"]} for s, a in (("strip", 1001), ("stop", 2001), ("loop", 3001)) for n in range(a, a + 30)]}
        held = {k: {"calibration": [a, a + 1], "second": [a + 2]} for k, a in (("wire", 1), ("strip", 1001), ("stop", 2001), ("loop", 3001))}
        got = T.sample(p, held, [5001, 5002], 7)
        self.assertEqual(got, T.sample(p, held, [5001, 5002], 7))
        self.assertEqual({k: len(v) for k, v in got.items()}, {"wire": 8, "strip": 4, "stop": 15, "loop": 4, "junctions": 2})
        self.assertFalse({n for v in got.values() for n in v} & {1, 2, 3, 99, 1001, 1002, 1003, 2001, 2002, 2003, 3003})


class Rules(unittest.TestCase):
    def bad(self, r, which):
        return T.problems(r, next(p for p in plan()["pictures"] if p["set"] == which))

    def test_good(self):
        for r, w in ((wire(supports=[mast(1, 10, -8)]), "wire"), (strip(), "strip"), (stop(), "stop"), (loop(), "loop")):
            self.assertEqual(self.bad(r, w), [], w)
        self.assertEqual(self.bad(stop(stand="lane", bay=None, kerb=None, paint=None, shelters=[], sign=None), "stop"), [])

    def test_wire(self):
        self.assertTrue(self.bad(wire(wire=[[0, 20, "both"], [25, 54, "none"]]), "wire"))
        self.assertTrue(self.bad(wire(wire=[[0, 40, "both"]]), "wire"))
        self.assertTrue(self.bad(wire(wire=[[0, 54, "two"]]), "wire"))
        self.assertTrue(self.bad(wire(ends=[[10, 3, "stop", "high"]]), "wire"))
        self.assertTrue(self.bad(wire(supports=[mast(1, 10, -8, hold="?")]), "wire"))
        self.assertTrue(self.bad(wire(supports=[mast(1, 10, -8, by=["wire"])]), "wire"))
        self.assertEqual(self.bad(wire(q="unreadable", why="crowns", wire=[]), "wire"), [])

    def test_strip(self):
        self.assertTrue(self.bad({"n": 1001, "rows": {}}, "strip"))
        self.assertTrue(self.bad(strip(q="partly"), "strip"))
        self.assertTrue(self.bad(strip(wire=[[10, 5, "high"]]), "strip"))
        self.assertTrue(self.bad(strip(masts=[[10, 30, "high"]]), "strip"))

    def test_stop(self):
        for more in ({"stand": "pocket"}, {"stand": "lane"}, {"bay": [6, 18, 12, 55, "high"]}, {"bay": [6, 18, 44, 90, "high"]}, {"kerb": [-20, "high"]},
                     {"shelters": [[34, -9, 30, -8, "high"]]}, {"sign": [46, -6]}, {"buslane": ["no"]}, {"wire": "maybe"}):
            self.assertTrue(self.bad(stop(**more), "stop"), more)

    def test_loop(self):
        for more in ({"form": "square"}, {"in": [500, 0]}, {"way": [[1, 2, 3]]}, {"stands": [[40, -10, 58, -4, "high"]]}, {"masts": [[1, 2]]}):
            self.assertTrue(self.bad(loop(**more), "loop"), more)

    def test_file(self):
        with tempfile.TemporaryDirectory() as d:
            f = os.path.join(d, "A-W01.json")
            SR.save(f, {"reader": "A", "batch": "W01", "pictures": [wire(), wire(), wire(n=99)]})
            self.assertEqual(T.checked(f, plan(), log=lambda *_: None), 2)     # one twice, one unknown


class Readers(unittest.TestCase):
    def test_agree(self):
        a = {1: wire(supports=[mast(1, 10, -8), mast(2, 30, 8)]), 2001: stop(), 3001: loop(), 1001: strip()}
        b = copy.deepcopy(a)
        b[1]["supports"][0]["at"] = [10.3, -8.4]
        del b[1]["supports"][1]
        b[2001]["shelters"], b[2001]["sign"] = [], [46.2, -8.0, "low"]
        got = T.agree(a, b, plan(), log=lambda *_: None)
        self.assertEqual(got["wire"]["supports both have"], 1)
        self.assertEqual(got["wire"]["one alone: mast, high"], 1)
        self.assertEqual(got["wire"]["a support's place, m apart (median, 90 %)"], [0.5, 0.5])
        self.assertEqual(got["wire"]["wire there or not, a place each 5 m"], (11, 11))
        self.assertEqual(got["stop"]["as many shelters"], (0, 1))
        self.assertEqual(got["stop"]["... the same post (1.5 m)"], (0, 1))
        self.assertNotIn("a bus lane after", got["stop"])                       # (one cannot tell)
        self.assertEqual(got["loop"]["stands both have (5 m)"], 1)

    def test_by_place_and_pack(self):
        """A support on two pictures is one; places are the city's; a pack comes back as it went in."""
        with tempfile.TemporaryDirectory() as d:
            out, raw, back = (os.path.join(d, k) for k in ("out", "raw", "back"))
            SR.save(os.path.join(out, "plan.json"), plan())
            SR.save(os.path.join(out, "read", "A-W01.json"), {"reader": "A", "batch": "W01", "pictures": [wire(supports=[mast(1, 52, -8)]), wire(n=2, supports=[mast(1, 2.4, -8)])]})
            SR.save(os.path.join(out, "read", "A-H01.json"), {"reader": "A", "batch": "H01", "pictures": [stop()]})
            SR.save(os.path.join(out, "read", "A-L01.json"), {"reader": "A", "batch": "L01", "pictures": [loop()]})
            SR.save(os.path.join(out, "read", "A-N01.json"), {"reader": "A", "batch": "N01", "pictures": [strip(masts=[[62.5, -5, "high"]])]})
            class Known:
                def near(self, which, x, y, reach):
                    return [(0.2, (x, y, "ti:1", "dpp"))] if which == "sup" else []
            keep, T.dpp_poles, T.surveyed = (T.dpp_poles, T.surveyed), lambda *_: [(125.5, 192.0, "712")], lambda *_: Known()
            try:
                doc = T.gather(plan(), out, raw, log=lambda *_: None)
            finally:
                T.dpp_poles, T.surveyed = keep
            self.assertEqual(len(doc["supports"]), 1)
            s = doc["supports"][0]
            self.assertEqual((sorted(s["pictures"]), s["dpp"], s["read"]), ([1, 2], "712", [2, 2]))
            self.assertEqual((s["tram"], "archive" in s), ("ti:1", False))
            self.assertLess(math.dist(s["at"], (125, 192)), 0.6)
            # (the stop's street runs north: what lies below its middle lies east)
            self.assertGreater(doc["stops"][0]["sign"][0], 0)
            self.assertEqual(doc["strips"][0]["masts"], [[500.0, -5.0, "high"]])
            self.assertEqual(doc["loops"][0]["in"], [-53.0, -40.0])
            T.unpack(os.path.join(raw, "readers.json.gz"), back, log=lambda *_: None)
            for name in ("plan.json", "read/A-W01.json", "read/A-H01.json"):
                self.assertEqual(SR.load(os.path.join(back, name)), SR.load(os.path.join(out, name)))
            T.unpack(os.path.join(raw, "readers.json.gz"), os.path.join(d, "blind"), log=lambda *_: None, blind=True)
            self.assertEqual(os.listdir(os.path.join(d, "blind")), ["plan.json"])

    def test_a_pack_stays_in_its_folder(self):
        with tempfile.TemporaryDirectory() as d:
            f = os.path.join(d, "p.json.gz")
            SR.squeezed(f, {"read": {"../x.json": {}}, "files": {}})
            self.assertRaises(SystemExit, T.unpack, f, os.path.join(d, "out"), lambda *_: None)


if __name__ == "__main__":
    unittest.main()
