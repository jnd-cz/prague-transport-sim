# SPDX-License-Identifier: AGPL-3.0-or-later
"""The tram signals on the city's page (#1195; src/cityJunctions.js, src/rideGame.js, src/cityTrams.js): a run of the
pinned feed's day opened as the menu opens it and driven by tools/bench/city_signals.js (skipped without
data/city.junctions.json or the city's tiles).
    python -P -E tools/test_city_signals.py (own free-port server).
    python -P -E tools/test_city_signals.py CitySignals.test_1_module CitySignals.test_1b_reference_heads

- **The module, without the ride** (in the page for its graph): controllers of one seed made in another order show the
  same aspects second by second, another seed's do not; two timetable routes through one junction call two groups of
  one controller by their pantographs, each gets its go, never both where they conflict, and no call is left
  when both have checked out; a
  tram group that goes on demand shows stop until a tram standing at its line calls by hand.
- **A run among the day's trams** (line 23's route, 10 min of the game): every junction's head within sight stands
  and is lit, on our track and the others, the
  autopilot and the others pass none at stop, no two trams stand one inside another, no two conflicting groups are open
  together, and no tram is left standing.
- **Not through one another** (line 23's route): driven by hand into the tram standing ahead, ours stops at its tail
  and the run loses the line game's 300 points once.
- **The rule** (line 37's route): the autopilot stands at a head at stop; driven past it by hand, the run loses the
  line game's 200 points once.
- **A head just past a stop's sign** (line 37's route): the autopilot serves the stop at its sign, and the controller has
  its call when the doors close.
"""
import faulthandler
import json
from pathlib import Path
import sys
import unittest

from playwright.sync_api import sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent / "bench"))
from headless import serve, stop_server  # noqa: E402
import gpu  # noqa: E402
import city_signals as bench  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
NEEDS = ["city.junctions.json", "city.placement.json", "city.routes.json", "city.speeds.json", "city.depots.json", "tram.gtfs.zip", "tiles.json", "line23.json", "line37.json"]
AT = 8 * 3600
OWN_RECEIVERS = 15  # the switches with a receiver of their own (src/switchRadio.js placeReceivers; graph dc3f5662)

