# SPDX-License-Identifier: AGPL-3.0-or-later
"""tools/junction_paths.py: a path over a kerb, an island or a platform is found, one beside it is not, and a shape no car
drives is told from a turn (#1505).

    python -P -E tools/test_junction_paths.py
"""
import contextlib
import io
import json
import os
import sys
import tempfile
import unittest
from unittest import mock

import numpy as np
import shapely

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import junction_paths as jp  # noqa: E402


class Ground:
    """A road 40 m square with a sidewalk south of y = -10 and an island by its middle; nothing surveyed east of x = 20."""

    def at(self, x, y):
        out = np.where(y < -10, 2, 1)
        return np.where((np.abs(x) < 2) & (np.abs(y) < 1), 0, out).astype(np.uint8)

    def covers(self, x, y):
        return x < 20


def line(*p):
    return np.asarray(p, float)


def arc(r, a, b, n=40):
    t = np.radians(np.linspace(a, b, n))
    return np.stack([r * np.cos(t), r * np.sin(t)], axis=1)


class Paths(unittest.TestCase):
    def faults(self, q, **kw):
        got, seen = jp.check([q], Ground(), **kw)
        self.assertEqual(seen, [0])
        return set(got.get(0, ()))

    def test_beside_everything(self):
        self.assertEqual(self.faults(line((-15, 5), (15, 5))), set())

    def test_the_middle_over_an_island(self):
        self.assertEqual(self.faults(line((-15, 0), (15, 0))), {"middle over an island or green"})

    def test_a_track_body_is_no_island(self):
        track = shapely.STRtree([shapely.LineString([(0, -20), (0, 20)])])
        self.assertEqual(self.faults(line((-15, 0), (15, 0)), tracks=track), set())

    def test_a_cars_side_over_a_kerb(self):
        self.assertEqual(self.faults(line((-15, -9.5), (15, -9.5))), {"side over a sidewalk"})
        self.assertEqual(self.faults(line((-15, -9.3), (15, -9.3))), set())     # (0.7 m from it: close, and no wheel on it)

    def test_a_bridges_end_and_the_corner_before_it(self):
        class Bridge(Ground):
            def at(self, x, y):
                return np.where(y > 20, 0, super().at(x, y)).astype(np.uint8)     # (the deck: nobody surveyed it)
        got, seen = jp.check([line((-15, -16), (-15, 26))], Bridge())
        self.assertEqual((set(got[0]), seen), ({"middle over a sidewalk"}, [0]))

    def test_a_stop_raised_in_the_roadway(self):
        self.assertEqual(self.faults(line((-15, 5), (15, 5)), platforms=[shapely.box(-3, 4, 3, 6)]), set())

    def test_a_platform(self):
        self.assertEqual(self.faults(line((-15, 0), (15, 0)), platforms=[shapely.box(-2, -1, 2, 1)]),
                         {"over a stop's platform", "middle over an island or green"})

    def test_a_lane_that_ends_off_the_road_is_its_lanes_fault(self):
        self.assertEqual(self.faults(line((-15, -10.4), (-15, 5))), {"lane's end off the road"})

    def test_off_the_survey_is_not_looked_at(self):
        got, seen = jp.check([line((0, 5), (30, 5)), None], Ground())
        self.assertEqual((got, seen), ({}, []))

    def test_where_nobody_surveyed_nothing_is_said(self):
        class Bare(Ground):
            def at(self, x, y):
                return np.where(np.abs(x) < 4, 1, 0).astype(np.uint8)     # (a corridor of road, and nothing known beside it)
        got, seen = jp.check([line((0, -15), (0, 15)), line((0, 5), (15, 5)), line((-15, 5), (15, 5))], Bare())
        self.assertEqual((got, seen), ({}, [0]))

    def test_a_path_that_begins_on_a_sidewalk_is_looked_at(self):
        self.assertEqual(self.faults(line((-15, -16), (-15, 5))), {"middle over a sidewalk", "lane's end off the road"})

    def test_shapes(self):
        self.assertEqual(self.faults(line((-10, 3), (0, 3), (0, 14))), {"kink"})
        self.assertEqual(self.faults(arc(8, 0, 90) + 5), set())          # (a turn)
        x = np.linspace(-12, 12, 60)
        self.assertIn("s-bend", self.faults(np.stack([x, 5 + 3 * np.tanh(x / 3)], axis=1)))

    def test_the_least_radius(self):
        self.assertAlmostEqual(jp.sharpest(arc(6, 0, 90)), 6, delta=0.2)
        self.assertGreater(jp.sharpest(line((0, 0), (20, 0))), 1e3)

    def test_a_shift_over_one_lane_is_no_s_bend(self):
        x = np.linspace(-15, 15, 60)
        self.assertEqual(self.faults(np.stack([x, 6 + 1.6 * np.tanh(x / 8)], axis=1)), set())


