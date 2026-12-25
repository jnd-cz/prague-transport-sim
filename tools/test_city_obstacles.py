# SPDX-License-Identifier: AGPL-3.0-or-later
"""The menu's obstacles on the city's page (#1311; src/obstacles.js, src/cityObstacles.js, src/cityObstaclesView.js):
python -P -E tools/test_city_obstacles.py (its own server on a free port; needs data/ with the city's tiles and lanes,
data/city.routes.json and data/tram.gtfs.zip).

One morning run of line 17 with Obstacles on. Each kind is put on the run ahead where it can stand, and met:
- a parked car stands on a car lane, on the rails or right beside them, drawn. The autopilot stops behind it; without the bell
  its driver comes back 15 to 35 s after the tram stands, with the bell 5 to 10 s after hearing it (within 80 m, the tram
  still coming or not), and drives off as one of the traffic's cars; the tram goes on without a collision;
- a walker comes off a footway beside the track as the tram comes, crosses ahead of it, hurrying at the bell, and goes on as
  one of the traffic's walkers; one crossing on red starts from the footway at a crossing with a walkers' light, and not while it is green for them;
- one held back by the traffic, at the track's edge with the tram there before they would be across, waits until it has passed;
- one driven into costs the line game's points (300 a car, 500 a person) and holds the tram 10 s.
How many: over SEEDS seeds of the run's gaps between stops and its crossings with a walkers' light, as many as the line game's
rule has there at the city's rates on one stream of its own, a gap without a car lane in sight having a person instead of a
car. Every car is in sight from as far as a tram at the speed allowed there needs to stop, every person between two stops 50 m
or more from a marked crossing. The same seed has the same ones. An address's `&obst=` changes the rules.
The ride puts its own on the way ahead (NEAR to PLACE m), those drawn for its gaps. A car standing long behind a parked one has
its driver back too, and is listed as waiting for it. What goes on into the traffic draws nothing from the traffic's stream.
The traffic check's watcher (tools/bench/city_run.js) sees them.
With Obstacles off nothing of it is made; a ride begun from the menu takes the menu's option, one an address begins none."""
import faulthandler
import json
import os
import sys
import threading

from playwright.sync_api import sync_playwright

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gpu  # noqa: E402  (Chromium on the GPU where it has one, #463)
import serve  # noqa: E402

ROOT = serve.ROOT
NEEDS = ["tiles.json", "city.routes.json", "city.lanes.json", "city.speeds.json", "city.depots.json", "tram.gtfs.zip"]
ROUTE = "17"
STEP = 1 / 30  # s a step (tools/bench/city_run.js)
SEEDS = 150

# the run over the route, paused before its first step (as tools/headless.py opens one)
OPEN = """async ([route, seed]) => {
  const B = await import('/tools/bench/city_run.js');
  const o = await B.open(route, seed), A = window.ride;
  A.paused = true;
  const { Autopilot } = await import('/src/autopilot.js');
  window._pilot = () => new Autopilot();
  // (no one is moved across the track by more than a hurrying step)
  window._jumps = [];
  const H = A.obstacles, one = H?._step;
  if (H) H._step = function (ob, s, tram, dt) {
    const lat = ob.lat, edge = ob.edge, was = ob.state;
    one.call(this, ob, s, tram, dt);
    if (ob.type === 'pedestrian' && Math.abs(ob.lat - lat) > 3.3 * dt) window._jumps.push({ kind: ob.kind, was, state: ob.state, edge: [edge, ob.edge], lat: [lat, ob.lat], d: ob.s - s, v: tram.v, late: ob.late });
  };
  // `n` steps, the tiles round the tram asked for between them, until `done` is true: the seconds it took, or null
  window._go = async (dt, secs, done, every = 60) => {
    const G = A.game, frame = () => new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(r)));
    for (let i = 0; i < secs / dt; i++) {
      if (done()) return i * dt;
      A.step(dt);
      if (i % every === 0) await frame();
    }
    if (done()) return secs;
    const g = A.game, s = A.ride.s; // (what the tram stands for, where it does not get on)
    console.warn('not got there', JSON.stringify({ secs, s, v: A.tram.v, notch: A.tram.notch, pilot: !!A.pilot, hold: g.hold ?? null, derailed: g.derailed, ended: g.ended ?? null, next: g.stops[g.nextStop]?.target - s, signals: g.signals.filter((x) => (x.s ?? x) > s - 5 && (x.s ?? x) < s + 80).length,
      cars: g.carsOnTrack.filter((c) => c.s > s - 5 && c.s < s + 80).map((c) => c.s - s), obstacles: g.obstacles.map((o) => [o.type, o.state, o.s - s]) }));
    return null;
  };
  return { ...o, on: !!A.obstacles, traffic: !!A.traffic, stops: A.game.stops.length, things: A.traffic?.traffic.things ?? null, list: A.game.obstacles.length };
}"""