MODULE = """async () => {
  const { CityJunctions } = await import('/src/cityJunctions.js');
  const { GraphRoute } = await import('/src/graphRoute.js');
  const g = window.ride.ride.graph;
  const j = async (u) => (await fetch(u)).json();
  const [file, placement, routes] = await Promise.all(['junctions', 'placement', 'routes'].map((n) => j(`/data/city.${n}.json`)));
  const out = { recs: 0, heads: 0 };
  const mk = (seed) => new CityJunctions(file, placement, g, seed);
  const a = mk(7), b = mk(7), c = mk(8);
  out.recs = a.recs.length; out.heads = a.byHead.size;
  // one seed, the controllers made in another order: the same aspects; another seed: not
  const some = a.recs.slice(0, 30).map((r) => r.rec);
  for (const r of some) { a._make(r); c._make(r); }
  for (const r of [...some].reverse()) b._make(r);
  const shows = (X) => some.map((r) => { const J = X.ctl.get(r.ctl).J; return J.groups.map((x) => J.aspect(x.id)[0]).join(''); }).join('|');
  out.same = 0; out.other = 0; out.secs = 0;
  for (let t = 0; t < 120; t++) {
    for (let k = 0; k < 10; k++) { a.step(0.1); b.step(0.1); c.step(0.1); }
    out.secs++;
    if (shows(a) === shows(b)) out.same++;
    if (shows(a) !== shows(c)) out.other++;
  }
  // two routes through one junction: two groups of one controller that conflict
  const X = mk(1), by = new Map();
  let pair = null;
  for (const r of routes.routes) {
    if (r.status !== 'covered' || pair) continue;
    const R = new GraphRoute(g, r.edges.map((e) => e.slice(0, 4)));
    for (const sig of X.bind(R).signals) {
      if (sig.s < 220) continue;
      const m = by.get(sig.ctl) || by.set(sig.ctl, new Map()).get(sig.ctl);
      if (!m.has(sig.g)) m.set(sig.g, { R, sig, shape: r.shape });
      const rec = X.byHead.get(sig.key)[0];
      for (const [og, o] of m) if (og !== sig.g && rec.conflicts.some(([p, q]) => (p === og && q === sig.g) || (p === sig.g && q === og))) pair = [o, m.get(sig.g), rec];
    }
  }
  out.pair = !!pair;
  if (pair) {
    const [p, q, rec] = pair;
    X._make(rec);
    const J = X.ctl.get(rec.ctl).J;
    out.oneController = X.ctl.size === 1 && p.sig.ctl === q.sig.ctl;
    out.shapes = [p.shape, q.shape];
    const pos = { a: p.sig.s - 200, b: q.sig.s - 200 };
    out.calledBefore = J.waiting(p.sig.g) + J.waiting(q.sig.g);
    X.pass('a', p.R, pos.a); X.pass('b', q.R, pos.b);
    out.go = { a: false, b: false }; out.both = 0; out.calledAt = { a: 0, b: 0 }; out.through = null;
    for (let t = 0; t < 3000; t++) {
      X.step(0.1);
      // (each drives up to its stop line at 10 m/s, stands there and goes through on its go)
      for (const [k, o] of [['a', p], ['b', q]]) {
        const line = o.sig.s - 3, open = X.aspect(o.sig) === 'go';
        if (open) out.go[k] = true;
        const through = open || pos[k] > line + 0.5;
        pos[k] = through ? pos[k] + 1 : Math.min(pos[k] + 1, line);
        X.pass(k, o.R, pos[k]);
        if (!out.calledAt[k] && pos[k] >= line - 20 && pos[k] <= line) out.calledAt[k] = J.waiting(o.sig.g);
      }
      if (J.open(p.sig.g) && J.open(q.sig.g)) out.both++;
      if (out.through === null && pos.a > p.sig.s + 250 && pos.b > q.sig.s + 250) out.through = J.waiting(p.sig.g) + J.waiting(q.sig.g);
    }
    out.past = [pos.a - p.sig.s, pos.b - q.sig.s];
  }
  // a tram group on demand: stop until a tram standing at its line calls by hand
  const Y = mk(1);
  let dem = null;
  for (const r of Y.recs) {
    const c2 = Y._make(r.rec), id = c2.trams.find((x) => c2.J._onDemand(x));
    if (id) { dem = { ctl: r.rec.ctl, g: id }; break; }
    Y.ctl.delete(r.rec.ctl);
  }
  out.demand = !!dem;
  if (dem) {
    let before = 0, after = false;
    for (let t = 0; t < 900; t++) { Y.step(0.1); if (Y.aspect(dem) === 'go') before++; }
    for (let t = 0; t < 110; t++) { Y.step(0.1); Y.stand(dem, 'x', 0.1); }
    out.calledByHand = Y.called(dem) || Y.aspect(dem) !== 'stop';
    for (let t = 0; t < 1500 && !after; t++) { Y.step(0.1); after = Y.aspect(dem) === 'go'; }
    out.goBefore = before; out.goAfter = after;
  }
  // a stretch at the limits (src/cityRuns.js runProfile): 300 m at 36 km/h from a stand to a stand, 1 m/s² up and down
  const { runProfile } = await import('/src/cityRuns.js');
  const P = runProfile({ at: () => 36 }, 100, 400);
  let mono = true, vmax = 0;
  for (let t = 0.5; t <= P.total + 1; t += 0.5) { const d = P.pos(t) - P.pos(t - 0.5); if (d < -1e-6) mono = false; vmax = Math.max(vmax, d / 0.5); }
  out.profile = { total: P.total, half: P.pos(P.total / 2), end: P.pos(P.total + 5), mono, vmax };
  // the right of way (src/cityTrams.js _giveWay): two ways that cross; the nearer goes, the other waits before the crossing
  const T = window.ride.trams;
  if (T) {
    const line = (x0, y0, dx, dy, n, k0 = 0) => Array.from({ length: n }, (_, i) => [x0 + dx * (i + k0) * 2, y0 + dy * (i + k0) * 2]);
    // (each driving at 5 m/s: the timetable's trams wait for one moving only near the stretch, #1272)
    const mk = (id, body, way, more = {}) => ({ id: { line: id, run: 1 }, pts: body, way, v: 5, held: false, sigRoom: Infinity, ...more });
    // a from the west 20 m before the crossing at (0, 0), b from the south 40 m before it
    const a = mk('a', line(-20, 0, -1, 0, 8), line(-20, 0, 1, 0, 60, 1)), b = mk('b', line(0, -40, 0, -1, 8), line(0, -40, 0, 1, 60, 1));
    // (a is before b in the order: b waits for it, not a for b; nor b for an a that stands, has a head at stop before
    // the crossing, or is far off; a waits for a b too near to stop)
    const far = mk('a', line(-200, 0, -1, 0, 8), line(-200, 0, 1, 0, 150, 1));
    out.way = { first: T._giveWay(a, b), second: T._giveWay(b, a), firstStands: T._giveWay(b, { ...a, held: true }),
      red: T._giveWay(b, { ...a, sigRoom: 10 }), firstFar: T._giveWay(b, far), committed: T._giveWay(a, { ...b, v: 12 }),
      // (b on the crossing: a waits before it)
      inIt: T._giveWay(a, mk('b', line(0, 6, 0, -1, 8), line(0, 6, 0, 1, 60, 1))) };
  }
  return out;
}"""