class WayRound(unittest.TestCase):
    def way(self, p0, p1, h0=(1, 0), h1=(1, 0)):
        import city_lanes as cl
        kn = jp.way_round(*(np.asarray(v, float) for v in (p0, h0, p1, h1)), Ground())
        return kn, cl.knotted(kn, 12)

    def test_round_an_island(self):
        kn, q = self.way((-15, 0), (15, 0))
        self.assertEqual(jp.check([q], Ground())[0], {})
        np.testing.assert_allclose((q[0], q[-1]), ((-15, 0), (15, 0)), atol=1e-6)
        self.assertLess(np.abs(q[:, 1]).max(), 3.5)              # (by its side, no further off than it must)
        self.assertLess(jp.swings(q), np.radians(120))
        self.assertIsNone(kn[0][1])
        self.assertIsNone(kn[-1][2])

    def test_its_ends_keep_the_lanes_headings(self):
        _, q = self.way((-15, 0), (5, 12), h1=(0, 1))
        a, b = q[1] - q[0], q[-1] - q[-2]
        self.assertGreater(a[0] / np.hypot(*a), 0.98)
        self.assertGreater(b[1] / np.hypot(*b), 0.98)

    def test_a_free_way_is_straight(self):
        _, q = self.way((-15, 6), (15, 6))
        self.assertLess(np.abs(q[:, 1] - 6).max(), 0.3)

    def test_the_way_keeps_off_the_kerb_and_goes_far_round_a_block(self):
        rows = np.arange(12)[:, None] * jp.GRID + 0.5
        D = np.minimum(rows, rows[::-1]) * np.ones((1, 80))       # (a road 6.5 m wide, its kerbs along the first and last row)
        self.assertGreater(D[tuple(jp.cheapest(D, (0, 0), (0, 79))[40])], 1.4)
        D = np.full((40, 30), 9.0)
        D[:36, 14:18] = 0                                         # (a block 2 m thick, its end 18 m off)
        self.assertGreater(jp.cheapest(D, (2, 0), (2, 29))[:, 0].max(), 35)

    def test_a_track_s_body_is_ground_a_car_may_cross(self):
        import shapely
        track = shapely.STRtree([shapely.LineString([(-20, 0), (20, 0)])])

        class Bed(Ground):
            def at(self, x, y):
                return np.where(np.abs(y) < 4, 0, 1).astype(np.uint8)
        off = [(jp.field(Bed(), t, -10, -10, 40, 40)[:, 20] <= 0).sum() * jp.GRID for t in (None, track)]
        self.assertEqual(off[0], 8)
        self.assertAlmostEqual(off[1], 8 - 2 * jp.BODY, delta=1)


class Tally(unittest.TestCase):
    def test_per_line(self):
        n = jp.tally({0: {"kink": (1, 2)}, 1: {"side over a sidewalk": (3, 4)}}, [0, 1, 2], {0: 7, 1: 8, 2: 9}, {7: ["9"], 8: ["9", "22"], 9: []})
        self.assertEqual(n["all junctions"]["paths"], 3)
        self.assertEqual(n["junctions on the tram network"]["paths"], 2)
        self.assertEqual((n["per line"]["9"]["with an obstacle's fault"], n["per line"]["9"]["kink"], n["per line"]["22"]["kink"]), (1, 1, 0))
        self.assertEqual(n["places on the tram network, the first of each"]["kink"], [[0, 1, 2]])


def scope(paths, over):
    return {"paths": paths, "with an obstacle's fault": over}


