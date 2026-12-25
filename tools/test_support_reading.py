# SPDX-License-Identifier: AGPL-3.0-or-later
"""The overhead line's supports read from the orthophoto (tools/support_reading.py, #1511): the sun, the shadow's ray, a
picture's frame, the rules a record is held to, two readers against each other, the readings by place and the build against
them. python -P -E tools/test_support_reading.py."""
import json
import math
import os
import sys
import tempfile
import unittest

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # (python -P leaves it out)
import support_reading as S  # noqa: E402


class Ground:
    """A photo of grey ground with one mast's shadow: from (x, y) towards `azimuth`, 8 m long and 0.3 m wide."""

    def __init__(self, x, y, azimuth):
        a = math.radians(azimuth)
        self.x, self.y, self.ux, self.uy = x, y, math.sin(a), math.cos(a)

    def at(self, X, Y):
        dx, dy = X - self.x, Y - self.y
        along, aside = dx * self.ux + dy * self.uy, dx * self.uy - dy * self.ux
        dark = (along >= 0) & (along <= 8) & (np.abs(aside) <= 0.15)
        return np.repeat(np.where(dark, 40.0, 130.0)[..., None], 3, axis=-1).astype(np.float32)


def mast(i, u, v, **more):
    return {"id": i, "k": "mast", "at": [u, v], "hold": "arm", "by": ["foot", "shadow"], "sure": "high", "with": [], **more}


def record(n=1, supports=(), **more):
    return {"n": n, "q": "clear", "why": "", "supports": list(supports), "loose": [], "build": {}, "withdrawn": [], "note": "", **more}


class Sun(unittest.TestCase):
    def test_height_at_noon_and_aside_of_it(self):
        self.assertAlmostEqual(S.sun_height(0), 90 - S.LATITUDE + 6.6, delta=0.5)    # (7 April: the sun 6.6 degrees north of the equator)
        self.assertLess(S.sun_height(25), S.sun_height(5))
        self.assertAlmostEqual(S.sun_height(25), S.sun_height(-25), places=6)

    def test_shadow_length(self):
        self.assertAlmostEqual(S.shadow_length(0), 8.5 / math.tan(math.radians(S.sun_height(0))), places=6)

    def test_ray_finds_the_foot(self):
        ray = S.Ray(Ground(100.0, 50.0, 16.0))
        self.assertGreater(ray.at(100.0, 50.0, 16.0), 0.8)
        self.assertLess(ray.at(103.0, 50.0, 16.0), 0.1)
        self.assertLess(ray.at(100.0, 50.0, 60.0), 0.1)
        m, x, y = ray.best(100.6, 50.0, 16.0)
        self.assertGreater(m, S.SUN_CLEAR)
        aside = (x - 100) * math.cos(math.radians(16)) - (y - 50) * math.sin(math.radians(16))
        self.assertLess(abs(aside), 0.2)

    def test_the_way_is_the_near_poles(self):
        s = S.Shadows([[i, 0, 10] for i in range(20)] + [[5000 + i, 0, -20] for i in range(20)])
        self.assertEqual((s.way(3, 5), s.way(5003, 5)), (10.0, -20.0))


class Frame(unittest.TestCase):
    def test_there_and_back(self):
        v = S.View(1000.0, -500.0, 0.6, 0.8)
        for u, w in ((0, 0), (27, 0), (54, -22), (10.5, 13.25)):
            x, y = v.place(u, w)
            back = v.uv(x, y)
            self.assertAlmostEqual(back[0], u, places=6)
            self.assertAlmostEqual(back[1], w, places=6)
        self.assertEqual(v.place(27, 0), (1000.0, -500.0))
        self.assertGreater(v.place(27, 10)[1], -500.0)       # (up the picture is left of the way)

    def test_a_direction_on_it(self):
        r, up = S.View(0, 0, 1.0, 0.0).turned(0)     # (the way runs east: north is up)
        self.assertAlmostEqual(r, 0.0, places=6)
        self.assertAlmostEqual(up, 1.0, places=6)

    def test_every_tile_under_a_picture_is_asked_for(self):
        asked = []

        class Photo:
            def has(self, i, j):
                return (i, j) == (0, 0)

            def download(self, i, j):
                asked.append((i, j))
                return self.gives

            def path(self, i, j):
                return __file__

            gives = True
        plan = {"pictures": [{"n": 1, "at": [100.0, 100.0], "heading": [1.0, 0.0]}]}     # (it lies on a corner of four tiles)
        self.assertEqual(S.tiles(plan, photo=Photo(), log=lambda *_: None), 0)
        self.assertEqual(sorted(asked), [(0, 1), (1, 0), (1, 1)])
        Photo.gives = False       # (one that is not given ends it)
        self.assertEqual((S.tiles(plan, photo=Photo(), log=lambda *_: None), len(asked)), (3, 4))