# driven into the tail of the tram ahead, by hand
BUMP = """async () => {
  const A = window.ride, G = A.game, T = A.trams, R = A.ride;
  const { Autopilot } = await import('/src/autopilot.js');
  A.paused = true;
  A.pilot = new Autopilot();
  let gap = null;
  for (let i = 0; i < 60000 && G.onRun && !G.finished; i++) {
    A.step(1 / 30);
    gap = T.gapAhead(R.route, R.s);
    if (gap !== null && gap < 40 && T.aheadOf && T.near.get(T.aheadOf)?.v < 0.1) break;
  }
  if (gap === null || gap >= 40) return { found: false };
  const before = G.collisions || 0, pen = G.penalties.collision || 0;
  A.pilot = null;
  let least = gap, steps = 0;
  for (; steps < 600; steps++) {
    if (!G.touching) A.tram.v = Math.max(A.tram.v, 4);
    A.step(1 / 30);
    const g = T.gapAhead(R.route, R.s);
    if (g === null) break;   // (it drove off)
    least = Math.min(least, g);
    if (G.touching && steps > 60) break;
  }
  return { found: true, gap, least, touching: !!G.touching, v: A.tram.v, collisions: (G.collisions || 0) - before, lost: (G.penalties.collision || 0) - pen };
}"""

# At Palackého náměstí in the line 17 performance ride, read the rendered lenses while
# the approach's two controllers cycle. The other direction's green is still our stop.
PALACKEHO = """async () => {
  await window.perfTest.start();
  const A = window.ride, J = A.junctions;
  A.paused = true;
  const frame = () => new Promise((ok) => requestAnimationFrame(() => requestAnimationFrame(ok)));
  await frame();
  const platform = '6657426215@761+', straight = '5577007947@788+', right = '6657441838@789+';
  const first = A.heads.get(platform), next = A.heads.get(straight);
  const out = { keys: [platform, straight, right].filter((k) => A.heads.has(k)), platform: {}, next: {} };
  if (!first || !next || !J.byHead.has(right)) return out;
  const [rec, g] = J.byHead.get(right), ctl = rec.ctl, turn = { ctl, g };
  const sw = A.ride.graph.switches.get(1523), main = A.game.signals.find((s) => s.key === straight).jn;
  const lit = (o) => o.children.filter((m) => m.geometry?.type === 'CircleGeometry' && m.material.color.getHex() === 0xfffdf0)
    .map((m) => m.position.x < 0 ? 'L' : m.position.x > 0 ? 'R' : m.position.y < 3.8 ? 'B' : 'M').join('');
  // A run can return to the same face on a different leg. Read its nearest pass,
  // then forget that direction when the route changes (RideGame.sigs keeps old passes).
  const h = J.heads.find((x) => x.key === '6657441838@720+');
  const ride = { tram: { s: 90 }, signals: [h.goDir, 'left'].map((goDir, i) =>
    ({ key: h.key, s: 100 + i * 500, jn: { ...h, goDir } })) };
  out.passes = [J.face(h, ride).goDir];
  ride.tram.s = 580;
  out.passes.push(J.face(h, ride).goDir);
  ride.signals = [];
  out.passes.push(J.face(h, ride).goDir);
  out.poles = [first, next].map((m) => [m.position.x, -m.position.z]);
  for (let i = 0; i < 1800; i++) {
    // The paused ride has not stepped a pantograph over the platform contact.
    if (!out.platform.left) J.stand(first.userData.head, 'us', 0.1);
    J.step(0.1);
    if (!out.platform.left && J.aspect(first.userData.head) === 'go') {
      for (const [dir, leg] of [['left', 1543], ['straight', 1572]]) {
        sw.set = leg;
        await frame();
        out.platform[dir] = lit(first);
      }
    }
    const a = J.show(main).aspect, b = J.show(turn).aspect;
    if (a !== 'stop' && b !== 'stop') out.both = true;
    if (a === 'warn' || b === 'warn') continue;
    const dir = a === 'go' ? 'straight' : b === 'go' ? 'right' : 'stop';
    if (!(dir in out.next)) { await frame(); out.next[dir] = lit(next); }
  }
  return out;
}"""

