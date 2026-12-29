# SPDX-License-Identifier: AGPL-3.0-or-later
"""A mark between two points as stretches of the graph (tools/track_marks.py, #715): python -P -E tools/test_track_marks.py"""
import math
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # (python -P leaves tools/ out)
import geo  # noqa: E402
from test_track_paths import graph  # noqa: E402
import track_marks as M  # noqa: E402
import track_paths  # noqa: E402

# A double track west to east in two edges each (0, 1 eastwards at y 0; 2, 3 westwards at y 3, drawn eastwards), and a
# branch leaving the eastward track at x 200 to the north-east (4), then a long way round back to x 390 (5)
EDGES = [[(0, 0), (200, 0)], [(200, 0), (400, 0)], [(0, 3), (200, 3)], [(200, 3), (400, 3)],
         [(200, 0), (300, 300)], [(300, 300), (400, 0)]]
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PASSES = [(0, 1, 1, 0), (2, 1, 3, 0), (0, 1, 4, 0), (4, 1, 5, 0)]
RUN = [1, 1, -1, -1, 1, 1]


def tracks(run=RUN):
    return track_paths.Tracks(graph(EDGES, PASSES), list(run))


class Marks(unittest.TestCase):
    def setUp(self):
        self.T = tracks()
        self.P = M.passes_of(self.T)

    def test_the_tracks_a_point_names(self):
        self.assertEqual(M.near(self.T, (50.0, 1.0)), [(0, 50.0), (2, 50.0)])       # both tracks of the double track
        self.assertEqual(M.near(self.T, (50.0, 1.0), M.ONE), [(0, 50.0)])           # the one it lies on
        self.assertEqual(M.near(self.T, (50.0, 40.0)), [])

    def test_a_way_the_way_trams_run(self):
        self.assertEqual(M.way(self.T, self.P, (0, 50.0), (1, 100.0), 1000), [[0, 1, 50.0, 200.0], [1, 1, 0.0, 100.0]])
        self.assertEqual(M.way(self.T, self.P, (0, 50.0), (0, 150.0), 1000), [[0, 1, 50.0, 150.0]])
        self.assertIsNone(M.way(self.T, self.P, (1, 100.0), (0, 50.0), 1000))       # against the one-way track
        self.assertEqual(M.way(self.T, self.P, (3, 100.0), (2, 50.0), 1000), [[3, -1, 100.0, 0.0], [2, -1, 200.0, 50.0]])

    def test_a_mark_covers_both_tracks_between_its_points(self):
        got = M.stretch(self.T, self.P, (50.0, 1.0), (300.0, 2.0))
        self.assertEqual(got, {0: [[50.0, 200.0]], 1: [[0.0, 100.0]], 3: [[0.0, 100.0]], 2: [[50.0, 200.0]]})
        # one track only, by a point on it
        self.assertEqual(M.stretch(self.T, self.P, (50.0, 2.9), (300.0, 2.9), reach=M.ONE), {3: [[0.0, 100.0]], 2: [[50.0, 200.0]]})

    def test_a_way_round_is_not_the_marks(self):
        # from x 150 on the eastward track to a point near the branch's far end, 245 m away: the only way there runs
        # 50 + 316 + 300 m round by the branch, more than SLACK times the distance and MARGIN: not the mark's
        self.assertEqual(M.stretch(self.T, self.P, (150.0, 0.0), (395.0, 15.0), reach=M.ONE), {})
        # (named by a point on the way, it is: the bound is taken over the legs)
        self.assertEqual(sorted(M.stretch(self.T, self.P, (150.0, 0.0), (395.0, 15.0), via=[(300.0, 300.0)], reach=M.ONE)), [0, 4, 5])
        # a short mark on track run both ways is its 19 m, either way
        short = M.stretch(tracks(run=[1, 0, -1, -1, 1, 1]), self.P, (380.0, 0.0), (399.0, 0.0), reach=M.ONE)
        self.assertEqual(short, {1: [[180.0, 199.0]]})

    def test_a_mark_of_one_track_is_one_way_on_the_track_its_ends_lie_on(self):
        # (a branch leaves 0 at its end: both lie within ONE m of a point just past the switch)
        T = tracks(run=[0, 0, -1, -1, 1, 1])
        for a, b in (((150.0, 0.0), (260.0, 0.0)), ((260.0, 0.0), (150.0, 0.0))):
            got = M.stretch(T, self.P, a, b, reach=M.ONE)
            self.assertAlmostEqual(sum(hi - lo for v in got.values() for lo, hi in v), 110.0, delta=0.5)
            self.assertNotIn(2, got)
            self.assertNotIn(3, got)

    def test_via_points_choose_the_way(self):
        direct = M.stretch(self.T, self.P, (150.0, 0.0), (399.0, 0.5), reach=M.ONE)
        self.assertEqual(sorted(direct), [0, 1])
        round_ = M.stretch(self.T, self.P, (150.0, 0.0), (399.0, 0.5), via=[(300.0, 300.0)], reach=M.ONE)
        self.assertEqual(sorted(round_), [0, 4, 5])

    def test_a_maintainers_mark_does_not_turn_round_past_its_end(self):
        # a loop from the eastward track's east end back onto the westward one (6): the eastward track's way from the
        # mark's east end at x 300 back to its west end at x 50 runs 100 m on, round the loop and back, within the bound
        T = track_paths.Tracks(graph(EDGES + [[(400, 0), (420, 1.5), (400, 3)]], PASSES + [(1, 1, 6, 0), (6, 1, 3, 1)]),
                               RUN + [1])
        P = M.passes_of(T)
        both = {0: [[50.0, 200.0]], 1: [[0.0, 100.0]], 3: [[0.0, 100.0]], 2: [[50.0, 200.0]]}
        got = M.stretch(T, P, (50.0, 1.5), (300.0, 1.5))
        self.assertEqual(got[1], [[0.0, 200.0]])        # (the grassed-track list's reading: a stop's loop past it)
        self.assertIn(6, got)
        self.assertEqual(M.stretch(T, P, (50.0, 1.5), (300.0, 1.5), turn=False), both)
        self.assertEqual(M.stretch(self.T, self.P, (50.0, 1.5), (300.0, 1.5), turn=False), both)   # (no loop: the same)

    def test_a_mark_of_one_track_that_may_not_turn_is_one_way_at_a_switch_and_by_a_loop(self):
        # (#1114's one way and #733's no turn together: the switch at x 200, the loop past x 400)
        T = track_paths.Tracks(graph(EDGES + [[(400, 0), (420, 1.5), (400, 3)]], PASSES + [(1, 1, 6, 0), (6, 1, 3, 1)]),
                               RUN + [1])
        P = M.passes_of(T)
        for a, b, want in (((150.0, 0.0), (201.0, 0.0), {0: [[150.0, 200.0]], 1: [[0.0, 1.0]]}),
                           ((50.0, 0.0), (300.0, 0.0), {0: [[50.0, 200.0]], 1: [[0.0, 100.0]]}),
                           ((50.0, 3.0), (300.0, 3.0), {2: [[50.0, 200.0]], 3: [[0.0, 100.0]]})):
            self.assertEqual(M.stretch(T, P, a, b, reach=M.ONE, turn=False), want)
            self.assertEqual(M.stretch(T, P, b, a, reach=M.ONE, turn=False), want)

    def test_a_lines_route_positions_of_a_mark(self):
        mark = M.stretch(self.T, self.P, (50.0, 1.0), (300.0, 2.0))
        # a line along the eastward track from x 100: its route's pieces [edge, dir, from, to, s0, s1]
        pieces = [[0, 1, 100.0, 200.0, 0.0, 100.0], [1, 1, 0.0, 200.0, 100.0, 300.0]]
        self.assertEqual(M.on_route(pieces, mark), [[0.0, 200.0]])       # (from its start to the mark's end at x 300)
        # a line that joins by the branch shares nothing but what lies on its route
        self.assertEqual(M.on_route([[4, 1, 0.0, 316.0, 0.0, 316.0]], mark), [])


