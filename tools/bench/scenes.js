// SPDX-License-Identifier: AGPL-3.0-or-later
// Traffic scenes (#566): small street networks built in code and driven on the traffic core (src/traffic.js) without the
// world: no line data, no ground, no meshes. A scene is roads (each a polyline, two-way or one-way), footway pieces with
// their links, our track and tram if it needs them, and the cars and walkers it places itself. It runs at the game's
// fixed step (1/30 s, src/main.js STEP) and reports what tools/test_traffic_scenes.py asserts.
//
// The network goes to Traffic in the build's own format (tools/network.py, data/lineN.network.json: points in mm,
// lengths in cm): a lane per direction 1.75 m right of a two-way road's line (on the line of a one-way road), trimmed
// back from both ends as the build trims them (5 m, or a fifth of a short road), every 2 m. Roads meet where their ends
// round to the same metre. The game is a stub with no stops and no opposite track, so no AI tram comes; the traffic's
// spawn index is emptied, so the only cars and walkers are the scene's. A car's type and size come from its id
// (Traffic._identify, src/carTypes.js, #250), as in the game. Ideas from openOMSI's traffic tests (AGPL-3.0-only),
// written anew.
import { lineGraph } from '../../src/trackView.js';
import { Traffic, boxesApart, tramBoxes, MAX_WALKERS } from '../../src/traffic.js';
import { Route } from '../../src/route.js';
import { T3 } from '../../src/tram.js';
import { rng } from '../../src/random.js';
import { RoadHeights } from '../../src/roadHeights.js';

export const STEP = 1 / 30;

const key = ([x, y]) => `${Math.round(x)},${Math.round(y)}`;
const mm = (pts) => pts.flatMap(([x, y]) => [Math.round(x * 1000), Math.round(y * 1000)]);

// a polyline's points every `step` m (a Route for its arc length)
function dense(pts, step = 1) {
  const R = new Route(pts), out = [];
  const n = Math.max(1, Math.ceil(R.length / step));
  for (let i = 0; i <= n; i++) { const p = R.at((R.length * i) / n); out.push([p.x, p.y]); }
  return out;
}

// the network of a scene: roads [{ p, o, off }], walks [{ p, link, links: [[[k, s]...], [[k, s]...]] }] (s in m)
function network(roads, walks) {
  const N = { roads: [], lanes: [], walks: [], doors: [], lights: [], lightSigs: [], heads: [], pedCross: [], pedHeads: [] };
  roads.forEach((r, i) => {
    const o = r.o ? 1 : 0, off = r.off ?? (o ? 0 : 1.75), R = new Route(r.p), L = R.length;
    N.roads.push({ p: mm(dense(r.p, 2)), w: o ? 3.5 : 7, o, tram: 0, b: 0, t: 0, ln: o ? 1 : 2, ends: [key(r.p[0]), key(r.p[r.p.length - 1])], way: i });
    const trim = Math.min(5, L * 0.2);
    for (const d of o ? [1] : [1, -1]) {
      const pts = [], n = Math.max(2, Math.ceil((L - 2 * trim) / 2));
      for (let j = 0; j <= n; j++) {
        const u = trim + ((L - 2 * trim) * j) / n, p = R.at(d > 0 ? u : L - u), hx = p.hx * d, hy = p.hy * d;
        pts.push([p.x + hy * off, p.y - hx * off]);
      }
      N.lanes.push({ road: i, dir: d, sel: 0, p: mm(pts) });
    }
  });
  for (const w of walks) {
    N.walks.push({ p: mm(dense(w.p, 0.5)), link: !!w.link, links: (w.links || [[], []]).map((e) => e.map(([k, s]) => [k, Math.round(s * 100)])) });
  }
  return N;
}

// The same roads and lanes in the city's format (#1190): data/city.roads.json's edges (points in mm, each after the first
// the difference from the one before; nodes where the roads' ends round to the same metre) and data/city.lanes.json's
// lanes and paths (tools/city_lanes.py). A road is an edge whose points are its lanes' points (the old lanes': every 2 m
// between its two trimmed ends) and its two ends; a lane is that edge's line moved across (1.75 m right of a two-way
// road's line, on a one-way road's), from the first lane point to the last (`from`, `to` in cm along the edge, as
// exactly as a float holds them); the paths are the old connectors (each lane to every other road's lane starting where
// it ends, not back at more than 127 degrees, in the order the old ones were offered), each the old cubic: tangent to
// both lanes, a third of the chord long (`c`, the handles in dm from the two ends, as exactly as a float holds them).
// Every car keeps its lane's middle, so a scene runs as on the build's own format (tools/test_traffic_scenes.py).
// `local`: the roads whose lanes the file marks a car's for its own places only (a driveway); `shut`: the roads the
// roads file does not open to cars (`car` 0). A one-way road of `lanes` 2 (the city's format only, #1191) has its lane
// 1.6 m left of its line and a second one 1.6 m right, number 1 from the driver's left, with no paths of its own.
function cityNetwork(roads, N, local = [], shut = []) {
  const nodes = new Map(), node = (p) => { const k = key(p); if (!nodes.has(k)) nodes.set(k, nodes.size); return nodes.get(k); };
  const E = { a: [], b: [], way: [], length: [], xy: [], level: [], car: [] };
  const Lf = { edge: [], dir: [], i: [], kind: [], off: [], w: [], from: [], to: [] }, only = [];
  // (the old lanes' points, m from mm, as the traffic reads them)
  const lanePts = N.lanes.map((l) => { const out = []; for (let i = 0; i < l.p.length; i += 2) out.push([l.p[i] / 1000, l.p[i + 1] / 1000]); return out; });
  let li = 0;
  roads.forEach((r, k) => {
    const o = r.o ? 1 : 0, off = r.off ?? (o ? 0 : 1.75), R = new Route(r.p), L = R.length;
    // (its points: its first lane's, through the road's own line: a two-way road's are moved back onto it)
    const first = lanePts[li], d0 = N.lanes[li].dir;
    const mid = first.map(([x, y], j) => {
      if (!off) return [x, y];
      const trim = Math.min(5, L * 0.2), n = first.length - 1, u = trim + ((L - 2 * trim) * j) / n, p = R.at(d0 > 0 ? u : L - u);
      return [p.x, p.y];
    });
    const pts = [[r.p[0][0], r.p[0][1]], ...mid, [r.p[r.p.length - 1][0], r.p[r.p.length - 1][1]]];
    const flat = [], abs = mm(pts);
    for (let i = 0; i < abs.length; i += 2) flat.push(i ? abs[i] - abs[i - 2] : abs[i], i ? abs[i + 1] - abs[i - 1] : abs[i + 1]);
    E.a.push(node(r.p[0])); E.b.push(node(r.p[r.p.length - 1])); E.way.push(k); E.xy.push(flat); E.level.push(0); E.car.push(shut.includes(k) ? 0 : 1);
    // (the lane's ends along the edge, from the points as the traffic reads them)
    const q = []; let x = 0, y = 0;
    for (let i = 0; i < flat.length; i += 2) { x += flat[i]; y += flat[i + 1]; q.push([x / 1000, y / 1000]); }
    const cum = [0];
    for (let i = 1; i < q.length; i++) cum.push(cum[i - 1] + Math.hypot(q[i][0] - q[i - 1][0], q[i][1] - q[i - 1][1]));
    E.length.push(Math.round(cum[cum.length - 1] * 1000));
    for (const d of o ? [1] : [1, -1]) {
      Lf.edge.push(k); Lf.dir.push(d); Lf.i.push(0); Lf.kind.push(0); Lf.off.push(Math.round((r.lanes > 1 ? -1.6 : off) * 100) * d); Lf.w.push(r.w ?? 300);
      Lf.from.push(cum[1] * 100); Lf.to.push(cum[cum.length - 2] * 100);
      if (local.includes(k)) only.push([li, 'driveway']);
      li++;
    }
  });
  // the paths: as the old traffic offered them (src/traffic.js nextLanes on the build's format)
  const ends = N.lanes.map((l, i) => {
    const p = lanePts[i], n = p.length;
    const head = (a, b) => { const dx = b[0] - a[0], dy = b[1] - a[1], l2 = Math.hypot(dx, dy) || 1; return [dx / l2, dy / l2]; };
    const a = p[n - 2], b = p[n - 1];
    return { start: p[0], h0: head(p[0], p[1]), end: [a[0] + (b[0] - a[0]), a[1] + (b[1] - a[1])], h1: head(a, b),
      from: key(roads[l.road].p[l.dir > 0 ? 0 : roads[l.road].p.length - 1]), to: key(roads[l.road].p[l.dir > 0 ? roads[l.road].p.length - 1 : 0]) };
  });
  const P = { a: [], b: [], c: [] };
  N.lanes.forEach((la, i) => {
    N.lanes.forEach((lb, j) => {
      if (lb.road === la.road || ends[j].from !== ends[i].to) return;
      if (ends[j].h0[0] * ends[i].h1[0] + ends[j].h0[1] * ends[i].h1[1] <= -0.6) return;
      const A = ends[i].end, B = ends[j].start, d = Math.hypot(B[0] - A[0], B[1] - A[1]) / 3;
      P.a.push(i); P.b.push(j);
      P.c.push(ends[i].h1[0] * d * 10, ends[i].h1[1] * d * 10, -ends[j].h0[0] * d * 10, -ends[j].h0[1] * d * 10, (la.dir > 0 ? 1 : 0) | (lb.dir < 0 ? 2 : 0));
    });
  });
  // (the second lanes, after every other: the paths above number the lanes as the line's network does)
  roads.forEach((r, k) => {
    if (!(r.o && r.lanes > 1)) return;
    const j = Lf.edge.indexOf(k);
    Lf.edge.push(k); Lf.dir.push(1); Lf.i.push(1); Lf.kind.push(0); Lf.off.push(160); Lf.w.push(r.w ?? 300); Lf.from.push(Lf.from[j]); Lf.to.push(Lf.to[j]);
  });
  const R = { format: 1, build: 'scene', edges: E, nodes: { xy: [...nodes.keys()].flatMap((k) => k.split(',').map((v) => +v * 1000)) } };
  const C = { format: 1, roads: 'scene', station: 10, kinds: ['drive', 'bus', 'cycle', 'parking'], lanes: Lf, connectors: P, joins: { a: [], b: [], c: [] },
    groups: [], group: [], stops: [], unlit: [], rails: [], crossings: [], over: [], local: only };
  return { R, C };
}

