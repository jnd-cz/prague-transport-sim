# SPDX-License-Identifier: AGPL-3.0-or-later
"""The cars and the walkers on the city's page (#1193, src/cityTraffic.js): python -P -E tools/test_city_ride_traffic.py
(tools/serve.py's handler on a free port; needs data/ with the city's tiles, lanes, heads, junctions and the day's
timetable). A free ride on a street whose car lanes run on the rails, at 08:00 at Medium, stepped a minute: cars drive the city's lanes and
walkers walk the tiles' footways round our tram, the lanes' lights are the city's controllers' (those with no tram
group made round the player too, src/cityJunctions.js `traffic`), and nothing throws. Then a car stands on the track of
a timetable tram ahead of it, going its way (held there by the test): the tram stands behind it, or behind one of the
traffic's queued on its track before it, its hold `car` (src/cityTrams.js _drive, Traffic.inWay), and the traffic's cars
see that tram's body (Traffic.others)."""
import faulthandler
import json
import os
import sys
import threading

from playwright.sync_api import sync_playwright

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gpu  # noqa: E402  (Chromium on the GPU where it has one, #463)
import serve  # noqa: E402

# (a street whose car lanes run on the rails for 334 m, data/city.lanes.json `rails` on track edges 656 and 657, on the ways
# of 41 and 44 of the timetable's routes: a timetable tram comes over such a lane within a minute or two)
AT = (-861, -558)


class Quiet(serve.NoCache):
    def log_message(self, *args):
        pass


