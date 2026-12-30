# SPDX-License-Identifier: AGPL-3.0-or-later
"""Traffic scenes (#566): small street networks built in code and driven on the traffic core without the world
(tools/bench/scenes.js), each in milliseconds: python -P -E tools/test_traffic_scenes.py (own free-port server)."""
import faulthandler
from pathlib import Path
import re
import sys
import unittest

from playwright.sync_api import sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parent))
from headless import serve, stop_server  # noqa: E402
import gpu  # noqa: E402  (Chromium on the GPU where it has one, #463)

# the scenes' results without their per-car end states (the asserts read what each scene reports)
PLAY = "async ([name, args]) => { const r = window.S.play(name, args); delete r.cars; delete r.trace; return r; }"

# a scene run twice, the traffic's car list in its own order and reversed: the steps whose cars' states differ
ORDER = """async (name) => {
  const S = window.S, A = S.SCENES[name](), B = S.SCENES[name]();
  B.T.cars.reverse();
  let differ = 0, first = null;
  for (let k = 0; k < Math.round(A.t / S.STEP); k++) {
    for (const sc of [A, B]) {
      const T = sc.T;
      T.game.clock += S.STEP;
      T.update(S.STEP, [0, 0]);
      if (sc.each) sc.each(T, T.game.clock);
    }
    const a = JSON.stringify(S.state(A.T)), b = JSON.stringify(S.state(B.T));
    if (a !== b) { differ++; first ??= k; }
  }
  return { differ, first, cars: A.T.cars.length };
}"""


# a scene run on the build's own format of a line (data/lineN.network.json) and on the city's (data/city.roads.json,
# data/city.lanes.json; #1190), every car in its lane's middle: the steps whose states (every car, walker and the tram,
# to the mm) differ, the first of them, and whether the runs' results and the scene's report are the same
# a street ending where it turns right (road 2) or goes straight on into a car park's aisle (road 1), and one whose only way
# on is a driveway (road 4): the aisle and the driveway `local` in the lanes file, or the driveway not open to cars in the
# roads file (`shut`)
LOCAL = """async (shut) => {
  const { build, laneOf, addCar, run } = window.S;
  const T = build({ roads: [{ p: [[-100, 0], [0, 0]], o: 1 }, { p: [[0, 0], [60, 0]], o: 1 }, { p: [[0, 0], [0, -60]], o: 1 },
    { p: [[-100, 40], [0, 40]], o: 1 }, { p: [[0, 40], [60, 40]], o: 1 }], local: shut ? [1] : [1, 4], shut: shut ? [4] : [], format: 'city' });
  const lanes = T.laneList.map((l) => l.k), next = T.nextLanes(laneOf(T, 0)).map((l) => l.k);
  const a = addCar(T, { road: 0, s: 40, id: 1 }), b = addCar(T, { road: 3, s: 40, id: 2 }), on = new Set();
  let turned = null;
  const r = run(T, { t: 20, each: (T) => { for (const c of T.cars) if (c.active && (c.lane?.k === 1 || c.lane?.k === 4 || c.conn?.to.k === 1 || c.conn?.to.k === 4)) on.add(c.id);
    if (turned === null && a.lane?.k === 2) turned = 2; } });
  return { lanes, next, on: [...on], a: turned, b: { active: b.active, road: b.lane?.k }, hits: r.hits.length, overlaps: r.overlaps.length };
}"""

# a lit main road (green) across an unlit one-way side street with a car every 2 s at 9 m/s: the main road's car comes
# while the side street's stream already crosses (the record's §2: an unsignalled side entry gives way, #1190)
GREEN = """async () => {
  const { build, laneOf, addCar, run } = window.S;
  const T = build({ roads: [{ p: [[-120, 0], [0, 0]], o: 1 }, { p: [[0, 0], [120, 0]], o: 1 }, { p: [[0, -80], [0, 0]], o: 1 },
    { p: [[0, 0], [0, 80]], o: 1 }], format: 'city' });
  laneOf(T, 0).light = { J: { aspect: () => 'green' }, group: 'main', back: 0, head: -1 };
  const a = addCar(T, { road: 0, s: 20, vNow: 10, next: 1, id: 1 }), side = laneOf(T, 2);
  let id = 100, last = -Infinity, entered = null;
  const r = run(T, { t: 30, each: (T, clock) => {
    if (clock - last >= 2 && !T.cars.some((c) => c.active && c.path === side.path && c.s < 14)) { last = clock; addCar(T, { road: 2, s: 2, vNow: 9, next: 3, id: id++ }); }
    if (entered === null && (a.conn || a.lane?.k === 1)) entered = Math.round(clock * 10) / 10;
  } });
  return { entered, fed: id - 100, hits: r.hits.length, overlaps: r.overlaps.length };
}"""

# the lanes file's street lines laid on the carriageway and a way back through knots (#1223's `laid` and `k`; #1190): OSM's
# line of edge 0 runs east along y 0, its laid line 2 m north, 3 m at its middle; edge 1 runs back west along y 6. Lane 0
# lies 1.75 m right of edge 0, lane 1 right of edge 1 (y 7.75); the way back from lane 0's end to lane 1's start runs on
# 10 m past it and half circles through (114, 4)
LAID = """async () => {
  const T = window.S.build({ roads: [{ p: [[-100, 0], [0, 0]], o: 1 }], format: 'city' });
  const R = { format: 1, build: 't', nodes: { xy: [0, 0, 100000, 0, 100000, 6000, 0, 6000] },
    edges: { a: [0, 2], b: [1, 3], way: [0, 1], length: [100000, 100000], level: [0, 0], car: [1, 1], xy: [[0, 0, 100000, 0], [100000, 6000, -100000, 0]] } };
  const C = { format: 1, roads: 't', station: 10, kinds: ['drive'], laid: { edge: [0], p: [[0, 0, 200, 5000, 5000, 100, 5000, 5000, -100]] },
    lanes: { edge: [0, 1], dir: [1, 1], i: [0, 0], kind: [0, 0], off: [175, 175], w: [300, 300], from: [0, 0], to: [10000, 10000] },
    connectors: { a: [0], b: [1], c: [33, 0, 33, 0, 1], k: [[0, 11000, 25, 33, 0, 21, 0, 11400, 400, 0, 21, 0, 21, 11000, 775, -21, 0, -33, 0]] },
    joins: { a: [], b: [], c: [] }, groups: [], group: [], stops: [], unlit: [], local: [] };
  T._loadCityLanes(R, C, () => {}, null);
  const a = T.cityLane[0][0], b = T.cityLane[1][0], conn = T.connector(a, b), mid = a.path.at(a.sOf(50));
  const near = (x, y) => Math.min(...conn.path.p.map(([u, v]) => Math.hypot(u - x, v - y)));
  return { ys: a.path.p.map(([, y]) => Math.round(y * 100) / 100), mid: [mid.x, mid.y],
    b: b.path.p.map(([, y]) => y), knots: [near(110, 0.25), near(114, 4), near(110, 7.75)],
    reach: Math.max(...conn.path.p.map(([x]) => x)), ends: [conn.path.p[0], conn.path.p[conn.path.p.length - 1]] };
}"""