# One request at a junction (#1254), on the same ride: the platform's head shows the side switch 1523 lies in, and our
# run goes straight. The switch's receiver lies where a tram stands at the platform (src/switchRadio.js placeReceivers).
# With the switch lying left and held for another tram, the chip names both ways, the head is a stop to us while its
# face goes on showing go to the left, and the autopilot stands; let go, our radio sets it and the tram leaves.
ONE_REQUEST = """async () => {
  await window.perfTest.start();
  const A = window.ride, G = A.game, R = A.ride, J = A.junctions;
  A.paused = true;
  const { receiverOf, RECEIVER, RECEIVER_MAX } = await import('./src/switchRadio.js');
  const platform = '6657426215@761+', sw = R.graph.switches.get(1523), left = 1543, through = 1572;
  const own = [...R.graph.switches.values()].filter((w) => w.receiver !== undefined);
  const n0 = G.nextSwitch();
  const out = { forks: [...J.forks.keys()], own: own.length, inRange: own.every((w) => w.receiver > RECEIVER && w.receiver <= RECEIVER_MAX),
    kinds: own.map((w) => w.receiverBy.kind).sort().join(' '), trunk: R.nextSwitch().sw.trunk,
    receiver: +receiverOf(sw).toFixed(2), by: sw.receiverBy?.kind, tip: +(n0.s - R.s).toFixed(1), chipReceiver: +n0.receiver.toFixed(2) };
  const sig = () => G.signals.find((x) => x.key === platform && x.s > R.s - 1);
  const head = A.heads.get(platform).userData.head;
  out.head = +(sig().s - R.s).toFixed(1);
  // (held for another tram, lying left)
  const other = { held: [] };
  R.place.unlock(); sw.lock = other; sw.set = left; sw.until = 0;
  const s0 = R.s, passed0 = G.signalsPassed.length;
  let moved = 0;
  for (let i = 0; i < 30 * 90; i++) {
    A.step(1 / 30);
    const g = sig();
    moved = Math.max(moved, R.s - s0);
    if (!g) break;
    if (!out.held && J.groupAspect(g.jn) === 'go') {
      const f = J.face(head, G), c = G.nextSwitch();
      out.held = { state: g.state, against: g.show.against, face: [f.aspect, f.goDir], chip: [c.needSide, c.curSide], need: c.need >= 0 };
    }
  }
  out.stood = { moved: +moved.toFixed(2), wrong: R.place.log.wrong, passed: G.signalsPassed.length - passed0, lies: sw.set === left };
  // (let go: the tram, standing past the receiver, asks)
  sw.lock = null;
  const tip = n0.s;
  for (let i = 0; i < 30 * 150 && R.s < tip + 5; i++) {
    A.step(1 / 30);
    const g = sig();
    if (g && !out.asked && sw.set === through) { const c = G.nextSwitch(); out.asked = { moved: +(R.s - s0).toFixed(2), ours: sw.lock === R.place, chip: [c.needSide, c.curSide] }; }
    if (g && g.s - R.s < 0.5 && !out.atHead) out.atHead = { state: g.state, against: g.show.against, still: sw.still, face: J.face(head, G).goDir };
  }
  out.free = { past: R.s >= tip + 5, wrong: R.place.log.wrong, passed: G.signalsPassed.length - passed0 };
  return out;
}"""

