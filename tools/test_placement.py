# SPDX-License-Identifier: AGPL-3.0-or-later
"""Where signals and stop points stand, decided in the build (tools/placement.py, #22): python -P -E tools/test_placement.py.

The rules on made-up streets, and on each line's data the build's placement against the game's own rules
(src/game.js placementDiffs) in headless Chromium; the latter skips for data built before the placement step."""
import faulthandler
import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import placement as pl  # noqa: E402
import gpu  # noqa: E402  (Chromium on the GPU where it has one, #463)

ROOT = Path(__file__).resolve().parent.parent


def street(x, w=8, car=True):
    """A street crossing the route (the x axis) at right angles at x."""
    return {'p': [[x, -40], [x, 40]], 'w': w, 'c': 1 if car else 0}


class Rules(unittest.TestCase):
    R = pl.Route([[0, 0], [1000, 0]])

    def placed(self, signals, roads=(), crossings=(), stops=()):
        stops = list(stops)
        targets = pl.stop_points(stops, self.R.length)
        C = pl.route_conflicts(self.R, list(roads), list(crossings), None, stops, targets)
        placed, _ = pl.place_signals(signals, C, stops, targets)
        placed, self.before = pl.platform_rule(placed, stops, targets)
        return placed, targets

    def test_a_signal_goes_to_its_junction_s_stop_line(self):
        (d,), _ = self.placed([{'s': 480, 'cross': 500}], [street(500)])
        self.assertEqual(d['rule'], 'junctionEdge')
        self.assertAlmostEqual(d['s'], 500 - 4 - 4, places=1)    # (the street's near edge 4 m before its centre)

    def test_no_conflict_near_it_runs_on_demand(self):
        (d,), _ = self.placed([{'s': 480, 'cross': 500}])
        self.assertTrue(d['demand'])
        self.assertEqual(d['rule'], 'onDemand')

    def test_along_a_platform_it_moves_to_the_head(self):
        # (on demand mid-platform, its crossing well past the platform: just past where the front stops)
        stop = {'name': 'A', 's': 400, 'sign': 420, 'p0': 360, 'p1': 420}
        (d,), targets = self.placed([{'s': 400, 'cross': 440}], stops=[stop])
        self.assertEqual((d['rule'], d['demand']), ('platformHead', True))
        self.assertAlmostEqual(d['s'], 422)
        self.assertEqual(targets, [420])

    def test_a_crossing_right_after_the_platform_hangs_it(self):
        stop = {'name': 'A', 's': 400, 'sign': 420, 'p0': 360, 'p1': 420}
        (d,), targets = self.placed([{'s': 410, 'cross': 422}], [street(422, w=4)], stops=[stop])
        self.assertEqual((d['rule'], d['hang'], d['head']), ('platformHang', True, 0))
        self.assertAlmostEqual(d['s'], 423, places=1)    # (3 m past the stop point, the crossing's edge after it)
        self.assertEqual(targets, [420])

    def test_a_crossing_inside_the_platform_leaves_the_stop_point_at_the_sign_and_is_listed(self):
        # (#694: no signal moves a stop point; before it moved back to 3 m before the signal, 7.6 m short of the sign at
        # Čechův most)
        stop = {'name': 'A', 's': 400, 'sign': 420, 'p0': 360, 'p1': 420}
        (d,), targets = self.placed([{'s': 405, 'cross': 419}], [street(419, w=4)], stops=[stop])
        self.assertEqual(d['rule'], 'platformHang')
        self.assertAlmostEqual(d['s'], 420, places=1)    # (the crossing's edge 417 + 3)
        self.assertEqual(targets, [420])
        self.assertEqual(self.before, [(d, 0)])

    def test_two_at_one_stop_line_are_one(self):
        out, _ = self.placed([{'s': 480, 'cross': 500}, {'s': 484, 'cross': 505}], [street(500)])
        self.assertEqual([d.get('rule') for d in out], ['junctionEdge', 'sameStopLine'])
        self.assertTrue(out[1]['drop'])

    def test_a_stop_beside_the_car_lane_is_vienna_type_an_island_is_not(self):
        # the road along the right of the route (y -1.6 to -8), the sidewalk beyond it; an island over the road at x 300-360
        road = {'c': 'road', 'l': 0, 'r': [[0, -1.6], [1000, -1.6], [1000, -8], [0, -8]]}
        walk = {'c': 'sidewalk', 'l': 0, 'r': [[0, -8], [1000, -8], [1000, -12], [0, -12]]}
        island = {'c': 'island', 'l': 0, 'r': [[300, -1.6], [360, -1.6], [360, -4.6], [300, -4.6]]}
        survey = pl.Survey([road, walk, island])
        self.assertEqual(survey.class_at(330, -3), 'island')     # (the smaller area, drawn over the road)
        self.assertAlmostEqual(pl.vienna(self.R, survey, 100, 130), 8.2, delta=0.41)
        self.assertIsNone(pl.vienna(self.R, survey, 310, 350))

    def test_an_area_keeps_its_holes_and_a_crossed_ring(self):
        # a road with a hole (`h`) at x 100-200, and its ring crossing itself at x 600 (a bow tie, as Seifertova's
        # carriageway at Lipanská on line 9): the game triangulates both, the hole empty and the road on both sides
        road = {'c': 'road', 'l': 0, 'r': [[0, -1], [500, -1], [700, -8], [1000, -8], [1000, -1], [700, -1], [500, -8], [0, -8]],
                'h': [[[100, -2], [200, -2], [200, -6], [100, -6]]]}
        survey = pl.Survey([road])
        self.assertIsNone(survey.class_at(150, -4))
        self.assertEqual(survey.class_at(300, -4), 'road')
        self.assertEqual(survey.class_at(800, -4), 'road')

    def test_a_platform_on_the_doors_side_is_ours_whichever_path_took_it(self):
        # line 9's round trip: the back path over the same track the same way, a hair nearer the platform, draws it;
        # the route passes it on its doors' side, so it is our stop's platform
        RB = pl.Route([[0, -0.01], [1000, -0.01]])
        right = {'p': [[100, -3], [160, -3]]}
        self.assertIs(pl.assign(right, self.R, RB)[0], RB)
        self.assertEqual(pl.ours(right, self.R), (100, 160))
        # the opposite track's platform (left of the route) is not ours
        self.assertIsNone(pl.ours({'p': [[100, 9], [160, 9]]}, self.R))

    def test_side_by_side_tracks_run_the_same_way_each_take_the_platform_on_their_doors_side(self):
        # (#715, Sídliště Řepy: the route ends on line 10's arrival track, the back path runs the same way on line 9's
        # 4.7 m to its left; L's island lies between them, 0.4 m from the route, on the back path's doors' side)
        RB = pl.Route([[0, 4.7], [1000, 4.7]])
        island = {'p': [[100, 0.4], [160, 0.4], [160, 1.2], [100, 1.2]]}
        self.assertIs(pl.assign(island, self.R, RB)[0], RB)
        self.assertEqual(pl.place_platform(island, self.R, RB)['side'], -1)
        # (beyond NEAR m of it the doors' side does not win: the nearer path's, though on its left)
        far = pl.Route([[0, 14], [1000, 14]])
        self.assertIs(pl.assign({'p': [[100, 1], [160, 1]]}, self.R, far)[0], self.R)

    def test_a_platform_reaching_behind_the_route_s_start_is_judged_by_its_part_along_it(self):
        # line 37 starts at the head of Spojovací's platform, 29 m of it behind the start
        self.assertEqual(pl.ours({'p': [[-29, -3], [1.5, -3]]}, self.R), (1.5, 1.5))

    def test_the_build_places_each_platform_for_the_game(self):
        # (#419: src/platforms.js draws what this writes, with no rule of its own)
        RB = pl.Route([[1000, 7], [0, 7]])   # the opposite track, 7 m left, driven the other way
        mine = pl.place_platform({'p': [[100, -2], [160, -2], [160, -5], [100, -5]], 'area': True}, self.R, RB)
        self.assertEqual((mine['path'], mine['side'], mine['ours']), ('route', -1, None))
        self.assertEqual((round(mine['s0']), round(mine['s1']), mine['far']), (100, 160, 5))
        theirs = pl.place_platform({'p': [[300, 10], [360, 10]]}, self.R, RB)
        self.assertEqual((theirs['path'], theirs['side'], theirs['ours']), ('back', -1, None))
        self.assertEqual((round(theirs['s0']), round(theirs['s1'])), (640, 700))   # (along the back path)
        # farther than 12 m, or shorter than 8 m: not drawn
        self.assertEqual(pl.place_platform({'p': [[100, -20], [160, -20]]}, self.R, RB), {'path': None})
        self.assertEqual(pl.place_platform({'p': [[100, -2], [105, -2]]}, self.R, RB), {'path': None})

    def test_two_paths_over_the_same_track_both_get_the_platform(self):
        # (line 9's round trip, Řepy to Motol: float noise had given each platform to one path only; it belongs to the
        # track (maintainer, 2026-11-14): the back path draws it, the route has it too, along its own s)
        RB = pl.Route([[-50, 0], [1000, 0]])
        at = pl.place_platform({'p': [[100, -3], [160, -3]]}, self.R, RB)
        self.assertEqual((at['path'], [round(at['s0']), round(at['s1'])]), ('back', [150, 210]))
        self.assertEqual([(o['path'], round(o['s0']), round(o['s1']), o['side']) for o in at['also']], [('route', 100, 160, -1)])
        self.assertEqual([round(v) for v in at['ours']], [100, 160])
        # a platform one path is nearer to by more than TIE: that path's only
        self.assertIsNone(pl.place_platform({'p': [[100, -3], [160, -3]]}, self.R, pl.Route([[0, -0.01], [1000, -0.01]]))['also'])

    def test_a_gtfs_platform_runs_31_m_back_from_its_stop_position(self):
        # a platform known only from GTFS: its one point is where the front stops; 1 m past it, 32 m long; on line 9's
        # round trip the back path takes it by a hair and it is still our stop's
        RB = pl.Route([[0, -0.01], [1000, -0.01]])
        at = pl.place_platform({'p': [[500, -2.5]], 'gtfs': True}, self.R, RB)
        self.assertEqual(at['path'], 'back')
        self.assertAlmostEqual(at['s1'], 501, places=3)
        self.assertAlmostEqual(at['s0'], 469, places=3)
        self.assertEqual([round(v, 3) for v in at['ours']], [469, 501])

    def test_the_route_is_the_game_s_metre_by_metre_chords(self):
        R = pl.Route([[0, 0], [10, 0], [10, 10]])
        s, d = R.nearest(10.5, 5)
        self.assertAlmostEqual(s, 15, delta=0.6)
        self.assertLess(d, 1.0)
        self.assertEqual(R.at(3)[:2], (3.0, 0.0))

    def test_inside_a_junction_already_entered_there_is_none(self):
        # (#1068: the second street 20 m on is the same junction, its signal at the far side; 40 m on it is another)
        out, _ = self.placed([{'s': 480, 'cross': 500}, {'s': 505, 'cross': 520}], [street(500), street(520)])
        self.assertEqual([d.get('rule') for d in out], ['junctionEdge', 'inJunction'])
        self.assertTrue(out[1]['drop'])
        out, _ = self.placed([{'s': 480, 'cross': 500}, {'s': 525, 'cross': 540}], [street(500), street(540)])
        self.assertEqual([d.get('rule') for d in out], ['junctionEdge', 'junctionEdge'])
        # (Balabenka towards Lehovec: the platform's crossing, Čuprova 24 m on, the branch's crossing 29 m further: one
        # junction, the head before the last inside it, maintainer #1068)
        out, _ = self.placed([{'s': 480, 'cross': 500}, {'s': 540, 'cross': 553}], [street(500), street(524), street(553)])
        self.assertEqual([d.get('rule') for d in out], ['junctionEdge', 'inJunction'])


    def test_a_signalled_crossing_stands_alone_or_not_at_all(self):
        # (#1068: alone it is the stop's crossing, Bertramka; near a junction's signals that junction's, not a link)
        self.assertEqual([d['ids'] for d in pl.raw_signals([(500, 1, 'crossing')], 1000)], [[1]])
        self.assertEqual([d['ids'] for d in pl.raw_signals([(500, 1), (540, 2, 'crossing'), (580, 3)], 1000)], [[1], [3]])

    def test_the_tram_s_own_head_is_its_junction_s_tram_signal(self):
        # (#1068: the loop's head at Královka, Myslbekova's car signals 44 m on in its group)
        (d,) = pl.raw_signals([(500, 1, 'tram'), (530, 2), (544, 3)], 1000)
        self.assertEqual((d['s'], d['cross'], d['ids'], d['own']), (500, 500, [1, 2, 3], True))
        placed, _ = pl.place_signals([d], pl.route_conflicts(Rules.R, [street(530), street(544)], [], None, [], []), [], [])
        self.assertEqual((placed[0]['rule'], placed[0]['s']), ('tramHead', 500))
        (d,) = pl.raw_signals([(500, 1, 'tram'), (517, 2)], 1000)    # (Erbenova's: the junction's middle)
        self.assertEqual(d['cross'], 508.5)


