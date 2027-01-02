# SPDX-License-Identifier: AGPL-3.0-or-later
"""The street lamps read from the orthophoto (tools/lamp_reading.py, #1542): each lamp once, what a track sees, the panels' frame, the height
a shadow gives, the rules a record is held to, two readers against each other. python -P -E tools/test_lamp_reading.py."""
import json
import math
import os
import random
import sys
import tempfile
import unittest
from unittest import mock

import numpy as np
import shapely

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # (python -P leaves it out)
import geo  # noqa: E402
import lamp_reading as L  # noqa: E402
import support_reading as SR  # noqa: E402

SECOND = "DTMP_CUR_TMISZNAK_ADS_B"


def record(n=1, **more):
    return {"n": n, "stands": "there", "form": "arm", "family": "street", "sure": "high", "by": ["shadow"],
            "shadow": {"apr": {"foot": [0.0, 0.0], "bend": [0.1, 9.0], "lamps": [[-1.8, 9.4]]}}, "others": [], "note": "", **more}


class TheSet(unittest.TestCase):
    def test_each_lamp_once(self):
        got = L.once([(0.4, 0, "pole", "ads:1", SECOND), (0, 0, "pole", "a", L.FIRST), (20, 0, "pole", "ads:2", SECOND), (21.2, 0, "pole", "ads:3", SECOND),
                      (40, 0, "building", "b", L.FIRST)])
        self.assertEqual([(p["id"], p["also"]) for p in got], [("a", ["ads:1"]), ("b", []), ("ads:2", ["ads:3"])])

    def test_seen_past_the_houses(self):
        eyes = np.array([[x, 0.0] for x in range(-20, 21, 10)], float)
        wall = np.array([shapely.box(-60, 20, 60, 30)], object)
        got = L.seen(np.array([[0.0, 10.0], [0.0, 40.0], [0.0, 400.0], [0.0, 19.5]]), eyes, wall, log=lambda *_: None)
        self.assertEqual(got.tolist(), [True, False, False, True])

    def test_controls_stand_clear_of_lamps_and_houses(self):
        lamps = [{"at": [30.0 * i, 0.0], "id": str(i), "kind": "pole", "also": []} for i in range(64)]
        got = L.controls(lamps, np.array([shapely.box(-50, 3, 2000, 40)], object), random.Random(1))
        self.assertEqual(len(got), 4)
        for p in got:
            self.assertIsNone(p["id"])
            self.assertGreaterEqual(min(math.dist(p["at"], q["at"]) for q in lamps), 5.0)
            self.assertLessEqual(p["at"][1], 1.5)

    def test_order_takes_every_lamp_once_and_a_tenth_again(self):
        plan = {"lamps": [{"n": n} for n in range(1, 1001)]}
        got = L.ordered(plan, {"streets": {"x": [1, 2]}, "random": [3], "controls": [4]}, log=lambda *_: None)
        first = [n for b, s in got["batches"].items() if int(b) < L.SECOND for v in s.values() for n in v]
        again = [n for b, s in got["batches"].items() if int(b) >= L.SECOND for v in s.values() for n in v]
        self.assertEqual(sorted(first), list(range(1, 1001)))
        self.assertEqual(len(again), 100)
        self.assertFalse({1, 2, 3, 4} & set(again))
        sheets = [s for b in got["batches"].values() for s in b]
        self.assertEqual(len(sheets), len(set(sheets)))

    def test_the_bands_take_what_no_reader_has_begun(self):
        rng = random.Random(2)
        plan = {"lamps": [{"n": n, "tier": 1 if n <= 300 else 2, "track": 5.0 if n <= 300 else rng.uniform(20.1, 150.0), "at": [rng.uniform(0, 5000), rng.uniform(0, 5000)],
                           "kind": "control" if n % 17 == 0 else "pole"} for n in range(1, 2001)]}
        old = L.ordered(plan, {"streets": {}, "random": [1], "controls": []}, log=lambda *_: None)
        old["batches"]["9001"] = {"09001": [1, 2]}
        first, second = old["parts"]["tier 2"], old["parts"]["second reader, tier 2"]
        begun = {f"{b:04d}" for b in (*range(1, first[0] + 2), *range(L.SECOND, second[0]))} | {"9001"}
        got = L.banded(plan, old, begun, log=lambda *_: None)
        of = lambda order, lo, hi, skip=(): [n for b, s in order["batches"].items() if lo <= int(b) < hi and b not in skip for v in s.values() for n in v]   # noqa: E731
        self.assertTrue(all(got["batches"][b] == old["batches"][b] for b in begun))
        self.assertEqual(sorted(of(got, 1, L.SECOND)), sorted(of(old, 1, L.SECOND)))      # each lamp once, none lost
        ps = {p["n"]: p for p in plan["lamps"]}
        a, _ = got["parts"]["tier 2 again, two readers"]
        cal = [n for v in got["batches"][f"{a:04d}"].values() for n in v]
        self.assertEqual(len(cal), L.AGAIN)
        self.assertEqual(sum(ps[n]["kind"] == "control" for n in cal), L.AGAIN // 8)
        self.assertEqual(sorted(of(got, L.SECOND, 9000)), sorted(set(of(old, L.SECOND, 9000)) - set(cal)))
        far = [L.band(ps[n]) for n in of(got, a + 1, L.SECOND)]
        self.assertEqual(far, sorted(far))
        sheets = [s for b in got["batches"].values() for s in b]
        self.assertEqual(len(sheets), len(set(sheets)))


class Panels(unittest.TestCase):
    @unittest.skipUnless(geo.have_grid(), geo.NO_GRID)
    def test_the_frames_north(self):
        lat, lon = geo.Frame().ll(np.array([0.0, 0.0]), np.array([0.0, 1000.0]))
        self.assertAlmostEqual(math.degrees(math.atan2((lon[1] - lon[0]) * math.cos(math.radians(lat[0])), lat[1] - lat[0])), L.NORTH, delta=0.1)

    def test_a_shadow_falls_straight_up(self):
        for way in (-20.0, 0.0, 35.0):
            v, a = L.panel([100.0, 50.0], way), math.radians(way)
            x, y = L.place(v, 0.0, 0.0)
            self.assertAlmostEqual(math.dist((x, y), (100.0, 50.0)), 0.0, places=6)
            x, y = L.place(v, 0.0, 8.0)
            self.assertAlmostEqual(math.dist((x, y), (100 + 8 * math.sin(a), 50 + 8 * math.cos(a))), 0.0, places=6)

    def test_height_from_the_shadow(self):
        long = SR.shadow_length(12.0 + L.NORTH, 9.0)
        got = L.measured({"foot": [0, 0], "bend": [0, long], "lamps": [[2.0, long]]}, 12.0, SR.FLOWN)
        self.assertAlmostEqual(got["high"], 9.0, places=6)
        self.assertEqual(got["arms"], [[2.0, 0.0]])
        # a shadow read a little aside of the panel's up is as high: the poles say the sun's way
        t = math.radians(5)
        self.assertAlmostEqual(L.measured({"foot": [0, 0], "bend": [long * math.sin(t), long * math.cos(t)], "lamps": []}, 12.0, SR.FLOWN)["high"], 9.0, places=6)
        self.assertIsNone(L.measured({"foot": [0, 0], "bend": None, "lamps": []}, 12.0, SR.FLOWN))


    def test_the_ground_a_shadow_climbs(self):
        class Bank:
            def sample(self, E, N):
                return 200.0 + 0.1 * (np.asarray(N) - geo.ORIGIN[1])

        s = {"foot": [0.0, 0.0], "bend": [0.0, 8.0], "lamps": []}
        self.assertAlmostEqual(L.rise(Bank(), [100.0, 50.0], s, 0.0), 0.8, places=6)
        self.assertAlmostEqual(L.rise(Bank(), [100.0, 50.0], s, 90.0), 0.0, places=6)


class Records(unittest.TestCase):
    def test_good_ones(self):
        self.assertEqual(L.problems(record()), [])
        self.assertEqual(L.problems({"n": 1, "stands": "none", "others": [["apr", 4.0, 9.0]], "note": ""}), [])
        self.assertEqual(L.problems(record(stands=["off", 2.0, -1.0], shadow={"apr": {"foot": [2.0, -1.0], "bend": None, "lamps": []}})), [])
        self.assertEqual(L.problems(record(form="top", family="park", shadow={"apr": {"foot": [0.0, 0.0], "bend": [0.0, 1.1], "lamps": [[0.0, 1.1]]}})), [])   # a bollard lamp

    def test_bad_ones(self):
        for r in (record(stands="yes"), record(stands=["off", 0.2, 0.1]), record(form="crook"), record(family="tall"), record(sure="yes"), record(by=[]),
                  {"n": 1, "stands": "?", "note": ""}, {"n": 1, "stands": "none", "form": "arm"}, record(form="two"), record(by=["2024"]), record(others=[["apr24", 4.0, 4.0]]),
                  record(shadow={"apr": {"foot": [0, 0], "bend": [4.0, 6.0], "lamps": []}}), record(shadow={"apr": {"foot": [0, 0], "bend": [0, 0.4], "lamps": []}}),
                  record(shadow={"apr": {"foot": [0, 0], "bend": [0, 9.0], "lamps": [[0.1, 9.1]]}}), record(shadow={"jun": {"foot": [0, 0]}}), record(others=[["apr", 0.5, 0.5]])):
            self.assertTrue(L.problems(r), r)

    def test_none_in_deep_shade_says_why(self):
        deep, lit = ({"apr": {"way": 10.0, "shaded": 0.9}, "aug": {"way": 25.0, "shaded": s}} for s in (0.6, 0.2))
        bare = {"n": 1, "stands": "none", "note": ""}
        self.assertTrue(L.problems(bare, deep))
        self.assertFalse(L.problems({**bare, "note": "the next lamp's streak is plain in the same shade"}, deep))
        self.assertFalse(L.problems(bare, lit))

    def test_a_curved_column_slants(self):
        s = {"apr": {"foot": [0.4, 0.9], "bend": [-2.2, 9.1], "lamps": [[-3.4, 9.4]]}}
        self.assertTrue(L.problems(record(shadow=s)))
        self.assertFalse(L.problems(record(shadow=s, note="curved column")))

    def test_a_height_on_a_point_not_seen_is_rough(self):
        self.assertFalse(L.rough(record(by=["foot", "shadow"])))
        self.assertTrue(L.rough(record(by=["shadow"])))
        self.assertTrue(L.rough(record(by=["foot", "shadow"], note="the bend is a guess")))

    def test_an_older_flights_low_lamp_counts_as_not_told(self):
        self.assertTrue(L.uncertain(record(sure="low", by=["2024"])))
        self.assertFalse(L.uncertain(record(sure="medium", by=["2024"])))
        self.assertFalse(L.uncertain(record(sure="low", by=["lean"])))
        self.assertFalse(L.uncertain({"n": 1, "stands": "none"}))

    def test_a_place_read_again_in_shade_keeps_the_word_before(self):
        with tempfile.TemporaryDirectory() as out:
            os.makedirs(os.path.join(out, "read"))
            for who, batch, ns in (("R", 1, (1, 2, 3)), ("V", L.SHADE - 1, (3,)), ("V", L.SHADE, (1, 3))):
                word = "none" if who == "R" else "?"
                with open(os.path.join(out, "read", f"{who}-{batch:04d}.json"), "w", encoding="utf-8") as f:
                    json.dump({"reader": who, "batch": f"{batch:04d}", "lamps": [{"n": n, "stands": word, "others": []} for n in ns]}, f)
            plan = {"lamps": [{"n": n, "id": f"dtmp:{n}", "at": [50.0 * n, 0.0], "tier": 1, "track": 5.0, "kind": "lamp", "also": []} for n in (1, 2, 3)]}
            with mock.patch.object(L, "archive", lambda: [(0.0, 0.0, "pole", "dtmp:9")]):
                rows = L.by_lamp(plan, {}, out, log=lambda *a: None, ground=object())["lamps"]
        self.assertEqual([r["stands"] for r in rows], ["?", "none", "?"])
        self.assertEqual([r.get("was") for r in rows], ["none", None, "?"])      # (3: an earlier second look is the word before)

    def test_a_lamp_that_may_stand_on_a_level_below_is_not_gone(self):
        said = {1: "none", 2: "none", 3: "?", 4: "there", 5: ["off", 3.0, 0.0]}
        with tempfile.TemporaryDirectory() as out:
            os.makedirs(os.path.join(out, "read"))
            with open(os.path.join(out, "read", "R-0001.json"), "w", encoding="utf-8") as f:
                json.dump({"reader": "R", "batch": "0001", "lamps": [{"n": n, "stands": v, "others": [], "note": "bare road", "form": "top", "family": "street", "sure": "high",
                                                                                "by": ["foot"], "shadow": {}} for n, v in said.items()]}, f)
            with open(os.path.join(out, L.lamp_levels.FILE), "w", encoding="utf-8") as f:
                json.dump({str(n): ["deck", "OSM way 1: primary"] for n in (2, 3, 4, 5)}, f)
            plan = {"lamps": [{"n": n, "id": f"dtmp:{n}", "at": [50.0 * n, 0.0], "tier": 1, "track": 5.0, "kind": "lamp", "also": []} for n in said]}
            legend = {n: {"apr": {"way": 0.0, "shaded": 0.0}} for n in said}
            foot = L.place(L.panel([250.0, 0.0], 0.0), 3.0, 0.0)
            with mock.patch.object(L, "archive", lambda: [(*foot, "pole", "dtmp:9")]):
                rows = L.by_lamp(plan, legend, out, log=lambda *a: None, ground=object())["lamps"]
        self.assertEqual([r["stands"] for r in rows], ["none", "?", "?", "there", "?"])
        self.assertEqual(["level" in r for r in rows], [False, True, True, False, True])
        self.assertEqual(rows[1]["readers"], ["none"])      # (what was read stays)
        self.assertTrue(rows[1]["note"].startswith("not readable from above, under a bridge") and rows[1]["note"].endswith("bare road"))
        self.assertFalse({"is", "foot", "form"} & set(rows[4]))

    def test_a_new_lamp_beside_a_gone_one_is_not_the_archives(self):
        row = lambda i, stands, *said: {"id": i, "stands": stands, "readers": list(said)}  # noqa: E731
        rows = [row("a", "none", "none", "none"), row("b", "none", "none"), row("c", "none", "none", "there"), row("d", "?", "none", "none"), row("e", "there", "there", "there")]
        self.assertEqual([L.agreed_gone(r) for r in rows], [True, False, False, False, False])      # (d: the blind check or another level has it undecided)
        points = [(i, 0, "pole", k, "") for i, k in enumerate(("a", "a2", "b", "c", "d", "e", "f"))]
        self.assertEqual([p[3] for p in L.left(points, [{"id": "a", "also": ["a2"]}, {"id": "b", "also": []}], rows)], ["b", "c", "d", "e", "f"])

    def test_the_third_readers_word_settles_a_lamp_gone_for_one(self):
        states = {1: "gone", 2: "stands", 3: "?", 4: "no tiles", 5: "gone"}
        with tempfile.TemporaryDirectory() as out:
            os.makedirs(os.path.join(out, "read"))
            for who, word in (("R", "none"), ("T", "there")):
                with open(os.path.join(out, "read", f"{who}-0001.json"), "w", encoding="utf-8") as f:
                    json.dump({"reader": who, "batch": "0001", "lamps": [record(n, stands=word, others=[["apr", 3.0, 0.0]] if who == "T" and n == 5 else [], shadow={}, note=who)
                                                                          for n in states]}, f)
            foot = L.place(L.panel([250.0, 0.0], 0.0), 3.0, 0.4)
            with open(os.path.join(out, "final.json"), "w", encoding="utf-8") as f:
                json.dump([{"n": n, "state": s, "why": "seen", **({"aside": foot, "aside_list": L.UNLISTED} if n in (1, 5) else {})} for n, s in states.items()], f)
            plan = {"lamps": [{"n": n, "id": f"dtmp:{n}", "at": [50.0 * n, 0.0], "tier": 1, "track": 5.0, "kind": "lamp", "also": []} for n in states]}
            with mock.patch.object(L, "archive", lambda: [(9000.0, 0.0, "pole", "dtmp:9")]):
                rows = L.by_lamp(plan, {n: {"apr": {"way": 0.0, "shaded": 0.0}} for n in states}, out, log=lambda *a: None, ground=object())["lamps"]
        self.assertEqual([r["stands"] for r in rows], ["none", "there", "?", "?", "none"])
        self.assertEqual([L.agreed_gone(r) for r in rows], [True, False, False, False, True])
        self.assertEqual([r["readers"] for r in rows], [["none", "there"]] * 5)      # (what was read stays)
        self.assertEqual([(rows[k]["beside"]["readers"]) for k in (0, 4)], [1, 2])      # (another reader saw the one beside the fifth too)
        self.assertNotIn("beside", rows[1])

    def test_a_lamp_near_one_off_its_point_is_marked(self):
        rows = [{"id": "a", "at": [0, 0], "stands": "there"}, {"id": "b", "at": [4, 0], "stands": ["off", 1, 1], "foot": [1.5, 0]}, {"id": "c", "at": [1, 1], "stands": "none"},
                {"id": "d", "at": [20, 0], "stands": "there"}, {"id": "e", "at": [21, 0], "stands": "there"}]
        self.assertEqual(L.paired(rows), 1)
        self.assertEqual([r.get("pair") for r in rows], ["b", "a", None, None, None])

    def test_two_readers(self):
        legends = {n: {"apr": {"way": 10.0}} for n in (1, 2, 3)}
        n, words, off = L.agree({1: record(1), 2: record(2), 3: {"n": 3, "stands": "none"}}, {1: record(1), 2: record(2, form="top"), 3: record(3)}, legends, log=lambda *_: None)
        self.assertEqual((n["lamps"], n["stands the same"], n["form: both tell"], n["form: the same"]), (3, 2, 2, 1))
        self.assertEqual(words["none / there"], 1)
        self.assertEqual(off["height, two readers"], [0.0, 0.0])


if __name__ == "__main__":
    unittest.main()
