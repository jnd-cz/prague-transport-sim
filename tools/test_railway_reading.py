# SPDX-License-Identifier: AGPL-3.0-or-later
"""The railways read from the orthophoto (tools/railway_reading.py, #1619): parallel tracks once, a platform's parts as one and its rows along it,
a crossing's tracks as one place, the rules each set's records are held to, two readers against each other, the readings by place and the pack that
comes back the same. python -P -E tools/test_railway_reading.py."""
import copy
import math
import os
import sys
import tempfile
import unittest

import shapely

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # (python -P leaves it out)
import railway_reading as R  # noqa: E402
import support_reading as SR  # noqa: E402
import trolleybus_reading as TR  # noqa: E402

QUIET = {"log": lambda *_: None}


def row(**more):
    return {"q": "clear", "why": "", "by": "april", "tracks": [[2.1, "concrete", "used", "high"], [-2.1, "concrete", "used", "high"]], "wire": "yes",
            "supports": [["mast", 10.0, 5.5, "high"], ["portal", 70.0, 6.0, 70.4, -6.0, "medium"]], "over": [], "note": "", **more}


def track(n=1001, **more):
    return {"n": n, "rows": {"a": row(**more)}, "note": ""}


def platform(n=1, **more):
    return {"n": n, "q": "clear", "why": "", "by": "april", "from": ["a", 14.0, "high"], "to": ["b", 80.0, "medium"], "edges": ["a", 60.0, -3.0, 3.2, "high", ["track", "none"]], "surface": "paving",
            "roofs": [["a", 40.0, -2.0, 70.0, 2.0, "high"]], "access": [["b", 20.0, 0.0, "stairs", "medium"]], "note": "", **more}


def crossing(n=3001, **more):
    return {"n": n, "q": "clear", "why": "", "way": "road", "tracks": 2, "barrier": "half", "deck": "panels", "wide": [26.0, 33.0, "high"],
            "posts": [[24.0, 6.0, "barrier", "medium"]], "note": "", **more}


def plan():
    return {"pictures": [
        {"n": 1, "set": "platform", "late": False, "row": list(R.PLATFORM_ROW), "rows": R.platform_rows(shapely.LineString([(0, 0), (200, 0)])),
         "osm": {"length": 200.0, "at": [100.0, 0.0], "ids": [7], "tags": {"name": "Praha-Kyje", "ref": "1", "shelter": "yes"}, "ends": [[0, 0], [200, 0]]}},
        {"n": 1001, "set": "track", "late": False, "tier": 1, "row": list(R.ROW), "rows": [{"at": [500.0, 100.0], "heading": [1.0, 0.0], "m": 115}]},
        {"n": 1002, "set": "track", "late": False, "tier": 2, "row": list(R.ROW), "rows": [{"at": [615.0, 100.0], "heading": [1.0, 0.0], "m": 115}]},
        {"n": 3001, "set": "crossing", "late": False, "at": [0.0, 0.0], "heading": [1.0, 0.0], "size": list(R.CROSSING), "osm": {"kind": "level_crossing", "tracks": 2, "barrier": ["half"]}}]}