class Guards(unittest.TestCase):
    """Which of OSM's signals stand for a tram signal (#1068, placement.guards): the track runs along y = 0."""
    TRAM = {'railway': 'tram'}
    CAR = {'highway': 'secondary'}
    W = pl.Ways([
        (TRAM, [(0, 0), (150, 0), (200, 0)]),
        (CAR, [(50, -40), (50, -10), (50, 40)]),            # a street over the track
        (CAR, [(0, -8), (100, -8), (120, -8), (200, -8)]),  # a carriageway beside it
        (CAR, [(120, -8), (120, -40)]),                     # a side street off the carriageway
        ({'highway': 'footway', 'footway': 'crossing'}, [(80, -14), (80, -8), (80, 3)]),  # a crossing over both
        ({**CAR, 'bridge': 'yes'}, [(170, -30), (170, 30)]),  # a bridge over the track
        (CAR, [(30, -40), (30, -30), (30, -10)]), (CAR, [(30, -10), (30, 10)]),  # a street split before the track
    ])
    SIG = {'highway': 'traffic_signals'}

    def meets(self, x, y, tags=None):
        return self.W.meets_tram(pl.guards(x, y, tags or self.SIG, self.W))

    def test_a_street_s_signal_over_the_track_stands(self):
        self.assertTrue(self.meets(50, -10))
        self.assertTrue(self.meets(30, -30))     # (straight on into the street's next way)

    def test_a_carriageway_s_signal_beside_the_track_does_not(self):
        self.assertFalse(self.meets(100, -8, {**self.SIG, 'traffic_signals:direction': 'forward'}))
        self.assertFalse(self.meets(170, -20))   # (the street over the track on a bridge)

    def test_a_signal_at_a_crossing_over_the_track_stands(self):
        self.assertTrue(self.meets(80, -8))
        self.assertTrue(self.meets(80, -8, {'highway': 'crossing', 'crossing': 'traffic_signals'}))
        self.assertTrue(pl.signal_source({'highway': 'crossing', 'crossing': 'traffic_signals'}))
        self.assertFalse(pl.signal_source({'highway': 'crossing', 'crossing': 'uncontrolled'}))

    def test_the_tram_s_own_signal_faces_its_way_a_railway_signal_off_the_tram_guards_nothing(self):
        self.assertEqual(pl.on_tram(150, 0, {'railway': 'signal', 'railway:signal:direction': 'backward'}, self.W), (-1, 0))
        self.assertEqual(pl.on_tram(150, 0, self.SIG, self.W), (0, 0))
        self.assertIsNone(pl.on_tram(50, -10, self.SIG, self.W))
        self.assertFalse(self.meets(120, -40, {'railway': 'signal'}))