# the heads along the route lit (their lamps' colour, src/models.js makeTramSignal), after the frame drew them
HEADS = """async () => {
  await new Promise((ok) => requestAnimationFrame(() => requestAnimationFrame(ok)));
  const A = window.ride;
  let lit = 0, ours = 0, other = 0;
  const q = A.ride.at(A.ride.s), want = A.junctions.heads.filter((h) => Math.hypot(h.x - q[0], h.y - q[1]) < 450);
  for (const [key, m] of A.heads) {
    if (A.game.signals.some((s) => s.key === key)) ours++; else other++;
    let n = 0;
    m.traverse((x) => { if (x.geometry?.type === 'CircleGeometry' && x.material.color.getHex() === 0xfffdf0) n++; });
    // (the end of go blinks: dark for half a second)
    if (n || A.junctions.face(m.userData.head, A.game).blink) lit++;
  }
  return { heads: A.heads.size, ours, other, lit, missing: want.filter((h) => !A.heads.has(h.key)).length, within450: want.length };
}"""

# driven past the head at stop it stands at, by hand
PUSH = """async () => {
  const { run } = await import('/tools/bench/city_signals.js');
  const A = window.ride, G = A.game;
  let r = null, nx = null;
  for (let k = 0; k < 8; k++) {
    r = await run({ untilRed: true });
    nx = G.signals.find((x) => x.s > A.ride.s);
    if (!r.atRed || nx.timer > 5) break;
    A.step(1 / 30, 300); // (its go is about to come: on to the next)
  }
  const out = { atRed: r.atRed, stoodAt: nx ? nx.s - A.ride.s : null, before: G.signalsPassed.length, score: G.score };
  if (!r.atRed) return out;
  A.pilot = null;
  // (at 8 m/s, or under the limit where it is lower: the run loses the head's points alone, not a speeding's too; with
  // the city's traffic the run reached a head under 15 km/h, #1193)
  for (let i = 0; i < 300 && A.ride.s < nx.s + 1; i++) { A.tram.v = Math.min(8, G.currentLimit / 3.6 - 0.2); A.step(1 / 30); }
  return { ...out, passed: G.signalsPassed.length, penalty: G.penalties.signal ?? 0, lost: out.score - G.score, key: G.signalsPassed[0]?.key === nx.key };
}"""


# the heads hung just past a stop's sign (within the autopilot's 3 m before a head): where the tram served the stop, how
# far short of the sign it stood, whether its first collector was past the group's check-in the route binds (`reach`;
# a second contact at a trip's start, the build's before #1195, lies past it) and whether its call was registered when
# it closed its doors
SIGN = """async () => {
  const { run } = await import('/tools/bench/city_signals.js');
  const { PANTO_FROM_FRONT } = await import('/src/tram.js');
  const A = window.ride, G = A.game, R = A.ride, J = A.junctions;
  const ins = J.bind(R.route).points.filter((x) => x.kind === 'in');
  const near = new Map();
  for (const sig of G.signals) {
    const st = G.stops.find((x) => x.target < sig.s && x.target > sig.s - 3);
    if (st) near.set(sig, st);
  }
  const met = [];
  let doors = G.doorState;
  const step = A.step;
  A.step = function (...a) {
    const r = step.apply(this, a);
    if (doors !== 'closed' && G.doorState === 'closed') {
      for (const [sig, st] of near) if (st.served && Math.abs(R.s - st.target) < 4 && !met.some((m) => m.key === sig.key)) {
        const inn = Math.max(...ins.filter((x) => x.sig === sig.jn).map((x) => x.s));
        // (atSign: a tram at the sign would have its first collector past the check-in; reach: this one, where it stands)
        met.push({ key: sig.key, stop: st.name, short: +(st.target - R.s).toFixed(2), head: +(sig.s - R.s).toFixed(2),
          atSign: inn < st.target - PANTO_FROM_FRONT, reach: inn < R.s - PANTO_FROM_FRONT, called: J.called(sig.jn) });
      }
    }
    doors = G.doorState;
    return r;
  };
  try { const res = await run({}); return { done: res.done, heads: near.size, met }; } finally { A.step = step; }
}"""