# the ride's own: driven by the autopilot until three are put in the world, a parked car among them, each as drawn and how far ahead
OWN = """async ([dt]) => {
  const A = window.ride, G = A.game, H = A.obstacles, enter = H._enter, put = [];
  const first = { ...H.counts };
  H._enter = function (ob) { put.push({ type: ob.type, d: ob.s - A.ride.s, drawn: ob.gap.drawn && this.gaps.includes(ob.gap), fresh: A.ride.s - this.start < 5, moved: ob.moved, kind: ob.kind,
    marked: ob.type === 'pedestrian' && ob.kind !== 'on red' && this._marked(ob.near.x, ob.near.y), red: ob.kind === 'on red' && !!ob.group }); return enter.call(this, ob); };
  A.pilot = window._pilot();
  try {
    const t = await window._go(dt, 2400, () => put.length >= 3 && put.some((x) => x.type === 'parked'));
    return { t, first, put, inWorld: G.obstacles.length, counts: H.counts, log: H.log.length };
  } finally { H._enter = enter; }
}"""

# how many the seeds have over the whole run, and the rule alone on the same gaps (one stream over them all, the line game's)
RATES = """async (seeds) => {
  const A = window.ride, G = A.game, H = A.obstacles, T = A.traffic.traffic, things = T.things;
  const R = await import('/src/obstacles.js'), { CityObstacles } = await import('/src/cityObstacles.js'), { rng } = await import('/src/random.js');
  const near = (s) => R.clearOf(s, G.switches, G.signals), rate = R.obstacleRate('many');
  const U = H.rules, N = { gaps: 0, between: 0, lights: 0, onRed: 0, noLane: 0, hidden: 0, cars: 0, people: 0 }, line = { between: 0, cars: 0, onRed: 0 };
  let short = 0, least = Infinity; // (cars in sight from less than a tram at the speed allowed needs)
  let same = true, early = null; // (early: the seed with a parked car first, for the ride's own)
  const all = (seed) => {
    const fake = { obstacles: [], stops: G.stops, switches: G.switches, signals: G.signals, data: G.data, made: G.made, lists: G.lists, junctions: G.junctions };
    const O = new CityObstacles({ game: fake, ride: A.ride, graph: A.ride.graph, rate, seed, traffic: T, rules: U });
    O.lit = H.lit;
    O._route(A.ride.s);
    for (const g of O.gaps) O._draw(g);
    return O;
  };
  try {
    for (let k = 1; k <= seeds; k++) {
      const O = all(k), rand = rng(k);
      for (const f of ['gaps', 'between', 'lights', 'onRed', 'noLane', 'hidden']) N[f] += O.counts[f];
      const car = O.waiting.find((x) => x.type === 'parked');
      if (car && (!early || car.s < early.s)) early = { seed: k, s: car.s };
      for (const ob of O.waiting) {
        N[ob.type === 'parked' ? 'cars' : 'people']++;
        if (ob.type !== 'parked') continue;
        const v = Math.max(...Array.from({ length: 16 }, (_, i) => G.lists.limitAt(Math.max(0, ob.s - 10 * i)))) / 3.6, seen = O.seenFrom(ob.s, ob.lat);
        least = Math.min(least, seen);
        if (seen < 2 * v + v * v / 2 + 7.9) short++;
      }
      const key = (o) => JSON.stringify(o.waiting.map((x) => [x.type, x.model, x.s, x.lat]));
      if (k <= 3) same &&= key(all(k)) === key(O);
      for (const g of O.gaps) {
        const ob = R.betweenStops(rand, rate * U.rate, g.a + 40, g.b - 60, near, 0);
        if (ob) { line.between++; if (ob.type === 'parked') line.cars++; }
      }
      for (const g of O.gaps) for (const w of O._litOver(g.a, g.b)) if (R.atCrossing(rand, rate * U.rate, w.s, T._trackLevel(A.ride.route, w.s) !== 0, U.light)) line.onRed++;
    }
  } finally { T.things = things; }
  return { N, line, same, rate, early, short, least, share: U.rate };
}"""