SAME = """async ([name, args]) => {
  const S = window.S;
  const go = (fmt) => {
    S.useFormat(fmt);
    const sc = S.SCENES[name](args), states = [];
    // (every car in its strip's middle: across it is #1191's, on the city's lanes only)
    if (fmt === 'city') sc.T.switchedOff = new Set([...(sc.T.switchedOff || []), 'across']);
    const r = S.run(sc.T, { t: sc.t, tram: sc.tram ?? null, each: (T, clock) => { if (sc.each) sc.each(T, clock); states.push(JSON.stringify(S.state(T))); } });
    delete r.trace;
    // (what each read: the city's lanes, every path the file's curve)
    const T = sc.T, read = T.city ? `city ${T.laneList.filter((l) => l.outs).length} lanes, ${[...T.connectors.values()].filter(Boolean).length} curves` : 'line';
    return { states, read, result: JSON.stringify({ ...r, ...sc.report() }) };
  };
  const A = go('line'), B = go('city');
  S.useFormat('city');
  let differ = 0, first = null;
  for (let k = 0; k < Math.max(A.states.length, B.states.length); k++) if (A.states[k] !== B.states[k]) { differ++; first ??= k; }
  return { steps: A.states.length, read: [A.read, B.read], differ, first, line: first === null ? null : A.states[first], city: first === null ? null : B.states[first],
    same: A.result === B.result, results: [A.result, B.result] };
}"""


