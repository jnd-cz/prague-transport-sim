# SPDX-License-Identifier: AGPL-3.0-or-later
"""Walkers with nowhere to go (#366, #269, #393): python -P -E tools/test_walkers.py (own free-port server, a page with
no game in it). src/traffic.js `_updateWalkers` stepped on made-up walks and tracks:
- between the two tracks of a crossing (the tracks near both ways) a walker leaves: it does not stand there turning
  (line 17 s 2918, three walkers twitching in the maintainer's report of 2026-11-18);
- along a track inside TRACK_CLEAR it keeps walking (turning there every frame froze it in a car's way, line 23 s 662);
- towards a track it turns back before it and walks away, and pacing between a dead end and the tracks is no reason to
  leave; on a crossing over a reserved track it turns back onto the sidewalk it came from;
- one held in one place for no reason leaves after STILL_T; one waiting at the kerb for its red stays;
- a car standing in a junction's connector (past the lanes' ends, inConnector) holds a walker whose next step is in it,
  as one in a lane does, and the walker goes on once it has gone;
- on a crossing over two tracks whose walk begins inside TRACK_CLEAR, the first step on it looks at both tracks: it waits
  there for a tram coming on the second, not on the first's rails;
- on a deck over the tracks (#449) it stands at the deck's height, not on the ground under it, and walks on over them; a
  track at its own level still turns it back;
- none appears between the tracks."""
import faulthandler
from pathlib import Path
import re
import sys
import unittest
from playwright.sync_api import sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parent))
from headless import serve, stop_server  # noqa: E402
import gpu  # noqa: E402  (Chromium on the GPU where it has one, #463)

FIXTURE = '''async () => {
  const {Traffic} = await import('/src/traffic.js');
  // a straight walk from (x0, y0) along (hx, hy), L long (its point written into the one given, as Path.at does: the way a
  // walker goes is read from there)
  window.walk = (x0, y0, hx, hy, L) => ({ off: 0, links: [[], []], doors: [], path: { length: L,
    at: (s, q = {}) => { s = Math.max(0, Math.min(L, s)); return Object.assign(q, { x: x0 + hx * s, y: y0 + hy * s, hx, hy }); } } });
  // tracks: the y of each track's centre line (along x); lane(x, y): in a car lane; red: the walkers' light at a kerb
  window.fixture = ({ tracks = [], lane = () => false, red = false, walk, w = {} } = {}) => {
    const tr = Object.create(Traffic.prototype);
    tr.trackDist = (x, y) => Math.min(100, ...tracks.map((ty) => Math.abs(y - ty)));
    tr.inLane = lane; tr.rand = () => 0.99; tr.ground = { surface: () => 0 };
    tr.walkLoops = new Map(); tr.walkLeaves = new Map(); tr._othersNow = [];
    // (the level's density asks for one walker: none more beside the made-up walk's, one where there is none, #1192)
    tr._density = () => ({ cars: 0, walkers: 1 });
    tr._pedRed = () => red; tr._carComing = () => false; tr._ringDoor = () => null; tr._ringIndex = () => null;
    tr.walks = walk ? [walk] : [];
    tr.slots = new Array(90).fill(null);
    if (walk) tr.slots[0] = { walk, s: 0, dir: 1, v: 1.4, side: 0, alpha: 1, goal: 1e9, walked: 0, ...w };
    return tr;
  };
  // step the walkers for secs at 30 Hz; the walker in slot 0 (null once gone) and the range of its y
  window.run = (tr, secs) => {
    let lo = Infinity, hi = -Infinity;
    for (let k = 0; k < secs * 30; k++) {
      tr._updateWalkers(1 / 30, 0, 0);
      const o = tr.slots[0];
      if (o?.y !== undefined) { lo = Math.min(lo, o.y); hi = Math.max(hi, o.y); }
    }
    const o = tr.slots[0];
    return { gone: !o, leave: !!o?.leave, x: o?.x, y: o?.y, dir: o?.dir, lo, hi, leaves: [...tr.walkLeaves.keys()] };
  };
}'''


