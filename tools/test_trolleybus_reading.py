# SPDX-License-Identifier: AGPL-3.0-or-later
"""The trolleybus routes read from the orthophoto (tools/trolleybus_reading.py, #1543): each street taken once, the rules a record of
each set is held to, two readers against each other, the readings by place and the pack. And the bus routes' stops (#1603): the set, the
batches, the fetch in turns, the second pictures, the pack that comes back the same. python -P -E tools/test_trolleybus_reading.py."""
import copy
import math
import os
import sys
import tempfile
import unittest
import zipfile

import numpy as np
import shapely

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # (python -P leaves it out)
import geo  # noqa: E402
import lane_marks  # noqa: E402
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

    def test_each_difference_with_its_place(self):
        """What two readers have otherwise is listed by picture and field, with what each wrote; also a stop only one could tell, which `agree`
        leaves out, and a support one alone has with its own place. The same records differ in nothing."""
        one = {1: wire(1, [mast(1, 10, 5), mast(2, 30, 5)]), 2001: stop(), 1001: strip(), 3001: loop()}
        two = {1: wire(1, [mast(1, 10.2, 5, hold="span")]), 2001: stop(stand="lane", bay=None, sign=[50.0, -6.0, "low"], shelters=[]), 1001: strip(wire=[[0, 20, "high"]]), 3001: loop(form="street")}
        self.assertEqual(T.differing(one, one, plan()), [])
        got = {(r["n"], r["field"]): r for r in T.differing(one, two, plan())}
        self.assertEqual(set(got), {(1, "what a support is or holds"), (1, "a support one alone has"), (1001, "a row has a wire or not"), (2001, "how the bus stands"), (2001, "a shelter or none"),
                                    (2001, "as many shelters"), (2001, "... the same post (1.5 m)"), (3001, "the form")})
        self.assertEqual((got[1, "a support one alone has"]["uv"], got[1, "a support one alone has"]["two"]), ([30, 5], None))
        self.assertEqual([got[2001, "how the bus stands"][k] for k in ("one", "two", "name")], ["bay", "lane", "Prosecká"])
        two[2001] = stop(stand="?", bay=None, buslane=["?", "?"])
        self.assertEqual({r["field"] for r in T.differing(one, two, plan(), only={2001})}, {"a stop told or not", "a bus lane before told or not"})
        two[2001] = stop(q="unreadable", why="a roof")
        self.assertEqual([r["field"] for r in T.differing(one, two, plan(), only={2001})], ["readable or not"])

    def test_blind_pack(self):
        """An independent check's pack holds its own answers and notes alone, with the differences, and comes back by `unpack`."""
        with tempfile.TemporaryDirectory() as tmp:
            out, path = os.path.join(tmp, "out"), os.path.join(tmp, "blind.json.gz")
            SR.save(os.path.join(out, "read", "A-H01.json"), {"reader": "A", "batch": "H01", "pictures": [stop()]})
            SR.save(os.path.join(out, "read", "X-X01.json"), {"reader": "X", "batch": "X01", "pictures": [stop(stand="lane", bay=None)]})
            SR.save(os.path.join(out, "blind.json"), {"seed": 7, "verdicts": []})
            doc = T.blind_pack(path, "A", "X", plan(), out, log=lambda *_: None)
            self.assertEqual((list(doc["read"]), len(doc["differ"])), (["read/X-X01.json"], 1))
            T.unpack(path, os.path.join(tmp, "back"), log=lambda *_: None)
            self.assertEqual(SR.load(os.path.join(tmp, "back", "blind.json"))["seed"], 7)
            self.assertEqual(SR.reader("X", os.path.join(tmp, "back"))[2001]["stand"], "lane")

    def test_holds(self):
        """The masts of a picture with a `span` are asked for once by place and without the first word; the answers come into the supports beside it."""
        with tempfile.TemporaryDirectory() as out:
            SR.save(os.path.join(out, "read", "A-W01.json"), {"reader": "A", "batch": "W01", "pictures": [
                wire(supports=[mast(1, 52, -8, hold="span"), mast(2, 20, 6)]), wire(n=2, supports=[mast(1, 2.4, -8, hold="span"), {**mast(2, 30, 9), "k": "pole", "hold": "?"}])]})
            keep, T.dpp_poles, T.surveyed = (T.dpp_poles, T.surveyed), lambda *_: [], lambda *_: type("None_", (), {"near": lambda *_: []})()
            try:
                held = T.holds_planned(plan(), out, log=lambda *_: None)
                self.assertEqual((len(held["masts"]), sorted(sum(held["batches"].values(), []))), (2, [1, 2]))
                self.assertFalse(any("hold" in s for s in held["masts"]))
                SR.save(os.path.join(out, "holds", "plan.json"), held)
                m = min(held["masts"], key=lambda s: math.dist(s["at"], (125, 192)))["m"]
                path, doc = os.path.join(out, "holds", "read", "M-M01.json"), {"reader": "M", "batch": "M01", "masts": [{"m": m, "hold": "arm", "sure": "high", "note": ""}, {"m": 3 - m, "hold": "?", "sure": "low", "note": ""}]}
                SR.save(path, doc)
                self.assertEqual(T.holds_checked(path, held, log=lambda *_: None), 1)       # (a `?` says why)
                doc["masts"][1]["note"] = "a crown over it"
                SR.save(path, doc)
                self.assertEqual(T.holds_checked(path, held, log=lambda *_: None), 0)
                SR.save(os.path.join(out, "holds", "read", "N-S01.json"), {"reader": "N", "batch": "S01", "masts": [{"m": m, "hold": "span", "sure": "medium", "note": ""}]})
                pack = os.path.join(out, "holds.json.gz")
                got = {(s["k"], s["hold"], s.get("first"), s.get("held")) for s in T.holds_pack(pack, plan(), out, log=lambda *_: None)["supports"]}
                T.unpack(pack, os.path.join(out, "back"), log=lambda *_: None)
                self.assertEqual((T.holds_read(os.path.join(out, "back")), SR.load(os.path.join(out, "back", "holds", "plan.json"))), (T.holds_read(out), held))
            finally:
                T.dpp_poles, T.surveyed = keep
            self.assertEqual([s["said"] for s in SR.load(pack)["supports"] if "said" in s and len(s["said"]) > 2], [["span", "arm", "span"]])
            self.assertEqual(got, {("mast", "span", "span", "medium"), ("mast", "?", "arm", "low"), ("pole", "?", None, None)})

    def test_held_again(self):
        """Read again once, the new word counts; more often, the word most readers said, the first one too; with no such word it is not known."""
        for first, again, want in (("span", [("arm", "low")], ("arm", "low")), ("span", [("arm", "high"), ("span", "low")], ("span", "low")),
                                   ("arm", [("span", "low"), ("span", "medium")], ("span", "medium")), ("span", [("arm", "high"), ("none", "high")], ("?", "low")),
                                   ("span", [("arm", "high"), ("span", "low"), ("arm", "low")], ("?", "low")), ("span", [("span", "high"), ("span", "low")], ("span", "high"))):
            with tempfile.TemporaryDirectory() as out:
                SR.save(os.path.join(out, "holds", "plan.json"), {"masts": [{"m": 1, "n": 1, "at": [5.0, 5.0]}], "batches": {}})
                for c, (word, sure) in zip("MNO", again):
                    SR.save(os.path.join(out, "holds", "read", f"{c}-X01.json"), {"reader": c, "batch": "X01", "masts": [{"m": 1, "hold": word, "sure": sure, "note": ""}]})
                s = {"k": "mast", "at": [5.0, 5.0], "hold": first}
                T.held_again([s], out, log=lambda *_: None)
                self.assertEqual((s["hold"], s["held"], s["first"], s.get("said")), (*want, first, [first, *(w for w, _ in again)] if {first} != {w for w, _ in again} else None))

    def test_hold_view(self):
        """A mast's picture reaches over the whole road, whichever side it stands on, and has the mast on it."""
        p = plan()["pictures"][0]
        for w in (-14, -8, 0, 8, 14):
            at = T.view_of(p).place(20, w)
            v = T.hold_view({"at": at}, p)
            self.assertTrue(v.holds(*at, 4.9) and v.holds(*T.view_of(p).place(20, -max(-7, min(7, w))), 0.9), w)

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