# the next place ahead of the tram, `min` m on at the least, for one of `type` that can stand there: put there, by the city's own rule
# (none within reach: the autopilot drives on and it is looked for again, a parked car's first some way along the run)
PUT = """const put = async (type, min, opts = {}) => {
  for (let k = 0; k < 40; k++) {
    const ob = putNow(type, min, opts);
    if (ob) return ob;
    window.ride.pilot = window._pilot();
    const s = window.ride.ride.s + 400;
    if (await window._go(1 / 30, 900, () => window.ride.ride.s >= s, 600) === null) return null;
  }
  return null;
};
const putNow = (type, min, opts) => {
  const A = window.ride, G = A.game, H = A.obstacles;
  for (const o of G.obstacles) { o.state = 'gone'; o.there = false; }
  G.obstacles.length = 0;
  H.waiting.length = 0; H._draw = (g) => { g.drawn = true; }; // (none but those put, on the route made again too: the ride's own were met before)
  const C = (window._clearOf), free = (s) => !C(s, G.switches, G.signals) && !G.stops.some((q) => s > q.target - 70 && s < q.target + 50);
  const lit = opts.red ? H._litOver(A.ride.s + min, A.ride.s + 900) : [];
  const places = opts.red ? lit.map((w) => w.s) : Array.from({ length: 170 }, (_, i) => A.ride.s + min + 5 * i).filter(free);
  for (const s of places) {
    if (type === 'parked' ? !(H._laneAt(s)?.s > (opts.room || 0)) : !H._footway(s, -1) || (opts.far && !H._footway(s, 1))) continue;
    if (opts.straight) { const p = { ...H.way.at(s - 40, {}) }, q = H.way.at(s + 30, {}); if (p.hx * q.hx + p.hy * q.hy < 0.995) continue; }
    // (alone: the tram is put before it, on no car and no other tram)
    if (opts.alone) {
      const T = A.traffic.traffic, p = H.way.at(s - 15, {}), far = (b) => Math.hypot(b.x - p.x, b.y - p.y) > 45;
      if (!T.cars.every((c) => !c.active || !c.pose || far(c.pose)) || !(T._othersNow || []).every((o) => o.boxes.every(far))) continue;
    }
    const ob = H.put(type, s, { kind: opts.red ? 'on red' : 'put', group: lit.find((w) => w.s === s)?.group ?? null, seed: opts.seed ?? 5 });
    if (ob && (type === 'parked' ? ob.from === 'lane' && !(opts.room && Math.abs(ob.laneD) > 1) : ob.from === 'footway')) return ob; // (room: in its lane's middle too, a car behind it held)
    if (ob) { ob.state = 'gone'; ob.there = false; }
  }
  return null;
};"""

# a parked car met by the autopilot, with the bell or without: what came of it
PARKED = """async ([dt, bell]) => {
  %s
  const A = window.ride, G = A.game, H = A.obstacles, T = A.traffic.traffic;
  ({ clearOf: window._clearOf } = await import('/src/obstacles.js'));
  A.pilot = window._pilot();
  const ob = await put('parked', 160);
  if (!ob) return null;
  const n0 = { ...H.counts }, hits0 = G.collisions || 0, s0 = ob.s;
  const p = H.way.at(ob.s, { x: 0, y: 0, hx: 0, hy: 0 }), out = { from: ob.from, lat: ob.lat, lane: ob.lane.ln ?? ob.lane.id ?? null, ahead: ob.s - A.ride.s,
    off: Math.hypot(ob.x - p.x, ob.y - p.y), along: ob.hx * p.hx + ob.hy * p.hy };
  A.traffic.gameView.obstacles.sync(G.clock);
  out.drawn = !!A.traffic.gameView.obstacles.get(ob);
  const ring = G.ringBell;
  G.ringBell = () => {}; // (the autopilot rings for one by itself: here the test does, or no one)
  try {
    out.stood = await window._go(dt, 180, () => ob.state === 'waiting' || ob.state === 'gone');
    out.gap = ob.s - ob.half - A.ride.s; out.v = A.tram.v;
    if (bell) ring.call(G);
    out.back = await window._go(dt, 60, () => { out.said ||= G.messages.some((m) => m.text === window._bellHeard); return ob.state === 'gone' || ob.state === 'leaving'; });
    out.heard = H.counts.bell - n0.bell; out.said = !!out.said;
    out.asCar = H.counts.drivenOn - n0.drivenOn;
    const c = T.cars.find((x) => x.active && x.rand === ob.rand && Math.hypot(x.pose.x - ob.x, x.pose.y - ob.y) < 6);
    out.car = c ? { v: c.vNow, model: c.model === ob.model } : null;
    out.on = await window._go(dt, 180, () => A.ride.s > s0 + 20);
  } finally { G.ringBell = ring; }
  out.hits = (G.collisions || 0) - hits0;
  return out;
}""" % PUT