class Plan(unittest.TestCase):
    def test_parallel_tracks_once(self):
        """Two tracks 4 m apart have one row of pictures between them; a branch that leaves has its own from where the rows lose it."""
        a, b = (shapely.LineString([(0, y), (1150, y)]) for y in (0.0, 4.0))
        rows, shown = R.corridor([a, b], shapely.box(-50, -50, 400, 50))
        self.assertEqual(len(rows), 10)
        self.assertTrue(all(abs(r["at"][1] - 2.0) < 0.01 for r in rows), rows)
        self.assertEqual([r["tier"] for r in rows], [1] * 3 + [2] * 7)
        self.assertTrue(all(shown(p) for g in (a, b) for p in R.along(g)))
        away = shapely.LineString([(500, 4), (700, 60), (1000, 200)])
        more, shown = R.corridor([a, b, away])
        self.assertGreater(len(more), 11)
        self.assertGreater(sum(shown(p) for p in R.along(away)) / len(R.along(away)), 0.9)
        self.assertEqual(R.corridor([a, b], None, rows)[0], [])
        self.assertTrue(R.corridor([b, away], None, rows)[0])

    def test_one_support(self):
        """A portal two rows show is one, also where they run opposite ways; the next one at its third foot is not, a half of it is."""
        a = {"at": [0.0, 0.0], "to": [0.0, 12.0]}
        self.assertTrue(R.one_support(a, {"at": [0.3, 12.2], "to": [0.2, 0.1]}))
        self.assertFalse(R.one_support(a, {"at": [0.0, 12.0], "to": [0.0, 24.0]}))
        self.assertTrue(R.one_support(a, {"at": [0.2, 12.0], "half": True}))
        self.assertFalse(R.one_support({"at": [0.0, 0.0]}, {"at": [0.0, 5.0]}))

    def test_accesses(self):
        """OSM's stairs under a roof, a path over the tracks once, a lift, a ramp; no bridge over it, no road, nothing under construction."""
        s = shapely.box(0, 0, 200, 6)
        way = lambda i, a, b, **t: (shapely.LineString([a, b]), t, i)   # noqa: E731
        got = R.accesses(s, [way(1, (100, 3), (110, 3), highway="steps"), way(2, (20, -20), (20, 20), highway="footway"), way(3, (60, -20), (60, 20), highway="footway", bridge="yes", layer="1"),
                             way(4, (199, 3), (230, 3), highway="footway", incline="down"), way(5, (150, -20), (150, 20), highway="secondary"), way(6, (170, -20), (170, 20), highway="construction")],
                         [(120.0, 3.0), (400.0, 3.0)], [(20.0, -4.0)])
        self.assertEqual([(q[2], q[3]) for q in got], [("level", 2), ("stairs", 1), ("lift", 0), ("ramp", 4)])
        onto, alone = R.ways_onto(got, [[20.5, 2.0, "ramp", "high"], [199.0, 0.0, "?", "low"], [50.0, 3.0, "stairs", "low"]])
        self.assertEqual([(q["kind"], q["read"] and q["read"][0]) for q in onto], [("ramp", "ramp"), ("stairs", None), ("lift", None), ("ramp", "?")])
        self.assertEqual([q["kind"] for q in alone], ["stairs"])

    def test_platform_of_parts(self):
        """A platform's two edges are one platform, its middle line between them; the tram's and a short ramp are none."""
        rail = shapely.LineString([(0, -5), (300, -5)])
        parts = [(shapely.box(0, 0, 200, 3), {"ref": "1", "train": "yes"}, 1), (shapely.box(0, 3.5, 200, 6), {"ref": "2", "train": "yes"}, 2),
                 (shapely.box(210, 0, 290, 3), {"tram": "yes"}, 3), (shapely.box(250, -12, 270, -8), {}, 4), (shapely.box(0, 60, 200, 63), {"train": "yes"}, 5)]
        got = R.platforms(parts, [rail])
        self.assertEqual([p["ids"] for p in got], [[1, 2]])
        self.assertAlmostEqual(got[0]["line"].length, 201, delta=2)
        self.assertAlmostEqual(got[0]["line"].centroid.y, 3.0, delta=0.3)

    def test_platform_rows(self):
        """The rows go AROUND m past both ends and share OVERLAP m; a place chained along them is as far from the first row's edge."""
        for long, n in ((90.0, 1), (200.0, 2), (400.0, 4)):
            rows = R.platform_rows(shapely.LineString([(0, 0), (long, 0)]))
            self.assertEqual(len(rows), n)
            left, right = rows[0]["at"][0] - R.PLATFORM_ROW[0] / 2, rows[-1]["at"][0] + R.PLATFORM_ROW[0] / 2
            self.assertLessEqual(left, -R.AROUND + 0.01)
            self.assertGreaterEqual(right, long + R.AROUND - 0.01)
        p = plan()["pictures"][0]
        a, b = TR.views(p)
        self.assertAlmostEqual(R.chained(p, ["b", 10.0]) - R.chained(p, ["a", 10.0]), math.dist(a.place(10, 0), b.place(10, 0)), delta=0.05)

    def test_crossing_places(self):
        """A road over two tracks is one place, a footway beside it another; a crossing of a siding alone is none."""
        lines = [shapely.LineString([(0, y), (100, y)]) for y in (0.0, 5.0)]
        road, foot = {"railway": "level_crossing", "crossing:barrier": "half"}, {"railway": "crossing"}
        got = R.crossings([(50, 0.0, road), (50, 5.0, road), (56, 0.0, foot), (56, 5.0, foot), (70, 40.0, road)], lines)
        self.assertEqual([(q["osm"]["kind"], q["osm"]["tracks"], q["osm"]["barrier"]) for q in got], [("level_crossing", 2, ["half"]), ("crossing", 2, [])])
        self.assertEqual(got[0]["at"], [50.0, 2.5])
        self.assertEqual([q.get("same") for q in got], [None, 0])

    def test_draws_and_batches(self):
        many = {"pictures": [{"n": R.SETS[w] + i, "set": w} for w in R.SETS for i in range(75)]}
        held = R.draws(many)
        self.assertEqual(held, R.draws(many))
        got = R.batches(many, held)
        for w, k in R.LETTER.items():
            first, second = held[w]["calibration"], held[w]["second"]
            self.assertFalse(set(first) & set(second))
            for reader, names in (("A", ("C" + k, k)), ("B", ("C" + k, "S" + k))):
                mine = sorted(n for name, b in got.items() if name.rstrip("0123456789") in names and reader in b["reader"] for n in b["pictures"])
                self.assertEqual(mine, sorted(first + (second if reader == "B" else [p["n"] for p in many["pictures"] if p["set"] == w and p["n"] not in first])))
        # (a pavement OSM draws beside a road is not read, unless the calibration had it)
        n = next(n for n in range(3001, 3076) if n not in held["crossing"]["calibration"])
        many["pictures"][150 + n - 3001]["same"] = 3001
        self.assertFalse(any(n in b["pictures"] for b in R.batches(many, held).values()))
        # (what an independent check reads: only what was read, and nothing two readers had)
        read = set(range(1, 60)) | set(range(1001, 1040))
        blind = R.sample(many, held, read, 5)
        self.assertEqual(blind["crossing"], [])
        self.assertTrue(set(blind["platform"]) <= read - set(held["platform"]["calibration"]) - set(held["platform"]["second"]))