class Gain(unittest.TestCase):
    """The check that the paths led off the kerbs stay off them."""

    def rose(self, now, before):
        same = scope(10, 1)
        return jp.rose({"all junctions": now, "junctions on the tram network": same}, {"all junctions": before, "junctions on the tram network": same})

    def test_more_paths_over_a_kerb_fail(self):
        self.assertEqual(len(self.rose(scope(100, 11), scope(100, 10))), 1)
        self.assertIn("11 of 100", self.rose(scope(100, 11), scope(100, 10))[0])
        self.assertEqual(self.rose(scope(100, 10), scope(100, 10)), [])
        self.assertEqual(self.rose(scope(100, 9), scope(100, 10)), [])

    def test_a_city_grown_by_streets_as_good_as_the_old_does_not(self):
        self.assertEqual(self.rose(scope(120, 11), scope(100, 10)), [])
        self.assertEqual(len(self.rose(scope(120, 13), scope(100, 10))), 1)
        self.assertEqual(self.rose(scope(50, 9), scope(100, 10)), [])      # (fewer paths, and fewer over a kerb)

    def test_the_tram_network_s_junctions_are_looked_at_by_themselves(self):
        now = {"all junctions": scope(100, 5), "junctions on the tram network": scope(20, 4)}
        before = {"all junctions": scope(100, 9), "junctions on the tram network": scope(20, 3)}
        self.assertEqual([t.split(":")[0] for t in jp.rose(now, before)], ["junctions on the tram network"])

    def test_path_by_path(self):
        lanes = {k: [0, 1] for k in ("edge", "dir", "i", "from", "to", "off")}

        def of(lines, faults):
            return {"lanes": lanes, "pairs": [(0, 1)] * len(lines), "ends": [(1, 0)] * len(lines), "lines": lines, "faults": faults}
        straight, bent = line((0, 0), (10, 0)), line((0, 0), (5, 4), (10, 0))
        before = of([straight, straight, straight, None], {0: {"middle over a sidewalk": (5, 0)}})
        now = of([bent, straight, bent, None], {2: {"side over a sidewalk": (5, 4), "kink": (5, 4)}})
        got = jp.moved(now, before)
        self.assertEqual((got["paths drawn otherwise"], got["off every kerb and island now"], got["over one now, not before"],
                          dict(got["a shape no car drives now, not before"]), got["longer by a tenth"], got["ways back drawn otherwise"]),
                         (2, 1, [2], {"kink": [2]}, [0, 2], []))
        self.assertIsNone(jp.moved({**now, "lanes": {**lanes, "to": [0, 2]}}, before))

    def test_how_far_a_path_runs_over_an_island(self):
        far = {}
        jp.check([line((-15, 0), (15, 0)), line((-15, 5), (15, 5))], Ground(), metres=far)
        self.assertEqual(list(far), [0])
        for k in ("middle", "longest"):
            self.assertAlmostEqual(far[0][k], 4.0, delta=0.6)
        self.assertAlmostEqual(far[0]["side"], 8.0, delta=1.2)       # (both sides)

    def test_a_file_s_paths_are_drawn_as_the_build_checked_them(self):
        """A lane east to the origin and one north from (6, 6): the path between them, plain and by one knot."""
        R = {"edges": {"xy": [[-20000, 0, 20000, 0], [6000, 6000, 0, 20000]]}}
        C = {"lanes": {"edge": [0, 1], "dir": [1, 1], "i": [0, 0], "kind": [0, 0], "off": [0, 0], "w": [300, 300], "from": [0, 0], "to": [2000, 2000], "on": {}},
             "connectors": {"a": [0, 0], "b": [1, 1], "c": [33, 0, 0, -33, 1, 20, 0, 0, -20, 1], "k": [[1, 500, 100, 10, 10, 10, 10]]},
             "joins": {"a": [], "b": [], "c": []}, "stops": [], "group": [], "groups": []}
        pairs, ends, (plain, by) = jp.drawn(C, R)
        self.assertEqual((pairs, ends), ([(0, 1), (0, 1)], [(1, 0), (1, 0)]))
        for q in (plain, by):
            np.testing.assert_allclose((q[0], q[-1]), ((0, 0), (6, 6)), atol=1e-6)
        self.assertTrue(np.allclose(np.hypot(plain[:, 0], plain[:, 1] - 6), 6, atol=0.05))
        self.assertLess(np.hypot(*(by - (5, 1)).T).min(), 1e-6)


