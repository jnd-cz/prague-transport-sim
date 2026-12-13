# SPDX-License-Identifier: AGPL-3.0-or-later
"""The route's radius and cant built offline (tools/cant.py, #478): python -I tools/test_cant.py."""
import math
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import cant as C  # noqa: E402
from route import Route  # noqa: E402


def arc_route(r=50.0, side=1):
    """A straight of 400 m, a quarter turn of radius r (left for side 1), a straight of 400 m, points every metre."""
    pts = [(float(x), 0.0) for x in range(0, 401)]
    t = 1 / r
    while t < math.pi / 2:
        pts.append((400 + r * math.sin(t), side * (r - r * math.cos(t))))
        t += 1 / r
    pts += [(400.0 + r, side * (r + y)) for y in range(0, 401)]
    return Route(pts), 400, 400 + r * math.pi / 2


class Cant(unittest.TestCase):
    def test_the_design_speed_with_full_cant(self):
        # the speed a dedicated curve's cant is laid out for, in 5 km/h (src/route.js until #478)
        self.assertEqual(C.design_speed(0, True, 54), 30)
        self.assertEqual(C.design_speed(0, False, 1000), 50)
        self.assertEqual(C.design_speed(40, True, 1000), 40)

    def test_the_radius_reads_the_curve(self):
        rt, a, b = arc_route(50)
        k = C.curvature(rt)
        mid = round((a + b) / 2)
        self.assertAlmostEqual(1 / (k[mid] / C.K), 50, delta=0.5)
        self.assertEqual(k[100], 0)   # straight
        self.assertEqual(len(k), math.ceil(rt.length) + 1)

    def test_banked_on_dedicated_track_only_away_from_stops_and_ends(self):
        rt, a, b = arc_route(50)
        n = math.ceil(rt.length / 5) + 1
        mid = (a + b) / 2
        on = C.cant(rt, {"step": 5, "osm": [0] * n, "dedicated": [1] * n}, [])
        self.assertGreater(on[round(mid / 2)], 0.05)            # left turn: + (the left rail lower)
        self.assertLessEqual(max(abs(v) for v in on), C.CANT_MAX + 1e-6)
        right = C.cant(arc_route(50, -1)[0], {"step": 5, "osm": [0] * n, "dedicated": [1] * n}, [])
        self.assertLess(right[round(mid / 2)], -0.05)
        street = C.cant(rt, {"step": 5, "osm": [0] * n, "dedicated": [0] * n}, [])
        self.assertEqual(max(map(abs, street)), 0)
        stop = C.cant(rt, {"step": 5, "osm": [0] * n, "dedicated": [1] * n}, [(mid - 10, mid + 10)])
        self.assertAlmostEqual(stop[round(mid / 2)], 0, places=6)   # level at the platform
        # the ramp: at most CANT_MAX per 30 m (before the ±6 m smoothing a little steeper at its corners)
        steep = max(abs(on[i + 1] - on[i]) for i in range(len(on) - 1)) / C.STEP
        self.assertLessEqual(steep, C.CANT_MAX / 30 + 1e-6)

    def test_build_writes_both_paths(self):
        rt, _, _ = arc_route(50)
        data = {"path": [list(p) for p in rt.p], "pathBack": [list(p) for p in reversed(rt.p)],
                "stops": [{"s": 10.0}], "speed": None}
        cant, curv = C.build(data)
        self.assertEqual(cant["step"], C.STEP)
        self.assertEqual(set(curv), {"step", "unit", "path", "pathBack"})
        self.assertEqual(len(curv["path"]), len(curv["pathBack"]))



class GraphCurvature(unittest.TestCase):
    """The curvature of the city's track graph (data/city.curvature.json, #715): every metre of every edge, reading on
    near a node into the edge it passes into most nearly straight."""

    def graph(self, arc_r):
        # edge 0: 100 m straight along x to the node at (100, 0); edge 1: a 90° arc of radius arc_r on from there;
        # edge 2: a straight leg from the same node at 45° (the switch's other way, less straight on than the arc's start)
        arc = [(100 + arc_r * math.sin(a), arc_r - arc_r * math.cos(a)) for a in [math.pi / 2 * k / 60 for k in range(61)]]
        leg = [(100 + k * math.cos(math.pi / 4), k * math.sin(math.pi / 4)) for k in range(0, 41, 2)]
        flat = lambda pts: [round(pts[0][0] * 1000), round(pts[0][1] * 1000)] + [v for a, b in zip(pts, pts[1:]) for v in (  # noqa: E731
            round(b[0] * 1000) - round(a[0] * 1000), round(b[1] * 1000) - round(a[1] * 1000))]
        straight = [(float(x), 0.0) for x in range(0, 101, 10)]
        return {"edges": {"a": [0, 1, 1], "b": [1, 2, 3], "xy": [flat(straight), flat(arc), flat(leg)]},
                "passes": [0, 1, 1, 0, 0, 1, 2, 0]}

    def test_every_metre_from_the_first_node(self):
        c = C.graph_curvature(self.graph(100.0))
        self.assertEqual(len(c[0]), 101)
        self.assertEqual(c[0][50], 0)  # (straight, 50 m from the node)
        mid = len(c[1]) // 2
        self.assertAlmostEqual(C.K / c[1][mid], 100.0, delta=1.0)  # (the arc's own radius)

    def test_near_a_node_the_heading_reads_on_into_the_straightest_pass(self):
        c = C.graph_curvature(self.graph(100.0))
        # (2 m before the node the 16 m reading reaches 6 m into the arc, the straighter way on, not into the 45° leg)
        r = C.K / c[0][98]
        self.assertGreater(r, 200.0)
        self.assertLess(r, 2000.0)

    def test_the_heading_reads_on_through_a_short_edge_and_past_a_dead_end(self):
        # (#1268: the reading stopped with the first edge, and a chord past its last point read 90 degrees: R 10.2 m on
        # the straight past Okrouhlická's fork, where 0.6 m edge 1658 lies between two straights) edges 0, 1, 2 one
        # straight along x: 0 to 100, a 0.6 m edge, then 100.6 to 200.6, its far end a dead end
        flat = lambda pts: [round(pts[0][0] * 1000), round(pts[0][1] * 1000)] + [v for a, b in zip(pts, pts[1:]) for v in (  # noqa: E731
            round(b[0] * 1000) - round(a[0] * 1000), round(b[1] * 1000) - round(a[1] * 1000))]
        g = {"edges": {"a": [0, 1, 2], "b": [1, 2, 3],
                       "xy": [flat([(float(x), 0.0) for x in range(0, 101, 10)]), flat([(100.0, 0.0), (100.6, 0.0)]),
                              flat([(100.6 + x, 0.0) for x in range(0, 101, 10)])]},
             "passes": [0, 1, 1, 0, 1, 1, 2, 0]}
        c = C.graph_curvature(g)
        self.assertEqual(c[0][-3:], [0, 0, 0])   # (it read 10.2 m)
        self.assertEqual(c[2][:3], [0, 0, 0])
        self.assertEqual(c[2][-3:], [0, 0, 0])   # (the dead end)
        self.assertEqual(c[0][:3], [0, 0, 0])


if __name__ == "__main__":
    unittest.main()