class TrafficScenes(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        faulthandler.dump_traceback_later(120, exit=True)
        cls.server, cls.url = serve(0)
        cls.pw = sync_playwright().start()
        cls.browser = gpu.launch(cls.pw)[0]
        cls.page = cls.browser.new_page()
        html = (Path(__file__).resolve().parent.parent / 'index.html').read_text(encoding='utf-8')
        importmap = re.search(r'<script type="importmap">.*?</script>', html, re.S)[0]
        cls.page.route('**/traffic-scenes-test', lambda r: r.fulfill(body=importmap, content_type='text/html'))
        cls.page.goto(cls.url + '/traffic-scenes-test')
        cls.page.evaluate("async () => { window.S = await import('/tools/bench/scenes.js'); }")

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls.pw.stop()
        stop_server(cls.server)
        faulthandler.cancel_dump_traceback_later()

    def play(self, name, **args):
        r = self.page.evaluate(PLAY, [name, args])
        return r

    def clean(self, r):
        self.assertEqual(r['hits'], [], 'a collision the rules reported')
        self.assertEqual(r['overlaps'], [], 'cars, walkers or the tram inside each other')

    def test_only_cars_in_the_same_queue_close_up(self):
        for compact in (False, True):
            got = self.page.evaluate("""async compactQueue => {
              const { build, run, addCar, laneOf } = window.S;
              const { queueWatch } = await import('/tools/bench/lane_turns.js');
              const T = build({ roads: [{ p: [[0, 0], [200, 0]], o: 1 }], format: 'city', compactQueue });
              const lane = laneOf(T, 0);
              lane.light = { J: { aspect: () => 'red' }, group: 'main', back: 10, head: -1 };
              const cars = [1, 2, 3].map(id => addCar(T, { road: 0, s: lane.path.length - 30 * id, vNow: 6, id }));
              const r = run(T, { t: 60 });
              const q = queueWatch(T);
              q.sample(1);
              return { ...q.result, overlaps: r.overlaps, hits: r.hits,
                head: lane.path.length - cars[0].s - cars[0].half,
                span: cars[0].s + cars[0].half - cars[2].s + cars[2].half,
                gaps: cars.slice(1).map((c, i) => cars[i].s - cars[i].half - c.s - c.half) };
            }""", compact)
            self.clean(got)
            self.assertAlmostEqual(got["head"], 11, places=2)
            self.assertEqual(len(got["lengths"]), 1)
            self.assertAlmostEqual(got["lengths"][0], got["span"], delta=0.006)
            self.assertEqual(sum(r["n"] for r in got["byType"].values()), 2)
            for gap in got["gaps"]:
                if compact:
                    self.assertAlmostEqual(gap, 1.5, places=2)
                else:
                    self.assertGreaterEqual(gap, 8)

    def test_junction_obstruction_episodes_exclude_joins(self):
        got = self.page.evaluate("""async () => {
          const { queueWatch } = await import('/tools/bench/lane_turns.js');
          const city = { connectors: {}, joins: {} }, to = {};
          const conn = list => ({ at: 7, from: { outs: [{ list, to }] }, to });
          const cars = [city.connectors, city.connectors, city.joins].map(list => ({ active: true, vNow: 0, conn: conn(list) }));
          const q = queueWatch({ cars, city });
          q.sample(0.5); q.sample(0.5); q.sample(1);
          cars[0].vNow = cars[1].vNow = 2;
          q.sample(1);
          cars[0].vNow = 0;
          q.sample(1);
          return q.result;
        }""")
        self.assertEqual((got["blocked"], got["blockedSeconds"]), (2, 3))

    def test_every_scene_runs_on_the_citys_lanes_as_on_the_lines_network_step_for_step(self):
        # (#1190, docs/decisions/2026-12-10-city-traffic.md §7: the scenes' roads written in the city's format, every car
        # in its lane's middle, give the same run as on the build's own format of a line, step for step)
        names = self.page.evaluate("() => Object.keys(window.S.SCENES).filter((n) => !window.S.CITY_ONLY.has(n))")
        self.assertGreaterEqual(len(names), 17)
        for name in names:
            with self.subTest(name):
                r = self.page.evaluate(SAME, [name, {}])
                self.assertGreater(r['steps'], 100)
                self.assertEqual(r['read'][0], 'line')
                self.assertRegex(r['read'][1], r'^city [1-9]')
                self.assertEqual(r['differ'], 0, f'from step {r["first"]}:\nline {r["line"]}\ncity {r["city"]}')
                self.assertTrue(r['same'], r['results'])

    def test_no_car_drives_a_lane_the_city_keeps_for_its_own_places(self):
        # (#1190, the lanes file's `local`, #1188: a car park's aisle, a driveway; the traffic has no places to go to. And
        # a road the roads file does not open to cars, `car` 0: the driveway here, as the line network's cars)
        for shut in (False, True):
            with self.subTest(shut=shut):
                self.local(shut)

    def local(self, shut):
        r = self.page.evaluate(LOCAL, shut)
        self.assertEqual(sorted(r['lanes']), [0, 2, 3])
        self.assertEqual(r['next'], [2])
        self.assertEqual(r['on'], [])
        self.assertEqual(r['a'], 2)
        self.assertEqual(r['b'], {'active': False, 'road': 3})
        self.assertEqual((r['hits'], r['overlaps']), (0, 0))

    def test_a_car_drives_the_laid_street_line_and_a_way_back_through_its_knots(self):
        # (#1223's lanes file: a lane on its street's line laid on the carriageway, no longer on OSM's; a way back round an
        # island's end through the build's knots, src/cityOverlay.js drawing it the same)
        r = self.page.evaluate(LAID)
        self.assertEqual(r['ys'], [0.25, 1.25, 0.25])   # (1.75 m right of the laid line, OSM's at y 0 would give -1.75)
        # (a place 50 m along OSM's line is on the laid line's point there, 1.75 m square to its next segment)
        self.assertLess(abs(r['mid'][0] - 49.965) + abs(r['mid'][1] - 1.25035), 0.0001, r['mid'])
        self.assertEqual(set(r['b']), {7.75})            # (an edge without a laid line keeps OSM's)
        self.assertLess(max(r['knots']), 0.001, 'the way back runs through its knots')
        self.assertAlmostEqual(r['reach'], 114, places=6)
        self.assertLess(abs(r['ends'][0][0] - 99.965), 0.001)
        self.assertEqual(r['ends'][1], [100, 7.75])

    def test_a_car_beside_the_track_keeps_clear_of_a_passing_body_where_its_strip_has_room(self):
        # (#1191, the record's §1: a car moves across its strip; beside a track its side clear of a passing T3's body. Before,
        # every car kept its strip's middle: a lane beside the tracks held it inside a passing tram's reach, #556's
        # Karmelitská and Čechův most, and the tram waited for it)
        off = self.play('besideTrack', fixOff=True)
        self.clean(off)
        self.assertIsNone(off['passed'], 'with the rule off the car stands in the reach and the tram behind it')
        on = self.play('besideTrack')
        self.clean(on)
        # Car 1 is the 4.70 × 1.82 m sedan (#864). The front stops 1 m before x 95.
        # Its body can move 1.50 - 0.91 - 0.15 = 0.44 m towards the kerb.
        # At 2.54 m its mirror clears the T3 by 2.54 - 1.01 - 1.25 = 0.28 m.
        self.assertEqual(on['at'], [91.6, -2.54])
        self.assertIsNotNone(on['passed'])
        self.assertEqual(on['vMin'], 10)            # (the tram went by at speed)
        # Here it can move only 0.19 m. The 0.03 m mirror gap is below the
        # 0.10 m needed for the tram to pass, even though the body clears.
        narrow = self.play('besideTrack', w=250)
        self.clean(narrow)
        self.assertEqual(narrow['at'], [91.6, -2.29])
        self.assertIsNone(narrow['passed'])

    def test_a_car_waits_clear_of_our_band_where_a_tram_stands_over_its_way_past_it(self):
        # (#1191, line 22 s 8396, seed 5, Karmelitská: a van turned onto the opposite rails behind an oncoming tram waiting
        # at the gauntlet for ours, its tail in our band, and our tram stood behind it for good; main so on seed 2)
        off = self.play('tramAcrossWay', fixOff=True)
        self.clean(off)
        self.assertIsNone(off['tailPast'])
        self.assertEqual(off['clear'], 0)
        on = self.play('tramAcrossWay')
        self.clean(on)
        self.assertIsNotNone(on['tailPast'])
        self.assertGreaterEqual(on['clear'], 3)

    def test_a_car_waits_behind_a_tram_at_a_stop_with_no_platform(self):
        # (maintainer, #1260: in a lane beside the tram at a stop where boarders cross the road, Újezd, Dělnická,
        # Vysočanská, cars stop behind the tram entering it and enter the stop's area once it moves again; ours and an
        # AI tram)
        for ai in (False, True):
            with self.subTest(ai=ai):
                off = self.play('stopBeside', fixOff=True, ai=ai)
                self.clean(off)
                self.assertLess(off['passed'], off['moved'])
                on = self.play('stopBeside', ai=ai)
                self.clean(on)
                self.assertGreater(on['passed'], on['moved'])
                self.assertLess(on['farthest'], 100)

    def test_a_car_passes_a_stopped_one_in_the_lane_beside_it(self):
        # (#1191: into the lane beside it where that is free, within the carriageway; before, it stood behind for good)
        off = self.play('passStopped', fixOff=True)
        self.clean(off)
        self.assertIsNone(off['past'])
        on = self.play('passStopped')
        self.clean(on)
        self.assertIsNotNone(on['past'])
        self.assertEqual((on['changes'], on['sel']), (1, 1))

    def test_a_car_overtakes_a_slow_one_where_the_lane_beside_it_is_free(self):
        # (#1191: lane changes on streets of two lanes or more a way; it waits while the lane beside it is taken)
        free = self.play('changeFaster')
        self.clean(free)
        self.assertIsNotNone(free['past'])
        self.assertEqual(free['changes'], 1)
        busy = self.play('changeFaster', busy=True)
        self.clean(busy)
        # (the car beside it at its speed keeps the lane taken: it follows the slow one until that car is by, then changes)
        self.assertEqual(busy['changes'], 1)
        self.assertGreater(busy['past'], free['past'] + 3)

    def test_a_car_on_green_goes_before_an_unlit_side_streets_next_car(self):
        # (#1190, the record's §2: an approach without a group is an unsignalled side entry and gives way; before, a car on
        # green waited for the side street's cars as long as they came, line 22 s 8844, seed 3, our tram 455 s behind it)
        r = self.page.evaluate(GREEN)
        self.assertGreaterEqual(r['fed'], 10, r)
        self.assertIsNotNone(r['entered'], r)
        self.assertLess(r['entered'], 11.5, r)  # (12.6 before: it let the side street's next car go first)
        self.assertEqual((r['hits'], r['overlaps']), (0, 0))

    def test_a_junction_without_signs_lets_every_car_through(self):
        r = self.play('junction')
        self.clean(r)
        self.assertEqual(sorted(r['through']), ['1', '2', '3', '4', '5', '6', '7', '8'])
        self.assertLess(max(r['through'].values()), 20)

    def test_the_order_the_cars_stand_in_decides_nothing(self):
        # (each step plans every car from the state at its start, and goes through them by id, #566)
        for name in ('junction', 'queueBeyond', 'sideRoad', 'queuePastTrack', 'crossPastTrack', 'crossedEachOther', 'crossedCircle'):
            with self.subTest(name):
                r = self.page.evaluate(ORDER, name)
                self.assertGreaterEqual(r['cars'], 3)
                self.assertEqual(r['differ'], 0, f'states differ from step {r["first"]}')

    def test_a_car_does_not_enter_a_junction_it_cannot_leave(self):
        r = self.play('queueBeyond')
        self.clean(r)
        # (the queue beyond stands until 20 s: the car waits before the junction, the crossing car goes meanwhile)
        self.assertGreaterEqual(r['entered'], 20)
        self.assertLess(r['through']['2'], 20)
        self.assertIn('1', r['through'])

    def test_a_side_road_car_gets_into_a_busy_main_road(self):
        r = self.play('sideRoad')
        self.clean(r)
        self.assertGreater(r['fed'], 20)
        self.assertIsNotNone(r['in'])
        self.assertLess(r['in'], 30)

    def test_somebody_in_the_lane_holds_the_car(self):
        r = self.play('walkerInLane')
        self.clean(r)
        self.assertEqual(r['stood']['seen'], 'walker')
        self.assertIsNotNone(r['past'])

    def test_the_tram_waits_behind_cars_on_its_rails_and_all_go_on(self):
        r = self.play('carOnTrackBehindWaiting')
        self.clean(r)
        self.assertIsNotNone(r['stood'])
        self.assertLess(r['stood']['clock'], 25)  # (before the queue ahead moves)
        self.assertIsNotNone(r['past'])

    def test_only_a_long_crossing_towards_us_reports_a_nearer_end_for_braking(self):
        r = self.page.evaluate('''() => {
          const { build, addCar, STEP } = window.S;
          return [50, -50, 0].map((dx) => {
            const p = [[100 + dx, 20], [100 - dx, -20]];
            const T = build({ roads: [{ p, o: 1 }], track: [[0, 0], [200, 0]], tram: { s: 70, v: 0 }, format: 'city' });
            addCar(T, { road: 0, s: Math.hypot(dx, 20) - 10, vNow: 9, id: 1 });
            T.update(STEP, [0, 0]);
            const { s, near } = T.game.carsCrossing[0];
            return { s, near };
          });
        }''')
        # The two ends must straddle the centre, with the car itself still at the far end.
        self.assertGreater(r[0]["s"], 100)
        self.assertLess(r[0]["near"], 100)
        self.assertGreater(r[0]["s"] - r[0]["near"], 5.2)
        self.assertIsNone(r[1]["near"])
        self.assertIsNone(r[2]["near"])

    def test_a_car_turning_across_the_track_waits_for_the_tram(self):
        r = self.play('turnAcrossTrack')
        self.clean(r)
        self.assertTrue(r['yielded'])
        self.assertGreaterEqual(r['tramVMin'], 9.9)  # (the tram never braked for it)
        self.assertGreater(r['crossedAt'], r['tailPast'])

    def test_a_car_waits_before_the_track_for_room_past_it(self):
        # (#602: the car ahead moving, the queue it will stop behind standing past the track; before, the second car followed
        # the first and stood across the track, its nearer end 1.2 m past the centre)
        r = self.play('queuePastTrack')
        self.clean(r)
        self.assertGreater(r['clear'], 2.6)  # (outside the band, 2.6 m each side of the centre)
        self.assertIsNotNone(r['through'])

    def test_a_car_waits_before_the_track_for_one_crossing_its_way_past_it(self):
        # (#602, line 23 s 329, seed 31, the maintainer's picture: before, the car went on and met the crossing one 8 m past the
        # track, the two 0.23 m inside each other)
        r = self.play('crossPastTrack')
        self.clean(r)
        self.assertGreater(r['atCross'], 2.6)
        self.assertGreater(r['clear'], 2.6)
        self.assertIsNotNone(r['through'])

    def test_two_cars_each_on_the_others_way_past_the_track_one_goes(self):
        # (#1075, line 17 at (3006, 4461), seeds 3 and 4 on #683's branch: each held the other off the track for good)
        r = self.play('crossedEachOther')
        self.clean(r)
        self.assertIsNotNone(r['a'])
        self.assertIsNotNone(r['b'])
        self.assertLess(max(r['a'], r['b']), 20)

    def test_a_circle_of_cars_holding_our_tram_is_broken(self):
        # (#733, line 37 seed 4 at Spojovací on #1080's branch: a car on our rails behind a queue whose head was held off the
        # track by a car held so by the first; none could clear the tracks, and our tram stood for good. After TRAM_CIRCLE
        # (30 s) the circle's car our tram waits for leaves)
        r = self.play('crossedCircle')
        self.clean(r)
        self.assertEqual(r['broken'], 1)
        self.assertIsNotNone(r['a'])
        self.assertIsNotNone(r['e'])
        self.assertLess(max(r['a'], r['e']), 50)

    def test_a_circle_through_a_walker_holding_our_tram_is_broken(self):
        # (#1160, line 22 s 11379, seed 2: our tram waited for a car across its track, the car for a walker, the walker for
        # a second car standing where its next step went, that car for our tram; among trams and cars alone no circle was
        # found and the tram stood for good. The waits as the traffic's step notes them, _tramCircles stepped on them:
        # after TRAM_CIRCLE (30 s) the car our tram waits for leaves, also when another walker takes the first's place
        # (the circle is the same by its trams and cars); a walker walking on is no circle)
        r = self.page.evaluate('''async () => {
          const { Traffic } = await import('/src/traffic.js');
          const make = (walking) => {
            const T = Object.create(Traffic.prototype);
            const tram = { id: 0, v: 0, s: 100 };
            const car = (id) => ({ id, kind: 'road', active: true, vNow: 0, why: 'lead' });
            const walker = () => ({ walk: {}, v: 1.2, waitKerb: !walking, why: 'car' });
            const a = car(1), b = car(2), w = walker(), w2 = walker();
            tram.waitFor = a; tram.why = 'car'; a.waitFor = w; w.waitFor = b; w2.waitFor = b; b.waitFor = tram;
            T.game = { tram, clock: 0 }; T.ahead = []; T.oncoming = []; T._othersNow = []; T.cars = [a, b]; T.slots = [null, w, w2];
            let left = null;
            for (let k = 0; k < 400 && left === null; k++) {
              T.game.clock += 0.1;
              if (k === 150) { a.waitFor = w2; w.waitKerb = false; w.waitFor = null; }   // (another walker in its place)
              T._tramCircles(0.1);
              if (!a.active) left = +T.game.clock.toFixed(1);
            }
            return { left, other: b.active, broken: T.cyclesBroken || 0, reasons: T.game.trafficCycles?.[0]?.reasons ?? null };
          };
          return { ring: make(false), walking: make(true) };
        }''')
        self.assertEqual(r['ring']['broken'], 1)
        self.assertGreater(r['ring']['left'], 30)
        self.assertLess(r['ring']['left'], 31)
        self.assertTrue(r['ring']['other'])
        self.assertEqual(sorted(r['ring']['reasons']), ['car', 'car', 'lead', 'lead'])
        self.assertEqual(r['walking'], {'left': None, 'other': True, 'broken': 0, 'reasons': None})

    def test_walkers_avoid_live_tracks_only(self):
        # A third track at y=10 is drawn in both games. Only on the city page do timetable trams run on it.
        r = self.page.evaluate("""async () => {
          const { Traffic } = await import('/src/traffic.js');
          const network = { roads: [], lanes: [], walks: [], doors: [], lights: [], lightSigs: [], heads: [], pedCross: [], pedHeads: [] };
          const route = { distance: (x, y) => Math.abs(y) }, backRoute = { distance: (x, y) => Math.abs(y - 4) };
          const trackDist = (x, y) => Math.min(route.distance(x, y), backRoute.distance(x, y), Math.abs(y - 10));
          return [undefined, trackDist].map((walkerTrackDist) => {
            const game = { stops: [], signals: [], backRoute, walkerTrackDist };
            const T = new Traffic({ network, stops: [] }, route, { trackDist }, game, () => 0);
            return [0, 4, 10].map((y) => T.trackDist(0, y));
          });
        }""")
        self.assertEqual(r, [[0, 0, 6], [0, 0, 0]])

    def test_tram_at_a_crossing_still_holds_the_walker_on_red(self):
        # City17 s 14968, seed 1. Our tram waited behind a car held by a walker waiting for our tram. Each red
        # hid the last wait until the next green. No green lasted the 30 s needed to break the circle.
        r = self.page.evaluate('''() => {
          const { build, addWalker } = window.S;
          return ['blocked', 'light only', 'clears'].map(mode => {
            const T = build({ track: [[-100, 0], [100, 0]], tram: { s: mode === 'light only' ? 70 : 98 },
              walks: [{ p: [[0, -7], [0, 9]] }] });
            const w = addWalker(T, { walk: 0, s: 3 }), tram = T.game.tram;
            const car = { id: 1, active: true, kind: 'road', vNow: 0, why: 'lead', waitFor: w };
            T.cars = [car]; tram.waitFor = car; tram.why = 'car';
            T.foot = { cellAt: () => [] };
            w.walk.cross = { trk: true, groups: [1], button: true };
            let requests = 0, green = false;
            T.game.junctions = { walkGroup: () => ({ aspect: () => green ? 'green' : 'red', request: () => requests++ }) };
            let moved = false, first = null;
            for (let k = 0; k < 1200; k++) {
              green = mode !== 'light only' && k >= 300 && k < 600;
              if (mode === 'clears' && k === 720) tram.s = 150;
              T.game.clock += 1 / 30;
              T._updateWalkers(1 / 30, 0, 0);
              T._tramCircles(1 / 30);
              if (!car.active && first === null) first = Math.round(k / 30);
              if (w.s !== 3) moved = true;
            }
            return [first, moved, requests, w.why];
          });
        }''')
        self.assertEqual(r, [[30, False, 1, "tram"], [None, False, 1, "light"], [None, False, 1, "light"]])

    def test_a_car_on_the_opposite_track_waits_there_for_our_tram(self):
        # (#602: past the group's first band it went on over ours, stopping only for a tram's body there; our tram hit it,
        # 3 m deep)
        r = self.play('heldOnOpposite')
        self.clean(r)
        self.assertIsNotNone(r['crossedAt'])
        self.assertGreater(r['crossedAt'], r['tailPast'])

    def test_a_car_on_both_tracks_of_a_street_taken_out_and_back_holds_our_tram_on_either(self):
        # (#602, line 9 s 24330, seed 2 on 1e23f0b: the car was reported only on the part of the route nearest its middle,
        # the outbound one, 20 km behind our tram on the return part, which drove into it)
        r = self.play('outAndBack')
        self.clean(r)
        self.assertIsNotNone(r['short'])
        self.assertGreater(r['short'], 2)  # (stood short of x 0, its front clear of the car's nose)
        self.assertIsNotNone(r['tailPast'])  # (and went on once the car was across)

    def test_a_car_gives_way_where_its_way_meets_the_track_at_grade_whatever_its_height_before(self):
        # (#602, line 9 s 11848, seed 1: the surface 8.7 m up 20 m before an at-grade crossing, the ground under a viaduct
        # taking the deck's height; the car read as on another level and drove into our tram's side at 11 m/s)
        r = self.play('levelAtPlace')
        self.clean(r)
        self.assertTrue(r['yielded'])
        self.assertIsNotNone(r['crossedAt'])
        self.assertGreater(r['crossedAt'], r['tailPast'])

    def test_a_car_beside_the_rails_waits_before_it_turns_back_onto_them(self):
        # (#602, line 17 s 20705, seed 15: one place from the first turn-in, the car turned back onto the rails 10 m ahead
        # of our tram)
        r = self.play('backOnRails')
        self.clean(r)
        self.assertIsNotNone(r['merged'])
        self.assertGreater(r['merged'], r['tailPast'])
        self.assertGreaterEqual(r['tramVMin'], 9.9)

    def test_two_cars_inside_each_other_on_one_lane_go_on_the_one_ahead_first(self):
        # (#602, line 17 s 18762, seed 13: the one ahead had the one behind it in its way, and the one behind the one ahead;
        # our tram stood behind them for good. They start inside each other, so the overlap is not asserted here)
        r = self.play('overlapOnLane')
        self.assertGreater(r['a'], 20)
        self.assertGreater(r['b'], 10)

    def test_car_does_not_enter_a_split_single_lane_against_traffic(self):
        # The other driver is on the far section. The near one has nowhere to pass.
        r = self.page.evaluate('''() => {
          const { build, addCar, laneOf, run } = window.S;
          return [true, false].map(shared => {
            const roads = [[-80,0], [0,30], [30,180]].map(([a,b]) => ({p:[[a,0],[b,0]],off:0}));
            const T = build({roads, format:'city'});
            for (const i of shared ? [1,2] : [2]) {
              const a = laneOf(T,i), b = laneOf(T,i,-1);
              a.twin = b; b.twin = a;
            }
            const c = addCar(T, {road:0, s:46, v:9, vNow:9, id:1});
            const other = addCar(T, {road:2, dir:-1, s:10, v:0, vNow:0, id:2});
            run(T, {t:7});
            const held = [c.lane.k, !!c.conn, c.waitFor === other];
            other.active = false;
            run(T, {t:10});
            return [held,c.lane.k];
          });
        }''')
        self.assertEqual(r[0], [[0, False, True], 2])
        self.assertEqual(r[1][0][0], 1)

    def test_short_approach_to_a_split_lane_keeps_a_side_exit_open(self):
        # The far section is occupied. Decide before the short approach and keep that
        # decision, including for the driver who turns off before the occupied section.
        r = self.page.evaluate('''() => {
          const { build, addCar, laneOf } = window.S;
          return [3,4].map(exit => {
            const roads = [[-80,-10], [-10,0], [0,30], [30,180]].map(([a,b]) => ({p:[[a,0],[b,0]],off:0}));
            roads.push({p:[[30,0],[30,50]],o:1});
            const T = build({roads, format:'city'});
            for (const i of [2,3]) {
              const a = laneOf(T,i), b = laneOf(T,i,-1);
              a.twin = b; b.twin = a;
            }
            const c = addCar(T, {road:0, s:49, vNow:10, next:1, id:1});
            const o = addCar(T, {road:3, dir:-1, s:50, vNow:5, id:2});
            let draws = 0;
            T._chooseNext = a => { draws++; return laneOf(T,a.k === 1 ? 2 : exit); };
            T._seq(c);
            const held = T._singleLaneWait(c) === o;
            T._singleLaneWait(c);
            do { c.s = c.path.length + 0.01; T._advance(c); } while (c.conn);
            T._seq(c);
            return [held, draws, c.next2.k];
          });
        }''')
        self.assertEqual(r, [[True, 2, 3], [False, 2, 4]])

    def test_car_sees_tram_on_forced_exit_beyond_short_lanes(self):
        # A tram stands beyond the normal plan. The car would meet it head-on after
        # crossing the first track. It must still be able to go when that exit clears.
        r = self.page.evaluate('''() => {
          const { build, addCar, run } = window.S;
          const roads = [[-90,-10], [-10,-4], [-4,5], [5,7], [7,85]].map(([a,b]) => ({p:[[a,0],[b,0]],o:1}));
          const T = build({roads, track:[[100,0],[0,0],[0,80]], back:[[-7,-100],[-7,100]],
            tram:{s:78,v:0}, format:'city'});
          const c = addCar(T, {road:0, s:40, v:9, vNow:9, id:1});
          const a = run(T, {t:10});
          const held = [c.vNow, c.path.at(c.s).x + c.half, c.waitFor === T.game.tram];
          T.game.tram.s = 150;
          const b = run(T, {t:12});
          return [held,c.lane.k,a.overlaps,b.overlaps];
        }''')
        (speed, front, waits), after, first, last = r
        self.assertLess(speed, 0.3)
        self.assertLess(front, -7)
        self.assertTrue(waits)
        self.assertEqual(after, 4)
        self.assertEqual(first + last, [])

    def test_car_sees_red_past_short_unlit_lanes(self):
        # The 4 m pieces together are shorter than braking distance. The red must hold the car
        # on approach and release it on green, including when its last choice is still a lane away.
        r = self.page.evaluate('''() => {
          const { build, addCar, laneOf, run } = window.S;
          const T = build({roads: [[-60, 0], [0, 4], [4, 8], [8, 14], [14, 80]].map(([a,b]) => ({p:[[a,0],[b,0]],o:1})), format:'city'});
          const lit = laneOf(T, 3), c = addCar(T, {road:0, s:28, v:12, vNow:12, id:1});
          let aspect = 'red';
          lit.light = {back:0, J:{aspect:()=>aspect}};
          run(T, {t:16});
          const gap = lit.path.at(lit.path.length).x - c.path.at(c.s).x - c.half;
          const stopped = [c.vNow, gap, c.lightHold === lit];
          aspect = 'green';
          run(T, {t:5});
          return [stopped,c.lane.k];
        }''')
        (speed, gap, held), after = r
        self.assertLess(speed, 0.1)
        self.assertGreater(gap, 0)
        self.assertLess(gap, 1.5)
        self.assertTrue(held)
        self.assertEqual(after, 4)

    def test_a_car_past_its_line_on_green_meets_no_second_line_in_the_mouth(self):
        # (#1035: a head's line moved back to its signal, on the edge before; the approach's own short lane kept its old line
        # 6 to 18 m on. `stops` outside the lane's edge: the one line, that far before it)
        r = self.page.evaluate('''() => {
          const { build, addCar, laneOf, run } = window.S;
          const drive = (stop, red) => {
            const T = build({roads: [[-60, 0], [0, 12], [12, 300]].map(([a,b]) => ({p:[[a,0],[b,0]],o:1})), format:'city'});
            const lanes = [laneOf(T, 0), laneOf(T, 1)], J = {aspect: () => aspect};
            let aspect = 'green';
            T.game.junctions = {carGroups: () => new Map([['g', J]])};
            T.pedCross = []; T.pedHeads = [];
            T._cityLights({groups: ['g'], group: lanes.map((l) => [l.ln, 0]), stops: [[lanes[0].ln, 55000], [lanes[1].ln, stop]]}, {heads: []});
            const c = addCar(T, {road:0, s:30, v:8, vNow:8, id:1});
            const nose = () => c.path.at(c.s).x + c.half;
            let stood = null;
            // (red once its nose is `red` m past the line at x -5; stood: where it stands at red)
            run(T, {t:20, each: () => { if (nose() > -5 + red) aspect = 'red'; if (aspect === 'red' && c.vNow < 0.1) stood ??= Math.round(nose() * 10) / 10; }});
            return [lanes[1].light.back - lanes[1].path.length - lanes[1].lo, stood, c.lane?.k];
          };
          return {moved: drive(-5000, 1), old: drive(10000, 1), before: drive(-5000, -30)};
        }''')
        self.assertAlmostEqual(r["moved"][0], 5, delta=0.01)     # (before the edge; the lane starts `lo` m along it)
        self.assertEqual(r["moved"][1:], [None, 2])
        self.assertIsNotNone(r["old"][1])            # (as it was: it stands at the second line, in the junction's mouth)
        self.assertGreater(r["old"][1], 0)
        self.assertLess(r["before"][1], -5)          # (red before it comes to the line: it stops there)
        self.assertGreater(r["before"][1], -7.5)

    def test_a_car_is_judged_once_where_two_lanes_show_one_light(self):
        # (#1607: the drive's count, tools/bench/u3.js carsWatch, on the lanes of the test above: over the line on green or
        # on amber, red by the time it leaves the short lane past it, is no red run, and one car is counted once; so too where
        # a lane touches the next with no path between them, as past the light by Palmovka, line 37: `touch`, the lanes that do)
        r = self.page.evaluate('''async () => {
          const { build, addCar, laneOf, run } = window.S, { carsWatch } = await import('/tools/bench/u3.js');
          const drive = (first, at, group, {touch = [], stop = -5000, then = 'red', lit = [0, 1], again = 0, fresh = 0} = {}) => {
            const T = build({roads: [[-60, 0], [0, 12], [12, 300]].map(([a,b]) => ({p:[[a,0],[b,0]],o:1})), track: [[0, 200], [300, 200]], format:'city'});
            const lanes = [laneOf(T, 0), laneOf(T, 1)];
            for (const k of touch) T.connectors.set(`${laneOf(T, k).id}>${laneOf(T, k + 1).id}`, null);
            let aspect = 'green', past = again ? 'green' : then;
            const J = {aspect: () => aspect};
            T.game.junctions = {carGroups: () => new Map([['g', J], ['h', J]])};
            T.pedCross = []; T.pedHeads = [];
            T._cityLights({groups: ['g', group], group: lit.map((i) => [lanes[i].ln, i]), stops: [[lanes[0].ln, 55000], [lanes[1].ln, stop]]}, {heads: []});
            const c = addCar(T, {road:0, s:30, v:8, vNow:8, id:1}), nose = () => c.path.at(c.s).x + c.half;
            const w = carsWatch(T, {route: T.route, height: () => 0, tram: T.game.tram, crossing: () => [], clock: () => T.game.clock});
            // (`fresh`: a car that came in past the line, `fresh` m before its lane's end; it has its id from its first step on)
            if (fresh) Object.assign(c, {id:undefined, lane:lanes[1], path:lanes[1].path, road:lanes[1].road, s:lanes[1].path.length - fresh});
            w.before();
            run(T, {t:20, each: () => {
              w.after();
              // (`again`: another car in its slot, once its front is there, which finds red past the line)
              if (again && nose() > again) { again = 0; past = then; Object.assign(c, {id:2, lane:lanes[0], path:lanes[0].path, road:lanes[0].road, conn:null, next:undefined, next2:undefined, next2From:null, lightGo:null, s:30}); }
              aspect = nose() > 1 ? past : nose() > -5 - at ? first : 'green';
              w.before();
            }});
            return w.result().carsIntoJunctions;
          };
          return {green: drive('green', 0, 'g'), amber: drive('amber', 3, 'g'), two: drive('green', 0, 'h'),
            touching: [[0], [1], [0, 1]].map((touch) => [drive('green', 0, 'g', {touch}), drive('amber', 3, 'g', {touch})]),
            far: drive('green', 0, 'g', {stop: 10000, then: 'green'}), again: [40, 7].map((again) => drive('green', 0, 'g', {lit: [1], again})),
            fresh: drive('green', 0, 'g', {fresh: 0.1})};
        }''')
        self.assertEqual(r["green"], {"green": 1, "amber": 0, "red": 0})
        self.assertEqual(r["amber"], {"green": 0, "amber": 1, "red": 0})
        self.assertEqual(r["two"], {"green": 1, "amber": 0, "red": 1})   # (two lights: each judged as its own)
        for got in r["touching"]:
            self.assertEqual(got, [{"green": 1, "amber": 0, "red": 0}, {"green": 0, "amber": 1, "red": 0}])
        self.assertEqual(r["far"], {"green": 2, "amber": 0, "red": 0})   # (two lines of one light, 15 m apart: each judged)
        self.assertEqual(r["fresh"], {"green": 1, "amber": 0, "red": 0})   # (gone from the lane in its first step)
        self.assertEqual(r["again"], [{"green": 1, "amber": 0, "red": 1}, {"green": 0, "amber": 0, "red": 1}])   # (gone on the lane: not counted)

    def test_car_looks_through_both_tracks_and_keeps_its_choice(self):
        # A fork on the opposite track. The first look must include the turn onto our track.
        r = self.page.evaluate('''() => {
          const { build, addCar, laneOf } = window.S;
          return ['fork', 'forced', 'along'].map(mode => {
            const roads = [[-60,-10], [-10,-4], [-4,0], [0,30]].map(([a,b]) => ({p:[[a,0],[b,0]],o:1}));
            if (mode !== 'forced') roads.push({p:[[0,0],[0,35]],o:1});
            const back = mode === 'along' ? [[-60,0],[30,0]] : [[-1,100],[-1,-100]];
            const T = build({roads, track:[[4,-100],[4,100]], back, format:'city'});
            const c = addCar(T, {road:0, s:35, vNow:12, id:1, next:1});
            c.plan = T.connector(c.lane, c.next);
            let draws = 0;
            T._chooseNext = a => { draws++; return laneOf(T,a.k+1); };
            const seq = T._seq(c), xs = T._wayCrossings(seq,45,c);
            const ours = xs.find(x => x.rt === T.route);
            T._seq(c);
            const early = draws;
            do { c.s = c.path.length + 0.01; T._advance(c); } while (c.conn);
            T._seq(c);
            return [!!ours && ours.g.dC < ours.dC, early, draws, c.next2?.k];
          });
        }''')
        self.assertEqual(r, [[True, 2, 2, 3], [True, 1, 2, 3], [False, 1, 2, 3]])

    def test_walker_does_not_return_from_a_blind_end_to_the_car_it_holds(self):
        r = self.page.evaluate('''() => {
          const { build, addWalker } = window.S;
          return ['held','moving','reused','exit'].map(mode=>{
            const T=build({walks:[{p:[[0,0],[10,0]]},{p:[[0,0],[-10,0]]}]});
            const w=addWalker(T,{walk:0,s:9,dir:1}), car={active:true,id:1,kerbTurn:mode!=='moving'};
            T._turnBack(w,{x:9,y:0},car);
            if (mode==='reused') car.id=2;
            if (mode==='exit') w.walk.links[0].push({walk:T.walks[1],s:0});
            w.s=0; w.walked=9;
            T._updateWalkers(1/30,0,0);
            return [!!w.leave,w.walk===T.walks[1]];
          });
        }''')
        self.assertEqual(r, [[True, False], [False, False], [False, False], [False, True]])

    def test_walkers_round_a_ring_of_walks_no_longer_hold_a_car(self):
        # (#496: before #608 the walkers circled the ring for good and the car stood behind them)
        jam = self.play('walkerRing', fixOff=True, t=90)
        self.assertIsNone(jam['past'])
        # (the waits-for graph names the jam's heads: the walkers taking turns in front of the car, #560)
        self.assertEqual(set(jam['heads']), {'walker'})
        r = self.play('walkerRing')
        self.clean(r)
        self.assertIsNotNone(r['past'])
        self.assertLess(r['past'], 40)
        self.assertTrue(r['walkLoops'])
        self.assertEqual(r['heads'], {})

    def test_of_a_circle_of_cars_the_one_with_nobody_on_its_right_goes(self):
        # (#560, maintainer: the traffic rule that the car on the right goes first; a junction at 0,0, the
        # cars 6 m before it on their lanes, 1.75 m right of the roads' middles)
        r = self.page.evaluate('''async () => {
          const { Traffic } = await import('/src/traffic.js');
          const make = () => { const tr = Object.create(Traffic.prototype); tr.game = { clock: 100 }; tr._seq = (c) => [[c.path, 0]]; return tr; };
          const car = (id, x, y, hx, hy, stood) => ({ id, kind: 'road', active: true, why: 'junction', s: 0, stood,
            path: { at: () => ({ x, y, hx, hy }) } });
          const S = () => car(1, 1.75, -6, 0, 1, 30), E = () => car(2, 6, 1.75, -1, 0, 10);
          const N = () => car(3, -1.75, 6, 0, -1, 10), W = () => car(4, -6, -1.75, 1, 0, 20);
          const goes = (tr, cars) => [...tr._letGo(cars).keys()].map((c) => c.id);
          const out = {};
          // two cars from the south and the east, each held by the other: the east one has nobody on its right
          { const tr = make(), s = S(), e = E(); s.waitFor = e; e.waitFor = s; out.two = goes(tr, [s, e]); out.cls = tr.circlesLetGo; }
          // the same, the east one held off a track for want of room past it: not sent onto it, the south one goes (#602)
          { const tr = make(), s = S(), e = E(); s.waitFor = e; e.waitFor = s; e.keepClear = true; out.offTracks = goes(tr, [s, e]); }
          // every arm taken, each waiting for the one on its right: the one that has stood longest
          { const tr = make(), cs = [S(), E(), N(), W()]; cs.forEach((c, i) => { c.waitFor = cs[(i + 1) % 4]; }); cs[3].stood = 40; out.four = goes(tr, cs); }
          // the east car follows the south one on its way (not a rule's hold): the south one goes
          { const tr = make(), s = S(), e = E(); s.waitFor = e; e.why = 'lead'; e.seen = { car: s }; s.path = e.path; out.follower = goes(tr, [s, e]); }
          // the build's lanes are on the right of their roads as fromRight reads it: a car heading +x stands at y < 0
          const S2 = window.S, T = S2.build({ roads: [{ p: [[-60, 0], [0, 0]] }, { p: [[0, 0], [60, 0]] }] });
          const p = S2.laneOf(T, 0, 1).path.at(20);
          out.right = { hx: Math.round(p.hx), y: Math.round(p.y * 100) / 100 };
          return out;
        }''')
        self.assertEqual(r['two'], [2])
        self.assertEqual(r['cls'], {'rules': 1})
        self.assertEqual(r['offTracks'], [1])
        self.assertEqual(r['four'], [4])
        self.assertEqual(r['follower'], [1])
        self.assertEqual(r['right']['hx'], 1)
        self.assertLess(r['right']['y'], 0)

    def test_a_car_waits_before_a_one_lane_street_for_one_coming_through_it(self):
        # (#1160, line 1 before Vozovna Kobylisy, seed 44: three lanes used both ways in a row, the middle one 9 m. A car
        # looked at the two before it, one came on the third, and the two stood face to face before our tram for good. One
        # in the street already goes on: it is the other that waits. One in it that turns off elsewhere holds nobody)
        r = self.page.evaluate('''async () => {
          const { Traffic } = await import('/src/traffic.js');
          const two = (length) => { const f = { path: { length } }, b = { path: { length } }; f.twin = b; b.twin = f; return f; };
          const A = two(47), B = two(9.4), C = two(53), out = { path: { length: 60 } }, side = { path: { length: 30 } };
          const wait = (from, comesFrom, comesTo, more = {}, may = [], on = C, first = null, mine = {}) => {
            const tr = Object.create(Traffic.prototype);
            const c = { id: 1, kind: 'road', active: true, half: 2.2, path: { length: 60 }, s: 52, lane: from, next: A, next2: B, next2From: A, ...mine };
            const o = { id: 2, kind: 'road', active: true, half: 2.2, path: { length: 100 }, s: 60, lane: comesFrom, next: comesTo, ...more };
            tr.cars = first ? [c, { ...o, id: 3, ...first }, o] : [c, o]; tr.nextLanes = (l) => (l === C.twin ? may : l === B ? [on] : []);
            return tr._singleLaneWait(c)?.id ?? 0;
          };
          return { through: wait(out, C.twin, B.twin), off: wait(out, C.twin, side), outside: wait(out, side, B.twin), inside: wait(two(20), C.twin, B.twin),
            near: wait(out, B.twin, A.twin),
            // (its way on not chosen yet: where it may come; and one still on the path into the street)
            unchosen: wait(out, C.twin, undefined, {}, [side, B.twin]), elsewhere: wait(out, C.twin, undefined, {}, [side]),
            onPath: wait(out, side, C.twin, { conn: { to: C.twin }, next2: B.twin, next2From: C.twin }),
            // (this car turns off before the other: held only where they would meet)
            turnsOff: wait(out, C.twin, B.twin, { s: 10 }, [], side), turnsOffLate: wait(out, C.twin, B.twin, { s: 80 }, [], side),
            // (two that come, the first in the list far off, the second near: after the second lane, and after the first)
            second: wait(out, C.twin, B.twin, { s: 80 }, [], side, { s: 10 }),
            secondNear: wait(out, B.twin, A.twin, { s: 60, lane: side, next: B.twin, next2: A.twin, next2From: B.twin, conn: { to: B.twin } }, [], side, { conn: null, lane: B.twin, next: A.twin, s: 0 }, { next2: side }) };
        }''')
        self.assertEqual(r, {'through': 2, 'off': 0, 'outside': 0, 'inside': 0, 'near': 2, 'unchosen': 2, 'elsewhere': 0, 'onPath': 2,
                             'turnsOff': 0, 'turnsOffLate': 2, 'second': 2, 'secondNear': 2})

    def test_a_car_on_green_does_not_wait_for_one_at_red_nearer_the_crossing(self):
        # (#1160, line 19 before Pankrác: the car on the track had green and gave way to one at red on the cross street, 5 m
        # nearer its line. One on its way through on amber, and any where this car's own light is not green, hold it as before)
        r = self.page.evaluate('''async () => {
          const { Traffic } = await import('/src/traffic.js');
          const J = {}, L = (a) => ({ a }), blocks = (mine, theirs, held) => {
            const tr = Object.create(Traffic.prototype);
            tr.lightAspect = (l) => l.a; tr._conflict = () => true; tr._nearLaneEnd = () => false;
            const from = { to: J, light: mine && L(mine) }, lane = { to: J, light: theirs && L(theirs) };
            const c = { id: 1, lane: from }, o = { id: 2, lane, half: 2.2, toEnd: 3.5, s: 62, vNow: 0, lightHold: held ? lane : null, plan: { at: J } };
            return tr._blocks(c, { at: J, from, to: {} }, 9, 9, o);
          };
          return { red: blocks('green', 'red', true), amber: blocks('green', 'amber', false), both: blocks('red', 'red', true), unlit: blocks(null, 'red', true) };
        }''')
        self.assertEqual(r, {'red': False, 'amber': True, 'both': True, 'unlit': True})

    def test_a_car_does_not_wait_for_one_standing_off_the_tracks_that_its_way_passes_clear_of(self):
        # (#1160, Nádraží Holešovice, seed 10: a car on our track gave way 255 s to one standing in the junction, held off the
        # tracks for want of room past them. Its way crosses the other's 6 m ahead of it: held by it moving, held by it
        # standing for another reason, not held while it stands off the tracks, held where it stands in the way itself)
        r = self.page.evaluate('''async () => {
          const { Traffic } = await import('/src/traffic.js');
          const J = {}, line = (x0, y0, hx, hy) => ({ length: 30, p: Array.from({ length: 31 }, (_, i) => [x0 + hx * i, y0 + hy * i]),
            at: (s, q = {}) => Object.assign(q, { x: x0 + hx * s, y: y0 + hy * s, hx, hy }) });
          const held = (at, vNow, keepClear) => {
            const tr = Object.create(Traffic.prototype); tr.conflicts = new Map(); tr.lightAspect = () => null;
            const from = {}, c = { id: 1, lane: from, halfW: 0.9, half: 2.4 }, plan = { id: 'a', at: J, from, to: {}, path: line(0, -15, 0, 1) };
            const conn = { id: 'b', at: J, from: {}, to: {}, path: line(-15, 0, 1, 0) };
            return tr._blocks(c, plan, 9, 9, { id: 2, conn, path: conn.path, s: at, half: 2.2, halfW: 0.9, vNow, keepClear });
          };
          return [held(9, 3, true), held(9, 0, false), held(9, 0, true), held(13, 0, true)];
        }''')
        self.assertEqual(r, [True, True, False, True])

    def test_a_walker_beside_a_car_s_way_is_beside_it_whichever_way_the_car_goes(self):
        # (#1160, before Kobylisy: a car going south stopped for walkers 2 m beside it, one going east did not: its box was
        # laid along the map's axes. Seen or not at 1.2, 2 and 2.6 m to its right, going east, north, south-west: standing,
        # then walking towards its way at 1.3 m/s, away from it, along it, and waiting at the kerb turned to it)
        r = self.page.evaluate('''async () => {
          const { Traffic } = await import('/src/traffic.js');
          const ways = [[0, 0], [-1, 0], [1, 0], [0, 1], [-1, 0, true]]; // (right of the car, along it; waiting)
          return ways.map(([out, on, waitKerb]) => [[1, 0], [0, 1], [-Math.SQRT1_2, -Math.SQRT1_2]].map(([hx, hy]) => [1.2, 2, 2.6].map((aside) => {
            const tr = Object.create(Traffic.prototype); tr._othersNow = [];
            const path = { length: 60, at: (s, q = {}) => Object.assign(q, { x: hx * s, y: hy * s, hx, hy }) };
            const c = { id: 1, path, s: 0, d: 0, half: 2.6, halfW: 0.9 };
            tr.carPoint = () => path.at(0);
            const w = { x: hx * 12 + hy * aside, y: hy * 12 - hx * aside, z: NaN, hx: 1, hy: 0, l: 0.4, w: 0.4, vx: 0, vy: 0, what: 'walker',
              walker: { walk: { cross: {} }, v: out || on ? 1.3 : 0, waitKerb, hx: out * hy + on * hx, hy: -out * hx + on * hy } };
            return tr._obstacleAhead(c, [[path, 0]], [w])?.gap ?? null;
          })));
        }''')
        seen = [[[g is not None for g in row] for row in way] for way in r]
        for i, want in enumerate([[True, False, False], [True, True, True], [True, False, False], [True, False, False], [True, False, False]]):
            self.assertEqual(seen[i], [want] * 3, (i, r[i]))
        self.assertEqual(len({row[0] for row in r[0]}), 1, r)  # (and stops as far before one in its way)

    def test_walkers_caught_on_one_spot_no_longer_hold_a_car(self):
        # (#393: walkers stepping round four short pieces on the spot held the car for good)
        jam = self.play('walkerSpot', fixOff=True, t=90)
        self.assertIsNone(jam['past'])
        self.assertEqual(set(jam['heads']), {'walker'})  # (#560)
        r = self.play('walkerSpot')
        self.clean(r)
        self.assertIsNotNone(r['past'])
        self.assertLess(r['past'], 20)
        self.assertTrue(r['walkLeaves'])


if __name__ == '__main__':
    unittest.main()