class Walkers(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        faulthandler.dump_traceback_later(120, exit=True)
        cls.server, cls.url = serve(0)
        cls.pw = sync_playwright().start()
        cls.browser = gpu.launch(cls.pw)[0]
        cls.page = cls.browser.new_page()
        html = (Path(__file__).resolve().parent.parent / 'index.html').read_text(encoding='utf-8')
        importmap = re.search(r'<script type="importmap">.*?</script>', html, re.S)[0]
        cls.page.route('**/walkers-test', lambda r: r.fulfill(body=importmap))
        cls.page.goto(cls.url + '/walkers-test')
        cls.page.evaluate(FIXTURE)

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls.pw.stop()
        stop_server(cls.server)
        faulthandler.cancel_dump_traceback_later()

    def run_js(self, body):
        return self.page.evaluate(f'() => {{ {body} }}')

    def test_track_crossing_access_under_the_tram(self):
        # A crossing starts at the platform edge, already inside the rails' waiting boundary. A tram
        # standing over it blocks this handoff in both directions. Its place and length may change.
        r = self.page.evaluate("""async () => {
          const { StopAccess } = await import('/src/stopAccess.js');
          const at = (x, y, trk = true) => ({ x, y, d: 0, walk: { cross: { trk } } });
          const foot = { version: 1, accesses: () => [at(20, -1.47), at(35, -1.47), at(41, -1.47),
            at(32, -2), at(29, -1.47, false)] };
          const tram = { s: 40, length: 15 }, st = { band: [1.5, 4] };
          const route = { offset: (x) => ({ x, y: 0, hx: 1, hy: 0 }) };
          const access = new StopAccess({ foot }, { tram, route, platformEnds: () => [10, 40] });
          const check = () => [access.of(st).map((a) => a.x), access.near(st, 35)?.x];
          const one = check();
          tram.length = 30;
          const two = check();
          tram.s = 34;
          return [one, two, check()];
        }""")
        self.assertEqual(r, [[[20, 29, 32, 41], 32], [[29, 32, 41], 32], [[29, 32, 35, 41], 35]])

    def test_platform_access_before_following_a_link(self):
        # The last step runs past the walk's end. At either end, arrive on this walk, once (#1203).
        r = self.run_js('''
          return [-1, 1].map((dir) => {
            const tr = fixture(), a = walk(0, 0, 1, 0, 10), at = dir > 0 ? 10 : 0;
            a.links[dir > 0 ? 1 : 0].push({ walk: walk(at, 0, dir, 0, 20), s: 0 });
            const hits = [];
            tr.walkerAt(a, at - dir * 0.12, dir, { s: at, done(w, slot) {
              hits.push([w.walk === a, w.s, slot]); return true;
            } });
            const before = run(tr, 2 / 30), after = run(tr, 2 / 30);
            return [before.gone, after.gone, hits];
          });''')
        self.assertEqual(r, [[False, True, [[True, 0, 0]]], [False, True, [[True, 10, 0]]]])

    def test_on_a_deck_it_walks_over_the_tracks(self):
        # the city's track distance (src/cityTraffic.js): a track over 2.5 m under or over the walker is none in its way.
        # The walk's own height is a deck's 6 m up; with none (the ground, the track's level) the walker turns back
        r = self.run_js('''
          return [6, NaN].map((deck) => {
            const way = walk(0, -10, 0, 1, 20), tr = fixture({ walk: way, w: { s: 1 } });
            way.zAt = () => deck;
            tr.foot = { step: 3 }; tr.ground = { surface: () => 0.12 };
            tr.trackDist = (x, y, z = NaN) => (Math.abs(z - 0) > 2.5 ? Infinity : Math.abs(y));
            const o = run(tr, 10);
            return [o.hi > 2, Math.round(tr.slots[0].z * 100) / 100, o.dir];
          });''')
        self.assertEqual(r[0], [True, 6.12, 1])
        self.assertEqual(r[1][:2], [False, 0.12])

    def test_its_first_step_knows_its_height(self):
        # one that appears right before a track deep under it, not yet drawn, walks on from its first step
        r = self.run_js('''
          const way = walk(0, -10, 0, 1, 20), tr = fixture({ walk: way, w: { s: 7.5 } });
          way.zAt = () => 6;
          tr.foot = { step: 3 }; tr.ground = { surface: () => 0.12 };
          tr.trackDist = (x, y, z = NaN) => (Math.abs(z - 0) > 2.5 ? Infinity : Math.abs(y));
          tr.slots[0].z = undefined;
          const o = run(tr, 6);
          return [o.hi > 2, tr.slots[0].dir];''')
        self.assertEqual(r, [True, 1])

    def test_between_two_tracks_it_leaves(self):
        # a crossing over two tracks 3.2 m apart, the walker midway: each way leads onto a track
        r = self.run_js('''
          const tr = fixture({ tracks: [0, 3.2], walk: walk(0, -10, 0, 1, 23.2), w: { s: 11.6 } });
          return run(tr, 3);''')
        self.assertTrue(r['gone'], r)
        self.assertEqual([k.split(' ')[0] for k in r['leaves']], ['turns'])

    def test_along_a_track_it_keeps_walking(self):
        # a footway 2.5 m from a track centre, inside TRACK_CLEAR all along
        r = self.run_js('''
          const tr = fixture({ tracks: [0], walk: walk(0, 2.5, 1, 0, 100), w: { s: 10 } });
          return run(tr, 5);''')
        self.assertFalse(r['gone'] or r['leave'], r)
        self.assertEqual(r['dir'], 1)
        self.assertGreater(r['x'], 16)

    def test_towards_a_track_it_turns_back_and_paces_without_leaving(self):
        # a dead-end walk running down onto a track: it turns before the track, walks back to the dead end, turns
        # there and comes back: 5-6 m legs, never inside TRACK_CLEAR, never leaving
        r = self.run_js('''
          const tr = fixture({ tracks: [0], walk: walk(0, 10, 0, -1, 20), w: { s: 2 } });
          const a = run(tr, 4), b = run(tr, 26);
          return { a, b };''')
        self.assertEqual(r['a']['dir'], -1, r)
        self.assertFalse(r['b']['gone'] or r['b']['leave'], r)
        self.assertGreater(min(r['a']['lo'], r['b']['lo']), 2.8)
        self.assertEqual(r['b']['leaves'], [])

    def test_at_a_crossing_over_a_reserved_track_it_goes_back_the_way_it_came(self):
        # a sidewalk along y 5 ends at x 0 where a crossing runs down over two tracks (y 0 and -3.2): on the crossing the
        # tracks turn it back to its start, where only the sidewalk it came from leads on; it takes it (no dead end)
        r = self.run_js('''
          const A = walk(-60, 5, 1, 0, 60), L = walk(0, 5, 0, -1, 13);
          A.links[1] = [{ walk: L, s: 0 }]; L.links[0] = [{ walk: A, s: 60 }];
          const tr = fixture({ tracks: [0, -3.2], walk: A, w: { s: 50 } });
          const out = run(tr, 20);
          return { ...out, onA: tr.slots[0]?.walk === A };''')
        self.assertFalse(r['gone'] or r['leave'], r)
        self.assertEqual(r['leaves'], [])
        self.assertTrue(r['onA'], r)
        self.assertLess(r['x'], -10)
        self.assertGreater(r['lo'], 2.8)

    def test_held_for_no_reason_it_leaves_after_still_t(self):
        r = self.run_js('''
          const tr = fixture({ walk: walk(0, 50, 1, 0, 100), w: { s: 10, v: 0 } });
          const a = run(tr, 9), b = run(tr, 2), c = run(tr, 2);
          return { a, b, c };''')
        self.assertFalse(r['a']['leave'] or r['a']['gone'], r)
        self.assertTrue(r['b']['leave'] or r['b']['gone'], r)
        self.assertTrue(r['c']['gone'], r)
        self.assertEqual([k.split(' ')[0] for k in r['c']['leaves']], ['stuck'])

    def test_pacing_between_a_held_car_and_a_blind_end_it_leaves_also_over_two_walks(self):
        # (#1160, line 23 at Vodičkova, seed 6: 9 m from the car to a blind end by the rails, the way there cut into two
        # walks; the car stood for it 225 s.) One whose car walkers have not held for long goes on pacing
        r = self.run_js('''
          const mk = (kerbTurn, back) => {
            const A = walk(0, 50, 1, 0, 14), B = walk(0, 50, -1, 0, 2.6);
            A.links[0] = [{ walk: B, s: 0 }]; B.links[0] = [{ walk: A, s: 0 }];
            if (back) B.links[1] = [{ walk: walk(-2.6, 50, 1, 0.1, 9), s: 0 }]; // (one that leads back beside it: no way on)
            const tr = fixture({ lane: () => true, walk: A, w: { s: 6 } });
            tr.cars = [{ id: 7, active: true, kind: 'road', kerbTurn, pose: { x: 12, y: 50, hx: -1, hy: 0 }, half: 2.2, halfW: 0.9 }];
            return tr;
          };
          return [mk(true), mk(true, true), mk(false)].map((tr) => run(tr, 16));''')
        for a in r[:2]:
            self.assertTrue(a['gone'] or a['leave'], r)
            self.assertEqual(a['leaves'], ['turns -3,50'], r)
        self.assertFalse(r[2]['gone'] or r[2]['leave'], r)

    def test_waiting_at_the_kerb_for_its_red_is_a_reason(self):
        # the lane starts at x 12; its red holds the walker at the kerb for 30 s
        r = self.run_js('''
          const tr = fixture({ lane: (x) => x > 12, red: true, walk: walk(0, 50, 1, 0, 100), w: { s: 10.6 } });
          return run(tr, 30);''')
        self.assertFalse(r['gone'] or r['leave'], r)
        self.assertEqual(r['leaves'], [])

    def test_a_car_standing_in_a_junctions_connector_holds_it_until_gone(self):
        # a connector across the walk at x 10 (no lane there), a car standing in it; the walker looks 1.5 m ahead. Without
        # the connector's points the walker walked through the car: at Karlovy lázně 24 times on city 17 seed 2 (#733)
        r = self.run_js('''
          const mk = (grid) => {
            const tr = fixture({ walk: walk(0, 50, 1, 0, 100), w: { s: 2 } });
            if (grid) {
              tr.connGrid = new Map();
              for (let y = 44; y <= 56; y += 2) {
                const k = Math.floor(10 / 4) * 100003 + Math.floor(y / 4);
                if (!tr.connGrid.has(k)) tr.connGrid.set(k, []);
                tr.connGrid.get(k).push([10, y]);
              }
            }
            tr.cars = [{ active: true, kind: 'road', pose: { x: 10, y: 50, hx: 0, hy: 1 }, half: 2.2, halfW: 0.9 }];
            return tr;
          };
          const a = mk(true), b = mk(false);
          const held = run(a, 7), why = a.slots[0]?.why, through = run(b, 7);
          a.cars[0].active = false;
          return { held, why, through, after: run(a, 5) };''')
        self.assertLess(r['held']['x'], 8.8, r)
        self.assertFalse(r['held']['gone'] or r['held']['leave'], r)
        self.assertEqual(r['why'], 'car', r)
        self.assertGreater(r['through']['x'], 11, r)
        self.assertGreater(r['after']['x'], 11, r)

    def test_on_a_crossing_over_the_tracks_it_waits_for_the_tram_then_crosses(self):
        # (#683) a crossing (cross.trk) down over a track along x at y 0, at x 20; our tram on it at s (= x), 10 m/s: the
        # walker waits at the edge (TRACK_CLEAR) while the tram comes or stands over the crossing, then crosses; a tram
        # standing 10 m before the crossing does not hold it
        r = self.run_js('''
          const mk = (s, v) => {
            const C = walk(20, 10, 0, -1, 20);
            C.cross = { k: 'zebra', src: 'osm', trk: true, r: [] };
            const tr = fixture({ tracks: [0], walk: C, w: { s: 2 } });
            tr.route = { nearest: (x, y, out) => Object.assign(out || {}, { d: Math.abs(y), s: x }) };
            tr.back = null; tr.ahead = []; tr.oncoming = []; tr.game = { tram: { s, v, length: 15 } };
            return tr;
          };
          const tr = mk(0, 10), a = run(tr, 3), why = tr.slots[0]?.why;
          tr.game.tram.s = 30;  // (over the crossing: its body from 15 to 30)
          const b = run(tr, 3);
          tr.game.tram.s = 50;  // (gone past)
          const c = run(tr, 10);
          const d = run(mk(10, 0), 10);
          return { a, why, b, c, d };''')
        self.assertEqual(r['why'], 'tram', r)
        self.assertGreaterEqual(r['a']['lo'], 2.8, r)
        self.assertGreaterEqual(r['b']['lo'], 2.8, r)
        self.assertLess(r['c']['lo'], -2.8, r)  # (over the track and on)
        self.assertFalse(r['c']['gone'] or r['c']['leave'], r)
        self.assertLess(r['d']['lo'], -2.8, r)

    def test_at_the_first_track_it_waits_for_a_tram_on_the_next(self):
        # (#683, line 23 s 3630) a crossing over two tracks 3.2 m apart (y 0 and -3.2); an oncoming tram on the second at
        # 10 m/s, ours far off: it waits at the first one's edge, not between the two, and crosses once the tram is past
        r = self.run_js('''
          const C = walk(20, 10, 0, -1, 20);
          C.cross = { k: 'zebra', src: 'osm', trk: true, r: [] };
          const tr = fixture({ tracks: [0, -3.2], walk: C, w: { s: 2 } });
          tr.route = { nearest: (x, y, out) => Object.assign(out || {}, { d: Math.abs(y), s: x }) };
          tr.back = { nearest: (x, y, out) => Object.assign(out || {}, { d: Math.abs(y + 3.2), s: x }) };
          const far = { s: -500, v: 0, length: 15 }, theirs = { s: 0, v: 10, length: 15, alpha: 1 };
          tr.ahead = []; tr.oncoming = [theirs]; tr.game = { tram: far };
          const a = run(tr, 3), why = tr.slots[0]?.why;
          theirs.s = 60;  // (gone past)
          const b = run(tr, 12);
          return { a, why, b };''')
        self.assertEqual(r['why'], 'tram', r)
        self.assertGreaterEqual(r['a']['lo'], 2.8, r)  # (at the first track's edge)
        self.assertLess(r['b']['lo'], -6, r)  # (over both and on)

    def test_on_a_crossing_begun_inside_the_clearance_it_looks_at_every_track(self):
        # (#733) a lane's crossing ends 2.1 m before the first of two tracks 3.2 m apart (y 0 and -3.2), where the walk over
        # them (cross.trk) begins: inside TRACK_CLEAR, so it never stands at the crossing's edge. An oncoming tram on the
        # second at 10 m/s: it waits where the crossing begins, off the first track's rails, and crosses once the tram is
        # past. (It looked at the first track only, went over it and into the tram on the second: city 9's (1033, 163),
        # 11 times over three seeds of #1466's batch.)
        r = self.run_js('''
          const A = walk(20, 12, 0, -1, 9.9), C = walk(20, 2.1, 0, -1, 14);
          C.cross = { k: 'zebra', src: 'osm', trk: true, r: [] };
          A.links[1] = [{ walk: C, s: 0 }]; C.links[0] = [{ walk: A, s: 9.9 }];
          const tr = fixture({ tracks: [0, -3.2], lane: (x, y) => y > 2.1, walk: A, w: { s: 2 } });
          tr.cars = [];
          tr.route = { nearest: (x, y, out) => Object.assign(out || {}, { d: Math.abs(y), s: x }) };
          tr.back = { nearest: (x, y, out) => Object.assign(out || {}, { d: Math.abs(y + 3.2), s: x }) };
          const far = { s: -500, v: 0, length: 15 }, theirs = { s: 0, v: 10, length: 15, alpha: 1 };
          tr.ahead = []; tr.oncoming = [theirs]; tr.game = { tram: far };
          const a = run(tr, 8), why = tr.slots[0]?.why, onC = tr.slots[0]?.walk === C;
          theirs.s = 60;  // (gone past)
          const b = run(tr, 12);
          return { a, why, onC, b };''')
        self.assertTrue(r['onC'], r)
        self.assertEqual(r['why'], 'tram', r)
        self.assertGreaterEqual(r['a']['lo'], 1.6, r)  # (where the crossing begins, off the first track's rails)
        self.assertFalse(r['a']['gone'] or r['a']['leave'], r)
        self.assertLess(r['b']['lo'], -6, r)  # (over both and on)

    def test_a_crossing_over_road_and_tracks_is_waited_for_at_the_kerb_not_on_the_road(self):
        # (#1160, line 1 before Líbeznická, seed 11) one crossing over the roadway (a junction's connector at y 6, past the
        # lanes' ends) and a track (y 0): at red the walker waits at the kerb; one the red comes to on the roadway goes on
        # over the tracks. It stopped at the tracks' edge, 2.8 m from them, in the way of a car our tram stood behind.
        # With a tram coming it waits for that there
        r = self.run_js('''
          const mk = (s, tram, green) => {
            const C = walk(20, 14, 0, -1, 24);
            C.cross = { k: 'zebra', src: 'osm', trk: true, groups: ['w'], r: [] };
            const tr = fixture({ tracks: [0], walk: C, w: { s } });
            tr.inConnector = (x, y, radius = 1.6) => Math.abs(y - 4) <= radius;
            tr.foot = { cellAt: () => [] }; tr.cars = [];
            tr.route = { nearest: (x, y, out) => Object.assign(out || {}, { d: Math.abs(y), s: x }) };
            tr.back = null; tr.ahead = []; tr.oncoming = [];
            const light = { green };
            tr.game = { tram: { length: 15, v: 0, s: -500, ...tram }, junctions: { walkGroup: () => ({ aspect: () => (light.green ? 'green' : 'red') }) } };
            return [tr, light];
          };
          const [tr, light] = mk(4, {}, false), kerb = run(tr, 8), why = tr.slots[0]?.why;
          light.green = true;
          const over = run(tr, 12);
          const [t2, l2] = mk(4, {}, true);
          for (let k = 0; k < 600 && t2.slots[0] && 14 - t2.slots[0].s > 4.5; k++) run(t2, 1 / 30);
          l2.green = false;
          const caught = run(t2, 10);
          const [t3] = mk(10, { s: 0, v: 10 }, false), forTram = run(t3, 1.5), whyTram = t3.slots[0]?.why;
          return { kerb, why, over, caught, forTram, whyTram };''')
        self.assertEqual(r['why'], 'light', r)
        self.assertGreaterEqual(r['kerb']['lo'], 5.1, r)     # (off the cars' way)
        self.assertLess(r['over']['lo'], -2.8, r)
        self.assertLess(r['caught']['lo'], -2.8, r)          # (the red came while it was on the roadway)
        self.assertEqual(r['whyTram'], 'tram', r)
        self.assertGreaterEqual(r['forTram']['lo'], 2.7, r)

    def test_none_appears_between_the_tracks(self):
        r = self.run_js('''
          const at = (y) => {
            const tr = fixture({ tracks: [0, 3.2] });
            tr.walks = [walk(-50, y, 1, 0, 100)]; tr.rand = () => 0.1; tr._ringIndex = () => ['w', 0, 40];
            tr._updateWalkers(1 / 30, 0, 0);
            return tr.slots.filter(Boolean).length;
          };
          return [at(1.6), at(8)];''')
        self.assertEqual(r, [0, 1])


if __name__ == '__main__':
    unittest.main(verbosity=2)