// the format the scenes are built in (useFormat: the test runs each in both, #1190); the scenes of roads of two lanes a way
// and of the tiles' stop lanes, in the city's format only (#1191)
let FORMAT = 'city';
export const CITY_ONLY = new Set(['passStopped', 'changeFaster', 'stopBeside']);
export const useFormat = (f) => { FORMAT = f; };

// A scene's traffic: { roads, walks, track (our tram's polyline), back (the opposite track's, its trams' way), tram: { s,
// v }, seed, surface (the ground's height at x, y: 0 without), local (the city's format: roads whose lanes are a car's for
// its own places only), shut (the city's format: roads not open to cars) }; `format`: the roads and lanes in the city's format
// ('city', #1190) or the build's own of a line ('line', data/lineN.network.json). Returns the Traffic; its game stub is
// T.game (T.game.hits: the collisions the rules report). `given`: { R, C }, the roads and lanes in the city's format
// themselves (tools/bench/lane_scenes.js); `laneChange`: the cars change lane for their turn (#1508).
export function build({ roads = [], walks = [], track = null, back = null, tram = null, seed = 1, surface = () => 0, local = [], shut = [], format = FORMAT, given = null, laneChange = false, compactQueue = false } = {}) {
  const N = network(roads, walks), city = given || (format === 'city' ? cityNetwork(roads, N, local, shut) : null);
  const route = new Route(dense(track || [[-500, 9000], [500, 9000]], 1)), backRoute = back ? new Route(dense(back, 1)) : null;
  // (the track as a graph of one edge a route, its graph route over it: the rules find what lies by the track on its
  // edges, src/trackView.js, as on the city's graph, #1193)
  const TG = lineGraph([route.pts, ...(backRoute ? [backRoute.pts] : [])]);
  route.graphRoute = TG.routes[0];
  if (backRoute) backRoute.graphRoute = TG.routes[1];
  const hits = [];
  const game = {
    tram: { s: tram?.s ?? 0, v: tram?.v ?? 0, cars: 1, length: T3.length },
    backRoute, platforms: [], stops: [], signals: [], segments: [], gauntlets: [], limits: [],
    data: { line: 'scene', stops: [], switches: [] }, opts: { speedFacts: { past: [] }, laneChange, compactQueue }, clock: 0, nextStop: 0, hits,
    _collision(what) { hits.push({ clock: this.clock, what }); },
  };
  const ground = { surface, way: () => () => 0, trackAt: () => 0, profile: { height: () => 0, overBridge: () => false } };
  const T = new Traffic({ line: 'scene', network: N, roads: N.roads, stops: [], trackGraph: TG.graph, ...(city && { cityRoads: city.R, cityLanes: city.C, cityArea: null }) },
    route, ground, game, rng(seed));
  T.index = new Map(); // (no spawning: the scene's cars and walkers only)
  T.spawnTimer = Infinity;
  T.backLimits = []; // (no tram comes on the opposite track: its speed limits, from the line's data, are not needed)
  T.slots = new Array(MAX_WALKERS).fill(null);
  return T;
}

// the lane of road k going `dir` (+1 along its points)
export const laneOf = (T, k, dir = 1) => T.laneList.find((l) => l.k === k && l.dir === dir);

// a car on road k's lane `dir`, s m along it, wanting v m/s (moving at vNow, else as the game spawns: at v); `next`: the
// road it takes at the junction ahead (else the traffic chooses); `id`: its identity (type, size, boldness)
export function addCar(T, { road, dir = 1, sel = 0, s, v = 10, vNow = null, next = null, id }) {
  const lane = sel ? T.laneList.find((l) => l.k === road && l.dir === dir && l.sel === sel) : laneOf(T, road, dir);
  const c = { model: 0, active: true, alpha: 1, kind: 'road', lane, road: lane.road, dir: lane.dir, conn: null, next: undefined, next2: undefined,
    next2From: null, lightGo: null, lightHold: null, lead: null, path: lane.path, s, v, vNow, coast: null, hitTram: false, stood: 0,
    z: undefined, seen: null, why: null };
  if (next !== null) c.next = T.nextLanes(lane).find((b) => b.k === next) || null;
  T._identify(c, id);
  T.nextCarId = Math.max(T.nextCarId || 0, c.id);
  T.cars.push(c);
  return c;
}