# a person crossing ahead of the tram that the autopilot drives (another place where the traffic held them back, up to `tries`)
WALKER = """async ([dt, bell, red]) => {
  %s
  const met = async () => {
  const A = window.ride, G = A.game, H = A.obstacles, T = A.traffic.traffic;
  ({ clearOf: window._clearOf } = await import('/src/obstacles.js'));
  A.pilot = window._pilot();
  const ob = await put('pedestrian', 160, { red, far: !bell && !red });
  if (!ob) return null;
  const n0 = { ...H.counts }, hits0 = G.collisions || 0, out = { lat0: ob.lat, ahead: ob.s - A.ride.s, s: ob.s, from: ob.from, there: ob.there, far: !!ob.far,
    group: ob.group, marked: H._marked(ob.near.x, ob.near.y), walk: Math.hypot(ob.x - ob.near.x, ob.y - ob.near.y) };
  A.traffic.gameView.obstacles.sync(G.clock);
  out.drawn = !!A.traffic.gameView.obstacles.get(ob);
  const ring = G.ringBell;
  G.ringBell = () => {};
  try {
    // (at a light: green for them until the tram is near, they stay; then its own)
    const green = H._green;
    if (red) { H._green = () => true; await window._go(dt, 240, () => ob.s - A.ride.s < 60 || ob.state !== 'idle'); out.stayedOnGreen = ob.state === 'idle'; H._green = green; }
    out.waited = await window._go(dt, 240, () => ob.state !== 'idle');
    out.aspect = red ? G.junctions.walkGroup(ob.group).aspect(ob.group) : null;
    out.d = ob.s - A.ride.s; out.dir = ob.dir; out.reach = 55 + A.tram.v * (2 + Math.max(0, ob.lead)) + 1;
    let last = ob.lat, step = 0, onTrack = false; const v0 = A.tram.v;
    out.crossed = await window._go(dt, 90, () => {
      if (bell && !out.rung && ob.s - A.ride.s < H.rules.bell - 5) { ring.call(G); out.rung = true; }
      if (A.tram.v > v0 + 0.5) out.faster = true;
      if (ob.state === 'walking') { if (!(ob.pause > 0)) step = Math.max(step, Math.abs(ob.lat - last) / dt); if (Math.abs(ob.lat) < 0.7) onTrack = true; }
      last = ob.lat;
      return ob.state === 'gone';
    });
    Object.assign(out, { pace: step, onTrack, asWalker: H.counts.walkedOn - n0.walkedOn, edge: H.counts.edge - n0.edge });
    out.on = await window._go(dt, 240, () => A.ride.s > ob.s + 20);
  } finally { G.ringBell = ring; }
  out.hits = (G.collisions || 0) - hits0; out.late = ob.late;
  return out;
  };
  let r = null, tries = 0;
  do r = await met(); while (!red && r?.late && ++tries < 5);
  return r && { ...r, tries };
}""" % PUT

# the bell: not heard past the rule's reach; within it the driver of a parked car sets out though the tram has not stood
RING = """async ([dt]) => {
  %s
  const A = window.ride, G = A.game, H = A.obstacles;
  ({ clearOf: window._clearOf } = await import('/src/obstacles.js'));
  const ob = await put('parked', 160);
  if (!ob) return null;
  // (driven there by the autopilot, its own bell silent)
  const ring = G.ringBell, out = { bell: H.rules.bell, seen: ob.noted.seen };
  A.pilot = window._pilot();
  G.ringBell = () => {};
  const at = async (d) => {
    const t = await window._go(dt, 240, () => ob.s - A.ride.s < d);
    ring.call(G); A.step(dt);
    return { t, d: ob.s - A.ride.s, v: A.tram.v, rung: ob.rung, state: ob.state };
  };
  try {
    out.far = await at(out.bell + 10); out.near = await at(out.bell - 5); out.timer = ob.timer;
    out.gone = await window._go(dt, 30, () => ob.state === 'gone'); out.end = ob.noted.end;
  } finally { G.ringBell = ring; }
  return out;
}""" % PUT

# a person held back until the tram, at 8 m/s, would be there before they are across: they stay there until it has passed, then cross
EDGE = """async ([dt, bell]) => {
  %s
  const A = window.ride, G = A.game, H = A.obstacles;
  ({ clearOf: window._clearOf } = await import('/src/obstacles.js'));
  const ob = await put('pedestrian', 60, { straight: true, alone: true });
  if (!ob) return null;
  A.pilot = null;
  const n = G.collisions || 0, n0 = H.counts.edge;
  ob.late = true; ob.state = 'walking'; ob.dir = Math.sign(-ob.lat); ob.pause = 0; ob.rung = bell; ob.lat = (bell ? -2.604 : -2.8) * ob.dir; // (hurrying, a step takes them 0.1 m)
  A.tram.s = ob.s - (bell ? 11 : 20); A.tram.v = 8;
  let least = Infinity, passed = null;
  const over = await window._go(dt, 60, () => {
    const d = ob.s - A.ride.s;
    if (passed === null) A.tram.v = 8; // (whatever brake the case before left on)
    if (d > -A.tram.length && d < 10) least = Math.min(least, Math.abs(ob.lat));
    if (passed === null && d < -A.tram.length - 1) { passed = ob.state; A.tram.v = 0; } // (no one drives it: it would roll on into a curve)
    return ob.state === 'gone';
  });
  return { held: H.counts.edge - n0, least, passed, over, hits: (G.collisions || 0) - n, derailed: !!G.derailed, at: A.ride.s - ob.s, v: A.tram.v, hold: G.holdTimer, state: ob.state };
}""" % PUT