class GameAgrees(unittest.TestCase):
    """The game's own rules on each line agree with the build's placement (src/game.js placementDiffs), on the line
    file's lists (?lists=line): the game's rules run on the line file's raw signals, and the page reads the city's lists
    since #32 (src/cityLists.js), which test_placement_along and test_city_lists hold."""

    def test_no_line_differs(self):
        built = [p.stem[4:] for p in sorted((ROOT / 'data').glob('line*.json'))
                 if p.stem[4:].isdigit() and json.loads(p.read_text(encoding='utf-8')).get('signalsRaw')]
        if not built:
            self.skipTest('no line data with the placement step (tools/rebuild.py; python -I tools/snapshot.py data-fetch)')
        faulthandler.dump_traceback_later(900, exit=True)
        import headless
        from playwright.sync_api import sync_playwright
        server, url = headless.serve(0)
        try:
            with sync_playwright() as pw:
                b = gpu.launch(pw)[0]
                for line in built:
                    page = b.new_page()
                    page.goto(f"{url}/?line={line}&lists=line", wait_until='load')
                    page.wait_for_function("() => document.getElementById('loading')?.classList.contains('hidden')", timeout=180000)
                    diffs = page.evaluate("""async () => { window.headless = true;
                        const { startShift } = await import('/tools/bench/shift.js'); const g = await startShift();
                        return g.placementDiffs; }""")
                    page.close()
                    with self.subTest(line=line):
                        self.assertEqual(diffs, [])
                b.close()
        finally:
            headless.stop_server(server)
            faulthandler.cancel_dump_traceback_later()


