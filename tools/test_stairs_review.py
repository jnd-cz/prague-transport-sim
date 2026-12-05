# SPDX-License-Identifier: AGPL-3.0-or-later
"""The stairs measured and picked for review (tools/stairs_review.py, #447): python -P -E tools/test_stairs_review.py."""
import json
from pathlib import Path
import shutil
import sys
import tempfile
import unittest

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import geo  # noqa: E402
import review_rule  # noqa: E402
import stairs_review as R  # noqa: E402

# one flight: 2 m wide, rising 3 m over 6 m (1:2)
FLIGHT = {"c": "stairs", "l": 0, "r": [[0, 0, 0], [2, 0, 0], [2, 6, 3], [0, 6, 3]]}
# a 4 m square whose outline goes up and down 3 m every 2 m: its triangles fold, steeper than 1:1
FOLD = {"c": "stairs", "l": 0, "r": [[10, 0, 0], [12, 0, 3], [14, 0, 0], [14, 4, 3], [12, 4, 0], [10, 4, 3]]}
OTHER = [{"c": "sidewalk", "l": 0, "r": [[20, 0, 1], [22, 0, 1], [22, 2, 1]]},
         {"c": "stairs", "l": 1, "r": [[30, 0, 0], [32, 0, 3], [32, 2, 0]]},       # (level 1)
         {"c": "stairs", "l": 0, "r": [[40, 0, 0], [42, 0, None], [42, 2, 0]]}]  # (a point without a height)


def survey(*areas):
    return {"areas": [dict(a) for a in areas]}