# a car standing behind a parked one with our tram far off: how long until its driver comes back, and how the car's wait is noted
QUEUED = """async ([dt]) => {
  %s
  const A = window.ride, H = A.obstacles, T = A.traffic.traffic;
  ({ clearOf: window._clearOf } = await import('/src/obstacles.js'));
  const { chainHead } = await import('/src/waits.js'), { rng } = await import('/src/random.js');
  const ob = await put('parked', 160, { room: 40 });
  if (!ob) return null;
  A.pilot = null; A.tram.v = 0;
  A.tram.s = ob.s - 260; // (past where cars between bring the driver back for our tram)
  let draws = 0; const rand = T.rand, ids = T.nextCarId;
  T.rand = () => { draws++; return rand(); };
  let c;
  try { c = T.carAt(ob.lane, Math.max(0, ob.laneS - 25), 0, 1, ob.carType, rng(9)); } finally { T.rand = rand; }
  const out = { draws, ids: T.nextCarId - ids, near: ob.s - A.ride.s };
  let w = null; // (that car, or one of the traffic's own that came between)
  out.behind = await window._go(dt, 60, () => !!(w = T.cars.find((x) => x.active && x.waitFor === ob && x.vNow < 0.1)));
  if (!w) return { ...out, car: { active: c.active, lane: c.path === ob.lane.path, s: c.s, v: c.vNow, why: c.why, sees: c.seen?.what ?? null }, parked: { state: ob.state, there: ob.there, s: ob.laneS, d: ob.laneD, timer: ob.timer } };
  const h = chainHead(w, A.tram);
  Object.assign(out, { head: h.head === ob, kind: h.kind, stood: w.stood });
  out.back = await window._go(dt, 90, () => ob.state === 'gone' || ob.state === 'leaving');
  out.long = w.stood; out.guest = w === c;
  return out;
}""" % PUT

# what goes on into the traffic takes nothing from its stream, nor from its cars' ids or its walkers' slots
GUEST = """async () => {
  %s
  const A = window.ride, H = A.obstacles, T = A.traffic.traffic;
  ({ clearOf: window._clearOf } = await import('/src/obstacles.js'));
  const rand = T.rand, out = {};
  for (const type of ['parked', 'pedestrian']) {
    const ob = await put(type, 60);
    if (!ob) return null;
    const ids = T.nextCarId, own = T.slots.slice(0, T.walkerCap), cars = T.cars.filter((c) => !c.rand).length;
    let draws = 0;
    T.rand = () => { draws++; return rand(); };
    try { H._letGo(ob); } finally { T.rand = rand; }
    out[type] = { draws, ids: T.nextCarId - ids, slots: own.every((w, i) => T.slots[i] === w), cars: T.cars.filter((c) => !c.rand).length - cars,
      in: type === 'parked' ? T.cars.some((c) => c.active && c.rand === ob.rand) : T.slots.some((w) => w?.rand === ob.rand) };
  }
  return out;
}""" % PUT

# our tram over a parked car, and a person on the track inside that car: the watcher's counts
WATCHED = """async ([dt]) => {
  %s
  const A = window.ride, H = A.obstacles;
  ({ clearOf: window._clearOf } = await import('/src/obstacles.js'));
  const { cityTrafficWatch } = await import('/tools/bench/city_run.js'), w = cityTrafficWatch(A);
  const ob = await put('parked', 60);
  if (!ob) return null;
  A.pilot = null; A.tram.v = 0; A.tram.s = ob.s;
  const p = H.put('pedestrian', ob.s, { lat: -6 });
  p.state = 'walking'; p.dir = 1; p.pause = 0; p.s = ob.s; p.lat = ob.lat; p.speed = 0; H._pose(p);
  for (let i = 0; i < 9; i++) w.after({});
  const r = w.result(1, null).checks;
  p.state = 'gone'; ob.state = 'gone'; ob.there = p.there = false;
  return { overlap: r.overlap.kinds, walkerHit: r.walkerHit.kinds };
}""" % PUT

# the route made again another way: one crossing there goes on from where they are, not onto the other way
REMADE = """async () => {
  %s
  const A = window.ride, H = A.obstacles, G = A.game;
  ({ clearOf: window._clearOf } = await import('/src/obstacles.js'));
  const ob = await put('pedestrian', 60);
  if (!ob) return null;
  ob.state = 'walking'; ob.dir = Math.sign(-ob.lat); H._pose(ob);
  const stays = (H._route(A.ride.s), ob.state), n = H.counts.walkedOn;
  ob.tx += 30; H._route(A.ride.s);
  return { stays, then: ob.state, walkedOn: H.counts.walkedOn - n };
}""" % PUT