class Rules(unittest.TestCase):
    def wrong(self, r, n=1):
        got = R.problems(r, next(p for p in plan()["pictures"] if p["n"] == r["n"]))
        self.assertEqual(len(got), n, got)

    def test_good(self):
        for r in (track(), platform(), crossing(), track(q="unreadable", why="crowns", tracks=[], supports=[], wire="?"),
                  platform(q="unreadable", why="a hall", edges=None, roofs=[], access=[], surface="?", **{"from": None, "to": None})):
            self.wrong(r, 0)

    def test_track(self):
        self.wrong({"n": 1001, "rows": {}})
        self.wrong(track(q="partly"))
        self.wrong(track(tracks=[]))
        self.wrong(track(tracks=[[2.1, "stone", "used", "high"]]))
        self.wrong(track(supports=[["mast", 130.0, 5.5, "high"]]))
        self.wrong(track(supports=[["portal", 70.0, 6.0, "high"]]))
        self.wrong(track(supports=[["portal", 70.0, 6.0, None, None, "high"]]), 0)
        self.wrong(track(supports=[["portal", None, None, None, None, "high"]]))
        self.wrong(track(by="summer"))
        self.wrong(track(over=[[50, 40, "bridge"]]))
        self.wrong(track(wire="no"))

    def test_platform(self):
        self.wrong(platform(to=["a", 10.0, "high"]))
        self.wrong(platform(to=["c", 10.0, "high"]))
        self.wrong(platform(edges=["a", 60.0, 3.2, -3.0, "high", ["track", "none"]]))
        self.wrong(platform(edges=["a", 60.0, -3.0, 3.2, "high", ["track"]]))
        self.wrong(platform(roofs=[["a", 70.0, -2.0, 40.0, 2.0, "high"]]))
        self.wrong(platform(access=[["b", 20.0, 0.0, "escalator", "medium"]]))
        self.wrong(platform(surface="mud"))

    def test_crossing(self):
        self.wrong(crossing(posts=[]))
        self.wrong(crossing(barrier="open"))
        self.wrong(crossing(tracks=None))
        self.wrong(crossing(wide=[33.0, 26.0, "high"]))

    def test_signals(self):
        self.wrong(track(signals=[["mast", 31.0, -4.6, 5.0, "?", "high"], ["gantry", 40.0, 0.0, None, "left", "low"]]), 0)
        for q in (["post", 31.0, -4.6, 5.0, "?", "high"], ["mast", 131.0, -4.6, 5.0, "?", "high"], ["mast", 31.0, -4.6, 5.0, "up", "high"], ["mast", 31.0, -4.6, "?", "high"]):
            self.wrong(track(signals=[q]))
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "A-T014.json")
            SR.save(path, {"reader": "A", "batch": "T014", "pictures": [track(), track(1002, signals=[])]})
            self.assertEqual(R.checked(path, plan(), [1001, 1002], before={1001}, **QUIET), 0)
            self.assertEqual(R.checked(path, plan(), [1001, 1002], before=set(), **QUIET), 1)      # (asked for, and not there)
            path = os.path.join(tmp, "S-G001.json")
            SR.save(path, {"reader": "S", "batch": "G001", "pictures": [{"n": 1001, "rows": {"a": {"signals": []}}}, {"n": 1002, "rows": {"a": {}}}]})
            self.assertEqual(R.checked(path, plan(), [1001, 1002], **QUIET), 1)

    def test_file(self):
        """A batch's file holds its pictures, all of them, each once."""
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "A-T001.json")
            SR.save(path, {"reader": "A", "batch": "T001", "pictures": [track(), track(1002)]})
            self.assertEqual(R.checked(path, plan(), [1001, 1002], **QUIET), 0)
            self.assertEqual(R.checked(path, plan(), [1001], **QUIET), 1)
            SR.save(path, {"reader": "A", "batch": "T001", "pictures": [track(), track()]})
            self.assertGreater(R.checked(path, plan(), [1001, 1002], **QUIET), 0)