class Measure(unittest.TestCase):
    def test_a_flight_counts_as_one_and_a_fold_as_steep(self):
        n, rows = R.measure(survey(FLIGHT, FOLD, *OTHER))
        self.assertEqual((n["stairs"], n["flight"], n["rest"], n["odd"], n["tall"]), (2, 1, 1, 1, 0))
        self.assertAlmostEqual(n["m2"], 12 + 16)
        self.assertGreater(n["steep"], 4)
        (r,) = rows
        self.assertEqual((r["area"], r["foot"][2], r["top"][2]), (1, 0, 3))
        self.assertTrue(r["g"].contains(R.shapely.Point(r["x"], r["y"])))
        self.assertIn("| 9 | 2 | 28 | 0 | 1 | 1 | 16 |", R.table({"9": n}))

    def test_an_area_on_two_lines_is_one_place(self):
        _, a = R.measure(survey(FOLD))
        _, b = R.measure(survey(FLIGHT, FOLD, {**FOLD, "r": [[q[0] + 100, q[1], q[2]] for q in FOLD["r"]]}))
        P = R.places({"17": b, "9": a})
        self.assertEqual([(p["line"], p["lines"]) for p in P], [("9", ["9", "17"]), ("17", ["17"])])

    def test_the_worst_and_the_asked_get_a_card(self):
        _, rows = R.measure(survey(FOLD, {**FOLD, "r": [[q[0] + 100, q[1], q[2] / 3] for q in FOLD["r"]]},
                                   {**FOLD, "r": [[q[0] + 200, q[1], q[2] * 2] for q in FOLD["r"]]}))
        P = R.places({"9": rows})
        old = R.WORST, R.ASKED
        try:
            R.WORST, R.ASKED = 1, [(211.0, 2.0, "asked")]
            got = R.choose(P, {})
            self.assertEqual([(round(p["x"] // 100), why) for p, why in got], [(2, "asked")])  # (the steepest, asked too)
            R.ASKED = [(108.0, 2.0, "asked")]   # (2 m off its outline: within 5 m)
            got = R.choose(P, {})
            self.assertEqual([(round(p["x"] // 100), why) for p, why in got], [(2, None), (1, "asked")])
        finally:
            R.WORST, R.ASKED = old

    def test_the_kinds_are_answers_with_keys(self):
        keys = [k for _, k in R.KINDS]
        self.assertEqual(len(set(keys)), len(keys))
        self.assertEqual(R.ANSWER[R.UNSURE], R.UNSURE)   # (recorded: no card again where the imagery shows nothing)

    @unittest.skipUnless(geo.have_grid(), geo.NO_GRID)
    def test_an_answer_goes_into_truth_and_the_place_off_the_review(self):
        _, rows = R.measure(survey(FOLD))
        P = R.places({"9": rows})
        c = R.card(P[0])
        self.assertEqual((c["kind"], c["lines"], len(c["marks"]), c["options"][-1]), ("stairs", ["9"], 2, R.UNSURE))
        self.assertTrue(c["id"].startswith("stairs-"))
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "truth.json"
            p.write_text('{\n "note": "x",\n "other": [1]\n}\n', encoding="utf-8")
            R.write_truth(p, {"note": "n", "answers": [{"id": c["id"], "lines": c["lines"], "place": c["place"], "kind": "sunk"}]})
            truth = json.loads(p.read_text(encoding="utf-8"))
            self.assertEqual(truth["other"], [1])
            (ax, ay), = R.answered(truth)
            self.assertLess(abs(ax - P[0]["x"]) + abs(ay - P[0]["y"]), 0.05)
            old = R.ASKED
            try:
                R.ASKED = []
                self.assertEqual(R.choose(P, {}), [(P[0], None)])
                self.assertEqual(R.choose(P, truth), [])   # (answered: no card again)
            finally:
                R.ASKED = old


class Frame:
    def ll(self, x, y):
        return 50 + y / 1e5, 14 + x / 1e5

    def xy(self, lat, lon):
        return (lon - 14) * 1e5, (lat - 50) * 1e5


STEPS_KIND = "Vnitřní_členění_budov_a_staveb"


def box_flight(x, y, z, steps=3, w=2.0, d=4.0):
    """A level-0 stairs area w x d m at (x, y), its outline at heights z(x, y), and `steps` step lines across it."""
    r = [[x + u, y + v, round(float(z(x + u, y + v)), 3)] for u, v in ((0, 0), (w, 0), (w, d), (0, d))]
    lines = [[x + 0.1, y + (k + 1) * d / (steps + 1), x + w - 0.1, y + (k + 1) * d / (steps + 1)] for k in range(steps)]
    return {"c": "stairs", "l": 0, "r": r}, lines


class Flights(unittest.TestCase):
    """#729, the stairs' rule of #1010: the flights whose ground moved between two builds, by rule and sample."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.old = R.ROOT
        R.ROOT = self.tmp / "after"
        for d in ("before/data", "after/data", "after/reports/review", "after/reports/reviews"):
            (self.tmp / d).mkdir(parents=True)
        (self.tmp / "after" / "data" / "truth.json").write_text('{\n "note": "x",\n "readers": {\n  "note": "y"\n }\n}\n',
                                                                encoding="utf-8")

    def tearDown(self):
        R.ROOT = self.old
        shutil.rmtree(self.tmp)

    def ground(self, root, ln, z, x1=400.0, y1=40.0):
        """root/data/lineN.ground.*: a mesh over (0, 0)-(x1, y1) every 1 m at heights z(x, y)."""
        X, Y = np.meshgrid(np.arange(0, x1 + 1), np.arange(0, y1 + 1))
        V = np.column_stack([X.ravel(), Y.ravel(), z(X.ravel(), Y.ravel())]).astype(float)
        nx = int(x1) + 1
        F = []
        for j in range(int(y1)):
            for i in range(int(x1)):
                a = j * nx + i
                F += [[a, a + 1, a + nx + 1], [a, a + nx + 1, a + nx]]
        F = np.array(F)
        blob, layout = R.gm.encode_tiles(np.round(V * R.gm.Q).astype(np.int64), F, np.zeros(len(F), np.int64))
        (self.tmp / root / "data" / f"line{ln}.ground.bin").write_bytes(blob)
        (self.tmp / root / "data" / f"line{ln}.ground.json").write_text(json.dumps(layout), encoding="utf-8")

    def survey(self, ln, areas_and_lines):
        areas = [a for a, _ in areas_and_lines]
        lines = [[0, 0, 0, s[0], s[1], None, s[2], s[3], None] for _, ls in areas_and_lines for s in ls]
        (self.tmp / "after" / "data" / f"line{ln}.dtm.json").write_text(json.dumps({"areas": areas}), encoding="utf-8")
        (self.tmp / "after" / "data" / f"line{ln}.zps.json").write_text(json.dumps({"kinds": [STEPS_KIND], "lines": lines}),
                                                                         encoding="utf-8")

    def sets(self):
        return {p.stem.split("-")[-1]: json.loads(p.read_text(encoding="utf-8"))
                for p in (self.tmp / "after" / "reports" / "review").glob("stairs-flights-*.json")}

    def test_a_flight_is_a_stairs_area_with_its_steps(self):
        a, ls = box_flight(0, 0, lambda x, y: y)
        b, few = box_flight(10, 0, lambda x, y: y, steps=2)
        c, three = box_flight(20, 0, lambda x, y: y, steps=3)
        closed = [np.array([[20.5, 1], [21.5, 1], [21.5, 2], [20.5, 1]])]   # (a pillar's ring: no step, #1010)
        steps = [np.array(s).reshape(2, 2) for s in ls + few] + closed + [np.array(s).reshape(2, 2) for s in three[:2]]
        self.assertEqual(sorted(R.flights({"areas": [a, b, c]}, [("step", s) for s in steps])), [0])
        level, its = box_flight(40, 0, lambda x, y: 0.05 * y)   # (rising 0.2 m: under STEP_RISE, no flight)
        self.assertEqual(R.flights({"areas": [level]}, [("step", np.array(s).reshape(2, 2)) for s in its]), {})

    def test_a_flights_move_and_its_fit_before_and_after(self):
        a, _ = box_flight(0, 0, lambda x, y: 100 + y / 2)
        g = R.outline(a)
        r = R.moved(a, g, lambda x, y: np.full(len(x), 100.0), lambda x, y: 100 + np.asarray(y) / 2)
        self.assertAlmostEqual(r["move"], 1.8)   # (the grid's last row: from 0.1 m (MOVE_INSET) every 0.5 m, 3.6 m)
        self.assertEqual(r["fit"][1], 0.0)
        self.assertAlmostEqual(r["fit"][0], 2.0)
        self.assertEqual(R.flight_class(r), "nearer")
        self.assertEqual(R.flight_class({"fit": (0.1, 0.13)}), "same")
        self.assertEqual(R.flight_class({"fit": (0.1, 0.4)}), "farther")
        self.assertEqual(R.flight_class({"fit": (float("nan"), 0.1)}), "farther")
        self.assertIsNone(R.moved(a, g, lambda x, y: np.full(len(x), np.nan), lambda x, y: np.zeros(len(x))))

    def test_a_mesh_read_at_points(self):
        at = R.mesh(np.array([[0, 0, 1.0], [10, 0, 2.0], [0, 10, 3.0]]), np.array([[0, 1, 2]]))
        z = at(np.array([0.0, 5.0, 9.0]), np.array([0.0, 0.0, 9.0]))
        self.assertAlmostEqual(z[0], 1.0)
        self.assertAlmostEqual(z[1], 1.5)
        self.assertTrue(np.isnan(z[2]))

    def two_builds(self):
        """Line 9: 14 flights that lie on their outline now (nearer), 2 that lay nearer it before (farther), 1 that
        moved less than MOVED; line 17: one of line 9's flights again (one place) and one of its own (nearer)."""
        def tilt(x, y):
            return 100 + 0.01 * np.asarray(x) * np.asarray(y)
        flat = lambda x, y: np.full(np.shape(x), 100.0)   # noqa: E731
        rise = lambda x, y: 100 + 0.1 * (np.asarray(y) - 10)   # noqa: E731  (0.4 m up its 4 m)
        nine = [box_flight(20 * k + 30, 10, tilt) for k in range(14)]
        nine += [box_flight(20 * k + 330, 10, rise) for k in range(2)]
        nine += [box_flight(1, 1, lambda x, y: 0.1 * y + tilt(x, y))]   # (x 1-3 at y 1-5: moved under 0.5 m)
        self.survey("9", nine)
        self.survey("17", [nine[0], box_flight(30, 25, tilt)])
        for ln in ("9", "17"):
            self.ground("before", ln, flat)
            self.ground("after", ln, tilt)

    def test_the_set_by_rule_and_sample(self):
        self.two_builds()
        P, classes = R.flight_sets(["9", "17"], self.tmp / "before", self.tmp / "after", Frame())
        self.assertEqual(len(P), 17)   # (line 9's 16 that moved, line 17's own; the one on both lines once)
        by = {c["class"]: c for c in classes}
        self.assertEqual((by["nearer"]["members"], by["nearer"]["cards"], by["nearer"]["byRule"]), (15, review_rule.SAMPLE, 15 - review_rule.SAMPLE))
        self.assertEqual((by["farther"]["members"], by["farther"]["cards"]), (2, 2))
        s = self.sets()
        # (line 17's own flight is not in the nearer class's sample: the rule decides it, and a line with no card has no
        # set; the sample is the lines' together)
        self.assertEqual(sorted(s), ["9"])
        self.assertEqual(sum(c["byRule"] for c in s["9"]["classes"] if "byRule" in c), 4)
        for ln, d in s.items():
            self.assertEqual(review_rule.check(d), [], ln)
            self.assertEqual((d["issue"], d["rule"]), (R.FLIGHT_ISSUE, R.FLIGHT_SET_RULE))
        self.assertEqual(sum(len(d["findings"]) for d in s.values()), 12)
        c = s["9"]["findings"][0]
        self.assertEqual((c["kind"], c["options"], len(c["marks"])), ("stairs flight", [R.DRAWN, R.WRONG, R.UNSURE], 3))
        self.assertIn("moved +", c["info"])

    def test_an_answer_against_the_rule_splits_and_an_answered_flight_gets_no_card(self):
        self.two_builds()
        P, _ = R.flight_sets(["9", "17"], self.tmp / "before", self.tmp / "after", Frame())
        p = next(p for p in P if R.flight_class(p["r"]) == "nearer" and p["line"] == "9")
        (self.tmp / "after" / "reports" / "reviews" / "line9.json").write_text(json.dumps({"items": {p["id"]: {
            "id": p["id"], "kind": "stairs flight", "v": R.WRONG, "t": 1796342400000, "note": "the foot is a landing",
            "x": p["x"], "y": p["y"]}}}), encoding="utf-8")
        R.import_flights(["9", "17"], "reports/reviews", Frame())
        truth = json.loads((self.tmp / "after" / "data" / "truth.json").read_text(encoding="utf-8"))
        (a,) = truth["stairsFlightsReview"]["answers"]
        self.assertEqual((a["id"], a["answer"], a["note"]), (p["id"], "wrong", "the foot is a landing"))
        self.assertEqual(truth["readers"]["stairsFlightsReview"], R.FLIGHT_READER)
        P, classes = R.flight_sets(["9", "17"], self.tmp / "before", self.tmp / "after", Frame())
        by = {c["class"]: c for c in classes}
        self.assertEqual(by["nearer"]["splitBy"], "line")   # (every one moved over FAR_MOVE: that key parts nothing)
        ids = [c["id"] for d in self.sets().values() for c in d["findings"]]
        self.assertNotIn(p["id"], ids)
        for ln, d in self.sets().items():
            self.assertEqual(review_rule.check(d), [], ln)

    def test_a_line_with_no_flight_moved_has_no_set(self):
        a = box_flight(30, 10, lambda x, y: 100 + 0.1 * (np.asarray(y) - 10))
        self.survey("23", [a])
        for root in ("before", "after"):
            self.ground(root, "23", lambda x, y: np.full(np.shape(x), 100.0))
        (self.tmp / "after" / "reports" / "review" / "stairs-flights-23.json").write_text("{}", encoding="utf-8")
        R.flight_sets(["23"], self.tmp / "before", self.tmp / "after", Frame())
        self.assertEqual(self.sets(), {})


if __name__ == "__main__":
    unittest.main()