// a walker on walk k, s m along it, going dir at v m/s (on the walk's line)
export function addWalker(T, { walk, s, dir = 1, v = 1.3 }) {
  const i = T.slots.indexOf(null);
  const w = { walk: T.walks[walk], s, dir, v, side: 0, alpha: 1, goal: 1e9, walked: 0 };
  T.slots[i] = w;
  return w;
}

// Our tram as a stand-in driver drives it: up to vMax, braking (1.3 m/s2, at most 3) to stand 4 m behind a car on the
// track or on a crossing of it, and only for those
function driveTram(T, dt, vMax) {
  const g = T.game, tram = g.tram;
  const ahead = [...(g.carsOnTrack || []), ...(g.carsCrossing || []).filter((x) => x.onTrack)].filter((o) => o.s > tram.s - 1).map((o) => o.s - tram.s);
  const gap = ahead.length ? Math.min(...ahead) : Infinity;
  const vt = Math.min(vMax, Math.sqrt(2 * 1.3 * Math.max(0, gap - 4)));
  tram.v = vt > tram.v ? Math.min(vt, tram.v + 1 * dt) : Math.max(vt, tram.v - 3 * dt);
  tram.s += tram.v * dt;
}

// the cars' boxes overlapping each other or our tram's body, the deepest of each pair: [{ a, b, depth, clock }]
function overlaps(T) {
  const g = T.game, out = [];
  const boxes = T.cars.filter((c) => c.active && c.alpha > 0.5 && c.path).map((c) => {
    const p = T.carPoint(c); // (where it is across its strip, #1191)
    return { x: p.x, y: p.y, hx: p.hx, hy: p.hy, l: c.half, w: c.halfW, who: `car${c.id}` };
  });
  for (const b of tramBoxes(g.tram.s, 1, (q) => { const p = T.route.at(q); return [p.x, p.y, 0, 0]; })) boxes.push({ x: b.x, y: b.y, hx: b.hx, hy: b.hy, l: 7.0, w: 1.25, who: 'tram' });
  for (const w of T.slots || []) if (w && w.alpha > 0.5 && w.x !== undefined) boxes.push({ x: w.x, y: w.y, hx: 1, hy: 0, l: 0.25, w: 0.25, who: 'walker' });
  for (let i = 0; i < boxes.length; i++) {
    for (let j = i + 1; j < boxes.length; j++) {
      if (boxes[i].who === 'walker' && boxes[j].who === 'walker') continue; // (walkers pass through each other)
      const d = boxesApart(boxes[i], boxes[j]);
      if (d < -0.05) out.push({ a: boxes[i].who, b: boxes[j].who, depth: Math.round(-d * 100) / 100, clock: Math.round(g.clock * 10) / 10 });
    }
  }
  return out;
}

// Run a scene for `t` s at STEP: `tram` the tram's top speed (it stands without), `each(T, clock)` after every step.
// Returns { clock, hits, overlaps (the deepest per pair), cars: each car's end state, trace (every `traceEvery` s) }
export function run(T, { t = 60, tram = null, each = null, focus = [0, 0], traceEvery = 0 } = {}) {
  const g = T.game, worst = new Map(), trace = [];
  const n = Math.round(t / STEP);
  for (let k = 0; k < n; k++) {
    g.clock += STEP;
    if (tram !== null) driveTram(T, STEP, tram);
    T.update(STEP, focus);
    for (const o of overlaps(T)) { const kk = `${o.a}|${o.b}`; if (!worst.has(kk) || worst.get(kk).depth < o.depth) worst.set(kk, o); }
    if (each) each(T, g.clock);
    if (traceEvery && k % Math.round(traceEvery / STEP) === 0) trace.push(state(T));
  }
  return { clock: Math.round(g.clock * 10) / 10, hits: g.hits, overlaps: [...worst.values()], cars: state(T).cars, trace,
    walkLoops: [...T.walkLoops.entries()], walkLeaves: [...T.walkLeaves.entries()],
    // (the waits-for graph, #560: heads of chains standing a minute or more by kind, circles by class; of circles of cars,
    // those let go by class; circles through a tram broken; cars given up)
    heads: T.longChainCount || {}, circles: T.waitCircleCount || {}, longChains: T.longChains || [],
    letGo: T.circlesLetGo || {}, broken: T.cyclesBroken || 0, givenUp: T.givenUp || 0 };
}

// every car and walker, rounded: what the order test compares and the scenes report
export function state(T) {
  const r = (v) => (v === null || v === undefined ? v : Math.round(v * 1000) / 1000);
  return {
    clock: r(T.game.clock),
    tram: { s: r(T.game.tram.s), v: r(T.game.tram.v) },
    cars: T.cars.filter((c) => c.kind === 'road').map((c) => ({ id: c.id, type: c.type?.id, active: c.active, road: c.lane?.k, dir: c.lane?.dir,
      conn: !!c.conn, s: r(c.s), v: r(c.vNow), why: c.why, waitFor: c.waitFor ? (c.waitFor.kind === 'road' ? `car${c.waitFor.id}` : 'tram') : null,
      yielding: !!c.yielding })).sort((a, b) => a.id - b.id),
    walkers: (T.slots || []).filter(Boolean).map((w) => ({ x: r(w.x), y: r(w.y), s: r(w.s), leave: !!w.leave })),
  };
}

// ---------------------------------------------------------------------------------------------------------- the scenes
// Each returns { T, t, tram, each, report }: play(name, args) runs it and adds report() to run()'s result.
const r1 = (v) => Math.round(v * 10) / 10;
const cross = () => [{ p: [[-60, 0], [0, 0]] }, { p: [[0, 0], [60, 0]] }, { p: [[0, -60], [0, 0]] }, { p: [[0, 0], [0, 60]] }];
const seg = (a, b, links, link = false) => ({ p: [a, b], links, link });
const len = (a, b) => Math.hypot(b[0] - a[0], b[1] - a[1]);

// cars one behind another on road k's lane `dir`, the first's middle at s, 1.5 m between them: [{ id, v, vNow }]
function queue(T, road, dir, s, cars, next = null) {
  const out = [];
  let prev = null;
  for (const q of cars) {
    const c = addCar(T, { road, dir, s, next, v: q.v ?? 10, vNow: q.vNow ?? 0, id: q.id });
    if (prev) c.s = prev.s - prev.half - 1.5 - c.half;
    out.push(c);
    prev = c;
  }
  return out;
}

// a car going south over our track at y 0: its least clearance of the track's centre while it stands (its box's nearer end,
// car.clear; Infinity: it never stood near it) and when it is 20 m past it (car.through); the queue's head `A` goes at `until`
function clearance(car, clock, until, A) {
  car.clear ??= Infinity;
  if (A && clock >= until) A.v = 10;
  if (!car.active) return;
  const p = car.path.at(car.s);
  if ((car.vNow ?? 1) < 0.3 && Math.abs(p.y) < 20) car.clear = Math.min(car.clear, r1(Math.abs(p.y) - car.half));
  if (car.through === undefined && p.y < -20) car.through = r1(clock);
}