class BuildAgrees(unittest.TestCase):
    """What the build places of the page's rules (tools/city_placement.py, #1057): the facing switches' contacts and
    speed switches (`switches`), the signals' way out, distant signals and the opposite track's crossing (`goDir`,
    `distant`, `backCross`), are the game's own rules' on each line's own direction, within 1 m (a turn's end within
    2 m, the step the rule looks in; src/game.js switchDiffs, wayDiffs, on the city's lists: src/cityLists.js)."""

    def test_no_line_differs(self):
        path = ROOT / 'data' / 'city.placement.json'
        if not path.exists() or 'switches' not in json.loads(path.read_text(encoding='utf-8')):
            self.skipTest('no switches in data/city.placement.json (python -P -E tools/city_placement.py)')
        lines = [p.stem[4:] for p in sorted((ROOT / 'data').glob('line*.json')) if p.stem[4:].isdigit()]
        faulthandler.dump_traceback_later(900, exit=True)
        import headless
        from playwright.sync_api import sync_playwright
        server, url = headless.serve(0)
        try:
            with sync_playwright() as pw:
                b = gpu.launch(pw)[0]
                for line in lines:
                    page = b.new_page()
                    page.goto(f"{url}/?line={line}", wait_until='load')
                    page.wait_for_function("() => document.getElementById('loading')?.classList.contains('hidden')", timeout=180000)
                    r = page.evaluate("""async () => { window.headless = true;
                        const { startShift } = await import('/tools/bench/shift.js'); const g = await startShift();
                        return { diffs: g.switchDiffs, ways: g.wayDiffs, n: g.switches.length, city: g.data.citySwitches?.length ?? null,
                          signals: g.signals.length, theirs: g.signals.filter((x) => x.goDir !== undefined && 'distant' in x).length,
                          distants: g.distants.length }; }""")
                    page.close()
                    print(f"line {line}: {r['n']} facing switches, {r['city']} of the city's along the route, "
                          f"{len(r['diffs'])} differ{': ' + '; '.join(r['diffs']) if r['diffs'] else ''}; {r['signals']} signals, "
                          f"{r['theirs']} with the build's ways, {r['distants']} distant signals, {len(r['ways'])} differ"
                          f"{': ' + '; '.join(r['ways']) if r['ways'] else ''}")
                    with self.subTest(line=line):
                        self.assertIsNotNone(r['city'])
                        self.assertEqual(r['diffs'], [])
                        self.assertEqual(r['ways'], [])
                b.close()
        finally:
            headless.stop_server(server)
            faulthandler.cancel_dump_traceback_later()


if __name__ == '__main__':
    unittest.main(verbosity=2)