RUN = """async () => {
  const wait = async (f) => { for (let i = 0; i < 600 && !f(); i++) await new Promise((ok) => setTimeout(ok, 100)); return f(); };
  await wait(() => window.ride && window.ride.traffic && window.ride.trams);
  const A = window.ride, X = A.traffic, T = X.traffic, C = A.trams, J = A.junctions;
  // (the kept searches are the page's default since 2026-12-20; gfx=notrafficscan asks for the full ones)
  if (!T.trafficScan) throw Error('the kept traffic searches are off by default');
  A.paused = true;
  const out = { lanes: T.laneList.length, lightLanes: T.lightLanes.length, carHeads: T.heads.length, walkHeads: T.pedHeads.length, samples: [] };
  {
    // A walker's centre is nearer. The longer car wins only if its rear is closer.
    const scene = Object.create(T);
    const path = { at: (x, p) => Object.assign(p, { x, y: 0, hx: 1, hy: 0 }) };
    const rt = { at: s => path.at(s, {}), nearest: s => ({ s, d: 0 }), nearestOnHeading: s => ({ s, d: 0 }) };
    const car = { path, s: 14, half: 4, halfW: 1, active: true, alpha: 1 };
    scene.cars = [car]; scene.slots = [{ x: 10.3, y: 0, alpha: 1 }];
    const boxes = scene.tramCars();
    out.nearest = [scene.inWay(rt, 0, 40, boxes).kind];
    car.s = 13;
    out.nearest.push(scene.inWay(rt, 0, 40, boxes).kind, scene.inWay(rt, 0, 40, scene.tramCars()).kind);
    // (a walker on a deck 6 m over the track is not in the tram's way, one at the rails is, #449)
    scene.slots[0].z = 206;
    out.levels = [200, 206, NaN].map((z) => scene.inWay(rt, 0, 40, [], scene.tramWalkers(), () => z)?.kind ?? null);
    scene.laneGrid = new Map([[-100004, [[-4, -4]]]]);
    out.lane = [-5.59, -5.61, -2.41, -2.39].map(x => scene.inLane(x, -4));
    // At 15 Hz a pair can approach by two margins. Keep the two original
    // candidates in order, then catch a jump and a new entrant immediately.
    const agents = [{}], tick = 1 / 60;
    const a = { x: 53.9, y: 0 }, b = { x: 54.1, y: 0 }, ego = { x: 0, y: 0 };
    const scan = (all) => {
      scene._scanObstacles(agents, all, tick);
      return scene._carLists[0].map(o => all.indexOf(o));
    };
    const all = [a, b, ego];
    out.candidates = [scan(all)];
    a.x -= 2; ego.x += 2;
    out.candidates.push(scan(all));
    b.x = 50;
    out.candidates.push(scan(all), scan([a, b, { x: 20, y: 2 }, ego]));
    // Clear pavement, then a short move, a longer step onto a lane and
    // a fresh scan beside the track. Geometry never suppresses a kerb decision.
    const w = {};
    scene.game = { walkerTrackDist: x => Math.abs(x - 10) };
    scene._walkTime = 0; scene.trafficScan = false;
    const clear = x => scene._clearWalk(w, { x, y: -4 });
    if (clear(-6) || w.scanAt !== undefined) throw Error('walker scans enabled without the switch');
    scene.trafficScan = true;
    out.clear = [clear(-6), clear(-5.9), clear(-5.5)];
    scene._walkTime = .10;
    out.clear.push(clear(10));
    const { trafficClock } = await import('/src/perfTest.js');
    const clock = trafficClock(new URLSearchParams('carHz=30&walkHz=15'));
    out.rates = [clock.cars, clock.walkers].map(step => {
      const updates = Array.from({ length: 60 }, () => step(tick)).filter(dt => dt !== null);
      return [updates.length, Math.round(1000 * updates.reduce((a, b) => a + b, 0))];
    });
    out.invalid = trafficClock(new URLSearchParams('carHz=constructor&walkHz=0')) === null;
  }
  // The actual city frame must give both views to the near-car selector (#908).
  const { Cars } = await import('/src/cars.js'), sync = Cars.prototype.sync, mirrorOn = A.view.mirrorOn;
  out.rear = [];
  Cars.prototype.sync = function(camera, traffic, game, rear) {
    if (traffic === X.view) out.rear.push(rear === A.mirror.camera ? 'rear' : rear === null ? 'none' : 'missing');
    return sync.call(this, camera, traffic, game, rear);
  };
  try {
    for (const shown of [true, false]) {
      A.view.mirrorOn = shown;
      await new Promise(requestAnimationFrame);
    }
  } finally { Cars.prototype.sync = sync; A.view.mirrorOn = mirrorOn; }
  // A ground lane into a tunnel: the last 3 m station reads the rock over the portal, or the
  // layer ends at the mouth and an axle past it reads the rock. The tunnel's road has its own
  // stored height under the rock (tools/road_tunnels.py, #1244). An unrelated road stays above.
  const { Path, carPose } = await import('/src/traffic.js');
  const R = { build: 'p', edges: { a: [0, 1, 2, 4], b: [1, 2, 3, 5], level: [0, -1, 0, 0],
    xy: [[-10000, 0, 10000, 0], [0, 0, 20000, 0], [20000, 0, 10000, 0], [0, -4000, 0, 8000]] } };
  const C0 = { roads: 'p', kinds: ['drive'], lanes: { edge: [0, 1, 2, 3], dir: [1, 1, 1, 1], kind: [0, 0, 0, 0],
    from: [0, 0, 0, 0], to: [1000, 2000, 1000, 800], i: [0, 0, 0, 0], w: [300, 300, 300, 300], off: [0, 0, 0, 0] },
    joins: { a: [0, 1], b: [1, 2] }, rails: [[1, 0, 2000, 7, 0, 20000]] };
  const level = (x) => x >= -2 && x <= 22 ? 107 : 100;
  const portal = Object.create(T);
  portal.ground = { surface: level, way: () => () => 99.88, roadHeights: { roads: 'p', step: 3, reads: { layer: 0, ground: 0 },
    height: (e, p, x) => e === 0 ? (x > 0 ? NaN : 100) : e === 1 ? 100 : level(x) } };
  portal.roads = [];
  portal._loadCityLanes(R, C0, () => {});
  const z = (e, x) => carPose(portal.roadOf.get(e).hf, x, 0, 1, 0).z;
  out.portal = [z(0, -1), z(2, 21), z(3, 0), portal.cityLane[2][0].path.hf(21, 0)];
  const entryWalk = { path: new Path([[-6, 0], [0, 0]]), links: [[], []] };
  const bore = { path: new Path([[0, 0], [20, 0]]), links: [[], []], under: true };
  entryWalk.links[1].push({ walk: bore, s: 0 });
  bore.links[0].push({ walk: entryWalk, s: 6 });
  portal.foot = { step: 3 };
  out.portal.push(portal._walkHeight({ walk: entryWalk, s: 5 }, -1, 0), portal._walkHeight({ walk: bore, s: 1 }, 1, 0));
  // The actual mouth on the same level: preserve the approach grade, even near a tunnel.
  portal.ground.surface = (x) => x >= -2 && x <= 22 ? 100.5 : 100;
  out.portal.push(portal.cityLane[0][0].path.hf(1, 0), portal._walkHeight({ walk: entryWalk, s: 5 }, -1, 0));
  portal.ground.surface = level;
  entryWalk.links[1].length = 0;
  out.portal.push(portal._walkHeight({ walk: entryWalk, s: 5 }, -1, 0));
  // A road-only tunnel and an adjacent unheighted walk stay on their surveyed surface.
  entryWalk.links[1].push({ walk: bore, s: 0 });
  portal.roads = [];
  portal._loadCityLanes(R, { ...C0, rails: [] }, () => {});
  out.portal.push(portal.cityLane[0][0].path.hf(1, 0), portal._walkHeight({ walk: entryWalk, s: 5 }, -1, 0));
  // The passing car on city17, seed 1 at s 12073 (#1193): lane beside a tram on the rails. Only the traffic on
  // the lane being entered changes here. A timetable tram over the road or clear of the lane leaves it usable.
  const A0 = T.laneList.find((l) => l.left && !l.right && l.path.length > 70 && l.left.path.length > 70);
  const pass = { lane: A0, s: 20, toEnd: A0.path.length - 20, half: 2.2, halfW: 0.95, z: 200, vNow: 9, v: 9 };
  const B = A0.left, p = B.path.at(B.sOf(T._mOf(A0, pass.s)));
  const car = (d, z = 200) => ({ ...p, x: p.x + d * p.hx, y: p.y + d * p.hy, z });
  const entry = Object.create(T);
  const changes = (boxes, what = 'tram') => {
    entry._obstacles = boxes.map((b) => ({ ...b, vx: b.hx * 8, vy: b.hy * 8, what, l: 7.2, w: 1.3 }));
    return !!entry._wantChange(pass, { vNow: 2 }, 18, []);
  };
  out.passing = [changes([]), changes([car(5)]), changes([car(28), car(13)]), changes([car(-15)]),
    changes([car(5, 210)]), changes([car(50)]), changes([car(5), car(-10)], 'our tram')];
  // A new car cannot be seen during its fade. Keep the standing body and the ground the tram reaches clear.
  // Isolate this from our own route's crossing test with a lane that has no other crossings.
  const path = { at: () => p, length: 60, hf: () => 200 };
  entry._wayCrossings = () => [];
  const blocked = (boxes, v) => {
    entry._othersNow = [{ v, boxes }];
    return entry._spawnXing({ path }, 0);
  };
  out.spawn = [blocked([car(-14)], 8), blocked([car(15), car(0)], 0), blocked([car(-14)], 0),
    blocked([car(0, 210)], 8), blocked([car(15)], 8)];
  // A connector ending in two short lanes before the tram's tail (Kobylisy, city17). The standing tram is
  // visible through a forced exit, but the car makes no turn choice just for this look.
  const laneAt = (a, b) => ({ path: new Path([[a, 0], [b, 0]]) });
  const a = laneAt(0, 10), b = laneAt(10, 11.66), end = laneAt(11.66, 12.37), on = laneAt(12.37, 65);
  const approach = { ...pass, path: a.path, s: 0, next: b, next2: end };
  const seq = [[a.path, 0], [b.path, 10], [end.path, 11.66]];
  const tram = { view: {} }, tail = { x: 27, y: 0, z: 200, hx: 1, hy: 0, l: 7.2, w: 1.3, vx: 0, vy: 0, tram };
  const sees = (exits) => {
    entry._othersNow = [tram];
    entry.nextLanes = (l) => l === end ? exits : [];
    entry.connector = () => null;
    return entry._obstacleAhead(approach, seq, [tail])?.tram === tram;
  };
  out.tail = [sees([on]), sees([on, a]), sees([]), seq.length];
  // At Balabenka our tram sees a timetable tram in its way on another track. It in turn
  // waits for a car that waits for our rear. Only a sustained stand breaks this circle.
  const queue = Object.create(Object.getPrototypeOf(T)), us = { v: 0, s: 100 };
  const last = { active: true, id: 8, kind: 'road', why: 'lead', waitFor: us, vNow: 0 };
  const other = { kind: 'tram', id: 9, v: 0, stop: { why: 'car' }, waitFor: last };
  Object.assign(queue, { cars: [last], ahead: [], oncoming: [], _othersNow: [other], game: { tram: us, clock: 0 } });
  const tick = () => { queue.game.clock++; queue._noteWaits(1); queue._tramCircles(1); };
  tick();
  out.circle = [us.waitFor === null];
  queue.game.tramWait = () => ({ a: other, d: 2 });
  for (let j = 0; j < 30; j++) tick();
  out.circle.push(us.waitFor === other, last.active);
  tick(); tick();
  out.circle.push(last.active, queue.cyclesBroken);
  // A enters last. Waiting just short of B would stop A across C's way. C
  // must still respect D beyond that crossing, or A if it can no longer stop.
  const triangle = (speed, gap, fourth, repeat = false) => {
    const trams = Object.create(C);
    trams._sameTrack = () => false;
    trams._orderSeen = null;
    const points = (x, y, dx, dy, n) => Array.from({ length: n }, (_, i) => [x + i * dx, y + i * dy]);
    const tram = (id, pts, way) => ({ id, key: id, n: {}, pts, way, v: 1, s: 0, length: 30, sigRoom: Infinity });
    const a = { ...tram('A', [[0, 0]], points(2, 0, 2, 0, 40)), me: true, v: speed };
    const b = tram('B', points(38 + gap, 4, 0, -2, 5), points(38 + gap, 6, 0, 2, 10));
    const c = tram('C', points(24, 10, 2, 0, 9 + gap / 2), points(24, 8, 0, -2, 10));
    const all = [b, c, a];
    if (fourth) all.push(tram('D', [[24, -8]], [[26, -8], [28, -8]]));
    const hits = trams._hits(all);
    if (repeat) {
      // Na Poříčí, city23 rain. A timetable tram already yielding to C reaches
      // its braking distance. The next look must not give A its way back.
      a.me = false;
      trams._crossings(all, hits);
      a.v = 6;
      trams._crossings(all, hits);
      return [a.n.yieldTo, a.n.yieldAt, b.n.yieldTo, c.n.yieldTo];
    }
    trams._crossings(all, hits);
    return [trams.meYield.to, trams.meYield.at, b.n.yieldTo, c.n.yieldTo];
  };
  out.triangle = [triangle(2, 0, false), triangle(2, 0, true), triangle(9, 0, false), triangle(2, 24, false), triangle(2, 0, false, true)];
  // The return trip runs beside the outbound one. A car already on the
  // former turns against the latter. Keep the opposing pass's own entry.
  const passes = (city, reverse) => {
    const t = Object.create(Object.getPrototypeOf(T));
    t.game = { data: { line: city ? 'city' : '23' } };
    t.ground = { profile: { overBridge: () => false } };
    const near = (x) => ({ d: x / 22, s: 1000 + x });
    const far = (x) => ({ d: Math.abs(50 - x) / 7.5, s: reverse ? 200 - x : 200 + x });
    t.route = { at: () => ({ x: 0, y: 1, hx: 1, hy: 0 }), nearest: (x) => near(x).d < far(x).d ? near(x) : far(x),
      passes: (x, y, d) => [near(x), far(x)].filter((q) => q.d <= d) };
    const seq = [[{ length: 60, at: (x) => ({ x, y: 0 }) }, -17]];
    return t._wayCrossings(seq).map((x) => x.dC);
  };
  out.passes = [passes(true, true), passes(true, false), passes(false, true)];
  const sample = () => {
    const cars = T.cars.filter((c) => c.active), w = (T.slots || []).filter(Boolean);
    out.samples.push({ clock: Math.round(A.game.clock), cars: cars.length, moving: cars.filter((c) => (c.vNow ?? 0) > 1).length, walkers: w.length,
      lit: cars.filter((c) => c.lane?.light).length, red: cars.filter((c) => c.why === 'light').length });
  };
  // (the tiles' footways and lanes' heights round the tram loaded before each 10 s: the page feeds them as they come,
  // which a loop of steps never waits for)
  const settle = async () => { const f = T.focus(); await X.feed.sync(f[0], f[1]); };
  for (let k = 0; k < 6; k++) { await settle(); for (let i = 0; i < 300; i++) A.step(1 / 30); sample(); }
  // (the controllers made round the player: those of cars and walkers alone among them)
  const tramCtl = new Set(J.recs.filter((r) => r.rec.groups.some((g) => g.kind === 'tram')).map((r) => r.rec.ctl));
  out.ctl = J.ctl.size; out.carCtl = [...J.ctl.keys()].filter((k) => !tramCtl.has(k)).length;
  out.greenLanes = T.lightLanes.filter((l) => T.lightAspect(l.light) === 'green').length;
  // a timetable tram, moving first, and a lane's stretch on the rails of its track (data/city.lanes.json `rails`) 25-200 m
  // ahead of it going its way, within FAR m of the traffic's focus (src/traffic.js takes off a car past its REACH, 420 m:
  // a car placed 9/34's way off was gone before the tram came)
  const FAR = 300;
  const byLn = new Map();
  for (const l of T.laneList) { if (!byLn.has(l.ln)) byLn.set(l.ln, []); byLn.get(l.ln).push(l); }
  const find = () => {
    let pick = null;
    const near = [...C.near].sort((a, b) => b[1].v - a[1].v);
    out.nearTrams = Math.max(out.nearTrams || 0, near.length);
    for (const [v, n] of near) {
      const R = X.viewOf(n.R), s0 = n.place.s, edges = new Set(n.R.pieces.map((p) => p.edge));
      for (const [ln, c0, c1, te] of T.city.rails) {
        if (!edges.has(te) || pick) continue;
        out.railsOnWays = (out.railsOnWays || 0) + 1;
        for (const lane of byLn.get(ln) || []) {
          const a = lane.sOf(c0 / 100), b = lane.sOf(c1 / 100);
          for (let s = Math.min(a, b) + 3; s < Math.max(a, b) - 3 && !pick; s += 2) {
            const p = lane.path.at(s), [fx, fy] = T.focus();
            if (Math.hypot(p.x - fx, p.y - fy) > FAR) continue;
            const m = R.nearestOnHeading(p.x, p.y, p.hx, p.hy, 0.7);
            if (m && m.d < 1.6 && m.s > s0 + 25 && m.s < s0 + 200) pick = { v, n, lane, s, at: m.s };
          }
        }
      }
      if (pick) break;
    }
    return pick;
  };
  // (looked for every 5 s, two minutes at most: a tram due over such a stretch then)
  let pick = find();
  for (let k = 0; k < 24 && !pick; k++) { await settle(); for (let i = 0; i < 150; i++) A.step(1 / 30); pick = find(); }
  if (!pick) return { ...out, pick: null };
  // (a car as tools/bench/scenes.js addCar makes one, on that lane)
  const L = pick.lane, c = { model: 0, active: true, alpha: 1, kind: 'road', lane: L, road: L.road, dir: L.dir, conn: null, next: undefined, next2: undefined,
    next2From: null, lightGo: null, lightHold: null, lead: null, path: L.path, s: pick.s, v: 0, vNow: 0, coast: null, hitTram: false, stood: 0,
    z: undefined, seen: null, why: null };
  T._identify(c);
  T.cars.push(c);
  // (held where it stands: the test's, after each of the traffic's steps)
  const update = T.update.bind(T);
  T.update = (dt, f) => { update(dt, f); if (c.active) { c.s = pick.s; c.v = 0; c.vNow = 0; c.lane = pick.lane; c.path = pick.lane.path; c.conn = null; } };
  const n = pick.n, run = `${pick.v.line}/${pick.v.run}`, whys = new Set();
  let stoodBehind = null, seen = 0;
  for (let i = 0; i < 30 * 120 && C.near.get(pick.v) === n; i++) {
    if (i % 300 === 0) await settle();
    A.step(1 / 30);
    whys.add(n.why);
    if (T._obstacles?.some((o) => o.what === 'tram' && o.tram?.run === run)) seen++;
    // (behind the car placed: one of the traffic's on its track before it holds it on the way, as it should; or behind one
    // of the traffic's queued on the track between them, the gap to that one: the car placed holds its lane, and a tram
    // that comes slowly finds the cars behind it there first, tram 23/2 16.4 m short of the car placed, held at a switch
    // and a crossing on its way, the batch of 25 December, #733)
    const b = n.v < 0.05 && n.why === 'car' ? n.by : null;
    if (b === c) { stoodBehind = { gap: pick.at - c.half - n.place.s, by: true }; break; }
    if (b?.path) {
      const p = b.path.at(b.s), m = X.viewOf(n.R).nearestOnHeading(p.x, p.y, p.hx, p.hy, 0.7);
      if (m && m.d < 1.6 && m.s > n.place.s && m.s < pick.at) { stoodBehind = { gap: m.s - b.half - n.place.s, by: 'queued' }; break; }
    }
  }
  T.update = update;
  c.active = false;
  return { ...out, pick: { run: `${pick.v.line}/${pick.v.run}`, lane: pick.lane.ln, at: pick.at }, stoodBehind, whys: [...whys], seen };
}"""


