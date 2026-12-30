# SPDX-License-Identifier: AGPL-3.0-or-later
"""The sums of tools/bench/queue_trace.py (#556): python -I tools/test_queue_trace.py. The page's half
(tools/bench/queue_trace.js) reads a city run, so it is run with the tool itself."""
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "bench"))
import queue_trace as Q  # noqa: E402


def car(n, edge, why=None, wait=None, v=0.0, **more):
    return {"who": f"car{n}", "for": wait, "why": why, "v": v, "lane": {"id": 10 * edge, "edge": edge, "twin": None}, "conn": None, "next": None,
            "jBlock": None, "light": None, "born": {"t": 5.0, "at": [0, 0], "edge": 7, "lane": 70}, **more}


def second(*chain, circle=False, kind="car"):
    h = chain[-1]
    return {"why": "car", "chain": list(chain), "head": {"who": h["who"], "kind": kind, "why": h["why"], "length": len(chain) - 1, "circle": circle}}


def run(seconds, seed=1, held=None, cars=None):
    return {"seed": seed, "trip": "t", "minutes": 22, "stuck": None, "before": "Újezd", "held": held or {"car": float(len(seconds))},
            "own": [{"car": len(seconds)}], "seconds": seconds, "cars": cars or {}}


class Sums(unittest.TestCase):
    LIGHT = second(car(1, 3, "lead", "car2"), car(2, 4, "light", light="red"))
    FULL = second(car(1, 3, "lead", "car3"), car(3, 5, "junction", "car9", jBlock="exit full", next={"id": 60, "edge": 6, "twin": 61}))
    FREE = {"why": "signal", "chain": [], "head": None}

    def test_the_seconds_go_to_the_head_of_the_chain(self):
        got = Q.heads(run([self.LIGHT] * 3 + [self.FULL] * 2 + [self.FREE]))
        self.assertEqual([g[:3] for g in got], [(3, "car2", "light"), (2, "car3", "junction"), (1, "nothing on the track ahead", "signal")])
        self.assertIn("light red", got[0][3])
        for part in ("edge 5", "next lane 60 (edge 6)", "into a lane for both ways", "held at the junction by exit full"):
            self.assertIn(part, got[1][3])

    def test_a_circle_has_no_head_and_a_car_that_goes_is_moving(self):
        ring = second(car(1, 3, "lead", "car2"), car(2, 3, "junction", "car1"), circle=True)
        self.assertEqual(Q.heads(run([ring]))[0][1:4], ("a circle", "junction", "car1 > car2"))
        self.assertEqual(Q.heads(run([second(car(1, 3, v=2.0))]))[0][2], "moving")

    def test_by_edge_over_the_runs(self):
        self.assertEqual(Q.edges([run([self.LIGHT, self.FULL]), run([self.LIGHT, self.FREE]), {"seed": 3, "error": "x"}]), {(4, "light"): 2, (5, "junction"): 1})
        # (a head that stands and noted nothing is no moving one: city 22's on main, seed 3)
        self.assertEqual(Q.edges([run([second(car(1, 3, v=0.1)), second(car(1, 3, v=2.0))])]), {(3, "unknown"): 1, (3, "moving"): 1})

    def test_the_table_says_where_the_check_counted_otherwise(self):
        r = run([self.LIGHT] * 10)
        self.assertFalse(any("counted otherwise" in x for x in Q.said(r)))
        self.assertTrue(any("counted otherwise" in x for x in Q.said({**r, "own": [{"car": 30}]})))
        self.assertEqual(Q.said({"seed": 4, "error": "no"}), ["seed 4: no"])

    def test_where_two_drives_part(self):
        c = lambda t, e: {"t": t, "at": [t, e], "edge": e, "lane": e}   # noqa: E731
        a, b = run([self.LIGHT], cars={"1": c(0.0, 5), "2": c(40.0, 6), "3": c(50.0, 7)}), run([], cars={"8": c(0.0, 5), "9": c(45.0, 6)}, held={"car": 9.0})
        self.assertEqual(Q.parts(a, b), (40.0, [6], []))
        self.assertIsNone(Q.parts(a, a))
        rows = Q.compared({"runs": [a]}, {"runs": [b]})
        self.assertIn("40 s: a car on edge [6] here, none there", rows[1])
        self.assertEqual(rows[2].split()[:3], ["mean", "1.0", "9.0"])

    def test_seeds(self):
        self.assertEqual(Q.seeds_of("1-3,7"), [1, 2, 3, 7])


if __name__ == "__main__":
    unittest.main()