@unittest.skipUnless(all((ROOT / "data" / f).exists() for f in NEEDS), "no data/city.junctions.json or the city's files (python -I tools/snapshot.py data-fetch)")
class CitySignals(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        faulthandler.dump_traceback_later(900, exit=True)
        cls.server, cls.url = serve(0)
        cls.pw = sync_playwright().start()
        cls.browser = gpu.launch(cls.pw)[0]
        cls.page = cls.browser.new_page(viewport={"width": 960, "height": 600}, locale="en-US")
        cls.page.set_default_timeout(600000)
        cls.errors = []
        cls.page.on("pageerror", lambda e: cls.errors.append(str(e)))
        cls.page.goto(cls.url + "/tools/bench/batch.html")
        cls.day = cls.page.evaluate(bench.TRIPS)

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls.pw.stop()
        stop_server(cls.server)
        faulthandler.cancel_dump_traceback_later()

    def open(self, line, trams=True):
        trip, whole = bench.open_run(self.page, self.url, self.day, line, 1, AT, trams=trams)
        self.assertTrue(trip, whole)
        self.assertEqual(self.page.evaluate("""() => {
          const A = window.ride;
          return [A.paused, A.game.onRun, !!A.trams, A.traffic?.feed?.auto];
        }"""), [True, True, trams, False])

    def drive(self, script):
        # city_signals.js yields between batches for network delivery. While the ride is
        # paused the intervening frames only draw. Restore them before HEADS checks the lamps.
        return self.page.evaluate("""async () => {
          const { headless, headlessDraw } = window;
          window.headless = true;
          window.headlessDraw = false;
          try { return await (""" + script + """)(); }
          finally { window.headless = headless; window.headlessDraw = headlessDraw; }
        }""")

    def test_1_module(self):
        self.open("37")
        r = self.page.evaluate(MODULE)
        print(f"\n  {r['recs']} junctions with a tram head, {r['heads']} heads; two routes through one: {r.get('shapes')}", file=sys.stderr)
        self.assertGreaterEqual(r["recs"], 400)
        self.assertEqual(r["same"], r["secs"], "one seed, another order of making: other aspects")
        self.assertGreater(r["other"], r["secs"] // 2, "another seed, the same aspects")
        self.assertTrue(r["pair"], "no two routes through one junction with conflicting groups")
        self.assertTrue(r["oneController"])
        self.assertEqual(r["calledBefore"], 0)
        self.assertTrue(r["calledAt"]["a"] >= 1 and r["calledAt"]["b"] >= 1, f"a tram before its stop line with no call: {r['calledAt']}")
        self.assertEqual(r["go"], {"a": True, "b": True}, "a called group that never went")
        self.assertEqual(r["both"], 0, "two conflicting groups open together")
        self.assertGreater(min(r["past"]), 250)
        self.assertEqual(r["through"], 0, "a call still held after both checked out")
        self.assertTrue(r["demand"], "no tram group on demand in the data")
        self.assertEqual(r["goBefore"], 0, "a tram group on demand went with nobody calling")
        self.assertTrue(r["calledByHand"])
        self.assertTrue(r["goAfter"], "called by hand, it never went")
        p = r["profile"]
        self.assertAlmostEqual(p["total"], 40.0, delta=0.6)   # (300 m / 10 m/s + 10 m/s / 1 m/s²)
        self.assertAlmostEqual(p["half"], 150.0, delta=1.0)
        self.assertAlmostEqual(p["end"], 300.0, delta=1e-6)
        self.assertTrue(p["mono"] and p["vmax"] <= 10.05, p)
        w = r["way"]
        self.assertIsNone(w["first"], "the first in the order gave way")
        self.assertTrue(w["second"] is not None and 30 <= w["second"] <= 40, f"the second waits before the crossing: {w}")
        self.assertIsNone(w["firstStands"], "it waits for one that stands")
        self.assertIsNone(w["red"], "it waits for one with a head at stop before the crossing")
        self.assertIsNone(w["firstFar"], "it waits for one far off")
        self.assertTrue(w["committed"] is not None and 12 <= w["committed"] <= 20, f"the first waits for one too near to stop: {w}")
        self.assertTrue(w["inIt"] is not None and 12 <= w["inIt"] <= 20, f"one on the crossing: {w}")

    def test_1b_reference_heads(self):
        self.page.goto(self.url + "/?line=city")
        self.page.wait_for_function("() => window.perfTest && window.cityPage?.ride")
        r = self.page.evaluate(PALACKEHO)
        print(f"\n  Palackého náměstí on 17: {r}", file=sys.stderr)
        self.assertEqual(self.errors, [])
        self.assertEqual(r["keys"], ["6657426215@761+", "5577007947@788+"])
        self.assertEqual(r["poles"], [[-736.68, -1565.84], [-730.9, -1510.21]])
        self.assertFalse(r.get("both"))
        self.assertEqual(r["passes"], ["straight", "left", "straight"])
        self.assertEqual(r["platform"], {"left": "LB", "straight": "MB"})
        self.assertEqual(r["next"], {"straight": "MB", "right": "RB", "stop": "LR"})

    def test_1c_one_request(self):
        self.page.goto(self.url + "/?line=city")
        self.page.wait_for_function("() => window.perfTest && window.cityPage?.ride")
        r = self.page.evaluate(ONE_REQUEST)
        print(f"\n  one request at Palackého náměstí: {r}", file=sys.stderr)
        self.assertEqual(self.errors, [])
        # (the receivers: the platform's, where the tram stands; the others within what practice gives)
        self.assertEqual(r["trunk"], 1523)
        self.assertEqual(r["forks"], ["6657426215@761+"], "the heads that show a switch's side: each needs its receiver before its stop line")
        self.assertEqual((r["own"], r["inRange"]), (OWN_RECEIVERS, True), r["kinds"])
        self.assertEqual(r["by"], "signal")
        self.assertAlmostEqual(r["receiver"], 34.86, delta=0.05)
        self.assertEqual(r["chipReceiver"], r["receiver"])
        self.assertLess(r["tip"], r["receiver"] - 1, "the tram at the platform stands before its switch's receiver")
        # (held against us: one request named, the head a stop to us, its face the junction's)
        h = r.get("held")
        self.assertTrue(h, "the head's group never went while the switch was held")
        self.assertEqual(h["chip"], ["straight", "left"], "the chip's route is the run's way, not the way the switch lies in")
        self.assertTrue(h["need"])
        self.assertEqual((h["state"], h["against"]), ("stop", {"shows": "left", "need": "straight"}))
        self.assertEqual(h["face"], ["go", "left"])
        self.assertEqual(r["stood"], {"moved": 0.0, "wrong": 0, "passed": 0, "lies": True}, "the autopilot left on a head showing the other side")
        # (let go: asked from where it stands, gone on its own side)
        self.assertEqual(r["asked"], {"moved": 0.0, "ours": True, "chip": ["straight", "straight"]})
        self.assertEqual(r["atHead"]["against"], None)
        self.assertEqual((r["atHead"]["still"], r["atHead"]["face"]), (True, "straight"))
        self.assertNotEqual(r["atHead"]["state"], "stop")
        self.assertEqual(r["free"], {"past": True, "wrong": 0, "passed": 0})

    def test_2_run_among_the_trams(self):
        self.open("23")
        r = self.drive("async () => { const { run } = await import('/tools/bench/city_signals.js'); return await run({ secs: 600 }); }")
        h = self.page.evaluate(HEADS)
        print(f"\n  line 23's route, 10 min: {r['km']} km, heads passed {r['signals']}, stood at {r['metStop']} ({r['waits']} s), aspects {r['aspects']}; "
              f"near trams up to {r['nearMax']}, the latest {r['lateMax']} s ({r['latest']}), {r['controllers']} controllers, by hand {r['byHand']}; heads {h}", file=sys.stderr)
        self.assertEqual(self.errors, [])
        self.assertGreater(r["km"], 1.5)
        self.assertGreaterEqual(r["signals"], 3)
        self.assertGreater(r["aspects"].get("go", 0), 0)
        self.assertGreater(r["aspects"].get("stop", 0), 0)
        self.assertEqual(r["passedAtStop"], 0, "the autopilot passed a head at stop")
        self.assertEqual(r["othersAtStop"], 0, f"the timetable's trams passed heads at stop: {r['others']}")
        self.assertEqual(r["overlaps"], 0, "two trams one inside another")
        self.assertEqual(r["conflictsOpen"], 0, "two conflicting groups of a controller open together")
        self.assertGreaterEqual(r["nearMax"], 5)
        self.assertGreaterEqual(r["controllers"], 5)
        self.assertLess(r["lateMax"], 240, f"a tram left standing: {r['latest']}")
        self.assertGreater(h["within450"], 0)
        self.assertEqual(h["missing"], 0, "a junction's head within 450 m of the tram does not stand")
        self.assertGreater(h["other"], 0, "no head of another track stands")
        self.assertEqual(h["lit"], h["heads"], "a head shows no aspect")
        self.assertEqual(r["collisions"], 0, "the autopilot drove into a tram")

    def test_3_passed_at_stop(self):
        self.open("37")
        r = self.drive(PUSH)
        print(f"\n  line 37's route: stood {r.get('stoodAt')} m before a head at stop; passed by hand: {r}", file=sys.stderr)
        self.assertEqual(self.errors, [])
        self.assertTrue(r["atRed"], "the autopilot met no head at stop on the whole trip")
        self.assertEqual(r["before"], 0)
        self.assertLess(r["stoodAt"], 15)
        self.assertGreater(r["stoodAt"], 2.5, "it stands past the stop point (3 m before the head)")
        self.assertEqual((r["passed"], r["penalty"], round(r["lost"])), (1, 200, 200))
        self.assertTrue(r["key"])

    def test_3b_head_past_the_sign(self):
        # (a head hung just past the platform's front: the tram serves the stop at its sign, not 3 m before the head, so
        # its first collector is past the check-in contact 6 m before the sign and the controller has its call; 3 m before
        # the head line 37's route stood 37 s at Nademlejnská and 26 s at Starý Hloubětín for the call by hand, #1195);
        # no timetable's trams: one standing at the platform's front has ours serve the stop behind it, short of the sign
        # (Starý Hloubětín with #1285's right of way)
        self.open("37", trams=False)
        r = self.drive(SIGN)
        print(f"\n  line 37's route, heads within 3 m past a stop's sign: {r}", file=sys.stderr)
        self.assertEqual(self.errors, [])
        self.assertTrue(r["done"])
        self.assertGreaterEqual(len(r["met"]), 2, "no head hung just past a served stop's sign on the route")
        # (where the tram stood decides whether its collector passed the check-in: the autopilot stands up to 1.5 m short
        # of the sign, and IN_BACK leaves the collector 1.5 m of it, tools/junctions.py; so the data is asserted at the sign)
        self.assertTrue(any(m["atSign"] for m in r["met"]), "no such head whose check-in a tram at the sign has passed")
        for m in r["met"]:
            self.assertTrue(-0.3 < m["short"] < 1.5, f"not at the sign: {m}")
            if m["reach"]:
                self.assertTrue(m["called"], f"no call registered when the doors closed: {m}")

    def test_4_into_the_tram_ahead(self):
        self.open("23")
        r = self.page.evaluate(BUMP)
        print(f"\n  driven into the tram ahead: {r}", file=sys.stderr)
        self.assertEqual(self.errors, [])
        if not r["found"]:
            self.skipTest("no tram stood ahead on our track on the whole run")
        self.assertTrue(r["touching"])
        self.assertGreater(r["least"], -0.5, "our tram inside the one ahead")
        self.assertEqual((r["collisions"], round(r["lost"])), (1, 400))  # (the line game's points for the tram ahead, #1309)
        self.assertLess(r["v"], 0.2)

    def test_5_the_shared_section(self):
        # (Letenská's interlaced track at Malostranské náměstí, #1218: half an hour of the morning's trams round it, no
        # drawing; with its controller no two of opposite ways are in it at once, and none passes a head at stop)
        with open(ROOT / "data" / "city.junctions.json", encoding="utf-8") as f:
            if not any(j.get("sections") for j in json.load(f)["junctions"]):
                self.skipTest("data/city.junctions.json has no shared section: built before #1218 (python -P -E tools/junctions.py)")
        self.open("23")
        r = self.page.evaluate("async () => { const { run } = await import('/tools/bench/shared_section.js'); "
                               "return await run({ from: 7.5 * 3600, to: 8 * 3600 }); }")
        print(f"\n  the shared section {r['section']} of {r['ctl']}, 07:30 to 08:00: {[(w['trams'], w['addedMean'], w['queue']) for w in r['ways']]} "
              f"(trams, s behind a tram, queue) each way; taken {round(r['busy'] * 100)} % of the time, both ways in {r['both']} s, "
              f"the longest stand {r['stuck']} s ({r['stuckWho']})", file=sys.stderr)
        self.assertEqual(self.errors, [])
        self.assertEqual(r["both"], 0, "trams of both ways in the section at once")
        self.assertEqual(r["redRuns"], 0)
        for w in r["ways"]:
            self.assertGreater(w["trams"], 8, w)
            self.assertLess(w["addedMean"], 30, w)
            self.assertLessEqual(w["queue"], 3, w)
        self.assertLess(r["stuck"], 240, r["stuckWho"])


if __name__ == "__main__":
    unittest.main()