class Readers(unittest.TestCase):
    def test_agree(self):
        """The second reader has the mast 0.5 m aside, not the portal's far foot; it reads one track's bed otherwise and no roof."""
        other = track(supports=[["mast", 10.3, 5.1, "high"], ["mast", 70.0, 6.0, "low"]], tracks=[[2.0, "wood", "used", "high"], [-2.1, "concrete", "used", "high"]])
        a, b = {1001: track(), 1: platform()}, {1001: other, 1: platform(roofs=[], to=["b", 81.0, "high"])}
        got = R.agree(a, b, plan(), **QUIET)
        self.assertEqual(got["track"]["supports' feet both have"], 2)
        self.assertEqual(got["track"]["feet one alone has, medium"], 1)
        self.assertEqual(got["track"]["... the same kind"], (1, 2))
        self.assertEqual(got["track"]["a track's bed"], (1, 2))
        self.assertEqual(got["platform"]["a roof or none"], (0, 1))
        self.assertEqual(got["platform"]["... within 2 m"], (2, 2))
        held = plan()
        p = next(p for p in held["pictures"] if p["n"] == 1)
        x, y = R.located(R.TR.views(p)[1], (22.0, 0.0))
        p["osm"]["access"] = [[x, y, "stairs", 7], [x + 90.0, y, "lift", 0]]
        got = R.agree(a, b, held, **QUIET)["platform"]
        self.assertEqual((got["a way both have: OSM has it"], got["OSM's way onto it: read by one or both"]), ((1, 1), (1, 2)))

    def test_by_place_and_pack(self):
        """A mast at the seam of two rows is one, and a pack unpacked gives the same readings."""
        seam = track(1002, supports=[["mast", 1.0, 5.5, "high"], ["mast", 60.0, 5.5, "high"], ["portal", 90.0, 6.0, None, None, "medium"]])
        first = track(supports=[["mast", 116.0, 5.5, "high"]])
        with tempfile.TemporaryDirectory() as tmp:
            SR.save(os.path.join(tmp, "plan.json"), plan())
            SR.save(os.path.join(tmp, "read", "A-T001.json"), {"reader": "A", "batch": "T001", "pictures": [first, seam]})
            SR.save(os.path.join(tmp, "read", "A-P001.json"), {"reader": "A", "batch": "P001", "pictures": [platform()]})
            SR.save(os.path.join(tmp, "read", "A-X001.json"), {"reader": "A", "batch": "X001", "pictures": [crossing()]})
            SR.save(os.path.join(tmp, "read", "B-SX001.json"), {"reader": "B", "batch": "SX001", "pictures": [crossing(barrier="none", posts=[])]})
            SR.save(os.path.join(tmp, "marks.json"), {"plates": [{"at": [1.0, 2.0]}], "markers": []})
            doc = R.gather(plan(), tmp, os.path.join(tmp, "raw"), **QUIET)
            self.assertEqual(doc["plates"], [{"at": [1.0, 2.0]}])
            self.assertEqual([s["at"] for s in doc["supports"]], [[556.0, 105.5], [615.0, 105.5], [645.0, 106.0]])
            self.assertEqual([s.get("half", False) for s in doc["supports"]], [False, False, True])
            self.assertEqual(doc["platforms"][0]["length"], round(130 + 80 - 14, 1))
            self.assertEqual(doc["platforms"][0]["edges"]["wide"], 6.2)
            self.assertEqual((doc["crossings"][0]["barrier"], doc["crossings"][0]["read"], doc["crossings"][0]["wide"]), ("half", "AB", 7.0))
            pack = os.path.join(tmp, "raw", "readers.json.gz")
            self.assertTrue(R.same(pack, **QUIET))
            held = SR.load(pack)
            held["readings"]["crossings"][0]["barrier"] = "none"
            SR.squeezed(pack, held)
            self.assertFalse(R.same(pack, **QUIET))

    def test_signals_by_place(self):
        """OSM's node on the track has the foot 4 m beside it; one nobody sees has none; what a reader alone has comes last, a seam's once. Who read the signals alone fills
        the row the first reader has none of, and changes nothing else."""
        held = plan()
        held["signals"] = [{"id": 1, "node": [470.0, 102.0], "tags": {}}, {"id": 2, "node": [520.0, 98.0], "tags": {}}, {"id": 3, "node": [900.0, 98.0], "tags": {}}]
        with tempfile.TemporaryDirectory() as tmp:
            SR.save(os.path.join(tmp, "read", "A-T001.json"), {"reader": "A", "batch": "T001", "pictures": [track(), track(1002, signals=[["mast", 1.5, 7.0, 5.0, "?", "low"]])]})
            before = R.readings(held, tmp, **QUIET)
            self.assertEqual([(s.get("id"), s["at"]) for s in before["signals"]], [(None, [556.5, 107.0])])
            SR.save(os.path.join(tmp, "read", "S-G001.json"), {"reader": "S", "batch": "G001", "pictures": [
                {"n": 1001, "rows": {"a": {"signals": [["mast", 30.5, 6.0, 5.0, "?", "high"], ["mast", 116.4, 7.1, 5.0, "?", "medium"]]}}}]})
            got = R.readings(held, tmp, **QUIET)
            self.assertEqual([(s.get("id"), s["at"]) for s in got["signals"]], [(1, [470.5, 106.0]), (2, None), (None, [556.4, 107.1])])
            self.assertEqual(before["supports"], got["supports"])

    def test_agree_signals(self):
        a, b = {1001: track(signals=[["mast", 30.0, 5.0, 5.0, "left", "high"], ["dwarf", 60.0, 0.0, None, "?", "low"]])}, {1001: track(signals=[["mast", 30.3, 5.4, 5.0, "right", "high"]])}
        got = R.agree(a, b, plan(), **QUIET)["track"]
        self.assertEqual((got["signals both have"], got["... facing the same way"], got["signals one alone has, low"]), (1, (0, 1), 1))

    def test_judge(self):
        """Held to OSM: its mast by the read one, its bridge over the row, its barrier, its wire."""
        class City:
            masts = [(450.5, 105.5, {"power": "catenary_mast"}), (480.0, 105.0, {"power": "catenary_mast"}), (450.0, 160.0, {"power": "catenary_mast"})]
            rails = [(shapely.LineString([(400, 98), (700, 98)]), {"railway": "rail", "usage": "main", "electrified": "contact_line"})]
            overs = [(shapely.LineString([(500, 50), (500, 150)]), {"highway": "primary", "bridge": "yes"}), (shapely.LineString([(400, 98), (700, 98)]), {"railway": "rail", "bridge": "yes"})]
        with tempfile.TemporaryDirectory() as tmp:
            read = track(over=[[58.0, 64.0, "bridge"]])
            read["rows"]["a"]["supports"][0] = ["mast", 10.0, 5.5, "high"]
            SR.save(os.path.join(tmp, "read", "A-T001.json"), {"reader": "A", "batch": "T001", "pictures": [read]})
            SR.save(os.path.join(tmp, "read", "A-X001.json"), {"reader": "A", "batch": "X001", "pictures": [crossing()]})
            got = R.judge(plan(), tmp, railway=City, **QUIET)
        self.assertEqual(got["OSM's catenary_mast read within 2 m"], (1, 2))
        self.assertEqual(got["OSM has a bridge over the row: read so"], (1, 1))
        self.assertEqual(got["a barrier or none as OSM says"], (1, 1))
        self.assertEqual(got["a wire where OSM has one, none where it has none"], (1, 1))


class Shared(unittest.TestCase):
    def test_a_row_has_its_own_size(self):
        """The trolleybus's strips keep their size, the railway's rows have theirs."""
        p = copy.deepcopy(plan()["pictures"][1])
        self.assertEqual((TR.views(p)[0].wide, TR.views(p)[0].high), R.ROW[:2])
        del p["row"]
        self.assertEqual((TR.views(p)[0].wide, TR.views(p)[0].high), (TR.ROW, TR.ROW_HIGH))


if __name__ == "__main__":
    unittest.main()