class Rules(unittest.TestCase):
    def test_a_good_record(self):
        gate = {"id": 2, "k": "gate", "at": [20, 6], "to": [20, -5], "hold": "beam", "by": ["foot"], "sure": "medium"}
        r = record(supports=[mast(1, 5, 4), gate], build={"1": "there", "2": ["off", 20.0, 6.0], "3": "none", "4": "?"})
        self.assertEqual(S.problems(r, {"1", "2", "3", "4"}), [])
        self.assertEqual(S.problems({**r, "build": {}}), [])

    def test_what_is_wrong(self):
        bad = {"why": record(q="partly"), "unreadable": record(q="unreadable", why="crowns", supports=[mast(1, 5, 4)]),
               "`to`": record(supports=[mast(1, 5, 4, to=[5, 0])]), "`low`": record(supports=[mast(1, 5, 4, by=["wire"])]),
               "id of its own": record(supports=[mast(1, 5, 4), mast(1, 25, 4)]), "one support?": record(supports=[mast(1, 5, 4), mast(2, 5.2, 4)]),
               "[u, v] on the picture": record(supports=[mast(1, 60, 4)]), "loose": record(loose=[[1, 2, 3]]),
               "nodes": record(nodes=[[20, 4, "sure"]])}
        for says, r in bad.items():
            self.assertTrue(any(says in x for x in S.problems(r)), says)

    def test_every_built_one_is_judged(self):
        got = S.problems(record(build={"1": "there", "9": "none"}), {"1", "2"})
        self.assertTrue(any("missing ['2'], unknown ['9']" in x for x in got))
        self.assertTrue(S.problems(record(build={"1": "yes"}), {"1"}))


class Two(unittest.TestCase):
    def test_pairs_use_each_once(self):
        self.assertEqual([(i, j) for i, j, _ in S.pairs([(0, 0), (1, 0)], [(0.9, 0), (5, 5)], 1.5)], [(1, 0)])

    def test_agree(self):
        a = {1: record(supports=[mast(1, 5, 4), mast(2, 30, 4)], build={"1": "none"})}
        b = {1: record(supports=[mast(1, 5.3, 4, hold="span"), mast(2, 45, 4)], build={"1": ["off", 5, 4]})}
        n, off, told = S.agree(a, b, log=lambda *_: None)
        self.assertEqual((n["both: mast"], n["... holding the same"], n["one alone: mast, high"]), (1, 0, 2))
        self.assertAlmostEqual(off["mast"][0], 0.3)
        self.assertEqual(dict(told), {"none / off": 1})

    def test_withdrawn_ones_do_not_stand(self):
        self.assertEqual([s["id"] for s in S.stands(record(supports=[mast(1, 5, 4), mast(2, 30, 4)], withdrawn=[2]))], [1])

    def test_settled(self):
        sups = S.settled([("A", record(supports=[mast(1, 5, 4)])),
                          ("B", record(supports=[mast(1, 5.5, 4), mast(2, 30, 4, by=["foot", "august"])]))])
        self.assertEqual([(s["at"], who, of, second) for s, who, of, second in sups], [([5, 4], ["A", "B"], 2, False), ([30, 4], ["B"], 2, True)])

    def test_a_sources_pole_goes_on_nobodys_none(self):
        self.assertEqual(S.of_a_source("none", None), {"said": "none", "mark": "to look at"})
        self.assertEqual(S.of_a_source(None, None), {"said": "at odds", "mark": "to look at"})
        self.assertEqual(S.of_a_source("off", {"is": "there", "note": "a deck"}), {"said": "off", "mark": "there", "note": "a deck"})

    def test_whose_places_count(self):
        self.assertEqual([S.firm(*q, {7}) for q in (("A", 6), ("A", 7), ("E", 7), ("B", 6))], [True, False, True, False])