# a ride begun by its address, one begun as the menu's Start does with the menu's option, and one with the option off
MENU = """async (url) => {
  const o = document.getElementById('optObst'), out = { first: !!window.ride.obstacles, menu: o.value };
  if (!await window.cityPage.begin(url)) return null;
  out.normal = window.ride.obstacles?.rate ?? null;
  out.things = !!window.ride.traffic?.traffic.things;
  window.oldRide = [window.ride.obstacles, window.ride.game, window.ride.traffic?.traffic].filter(Boolean).map((x) => new WeakRef(x));
  o.value = 'off'; o.dispatchEvent(new Event('change'));
  if (!await window.cityPage.begin(url)) return null;
  out.off = window.ride.obstacles ?? null;
  return out;
}"""

# one driven into at 8 m/s, no one driving: the points and the hold
HIT = """async ([dt, type]) => {
  %s
  const A = window.ride, G = A.game, H = A.obstacles;
  ({ clearOf: window._clearOf } = await import('/src/obstacles.js'));
  await window._go(dt, 15, () => !(G.holdTimer > 0)); // (held by the one before)
  const ob = await put(type, 60, { alone: true });
  if (!ob) return null;
  A.pilot = null;
  if (type === 'pedestrian') { ob.state = 'walking'; ob.dir = 1; ob.pause = 0; ob.lat = -0.5; }
  A.tram.s = ob.s - (ob.half ?? 0) - 3; A.tram.v = 8;
  const was = { ...G.penalties }, n = G.collisions || 0;
  const t = await window._go(dt, 5, () => (G.collisions || 0) > n);
  const lost = Object.fromEntries(Object.entries(G.penalties).map(([k, v]) => [k, v - (was[k] || 0)]).filter((x) => x[1]));
  const out = { t, lost, points: lost.collision || 0, v: A.tram.v, hold: G.holdTimer, state: ob.state, counted: H.counts.hit };
  await window._go(dt, 1, () => false);
  out.once = (G.collisions || 0) - n; out.left = G.obstacles.includes(ob);
  return out;
}""" % PUT