def bus(n=10001, **more):
    r = {**stop(n), "by": "april", "changed": "no", **more}
    del r["wire"]
    return r


def bus_plan(k=30):
    return {"bus": True, "seed": T.BUS_SEED, "pictures": [
        {"n": T.BUS_FIRST + i, "set": "stop", "bus": True, "at": [100.0 * i, 0.0], "heading": [1.0, 0.0], "size": [T.STOP_WIDE, T.STOP_HIGH, T.STOP_SCALE], "lines": ["136"],
         "late": False, "stop": f"U{i}Z1P", "name": "Náměstí", "code": "A", "point": [100.0 * i + 8.0, -6.0], "end": False, "calls": 40} for i in range(k)]}


def feed(path):
    """A timetable of one bus line with three stop points (one outside Prague, one a tram calls at too), a substitute line and a trolleybus."""
    files = {
        "routes.txt": "route_id,route_short_name,route_type,is_substitute_transport\nL136,136,3,0\nL9,9,0,0\nLX,X22,3,1\nL58,58,11,0\n",
        "trips.txt": "route_id,trip_id,shape_id\nL136,a,S1\nL136,b,S1\nL9,t,S9\nLX,x,S2\nL58,w,S3\n",
        "stop_times.txt": "trip_id,stop_id,stop_sequence\n" + "".join(f"{t},{q},{i}\n" for t, qs in (("a", "P1 P2 OUT"), ("b", "P1 P2 OUT"), ("t", "P2"), ("x", "P3"), ("w", "P4"), ("a", "P4"))
                                                                  for i, q in enumerate(qs.split())),
        "stops.txt": "stop_id,stop_name,stop_lat,stop_lon,zone_id,platform_code\nP1,Alfa,50.08,14.42,P,A\nP2,Beta,50.081,14.42,\"B,1\",B\nOUT,Venku,50.2,14.9,3,A\n"
                     "P3,Gama,50.082,14.42,0,A\nP4,Delta,50.083,14.42,P,A\n",
        "shapes.txt": "shape_id,shape_pt_sequence,shape_pt_lat,shape_pt_lon\n" + "".join(f"{k},{i},{50.079 + 0.001 * i},14.42\n" for k in ("S1", "S2", "S3", "S9") for i in range(6))}
    with zipfile.ZipFile(path, "w") as z:
        for name, text in files.items():
            z.writestr(name, text)