// when each car first stands on its goal road (off a junction's connector): { id: clock }
function arrivals(goal) {
  const at = {};
  return { at, each: (T, clock) => { for (const c of T.cars) if (at[c.id] === undefined && c.active && !c.conn && c.lane.k === goal.get(c.id)) at[c.id] = r1(clock); } };
}

export const SCENES = {
  // A junction with no signs and no priorities, two cars on each of its four approaches, each going straight on: all
  // eight get through, nobody overlaps (openOMSI: four_cars_at_a_junction_without_priorities_all_get_through). `reversed`:
  // the same cars with the traffic's list the other way round (the order test).
  junction({ reversed = false } = {}) {
    const T = build({ roads: cross() });
    const spec = [
      { road: 0, dir: 1, s: 30, next: 1, id: 1 }, { road: 0, dir: 1, s: 20, next: 1, id: 5 },
      { road: 1, dir: -1, s: 30, next: 0, id: 2 }, { road: 1, dir: -1, s: 21, next: 0, id: 6 },
      { road: 2, dir: 1, s: 31, next: 3, id: 3 }, { road: 2, dir: 1, s: 22, next: 3, id: 7 },
      { road: 3, dir: -1, s: 30.5, next: 2, id: 4 }, { road: 3, dir: -1, s: 19, next: 2, id: 8 },
    ];
    for (const c of spec) addCar(T, c);
    if (reversed) T.cars.reverse();
    const A = arrivals(new Map(spec.map((c) => [c.id, c.next])));
    return { T, t: 40, each: A.each, report: () => ({ through: A.at }) };
  },

  // A queue standing beyond a junction: a car coming to it stays before the junction while the exit lacks its length
  // (it never stops inside it), a car crossing the junction goes by meanwhile, and all go once the queue moves at 20 s
  // (openOMSI: a_car_does_not_drive_into_a_junction_it_cannot_leave)
  queueBeyond() {
    const T = build({ roads: cross() });
    const q = queue(T, 1, 1, 17, [{ id: 10, v: 0 }, { id: 11 }, { id: 12 }]);
    const car = addCar(T, { road: 0, dir: 1, s: 15, next: 1, id: 1 });
    addCar(T, { road: 2, dir: 1, s: 15, next: 3, id: 2 });
    const A = arrivals(new Map([[1, 1], [2, 3]]));
    let entered = null;
    return { T, t: 45, each: (T, clock) => {
      A.each(T, clock);
      if (car.conn && entered === null) entered = r1(clock);
      if (clock >= 20) q[0].v = 10;
    }, report: () => ({ through: A.at, entered }) };
  },

  // A side road's car turning left into a two-way main road whose both lanes carry a car every 2 s at 10 m/s: it gets in,
  // nobody overlaps (openOMSI: a_side_road_car_gets_into_a_main_road_that_never_leaves_a_gap)
  sideRoad() {
    const T = build({ roads: [{ p: [[-120, 0], [0, 0]] }, { p: [[0, 0], [120, 0]] }, { p: [[0, -60], [0, 0]] }] });
    const car = addCar(T, { road: 2, dir: 1, s: 35, next: 0, id: 1 });
    let id = 100, last = -Infinity, at = null;
    const feed = (road, dir, next) => {
      const lane = laneOf(T, road, dir);
      if (!T.cars.some((c) => c.active && c.path === lane.path && c.s < 14)) addCar(T, { road, dir, s: 2, vNow: 10, next, id: id++ });
    };
    return { T, t: 60, each: (T, clock) => {
      if (clock - last >= 2) { last = clock; feed(0, 1, 1); feed(1, -1, 0); }
      if (at === null && car.active && !car.conn && car.lane.k === 0) at = r1(clock);
    }, report: () => ({ in: at, fed: id - 100 }) };
  },

  // A walker crossing the road, already in the car's lane (at 1 m/s) as the car comes: the car stops short of it and
  // goes once it is across (openOMSI: somebody_on_the_crossing_holds_the_car). (One still on the kerb, or between the
  // lanes, waits for a car coming: B9.)
  walkerInLane() {
    const T = build({ roads: [{ p: [[-80, 0], [80, 0]] }], walks: [seg([0, 12], [0, -12])] });
    const car = addCar(T, { road: 0, dir: 1, s: 55, vNow: 10, id: 1 });
    addWalker(T, { walk: 0, s: 12.8, dir: 1, v: 1.0 });
    let stood = null, past = null;
    return { T, t: 30, each: (T, clock) => {
      if (stood === null && (car.vNow ?? 10) < 0.3) stood = { clock: r1(clock), seen: car.seen?.what ?? null, gap: car.seen ? r1(car.seen.gap) : null };
      if (past === null && car.path.at(car.s).x > 5) past = r1(clock);
    }, report: () => ({ stood, past }) };
  },

  // Our tram behind two cars on its rails, a one-way street along the track with a junction ahead: the first waits there,
  // its exit full (a queue standing on the rails beyond until 25 s), the second behind it; a car crosses the junction
  // and the track meanwhile; the tram stops behind them, and all go on (no collision, the tram past the junction)
  carOnTrackBehindWaiting() {
    const T = build({ roads: [{ p: [[-150, 0], [0, 0]], o: 1 }, { p: [[0, 0], [150, 0]], o: 1 }, { p: [[0, 60], [0, 0]] }, { p: [[0, 0], [0, -60]] }],
      track: [[-150, 0], [150, 0]], tram: { s: 0, v: 8 } });
    const exit = queue(T, 1, 1, 15, [{ id: 10, v: 0 }, { id: 11 }]);
    addCar(T, { road: 2, dir: 1, s: 40, vNow: 8, next: 3, id: 1 });
    queue(T, 0, 1, 125, [{ id: 2, vNow: 6 }, { id: 3, vNow: 6 }], 1);
    let stood = null, past = null;
    return { T, t: 70, tram: 8, each: (T, clock) => {
      const tr = T.game.tram;
      if (clock >= 25) exit[0].v = 10;
      if (stood === null && tr.v < 0.1) stood = { clock: r1(clock), s: r1(tr.s) };
      if (past === null && tr.s - tr.length > 150) past = r1(clock);
    }, report: () => ({ stood, past }) };
  },

  // A car on a street along the track turning left across it as our tram comes at 10 m/s: it waits before the track
  // until the tram has passed, and the tram never has to brake
  turnAcrossTrack() {
    const T = build({ roads: [{ p: [[200, 8], [60, 8]], o: 1 }, { p: [[60, 8], [60, -60]], o: 1 }],
      track: [[-100, 0], [300, 0]], tram: { s: 60, v: 10 } });
    const car = addCar(T, { road: 0, dir: 1, s: 50, vNow: 8, next: 1, id: 1 });
    let yielded = false, vMin = 10, crossedAt = null, tailPast = null;
    return { T, t: 25, tram: 10, each: (T, clock) => {
      const tr = T.game.tram;
      if (car.yielding) yielded = true;
      vMin = Math.min(vMin, tr.v);
      const p = car.active && car.path.at(car.s);
      if (crossedAt === null && p && car.lane.k === 1 && p.y + car.half < -1.5) crossedAt = r1(clock); // (its rear off the far rail)
      if (tailPast === null && tr.s - tr.length > 160 + 2.5) tailPast = r1(clock); // (route s 160: x 60)
    }, report: () => ({ yielded, tramVMin: r1(vMin), crossedAt, tailPast }) };
  },

  // A lane with our trams on the rails (y 0) for 20 m, out beside them at y -3 for 40 m, and onto the rails again at x 80; a
  // car on the part beside them at 6 m/s, our tram 54 m behind it at 10 m/s. The car waits before it turns back onto the
  // rails, and goes after the tram (#602, line 17 s 20705, lane 1477 and the turn to 1651: taken as one place, held where
  // it first turned in, a car past that turned back onto the rails 10 m ahead of our tram). Reports when it is back on the
  // rails, and when the tram's tail is past x 85.
  backOnRails() {
    const T = build({ roads: [{ p: [[0, 0], [20, 0], [30, -3], [70, -3], [80, 0], [250, 0]], o: 1 }], track: [[-100, 0], [300, 0]], tram: { s: 90, v: 10 } });
    const car = addCar(T, { road: 0, dir: 1, s: 0, vNow: 6, v: 6, id: 1 });
    car.s = 46; // (x 44, beside the rails)
    let vMin = 10, merged = null, tailPast = null;
    return { T, t: 30, tram: 10, each: (T, clock) => {
      const tr = T.game.tram, p = car.active && car.path.at(car.s);
      vMin = Math.min(vMin, tr.v);
      if (merged === null && p && p.x > 80 && Math.abs(p.y) < 1) merged = r1(clock);
      if (tailPast === null && tr.s - tr.length > 185) tailPast = r1(clock); // (route s 185: x 85)
    }, report: () => ({ merged, tailPast, tramVMin: r1(vMin) }) };
  },

  // Two cars inside each other on one lane, the one ahead 0.95 m on (two let into the lane at once): the one ahead goes on
  // and the other after it (#602, line 17 s 18762, seed 13: each had the other in its way, and our tram stood behind the two
  // for good). Reports how far each went in 10 s.
  overlapOnLane() {
    const T = build({ roads: [{ p: [[0, 0], [300, 0]], o: 1 }] });
    const B = addCar(T, { road: 0, dir: 1, s: 10, v: 10, vNow: 0, id: 2 });
    const A = addCar(T, { road: 0, dir: 1, s: 10.95, v: 10, vNow: 0, id: 1 });
    return { T, t: 10, report: () => ({ a: r1(A.s - 10.95), b: r1(B.s - 10) }) };
  },

  // A one-way street south over our track at x 0, its surface 8.7 m up until 6 m before the track's centre and at the
  // track's height from there (the ground under a viaduct taking the deck's height); a car on it 30 m off at 10 m/s, our
  // tram 30 m off at 10 m/s. The car's way meets the track at grade: it waits for the tram there (#602, line 9 s 11848,
  // seed 1: the car read as on another level until it was at the track, and drove into our tram's side at 11 m/s).
  levelAtPlace() {
    const T = build({ roads: [{ p: [[0, 40], [0, -40]], o: 1 }], track: [[-150, 0], [150, 0]], tram: { s: 120, v: 10 },
      surface: (x, y) => (y > 6 ? 8.7 : 0) });
    const car = addCar(T, { road: 0, dir: 1, s: 0, vNow: 10, v: 10, id: 1 });
    car.s = car.path.at(0).y - 30; // (its middle at y 30)
    let yielded = false, crossedAt = null, tailPast = null;
    return { T, t: 20, tram: 10, each: (T, clock) => {
      const tr = T.game.tram;
      if (car.yielding) yielded = true;
      const p = car.active && car.path.at(car.s);
      if (crossedAt === null && p && p.y + car.half < -1.5) crossedAt = r1(clock); // (its rear off the far rail)
      if (tailPast === null && tr.s - tr.length > 150 + 2.5) tailPast = r1(clock); // (route s 150: x 0)
    }, report: () => ({ yielded, crossedAt, tailPast }) };
  },

  // A one-way street south over our track (along x at y 0) into a junction 14 m past it, a queue standing 20 m on beyond it
  // until `until` s, and two cars coming, the first moving: the second waits before the track, not behind the first on it
  // where the queue would stop them (#602). Reports car 1's least clearance of the track's centre while it stands: its box's
  // nearest end to y 0 (the band is 2.6 m), and when every car is past the junction.
  queuePastTrack({ until = 20 } = {}) {
    const T = build({ roads: [{ p: [[0, 60], [0, -14]], o: 1 }, { p: [[0, -14], [0, -80]], o: 1 }], track: [[-150, 0], [150, 0]] });
    const A = addCar(T, { road: 1, dir: 1, s: 9, v: 0, vNow: 0, id: 10 });
    addCar(T, { road: 0, dir: 1, s: 37, vNow: 6, v: 6, next: 1, id: 2 });
    const car = addCar(T, { road: 0, dir: 1, s: 24, vNow: 6, v: 6, next: 1, id: 1 });
    return { T, t: 45, each: (T, clock) => clearance(car, clock, until, A), report: () => ({ clear: car.clear, through: car.through }) };
  },

  // The same street, and a one-way street east over it 8 m past the track with no junction there (as short lanes inside a
  // junction in the data): a car on it from car 1's right gets to where their ways cross with car 1. Car 1 waits before
  // the track, not on it for that car (line 23 s 329, seed 31, the maintainer's picture, #602). Reports also car 1's clearance of
  // the track's centre as car 3 crosses its way (x 0).
  crossPastTrack() {
    const T = build({ roads: [{ p: [[0, 60], [0, -60]], o: 1 }, { p: [[-60, -8], [60, -8]], o: 1 }], track: [[-150, 0], [150, 0]] });
    const x = addCar(T, { road: 1, dir: 1, s: 15, vNow: 8, v: 8, id: 3 });
    const car = addCar(T, { road: 0, dir: 1, s: 30, vNow: 6, v: 6, id: 1 });
    addCar(T, { road: 0, dir: 1, s: 16, vNow: 6, v: 6, id: 4 }); // (one behind it)
    let atCross = null;
    return { T, t: 30, each: (T, clock) => {
      clearance(car, clock, Infinity, null);
      if (atCross === null && x.path.at(x.s).x > 0) atCross = r1(Math.abs(car.path.at(car.s).y) - car.half);
    }, report: () => ({ clear: car.clear, through: car.through, atCross }) };
  },

  // Two cars standing before our track (along x at y 0), each on the other's way past it (#1075, line 17 at (3006, 4461),
  // seeds 3 and 4 on #683's branch: a connector into a junction's short lanes that loop back by the lane the other enters).
  // Car 1 on a one-way street north at x 0, its front 2 m before the band; car 2 on a one-way street west at y 6 that turns
  // south over the track at x -4 and back east at y -5, under car 1. Each stood on the stretch past the track the other
  // must have free (Traffic._crossedBy), so each held the other off it, and no circle let one go: they stood for good. Car 3
  // stands behind car 1.
  // Reports when each is past (car 1 north of y 20; car 2 east of x 4 at y -5, or gone).
  crossedEachOther() {
    const T = build({ roads: [{ p: [[0, -40], [0, 40]], o: 1 }, { p: [[12, 6], [-4, 6], [-4, -5], [12, -5]], o: 1 }], track: [[-100, 0], [100, 0]] });
    const A = addCar(T, { road: 0, dir: 1, s: 0, v: 10, vNow: 0, id: 1 });
    A.s = -4.6 - A.half - A.path.at(0).y; // (its front at y -4.6, 2 m before the band)
    const B = addCar(T, { road: 1, dir: 1, s: 5.5, v: 10, vNow: 0, id: 2 }); // (its middle at x 1.5, y 6: on car 1's way)
    const C = addCar(T, { road: 0, dir: 1, s: 0, v: 10, vNow: 0, id: 3 }); // (one behind car 1)
    C.s = A.s - A.half - 1.5 - C.half;
    let a = null, b = null;
    return { T, t: 30, each: (T, clock) => {
      const pa = A.active && A.path.at(A.s), pb = B.active && B.path.at(B.s);
      if (a === null && (!pa || pa.y > 20)) a = r1(clock);
      if (b === null && (!pb || (pb.y < -4 && pb.x > 4))) b = r1(clock);
    }, report: () => ({ a, b, held: [A.kcFor?.id ?? null, B.kcFor?.id ?? null] }) };
  },

  // Our tram held by a circle of five cars it is not of (#733: line 37 seed 4 at Spojovací on #1080's branch, our tram stood
  // at its first stop for good). Our track runs west along y 0. A one-way street north at x 0 turns west at y 8 and south
  // over the track at x -12: car 1 with its front 2 m before the band there, held off the track by car 5 on its way past
  // it; cars 2, 3 and 4 queued behind it, car 4 standing on the track at x 0. Car 5 on a one-way street east at y -6 that
  // turns north-east over the track through (0, 0), held off it by car 4. Each car halts 8 m short of the one it waits
  // for, so none of them can clear the tracks: the circle stands for good. Our tram stands behind car 4, its front at x 7
  // (one coming up changed the circle: car 5 gave way to it).
  // Reports when cars 1 and 5 are past (car 1 south of y -15; car 5 north of y 15, or gone).
  crossedCircle() {
    const T = build({ roads: [{ p: [[0, -40], [0, 8], [-12, 8], [-12, -40]], o: 1 }, { p: [[-24, -6], [-6, -6], [6, 6], [6, 40]], o: 1 }],
      track: [[100, 0], [-100, 0]], tram: { s: 93, v: 0 } });
    // (the first s along a car's path where `f` holds of the point: the corners are rounded, so placed by where, not by s)
    const sAt = (c, f) => { for (let s = 0; s < c.path.length; s += 0.05) if (f(c.path.at(s))) return s; return null; };
    const A = addCar(T, { road: 0, dir: 1, s: 0, v: 10, vNow: 0, id: 1 });
    A.s = sAt(A, (p) => p.x < -11.9 && p.y < 4.6 + A.half); // (its front at y 4.6 on the leg south, 2 m before the band)
    const q = [A];
    for (const id of [2, 3, 4]) { // (each 1.5 m behind the one before)
      const c = addCar(T, { road: 0, dir: 1, s: 0, v: 10, vNow: 0, id }), prev = q[q.length - 1];
      c.s = prev.s - prev.half - 1.5 - c.half;
      q.push(c);
    }
    // (car 4's tail on the band at x 0, y 1: the queue's gaps opened behind car 3 so)
    const prev = q[3];
    prev.s = Math.min(prev.s, sAt(prev, (p) => p.y > 1 + prev.half));
    const E = addCar(T, { road: 1, dir: 1, s: 0, v: 10, vNow: 0, id: 5 });
    E.s = sAt(E, (p) => p.x > -12); // (its middle at x -12, y -6: on car 1's way)
    let a = null, e = null;
    return { T, t: 60, each: (T, clock) => {
      const pa = A.active && A.path.at(A.s), pe = E.active && E.path.at(E.s);
      if (a === null && (!pa || pa.y < -15)) a = r1(clock);
      if (e === null && (!pe || pe.y > 15)) e = r1(clock);
    }, report: () => ({ a, e, held: [A.kcFor?.id ?? null, E.kcFor?.id ?? null] }) };
  },

  // A one-way street south over the opposite track (y 3.4) and ours (y 0), a short lane over both, its exit full by a
  // standing queue; the car on that lane, its front on the opposite track's band. The queue moves off at 0.2 s as our tram
  // comes at 12 m/s, 85 m off: the car, past the group's first band, waits for it there and crosses after its tail (#602,
  // line 17 s 9950, seed 14 on #833: such a car pulled out across ours and was hit).
  heldOnOpposite() {
    const T = build({ roads: [{ p: [[0, 40], [0, 9]], o: 1 }, { p: [[0, 9], [0, -6]], o: 1 }, { p: [[0, -6], [0, -70]], o: 1 }],
      track: [[-200, 0], [200, 0]], back: [[200, 3.4], [-200, 3.4]], tram: { s: 115, v: 12 } });
    const q = [addCar(T, { road: 2, dir: 1, s: 6.5, v: 0, vNow: 0, id: 10 })];
    q.push(addCar(T, { road: 2, dir: 1, s: 0, v: 10, vNow: 0, id: 11 }));
    q[1].s = q[0].s - q[0].half - 1.5 - q[1].half;
    const car = addCar(T, { road: 1, dir: 1, s: 0.3, v: 10, vNow: 0, next: 2, id: 1 });
    let crossedAt = null, tailPast = null;
    return { T, t: 20, tram: 12, each: (T, clock) => {
      if (clock >= 0.2) q[0].v = 10;
      const p = car.active && car.path.at(car.s), tr = T.game.tram;
      if (crossedAt === null && p && p.y + car.half < -1.5) crossedAt = r1(clock); // (its rear off our far rail)
      if (tailPast === null && tr.s - tr.length > 200 + 2.5) tailPast = r1(clock); // (route s 200: x 0)
    }, report: () => ({ crossedAt, tailPast }) };
  },

  // #1191: a one-way street east beside our track (y 0), its lane's middle 2.1 m right of the track's centre and `w` cm
  // wide, red at its end (x 95); a car on it from x -60 at 8 m/s comes to stand at the light. Our tram comes east at 10 m/s
  // from x -200. The car moves across its strip as it goes, its side clear of a passing body where the strip has room;
  // `fixOff`: it keeps its strip's middle (as before #1191), 0.1 m inside the body's reach, and the tram stands behind it.
  // Reports when the tram's front was past x 110, its least speed from x 60 to 110, and where the car stands.
  besideTrack({ fixOff = false, w = 300 } = {}) {
    const T = build({ roads: [{ p: [[-100, -2.1], [100, -2.1]], o: 1, w }, { p: [[100, -2.1], [200, -2.1]], o: 1, w }],
      track: [[-300, 0], [300, 0]], tram: { s: 100, v: 10 } });
    if (fixOff) T.switchedOff = new Set(['across']);
    laneOf(T, 0).light = { J: { aspect: () => 'red' }, group: 'red', back: 0, head: -1 };
    const car = addCar(T, { road: 0, dir: 1, s: 40, vNow: 8, id: 1 });
    let passed = null, vMin = Infinity;
    return { T, t: 40, tram: 10, each: (T, clock) => {
      const tr = T.game.tram, x = tr.s - 300;
      if (x > 60 && x < 110) vMin = Math.min(vMin, tr.v);
      if (passed === null && x > 110) passed = r1(clock);
    }, report: () => { const p = T.carPoint(car); return { passed, vMin: r1(vMin), d: r1(car.d ?? 0), at: [r1(p.x), Math.round(p.y * 100) / 100] }; } };
  },

  // #1191: a one-way street east of two lanes, a car standing broken down in the left one at x 0 (it wants to stand: why
  // 'speed'); a car behind it from x -100 at 10 m/s. It changes to the right lane and passes, back in its own lane's
  // place across; `fixOff`: lane changes switched off, it stands behind. Reports when it was past x 20, the lane changes,
  // and its lane at the end.
  passStopped({ fixOff = false } = {}) {
    const T = build({ roads: [{ p: [[-200, 0], [200, 0]], o: 1, lanes: 2, w: 320 }], format: 'city' });
    if (fixOff) T.switchedOff = new Set(['change']);
    addCar(T, { road: 0, s: 195, v: 0, vNow: 0, id: 2 });
    const car = addCar(T, { road: 0, s: 95, v: 10, vNow: 10, id: 1 });
    let past = null;
    return { T, t: 40, each: (T, clock) => { if (past === null && car.active && T.carPoint(car).x > 20) past = r1(clock); },
      report: () => ({ past, changes: T.laneChanges || 0, sel: car.lane?.sel ?? null }) };
  },

  // #1191: a one-way street east of two lanes, a car at 4 m/s in the left one 40 m ahead of a car at 12 m/s; `busy`: a car
  // in the right lane beside the fast one at its speed. The fast one changes to the right lane and goes by; with the lane
  // beside it taken it follows the slow one until that car is by, then changes. Reports when the fast car was past the slow
  // one, and the changes.
  changeFaster({ busy = false } = {}) {
    const T = build({ roads: [{ p: [[-300, 0], [300, 0]], o: 1, lanes: 2, w: 320 }], format: 'city' });
    const slow = addCar(T, { road: 0, s: 145, v: 4, vNow: 4, id: 2 });
    const car = addCar(T, { road: 0, s: 105, v: 12, vNow: 12, id: 1 });
    if (busy) addCar(T, { road: 0, sel: 1, s: 103, v: 12, vNow: 12, id: 3 });
    let past = null;
    return { T, t: 25, each: (T, clock) => { if (past === null && car.active && slow.active && T.carPoint(car).x > T.carPoint(slow).x + 6) past = r1(clock); },
      report: () => ({ past, changes: T.laneChanges || 0 }) };
  },

  // #1191 (maintainer, #1260): a stop with no platform at x 100-130 on our track (y 0, east), a one-way lane through it
  // beside the tram, 3.2 m to its right (the tiles' stop lanes: [stop, lane, cm from, cm to, cm right of the track]). Our
  // tram comes at 6 m/s from x 30, stops with its front at x 130, stands 15 s and moves off; a car on the lane comes at
  // 10 m/s from x -60. It stops short of the stop's area behind the tram and enters once the tram moves again; `fixOff`:
  // the rule switched off, it passes beside the standing tram. `ai`: an AI tram ahead of ours instead, driven by the
  // traffic (its stop point the same, its dwell its own), ours standing far behind.
  // Reports when the car's front passed the area's end, when the tram moved off, and the car's front's farthest x while
  // the tram stood.
  stopBeside({ fixOff = false, ai = false } = {}) {
    const T = build({ roads: [{ p: [[-300, -3.2], [300, -3.2]], o: 1 }], track: [[-300, 0], [300, 0]], tram: { s: ai ? 0 : 330, v: ai ? 0 : 6 } });
    if (fixOff) T.switchedOff = new Set(['stopHold']);
    const lane = T.laneList.find((l) => l.ln === 0), at = (x) => T._mOf(lane, x - lane.path.at(0).x);
    const H = new RoadHeights({ step: 10, roads: T.city.roads });
    H.setStops('scene', [[1, 0, Math.round(at(100) * 100), Math.round(at(130) * 100), 320]], 'scene');
    T.ground = { ...T.ground, roadHeights: H };
    const g = T.game, st = { target: 430, i: 0, arrived: false, departClock: null };
    g.stops = [st]; g.nextStop = 0;
    let tr = g.tram;
    if (ai) { g.limits = { at: () => 30, restriction: () => 99 }; tr = { ...T._newTram('x'), cars: 1, length: 15.1, alpha: 1, s: 330, v: 6, endS: null }; T.ahead.push(tr); }
    const car = addCar(T, { road: 0, s: 240, v: 10, vNow: 10, id: 1 });
    let last = 0, standAt = null, moved = null, passed = null, farthest = -Infinity;
    return { T, t: 60, each: (T, clock) => {
      const dt = clock - last; last = clock;
      if (ai) {
        if (standAt === null && tr.v < 0.05 && tr.s > 400) standAt = clock;
        if (standAt !== null && moved === null && tr.v > 0.3) moved = r1(clock);
      } else if (moved === null) {
        tr.v = Math.min(6, Math.sqrt(2 * Math.max(0, 430 - tr.s)));
        if (tr.v < 0.05 && standAt === null) { standAt = clock; st.arrived = true; }
        if (standAt !== null && clock > standAt + 15) moved = st.departClock = r1(clock);
        tr.s += tr.v * dt;
      } else { tr.v = Math.min(8, tr.v + dt); tr.s += tr.v * dt; }
      const p = car.active && T.carPoint(car), front = p ? p.x + car.half : null;
      if (front !== null && passed === null && front > 131) passed = r1(clock);
      if (front !== null && moved === null && standAt !== null) farthest = Math.max(farthest, r1(front));
    }, report: () => ({ passed, moved, farthest, stood: standAt === null ? null : r1(standAt) }) };
  },

  // #1191 (line 22 s 8396, seed 5, Karmelitská): a one-way street north over our track (y 0) turning west onto a lane on
  // the opposite rails (y 3.4); an oncoming tram (two cars, 30 m) stands on them at a no-passing section's entry granted
  // to us, its rear at x -12. A car on the street comes at 8 m/s; our tram stands 50 m off and starts at 6 s; the section
  // is theirs once its tail is past x 20. The car waits clear of our band until the tram has gone; `fixOff`: the rule
  // switched off, it turns in behind the tram and stands with its tail in our band, our tram behind it. Reports when our
  // tail was past, and the car's least clearance of our track's centre while it stood (its box).
  tramAcrossWay({ fixOff = false } = {}) {
    const T = build({ roads: [{ p: [[0, -60], [0, 3.4]], o: 1 }, { p: [[0, 3.4], [-300, 3.4]], o: 1 }],
      track: [[-300, 0], [300, 0]], back: [[300, 3.4], [-300, 3.4]], tram: { s: 250, v: 0 } });
    if (fixOff) T.switchedOff = new Set(['tramRoom']);
    T.backLimits = { at: () => 30, restriction: () => 99 };
    const G = { s0: 280, s1: 320, b0: 346.24, b1: 400, state: 'ours', entered: true, theirs: { requested: false, occupied: false }, sig: { s: 276, state: 'stop' } };
    T.game.gauntlets = [G];
    T.oncoming.push({ id: 32, line: 'x', cars: 2, alpha: 1, length: 30.24, s: 342.24, v: 0, dwell: 0, served: new Set(), endS: null });
    const car = addCar(T, { road: 0, s: 25, v: 10, vNow: 8, next: 1, id: 1 });
    let tailPast = null, clear = Infinity;
    return { T, t: 60, tram: 10, each: (T, clock) => {
      const tr = T.game.tram;
      if (clock < 6) { tr.s = 250; tr.v = 0; }
      if (tailPast === null && tr.s - tr.length > 320) { tailPast = r1(clock); G.state = 'theirs'; G.entered = false; }
      const p = car.active && T.carPoint(car);
      if (p && (car.vNow ?? 1) < 0.3) {
        const ys = [-1, 1].flatMap((a) => [-1, 1].map((b) => p.y + a * car.half * p.hy + b * car.halfW * p.hx));
        clear = Math.min(clear, Math.min(...ys) < 0 && Math.max(...ys) > 0 ? 0 : r1(Math.min(...ys.map(Math.abs))));
      }
    }, report: () => ({ tailPast, clear }) };
  },

  // A street our route takes out and back: east along y 0, round, west along y 3. A one-way street north over both at x 0,
  // a car on it standing with its middle on the outbound rails and its front 0.65 m into the return track's path, held by
  // a standing car 8 m ahead until `until` s; our tram comes on the return part at 10 m/s, 80 m off. It stops for the car
  // (#602, line 9 s 24330, seed 2 on 1e23f0b: the car was reported only on the outbound part, nearest its middle, and our
  // tram on the return part drove into it). Reports how far short of x 0 the tram's front stood, and when its tail was past.
  outAndBack({ until = 10 } = {}) {
    const round = Array.from({ length: 9 }, (_, i) => [200 + 1.5 * Math.sin(Math.PI * (i + 1) / 10), 1.5 - 1.5 * Math.cos(Math.PI * (i + 1) / 10)]);
    const T = build({ roads: [{ p: [[0, -40], [0, 9]], o: 1 }, { p: [[0, 9], [0, 60]], o: 1 }], track: [[-200, 0], [200, 0], ...round, [200, 3], [-200, 3]] });
    const sX = T.route.nearestOnHeading(0, 3, -1, 0).s;
    T.game.tram.s = sX - 80; T.game.tram.v = 10;
    const car = addCar(T, { road: 0, dir: 1, s: 0, v: 10, vNow: 0, next: 1, id: 1 });
    car.s = 2.4 - car.half - car.path.at(0).y; // (its front at y 2.4: the return track's body from y 1.75)
    const B = addCar(T, { road: 1, dir: 1, s: 0, v: 0, vNow: 0, id: 10 });
    B.s = 2.4 + 7.6 + B.half - B.path.at(0).y; // (its rear 7.6 m past the car's front: following() stands 8 m short)
    let short = null, tailPast = null;
    return { T, t: 30, tram: 10, each: (T, clock) => {
      if (clock >= until) B.v = 10;
      const tr = T.game.tram;
      if (short === null && clock > 1 && tr.v < 0.05) short = r1(sX - tr.s);
      if (tailPast === null && tr.s - tr.length > sX + 2.5) tailPast = r1(clock);
    }, report: () => ({ short, tailPast }) };
  },

  // #496 (line 23 s 3349, seed 1): walk A's end links 1 m back to a link crossing a car lane to walk B, 1 m before B's
  // end; B's end links through a second link to A, 1 m before A's end. At each end the least bad way on leads round that
  // 8 m ring, and walkers on it held a car for good. The walkers now turn back off a walk they entered less than 15 m ago
  // (#608); `fixOff` clears their record of the walks they entered every step, as before #608.
  walkerRing({ fixOff = false } = {}) {
    const a0 = [-20, 0], aE = [0, 0], p1 = [-1, 0], b0 = [-20, -3], bE = [1.5, -3], q1 = [0.5, -3], l2e = [0.75, 0];
    const lenA = len(a0, aE), lenB = len(b0, bE);
    const walks = [
      seg(a0, aE, [[], [[2, 0]]]), // A, its end -> L1
      seg(b0, bE, [[], [[3, 0]]]), // B, its end -> L2
      seg(p1, q1, [[[0, lenA - 1]], [[1, lenB - 1]]], true), // L1: from A 1 m before its end to B 1 m before its end
      seg(bE, l2e, [[[1, lenB]], [[0, lenA - 1]]], true), // L2: from B's end back to A 1 m before its end
    ];
    const T = build({ roads: [{ p: [[-60, 0], [60, 0]] }], walks });
    for (const [walk, s, dir] of [[2, 0.5, 1], [2, 2.2, 1], [3, 0.6, 1], [3, 2.0, 1], [0, lenA - 0.6, 1], [1, lenB - 0.5, 1]]) addWalker(T, { walk, s, dir, v: 1.3 });
    const car = addCar(T, { road: 0, dir: 1, s: 30, vNow: 8, id: 1 });
    let past = null;
    return { T, t: 60, each: (T, clock) => {
      if (fixOff) for (const w of T.slots) if (w) w.trail = null;
      if (past === null && car.path.at(car.s).x > 3) past = r1(clock);
    }, report: () => ({ past }) };
  },

  // #393 (line 22 s 7656, seed 4): four short pieces of footway, each under the metre a walker counts as an end, make a
  // square in a car lane; at each end the only way on but back is the next piece, so a walker steps round it on the spot.
  // Now one turning back twice within 3 m, or held within 2 m of one place for 10 s, leaves (#393, #366); `fixOff` clears
  // what those rules count every step.
  walkerSpot({ fixOff = false } = {}) {
    const c = [[-0.35, -1.4], [0.35, -1.4], [0.35, -2.1], [-0.35, -2.1]];
    const L = 0.7;
    const walks = c.map((a, i) => seg(a, c[(i + 1) % 4], [[[(i + 3) % 4, L]], [[(i + 1) % 4, 0]]]));
    const T = build({ roads: [{ p: [[-60, 0], [60, 0]] }], walks });
    for (let i = 0; i < 4; i++) addWalker(T, { walk: i, s: 0.2, dir: 1, v: 1.3 });
    const car = addCar(T, { road: 0, dir: 1, s: 30, vNow: 8, id: 1 });
    let past = null;
    return { T, t: 40, each: (T, clock) => {
      if (fixOff) for (const w of T.slots) if (w) { w.trail = null; w.still = null; w.turnedAt = undefined; }
      if (past === null && car.path.at(car.s).x > 3) past = r1(clock);
    }, report: () => ({ past }) };
  },
};

// run scene `name` (with its args; args.t: for so many seconds instead of the scene's own): run()'s result and the
// scene's own report
export function play(name, args = {}) {
  const sc = SCENES[name](args);
  const r = run(sc.T, { t: args.t ?? sc.t, tram: sc.tram ?? null, each: sc.each });
  return { ...r, ...sc.report() };
}