def before(T, passes, a, b, via=(), reach=M.REACH):
    """`stretch` as it was until #1114 told a mark of one track from one of all: what the facts of data/truth.json were
    given against. Kept to hold them to it."""
    out, chain = {}, [a, *via, b]
    bound = M.SLACK * sum(math.dist(p[:2], q[:2]) for p, q in zip(chain, chain[1:])) + M.MARGIN
    for pts in (chain, chain[::-1]):
        ends = [M.near(T, p, reach) for p in pts]
        for start in ends[0] if all(ends) else ():
            legs, at, total = [], start, 0.0
            for cands in ends[1:]:
                got = [(sum(abs(x[3] - x[2]) for x in w), k, w) for k, c in enumerate(cands) for w in [M.way(T, passes, at, c, bound - total)] if w is not None]
                if not got:
                    legs = []
                    break
                n, k, w = min(got, key=lambda g: g[:2])
                total, at = total + n, cands[k]
                legs += w
            for e, _, t0, t1 in legs:
                if t0 != t1:
                    out.setdefault(e, []).append([min(t0, t1), max(t0, t1)])
    return {e: M._merged(v) for e, v in out.items()}


class Facts(unittest.TestCase):
    """What the maintainer has said lies where it lay: the marks of all tracks on the toy street, every fact on the city."""

    def test_a_mark_of_all_tracks_covers_what_it_did(self):
        T = tracks()
        P = M.passes_of(T)
        for a, b, via in (((50.0, 0.0), (399.0, 0.0), ()), ((399.0, 0.0), (50.0, 4.0), ()), ((150.0, 0.0), (260.0, 0.0), ()), ((150.0, 0.0), (399.0, 0.5), ((300.0, 0.0),))):
            got = M.stretch(T, P, a, b, via)
            self.assertTrue(got)
            self.assertEqual(got, before(T, P, a, b, via))

    @unittest.skipUnless(all(os.path.exists(os.path.join(ROOT, "data", n)) for n in ("city.graph.json", "city.styles.json", "city.speeds.json")), "no built city")
    @unittest.skipUnless(geo.have_grid(), geo.NO_GRID)
    def test_every_fact_between_two_points_lies_on_the_same_track(self):
        import style_pieces
        _, _, T, read = style_pieces.load()
        F, P, n = geo.Frame(), M.passes_of(T), 0

        def facts(o):
            if isinstance(o, dict):
                q = o.get("between")
                if isinstance(q, list) and len(q) == 2 and all(isinstance(e, list) and len(e) == 2 and all(isinstance(v, float) for v in e) for e in q) and "ends" not in o:
                    yield o
            for v in o.values() if isinstance(o, dict) else o if isinstance(o, list) else ():
                yield from facts(v)
        for o in facts(read("truth.json")):
            a, b = (tuple(float(v) for v in F.xy(*e)) for e in o["between"])
            reach = M.ONE if o.get("track") == "one" else M.REACH
            self.assertEqual(M.stretch(T, P, a, b, reach=reach), before(T, P, a, b, reach=reach), o.get("id") or o["between"])
            # (as a maintainer's fact is laid, no turn past its end: on no other track, and never nowhere)
            laid = M.stretch(T, P, a, b, reach=reach, turn=False)
            self.assertTrue(laid, o.get("id") or o["between"])
            self.assertLessEqual(set(laid), set(before(T, P, a, b, reach=reach)))
            n += 1
        self.assertGreater(n, 100)


if __name__ == "__main__":
    unittest.main()