def main_test(base):
    errors, fails = [], []

    def check(ok, what):
        print(("ok   " if ok else "FAIL ") + what.encode("ascii", "replace").decode(), flush=True)
        if not ok:
            fails.append(what)

    with sync_playwright() as p:
        browser = gpu.launch(p)[0]
        ctx = browser.new_context(viewport={"width": 960, "height": 600}, locale="en-US")
        ctx.add_init_script("try { localStorage.setItem('tram.lang', 'en'); } catch {}")
        page = ctx.new_page()
        page.set_default_timeout(600000)
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.on("console", lambda m: print(m.text) if m.text.startswith("not got there") else None)

        def opened(query, seed=1):
            page.goto(f"{base}/index.html?line=city&radio=0{query}")
            page.wait_for_function("() => window.cityPage?.ride && document.getElementById('loading')?.classList.contains('hidden')")
            return page.evaluate(OPEN, [ROUTE, seed])

        o = opened("&obstacles=off")
        check(o["on"] is False and o["things"] is None and o["list"] == 0, f"with Obstacles off nothing is made: {o}")

        o = opened("&obstacles=many")
        print(json.dumps(o, ensure_ascii=True))
        check(o["on"] and o["traffic"] and o["things"] is not None, "with Obstacles on, the run has them and its traffic knows them")
        page.evaluate("async () => { window._bellHeard = (await import('/src/i18n.js')).t('msg.bellHeard'); }")

        r = page.evaluate(RATES, SEEDS)
        N, L = r["N"], r["line"]
        print(json.dumps(r))
        gaps, lights = N["gaps"], N["lights"]
        check(gaps >= 20 * SEEDS and lights >= 10 * SEEDS, f"{gaps // SEEDS} gaps between stops and {lights // SEEDS} crossings with a walkers' light a run")
        check(r["share"] == 0.5, f"the city's rate is half the line game's: {r['share']}")
        # (two samples of the same rate p over n: within 4 standard deviations of each other)
        for what, a, b, n in (("between two stops", N["between"], L["between"], gaps), ("crossing on red", N["onRed"], L["onRed"], lights),
                              ("cars drawn", N["cars"] + N["noLane"] + N["hidden"], L["cars"], gaps)):
            q = (a + b) / (2 * n)
            check(a > 0 and abs(a - b) <= 4 * (2 * n * q * (1 - q)) ** 0.5, f"{what}: {a} over {SEEDS} seeds, the rule {b} (of {n})")
        check(N["cars"] + N["people"] == N["between"] + N["onRed"], f"none lost: {N['cars']} cars, {N['people']} people, {N['noLane']} of them for a car with no lane, {N['hidden']} with none in sight")
        check(r["short"] == 0 and N["cars"] > 0, f"every car in sight in time for the speed allowed: {r['short']} are not, the least {r['least']} m")
        check(r["same"], "the same seed has the same ones")

        o = opened("&obstacles=many", r["early"]["seed"])
        page.evaluate("async () => { window._bellHeard = (await import('/src/i18n.js')).t('msg.bellHeard'); }")
        r = page.evaluate(OWN, [STEP])
        print(json.dumps(r))
        check(r["t"] is not None and len(r["put"]) >= 3 and all(x["drawn"] for x in r["put"]), f"the ride puts its own on its way: {len(r['put'])} in {r['t']} s")
        # (one moved to the nearest footway stands up to LOOK + WALK_ASIDE m from where it was drawn; NEAR_START at the ride's start)
        check(all((40 if x["fresh"] else 150) - 5 <= x["d"] - min(0, x["moved"]) and x["d"] - max(0, x["moved"]) <= (220 if x["type"] == "parked" else 350) for x in r["put"]),
              f"each {[round(x['d']) for x in r['put']]} m ahead of the tram")

        check(not any(x["marked"] for x in r["put"]) and all(x["red"] for x in r["put"] if x["kind"] == "on red"), "no one but at a light steps out near a marked crossing")
        r = page.evaluate("async () => { const { CITY, rulesOf } = await import('/src/cityObstacles.js'), r = rulesOf('bell:60,back:3-5,heard:2,rate:x,no:1'); return { r, city: CITY }; }")
        check(r["r"] == {**r["city"], "bell": 60, "back": [3, 5], "heard": [2, 2]}, f"an address changes the rules it names, and only those: {r['r']}")

        for bell in (False, True):
            r = page.evaluate(PARKED, [STEP, bell])
            print(json.dumps(r))
            name = f"a parked car, {'the bell rung' if bell else 'no bell'}"
            if not r:
                check(False, f"{name}: no place for one ahead")
                continue
            check(r["from"] == "lane" and r["off"] < 2.5 and r["along"] > 0.9 and r["drawn"], f"{name}: stands {r['off']:.1f} m off the track's middle, along its lane, drawn")
            check(r["stood"] is not None and 0 < r["gap"] < 70 and r["v"] < 0.1, f"{name}: the autopilot stands {r['gap']:.1f} m behind it")
            lo, hi = (4.9, 10.2) if bell else (14.9, 35.2)
            check(r["back"] is not None and lo <= r["back"] <= hi, f"{name}: its driver drives off after {r['back']} s ({lo} to {hi})")
            check(r["heard"] == int(bell) and (r["said"] or not bell), f"{name}: heard {r['heard']} times, said: {r['said']}")
            check(r["asCar"] == 1 and r["car"] is not None and r["car"]["model"], f"{name}: it goes on as a car of the traffic: {r['car']}")
            check(r["on"] is not None and r["hits"] == 0, f"{name}: the tram went on after {r['on']} s, {r['hits']} collisions")

        r = page.evaluate(RING, [STEP])
        print(json.dumps(r))
        check(bool(r) and not r["far"]["rung"] and r["far"]["state"] == "idle", f"the bell {r and r['bell'] + 10} m off is not heard")
        check(bool(r) and r["near"]["rung"] and r["near"]["state"] == "waiting" and r["near"]["v"] > 0.5 and r["timer"] <= 10 and r["gone"] is not None and r["end"] == "drove on",
              f"heard {r and r['bell'] - 5} m off, the driver sets out though the tram still comes, and drives on: {r and r['gone']} s")

        for bell, red in ((False, False), (True, False), (False, True)):
            r = page.evaluate(WALKER, [STEP, bell, red])
            print(json.dumps(r))
            name = f"a {'walker on red' if red else 'walker'}, {'the bell rung' if bell else 'no bell'}"
            if not r:
                check(False, f"{name}: no place for one ahead")
                continue
            check(r["from"] == "footway" and r["walk"] < (4 if red else 0.6) and abs(r["lat0"]) > 2.5 and r["drawn"] and not r["there"], f"{name}: waits on a footway {abs(r['lat0']):.1f} m from the track, drawn, in no one's way")
            if red:
                check(r["group"] and r["stayedOnGreen"] and r["aspect"] != "green", f"{name}: at a crossing with a light, stays while it is green for them, goes on {r['aspect']}")
            check(r["waited"] is not None and 0 < r["d"] <= r["reach"] and r["dir"] == (1 if r["lat0"] < 0 else -1), f"{name}: sets off across with the tram {r['d']:.0f} m away")
            pace = 3.2 if bell else 1.3
            check(r["crossed"] is not None and r["onTrack"] and abs(r["pace"] - pace) < 0.05, f"{name}: crosses at {r['pace']:.2f} m/s ({pace}) in {r['crossed']} s")
            check(r["edge"] == 0 or r.get("faster") or (red and r["late"]), f"{name}: does not wait at the track's edge for the tram ({r['edge']}; the tram faster since they set off: {r.get('faster', False)}; held back before: {r['late']})")
            check(r["asWalker"] == int(r["far"]), f"{name}: goes on as a walker of the traffic ({r['asWalker']}, a footway there: {r['far']})")
            check(r["on"] is not None and r["hits"] == 0, f"{name}: the tram went on, {r['hits']} collisions")

        for bell in (False, True):
            r = page.evaluate(EDGE, [STEP, bell])
            print(json.dumps(r))
            # (outside the 2.5 m the autopilot stops for: nearer, a tram standing for them and they for it would stay so)
            check(bool(r) and r["held"] == 1 and 2.5 < r["least"] < 2.8 and r["passed"] == "walking" and r["over"] is not None and r["hits"] == 0,
                  f"a person too near a coming tram{', the bell rung,' if bell else ''} waits at the track's edge ({r and r['least']} m) and crosses once it has passed")

        jumps = page.evaluate("window._jumps")
        check(jumps == [], f"no one jumps on their way over the track: {jumps[:3]}")

        o = opened("&obstacles=many")  # (from the run's start again: the tram was put here and there)
        r = page.evaluate(QUEUED, [STEP])
        print(json.dumps(r))
        check(bool(r) and r["behind"] is not None and r.get("head") and r["kind"] == "parked car", f"a car behind a parked one waits for it, the head of its chain: {r and r.get('kind')}")
        check(bool(r) and r.get("back") is not None and 34 <= r["back"] + r["stood"] <= 57 and r["long"] < 60, f"its driver comes back for a car standing there, after {r and r.get('long')} s of its stand")

        r = page.evaluate(GUEST)
        print(json.dumps(r))
        check(bool(r) and all(r[k]["draws"] == 0 and r[k]["ids"] == 0 and r[k]["slots"] and r[k]["cars"] == 0 and r[k]["in"] for k in r), "one gone on into the traffic takes no draw, no id and no slot of its own ones")
        r = page.evaluate(WATCHED, [STEP])
        print(json.dumps(r))
        check(bool(r) and r["overlap"].get("our tram / parked car") == 1 and r["walkerHit"].get("person on the track / parked car") == 1, f"the traffic check's watcher sees them: {r}")
        r = page.evaluate(REMADE)
        check(bool(r) and r["stays"] == "walking" and r["then"] == "gone" and r["walkedOn"] == 1, f"the route made again another way: one crossing walks on from where they are: {r}")

        for kind, points in (("parked", 300), ("pedestrian", 500)):
            r = page.evaluate(HIT, [STEP, kind])
            print(json.dumps(r))
            check(bool(r) and r["t"] is not None and r["points"] == points, f"{kind} driven into: {r and r['points']} points, the line game's {points}")
            check(bool(r) and r["v"] == 0 and 9 < r["hold"] <= 10 and r["once"] == 1 and not r["left"], f"{kind}: the tram held {r and r['hold']} s, once, and it is gone")
        jumps = page.evaluate("window._jumps")
        check(jumps == [], f"no one jumps on their way over the track: {jumps[:3]}")
        text = page.evaluate("() => window.ride.obstacles.describe()")
        check(isinstance(text, str) and text.endswith("\n") and ("obstacles" in text or " in " in text), f"F8's line: {text.strip()}")

        page.goto(f"{base}/index.html?line=city&radio=0&trams=0")
        page.wait_for_function("() => window.cityPage?.ride && document.getElementById('loading')?.classList.contains('hidden')")
        r = page.evaluate(MENU, "?line=city&from=U1040Z1P")
        print(json.dumps(r))
        check(bool(r) and r["first"] is False and r["menu"] == "normal" and r["normal"] == 0.28 and r["things"] and r["off"] is None,
              f"none on a ride an address begins, the menu's option on one the menu begins: {r}")
        page.evaluate("() => new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(r)))")
        cdp = ctx.new_cdp_session(page)
        for _ in range(2):
            cdp.send("HeapProfiler.collectGarbage")
        check(page.evaluate("oldRide.length === 3 && oldRide.every((x) => !x.deref())"), "the ride with obstacles is collectible once replaced")
        browser.close()
    check(errors == [], f"page errors: {errors[:3]}")
    return fails


if __name__ == "__main__":
    if not all(os.path.exists(os.path.join(ROOT, "data", f)) for f in NEEDS):
        print("skipped: needs " + ", ".join(NEEDS))
        sys.exit(0)

    class Quiet(serve.NoCache):
        def log_message(self, *args):
            pass

    faulthandler.dump_traceback_later(1200, exit=True)  # (a test that drives a page has a time limit)
    server = serve.Server(("127.0.0.1", 0), lambda *a, **k: Quiet(*a, directory=ROOT, **k))
    server.identity, server.rate, server.lan = None, 0, False
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        failed = main_test(f"http://127.0.0.1:{server.server_port}")
    finally:
        server.shutdown()
    if failed:
        print("FAIL:", *failed, sep="\n  ")
        sys.exit(1)
    print("ok")