class Command(unittest.TestCase):
    """What the command says by its exit code, on files made up."""

    def run_it(self, now, before):
        def of(n):
            t = {k: 0 for k in ("paths", "with an obstacle's fault", "with a shape's fault", *jp.KINDS)}
            return {"tally": {s: {**t, "paths": 10, "with an obstacle's fault": n} for s in jp.SCOPES}, "lanes": {k: [n] for k in ("edge", "dir", "i", "from", "to", "off")},
                    "pairs": [], "ends": [], "lines": [], "faults": {}, "metres": {}}
        got = iter((of(now), of(before)))
        with mock.patch.multiple(jp, opened=lambda what: (), on_the_ground=lambda: None, measured=lambda *a: next(got)), \
                contextlib.redirect_stdout(io.StringIO()) as out:
            return jp.main([]), out.getvalue()

    def test_it_fails_where_the_count_rises(self):
        code, said = self.run_it(3, 2)
        self.assertEqual((code, said.count("FAILED")), (1, 2))
        self.assertEqual(self.run_it(2, 2)[0], 0)
        self.assertEqual(self.run_it(1, 2)[0], 0)

    def test_what_it_cannot_measure_is_no_pass(self):
        with tempfile.TemporaryDirectory() as d:
            def put(roads, build, division):
                for n, x in (("lanes", {"roads": roads}), ("roads", {"build": build}), ("carriageway", {"roads": division})):
                    with open(os.path.join(d, f"city.{n}.json"), "w", encoding="utf-8") as f:
                        json.dump(x, f)
                return os.path.join(d, "city.lanes.json")
            self.assertEqual(len(jp.opened(put("a", "a", "a"))), 3)
            for told in (("b", "a", "a"), ("a", "a", "b")):
                with self.assertRaises(jp.Unmeasured), contextlib.redirect_stdout(io.StringIO()):
                    jp.opened(put(*told))
                with contextlib.redirect_stdout(io.StringIO()) as out:
                    self.assertEqual(jp.main([os.path.join(d, "city.lanes.json")]), 2)
                self.assertIn("NOT MEASURED", out.getvalue())


class City(unittest.TestCase):
    def test_no_more_paths_over_a_kerb_than_published(self):
        """data/city.lanes.json built anew here, not published yet, against main's published file."""
        import data_reference
        root = jp.ROOT
        path = os.path.join(root, "data", "city.lanes.json")
        try:    # (that of the commit this branch left main at too: a checkout from before main's last batch holds an older one.
            # Not HEAD's: a batch's own branch names the new file before main has it)
            told = {data_reference.manifest(root, ref)["files"]["city.lanes.json"]["sha256"]
                    for ref in ("origin/main", data_reference.git(root, "merge-base", "HEAD", "origin/main"))}
        except (ValueError, KeyError, OSError):
            self.skipTest("no published manifest of main here")
        if not os.path.exists(path) or data_reference.digest(path) in told:
            self.skipTest("data/city.lanes.json is a published one, or not here")
        self.assertEqual(jp.main([]), 0)


class Near(unittest.TestCase):
    def test_a_junction_by_a_route(self):
        rec = {"nodes": [0], "arms": [{"throat": (np.array([-5., 5.]), np.array([5., 5.]))}, {"throat": (np.array([-5., -5.]), np.array([5., -5.]))}]}
        routes = {"routes": [{"route": "9", "edges": [[0, 1]]}, {"route": "17", "edges": [[1, 1]]}]}
        tracks = {0: line((15, -50), (15, 50)), 1: line((40, -50), (40, 50))}
        (h, d, lines), = jp.near_lines([rec], [0, 0], routes, tracks)
        self.assertEqual((d, lines), (10.0, ["9"]))
        (h, d, lines), = jp.near_lines([rec], [0, 0], routes, tracks, {"tunnels": [[[0, 100]], []]})
        self.assertEqual((d, lines), (35.0, []))


if __name__ == "__main__":
    unittest.main()