class Vote(unittest.TestCase):
    """What the readers' words say of a mark at (0, 0), the shadows falling north."""

    def told(self, *said):
        rows = []
        for w in said:
            w = (w,) if isinstance(w, str) else w
            rows.append({"word": w[0], "edge": w[1] if len(w) > 1 else 10.0, "at": w[2] if len(w) > 2 else None, "backed": w[3] if len(w) > 3 else True})
        return S.verdict(rows, (0.0, 0.0), 0.0, False)

    def test_there_against_not_there(self):
        self.assertEqual([self.told(*w)[0] for w in (["?"], ["?", "none"], ["none", "there"], ["there", "there", "none"], [])], ["?", "none", None, "there", "?"])

    def test_the_tolerance_comes_first(self):
        self.assertEqual(self.told(("off", 10, [1.0, 0.0]), "there"), ("there", None))
        self.assertEqual(self.told(("off", 10, [0.0, 2.0])), ("there", None))      # (along the shadow)
        self.assertEqual(self.told(("off", 10, [2.0, 0.0]))[0], "off")

    def test_none_and_off_are_not_rivals(self):
        self.assertEqual(self.told("none", ("off", 10, [3.0, 0.0])), ("off", [3.0, 0.0]))
        self.assertEqual(self.told("none", ("off", 10, [3.0, 0.0]), "there")[0], "off")

    def test_none_at_the_edge_says_nothing(self):
        self.assertEqual(self.told(("none", 1.4)), ("?", None))
        self.assertEqual(self.told(("none", 1.4), "there"), ("there", None))
        self.assertEqual(self.told(("none", 1.5)), ("none", None))

    def test_a_place_needs_the_inside_or_a_second_word(self):
        self.assertEqual(self.told(("off", 3, [3.0, 0.0])), ("off", None))
        self.assertEqual(self.told(("off", 3, [3.0, 0.0]), ("off", 2, [3.5, 0.0])), ("off", [3.0, 0.0]))
        self.assertEqual(self.told(("off", 3, [3.0, 0.0]), ("off", 2, [-3.0, 0.0])), ("off", None))

    def test_a_place_nobody_backs_is_no_word(self):
        self.assertEqual(self.told(("off", 10, [3.0, 0.0], False)), ("?", None))
        self.assertEqual(self.told(("off", 10, [3.0, 0.0], False), "there"), ("there", None))


class Places(unittest.TestCase):
    def test_one_support_on_two_pictures(self):
        rows = [{"at": [10.0, 10.0], "pictures": [1], "read": [1, 1]}, {"at": [10.9, 10.0], "pictures": [2], "read": [2, 2]},
                {"at": [10.9, 10.4], "pictures": [1], "read": [1, 1]}]
        got = S.together(rows)
        self.assertEqual([(r["pictures"], r["read"]) for r in got], [([1, 2], [3, 3]), ([1], [1, 1])])

    def test_displaced(self):
        # shadows to the north: a metre or two along them is a reading's own error, aside of them it is not
        self.assertEqual([S.displaced(*d, 0.0, deck) for d, deck in (((0, 2), False), ((2, 0), False), ((0, 3), False), ((2, 2), True), ((3, 3), True))],
                         [False, True, True, False, True])

    def test_table_by_line(self):
        rows = S.table({"lines": {"22": {"there": 3, "none": 1, "off": 1, "none or off, rule's": 2, "placed, rule's": 1, "bare": 1, "none or off, source's": 1, "another post": 1, "?": 1, "to look at": 1, "wall": 5, "not on a picture": 4}, "no line": {"missing": 2, "missing, archive": 1}, "3": {"off": 1, "none or off, rule's": 1}}}).splitlines()
        self.assertEqual([x.split(" | ")[0] for x in rows[2:]], ["| 3", "| 22", "| no line"])
        self.assertEqual(rows[3], "| 22 | 13 | 9 | 3 | 2 | 1 | 1 | 1 | 2 | 0 | 0 |")
        self.assertEqual(rows[4], "| no line | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 2 | 1 |")

    def test_walls_are_not_read(self):
        wall = {"id": 3, "k": "wall", "at": [20, 9], "hold": "span", "by": ["wire"], "sure": "high"}
        self.assertEqual([s["id"] for s in S.stands(record(supports=[mast(1, 5, 4), wall]))], [1])
        self.assertTrue(S.problems(record(supports=[wall])))

    def test_packed_and_back(self):
        with tempfile.TemporaryDirectory() as d:
            out, raw, back = (os.path.join(d, k) for k in ("out", "raw", "back"))
            S.save(os.path.join(out, "read", "A-001.json"), {"reader": "A", "batch": "001", "pictures": [record(7)]})
            S.save(os.path.join(out, "plan.json"), {"pictures": [{"n": 7}]})
            S.save(os.path.join(out, "0007.json"), {"n": 7, "build": {}})
            S.squeezed(os.path.join(raw, "readers.json.gz"), {"read": {"A-001.json": S.load(os.path.join(out, "read", "A-001.json"))},
                       "legend": {"7": S.load(os.path.join(out, "0007.json"))}, "files": {"plan.json": S.load(os.path.join(out, "plan.json"))}})
            S.unpack(back, raw, log=lambda *_: None)
            for name in ("read/A-001.json", "0007.json", "plan.json"):
                with open(os.path.join(out, name), encoding="utf-8") as f, open(os.path.join(back, name), encoding="utf-8") as g:
                    self.assertEqual(json.load(f), json.load(g))
            self.assertEqual(S.reader("A", back)[7]["q"], "clear")


if __name__ == "__main__":
    unittest.main()