class Bus(unittest.TestCase):
    @unittest.skipUnless(geo.have_grid(), geo.NO_GRID)      # (the timetable's points go through the city frame)
    def test_the_set(self):
        """Prague's zones alone, with what else calls there; a stop point with a trolleybus is #1543's."""
        with tempfile.TemporaryDirectory() as d:
            feed(os.path.join(d, "f.zip"))
            shapes, stops = T.timetable(os.path.join(d, "f.zip"), kinds=("3",), zones=T.BUS_ZONES)
            self.assertEqual(sorted(stops), ["P1", "P2", "P3", "P4"])
            self.assertEqual(sorted(shapes), ["S1", "S2"])
            self.assertEqual((stops["P2"]["types"], stops["P2"]["calls"], stops["P2"]["passing"], stops["P3"]["passing"]), (["0", "3"], 2, False, True))
            self.assertEqual(sorted(T.timetable(os.path.join(d, "f.zip"))[1]), ["P4"])
            keep, T.timetable = T.timetable, lambda **kw: keep(os.path.join(d, "f.zip"), **kw)
            try:
                plan = T.bus_planned(log=lambda *_: None)
            finally:
                T.timetable = keep
            self.assertEqual(plan["held"], {"trolleybus": ["P4"]})
            self.assertEqual([(p["n"], p["stop"], p.get("tram"), p.get("passing")) for p in plan["pictures"]],
                             [(10001, "P1", None, None), (10002, "P2", True, None), (10003, "P3", None, True)])
            self.assertEqual(plan["counts"]["frames moved across the street to the timetable's point"], 0)
            p = plan["pictures"][0]
            u, v = T.view_of(p).uv(*p["point"])
            self.assertTrue(T.STOP_WIDE / 2 + T.STOP_BACK - T.STOP_ASIDE - 0.1 <= u <= T.STOP_WIDE / 2 + T.STOP_BACK + T.STOP_ASIDE + 0.1 and abs(v) < 1, (u, v))
        self.assertEqual(sorted(["X22", "136", "58", "9"], key=T.numbered), ["9", "58", "136", "X22"])

    def test_moved_across(self):
        """A frame not yet read whose stop point lies far below its middle is moved until the point is BUS_ACROSS below; the first ones and the
        calibration's stay, and so does one whose point lies near enough."""
        shapes = {"S": {"line": "136", "trips": 5, "xy": np.array([[0.0, 0.0], [9000.0, 0.0]])}}
        stops = {f"P{i:02d}": {"name": f"P{i:02d}", "code": "A", "xy": [200.0 + 100 * i, -4.0 if i == 29 else -18.0], "shapes": ["S"], "lines": ["136"], "end": False,
                               "types": ["3"], "calls": 9, "passing": False} for i in range(30)}
        keep = (T.timetable, T.BUS_MOVED_FROM)
        T.timetable, T.BUS_MOVED_FROM = (lambda **kw: (shapes, stops)), T.BUS_FIRST + 10
        try:
            plan = T.bus_planned(log=lambda *_: None)
        finally:
            T.timetable, T.BUS_MOVED_FROM = keep
        first = set(T.draws(plan)["stop"]["calibration"])
        for p in plan["pictures"]:
            v = round(T.view_of(p).uv(*p["point"])[1], 1)
            stays = p["n"] < T.BUS_FIRST + 10 or p["n"] in first or p["stop"] == "P29"
            self.assertEqual((v, p.get("moved")), ((-4.0 if p["stop"] == "P29" else -18.0), None) if stays else (-T.BUS_ACROSS, -8.0), p["n"])
        self.assertEqual(plan["counts"]["frames moved across the street to the timetable's point"], sum("moved" in p for p in plan["pictures"]))
        self.assertTrue(0 < sum("moved" in p for p in plan["pictures"]) < 20)

    def test_rules(self):
        p = bus_plan(1)["pictures"][0]
        self.assertEqual(T.problems(bus(), p), [])
        for more in ({"by": "summer"}, {"changed": "maybe"}, {"changed": "yes"}, {"stand": "pocket"}):
            self.assertTrue(T.problems(bus(**more), p), more)
        self.assertEqual(T.problems(bus(changed="yes", by="august", note="bay built by August"), p), [])
        self.assertEqual(T.problems(bus(changed="works", note="August: the platform fenced"), p), [])
        self.assertTrue(T.problems(bus(changed="works"), p))
        self.assertTrue(T.problems(stop(), plan()["pictures"][3]) == [] and T.problems(bus(), plan()["pictures"][3]))      # (a trolleybus's stop still says the wire)

    def test_batches_and_progress(self):
        """The calibration is read by both, the tenth by B, every other picture once by A; a batch is ready once all its pictures are drawn."""
        plan = bus_plan(60)
        held = T.draws(plan)
        self.assertEqual((len(held["stop"]["calibration"]), len(held["stop"]["second"]), list(held)), (20, 4, ["stop"]))
        got = T.batches(plan, held)
        self.assertEqual({k: (v["reader"], len(v["pictures"])) for k, v in got.items()},
                         {"K01": ("ABCD", 12), "K02": ("ABCD", 8), "H001": ("A", 12), "H002": ("A", 12), "H003": ("A", 12), "H004": ("A", 4), "S001": ("B", 4)})
        self.assertFalse(set(got["H001"]["pictures"]) & set(held["stop"]["calibration"]))
        more = T.batches(bus_plan(900), T.draws(bus_plan(900)))      # (another model's readers from a batch on, each with a letter of its own)
        self.assertEqual([more[k]["reader"] for k in ("H039", "H040", "S003", "S004")], ["A", "C", "B", "D"])
        self.assertNotEqual(T.BUS_READERS["A"], T.BUS_READERS["C"])
        with tempfile.TemporaryDirectory() as d:
            SR.save(os.path.join(d, "batches.json"), got)
            for n in got["H001"]["pictures"] + got["H002"]["pictures"][:5]:
                open(os.path.join(d, f"{n:04d}.jpg"), "w").close()
            SR.save(os.path.join(d, "read", "A-K01.json"), {"reader": "A", "batch": "K01", "pictures": [bus(n) for n in got["K01"]["pictures"]]})
            T.journal(d, what="tiles", tiles=7, bytes=5000000)
            T.journal(d, what="run", batch="K01", reader="A", tokens=80000)
            said = []
            state = T.progress(plan, d, log=said.append)
            self.assertEqual((state["done"], state["ready"]), ([("K01", "A")], [("H001", "A")]))
            self.assertEqual(len(state["waiting"]), 11)
            self.assertIn("tiles asked for: 7, 0.01 GB; readers' runs: 1, 0.08 million tokens", said[2])
            f = os.path.join(d, "read", "A-H001.json")
            SR.save(f, {"reader": "A", "batch": "H001", "pictures": [bus(n) for n in got["H001"]["pictures"][:11]]})
            self.assertEqual(T.checked(f, plan, log=lambda *_: None, batch=got["H001"]["pictures"]), 1)
            with open(f, "w") as half:      # (caught while its reader writes it: not done, and no error)
                half.write('{"reader": "A", "pictures": [{"n": 1')
            self.assertEqual(T.progress(plan, d, log=lambda *_: None)["ready"], [("H001", "A")])

    def test_await(self):
        """Drawing goes on until enough batches are ready, and stops when nothing is left to draw."""
        plan = bus_plan(30)
        got = T.batches(plan, T.draws(plan))
        with tempfile.TemporaryDirectory() as d:
            SR.save(os.path.join(d, "batches.json"), got)
            here, naps = [10], []

            def draw(plan, only, out, log):
                for p in plan["pictures"][:here[0]]:
                    open(os.path.join(out, f"{p['n']:04d}.jpg"), "w").close()
                return [p["n"] for p in plan["pictures"][here[0]:]]

            def nap(s):
                naps.append(s)
                here[0] += 10
            state = T.awaited(plan, d, 5, log=lambda *_: None, sleep=nap, draw=draw)
            self.assertEqual((len(naps), len(state["ready"])), (2, 10))      # (the calibration's two four times, the rest, the tenth)
            self.assertEqual(len(T.awaited(plan, d, 99, log=lambda *_: None, sleep=nap, draw=draw)["ready"]), 10)

    def test_fetch_in_turns(self):
        """Both flights of a step before the next step's; what was asked for is said; a refusal stops everything."""
        class Photo:
            def __init__(self, flight, d, refuse=None):
                self.flight, self.d, self.refuse, self.got = flight, d, refuse, []

            def path(self, i, j):
                return os.path.join(self.d, f"{self.flight}-{i}_{j}.jpg")

            def has(self, i, j):
                return os.path.exists(self.path(i, j))

            def download(self, i, j):
                if (i, j) == self.refuse:
                    raise lane_marks.Refused("429")
                order.append((self.flight, i, j))
                with open(self.path(i, j), "w") as f:
                    f.write("x" * 10)
                return True
        with tempfile.TemporaryDirectory() as d:
            order, said, plan = [], [], bus_plan(4)["pictures"]
            photos = {f: Photo(f, d) for f in ("leafoff", "summer")}
            self.assertTrue(T.tiles(plan, True, lambda *_, **__: None, step=2, said=lambda **kw: said.append(kw), photos=photos, lock=os.path.join(d, "fetch.lock")))
            self.assertEqual([f for f, _, _ in order][:1] + [f for f, i, _ in order if i >= 2][:1], ["leafoff", "leafoff"])
            self.assertLess(max(k for k, q in enumerate(order) if q[1] <= 1), min(k for k, q in enumerate(order) if q[1] >= 2))
            self.assertEqual(sum(s["tiles"] for s in said), len(order))
            self.assertTrue(os.path.exists(os.path.join(d, "fetch.lock")))
            self.assertTrue(T.tiles(plan, True, lambda *_, **__: None, step=2, said=lambda **kw: said.append(kw), photos=photos, lock=os.path.join(d, "fetch.lock")))   # (nothing left)
        with tempfile.TemporaryDirectory() as d:
            order, said = [], []
            photos = {"leafoff": Photo("leafoff", d, refuse=(1, 0)), "summer": Photo("summer", d)}
            self.assertFalse(T.tiles(plan, True, lambda *_, **__: None, step=4, said=lambda **kw: said.append(kw), photos=photos, lock=os.path.join(d, "fetch.lock")))
            self.assertEqual((said[-1]["stopped"], {f for f, _, _ in order}), ([1, 0], {"leafoff"}))

    def test_sun_near_alone(self):
        sun = T.Sun([[0.0, 0.0, 12.0], [100.0, 0.0, 14.0]], reach=500.0)
        self.assertEqual((sun.way(50.0, 0.0), sun.way(700.0, 0.0)), (13.0, None))

    def test_again(self):
        """A second picture round the timetable's point where no stop was told or the post lies far from it, further along where the stop runs past
        the edge; its record stands for the first one's."""
        plan = bus_plan(6)
        ns = [p["n"] for p in plan["pictures"]]
        with tempfile.TemporaryDirectory() as d:
            SR.save(os.path.join(d, "read", "A-H001.json"), {"reader": "A", "batch": "H001", "pictures": [
                bus(ns[0]),
                bus(ns[1], stand="?", bay=None, kerb=None, paint=None, shelters=[], sign=None),
                bus(ns[2], sign=[5.0, -6.0, "low"]),
                bus(ns[3], stand="lane", bay=None, paint=[70, 84, "high"], shelters=[], sign=None),
                bus(ns[4], q="unreadable", why="a roof", stand="?", bay=None, kerb=None, paint=None, shelters=[], sign=None)]})
            why = T.again(plan, d, log=lambda *_: None)
            self.assertEqual({k: w["why"] for k, w in why.items()}, {str(ns[1]): "no stop told in the frame", str(ns[2]): "the post read lies far from the timetable's point",
                                                                      str(ns[3]): "the stop runs past the right edge"})
            self.assertEqual((why[str(ns[1])]["at"], why[str(ns[3])]["at"]), ([108.0, -6.0], [330.0, 0.0]))
            more, got = T.with_again(plan, why)
            self.assertEqual(([p["n"] for p in more["pictures"][6:]], got), ([n + T.BUS_AGAIN for n in ns[1:4]], {"R001": {"reader": "C", "pictures": [n + T.BUS_AGAIN for n in ns[1:4]]}}))
            self.assertEqual(T.with_again(more, why)[0], more)
            self.assertEqual([T.second_words(p, T.view_of(p)) for p in more["pictures"][6::2]],
                             ["SECOND PICTURE, the timetable's stop point at u 42, v 0; u along, v up",
                              "SECOND PICTURE further on, the first cut the stop at its right edge, the timetable's stop point at u 20, v -6; u along, v up"])
            SR.save(os.path.join(d, "read", "A-R001.json"), {"reader": "A", "batch": "R001", "pictures": [bus(ns[1] + T.BUS_AGAIN, sign=[42.0, -6.0, "high"])]})
            self.assertFalse(T.again(more, d, log=lambda *_: None).keys() - why.keys())
            rows = T.by_place(more, d, log=lambda *_: None)["stops"]
            self.assertEqual([(r["picture"], r.get("again")) for r in rows], [(ns[0], None), (ns[2], None), (ns[3], None), (ns[4], None), (ns[1] + T.BUS_AGAIN, ns[1])])
            self.assertEqual(rows[-1]["sign"][:2], [108.0, -12.0])

    def test_changed_looked_at_again(self):
        """A picture said to differ between the flights is read anew by BUS_OVER, but one with a second picture; that record counts, the first
        reader's letter stays with it, and the second reader is held against the first."""
        plan = bus_plan(4)
        ns = [p["n"] for p in plan["pictures"]]
        plan["pictures"].append({**plan["pictures"][2], "n": ns[2] + T.BUS_AGAIN, "again": ns[2], "added": True})
        with tempfile.TemporaryDirectory() as d:
            SR.save(os.path.join(d, "read", "C-H001.json"), {"reader": "C", "batch": "H001", "pictures": [
                bus(ns[0], changed="yes", by="august", note="post moved", sign=[30.0, -6.0, "high"]), bus(ns[1]),
                bus(ns[2], changed="yes", by="august", note="bay built"), bus(ns[3])]})
            SR.save(os.path.join(d, "read", "D-S001.json"), {"reader": "D", "batch": "S001", "pictures": [bus(ns[0], sign=[30.5, -6.0, "high"]), bus(ns[3], changed="yes", by="august", note="shelter gone", shelters=[])]})
            got = T.changed_again(plan, d, log=lambda *_: None)
            self.assertEqual(got, {"V001": {"reader": "E", "pictures": [ns[0], ns[3]]}})
            SR.save(os.path.join(d, "read", "E-V001.json"), {"reader": "E", "batch": "V001", "pictures": [
                bus(ns[0], changed="works", note="August: the platform fenced, a temporary post at u 30", sign=[52.0, -6.0, "high"])]})
            self.assertEqual(T.changed_again(plan, d, log=lambda *_: None), got)
            rows = {r["picture"]: r for r in T.by_place(plan, d, log=lambda *_: None)["stops"]}
        self.assertEqual([(r["reader"], r.get("first"), r["changed"], r["by"]) for r in (rows[ns[0]], rows[ns[1]], rows[ns[3]])],
                         [("E", "C", "works", "april"), ("C", None, "no", "april"), ("C", None, "no", "april")])
        self.assertEqual((rows[ns[0]]["sign"][:2], rows[ns[0]]["read"], rows[ns[0]]["agree"]["sign"]), ([10.0, -6.0], "CD", 0.5))

    def test_one_place_once(self):
        """From batch BUS_ONCE on a stop point at an earlier one's place is not read, but where the second reader has it; it takes the other's record, the
        second picture's where there is one."""
        plan = bus_plan(800)
        for p in plan["pictures"][1::2]:
            p["same"] = p["n"] - 1
        held = T.draws(plan)
        got = T.batches(plan, held)
        early = {n for k, b in got.items() if k[0] == "H" and int(k[1:]) < T.BUS_ONCE for n in b["pictures"]}
        late = {n for k, b in got.items() if k[0] == "H" and int(k[1:]) >= T.BUS_ONCE for n in b["pictures"]}
        self.assertEqual(len(early), T.BATCH * (T.BUS_ONCE - 1))
        self.assertTrue(late and all(n % 2 or n in held["stop"]["second"] for n in late), sorted(late)[:9])
        self.assertTrue(set(held["stop"]["second"]) <= early | late)
        plan = bus_plan(3)
        plan["pictures"][1].update(same=10001, lines=["301"], stop="U0Z1")
        plan["pictures"].append({**plan["pictures"][0], "n": 10001 + T.BUS_AGAIN, "again": 10001, "added": True})
        with tempfile.TemporaryDirectory() as d:
            SR.save(os.path.join(d, "read", "C-H001.json"), {"reader": "C", "batch": "H001", "pictures": [bus(10001), bus(10001 + T.BUS_AGAIN, stand="lane", bay=None)]})
            rows = T.by_place(plan, d, log=lambda *_: None)["stops"]
        self.assertEqual([(r["stop"], r["stand"], r.get("same"), r["lines"]) for r in rows], [("U0Z1P", "lane", None, ["136"]), ("U0Z1", "lane", 10001, ["301"])])

    def test_two_posts_on_one_kerb(self):
        """Where a line ends, one stop point for getting off and one further on for boarding: the reader of the first who took the second's post reads
        again; the second's record stands, and so do two points at one place."""
        plan = bus_plan(4)
        ps = plan["pictures"]
        ps[1] = {**ps[1], "at": [23.0, 0.0], "point": [31.0, -6.0]}
        ps[3] = {**ps[3], "at": [202.0, 0.0], "point": [210.0, -6.0]}
        self.assertEqual(T.twins(ps), {10001: [(23.0, 10002)], 10002: [(-23.0, 10001)]})
        with tempfile.TemporaryDirectory() as d:
            SR.save(os.path.join(d, "read", "C-H001.json"), {"reader": "C", "batch": "H001", "pictures": [
                bus(10001, sign=[72.0, -5.0, "high"]), bus(10002, sign=[49.0, -5.0, "high"]), bus(10003), bus(10004)]})
            why = T.again(plan, d, log=lambda *_: None)
        self.assertEqual({k: w["why"] for k, w in why.items()}, {"10001": "the post read is another stop point's on the same kerb"})
        self.assertEqual(why["10001"]["at"], ps[0]["point"])

    def test_second_reader_and_pack(self):
        """A stop two readers had says what they agree on; the pack unpacked gives the same readings, and says so when it does not."""
        plan = bus_plan(3)
        ns = [p["n"] for p in plan["pictures"]]
        with tempfile.TemporaryDirectory() as d:
            out, raw = os.path.join(d, "out"), os.path.join(d, "raw")
            SR.save(os.path.join(out, "plan.json"), plan)
            SR.save(os.path.join(out, "read", "A-H001.json"), {"reader": "A", "batch": "H001", "pictures": [bus(n) for n in ns]})
            SR.save(os.path.join(out, "read", "B-S001.json"), {"reader": "B", "batch": "S001", "pictures": [bus(ns[1], shelters=[[30.0, -9.6, 35.3, -8.0, "high"]], sign=[46.2, -6.4, "low"],
                                                                                                                   stand="lane", bay=None, by="august")]})
            doc = T.gather(plan, out, raw, log=lambda *_: None)
            a, b = doc["stops"][0], doc["stops"][1]
            self.assertEqual(("read" in a, a["by"], a["point"], "wire" in a), (False, "april", [8.0, -6.0], False))
            self.assertEqual((a["reader"], a["model"], b["read"]), ("A", "claude-fable-5-2", "AB"))
            self.assertEqual(b["agree"], {"stand": False, "shelters": True, "buslane": True, "shelter m": 1.2, "sign": 0.4})
            got = T.agree(*(SR.reader(x, out) for x in "AB"), plan, log=lambda *_: None)["stop"]
            self.assertEqual((got["how the bus stands"], got["a shelter or none"], got["... a shelter's length (1 m)"], got["the flight gone by"]), ((0, 1), (1, 1), (0, 1), (0, 1)))
            pack = os.path.join(raw, "readers.json.gz")
            self.assertTrue(T.same(pack, log=lambda *_: None))
            doc = SR.load(pack)
            doc["read"]["read/A-H001.json"]["pictures"][0]["stand"] = "lane"
            SR.squeezed(pack, doc)
            said = []
            self.assertFalse(T.same(pack, log=said.append))
            self.assertIn("other readings in ['stops']", said[0])

    def test_against_osm(self):
        """OSM's stop node by the timetable's number, else the nearest one; a bus lane's road along the picture."""
        plan = bus_plan(4)
        ns = [p["n"] for p in plan["pictures"]]
        known = ({"U0Z1P": "yes"}, [(108.0, -8.0, "no"), (240.0, 40.0, "yes")], shapely.LineString([(290.0, 3.0), (360.0, 3.0)]))
        read = {ns[0]: bus(ns[0]), ns[1]: bus(ns[1]), ns[2]: bus(ns[2], shelters=[]), ns[3]: bus(ns[3], buslane=["yes", "no"])}
        n = T.Counter()
        T.judge_bus(plan, read, known, n)
        self.assertEqual(dict(n), {("OSM's stop has shelter=yes", "a shelter read"): 1, ("OSM's stop has shelter=no", "a shelter read"): 1,
                                   ("OSM has none", "none read"): 3, ("OSM has a bus lane along the picture", "a bus lane read"): 1})

    def test_sample(self):
        plan = bus_plan(400)
        held = T.draws(plan)
        got = T.sample(plan, held, [], 11)
        self.assertEqual((list(got), len(got["stop"])), (["stop"], T.BLIND_BUS))
        self.assertFalse(set(got["stop"]) & (set(held["stop"]["calibration"]) | set(held["stop"]["second"])))
        a, b = got["stop"][:2]
        plan["pictures"][b - T.BUS_FIRST]["same"] = a
        plan["pictures"].append({**plan["pictures"][a - T.BUS_FIRST], "n": a + T.BUS_AGAIN, "again": a, "added": True})
        again = T.sample(plan, held, [], 11)["stop"]
        self.assertTrue(a + T.BUS_AGAIN in again and a not in again and b not in again and len(again) == T.BLIND_BUS, again[:5])


if __name__ == "__main__":
    unittest.main()