def main():
    faulthandler.dump_traceback_later(600, exit=True)
    for f in ("tiles.json", "tram.gtfs.zip", "city.lanes.json", "city.roads.json", "city.heads.json", "city.junctions.json"):
        if not os.path.exists(os.path.join(serve.ROOT, "data", f)):
            print(f"no data/{f}: python -I tools/snapshot.py data-fetch (skipped)")
            return 0
    server = serve.Server(('127.0.0.1', 0), lambda *a, **k: Quiet(*a, directory=serve.ROOT, **k))
    server.identity, server.rate, server.lan = None, 0, False
    threading.Thread(target=server.serve_forever, daemon=True).start()
    fails = []
    try:
        with sync_playwright() as p:
            browser = gpu.launch(p)[0]
            page = browser.new_context(viewport={"width": 1100, "height": 800}).new_page()
            errors = []
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.goto(f"http://127.0.0.1:{server.server_port}/?line=city&radio=0&seed=1&at={AT[0]},{AT[1]}&time=08:00&traffic=medium", timeout=120000)
            page.wait_for_function("() => window.ride", timeout=180000)
            r = page.evaluate(RUN)
            browser.close()

        def check(ok, what):
            if not ok:
                fails.append(what)
        print(json.dumps({k: v for k, v in r.items() if k != "samples"}))
        for s in r["samples"]:
            print("  ", json.dumps(s))
        last = r["samples"][-1]
        check(r.get("rear") == ["rear", "none"], f"car detail selection with the mirror on and off: {r.get('rear')}")
        check(r["portal"] == [100, 100, 107, 100, 100, 100, 100.5, 100.5, 107, 107, 107], f"surface at a tunnel mouth: {r['portal']}")
        check(r["triangle"] == [["C", 22, "C", None], ["C", 22, "C", "D"], ["B", 36, "C", "A"], ["B", 60, "C", "A"], ["C", 22, "C", None]],
              f"three tram crossings: {r['triangle']}")
        check(r["passes"] == [[-17, 14], [-17], [-17]], f"crossing another pass of our route: {r['passes']}")
        check(r["circle"] == [True, True, True, False, 1], f"city tram wait circle: {r['circle']}")
        check(r["levels"] == [None, "walker", "walker"], f"a walker on a deck over the track: {r['levels']}")
        check(r["nearest"] == ["walker", "walker", "car"], f"tram obstacle order: {r['nearest']}")
        check(r["lane"] == [True, False, True, False], f"lane cell boundaries: {r['lane']}")
        check(r["candidates"] == [[0, 2], [0, 2], [0, 1, 2], [0, 1, 2, 3]], f"obstacle refresh: {r['candidates']}")
        check(r["clear"] == [True, True, False, False], f"clear footway: {r['clear']}")
        check(r["rates"] == [[30, 1000], [15, 1000]] and r["invalid"], f"test clocks: {r['rates']}, {r['invalid']}")
        check(r["tail"] == [True, False, False, 3], f"tram beyond a short lane: {r['tail']}")
        check(r["spawn"] == [True, True, False, False, False], f"spawning on a tram's lane: {r['spawn']}")
        check(r["passing"] == [True, False, False, False, True, True, False], f"passing into a tram's lane: {r['passing']}")
        check(r["lanes"] > 40000, f"{r['lanes']} lanes read")
        check(r["lightLanes"] > 1000 and r["carHeads"] > 1000 and r["walkHeads"] > 1000, f"lights: {r['lightLanes']} lanes, {r['carHeads']} car heads, {r['walkHeads']} walkers' heads")
        check(last["cars"] >= 20 and last["moving"] >= 10, f"{last['cars']} cars, {last['moving']} moving after a minute")
        check(last["walkers"] >= 100, f"{last['walkers']} walkers after a minute")
        check(r["carCtl"] > 0, f"no controller of cars and walkers alone made round the player ({r['ctl']} made)")
        check(r["greenLanes"] > 0, "no lane's light green")
        check(r["pick"] is not None, "no timetable tram moving with a lane on its track ahead")
        if r["pick"]:
            sb = r["stoodBehind"]
            check(sb is not None and sb["by"] and -0.5 < sb["gap"] < 8, f"tram {r['pick']['run']} did not stand behind the car on its track: {sb}, its holds {r['whys']}")
            check(r["seen"] > 0, "the cars never saw the timetable tram's body")
        check(not errors, f"page errors: {errors[:3]}")
    finally:
        server.shutdown()
    for f in fails:
        print("FAIL", f)
    print("OK" if not fails else f"{len(fails)} failed")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
