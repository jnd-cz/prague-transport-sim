// SPDX-License-Identifier: AGPL-3.0-or-later
// Ambient life: cars on the road network (a lane graph: one smooth lane per road and direction,
// connector curves through the junctions), pedestrians on footways and sidewalks, and other trams
// (ahead of us on our track, and oncoming on the opposite track). Everything fades in and out
// instead of popping.
// Only the rules and their state live here (#228): plain objects, no meshes. src/trafficView.js draws them: a car's
// pose (c.pose), an AI tram's set (t.line, t.cars, t.dealt, t.alpha, its lamps' and doors' state), the walkers'
// places (slot.x, y, z, hx, hy), the lights' aspects. Nothing here reads what is drawn.
import { trackView } from './trackView.js';
import { T3, COUPLING_GAP, CAR_PITCH } from './tram.js';
import { placeBody } from './articulated.js';
import { hyp } from './hypot.js';
import { junctionTurns } from './indicators.js';
import { t as tx } from './i18n.js'; // (t is the trams' loop variable here)
import { aiLineCurrent } from './electric.js';
import { TrackPlace } from './trackPlace.js';
import { carTypeOf } from './carTypes.js';
import { circles, anyCircle, chainHead, kindOf, whyOf, speedOf, fromRight, STAND_V } from './waits.js';
import { smoothPolyline } from './route.js';
import { LaneTurns, ACROSS_TAPER, BRAKE as CAR_BRAKE } from './laneChange.js';

// a chain of agents standing behind one head this long (s) is listed with its head (this.longChains, #560; openOMSI's
// stats name every car standing over a minute with its chain's head)
const LONG_CHAIN = 60;
// a circle of waits through a tram, standing the same this long (s), loses the car the tram waits for (#154, #168: a car
// cannot back off in this model)
const TRAM_CIRCLE = 30;
// s between two sightings of such a circle that count as one standing: its cars held by two at once, each step names one
// of the two, and the circle's list changed with it (#1160)
const CIRCLE_GAP = 1;
// the last net (#560): a car that has stood GIVE_UP s with no red light holding it, more than GIVE_UP_FAR m from the
// focus, is taken off, counted (openOMSI `ai_traffic/tick.rs` GIVE_UP_STOOD, Omsi.exe's value, commit b2dc640b; out of
// sight here: past the 50 m within which no car is put in)
const GIVE_UP = 200, GIVE_UP_FAR = 100;
const OTHER_LINES = ['9', '15', '23', '2', '18', '13', '7', '4'];
const FADE = 1.2;
// m round the route within which the line game reads the city's lanes (#1190): the 420 m the cars live in round our
// tram's front, and room for their next lanes
const CITY_REACH = 600;
// How many (the maintainer, PR #1187; docs/decisions/2026-12-10-city-traffic.md §1): the menu's "Traffic" in three
// levels, cars a lane-km within REACH of the focus and walkers a km of footway there, each up to its cap. The level
// changes how many are put in, never a rule; the seeded checks run at Low, its walkers as many as the line game's 90
// (maintainer, 2026-12-15, #1304; src/main.js startRun).
export const TRAFFIC_LEVELS = {
  low: { cars: 2, carCap: 30, walkers: 4, walkerCap: 90 },
  medium: { cars: 5, carCap: 100, walkers: 20, walkerCap: 500 },
  high: { cars: 10, carCap: 200, walkers: 30, walkerCap: 800 },
};
export const levelOf = (name) => TRAFFIC_LEVELS[name] || TRAFFIC_LEVELS.medium;
// m round the focus the cars and walkers live in and are counted by (the walkers' 260 m lifted to the cars', §1); s
// between two counts of the lane-km and footway km there (_density)
const REACH = 420, COUNT_EVERY = 2;
// car slots past the cap: the cars fading out, which hold theirs a moment (alpha-6: 22 driving of 30 slots)
const FADING = 8;
// the walkers' slots a scene or a bench makes with no level (tools/bench/scenes.js): alpha-6's limit
export const MAX_WALKERS = 90;
const TRACK_CLEAR = 2.8; // pedestrians and cars keep this far from a track centre line
// City traffic (#705). Only searches for potential interactions have a slower
// clock. A candidate still reacts on the very next physics tick.
const CAR_SCAN = 1 / 15, CAR_PAD = 2; // s, m per moving centre
const WALK_SCAN = 1 / 10, WALK_PAD = 0.2; // s, m around the point ahead
const LANE_RADIUS = 1.6, OBSTACLE_BOX = 50; // m
const STEP_OUT = 1.2; // s: a walker walking towards a car's way is in it that long before it is there (_obstacleAhead)
const CAR_WAY = 1.7; // m from a car's line, its points 2 m apart: within 1.4 m a walker is in its way (_obstacleAhead)
// a walker at a crossing over the tracks waits for a tram whose front reaches it within TRAM_LOOK s, or stands within
// TRAM_FRONT m before it, or over it (#683)
const TRAM_LOOK = 8, TRAM_FRONT = 5;
const NEAR_TRAM = { d: 0, s: 0 }; // (_tramWait's nearest point, reused)
// m round a car a walker keeps out of (_carAt, #683)
const CAR_GAP = 0.3;
// s a car is held by walkers crossing in front of it before those at the kerb let it go (_carLetGo, #683)
const KERB_TURN = 5;
// m/s: a car driving on at this speed is no longer held by walkers (_noteWaits, #683)
const KERB_GO = 3;
// a metro entrance stands for this many doors where walkers come out and go in (#683)
const METRO_DOORS = 8;
// a walker that turns back twice within TURN_ROOM m of walking, or keeps within STILL_R m of a place for STILL_T s
// while not waiting at a kerb, has nowhere to go and leaves (_turnBack, _leave; #366, #269, #393)
const TURN_ROOM = 3, STILL_R = 2, STILL_T = 10;
// m of walking a walker that turned back from a car keeps it in mind (_updateWalkers, #1160)
const TURN_KEPT = 15;

// (the points a step reads once and lets go: Path.at's out)
const PA = { x: 0, y: 0, hx: 0, hy: 0 }, PB = { x: 0, y: 0, hx: 0, hy: 0 };
// (as those, #1481, for a lookup that calls others before it is done with its own: a car's point on a track, the nearest and
// the one by its heading, and a point of a walk or a lane)
const NEAR_A = { d: 0, s: 0 }, NEAR_B = { d: 0, s: 0 }, PW = { x: 0, y: 0, hx: 0, hy: 0 };
const PC = { x: 0, y: 0, hx: 0, hy: 0 }, PD = { x: 0, y: 0, hx: 0, hy: 0 }, STRETCH = []; // (_crossedBy's: its points, 5 numbers each)
// a walker's place (its point beside its walk, p the walk's point there): the walkers' step's own (_updateWalkers)
const walkPoint = () => ({ x: 0, y: 0, p: { x: 0, y: 0, hx: 0, hy: 0 } });
const WALK_AT = walkPoint(), WALK_AHEAD = walkPoint(), WALK_HERE = walkPoint(), RIGHT = [0, 0];

// what is left of a walker's place on the walk before, as it walks on (w.carry [x, y] m from its place on its walk where
// it came onto it, gone over CARRY times that many metres walked: 0.43 m/s aside at 1.3 m/s, under the lint's 0.6, #1192);
// 0 or that share
const CARRY = 3;
function carried(w) {
  if (!w.carry) return 0;
  const f = 1 - (w.walked - w.carryAt) / Math.max(1, CARRY * hyp(w.carry[0], w.carry[1]));
  if (f <= 0) { w.carry = null; return 0; }
  return f;
}

// a walker's place at s on its walk, into `out` (walkPoint): on a street's sidewalk the sidewalk's offset on its side
// (src/footways.js offAt), a sidewalk's right turning evenly through its line's vertices (its rightAt), and what is left
// of the place across it came with from the walk before (w.carry, carried)
function walkAt(w, s, out) {
  const walk = w.walk, p = walk.path.at(s, out.p), off = walk.offAt ? walk.offAt(s, w.side) : walk.off + w.side, f = carried(w);
  if (walk.rightAt) { const r = walk.rightAt(s, RIGHT); out.x = p.x + r[0] * off; out.y = p.y + r[1] * off; }
  else { out.x = p.x + p.hy * off; out.y = p.y - p.hx * off; }
  if (f) { out.x += w.carry[0] * f; out.y += w.carry[1] * f; }
  return out;
}

// A walker as it is set on its walk, wherever that is done: every field from the start and in one order (#1481). Made here and
// there with other fields first, the walkers were objects of a score of shapes, and each number read from one in the
// loops over them was a new object on the heap. Its place (x, y, hx, hy, z, zx, zy) comes at its first step, in that
// order: one with no x has not been stepped yet, for all who read it.
const newWalker = (walk, s, dir, v, side, alpha, goal, door = null) => ({ walk, s, dir, v, side, alpha, goal, walked: 0, door, to: null, person: null,
  prev: null, travel: null, trail: null, carry: null, carryAt: 0, still: null, leave: false, waitKerb: false, waitFor: null, why: null, pressed: null,
  turnedAt: undefined, turnedBy: null, turnedById: undefined, scanAt: -Infinity, scanX: 0, scanY: 0, clear: false, stood: 0, edgeX: null });

// A polyline with arc length lookups (for roads and footways).
export class Path {
  constructor(pts) {
    this.p = pts;
    this.s = [0];
    for (let i = 1; i < pts.length; i++) this.s.push(this.s[i - 1] + Math.hypot(pts[i][0] - pts[i - 1][0], pts[i][1] - pts[i - 1][1]));
    this.length = this.s[this.s.length - 1];
  }
  // the point s along it and its heading; into `out` when given (the steps' own calls: no garbage a call, #723), else a new
  // object
  at(s, out) {
    s = Math.max(0, Math.min(this.length, s));
    let lo = 0, hi = this.s.length - 1;
    while (hi - lo > 1) { const m = (lo + hi) >> 1; if (this.s[m] <= s) lo = m; else hi = m; }
    const a = this.p[lo], b = this.p[hi], seg = this.s[hi] - this.s[lo] || 1e-9, t = (s - this.s[lo]) / seg;
    const dx = b[0] - a[0], dy = b[1] - a[1], l = hyp(dx, dy) || 1;
    if (!out) return { x: a[0] + dx * t, y: a[1] + dy * t, hx: dx / l, hy: dy / l };
    out.x = a[0] + dx * t; out.y = a[1] + dy * t; out.hx = dx / l; out.hy = dy / l;
    return out;
  }
  // speed (m/s) a car can take at each point: 2.5 m/s2 sideways on the curve through its
  // neighbours, at least 2.5 m/s (computed once)
  curveSpeeds() {
    if (this.vmax) return this.vmax;
    const P = this.p, n = P.length;
    this.vmax = new Float32Array(n).fill(30);
    for (let i = 1; i < n - 1; i++) {
      const a = P[i - 1], b = P[i], c = P[i + 1];
      const ab = Math.hypot(b[0] - a[0], b[1] - a[1]), bc = Math.hypot(c[0] - b[0], c[1] - b[1]), ca = Math.hypot(a[0] - c[0], a[1] - c[1]);
      const cross = Math.abs((b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0]));
      if (cross < 1e-6) continue;
      const R = (ab * bc * ca) / (2 * cross); // circumradius
      this.vmax[i] = Math.max(2.5, Math.sqrt(2.5 * R));
    }
    return this.vmax;
  }
}

// A city lane's middle (data/city.lanes.json, tools/city_lanes.py lane_span, #1188): its edge's points `p` (m, a to b)
// between lo and hi m along the edge, each moved `off` cm to the right of a to b: one figure (the edge's points between
// its two ends), or one a station (n stations at (k + 0.5) / n of the edge's length, null where the lane is not there:
// the stations between its ends, the offset between them as the line between the two; a lane that begins along its edge
// begins half a station before its first). Each point is moved square to the segment it lies on (from it on: a point on
// a vertex, by the segment after it). [] where under 0.5 m is left. Its `at`: each point's m along the edge.
// On a street's line laid on its carriageway (`p.m`: laidLine) a place keeps its m along OSM's line and lies on the laid
// line there: the laid line's own points between the stations are the lane's too, and a lane with two stations or more
// goes on past its first and last as through its two nearest (city_lanes.lane_span).
function laneSpan(p, off, lo, hi) {
  const n = p.length, laid = p.m, cum = laid || [0];
  if (!laid) for (let i = 1; i < n; i++) cum.push(cum[i - 1] + Math.hypot(p[i][0] - p[i - 1][0], p[i][1] - p[i - 1][1]));
  const len = cum[n - 1];
  let at, o;
  lo = Math.max(lo, 0); hi = Math.min(hi, len);
  if (Array.isArray(off)) {
    const m = off.length, ss = [], oo = [];
    for (let k = 0; k < m; k++) if (off[k] !== null && off[k] !== undefined) { ss.push(((k + 0.5) * len) / m); oo.push(off[k] / 100); }
    if (!ss.length) return [];
    if (off[0] === null || off[0] === undefined) lo = Math.max(lo, ss[0] - len / m / 2);
    if (off[m - 1] === null || off[m - 1] === undefined) hi = Math.min(hi, ss[ss.length - 1] + len / m / 2);
    if (hi - lo < 0.5) return [];
    at = [lo, ...ss.filter((s) => s > lo + 0.01 && s < hi - 0.01), hi];
    if (laid) at = [...new Set([...at, ...cum.filter((s) => s > lo + 0.01 && s < hi - 0.01)])].sort((u, v) => u - v);
    const N = ss.length, run = laid && N > 1;
    o = at.map((s) => {
      if (run && s < ss[0]) return oo[0] + ((s - ss[0]) * (oo[1] - oo[0])) / (ss[1] - ss[0]);
      if (run && s > ss[N - 1]) return oo[N - 1] + ((s - ss[N - 1]) * (oo[N - 1] - oo[N - 2])) / (ss[N - 1] - ss[N - 2]);
      if (s <= ss[0]) return oo[0];
      if (s >= ss[N - 1]) return oo[N - 1];
      let i = 0;
      while (ss[i + 1] < s) i++;
      return oo[i] + ((oo[i + 1] - oo[i]) * (s - ss[i])) / (ss[i + 1] - ss[i]);
    });
  } else {
    if (hi - lo < 0.5) return [];
    at = [lo, ...cum.filter((s) => s > lo + 0.01 && s < hi - 0.01), hi];
    o = at.map(() => off / 100);
  }
  let k = 0;
  const out = at.map((s, i) => {
    // (the segment it lies on; a point within float's noise of a vertex is that vertex. Along it by the edge's m, which on
    // a laid line are OSM's; across it square to its own direction)
    while (k < n - 2 && cum[k + 1] <= s + 1e-9) k++;
    const dx = p[k + 1][0] - p[k][0], dy = p[k + 1][1] - p[k][1], seg = Math.hypot(dx, dy), safe = seg > 0 ? seg : 1;
    const dm = cum[k + 1] - cum[k], t = Math.abs(s - cum[k]) < 1e-9 ? 0 : (s - cum[k]) / (dm > 0 ? dm : 1);
    return [p[k][0] + dx * t + (dy / safe) * o[i], p[k][1] + dy * t - (dx / safe) * o[i]];
  });
  out.at = at;
  out.len = len;
  return out;
}

// a lane's figure (cm: its width) m along its edge of length len: one figure, or one a station as laneSpan reads them,
// between two stations the line between them, held past the first and the last (m)
function stationAt(v, len, m) {
  if (!Array.isArray(v)) return v / 100;
  const n = v.length;
  let s0 = null, v0 = null;
  for (let k = 0; k < n; k++) {
    if (v[k] === null || v[k] === undefined) continue;
    const s = ((k + 0.5) * len) / n;
    if (s >= m) return s0 === null ? v[k] / 100 : (v0 + ((v[k] - v0) * (m - s0)) / (s - s0)) / 100;
    s0 = s; v0 = v[k];
  }
  return v0 === null ? 0 : v0 / 100;
}

// an edge's line laid on its street (data/city.lanes.json `laid`, tools/street_lay.py: [m, x, y, ...] cm, the first
// absolute, then differences) as points (m), `m` the metres along OSM's line each is at
function laidLine(f) {
  const pts = [], m = [];
  let a = 0, x = 0, y = 0;
  for (let i = 0; i < f.length; i += 3) { a += f[i]; x += f[i + 1]; y += f[i + 2]; m.push(a / 100); pts.push([x / 100, y / 100]); }
  pts.m = m;
  return pts;
}

// m along a lane's line (a to b) of a place m along its edge (a stop line): through the points laneSpan made at their
// edge's m, onto their own arc length; on a line smoothed (`sm`, smoothPolyline's: its points at `s` m along the raw
// line), onto the smoothed line's own arc length there
function alongLane(raw, sm) {
  const arc = (P) => { const c = [0]; for (let i = 1; i < P.length; i++) c.push(c[i - 1] + Math.hypot(P[i][0] - P[i - 1][0], P[i][1] - P[i - 1][1])); return c; };
  const rs = arc(raw), ps = sm && arc(sm.pts);
  return (m) => { const r = interp(raw.at, rs, m); return sm ? interp(sm.s, ps, r) : r; };
}

// ys at x along the rising xs (held at the ends)
function interp(xs, ys, x) {
  const n = xs.length;
  if (x <= xs[0]) return ys[0];
  if (x >= xs[n - 1]) return ys[n - 1];
  let lo = 0, hi = n - 1;
  while (hi - lo > 1) { const m = (lo + hi) >> 1; if (xs[m] <= x) lo = m; else hi = m; }
  return ys[lo] + ((ys[hi] - ys[lo]) * (x - xs[lo])) / (xs[hi] - xs[lo] || 1);
}

// a path's curve through a junction (data/city.lanes.json `c`): the cubic from p0 to p1 with its handles c1, c2, at
// max(3, chord / 1.2) pieces (the points the old connector had, #1190)
function curvePoints(p0, c1, c2, p1) {
  const d = Math.hypot(p1[0] - p0[0], p1[1] - p0[1]), n = Math.max(3, Math.ceil(d / 1.2)), out = [];
  for (let i = 0; i <= n; i++) {
    const u = i / n, v = 1 - u, a = v * v * v, b = 3 * v * v * u, c = 3 * v * u * u, e = u * u * u;
    out.push([a * p0[0] + b * c1[0] + c * c2[0] + e * p1[0], a * p0[1] + b * c1[1] + c * c2[1] + e * p1[1]]);
  }
  return out;
}

// How far an AI tram needs to stop before a signal that is no longer GO. When the GO starts blinking
// a driver stops if it is comfortable (0.9 m/s2 after ~2 s), else goes on (the dilemma zone: the
// controller holds the phase); facing a red a driver stops whenever full service braking allows it
// (1.3 m/s2 after ~1 s): one passing a blinking GO with the next signal 68 m on at red drove
// through it by the comfortable rule (line 17 s 10251).
function stopDistance(v, state) {
  return state === 'warn' ? (v * v) / 1.8 + v * 2 + 1 : (v * v) / 2.6 + v + 0.5;
}

// Seconds an AI tram at v takes to bring its front `d` m on, braking on its curve (0.7 m/s², as limitSpeed) to vEnd there, and no
// faster than now (one that would still speed up gets there sooner: the count errs towards stopping)
function timeTo(d, v, vEnd) {
  let t = 0;
  for (let x = 0.5; x < d; x += 1) t += 1 / Math.max(0.5, Math.min(Math.max(v, 0.5), Math.sqrt(vEnd * vEnd + 2 * 0.7 * (d - x))));
  return t;
}

// The speed (m/s) an AI tram may run at s: the limit under the whole set, and every lower limit ahead
// reached on a braking curve (0.7 m/s2, as our tram's nextLimitChange). With only the limit where it
// stood it ran into a slow section at full speed, braked inside it and crawled on a held blinking GO
// until it turned red (line 17 s 10826).
// AI trams run AI_UNDER m/s under it, as our autopilot catching up, swiftly up to the
// limit (#242); the oncoming trams ran at 0.85 of it.
const AI_UNDER = 0.2;
// m: how far ahead an AI tram asks the switches it faces for its route's legs (a route request, #32): the radio's reach
// of our IRC (src/game.js irc), so one refused (a tram over it) is still seen in time to stop before it
const AI_REQUEST = 80;
function limitSpeed(lim, s, len) {
  let v = Math.min(lim.at(s), lim.at(s - len)) / 3.6;
  for (let d = 5; d < 300; d += 5) v = Math.min(v, Math.sqrt((lim.at(s + d) / 3.6) ** 2 + 2 * 0.7 * Math.max(0, d - 5)));
  return v;
}

const key = (p) => `${Math.round(p[0])},${Math.round(p[1])}`;

// A car's slot: every field it ever has, from the start and in one order (as a walker's, newWalker, #1481), each as it reads
// before it is first set.
const newCar = (model) => ({ model, active: false, alpha: 0, id: undefined, kind: undefined, lane: null, road: null, dir: 1, conn: null, path: null, s: 0, d: 0, v: 0, vNow: null, dv: undefined,
  half: 0, halfW: 0, type: null, bold: false, next: undefined, next2: undefined, next2From: null, turnAhead: null, toEnd: 0, plan: null, change: null, changedAt: undefined,
  lightGo: null, lightHold: null, coast: null, hitTram: false, z: undefined, pose: null, blink: null, stopHold: null, letGoAt: undefined,
  lead: null, seen: null, why: null, waitFor: null, atLight: null, stood: 0, walkHeld: undefined, kerbTurn: undefined, want: null,
  xing: undefined, yielding: undefined, yieldAi: undefined, keepClear: undefined, kcFor: undefined, kcFor0: null, jBlock: undefined, ways: null });

// one path more on a car's way (Traffic._seq), its n-th: the entry of its place there, kept in W.all; returns the count
function way(W, n, path, off, isJ, conn) {
  const e = (W.all[n] ||= [null, 0, false, null]);
  e[0] = path; e[1] = off; e[2] = isJ; e[3] = conn;
  W.seq[n] = e;
  return n + 1;
}
// the point d m along a car's way (seq), into `out`; null before its start, past its end or between two paths
function onWay(seq, d, out) {
  for (let k = 0; k < seq.length; k++) { const path = seq[k][0], ls = d - seq[k][1]; if (ls >= 0 && ls <= path.length) return path.at(ls, out); }
  return null;
}
// whether a path is one of a way's
function isOn(seq, path) {
  for (let k = 0; k < seq.length; k++) if (seq[k][0] === path) return true;
  return false;
}
// the k-th of the cars car c waits for (Traffic._letGo: what it sees, whom it follows, what holds it), or null
const carWaits = (c, k) => { const o = k === 0 ? c.seen?.car : k === 1 ? c.lead : c.waitFor; return o && o.kind === 'road' && o.active ? o : null; };
const waitsOf = (a) => a.waitFor;
const NO_ONE = new Map(); // (never written)
const ON_TRACK = { edge: 0, off: 0, dir: 1 };
const byId = (a, b) => a.id - b.id;
const seenCar = (o) => o.seen?.car, seenOrLead = (o) => o.seen?.car || o.lead;
// the part of place x (_wayCrossings) that s lies on, or undefined
function spanAt(x, s) {
  for (let k = 0; k < x.spans.length; k++) { const o = x.spans[k]; if (s >= o.slo - S_JUMP && s <= o.shi + S_JUMP) return o; }
  return undefined;
}
// whether a tail `tail` m on is clear of the places of xs before x's group
function tailClear(xs, x, tail) {
  for (let k = 0; k < xs.length; k++) { const o = xs[k]; if (!(o.g === x.g || o.dC >= x.g.dC || tail >= o.dOut)) return false; }
  return true;
}

// does following next() from `start` (up to 12 links) come back to c? Of a circle (Traffic._letGo), the one that goes passes
// a hold only where its own kind of wait closes the circle (#560)
function closes(c, start, next) {
  for (let o = start, n = 0; o && n < 12; o = next(o), n++) if (o === c) return true;
  return false;
}

// &compactqueue=1 (#1508). Krbálek, Prague red signals, mean 1.49 m (docs/testing.md).
// The normal speed behind a stopped leader reaches zero at 8 m. Allow a crawl to close
// that last distance, using the lane's bumper gap instead of the box scan's 2 m steps.
const QUEUE_GAP = 1.5, CRAWL = 1.5; // m, m/s

// speed a car may drive at behind a leader `gap` m ahead (bumper to bumper) going `vLead`
function following(gap, vLead) {
  if (gap === null) return Infinity;
  return Math.max(0, Math.min(vLead + (gap - 8) * 0.4, (gap - 3.5) * 0.9));
}

// which way a junction connector turns: 'left' / 'right' (more than ~30°), else null (cached)
function turnOf(conn) {
  if (conn._turn !== undefined) return conn._turn;
  const a = conn.path.at(0), b = conn.path.at(conn.path.length);
  const ang = Math.atan2(a.hx * b.hy - a.hy * b.hx, a.hx * b.hx + a.hy * b.hy);
  return (conn._turn = ang > 0.5 ? 'left' : ang < -0.5 ? 'right' : null);
}

// U3, cars across the tram's track: a car's half length is its type's (c.half, src/carTypes.js; its position is its
// middle; 2.2 m for every car before #250); TRACK_ZONE = how far into the crossing a car is on the tram's way (the 2.6 m
// band each side of the track centre, ~5.2 m across); a car's front stops YIELD_GAP m before it
const TRACK_ZONE = 5.2, YIELD_GAP = 1.5;
// A car crossing obliquely towards us can enter at the far end of a long stretch of track (16 m at
// Pohořelec, line 22). Plan for the near end of this pass, keeping s where the car is for the hit test.
const crossingNear = (x, part) => x.kind === 'cross' && part?.against && part.hi - part.lo > TRACK_ZONE ? part.lo : null;
// a car on the track holds up the tram when its heading is within 72° of the track's (cos 0.3): one
// still turning onto it counts (#100; at 60°, cos 0.5, it did not until it had straightened out)
const CAR_ALIGN = 0.3;
// #602: where a car's way meets a track. BAND each side of its centre the way is in the tram's way. A way that comes in
// and leaves on the other side, or gets within CROSSES of the centre line, crosses it; one RAILS_RUN m or more within RAILS
// of it runs on the rails (a car's middle there: its body over the tram's); the rest is judged by the body's reach: a car
// on it against a T3's body (BODY_L x BODY_W half sizes, placed by its bogies, swung out in curves) passing there.
// (Before, a way coming in at 45° or less was taken for driving along the track and given way at nowhere: one crossed at
// 41° through the tram, and others waited with their noses in its body; the maintainer's reports from Újezd and
// Malovanka, #602, tools/bench/giveway.js)
const BAND = 2.6, CROSSES = 0.3, RAILS_RUN = 12;
export const RAILS = 1.6;
// a way's approach to a track: within NEAR of its centre. One that comes no nearer than BAND may still bring a car's
// corner into the body (turned 26° to the track, its middle 2.57 m from the centre, 0.6 m into it; line 23 s 6532)
const NEAR = 3.6;
// two points of the route this far apart along it, both within NEAR of a way, are on two parts of it (a street it takes
// out and back, a loop past a place), each a stretch of its own (#1292, _trackCrossings)
const PASS_APART = 20;
// a car is not spawned where it could not give way at a place on the tracks: within SPAWN_STOP m of it (its front) with
// a tram within SPAWN_TRAM m before it (#1292, _spawnXing)
const SPAWN_STOP = 20, SPAWN_TRAM = 120;
// a stretch's s on each part of the route it comes near: [{ lo, hi, a, b, wa, wb, band }] (the least and the most s within
// NEAR, the first and the last; wa and wb where along the path it is on that part, from its first metre to the end of its
// last; band: the same within BAND, or null). An s within S_JUMP of a part's is on it, else on another part (a route that
// passes the street twice: line 9's out and back). Told apart by the s within NEAR, which runs on without gaps along a
// stretch (a metre along a path moves the nearest point within 3.6 m of a curve's centre line at most about 1.25 m); the s
// within BAND skips where the way leaves the band for a while. Where two parts lie side by side, each takes the path up to
// the line midway between them (the nearest point is on the other part past it).
const S_JUMP = 4;
function addSpan(list, s, inBand, w, w1) {
  addPart(list, { lo: s, hi: s, a: s, b: s, wa: w, wb: w1, band: inBand ? { lo: s, hi: s, a: s, b: s, wa: w, wb: w1 } : null });
}
function addPart(list, p) {
  const sp = list.find((o) => p.lo <= o.hi + S_JUMP && p.hi >= o.lo - S_JUMP);
  if (!sp) { list.push({ ...p, band: p.band && { ...p.band } }); return; }
  sp.lo = Math.min(sp.lo, p.lo); sp.hi = Math.max(sp.hi, p.hi); sp.b = p.b; sp.wa = Math.min(sp.wa, p.wa); sp.wb = Math.max(sp.wb, p.wb);
  if (p.band && !sp.band) sp.band = { ...p.band };
  else if (p.band) {
    const q = sp.band;
    q.lo = Math.min(q.lo, p.band.lo); q.hi = Math.max(q.hi, p.band.hi); q.b = p.band.b; q.wa = Math.min(q.wa, p.band.wa); q.wb = Math.max(q.wb, p.band.wb);
  }
}
// a part with its path positions moved by off (onto a way that starts off m along it), its own object: added to the list
function addShifted(list, o, off) {
  const b = o.band, p = { lo: o.lo, hi: o.hi, a: o.a, b: o.b, wa: o.wa + off, wb: o.wb + off, band: b && { lo: b.lo, hi: b.hi, a: b.a, b: b.b, wa: b.wa + off, wb: b.wb + off } };
  if (list.length) addPart(list, p); else list.push(p);
}
const BODY_L = 7.0, BODY_W = 1.25;
// the car the give-way audit measures every way with (tools/bench/giveway.js: 4.4 x 1.8 m, as every car before #250);
// a car in the traffic is its type's size (c.half, c.halfW)
const REF_HALF = 2.2, REF_HALFW = 0.9, REF_CAR = { half: REF_HALF, halfW: REF_HALFW };
const byDC = (a, b) => a.dC - b.dC;
// a way out of the band this long and back in it meets the track again: room for a car to stand clear between (two car
// halves and the yield gaps, as the places with no room between them crossed as one, _wayCrossings), a place of its own
const SPLIT = 2 * REF_HALF + 2 * YIELD_GAP;
// a car whose box comes nearer a passing body than this holds the tram up (side by side they would touch)
const SIDE_BY_SIDE = 0.1;
// Clearance to passing trams includes the mirrors. The body width remains
// the footprint for other cars, kerbs, pedestrians and collision scoring.
const tramHalfW = (c) => c.type?.mirrors != null ? c.type.mirrors / 2 : c.halfW;
const WAY_CLEAR = 0.3; // m a walker keeps from a timetable tram's body for it to pass by (inWay, #1193; a car: SIDE_BY_SIDE)
// #1191, a car's place across its strip (c.d, m right of its way's heading; the record's §1): beside a track it keeps its
// side ACROSS_CLEAR clear of a passing T3's body where its strip has the room, its own side KERB_GAP inside the strip's
// edge, and moves 1 m across over ACROSS_TAPER m along (none standing); it moves before it gets there, over the stretch it
// reaches within ACROSS_LOOK m and 2 s. A lane's tracks are read every ACROSS_STEP m, those along it (within ACROSS_ALIGN
// of its heading) within ACROSS_NEAR of its middle; one on the rails (a shared lane, within RAILS) stays on them
const ACROSS_CLEAR = 0.3, KERB_GAP = 0.15, ACROSS_LOOK = 8, ACROSS_STEP = 2, ACROSS_ALIGN = 0.9, ACROSS_NEAR = 4.5;
// #1191, a lane change: to the lane beside it on the same edge and way (lane.left, lane.right), passing a car ahead that
// stands STOPPED s or more for nothing on its way (a broken-down car) or to turn at a junction, or one much slower ahead
// (FASTER m/s, within FASTER_GAP m) where the lane beside it leaves more room. Where the car ahead there leaves 6 m and a
// second, the one behind there 6 m and 1.5 s, and closing 2 s; never within CHANGE_ROOM m of either lane's end, nor again
// within CHANGE_AGAIN s. It moves across as on its strip, 1 m over CHANGE_TAPER m along at speed and CHANGE_TIGHT at a
// crawl (a slow car pulls out sharply), and is on the next lane from halfway
// a car crossing a track wants its way past the band clear of a tram standing there this far past its rear: it halts about
// 8 m short of what stands in its way (following(), the look ahead's 2.6 m), #1191
const TRAM_ROOM = 11;
// at a stop with no platform (Vienna-type: boarders cross the road), a lane beside the tram, its middle over STOP_PASS m
// right of the track (the tiles' stop lanes, tools/tile_network.py PASS: a car on it would pass a standing tram), holds its
// cars behind a tram that enters the stop, until the tram moves again (maintainer, #1260). It enters from STOP_ENTER m
// before the stop's area, heading for a stop point by it (up to STOP_AREA m past its end: the front stops at the
// platform's far end, or past it); a lane against the tram is not among them. #1191
const STOP_PASS = 2.15, STOP_ENTER = 20, STOP_AREA = 40;
const STOPPED = 3, FASTER = 3, FASTER_GAP = 30, CHANGE_ROOM = 25, CHANGE_AGAIN = 10, CHANGE_TAPER = 8, CHANGE_TIGHT = 2.5;
// a car waiting to give way keeps its own box (its size, its heading along its way) WAIT_CLEAR m from the bodies that pass
// over the place, as far as WAIT_BACK m farther back than the loop's spot; their middles WAIT_SWEEP m past the stretches
// of track the place takes up are swept too (_waitBack, #1190)
const WAIT_CLEAR = 0.2, WAIT_BACK = 12, WAIT_SWEEP = 20;

// separation of two boxes {x, y, hx, hy, l, w} (half sizes; separating axes): > 0 apart by that, < 0 overlapping by that
export function boxesApart(a, b) {
  const dx = b.x - a.x, dy = b.y - a.y, ux = a.hx, uy = a.hy, al = a.l, aw = a.w, vx = b.hx, vy = b.hy, bl = b.l, bw = b.w;
  let best = -Infinity;
  for (let k = 0; k < 4; k++) { // (the two boxes' axes, along and across)
    const ax = k === 0 ? ux : k === 1 ? -uy : k === 2 ? vx : -vy, ay = k === 0 ? uy : k === 1 ? ux : k === 2 ? vy : vx;
    const d = Math.abs(dx * ax + dy * ay) - (al * Math.abs(ux * ax + uy * ay) + aw * Math.abs(-uy * ax + ux * ay))
      - (bl * Math.abs(vx * ax + vy * ay) + bw * Math.abs(-vy * ax + vx * ay));
    if (d > best) best = d;
  }
  return best;
}

// a T3's body on route rt with its middle at route position s, as a box (placed by its running gear); into `out` when
// given (BODY, for one held against a box and let go)
const newBody = () => ({ x: 0, y: 0, hx: 0, hy: 0, l: BODY_L, w: BODY_W }), BODY = newBody();
const PLACED = { x: 0, y: 0, z: 0, yaw: 0 }, ON_AT = { x: 0, y: 0, hx: 0, hy: 0 };
let onRt = null; // (the route `onRoute` reads: set for one placing and let go after it, or it keeps a ride left in memory)
function onRoute(q, out = [0, 0, 0, 0]) {
  const a = onRt.at(q, ON_AT);
  out[0] = a.x; out[1] = a.y; out[2] = 0; out[3] = 0;
  return out;
}
function bodyAt(rt, s, out = newBody()) {
  onRt = rt;
  const p = placeBody(T3, s + T3.length / 2, onRoute, PLACED);
  onRt = null;
  out.x = p.x; out.y = p.y; out.hx = Math.sin(p.yaw); out.hy = -Math.cos(p.yaw);
  return out;
}
// a car's box at point p, to hold against a body
const CAR_BOX = newBody();
function carBox(p, half, halfW) {
  const b = CAR_BOX;
  b.x = p.x; b.y = p.y; b.hx = p.hx; b.hy = p.hy; b.l = half; b.w = halfW;
  return b;
}

// stand a car on the drawn street surface hf(x, y) (ground level, or the deck of the bridge its road
// is on): pitch with the slope, roll with the camber
// (a, b: half the wheelbase and half the track, its type's)
// into `out` when given (z, pitch, roll)
export function carPose(hf, x, y, hx, hy, a = 1.6, b = 0.8, out = { z: 0, pitch: 0, roll: 0 }) {
  const zf = hf(x + hx * a, y + hy * a), zb = hf(x - hx * a, y - hy * a);
  const zl = hf(x - hy * b, y + hx * b), zr = hf(x + hy * b, y - hx * b);
  out.z = (zf + zb) / 2; out.pitch = Math.atan2(zf - zb, 2 * a); out.roll = Math.atan2(zl - zr, 2 * b);
  return out;
}

// a road the survey's deck carries (Traffic._deckFn): a point this near its stretch's chord (half a wide road and its
// curve) reads the deck within DECK_JOIN m of the span (tools/network.py's)
const DECK_NEAR = 12, DECK_JOIN = 1, DECK_PAST = 10, DECK_EASE = 8;

// things more than this apart in height are on different levels (a bridge and the road under it):
// they never meet
const LEVEL_APART = 2.5;
const DECK_OVER = 0.5; // m: a footway's own height (the tiles' layer) this far over the ground is a deck's; elsewhere the two agree
// within 0.15 m at all but 536 of the city's 2,379,120 stations (#449)
// (m: the timetable trams' tracks a car looks at, theirs within this of it, _theirCrossings; and how far past a bridge's or
// a tunnel's end on the track the track still counts as on it, tools/city_lanes.py's)
const THEIRS_NEAR = 150, LEVEL_END = 2.0;

// An AI tram's cars as boxes for the rules (#228): each car where the running gear puts it on the track (src/articulated.js
// placeUnit, the front of car k at sFront - k CAR_PITCH; `at(s)` -> [x, y, track bed height, roll]), its middle, height
// and heading. The drawn set stands its first car there too; a car hung on the coupling stands a few cm closer in a curve.
// (Before, the boxes were read back from the drawn model's cars: they moved with the model picked in the menu.)
// `at(s, into)` may write into the array it is given; `out`: a set's boxes of the step before, written again (#1481).
export function tramBoxes(sFront, cars, at, out = []) {
  for (let k = 0; k < cars; k++) {
    const p = placeBody(T3, sFront - k * CAR_PITCH, at, PLACED), b = (out[k] ||= { x: 0, y: 0, z: 0, hx: 0, hy: 0 });
    b.x = p.x; b.y = p.y; b.z = p.z; b.hx = Math.sin(p.yaw); b.hy = -Math.cos(p.yaw);
  }
  if (out.length > cars) out.length = cars;
  return out;
}
// the same on route rt
function boxesOn(rt, sFront, cars) {
  onRt = rt;
  const boxes = tramBoxes(sFront, cars, onRoute);
  onRt = null;
  return boxes;
}

export class Traffic {
  constructor(data, route, ground, game, rand) {
    this._held = { exitFull: undefined, blocker: undefined }; // (_junctionHeld's answer, read before the next is asked)
    // our route and the opposite one as the rules read them (#1193): what lies by each is found on the track graph's
    // edges by (edge, offset) and read in that route's s through its pieces (src/trackView.js), not by the route's
    // drawn line; everything else (its drawn path, the heading) is the route's. A route with no graph route keeps its own.
    const G = data.trackGraph, view = (r) => (G && r?.graphRoute ? trackView(G, () => r.graphRoute, r) : r);
    this.route = view(route);
    this.ground = ground;
    this.game = game;
    this.rand = rand;
    this.back = view(game.backRoute);
    // the menu's "Traffic" (TRAFFIC_LEVELS); a scene's game has none: Medium
    this.level = levelOf(game.opts?.traffic);
    this.carCap = this.level.carCap;
    this.walkerCap = this.level.walkerCap;

    // Walkers keep clear of the tracks trams run on: our route and its opposite on a line, every track on the
    // city's page (#1193). ground.trackDist includes unused tracks drawn by world.js and changed a line's spawns.
    // Only distances within TRACK_CLEAR affect a step, plus 5 cm to compare the
    // point ahead with the one here. Avoid searching the whole 40 m for far walkers.
    // (z: the walker's height where it is known: a track on another level is none in its way, #449)
    this.trackDist = game.walkerTrackDist ? (x, y, z) => game.walkerTrackDist(x, y, TRACK_CLEAR + 0.1, z, LEVEL_APART) : ((x, y) => {
      let d = route.distance(x, y);
      if (this.back) d = Math.min(d, this.back.distance(x, y));
      return d;
    });
    // The network the build made (tools/network.py, data/lineN.network.json, #658): the roads (OSM's ways split at their
    // junctions, smoothed, fitted to the survey's kerbs and medians, the tracks on them), their lanes, the footways (OSM's
    // and the sidewalks the survey shows beside the roads, linked across the streets), the doors, the signals bound to
    // the lanes and their heads. Start builds none of it and reads no survey. (Positions in cm, a path's points in mm.)
    const N = data.network, ways = data.allRoads || data.roads;
    if (!N?.lanes) throw new Error(`line ${data.line}: no network (data/line${data.line}.network.json): python -P -E tools/network.py --lines ${data.line}`);
    // (a path's points in mm: in cm a straight lane zigzagged enough for curveSpeeds to slow the cars on it)
    const pts = (a) => { const out = []; for (let i = 0; i < a.length; i += 2) out.push([a[i] / 1000, a[i + 1] / 1000]); return out; };
    const m = (a) => a.map((v) => v / 100);
    this.roads = [];
    this.walks = [];
    // what a road's cars and walkers stand on: the street surface, or on a bridge (OSM bridge tag) the deck it lies on,
    // exactly as the road is drawn (ground.way: the span of the whole chain of its ways, its ends the build's,
    // tools/network.py heights, #682); in a road tunnel its floor between the portals
    this.surfaceFn = (r) => {
      if (!r.b && !r.t && r.dk) return this._deckFn(r.dk, ground);
      if (!r.b && !r.t) return (x, y) => ground.surface(x, y);
      const src = ways[r.way], w = ground.way(src.way || src.p, !r.t, !!r.t);
      return (x, y) => w(x, y) + 0.12;
    };
    this.cell = 60;
    this.index = new Map();
    const addIndex = (kind, k, path) => {
      for (let s = 0; s < path.length; s += 20) {
        const p = path.at(s);
        const kk = `${Math.floor(p.x / this.cell)},${Math.floor(p.y / this.cell)}`;
        if (!this.index.has(kk)) this.index.set(kk, []);
        this.index.get(kk).push([kind, k, s]);
      }
    };
    // (the cars on the city's lanes where the page has them, data.cityLanes: the line network's roads and lanes are then
    // not read, #1190)
    for (const R of data.cityLanes ? [] : N.roads) {
      const road = { path: new Path(pts(R.p)), w: R.w, o: R.o || 0, tram: R.tram, b: R.b || 0, t: R.t || 0, ln: R.ln, lf: R.lf, lb: R.lb,
        ends: R.ends, way: R.way, fitLo: R.lo ? m(R.lo) : null, fitHi: R.hi ? m(R.hi) : null, fitMed: R.med ? R.med.map(m) : null,
        trk: R.trk ? R.trk.map(m) : null, dk: R.dk ? R.dk.map(m) : null };
      road.hf = this.surfaceFn(road);
      this.roads.push(road);
      if (road.path.length >= 15) addIndex('r', this.roads.length - 1, road.path); // spawn only on real streets
    }
    // (a link walk, a crossing or a join, stands on the street's surface: its hf null)
    for (const W of N.walks) {
      const walk = { path: new Path(pts(W.p)), off: 0, hf: W.link ? null : W.deck ? this.surfaceFn({ b: 1, way: W.way }) : (x, y) => ground.surface(x, y), deck: !!W.deck };
      if (W.link) walk.link = true;
      // an underpass (#683): walked unseen, under the tracks and the roads (no walker appears on one)
      else if (W.under) walk.under = true;
      if (W.plat) walk.plat = true; // (on a platform or island by the tracks, #683: walked beside the tram)
      else addIndex('w', this.walks.length, walk.path);
      // a crossing (#683, network version 5): its kind (signals, zebra, none), where from (osm, corner), whether it
      // crosses the tracks (trk) and the roads it crosses (r: their indexes)
      if (W.x) walk.cross = { k: W.x.k, src: W.x.src, trk: !!W.x.trk, r: W.x.r };
      // a footbridge's steps or path (#683): its height evenly between its ends', each the deck it meets or the ground
      if (W.ramp) { walk.hf = this._rampFn(W.ramp); walk.deck = true; }
      this.walks.push(walk);
    }
    N.walks.forEach((W, i) => { this.walks[i].links = W.links.map((e) => e.map(([k, s]) => ({ walk: this.walks[k], s: s / 100 }))); });
    this.cityRoads = data.cityRoads || null;
    // the walkers on the tiles' footways where the page reads them (src/footways.js, #1192) with the cars on the city's
    // lanes: the line's walks, doors and pedestrian signals are then not walked (kept for `?walkers=line`)
    this.foot = (data.cityLanes && ground.footways) || null;
    if (this.foot && game.junctions) game.junctions.walkersPress = true; // (they press the buttons, _groupRed)
    this.cityArea = data.cityLanes ? (data.cityArea === undefined ? this._cityReach(route, game.backRoute) : data.cityArea) : null;
    if (data.cityLanes) this._loadCityLanes(data.cityRoads, data.cityLanes, addIndex, this.cityArea);
    else this._loadLanes(N, pts);
    this._loadDoors(N);
    this._loadSignals(N, data.cityHeads);
    // cars that change lane to reach their turn (#1508, src/laneChange.js), where the page asks for them: off, null
    this.compactQueue = !!game.opts?.compactQueue;
    this.turns = data.cityLanes && game.opts?.laneChange ? new LaneTurns(this, boxesApart) : null;
    game.laneTurns = this.turns?.counts ?? null; // (window.game's and the city ride's, F8)

    this.cars = [];
    this.walkers = [];
    // (the trams of others than this traffic's, where the page has them, #1193: () -> [{ id, kind, boxes (tramBoxes's), v,
    // stop: { why }, waitFor }], the timetable's on the city's page, src/cityTraffic.js: bodies no car drives into, as the
    // AI trams' are, and waits the circles through a tram see, _tramCircles; this._othersNow: the last step's)
    this.others = null;
    this._othersNow = [];
    // (the track's bridges and tunnels by edge, data/city.structures.json, where the page has them: the level of a car's
    // crossing of a timetable tram's track, _theirCrossings)
    this.cityStruct = data.cityStructures || null;
    this.walkLoops = new Map(); // place "x,y" -> times a walker turned back there rather than round a loop (#496)
    this.walkLeaves = new Map(); // "why x,y" -> times a walker with nowhere to go left there (_leave, #366)

    // where oncoming trams stop: the front at the far end of their own platform (game.platforms of the
    // back route: OSM shapes, GTFS positions). Mapped from our stop point they stopped 8 m into theirs:
    // our platform's far end is near the start of theirs (the maintainer's report: short of the stop, not
    // run to its end). Only there: our stop mapped across, the fallback where they had no platform within
    // 30 m, stopped them opposite our stop sign with doors open, a second stop where theirs is staggered 27-141 m
    // away (42 of the 49 such points on the five lines) and one where PID has none for them (the maintainer's
    // report, 2026-11-09). Our stops with no platform of the same name for them: noOppositeStop (lint).
    // (on their right: the T3's doors; not at a platform no tram stops at, `unused`, #407)
    // (overlapping platforms of one stop, OSM and GTFS, are one stretch: two stop points in one platform
    // stopped the tram twice, Kobylisy 951 and 1012)
    const backPl = (game.platforms || []).filter((p) => p.back && p.rt === game.backRoute && p.side < 0 && !p.unused).map((p) => [p.s0, p.s1]).sort((a, b) => a[0] - b[0]);
    const runs = [];
    for (const [a, b] of backPl) if (runs.length && a < runs[runs.length - 1][1] + 10) runs[runs.length - 1][1] = Math.max(runs[runs.length - 1][1], b); else runs.push([a, b]);
    const ends = runs.map(([, b]) => b - 1);
    this.backStops = this.back ? ends : [];
    // what AI trams show (#436, drawing only): the junction turns along our route, where they indicate; the stops
    // where passengers cross a car lane (ours: Vienna-type, theirs: a platform with a kerb), where they indicate
    // right; the stops' names in order, for a T3M's side display
    this.lampWays = {
      ahead: { turns: junctionTurns(route, game.switches), kerb: game.stops.filter((st) => st.vienna).map((st) => st.target),
        stops: game.stops.map((st) => ({ s: st.target, name: st.name })) },
      back: { turns: [], kerb: [], stops: [] },
    };
    if (this.back) {
      const pl = (game.platforms || []).filter((q) => q.back && q.rt === game.backRoute && q.side < 0 && !q.unused).sort((a, b) => a.s1 - b.s1);
      Object.assign(this.lampWays.back, { kerb: pl.filter((q) => q.kerb != null).map((q) => q.s1 - 1), stops: pl.map((q) => ({ s: q.s1 - 1, name: q.name })) });
    }
    const backNames = new Set((game.platforms || []).filter((p) => p.back && p.rt === game.backRoute && p.side < 0 && !p.unused).map((p) => p.name));
    this.noOppositeStop = this.back ? game.stops.filter((st) => !backNames.has(st.name)).map((st) => ({ stop: st.name, s: st.target })) : [];
    // a junction's stop line for oncoming trams (backCross − 6, in update) inside a platform: the point lay up to 1.7 m past
    // the line, and a tram pulling in as the signal turned red rolled over it to reach the point (line 37 s 4688, line 9
    // s 5409, #385). A line up to 10 m before the point moves it to 3 m before the line, where a red stops it anyway, if
    // the front is still 10 m into the platform there (a door at it); otherwise it stays and is listed as kept. Each one in
    // platformCaps (lint). (A line further back, inside a long platform, is left to the red and dilemma rules below: one
    // 41-52 m before the end of an 83 m platform at Přístaviště and Nádraží Modřany on line 17, where the tram passes it
    // at speed, the phase held for it.)
    this.platformCaps = [];
    const lines = (game.signals || []).filter((g) => g.backCross !== undefined).map((g) => ({ sig: Math.round(g.s), line: g.backCross - 6 }));
    this.backStops = this.backStops.map((p) => {
      const piece = backPl.filter(([a, b]) => p >= a && p <= b).sort((x, y) => y[0] - x[0])[0];
      const from = piece ? piece[0] : p - 10;
      const L = lines.filter((x) => x.line > Math.max(from, p - 10) && x.line - 3 < p).sort((a, b) => a.line - b.line)[0];
      if (!L) return p;
      const to = L.line - 3, moved = to >= from + 10;
      this.platformCaps.push({ s: p, to: moved ? to : null, line: L.line, sig: L.sig, platform: !!piece });
      return moved ? to : p;
    }).sort((a, b) => a - b);
    // other lines that really serve this route's stops (from GTFS)
    const other = new Set();
    const mine = new Set((game.segments || []).map((g) => g.line));
    for (const st of data.stops) for (const l of st.lines || []) if (!mine.has(l)) other.add(l);
    this.otherLines = other.size ? [...other] : OTHER_LINES;
    this.ahead = [];
    this.oncoming = [];
    this.spawnTimer = 3;
  }

  // what a road OSM tags no bridge stands on where the survey's deck carries it (tools/network.py deck_stretches, #1018:
  // Hlavní nádraží's ramp over the tram's cutting, its cars 7.5 m down on the cutting's floor under the deck): on each
  // stretch [xa, ya, za, xb, yb, zb] the deck nearest the span between the road's own surface where it comes onto the
  // deck and where it leaves it (within DECK_JOIN, the build's), on the stretch where no deck is the span (never under
  // the street: an abutment the survey draws in the slope beside it), off the stretches the street's surface
  _deckFn(dk, ground) {
    return (x, y) => {
      for (const [xa, ya, za, xb, yb, zb] of dk) {
        const ex = xb - xa, ey = yb - ya, l2 = ex * ex + ey * ey || 1e-9, len = Math.sqrt(l2);
        const t = ((x - xa) * ex + (y - ya) * ey) / l2, e = DECK_PAST / len;
        if (t < -e || t > 1 + e || (xa + ex * t - x) ** 2 + (ya + ey * t - y) ** 2 > DECK_NEAR * DECK_NEAR) continue;
        const span = za + (zb - za) * t, z = ground.dtm?.deckAt(x, y, span, DECK_JOIN);
        if (z !== null && z !== undefined) {
          // (eased onto the deck over DECK_EASE m from each end, where the span starts at the street's own height: a
          // deck's edge 0.2-0.3 m over the street drawn before it pitched the cars 13 % eased over 3 m, Hlavní nádraží's
          // sister ramp)
          const k = Math.min(1, Math.max(0, Math.min(t, 1 - t) * len / DECK_EASE));
          return span + (z + 0.02 - span) * k;
        }
        // (past a stretch's ends a deck near the span continued, else the street: the road's own end lies where its
        // junction's connector runs on over the deck, and fell to the street there, a dip of 0.5 m; held at the end's
        // height, a car stood on it 12 m on)
        if (t < 0 || t > 1) continue;
        // (between the deck's end and where the road meets it again: the span, never under the street)
        return Math.max(span, ground.surface(x, y));
      }
      return ground.surface(x, y);
    };
  }

  // ------------------------------------------------------------------ lane graph
  // Every road has one lane per driving direction (and per OSM lane), as the build laid it (tools/network.py
  // build_lanes: beside the surveyed kerbs, a median or the tracks' middle, trimmed back from both junctions, smoothed).
  // A car follows its lane's own tangent, so it never moves sideways; through a junction a connector curve leads from
  // the end of one lane to the start of the next.
  _loadLanes(N, pts) {
    this.laneList = [];
    this.lanesFrom = new Map(); // junction key -> lanes starting there
    this.lanesTo = new Map();   // junction key -> lanes ending there
    this.connectors = new Map();
    this.conflicts = new Map();
    this.laneGrid = new Map(); // lane points in 4 m cells (is a point in a lane?)
    this.connGrid = new Map(); // the connectors' points in 4 m cells, each as it is made (_connectorOf: inConnector)
    const push = (m, k, v) => { if (!m.has(k)) m.set(k, []); m.get(k).push(v); };
    for (const r of this.roads) r.lanes = [];
    for (const L of N.lanes) {
      const r = this.roads[L.road], k = L.road, dir = L.dir, path = new Path(pts(L.p)), trim = Math.min(5, r.path.length * 0.2);
      const lane = { id: this.laneList.length, road: r, k, dir, sel: L.sel, trim, path, from: r.ends[dir > 0 ? 0 : 1], to: r.ends[dir > 0 ? 1 : 0] };
      path.hf = r.hf; // (what its cars stand on, for the level of the places on it: _trackCrossings)
      this.laneList.push(lane);
      r.lanes.push(lane);
      for (const q of path.p) {
        const key = Math.floor(q[0] / 4) * 100003 + Math.floor(q[1] / 4);
        if (!this.laneGrid.has(key)) this.laneGrid.set(key, []);
        this.laneGrid.get(key).push(q);
      }
      push(this.lanesFrom, lane.from, lane);
      push(this.lanesTo, lane.to, lane);
    }
  }

  // The city's lanes (#1190; data/city.lanes.json, tools/city_lanes.py, #1188) on its road graph (data/city.roads.json): a
  // lane is its edge's line moved across between its two ends (laneSpan), and every car keeps its middle (across the strip
  // is #1191). Only the lanes of kind `drive` are driven here: a parking strip never (the maintainer, PR #1187), a bus or a
  // cycle lane not by cars. A lane used both ways (direction 0) is two lanes, one each way, on its middle. The paths
  // through a junction and where lanes run on at a node are the file's (`connectors`, `joins`): the cubic from one lane's
  // end to the next one's start by the build's two handles; one whose ends are under a metre apart is none (the car steps
  // onto the next lane, as before). A lane's ends are at its edge's nodes, and the nodes a path joins are one junction
  // (lane.from, lane.to: its number). A road (this.roads) is an edge with a driven lane; its height is the street's, or a
  // span over its own line on a bridge or in a tunnel (`level`); on the ground the tiles' stored heights where the page has
  // them (src/roadHeights.js). `area(x, y)`: whether an edge with a point there is
  // read (the line game: near its route); every edge without one. Lights and stop lines: _cityLights.
  _loadCityLanes(R, C, addIndex, area = null) {
    if (C.roads !== R.build) console.warn(`data/city.lanes.json is of roads ${C.roads}, data/city.roads.json is ${R.build}`);
    this.city = C;
    this.laneList = [];
    this.lanesFrom = new Map();
    this.lanesTo = new Map();
    this.connectors = new Map();
    this.conflicts = new Map();
    this.laneGrid = new Map();
    this.connGrid = new Map();
    const E = R.edges, L = C.lanes, nL = L.edge.length, drive = C.kinds.indexOf('drive');
    // (a car park's aisle, a driveway, a yard: lanes a car takes only to reach a place on them, never through, `local`,
    // #1188. The traffic has no places to go to: no car is put on one or turns into one, and one whose only way on is
    // into one leaves there, as at the traffic area's edge. So are the lanes of an edge the roads file does not open to
    // cars, `car` 0 (placement.road's `c`: a service road, a living street, one for access or deliveries only), as the
    // line network gave its cars only the others: a car drove a 12 m service way's lane lying on our track between
    // Malostranská and Malostranské náměstí into our standing tram, 2.07 m deep, line 22 s 8312, seed 3, the way's tunnel
    // level taking the tram for another level's, #1190)
    const local = new Set((C.local || []).map(([ln]) => ln)), open = E.car;
    // (the heights: the edges' own and their cross slope from the tiles' `network` layer where the page reads it,
    // src/roadHeights.js, the record's §4; of the roads' build these lanes are of)
    let H = this.ground.roadHeights || null;
    if (H && H.roads !== R.build) { console.warn(`the tiles' network layer is of roads ${H.roads}, data/city.roads.json is ${R.build}`); H = null; }
    // (a car drives a lane's line smoothed where the file says so, `smooth` [step, radius]: tools/city_lanes.py drive_line,
    // as the line network's car paths were, both ends where they are; OSM's corners turned a van's box into a passing
    // tram, #1259's question 4. A line of two points is straight already)
    const SM = L.smooth || null;
    // (a lane lies on its street's line laid on the carriageway where the file has it, `laid`, no longer on OSM's line
    // with its jogs, #1223; the road keeps OSM's line, along which the tiles' heights are stored)
    const laid = new Map();
    for (let i = 0; i < (C.laid?.edge.length || 0); i++) laid.set(C.laid.edge[i], C.laid.p[i]);
    const edgePts = (e) => {
      const f = E.xy[e], out = [];
      let x = 0, y = 0;
      for (let i = 0; i < f.length; i += 2) { x += f[i]; y += f[i + 1]; out.push([x / 1000, y / 1000]); }
      return out;
    };
    // (the nodes a path joins are one junction: union-find over them)
    const up = new Map(), find = (a) => {
      let r = a;
      while (up.has(r)) r = up.get(r);
      while (a !== r) { const n = up.get(a); up.set(a, r); a = n; }
      return r;
    };
    const paths = [C.connectors, C.joins].filter(Boolean);
    // (a path's knots, `k` [path, x, y, ix, iy, ox, oy, ...]: a way back round an island's end,
    // #1223, or a way led round a kerb or an island, #1505)
    this.cityKnots = new Map(paths.map((P) => [P, new Map((P.k || []).map((k) => [k[0], k]))]));
    // (which end of each lane a path runs between: bit 1 the first lane's end at its edge's b, bit 2 the next lane's; a
    // file without the curves: by the lanes' directions)
    const flag = (P, i) => (P.c ? P.c[5 * i + 4] : (L.dir[P.a[i]] >= 0 ? 1 : 0) | (L.dir[P.b[i]] < 0 ? 2 : 0));
    const node = (ln, atB) => (atB ? E.b : E.a)[L.edge[ln]];
    for (const P of paths) {
      for (let i = 0; i < P.a.length; i++) {
        const f = flag(P, i), a = find(node(P.a[i], !!(f & 1))), b = find(node(P.b[i], !!(f & 2)));
        if (a !== b) up.set(a, b);
      }
    }
    // the roads and their lanes: lane objects by the file's index, [forward, back] (back: a lane used both ways, driven b
    // to a)
    this.roadOf = new Map();
    this.cityLane = new Array(nL);
    for (let ln = 0; ln < nL; ln++) {
      if (L.kind[ln] !== drive || local.has(ln) || (open && !open[L.edge[ln]])) continue;
      const e = L.edge[ln];
      let road = this.roadOf.get(e);
      if (road === undefined) {
        const p = edgePts(e);
        if (area && !p.some(([x, y]) => area(x, y))) { this.roadOf.set(e, null); continue; }
        const lv = E.level?.[e] || 0;
        road = { path: new Path(p), k: e, b: lv > 0 ? 1 : 0, t: lv < 0 ? 1 : 0, dk: null, lanes: [] };
        // (in a tunnel its stored height, under the ground: tools/road_tunnels.py, #1244; on a bridge, or with no tile of the
        // edge held, the span over its own line, made when a car first stands on it: Start reads no ground past its window, #658)
        let span = null;
        // (on the ground: its edge's stored surface, the ground's lookup where no tile of it is held, past the edge's ends
        // or on the layer's NO_Z)
        const rp = road.path;
        road.hf = lv ? (x, y) => {
          const z = H ? H.height(e, rp, x, y) : NaN;
          if (z === z) { H.reads.layer++; return z; }
          return (span ||= this.ground.way(p, lv > 0, lv < 0))(x, y) + 0.12;
        }
          : H ? (x, y) => { const z = H.height(e, rp, x, y); if (z === z) { H.reads.layer++; return z; } H.reads.ground++; return this.ground.surface(x, y); }
          : (x, y) => this.ground.surface(x, y);
        // (a lane on the rails on the track's height where the page gives it, ground.railsZ: the city's page, #1193)
        const RZ = this.ground.railsZ;
        if (RZ?.has(e)) { const f = road.hf; road.hf = (x, y) => { const z = RZ.height(e, x, y); return z === z ? z : f(x, y); }; }
        this.roadOf.set(e, road);
        this.roads.push(road);
        if (road.path.length >= 15) addIndex('r', this.roads.length - 1, road.path); // spawn only on real streets
      }
      if (!road) continue;
      if (road.laid === undefined) road.laid = laid.has(e) ? laidLine(laid.get(e)) : null;
      const raw = laneSpan(road.laid || road.path.p, L.off[ln], L.from[ln] / 100, L.to[ln] / 100);
      if (raw.length < 2) continue;
      const sm = SM && raw.length > 2 ? smoothPolyline(raw, SM[0], SM[1]) : null, pts = sm ? sm.pts : raw, along = alongLane(raw, sm);
      const lo = L.from[ln] / 100, hi = L.to[ln] / 100, d = L.dir[ln];
      // (its strip's width at its own m, a to b: at each of the line's points, #1191)
      const sW = raw.at.map((m) => along(m)), wW = raw.at.map((m) => stationAt(L.w[ln], raw.len, m));
      const make = (dir) => {
        const path = new Path(dir > 0 ? pts : [...pts].reverse());
        path.hf = road.hf; // (what its cars stand on, for the level of the places on it: _trackCrossings)
        path.lev = road.b ? 1 : road.t ? -1 : 0; // (its road's level by the file, for the timetable trams' crossings: _theirCrossings)
        const lane = { id: dir < 0 && d === 0 ? nL + ln : ln, ln, road, k: e, dir, sel: L.i[ln], w: L.w[ln], path, lo, hi,
          // (m along its edge where its line begins and ends: a lane may begin along its edge, #1508)
          m0: raw.at[0], m1: raw.at[raw.at.length - 1],
          from: find(dir > 0 ? E.a[e] : E.b[e]), to: find(dir > 0 ? E.b[e] : E.a[e]), outs: [],
          // (m along it of a place m along its edge)
          sOf: dir > 0 ? along : (m) => path.length - along(m),
          // (its strip's width s m along it, m)
          wAt: dir > 0 ? (s) => interp(sW, wW, s) : (s) => interp(sW, wW, path.length - s) };
        this.laneList.push(lane);
        road.lanes.push(lane);
        // (in the grid of lane points every 2 m: a lane's own points may be 10 m apart)
        for (let s = 0; s <= path.length + 1; s += 2) {
          const q = path.at(Math.min(s, path.length));
          const key = Math.floor(q.x / 4) * 100003 + Math.floor(q.y / 4);
          if (!this.laneGrid.has(key)) this.laneGrid.set(key, []);
          this.laneGrid.get(key).push([q.x, q.y]);
        }
        return lane;
      };
      if (d === 0) { const f = make(1), b = make(-1); f.twin = b; b.twin = f; this.cityLane[ln] = [f, b]; } else this.cityLane[ln] = [make(d)];
    }
    // (the lanes beside each other on an edge, a way: lane.left and lane.right, by their numbers from the driver's left;
    // not a lane used both ways, #1191)
    for (const road of this.roads) {
      for (const dir of [1, -1]) {
        const ls = (road?.lanes || []).filter((l) => l.dir === dir && !l.twin && l.ln !== undefined).sort((a, b) => a.sel - b.sel);
        ls.forEach((l, i) => { l.left = i > 0 && ls[i - 1].sel === l.sel - 1 ? ls[i - 1] : null; l.right = ls[i + 1]?.sel === l.sel + 1 ? ls[i + 1] : null; });
      }
    }
    // the paths, on the lanes they leave (lane.outs [{ to, i, list }], in the file's order: the connectors, then the joins)
    const pick = (ln, atB, entering) => {
      const o = this.cityLane[ln];
      if (!o) return null;
      // (a lane driven a to b ends at b and starts at a; one used both ways is driven the way the path's end says)
      const want = entering ? (atB ? -1 : 1) : (atB ? 1 : -1);
      return o.find((x) => x.dir === want) || null;
    };
    const portals = new Map(), shared = new Set((C.rails || []).map(([ln]) => L.edge[ln]));
    this.railPortals = [];
    this.cityPaths = { bad: 0 };
    for (const P of paths) {
      for (let i = 0; i < P.a.length; i++) {
        const f = flag(P, i), a = pick(P.a[i], !!(f & 1), false), b = pick(P.b[i], !!(f & 2), true);
        if (!a || !b) { if (this.cityLane[P.a[i]] && this.cityLane[P.b[i]]) this.cityPaths.bad++; continue; }
        a.outs.push({ to: b, i, list: P });
        // At a shared tram and road tunnel, a through connection must stay at the trams' level.
        // Exclude other tunnels and streets passing above the portal.
        if (a.road.t !== b.road.t && !a.road.b && !b.road.b) {
          const lane = a.road.t ? b : a, end = a.road.t ? !!(f & 2) : !!(f & 1);
          const tunnel = a.road.t ? a.road : b.road;
          if (shared.has(tunnel.k)) portals.set(2 * lane.k + Number(end), [lane.road, end, tunnel]);
        }
      }
    }
    // A portal's last surface station can be on the rock above it (Vyšehrad, +7 m), as can the ground
    // an axle past the station reads. Carry the tunnel's grade out where the approach jumps above it,
    // within two stations of the mouth (one interval, with room for a lane's offset and the axles).
    const reach = 2 * (H?.step || 3);
    for (const [road, end, tunnel] of portals.values()) {
      const [u, v] = road.path.p.at(end ? -1 : 0), surface = road.hf;
      this.railPortals.push([u, v]);
      road.hf = (x, y) => {
        const z = surface(x, y);
        if ((x - u) ** 2 + (y - v) ** 2 > reach ** 2) return z;
        // A genuine slope onto a tunnel stays as surveyed. A rock face is another level at the mouth.
        const floor = tunnel.hf(u, v);
        return z > floor + 0.1 && this.ground.surface(u, v) > floor + LEVEL_APART ? floor : z;
      };
      for (const lane of road.lanes) lane.path.hf = road.hf;
    }
  }

  // what of the city's lanes the line game reads (#1190): whether (x, y) lies within CITY_REACH of the route or the back
  // route (100 m cells round their points every 20 m); the traffic lives within 420 m of our tram's front
  _cityReach(...routes) {
    const cells = new Set(), C = 100, k = Math.ceil(CITY_REACH / C);
    for (const rt of routes) {
      if (!rt) continue;
      for (let s = 0; s <= rt.length; s += 20) {
        const p = rt.at(s), cx = Math.floor(p.x / C), cy = Math.floor(p.y / C);
        for (let i = -k; i <= k; i++) for (let j = -k; j <= k; j++) cells.add((cx + i) * 100003 + cy + j);
      }
    }
    return (x, y) => cells.has(Math.floor(x / C) * 100003 + Math.floor(y / C));
  }

  // the car on a lane used both ways the other way (on lane.twin, or on a path onto it), other than c, or null (#1190);
  // for a car not yet in such a street (`entering`) also one in it, or on its way in, that comes onto that lane next or
  // the one after, or may (its way on not chosen yet): neither can back off (a run of three lanes, 2930, 24859 of 9 m and
  // 24857: each saw two on and the two met face to face, #1160). meets: of those only one it is true of, any of them (the
  // first found may be far off with another close behind it in the list)
  _onTwin(lane, c, entering = false, meets = null) {
    const t = lane.twin;
    for (const o of this.cars) {
      if (o === c || !o.active || o.kind !== 'road') continue;
      const at = o.conn ? o.conn.to : o.lane;
      if (at === t) return o;
      if (!entering || !at?.twin) continue;
      const n1 = !o.conn ? o.next : o.next2From === at ? o.next2 : null, n2 = !o.conn && n1?.twin && o.next2From === n1 ? o.next2 : null;
      if ((n1 ? n1 === t || n2 === t : this.nextLanes(at).includes(t)) && (!meets || meets(o))) return o;
    }
    return null;
  }

  _singleLaneWait(c) {
    const first = c.next, second = c.next2From === first && c.next2;
    const here = first.twin && this._onTwin(first, c);
    if (here) return here;
    // (one further on in the street that comes this way: it holds a car that goes on through it, and one that turns off
    // before it only where the two would meet, #1160)
    const entering = !c.lane?.twin, len1 = first.path.length, meets = (o, m) => !!o.conn || o.path.length - o.s < c.path.length - c.s + m + 2 * (c.half + o.half);
    const come = entering && first.twin && this._onTwin(first, c, true, second && !second.twin ? (o) => meets(o, len1) : null);
    if (come) return come;
    if (!second?.twin || (!first.twin && len1 >= 2 * c.half + 8)) return null;
    const there = this._onTwin(second, c);
    if (there) return there;
    const far = entering && this._onTwin(second, c, true);
    // At a short approach the car may already be committed by the time it sees the
    // far section (6.7 m at 10 m/s). Only choose early if opposing traffic is there,
    // and keep a turn onto a side street free.
    if (!far && (first.twin || len1 >= 2 * c.half + 8)) return null;
    if (c.turnAhead?.from !== second) {
      const outs = this.nextLanes(second);
      if (!far && !outs.some((o) => o.twin && this._onTwin(o, c, entering))) return null;
      const forced = outs.length === 1;
      c.turnAhead = { from: second, to: forced ? outs[0] : this._nextOf(c, second), forced };
    }
    const last = c.turnAhead.to;
    const met = far && (last?.twin ? far : this._onTwin(second, c, true, (o) => meets(o, len1 + second.path.length)));
    if (met) return met;
    return last?.twin && this._onTwin(last, c, entering);
  }

  // the city's path from lane a to lane b (its out { to, i, list }) as a connector's path, from p0 (a's end) to p1 (b's
  // start): the file's cubic by its two handles (dm from the two ends); a file without them, tangent to both lanes a third
  // of the chord long (the old connector's curve). A path with knots (led round an island or a kerb): the cubic pieces
  // from a's end through them to b's start, each knot's handles into it and out of it in dm, the file's two handles the
  // first piece's and the last's (src/cityOverlay.js draws them so)
  _cityConnector(a, out, p0, p1) {
    const P = out.list, i = out.i, A = [p0.x, p0.y], B = [p1.x, p1.y];
    let c1, c2;
    if (P.c) { c1 = [A[0] + P.c[5 * i] / 10, A[1] + P.c[5 * i + 1] / 10]; c2 = [B[0] + P.c[5 * i + 2] / 10, B[1] + P.c[5 * i + 3] / 10]; }
    else {
      const d = Math.hypot(B[0] - A[0], B[1] - A[1]) / 3;
      c1 = [A[0] + p0.hx * d, A[1] + p0.hy * d]; c2 = [B[0] - p1.hx * d, B[1] - p1.hy * d];
    }
    const kn = P.c && this.cityKnots?.get(P)?.get(i);
    if (!kn) return new Path(curvePoints(A, c1, c2, B));
    const pts = [];
    let s = A, h = c1;
    for (let j = 1; j + 5 < kn.length; j += 6) {
      const q = [kn[j] / 100, kn[j + 1] / 100];
      pts.push(...curvePoints(s, h, [q[0] - kn[j + 2] / 10, q[1] - kn[j + 3] / 10], q).slice(pts.length ? 1 : 0));
      s = q; h = [q[0] + kn[j + 4] / 10, q[1] + kn[j + 5] / 10];
    }
    pts.push(...curvePoints(s, h, c2, B).slice(1));
    return new Path(pts);
  }

  // whether a connector passes within a car's width of the last (end) or first 5 m of a lane, where a
  // car stands waiting at the junction or has just left it
  // (kept by the two themselves first, _pair, then by the key of their ids, made once a pair: a string joined at every
  // look is garbage, #1481)
  _nearLaneEnd(conn, lane, end) {
    const kept = this._pair(end ? '_endsOf' : '_startsOf', this.conflicts, conn);
    let hit = kept.get(lane);
    if (hit === undefined) kept.set(lane, (hit = this._nearLaneEndOf(conn, lane, end)));
    return hit;
  }
  // what is kept of `a` and others under `name`, for as long as `store` (this.connectors, this.conflicts) is the one it
  // was read from
  _pair(name, store, a) {
    let P = this[name];
    if (!P || P.store !== store) P = this[name] = { store, by: new Map() };
    let m = P.by.get(a);
    if (!m) P.by.set(a, (m = new Map()));
    return m;
  }
  _nearLaneEndOf(conn, lane, end) {
    const key = `${conn.id}|${lane.id}|${end ? 1 : 0}`;
    if (this.conflicts.has(key)) return this.conflicts.get(key);
    const L = lane.path.length, pts = [];
    for (let s = end ? Math.max(0, L - 5) : 0; s <= (end ? L : Math.min(L, 5)); s += 1) { const q = lane.path.at(s); pts.push([q.x, q.y]); }
    let hit = false;
    for (const a of conn.path.p) {
      for (const b of pts) if (Math.hypot(a[0] - b[0], a[1] - b[1]) < 2.4) { hit = true; break; }
      if (hit) break;
    }
    this.conflicts.set(key, hit);
    return hit;
  }

  // whether (x, y) lies in a car lane (within 1.6 m of a lane's centre line)
  inLane(x, y, radius = LANE_RADIUS) { return this._inGrid(this.laneGrid, x, y, radius); }

  // whether (x, y) lies on a junction's connector a car has taken (within 1.6 m of its line): the lanes end at a junction's
  // mouth, and a car standing on its way through (behind another, for a tram) stood on the footways crossing the junction
  // there, where a walker's next step was in no lane: the walkers walked through it, at Karlovy lázně 24 times on city 17
  // seed 2 (the batch of 25 December, #733)
  inConnector(x, y, radius = LANE_RADIUS) { return !!this.connGrid && this._inGrid(this.connGrid, x, y, radius); }

  // whether p lies where a car's body passes, on a lane or on a junction's connector
  _inWay(p) { return this.inLane(p.x, p.y, CAR_WAY) || this.inConnector(p.x, p.y, CAR_WAY); }

  _inGrid(grid, x, y, radius) {
    const xmax = Math.floor((x + radius) / 4), ymin = Math.floor((y - radius) / 4), ymax = Math.floor((y + radius) / 4);
    for (let i = Math.floor((x - radius) / 4); i <= xmax; i++) for (let j = ymin; j <= ymax; j++) {
      const cell = grid.get(i * 100003 + j);
      if (!cell) continue;
      for (let k = 0; k < cell.length; k++) { const q = cell[k]; if (Math.abs(q[0] - x) < radius && Math.abs(q[1] - y) < radius && hyp(q[0] - x, q[1] - y) < radius) return true; }
    }
    return false;
  }

  // lanes a car on lane `a` may take at the junction it drives to: another road, no U-turn, not
  // against a one-way street (those have no lane in that direction)
  // (on the city's lanes: those the file's paths lead to, in its order, #1190)
  nextLanes(a) {
    if (a.outs) return a.outs.map((o) => o.to);
    const here = a.path.at(a.path.length);
    return (this.lanesFrom.get(a.to) || []).filter((b) => {
      if (b.road === a.road) return false;
      const q = b.path.at(0);
      return q.hx * here.hx + q.hy * here.hy > -0.6;
    });
  }

  // the lane car c takes at the end of lane a: towards the way it chose (#1508), else the rule's below
  _nextOf(c, a) {
    const b = this.turns ? this.turns.next(c, a) : undefined;
    return b === undefined ? this._chooseNext(a) : b;
  }
  _chooseNext(a) {
    const here = a.path.at(a.path.length);
    let best = null, bestScore = -Infinity;
    for (const b of this.nextLanes(a)) {
      const q = b.path.at(0);
      const score = q.hx * here.hx + q.hy * here.hy + this.rand() * 0.8 + (b.sel === a.sel ? 0.1 : 0); // 1 = straight on
      if (score > bestScore) { best = b; bestScore = score; }
    }
    return best;
  }

  // Beyond the planned way, follow only forced continuations to a stop line. A junction can
  // have several unlit pieces shorter than braking distance (line 17, seed 2, #367). Looking
  // for a light must not draw a random turn. Stop at a fork or a path that makes no progress.
  _lightAhead(lane, off, limit, car) {
    while (off < limit) {
      if (lane.light) {
        const d = off + lane.path.length - lane.light.back;
        return d < limit ? { lane, d } : null;
      }
      if (off + lane.path.length >= limit) break;
      const outs = lane.outs || this.nextLanes(lane);
      const next = car?.turnAhead?.from === lane ? car.turnAhead.to : outs.length === 1 ? (lane.outs ? outs[0].to : outs[0]) : null;
      if (!next) break;
      const d = off + lane.path.length + (this.connector(lane, next)?.path.length || 0);
      if (d <= off) break;
      off = d; lane = next;
    }
    return null;
  }

  // the connector from the end of lane a to the start of lane b (cubic Hermite with the lanes'
  // tangents; on the city's lanes the file's curve, #1190), or null where they already touch
  connector(a, b) {
    const kept = this._pair('_conns', this.connectors, a);
    let c = kept.get(b);
    if (c === undefined) kept.set(b, (c = this._connectorOf(a, b)));
    return c;
  }
  _connectorOf(a, b) {
    const key = `${a.id}>${b.id}`;
    if (this.connectors.has(key)) return this.connectors.get(key);
    const p0 = a.path.at(a.path.length), p1 = b.path.at(0);
    const d = Math.hypot(p1.x - p0.x, p1.y - p0.y);
    let c = null;
    if (a.outs) {
      const out = a.outs.find((o) => o.to === b), path = out && d >= 1 ? this._cityConnector(a, out, p0, p1) : null;
      if (path) c = { id: key, from: a, to: b, at: a.to, path };
    } else if (d >= 1) {
      const pts = [], n = Math.max(3, Math.ceil(d / 1.2));
      for (let i = 0; i <= n; i++) {
        const t = i / n, t2 = t * t, t3 = t2 * t;
        const h00 = 2 * t3 - 3 * t2 + 1, h10 = t3 - 2 * t2 + t, h01 = -2 * t3 + 3 * t2, h11 = t3 - t2;
        pts.push([h00 * p0.x + h10 * d * p0.hx + h01 * p1.x + h11 * d * p1.hx, h00 * p0.y + h10 * d * p0.hy + h01 * p1.y + h11 * d * p1.hy]);
      }
      c = { id: key, from: a, to: b, at: a.to, path: new Path(pts) };
    }
    if (c) {
      c.path.levs = [a.path.lev, b.path.lev]; // (the levels it joins: _theirCrossings)
      // its surface: the two lanes' surfaces, blended along it (they meet at a bridge end)
      const ha = a.road.hf, hb = b.road.hf;
      c.hf = ha === hb || !(a.road.b || b.road.b || a.road.dk || b.road.dk) ? ha : (x, y) => {
        const t = Math.max(0, Math.min(1, ((x - p0.x) * (p1.x - p0.x) + (y - p0.y) * (p1.y - p0.y)) / (d * d)));
        return ha(x, y) * (1 - t) + hb(x, y) * t;
      };
      c.path.hf = c.hf;
      // (its points every 2 m, for a walker that steps where a car stands in it: inConnector)
      for (let s = 0; s <= c.path.length + 1; s += 2) {
        const q = c.path.at(Math.min(s, c.path.length)), k = Math.floor(q.x / 4) * 100003 + Math.floor(q.y / 4);
        const G = (this.connGrid ??= new Map());
        if (!G.has(k)) G.set(k, []);
        G.get(k).push([q.x, q.y]);
      }
    }
    this.connectors.set(key, c);
    return c;
  }

  // two connectors through one junction that cross or come closer than a car is wide (cars from
  // the same lane follow each other instead)
  _conflict(c1, c2) {
    if (!c1 || !c2 || c1 === c2 || c1.from === c2.from) return false;
    const kept = this._pair('_meets', this.conflicts, c1);
    let hit = kept.get(c2);
    if (hit === undefined) kept.set(c2, (hit = this._conflictOf(c1, c2)));
    return hit;
  }
  _conflictOf(c1, c2) {
    const key = c1.id < c2.id ? `${c1.id}|${c2.id}` : `${c2.id}|${c1.id}`;
    if (this.conflicts.has(key)) return this.conflicts.get(key);
    let hit = c1.to === c2.to; // merging into the same lane
    for (const a of c1.path.p) {
      if (hit) break;
      for (const b of c2.path.p) if (Math.hypot(a[0] - b[0], a[1] - b[1]) < 2.4) { hit = true; break; }
    }
    this.conflicts.set(key, hit);
    return hit;
  }

  // The point the traffic lives round (#722): our tram's front, whatever the camera shows. Cars and walkers appear in a
  // ring round it and go to sleep by their distance from it. Before, the camera's place: the cab and the chase view, or
  // a free camera, gave different runs of one seed, and the benches put the camera at the cab to get this point.
  focus() {
    const p = this.route.at(this.game.tram.s);
    return [p.x, p.y];
  }

  // One step of the traffic. `focus`: the focus where the step began, taken before the game's step (the page and the
  // benches do: they set the camera at the cab before it, and a focus after it, 0.3 m on at 10 m/s, gave another run of
  // the seed). Every step leaves the cars posed and the walkers at their heights (#228: before, only a step that was
  // drawn did, and a car's height for its level tests was its mesh's, stale after a step that was not).
  update(dt, focus = this.focus(), carDt = dt, walkDt = dt) {
    const tram = this.game.tram;
    const [cx, cy] = focus;
    this._routeMade();
    this._carsOnTracks();
    if (carDt !== null) this._updateRoadCars(carDt, cx, cy);
    if (walkDt !== null) this._updateWalkers(walkDt, cx, cy);
    this._updateAhead(dt, tram);
    this._updateOncoming(dt, tram);
    this._wireLoads(dt);
    this._noteWaits(dt);
    this._tramCircles(dt);
    this._giveUp(cx, cy);
  }

  // (our route made again, the free ride's at each switch thrown, #1193: what was found along the one before, in its s,
  // is found again along the new one: the paths' places, the bodies over them, the stop lanes' spans)
  _routeMade() {
    const gr = this.route.graphRoute ?? null;
    if (gr === this._gr) return;
    if (this._gr !== undefined) { this.routeEpoch = (this.routeEpoch || 0) + 1; this._bodies = null; this._waitBacks = null; this._stopAreas = null; }
    this._gr = gr;
  }

  // Circles of cars waiting for each other (#560), one graph over what each car sees now, the car it followed and what
  // held it in the last step: of each circle of cars only (up to 12), one goes, passing the others of it
  // (returned: that car -> the circle's cars). It replaces three walks: what the cars saw (three cars in a junction each
  // waited for the next, line 9 s 13284), the car ahead through what they saw (line 17 s 21178), and holds at a junction
  // (line 17 seed 5 s 17693, #607). Which one goes: of those a rule holds (a junction's, or a car crossing its way, not
  // the one in front of it on its way), else of all, the one with none of the circle coming from its right (the car on
  // the right goes first, #560); of several, or where each has one there
  // (every arm taken), the one that has stood longest; then the lower id. Counted once a spell (5 s) by class:
  // this.circlesLetGo.rules (every car held by a rule), followers (none), tangled.
  _letGo(live) {
    const clock = this.game.clock;
    this._letGoAt ||= new Map();
    if (this._letGoAt.size) for (const [k, t] of this._letGoAt) if (clock - t > 5) this._letGoAt.delete(k);
    if (!anyCircle(live, carWaits, 3)) return NO_ONE; // (most steps: nothing made to find it so, #1481)
    const goes = new Map();
    const next = (c) => [c.seen?.car, c.lead, c.waitFor].filter((o) => o && o.kind === 'road' && o.active);
    for (const ring of circles(live, next)) {
      if (ring.length > 12) continue; // (the road is full: nobody is forced through)
      const set = new Set(ring);
      const onWay = (c, o) => this._seq(c).some(([path]) => path === o.path);
      const byRule = (c) => (c.why === 'junction' && set.has(c.waitFor)) || (set.has(c.seen?.car) && !onWay(c, c.seen.car));
      // (not one held off the tracks for want of room past them: it would stand on them, and it stays held, so another of
      // the circle goes; line 23 s 326, seed 80: one let go so crept into the band for 54 s, #602)
      const able = ring.filter((c) => !c.keepClear);
      if (!able.length) continue;
      const ruled = able.filter(byRule), cand = ruled.length ? ruled : able;
      const pose = new Map(ring.map((c) => [c, c.path.at(c.s)]));
      const clear = cand.filter((c) => !ring.some((o) => o !== c && fromRight(pose.get(c), pose.get(o))));
      const stood = (c) => c.stood || 0;
      const go = (clear.length ? clear : cand).reduce((a, b) => (stood(b) > stood(a) || (stood(b) === stood(a) && b.id < a.id) ? b : a));
      goes.set(go, set);
      go.letGoAt = clock; // (when it last went so: the checks read it)
      const key = ring.map((c) => c.id).join('>');
      if (!this._letGoAt.has(key)) {
        const held = ruled.length + ring.length - able.length; // (one held off the tracks is held by a rule)
        const cls = held === ring.length ? 'rules' : held ? 'tangled' : 'followers';
        this.circlesLetGo ||= {};
        this.circlesLetGo[cls] = (this.circlesLetGo[cls] || 0) + 1;
      }
      this._letGoAt.set(key, clock);
    }
    return goes;
  }

  // Circles of waits through a tram, ours or an AI one (#560; before, a walk from a car on our track, #154, and one from
  // each AI tram, #168): a tram stands for a car whose waits come back to it. A car cannot back off in this model, so
  // once the circle has stood TRAM_CIRCLE s the same, every agent of it standing (no tram dwelling or leaving), the car
  // the tram waits for leaves (fades out, as at the edge of the traffic area), ours's first; never a car driven through
  // the tram. So too a tram whose waits run through cars into a circle of cars it is not of: the circle's car they reach
  // leaves (#733). A walker waiting at a kerb is one of a circle as a car is (#1160); it is a car that leaves.
  // Counted: this.cyclesBroken, game.trafficCycles (the stuck report).
  _tramCircles(dt) {
    // (and the timetable's trams on the city's page, #1193: a car crossing in front of two of them, each held by it, stood
    // for a body 0.6 m into its way, and the trams behind both stood for good; Spojovací from 7:00, seed 5)
    const ours = this.game.tram;
    // (most steps nothing waits in a circle, and none is timed: nothing is made to find it so, #1481. Every circle has a car or
    // a tram in it: a walker waits for one of them)
    if (!anyCircle(this.cars, waitsOf) && !anyCircle(this.ahead, waitsOf) && !anyCircle(this.oncoming, waitsOf) && !anyCircle(this._othersNow, waitsOf)) {
      if (!this._tramRings?.size) { this._tramRings ||= new Map(); return; } // (one timed goes on below: it may have a gap)
    }
    const trams = [ours, ...this.ahead, ...this.oncoming, ...this._othersNow].filter(Boolean);
    const cars = this.cars.filter((c) => c.kind === 'road' && c.active);
    // (the walkers waiting at a kerb are of the graph: a car across our track stood for a walker, who waited for a car
    // standing where its next step went, which waited for our tram, which waited for the first car; and a walker waiting
    // for our tram held the car it stood behind. Among trams and cars alone no circle was found, and our tram stood for
    // good: line 22 s 11379, seed 2, and s 8396, seed 5, #1160)
    const walkers = (this.slots || []).filter((w) => w && w.waitKerb && w.waitFor);
    const walks = (a) => a.walk !== undefined;
    const standing = (a) => (walks(a) ? !!a.waitKerb : a.kind === 'road' ? (a.vNow ?? 0) < STAND_V : (a.v ?? 0) < STAND_V && !(a.dwell > 0) && !a.leaving);
    const name = (a) => (a === ours ? 'our tram' : `${a.kind === 'road' ? 'car' : 'tram'}${a.id}`);
    // (a circle's name: its trams and cars; the walkers at the kerb come and go, one taking the other's place, #1160)
    const keyOf = (as) => as.filter((a) => !walks(a)).map(name).join('>');
    const now = new Map(), carRing = new Map();
    // (timed by the tram and whom it stands for, not by the circle's list: a car in it held by two or three cars at once is
    // noted behind the one and the other in turn, the list changed with each step, and the 30 s never ran: line 1 before
    // Vozovna Kobylisy, seed 44, two cars face to face in a street of one lane both ways, #1160. So each car of it has
    // stood as long, too)
    const timed = (t, ring, car, cycle) => {
      const key = this.switchedOff?.has('circleTimer') ? cycle : `${name(t)} behind ${name(t.waitFor)}`, before = this._tramRings?.get(key);
      now.set(key, { ring, car, cycle, t: before ? before.t + dt : 0, gap: 0 });
    };
    for (const ring of circles([...trams, ...cars, ...walkers])) {
      const t = ring.includes(ours) ? ours : ring.find((a) => trams.includes(a));
      if (!t) { for (const a of ring) carRing.set(a, ring); continue; }
      if (!ring.every(standing)) continue;
      const car = t.waitFor?.kind === 'road' && ring.includes(t.waitFor) ? t.waitFor : ring.find((a) => a.kind === 'road');
      if (!car) continue;
      timed(t, ring, car, keyOf(ring));
    }
    // (and a tram held by a circle of cars it is not of: its waits reach the circle through cars. Such a circle stood for good
    // where no car of it could clear the tracks, each halting 8 m short of the car it waited for; then the circle's car the
    // waits reach leaves, which lets the rest of it and the tram go on. #733: line 37 seed 4 at Spojovací on #1080's branch,
    // a car on our rails waited for one that waited for one held off the tracks for one held so by the car on our rails;
    // our tram stood at its first stop for good)
    for (const t of trams) {
      if (!standing(t)) continue;
      const chain = [t];
      let a = t.waitFor;
      while (a?.kind === 'road' && !carRing.has(a) && chain.length < 12) { chain.push(a); a = a.waitFor; }
      const ring = a && carRing.get(a);
      if (!ring || !chain.every(standing) || !ring.every(standing)) continue;
      timed(t, [...chain, ...ring], a, keyOf(chain) + ' | ' + keyOf(ring));
    }
    for (const [key, e] of this._tramRings || now) {
      if (!now.has(key) && (e.gap += dt) < CIRCLE_GAP) now.set(key, e);
    }
    this._tramRings = now;
    for (const [key, e] of now) {
      if (e.t <= TRAM_CIRCLE || e.gap || !e.car.active || e.ring.some((a) => a.stood < TRAM_CIRCLE && !walks(a))) continue;
      e.car.active = false; now.delete(key);
      this.cyclesBroken = (this.cyclesBroken || 0) + 1;
      const event = { clock: this.game.clock, car: e.car.id, cycle: e.cycle, reasons: e.ring.map((x) => whyOf(x, ours)) };
      (this.game.trafficCycles ||= []).push(event);
      if (this.game.trafficCycles.length > 20) this.game.trafficCycles.shift();
      console.debug('waiting circle through a tram', event);
    }
  }

  // the last net: a car standing GIVE_UP s, no red light holding it, more than GIVE_UP_FAR m from the focus, is taken
  // off (fades out); this.givenUp counts them and this.gaveUp keeps the last 20 (a rule's bug still shows in the checks)
  _giveUp(cx, cy) {
    for (const c of this.cars) {
      if (!c.active || c.kind !== 'road' || (c.stood || 0) < GIVE_UP || c.why === 'light') continue;
      const p = c.path.at(c.s);
      if (Math.hypot(p.x - cx, p.y - cy) <= GIVE_UP_FAR) continue;
      c.active = false;
      this.givenUp = (this.givenUp || 0) + 1;
      (this.gaveUp ||= []).push({ clock: Math.round(this.game.clock), car: c.id, why: c.why ?? null, x: Math.round(p.x), y: Math.round(p.y) });
      if (this.gaveUp.length > 20) this.gaveUp.shift();
    }
  }

  // The waits-for graph after a step (#560, src/waits.js). Our tram, standing, waits for what stands nearest before it
  // within 30 m: a car on our track or on a crossing of it, an AI tram ahead (else for no one: a signal, a stop). Then:
  // - this.waitCircles: each circle once while it lasts, with its members, their holds and their class: 'rules' (cars
  //   held by junction or tram rules only), 'followers' (cars behind each other only) or 'tangled' (both, or a tram
  //   or a walker in it);
  // - this.longChains: each head of a standing chain once it has stood LONG_CHAIN s at its head, with its kind and why
  //   (a walker crossing, a red light, a stop...); the checks count both by kind.
  _noteWaits(dt) {
    const g = this.game, ours = g.tram, clock = g.clock;
    ours.waitFor = null; ours.why = null;
    if ((ours.v ?? 0) < STAND_V) {
      let best = g.tramWait?.() ?? null;
      for (const list of [g.carsOnTrack, g.carsCrossing]) {
        for (const o of list || []) { const d = o.s - ours.s; if (d > -1 && d < 30 && (!best || d < best.d)) best = { d, a: o.car }; }
      }
      for (const t of this.ahead) { const d = t.s - t.length - ours.s; if (d > -1 && d < 30 && (!best || d < best.d)) best = { d, a: t }; }
      // (and at a single track's red, for the oncoming tram on it or let onto it: a car facing our tram on the single
      // track, on a lane along its rails, held that tram, which held the track, and our tram stood for good; with the wait
      // named, the circles through a tram take the car off, line 22 s 8287, seed 1, #1190)
      if (!best) {
        for (const G of g.gauntlets || []) {
          const d = G.sig.s - ours.s;
          if (d < -1 || d > 30 || G.sig.state !== 'stop') continue;
          const t = this.oncoming.find((o) => (o.s > G.b0 && o.s - o.length < G.b1) || (G.state === 'theirs' && o.s <= G.b0 && G.b0 - o.s < 150));
          if (t) { best = { d, a: t }; break; }
        }
      }
      if (best) { ours.waitFor = best.a; ours.why = best.a.kind === 'road' ? 'car' : 'tram'; } else ours.why = g.pilot?.stopWhy ?? null;
    }
    const agents = this._agents ||= [], slots = this.slots; // (the step's own list, written again)
    let n = 0;
    agents[n++] = ours;
    for (let i = 0; i < this.cars.length; i++) { const c = this.cars[i]; if (c.kind === 'road' && c.active) agents[n++] = c; }
    for (const t of this.ahead) agents[n++] = t;
    for (const t of this.oncoming) agents[n++] = t;
    const n0 = n;
    if (slots) for (let i = 0; i < slots.length; i++) if (slots[i]) agents[n++] = slots[i];
    if (agents.length > n) agents.length = n;
    const name = (a) => { const k = kindOf(a, ours); return k === 'car' ? `car${a.id}` : k === 'walker' ? `walker${this.slots.indexOf(a)}` : k === 'tram' ? `tram${a.id}` : k; };
    // circles, each once while it lasts (and for 5 s after: one the walks broke for a step formed again, 12 times in 2 s)
    this.waitCircles ||= [];
    this._rings ||= new Map();
    const found = circles(agents), rings = found.length ? new Map() : NO_ONE;
    for (const ring of found) rings.set(ring.map(name).join('>'), ring);
    if (this._rings.size) for (const [k, t] of this._rings) if (!rings.has(k) && clock - t > 5) this._rings.delete(k);
    if (rings.size) for (const [k, ring] of rings) {
      const listed = this._rings.has(k);
      this._rings.set(k, clock);
      if (listed) continue;
      const holds = ring.map((a) => whyOf(a, ours));
      const cars = ring.every((a) => kindOf(a, ours) === 'car');
      const cls = !cars ? 'tangled' : holds.every((h) => h === 'junction' || h === 'tram') ? 'rules' : holds.every((h) => h === 'lead') ? 'followers' : 'tangled';
      this.waitCircles.push({ clock: Math.round(clock), circle: k, holds, class: cls });
      if (this.waitCircles.length > 50) this.waitCircles.shift();
      this.waitCircleCount = this.waitCircleCount || {};
      this.waitCircleCount[cls] = (this.waitCircleCount[cls] || 0) + 1;
    }
    // the heads of the chains of agents standing LONG_CHAIN s or more (an agent standing for no one heads its own), each
    // listed once while it heads one: who holds them (walkers taking turns in front of one car are each a head)
    let now = NO_ONE;
    // (the walkers are last of the agents, n0 on, and in a loop of their own: read in one with the cars and the trams,
    // each one's speed was a number made anew, #1481)
    for (let i = n0; i < n; i++) { const w = agents[i]; w.stood = w.waitKerb || w.leave || (w.v ?? 0) < STAND_V ? (w.stood || 0) + dt : 0; }
    for (let i = 0; i < n; i++) {
      const a = agents[i];
      if (i < n0) a.stood = speedOf(a, ours) < STAND_V ? (a.stood || 0) + dt : 0;
      else if (!a.waitFor) continue;
      // (a car held KERB_TURN s by walkers in front of it is let go by those at the kerb until it drives on: once the ones
      // before it were across, it saw none, and the next stepped out, _carLetGo, #683. Held, not stood: it crept on in
      // each gap, line 22 s 8397, seed 3)
      if (a.kind === 'road') {
        const v = a.vNow ?? 0;
        if (v >= KERB_GO) a.walkHeld = 0;
        else if (a.seen?.walker) a.walkHeld = (a.walkHeld || 0) + dt;
        a.kerbTurn = (a.walkHeld || 0) >= KERB_TURN;
      }
      if (a.stood < LONG_CHAIN || !a.waitFor) continue; // (one standing for no one, at a red light or a stop, is no chain)
      const h = chainHead(a, ours);
      if (h.circle) continue; // (a circle has no head: counted above)
      // (a head moving, or a car nothing holds any more, is a queue clearing, each of its cars the head in turn as it
      // starts: not a head that holds it; a walker holds one while walking, round a ring of walks in front of a car, #496)
      if (h.kind !== 'walker' && (speedOf(h.head, ours) >= STAND_V || (h.kind === 'car' && !h.why))) continue;
      const e = now.get(h.head);
      if (now === NO_ONE) now = new Map();
      if (!e || e.length < h.length) now.set(h.head, h);
    }
    // (a head stays listed until it has headed none for 5 s: walkers taking turns in front of a car came back to it)
    this._heads ||= new Map();
    if (this._heads.size) for (const [k, t] of this._heads) if (!now.has(k) && clock - t > 5) this._heads.delete(k);
    this.longChains ||= [];
    if (now.size) for (const [head, h] of now) {
      const listed = this._heads.has(head);
      this._heads.set(head, clock);
      if (listed) continue;
      const kind = h.kind === 'car' && h.why === 'light' ? 'light' : h.kind;
      this.longChains.push({ clock: Math.round(clock), head: name(head), kind, why: h.why, length: h.length });
      if (this.longChains.length > 50) this.longChains.shift();
      this.longChainCount = this.longChainCount || {};
      this.longChainCount[kind] = (this.longChainCount[kind] || 0) + 1;
    }
  }

  // The level lowered while the ride goes on (src/trafficAuto.js): no more come in than the new level's count; those
  // on the street drive and walk on until they leave. Lower only: the slots and the views were made for the first
  // level's caps. True when it changed.
  lowerLevel(name) {
    const L = TRAFFIC_LEVELS[name];
    if (!L || L.cars >= this.level.cars) return false;
    this.level = L; this.counted = null;
    return true;
  }

  // How many cars and walkers the level puts round (cx, cy): its density times the lane-km and the footway km within
  // REACH (the index's entries, each the 20 m of its road or walk from it: a road's times its lanes), each up to its cap. Counted
  // again every COUNT_EVERY s of the game's clock, and wherever the focus has moved 50 m since (a scene's teleport).
  // this.counted: the last count { laneKm, walkKm, cars, walkers } (window.traffic; the checks read it).
  _density(cx, cy) {
    const k = this.counted, now = this.game.clock ?? 0;
    if (k && now - k.at < COUNT_EVERY && Math.abs(cx - k.x) + Math.abs(cy - k.y) < 50) return k;
    let lanes = 0, walks = 0;
    const c = this.cell, r2 = REACH * REACH, n = Math.ceil(REACH / c);
    const i0 = Math.floor(cx / c), j0 = Math.floor(cy / c);
    for (let i = i0 - n; i <= i0 + n; i++) {
      for (let j = j0 - n; j <= j0 + n; j++) {
        for (const [w, s] of (this.foot && this.foot.cellAt(i, j)) || []) {
          if (w.under || w.plat) continue;
          const p = w.path.at(s, PB);
          if ((p.x - cx) ** 2 + (p.y - cy) ** 2 <= r2) walks += Math.min(20, w.path.length - s);
        }
        const arr = this.index.get(`${i},${j}`);
        if (!arr) continue;
        for (const [kind, at, s] of arr) {
          if (kind === 'w' && this.foot) continue; // (the tiles' footways: below)
          const P = kind === 'r' ? this.roads[at].path : this.walks[at]?.path;
          if (!P) continue;
          const p = P.at(s, PB);
          if ((p.x - cx) ** 2 + (p.y - cy) ** 2 > r2) continue;
          // (each entry its 20 m, or what is left of the way past it)
          const m = Math.min(20, P.length - s);
          if (kind === 'r') lanes += (this.roads[at].lanes?.length || 0) * m; else walks += m;
        }
      }
    }
    const L = this.level, laneKm = lanes / 1000, walkKm = walks / 1000;
    this.counted = { at: now, x: cx, y: cy, laneKm, walkKm,
      cars: Math.min(L.carCap, Math.round(L.cars * laneKm)), walkers: Math.min(L.walkerCap, Math.round(L.walkers * walkKm)) };
    return this.counted;
  }

  // a car slot (reused once its car has faded out); its model, one of ten looks, drawn from the run's stream when the
  // slot is made, as when the slot was the car's mesh (the seeded runs stay as they were)
  _carSlot() {
    let c = this.cars.find((x) => !x.active && x.alpha <= 0);
    if (!c && this.cars.length < this.carCap + FADING) {
      this.cars.push(c = newCar(Math.floor(this.rand() * 10)));
    }
    return c || null;
  }

  // A car's identity: its id (unique: the priority tie-breaks use it), the next one unless given (a scene's car,
  // tools/bench/scenes.js), and from it the driver's boldness and the car's type (#250)
  _identify(c, id = (this.nextCarId = (this.nextCarId || 0) + 1)) {
    c.id = id;
    // one driver in eight crosses the tram's track with a small margin (from the id, not this.rand:
    // the seeded traffic runs stay comparable)
    c.bold = ((c.id * 2654435761) >>> 0) % 8 === 0;
    // Its type (#250) also fixes the mirror clearance used beside trams.
    c.type = carTypeOf(c.id);
    c.half = c.type.length / 2;
    c.halfW = c.type.width / 2;
  }

  _fade(c, dt) {
    const target = c.active ? 1 : 0;
    if (c.alpha === target) return;
    c.alpha = Math.max(0, Math.min(1, c.alpha + (target ? dt : -dt) / FADE));
  }

  // speed change with car-like acceleration (2 m/s2) and braking (up to 5 m/s2)
  _approach(v, vt, dt) {
    return vt > v ? Math.min(vt, v + 2 * dt) : Math.max(vt, v - CAR_BRAKE * dt);
  }

  // where a car stands: c.pose { x, y, hx, hy, hf, z, pitch, roll, n } on the surface hf (ground level without one); one
  // object a slot, written again where it moves, n one more each time (the drawing reads by it whether to pose the model)
  _poseCar(c, x, y, hx, hy, hf) {
    // a car standing still keeps its pose (the pose asks the ground height at several points)
    const last = c.pose;
    if (last && last.x === x && last.y === y && last.hx === hx && last.hy === hy && last.hf === hf) return;
    const p = (c.pose ||= { x: 0, y: 0, hx: 0, hy: 0, hf: null, z: 0, pitch: 0, roll: 0, n: 0 });
    p.x = x; p.y = y; p.hx = hx; p.hy = hy; p.hf = hf; p.n++;
    carPose(hf || ((u, v) => this.ground.surface(u, v)), x, y, hx, hy, c.type.wheelbase / 2, c.type.track / 2, p);
  }

  // Cars on the lane graph: along a lane, through a junction on a connector, on along the next
  // lane. They keep their distance to the car ahead (also across the junction), give way at
  // junctions to cars on crossing connectors (the nearest first) and to the tram where the road
  // crosses its track, and roll on while fading out where the data ends.
  _updateRoadCars(dt, cx, cy) {
    const obstacles = this._pathObstacles(); // refresh the timetable trams before choosing where a car appears
    const all = this.cars, cars = (this._carsNow ||= []), live = (this._liveNow ||= []); // (the step's own lists, #1481)
    let nCars = 0, nLive = 0;
    for (let i = 0; i < all.length; i++) {
      const c = all[i];
      if (c.kind !== 'road' || !(c.active || c.alpha > 0)) continue;
      cars[nCars++] = c;
      if (c.active) {
        // A newly accepted car joins the live list on the following step.
        // Assign its id before looking up the next candidate's dimensions.
        if (c.id === undefined) this._identify(c);
        nLive++;
      }
    }
    if (cars.length > nCars) cars.length = nCars;
    // (as many as the lane-km round the focus hold at the level's density, up to its cap; the more are missing, the more
    // often one is tried: High's 200 came in within a minute, not four. One draw a step, whether or not one is missing:
    // the stream's other draws stay where they were, as the scenes' AI trams' dwells)
    const want = this._density(cx, cy).cars, short = want - nLive, roll = this.rand();
    if (short > 0 && roll < dt * 4 * Math.max(1, short / 20)) {
      const near = this._ringIndex(cx, cy, 'r', 60, 360);
      if (near) {
        const [, k, s0] = near;
        const r = this.roads[k];
        const lane = r.lanes[Math.floor(this.rand() * r.lanes.length)];
        if (lane) {
          // (on the city's lanes: the lane's own m at the place s0 m along its edge, #1190)
          const s = Math.max(0, Math.min(lane.path.length, lane.sOf ? lane.sOf(s0) : (lane.dir > 0 ? s0 : r.path.length - s0) - lane.trim));
          // (not within 50 m of a stop line that is not green: it came in at speed and ran the red)
          // (from the stop line, which can be up to 40 m before the lane's end: a car spawned 10 m before a
          // red line at 11.5 m/s, line 17 seed 5)
          // (nor within 50 m of one on a lane that follows: a short lane in a junction's mouth carries its
          // light at its start; a car spawned 16 m before such a red line at 11.2 m/s, line 9 s 15074, seed 3)
          const redAt = (l, d) => l.light && this.lightAspect(l.light) !== 'green' && d + l.path.length - l.light.back < 50;
          // (and on the lane after a short unlit one: the city's lanes are cut at every node, #1190)
          const via = (a, d) => this.nextLanes(a).some((b) => {
            const e = d + a.path.length + (this.connector(a, b)?.path.length || 0);
            return redAt(b, e) || (!b.light && b.path.length < 45 && e < 50 && this.nextLanes(b).some((b2) => {
              const light = this._lightAhead(b2, e + b.path.length + (this.connector(b, b2)?.path.length || 0), 50);
              return light && this.lightAspect(light.lane.light) !== 'green';
            }));
          });
          const redNear = redAt(lane, -s) || via(lane, -s);
          // (and at least 50 m from the focus itself, the tram's front: the ring's point picks an index cell, and a
          // cell can reach it; a car came in at 8 m/s 6 m before the track with the tram 4 m off, line 17 s 19919)
          const sp = lane.path.at(s), close = Math.hypot(sp.x - cx, sp.y - cy) < 50;
          // (nor on a lane used both ways with a car on it the other way, #1190)
          // (nor where it could not give way at a place on the tracks with a tram there or coming, _spawnXing)
          const c = redNear || close || cars.some((o) => o.active && o.path === lane.path && Math.abs(o.s - s) < 12) || (lane.twin && this._onTwin(lane, null, true))
            || this._spawnXing(lane, s) ? null : this._carSlot();
          if (c) Object.assign(c, { id: undefined, active: true, kind: 'road', lane, road: r, dir: lane.dir, conn: null, next: undefined, next2: undefined, next2From: null, turnAhead: null, lightGo: null, lightHold: null, lead: null, path: lane.path, s, d: 0, change: null, changedAt: undefined, want: null, v: 7 + this.rand() * 6, vNow: null, coast: null, hitTram: false, z: undefined, seen: null, why: null, waitFor: null, atLight: null, stood: 0 });
        }
      }
    }
    const tram = this.game.tram;
    nLive = 0;
    for (let i = 0; i < nCars; i++) if (cars[i].active) live[nLive++] = cars[i];
    if (live.length > nLive) live.length = nLive;
    // (every pass below goes by the cars' ids, not by their slots: the order the slots stand in decides nothing, the
    // draws for their next lanes included, #566)
    cars.sort(byId);
    live.sort(byId);
    for (let i = 0; i < live.length; i++) {
      const c = live[i];
      c.toEnd = c.conn ? 0 : c.path.length - c.s;
      // the next lane is chosen ahead of time, so the following distance can look across the junction
      if (this.turns) this.turns.step(c);
      if (!c.conn && c.next === undefined && c.toEnd < 40) c.next = this._nextOf(c, c.lane);
      c.plan = !c.conn && c.next ? this.connector(c.lane, c.next) : null;
    }
    // the other cars as obstacles too (beyond following in one lane: turning across, waiting in
    // the mouth of a junction, lanes that touch)
    for (let i = 0; i < live.length; i++) {
      const o = live[i], p = this.carPoint(o, PA), b = this._box(obstacles), hx = p.hx, hy = p.hy, v = o.vNow ?? 0;
      b.x = p.x; b.y = p.y; b.z = o.z ?? NaN; b.hx = hx; b.hy = hy; b.l = o.half; b.w = o.halfW; b.vx = hx * v; b.vy = hy * v;
      b.what = undefined; b.car = o; b.walker = undefined; b.tram = undefined;
    }
    if (obstacles.length > this._nBoxes) obstacles.length = this._nBoxes;
    // first pass: what each car sees ahead; of a circle of cars waiting for each other, one goes (_letGo): it no longer
    // sees one of them crossing its way (two cars seeing each other on crossing paths both waited), nor follows one
    // (below), nor is held at a junction by one (_junctionHeld)
    if (this.trafficScan) this._scanObstacles(live, obstacles, dt);
    for (let i = 0; i < live.length; i++) {
      const c = live[i];
      c.seen = this._obstacleAhead(c, this._seq(c), this.trafficScan ? this._carLists[i] : obstacles);
    }
    const goes = (this._goes = this._letGo(live));
    // (each hold it passes only where that kind of wait closes the circle back to it, as the walk it replaced: what the
    // cars see, here; the cars followed, below; the waits at a junction, _junctionHeld. One of a circle closed by other
    // waits passing all of them drove into a car: 13 of the 14 overlaps over 0.5 m on line 37 seed 1, up to 2.5 m deep)
    if (goes.size) for (const [c, ring] of goes) if (ring.has(c.seen?.car) && !this._seq(c).some(([path]) => path === c.seen.car.path) && closes(c, c.seen.car, seenCar)) c.seen = null;
    const crossing = []; // cars on, or committed to, a crossing of our track (game.carsCrossing)
    // Each car plans from the state at the step's start: where the others stand and how fast they go, whom they followed
    // and what held them in the last step. None moves before all have planned, so which car the loop takes first decides
    // nothing (#566; before, a car planned after another saw it already moved, and its leader and its hold of this step).
    // (P: each car's plan, plans[i] of cars[i], kept in the slot's own place for the step: vt, whom it follows and waits for)
    const plans = (this._plans ||= []), ourTrams = [tram, ...this.ahead];
    for (const c of live) c.kcFor0 = c.keepClear ? c.kcFor : null; // (whom each was held off the tracks for, as the last step left it: _crossedBy)
    for (let ci = 0; ci < cars.length; ci++) {
      const c = cars[ci], P = (plans[ci] ||= { on: false, vt: 0, lead: null, why: null, waitFor: null, change: null, light: null });
      P.on = c.active; P.light = null;
      if (c.active) {
        const seq = this._seq(c), half = c.half, vc = c.vNow ?? 0;
        // Give way to the tram where the car's way crosses its track (U3: turning across in front of
        // it): the first crossing ahead within 45 m, on this path, through the junction or on the next
        // lane. The car waits with its front YIELD_GAP before the track while the tram's body stands on
        // the crossing, or while the tram is moving and would reach it before the car is across with a
        // margin (2.5 s; a bold driver, one in eight: 0.5 s). A tram standing clear of it (at a stop
        // before the junction) does not hold the cars: they go with their green (maintainer, 2026-10-23).
        // A car too close to stop is committed and crosses: the tram's driver sees it
        // (game.carsCrossing: the bell, braking). Not where the car is on another level.
        // (every crossing within 45 m, nearest first, not only the first one: where the route loops
        // around, a car path crosses it twice; the car went by the first, the tram far off there, and
        // met the tram at the second already on the track, line 17 s 21530)
        // (#602: a car yielding to oncoming trams stops before the opposite track too: both tracks, each with its trams, ours and the AI trams ahead of it on ours, the oncoming ones on the other;
        // and a car waits before the first track it reaches: tracks with no room for a car between them are crossed as one)
        let xGap = null, keepClear = false, kcFor = null, yieldAi = null, xAt = null;
        // (dC: the car's middle to where the band begins; a band entered on the path before, the next one starting
        // inside it, is one place with its entry there: a car turning into a lane along the track stood with its nose on
        // it, giving way at the second copy past the first's edge, and the tram hit it, line 17 s 9903, seed 1; at Újezd
        // a car waited "before" a connector already inside the band, its nose in the tram's body, #602)
        const xs0 = this._approachCrossings(c, seq), xs = this._othersNow.length ? this._theirCrossings(c, seq, xs0) : xs0;
        // the car ahead: on this path, else across the junction on the connector and the next lane
        let gap = null, vLead = 0, lead = null;
        for (let i = 0; i < live.length; i++) {
          const o = live[i], on = o.path;
          if (o === c) continue;
          for (let k = 0; k < seq.length; k++) {
            const path = seq[k][0];
            if (on !== path) continue;
            const d = seq[k][1] + o.s - o.half - half;
            if (d > -2 && (path !== c.path || o.s > c.s) && (gap === null || d < gap)) { gap = d; vLead = o.vNow ?? 0; lead = o; }
          }
        }
        // (the car ahead whatever a circle lets this one do: no circle sends a car onto the tracks without room past them,
        // below, #602)
        // (a car changing lane follows the car ahead on the lane it goes to, from where it is along it; the one on its own lane
        // only by its box, as what it sees, #1191)
        if (c.change) {
          const B = c.change.to, sB = B.sOf(this._mOf(c.lane, c.s));
          gap = null; lead = null; vLead = 0;
          for (const o of live) {
            if (o === c || o.path !== B.path || o.s <= sB) continue;
            const d = o.s - sB - o.half - c.half;
            if (gap === null || d < gap) { gap = d; vLead = o.vNow ?? 0; lead = o; }
          }
        }
        const gap0 = gap, lead0 = lead;
        // the one of a circle that goes does not follow a car of it (three cars at a junction: one on the connector
        // ahead of the next, who waited for the third, who overlapped the first; line 17 s 21178, the tram stuck
        // behind); what it sees still stops it
        if (lead && goes.get(c)?.has(lead) && closes(c, lead, seenOrLead)) { gap = null; lead = null; }
        // trams and walkers on the path ahead (shared lanes on the tracks, a tram stopped at a
        // stop, someone crossing): stop or follow behind
        const ob = c.seen;
        let gapFor = lead;
        // (whom it follows, for the waits-for graph: a walker too, #560: a chain behind a walker had no head)
        if (ob && (gap === null || ob.gap < gap)) { gap = ob.gap; vLead = ob.v; gapFor = ob.car || ob.tram || ob.walker || (ob.what === 'our tram' ? tram : null); }
        c.xing = null; // (our track's: the checks read it)
        for (let i = 0; i < xs.length; i++) if (xs[i].rt === this.route) { c.xing = xs[i]; break; }
        for (let xi = 0; xi < xs.length; xi++) {
          const x = xs[xi];
          // (not a place on another level, as the way's height where it comes nearest the track tells, not the car's height
          // now: line 9 s 11848, seed 1, a car on a lane at grade across our track read 8.7 m above it 20 m before, the
          // surface there taking the magistrála's viaduct over it, and drove into our tram's side at 11 m/s, #602)
          const zw = x.zWay ?? c.z, sl = x.zWay !== null && x.zWay !== undefined ? x.sLevel : x.sOurs;
          if (!x.trams && zw !== undefined && sl !== null && Math.abs(zw - this.ground.profile.height(sl)) > LEVEL_APART) continue;
          const ours = x.rt === this.route, dC = x.dC, sx = x.sx, v = vc, front = dC - half;
          // where it waits: its front YIELD_GAP before the first track of the group, or before this one when already past that
          const gFront = x.g.dC - c.half, wait = gFront > 0 ? gFront : front;
          // (a car already across the group's first track goes on over the rest: waiting before the next one it stood on the
          // one behind it, and a tram there waited for it; line 37 s 4714, seed 5: our tram, a car on our track waiting for an
          // oncoming tram, which waited for a car on its track, which waited for ours. It stops for a tram's body there, and for
          // a tram coming that would reach the place before the car is across it, with no margin: line 17 s 9950, seed 14 on
          // #833, a car held at a junction on the opposite track's band pulled out across ours with our tram 32 m off at
          // 45 km/h. One standing on the opposite track is seen by its trams, which stop behind cars on their track; a tram
          // standing, as in the deadlock above, is not coming. Not where it would wait on a lane along the rails before it,
          // _goesOn)
          const across = gFront <= 0 && x.g.dC < x.dC && this._goesOn(x, xs, c.half);
          // (braking up to 5 m/s2; a car standing or crawling stays where it is: one held by the queue
          // 0.9 m from the band, inside YIELD_GAP, counted as committed and pulled out in front of the
          // tram when the queue moved on, line 17 s 9903)
          const canStop = v < 1 || wait - YIELD_GAP > (v * v) / 10 - 0.5;
          let holds = null;
          // (the stretches of track the place takes up, lo to hi: the body on any of them holds the car, and the car is let
          // go once the tram's tail is past their far ends; a car let go when the tail passed the point where its way came
          // in still had the body over its way further on, #602)
          // (the time to clear it, per stretch: across the band, or over the whole place where the car crosses along it, or
          // goes along it towards the trams. Not a part along the rails with the trams because another part of the route is
          // against them: line 9 s 27291, seed 4, a lane onto our rails whose way crosses the outbound track further on, #602.
          // zone: the whole place's, where the car is on it, below)
          const zone = x.kind === 'cross' || x.against ? Math.max(TRACK_ZONE, x.dOut - x.dC) : TRACK_ZONE;
          const tCs = (Math.max(0, front) + TRACK_ZONE + 2 * c.half) / Math.max(v, 2.5);
          const tCw = (Math.max(0, front) + Math.max(TRACK_ZONE, x.dOut - x.dC) + 2 * c.half) / Math.max(v, 2.5);
          const trams = x.trams ?? (ours ? ourTrams : this.oncoming);
          for (let j = 0; j < trams.length; j++) {
            const t = trams[j];
            if (!t || (t !== tram && (t.alpha ?? 0) < 0.3)) continue;
            for (let k = 0; k < x.spans.length; k++) {
              const { lo, hi, along, against } = x.spans[k];
              const onBody = hi > t.s - t.length - 2 && lo < t.s + 2;
              const tA = (lo - t.s - 2) / Math.max(t.v, 0.1), tC = x.kind === 'cross' || against ? tCw : tCs;
              const coming = t.v > 0.5 && lo >= t.s && (lo - t.s < 16 || tA < tC + (c.bold ? 0.5 : 2.5) || (along && lo - t.s < (t.v * t.v) / 2 + t.v * 2 + 20));
              if (onBody || (coming && (!across || tA < tC))) { holds = t; break; }
            }
            if (holds) break;
          }
          if (holds && canStop && front > 0) {
            xGap = wait - YIELD_GAP + 8; xAt = x; // (following() stops 8 m short)
            // a crossing past a junction: wait before the junction, not in it, unless the car stands
            // wholly on the lane beyond. One waiting in the junction's mouth blocked a car leaving the
            // track the other way; the tram stopped for that one with its body on this car's crossing
            // (line 37 s 1475, seed 2). Where the tracks run through the junction, cars wait in it.
            // (never past the spot before the band: where the junction's mouth is in it, that is the nearer one; and only
            // with its tail clear of the places before it on its way: a short lane in the tracks, or one along the rails, before
            // the junction is no place to wait in, #602, line 22 s 12622, line 9 s 515)
            const k = gFront > 0 ? x.g.k : x.k, J = seq[k - 1];
            if (J && J[2] && J[1] > 0 && wait + c.half - YIELD_GAP - 2 * c.half < seq[k][1]) {
              const toJ = J[1] - c.half - 1; // its front 1 m before the junction
              const clear = tailClear(xs, x, toJ - half);
              if (clear && (v < 1 || toJ > (v * v) / 10 - 0.5)) xGap = Math.min(xGap, toJ + 8);
            }
            if (holds === tram) c.xing = x; else yieldAi = holds;
            break;
          }
          // nor onto the tracks without room to leave them: the car ahead standing or crawling closer than
          // the way across (the group's bands and a car's length). A car stood on the track behind a queue that
          // waited, round the junction, for a car giving way to our tram, which waited for the first
          // (line 9 s 11221, seed 2)
          // (the room the queue ahead will leave, not the gap to the car ahead now: one that stops behind a standing car stands
          // 8 m short of it, following(), and cars moving ahead stop so behind where the queue stands; with the gap alone a
          // car went over behind a moving one, or stood up to 8 m short of clearing the place, #602)
          if (!across && canStop && wait > 0) {
            const q = this._queueRoom(gap0, lead0, Math.max(0, wait) + (x.g.dOut - x.g.dC) + 2 * c.half);
            if (q) { xGap = wait - YIELD_GAP + 8; xAt = x; if (ours) c.xing = x; keepClear = true; kcFor = q; break; }
          }
          // nor where a tram stands, or will stand at its stop point, over its way past them, leaving it no room to clear
          // this place's band (the queue's head a tram: _queueRoom follows cars). Not a place along the rails with their
          // trams, where cars queue behind them anyway (#1191: line 22 s 8396, seed 5, a van crossing at Karmelitská as an
          // oncoming tram drew up to the gauntlet across its way stood with its front in our band, the tram waiting for ours
          // and our tram, inside the gauntlet, behind the van for good; main stood so on seed 2, s 8395)
          if (!across && canStop && wait > 0 && !x.along && !this.switchedOff?.has('tramRoom')) {
            const t = this._tramInWay(c, seq, x.dC, x.dOut + c.half + TRAM_ROOM);
            if (t) { xGap = wait - YIELD_GAP + 8; xAt = x; if (ours) c.xing = x; keepClear = true; kcFor = t; break; }
          }
          // nor while the junction after them holds it and the car could not wait clear of the tracks before it: one held at a
          // junction halts where it is within 9 m of it (look, below), so that is the room it needs past the tracks; else it
          // would wait on the rails (#602: line 37 s 4713, a car through two short lanes and two junctions found the second
          // held only on the lane past the track, standing on it; 33 cars on our track, 37 on the other, held so in 25 runs)
          // (whatever a circle lets the car do at that junction: one let go crept into the band on line 23 s 326, seed 80, and
          // stood there 54 s, the tram 4.5 m short of it, #602)
          if (!across && canStop && wait > 0) {
            let Jn = null;
            for (let k = 0; k < seq.length && !Jn; k++) if (seq[k][2] && seq[k][3] && seq[k][1] >= x.g.dC && seq[k][1] < x.g.dOut + half + 10) Jn = seq[k];
            const held = Jn && this._junctionHeld(c, Jn[3], Jn[1], Jn[1] + 0.1, live, false);
            if (held && (held.exitFull || held.blocker)) { xGap = wait - YIELD_GAP + 8; xAt = x; if (ours) c.xing = x; keepClear = true; kcFor = held.exitFull || held.blocker; c.jBlock = held.exitFull ? 'exit full' : held.blocker.id; break; }
          }
          // nor while another car's way cuts across its own where it would stand on the tracks for it, that car there first
          // (_crossedBy)
          if (!across && canStop && wait > 0) {
            const o = this._crossedBy(c, seq, x.g.dC, x.g.dOut + 2 * c.half + 8, live);
            if (o) { xGap = wait - YIELD_GAP + 8; xAt = x; if (ours) c.xing = x; keepClear = true; kcFor = o; break; }
          }
          // crossing: on our track, or moving onto it (a car standing before it, held by a queue, is not:
          // the tram waited for two such cars for good, line 17 s 11629)
          // (on a long crossing, a shallow one, where the car is on it now: on the whole stretch of the part of the route it
          // is on. Line 9 s 22290, seed 3: a car on our rails with our trams, 66 m ahead at a red light, was put at the point
          // where it turned in, the place's other part being against it, and our tram stood 6 m short of that for 104 s, #602)
          // (where the place has a part on each of two passes of the route, a street it takes out and back, the car is reported
          // on each other part too, as a place of its own: on it, or moving onto it. Reported only on the part nearest its
          // middle, a car standing on the outbound rails with its front in the return track's band went unseen by our tram on
          // the return part, which reads only what is ahead of it, 20 km on; line 9 s 24330, seed 2 on 1e23f0b, #602)
          if (ours && ((front <= 0 && front > -zone - 2 * c.half) || (front > 0 && front < 8 && v > 1))) {
            let s = sx, at = null;
            if (front <= 0 && zone > TRACK_ZONE) {
              const p = c.path.at(c.s, PA), n = this.route.nearest(p.x, p.y, NEAR_A);
              const sp = n && spanAt(x, n.s);
              if (n && n.d < BAND + c.half && sp) { s = Math.max(sp.slo, Math.min(sp.shi, n.s)); at = sp; }
            }
            at ||= spanAt(x, sx);
            crossing.push({ s, near: crossingNear(x, at), onTrack: front <= 0, car: c });
            for (const o of x.spans) {
              if (o === at) continue;
              const f = o.wa - c.half; // (its front to that part; its rear past it once o.wb + c.half < 0)
              if (!((f <= 0 && o.wb + c.half >= 0) || (f > 0 && f < 8 && v > 1))) continue;
              // (the part's s where the car's middle is along it: where it comes on before it, where it leaves past it)
              const k = o.wb > o.wa ? Math.max(0, Math.min(1, -o.wa / (o.wb - o.wa))) : 0;
              crossing.push({ s: o.sIn + (o.sOut - o.sIn) * k, near: crossingNear(x, o), onTrack: f <= 0, car: c });
            }
          }
        }
        // (and no nearer than where its own box keeps clear of the bodies passing over the place: the spot before the band,
        // or before the junction, was judged by where its way comes into the band, and a car turned to the track, or a van,
        // stood there with its corner in the passing body: line 17 at (-238, 752.5) 2.1 m deep, the giveway check, #1190)
        if (xGap !== null) xGap -= this._waitBack(xAt, half, tramHalfW(c), xGap - 8, 0, this._onWay(seq));
        c.yielding = xGap !== null && !keepClear && !yieldAi; // (to our tram: what u3 counts)
        c.yieldAi = yieldAi; // (to an AI tram)
        c.keepClear = keepClear; c.kcFor = kcFor; // (what keeps it off the tracks: _crossedBy reads its own, the next step)
        // junctions, from braking distance on: wait while a car is on a crossing connector, nearer
        // to its own crossing one, or standing at the mouth of a lane the connector passes close to
        let jStop = null, jFor = null;
        c.jBlock = null;
        const look = Math.max(9, (vc ** 2) / 8 + 3);
        if (c.plan && c.toEnd < look) {
          const { exitFull, blocker } = this._junctionHeld(c, c.plan, c.toEnd, look, live);
          c.jBlock = exitFull ? 'exit full' : blocker ? blocker.id : null; // (for the stuck scene, tools/bench/stuck.js)
          if ((exitFull || blocker) && c.toEnd > 1.5) {
            jStop = c.toEnd - 2; jFor = exitFull || blocker;
          }
        }
        // a lane used both ways (the city's, #1190: one lane between the kerbs of a narrow two-way street) is entered only
        // while nobody is on it, or onto it, the other way: the cars keep its middle, and two meeting there stood nose in
        // nose (passing each other on it is #1191's)
        if (jStop === null && !c.conn && c.next && c.toEnd < look && c.toEnd > 1.5) {
          // A single lane split at a side street is still one lane. Do not meet in the
          // middle or wait on the junction before a short approach (Hercovka, #1188).
          const o = this._singleLaneWait(c);
          if (o) { jStop = c.toEnd - 2; jFor = o; c.jBlock = o.id; }
        }
        // slow down for curves and turns ahead (braking at 3 m/s2), across the junction too
        let vCurve = Infinity;
        for (let k = 0; k < seq.length; k++) {
          const path = seq[k][0], off = seq[k][1], vm = path.curveSpeeds(), at = path.s;
          for (let i = 0; i < at.length; i++) {
            const d = off + at[i];
            if (d < -1 || d > 30) continue;
            vCurve = Math.min(vCurve, Math.sqrt(vm[i] * vm[i] + 6 * Math.max(0, d)));
          }
        }
        // D2: the light at the end of its lane: stop at the stop line (its front 1 m before it; L.back m before the lane end)
        // on red and red-amber, and on amber when it can (3 m/s2 after 1 s); a car that could not stop
        // on amber goes through and keeps to that (c.lightGo); past the line it goes on
        // (a lit lane shorter than a car, a piece in the junction's mouth: its light stands at the end of
        // the lane before it: cars crossed such lanes in one step, on red; a car that stopped for the
        // light keeps to it until green, also when it overran the line by a little: c.lightHold)
        let lGap = null;
        let L = !c.conn && c.lane.light, lane = c.lane, toLine = L ? c.toEnd - L.back : 0;
        // (the next lane's light when its stop line is near its start: OSM nodes and junction edges put it
        // 2-6 m into short lanes; looking only at lanes under 12 m, cars came onto such a lane at the line
        // at 4-11 m/s and crossed it on red, line 17 s 11785, 14839, 16161, 17244; a short lane's line is
        // at its start, back = its length)
        // (also past its own lane's line, not held by it: lane 2979, 6.7 m, its line at its start, green, hid the red of the
        // next one, 2763, 2.9 m; a car came off it at 5 m/s onto the junction on red, line 9 s 11935, seed 3, #566)
        // (not one going through its own amber: it keeps to that until it is off the lane)
        const pastOwn = L && toLine - c.half - 1 <= -0.5 && c.lightHold !== c.lane && c.lightGo !== c.lane;
        if ((!L || pastOwn) && !c.conn && c.next?.light) { const d = c.toEnd + (c.plan ? c.plan.path.length : 0) + c.next.path.length - c.next.light.back; if (d < 60) { L = c.next.light; lane = c.next; toLine = d; } }
        // (and from a junction connector onto such a lane)
        if (!L && c.conn && c.conn.to.light) { const d = c.conn.path.length - c.s + c.conn.to.path.length - c.conn.to.light.back; if (d < 60) { L = c.conn.to.light; lane = c.conn.to; toLine = d; } }
        // (and the lane after an unlit next one, where its light is within 60 m: the city's lanes are cut at every node, so a
        // light may stand two lanes on; a car came off a 3.9 m lane onto a 5.4 m lit one at 6.1 m/s and went in on red,
        // line 17 seed 1, #1190)
        const mid = c.next;
        if ((!L || (pastOwn && L === c.lane.light && !c.conn)) && mid && !mid.light && c.next2 && c.next2From === mid) {
          const cn = this.connector(mid, c.next2);
          const off = (c.conn ? c.conn.path.length - c.s : c.toEnd + (c.plan ? c.plan.path.length : 0)) + mid.path.length + (cn ? cn.path.length : 0);
          const light = this._lightAhead(c.next2, off, 60, c);
          if (light) { lane = light.lane; L = lane.light; toLine = light.d; }
        }
        P.light = L; // (the light it comes to: the junctions serve the cars queued before a tram by it, CityJunctions.queue)
        if (L) {
          const a = this.lightAspect(L), v = c.vNow ?? 0, front = toLine - c.half - 1;
          if (a === 'green') { c.lightGo = null; c.lightHold = null; }
          // (one that went on amber but came to a stand before the line, behind a car held at the junction, waits there: it
          // kept going on amber and went on red 1.4 s after it stood 5 m short, line 9 s 25601, seed 5, #560's compare)
          else if (c.lightGo === lane && v < 0.3 && front > 0.5) c.lightGo = null;
          if (a === 'amber' && c.lightGo !== lane && c.lightHold !== lane && front < (v * v) / 6 + v) c.lightGo = lane;
          if (a !== 'green' && c.lightGo !== lane && (front > -0.5 || c.lightHold === lane)) { lGap = Math.max(0, front) + 8; c.lightHold = lane; } // (following() halts 8 m short)
        }
        // (behind a tram entering a stop with no platform, on a lane beside it: _stopGap, #1191)
        const sHold = this._stopGap(c), tStop = sHold ? following(sHold[0], 0) : Infinity;
        let tLead = following(gap, vLead);
        // Only close up to our own leader on this lane. Keep every other stop distance,
        // including the conservative room required beyond a crossing (_queueRoom).
        if (this.compactQueue && tLead < CRAWL && lead && gapFor === lead && lead.path === c.path
            && !c.conn && !c.change && !lead.change && (!ob || ob.car === lead)) {
          tLead = Math.max(tLead, Math.min(CRAWL, (gap0 - QUEUE_GAP) * 0.4));
        }
        const tJunction = jStop === null ? Infinity : following(jStop, 0), tTram = Math.min(following(xGap, 0), tStop), tLight = following(lGap, 0);
        const vt = Math.min(c.v, tLead, tJunction, tTram, tLight, vCurve, this.turns ? this.turns.cap(c) : Infinity);
        // (what holds the car, for the stuck scene: the first of these that sets vt)
        const why = vt < 0.3 ? (tLead === vt ? 'lead' : tJunction === vt ? 'junction' : tTram === vt ? 'tram' : tLight === vt ? 'light' : vCurve === vt ? 'curve' : 'speed') : null;
        P.vt = vt; P.lead = lead; P.why = why;
        P.waitFor = why === 'lead' ? gapFor : why === 'junction' ? jFor : why === 'tram' ? (tStop === vt ? sHold[1] : keepClear ? kcFor : yieldAi || tram) : null;
        P.change = c.change || xGap !== null || lGap !== null || sHold !== null ? null : this._wantChange(c, lead0, gap0, live);
        // (to reach its turn, also in the queue before a red light; and no slow car passed into a lane that has not its way)
        if (this.turns) {
          if (P.change && !this.turns.allows(c, P.change.to)) P.change = null;
          if (!P.change && !c.change && xGap === null && sHold === null) P.change = this.turns.change(c, live);
          if (P.change?.why === 'turn') P.vt = Math.min(P.vt, P.change.limit);
        }
      }
    }
    // then every car moves by its plan; its leader and what holds it are kept for the next step, which reads them for the
    // other cars "as the last step left them" (the circles, _letGo)
    for (let ci = 0; ci < cars.length; ci++) {
      const c = cars[ci], P = plans[ci];
      if (P.on && c.active) {
        c.lead = P.lead; c.why = P.why; c.waitFor = P.waitFor; c.atLight = this.switchedOff?.has('atLight') ? null : P.light;
        c.vNow = this._approach(c.vNow ?? P.vt, P.vt, dt);
        c.s += c.vNow * dt;
        while (c.active && c.s > c.path.length) this._advance(c);
        // (across its strip towards where it wants to be, as fast as its way along lets it; or to the lane it changes to, on it
        // from halfway: #1191)
        if (c.active) {
          if (P.change) c.change = P.change;
          if (c.change && (c.conn || c.lane !== c.change.from)) c.change = null; // (its lane ended first)
          const d = c.d || 0, v = c.vNow, want = c.change ? c.change.d : this._acrossWant(c);
          const step = (v * dt) / (c.change ? Math.max(CHANGE_TIGHT, Math.min(CHANGE_TAPER, v)) : ACROSS_TAPER);
          const d1 = want !== d ? d + Math.max(-step, Math.min(step, want - d)) : d;
          c.dv = (d1 - d) / dt; // (m/s across: its heading turns with it)
          c.d = d1;
          if (c.change && Math.abs(c.d) >= Math.abs(c.change.d) / 2) this._changeLane(c);
        }
      }
      this._fade(c, dt);
      if (c.alpha <= 0) continue;
      if (!c.active && c.coast) {
        const k = c.coast;
        k.d += (c.vNow || 6) * dt;
        this._poseCar(c, k.x + k.hx * k.d, k.y + k.hy * k.d, k.hx, k.hy, c.lane.road.hf);
        continue;
      }
      const p = this.carPoint(c, PA);
      if (hyp(p.x - cx, p.y - cy) > REACH) c.active = false;
      // (its heading turned as it moves across its strip, #1191: the way it goes, not its lane's)
      let hx = p.hx, hy = p.hy;
      if (c.dv && c.vNow > 0.1) { const ax = hx * c.vNow + hy * c.dv, ay = hy * c.vNow - hx * c.dv, l = hyp(ax, ay); hx = ax / l; hy = ay / l; }
      this._poseCar(c, p.x, p.y, hx, hy, c.conn ? c.conn.hf : c.lane.road.hf);
      c.z = c.pose.z; // (its level: things more than LEVEL_APART above or below it are on another level)
      // the indicator: from 35 m before a junction where the car turns, and through it ('left', 'right' or null)
      const J = c.conn || (c.plan && c.toEnd < 35 ? c.plan : null);
      c.blink = J ? turnOf(J) : null;
      const over = this.turns ? this.turns.signals(c) : 0;
      if (over) c.blink = over < 0 ? 'left' : 'right'; // (for the lane it goes to first, #1508)
    }
    // the tram's driver sees these (autopilot: the bell, stopping short of one on the track); a car on
    // the crossing where the tram's front is: a collision (once per car)
    this.game.carsCrossing = crossing;
    // (a car standing on our track in front of our standing tram, its queue ending at a car that waits for a standing
    // tram, ours or an oncoming one, is a circle through a tram: _tramCircles, #154, #259)
    // (and only where the two meet: the car's box against our tram's cars, #602)
    let tb = null;
    const meets = (c) => {
      if (!tb) tb = boxesOn(this.route, tram.s, tram.cars || 1);
      const p = this.carPoint(c), box = { x: p.x, y: p.y, hx: p.hx, hy: p.hy, l: c.half, w: c.halfW };
      return tb.some((b) => boxesApart(box, { ...b, l: BODY_L, w: BODY_W }) < 0);
    };
    for (const x of crossing) {
      if (!x.onTrack || x.car.hitTram || x.s < tram.s - 1 || x.s > tram.s + 0.5 || tram.v < 0.3 || !meets(x.car)) continue;
      x.car.hitTram = true;
      this.game._collision(tx('obj.crossingCar'));
    }
  }

  // Cars on our track and on the opposite one, as route positions: trams stop behind them (shared lanes, a car queuing on
  // the tracks). On it: its middle within RAILS of a track centre, or its mirrors within SIDE_BY_SIDE of a T3's body passing
  // there (placed by its bogies, swung out in curves): where a lane runs beside the track too close for a car and a tram
  // side by side, the tram waits for the car as the car waits for the tram (#602;
  // Karmelitská, lanes 1.63-1.74 m from the
  // centre, a car in the tram's body in 4 of 5 runs). this.game.carsOnTrack: [{s, v, car}] along our route, carsOnBack
  // along the opposite one.
  _carsOnTracks() {
    const ours = [], back = [];
    const on = (rt, n, p, c) => n && (n.d < RAILS || (n.d < BODY_W + c.half + 1 && boxesApart(carBox(p, c.half, tramHalfW(c)), bodyAt(rt, n.s, BODY)) < SIDE_BY_SIDE));
    for (let i = 0; i < this.cars.length; i++) {
      const c = this.cars[i];
      if (!c.active || c.alpha < 0.5 || !c.path) continue;
      const p = this.carPoint(c, PA);
      // only cars going the tram's way hold it up (one facing it waits for the tram instead)
      // A more distant car cannot meet the box in on(). Where there is a back route,
      // keep the full search: a level mismatch here also skips the opposite track.
      const n = this.route.nearestOnHeading(p.x, p.y, p.hx, p.hy, CAR_ALIGN, this.back ? undefined : BODY_W + c.half + 1, NEAR_A);
      // (a car on the road under our bridge, or on a bridge over the track, is not on it)
      if (n && c.z !== undefined && Math.abs(c.z - this.ground.profile.height(n.s)) > LEVEL_APART) continue;
      if (on(this.route, n, p, c)) ours.push({ s: n.s, v: c.vNow ?? 0, car: c });
      if (this.back) {
        const b = this.back.nearestOnHeading(p.x, p.y, p.hx, p.hy, CAR_ALIGN, undefined, NEAR_B);
        if (on(this.back, b, p, c)) back.push({ s: b.s, v: c.vNow ?? 0, car: c });
      }
    }
    this.game.carsOnTrack = ours;
    this.carsOnBack = back;
  }

  // What holds car c at the junction of connector `plan`, its middle `dist` from the junction's entry, seeing the cars that
  // come to it from `look` m: { exitFull, blocker } (each a car or undefined)
  // (a car that is itself waiting for this one does not block it: in the junction, or standing in the
  // mouth of a lane leaving it - a car just out of the junction onto the track waited for the one
  // behind its tail, which waited for it, line 9 s 18390, #152; not a car before the junction: let
  // through, cars drove in behind one waiting for the tram and blocked the track, line 22 s 11969;
  // and a car only enters when its exit lane has room: it never stops inside the junction)
  // (nor does one in the exit's mouth that waits for this one: car 1299 stood on the track there
  // waiting for 1290, which waited for the exit to clear, line 9 s 18394 seed 1, #259)
  // (nor one of a circle of waits through c, when c is the one of it to go, _letGo: car 875 stood on a connector waiting
  // for 851, held at the junction by 882, held by 875; line 17 seed 5 s 17693, #607. One goes, the others keep waiting:
  // all of them going drove them into each other)
  // (pass false: whatever a circle lets c do, for the room past the tracks, #602)
  _junctionHeld(c, plan, dist, look, live, pass = true) {
    // (the exit's room: the car on it leaves less than c's length and 0.4 m behind its rear; with their own lengths, #250:
    // its middle under 7 m in when every car was 4.4 m long. In a lane's mouth: its end within 2.8 m, its middle 5 m)
    let exitFull, blocker;
    for (let i = 0; i < live.length && !exitFull; i++) {
      const o = live[i];
      if (o !== c && o.path === plan.to.path && o.s - o.half < 2 * c.half + 0.4 && o.seen?.car !== c && o.lead !== c && !(pass && this._passes(c, o))) exitFull = o;
    }
    for (let i = 0; i < live.length && !blocker; i++) {
      const o = live[i];
      if (o !== c && this._blocks(c, plan, dist, look, o) && !(pass && this._passes(c, o))) blocker = o;
    }
    this._held.exitFull = exitFull; this._held.blocker = blocker;
    return this._held;
  }
  // whether car o holds c there (_junctionHeld)
  _blocks(c, plan, dist, look, o) {
    const J = plan.at, conn = o.conn;
    // (nor one in the junction that stands held off the tracks, where c's way passes clear of it: it waits for room past them,
    // and looks again before it goes, _crossedBy. A car on our track gave way 255 s to one standing so, behind a queue that
    // others kept filling, and our tram stood behind it: line 1 at Nádraží Holešovice, seed 10, #1160)
    if (conn) return conn.at === J && this._conflict(conn, plan) && o.seen?.car !== c && !(o.keepClear && (o.vNow ?? 0) < 0.3 && this._passesClear(c, plan, o));
    const own = o.plan && o.plan.at === J, lane = o.lane;
    return !!((own && o.toEnd < look && this._conflict(o.plan, plan)
        // (a car whose own path is blocked does not hold its turn: one close behind an obstacle, or
        // stopped behind a stopped one; line 9 s 8679, three cars waited for each other that way)
        && !(o.seen && (o.seen.gap < 4 || ((o.vNow ?? 0) < 0.3 && o.seen.v < 0.3)))
        && (o.toEnd < dist - 0.05 || (Math.abs(o.toEnd - dist) <= 0.05 && o.id < c.id))
        // (nor one of a side entry without a light, which gives way to a car coming on green: below; nor one its own light
        // holds: between two with a light the lights decide. A car on green on the track waited for one at red nearer the
        // crossing; the light stayed with the car queued before our tram, so the other never had its turn and the two and the
        // tram stood for 12 min: line 19 before Pankrác, seed 14, #1160)
        && !((!lane.light || o.lightHold === lane) && plan.from.light && this.lightAspect(plan.from.light) === 'green'))
      || (lane !== plan.from && lane.to === J && o.toEnd - o.half < 2.8 && !own && this._nearLaneEnd(plan, lane, true))
      || (lane !== plan.to && lane.from === J && o.s - o.half < 2.8 && o.seen?.car !== c && this._nearLaneEnd(plan, lane, false))
      // (an approach without a light into a junction with lights is an unsignalled side entry and gives way to a car
      // coming on green, whatever holds that car a moment: the record's §2, #1190. Taken as first come, a car on green
      // standing behind one still in the junction lost its turn to the side street's next car, and the next: line 22 s 8844,
      // seed 3, our tram stood 455 s behind such a car on the rails, the side street's cars crawling through)
      || (!plan.from.light && lane !== plan.from && lane.light && own && o.toEnd < 30
        && this._conflict(o.plan, plan) && this.lightAspect(lane.light) === 'green'));
  }

  // whether c's way through a junction passes clear of car o where it stands
  _passesClear(c, plan, o) {
    const q = o.path.at(o.s, PC), near = c.halfW + 0.3;
    for (const p of plan.path.p) {
      const dx = p[0] - q.x, dy = p[1] - q.y;
      if (Math.abs(dx * q.hx + dy * q.hy) < o.half + near && Math.abs(dx * q.hy - dy * q.hx) < o.halfW + near) return false;
    }
    return true;
  }

  // does c, the one of its circle to go, pass o's hold at a junction: o's waits come back to c (#607, #560)
  _passes(c, o) {
    return !!this._goes?.get(c)?.has(o) && closes(c, o.waitFor, (x) => x.waitFor);
  }

  // Where a car path comes near a track, ours or the opposite one (cached per path): a stretch per approach within NEAR of
  // its centre, [{ sIn, sOut, sx, sxOut, bIn, bOut, bsx, bsxOut, railsLen, rt, sOurs, minD, sides, flips, startsIn, endsIn,
  // path, spans }]. sIn and sOut along the path where it comes within NEAR and leaves it again (the path's end if it does
  // not), sx and sxOut the track's route positions there; bIn and bOut where it comes within BAND of the centre (the tram's
  // swept edge and a margin) and leaves it, the first and the last time (null: never), bsx and bsxOut there; spans the
  // track's s on each part of the route it comes near (addSpan); railsLen the metres within RAILS of it, rsx the track's s
  // where it first comes within RAILS (null: never); rt that route, sOurs our route's position at sIn (for the heights;
  // null where the opposite track runs apart from ours); the least distance to the centre, the side of it the path is on
  // first and last (+1 left, -1 right) and how often it changed sides; zAt the path's point nearest the track and sLevel
  // our route's position there (null where the opposite track runs apart from ours), for its level (the way's height there,
  // read when it is used: the ground's surface comes with its tiles). Every approach at any angle: what it is, the way it
  // is part of tells (_wayCrossings). Not where our track passes over the path on a bridge: on a bridge where the path
  // comes nearest it (sLevel), the path's height there LEVEL_APART off the track's (#1259: judged where it first came near,
  // the paths through the junction at a bridge's foot, line 17 s 13165 at (-236, 751), came near within the bridge's
  // last metres and were dropped whole at grade, and their cars crossed without giving way, three into our tram, up to
  // 1.96 m; a lane on the rails up onto Most Legií, line 22 s 9512, is on the bridge with the track)
  // The parts of the route other than the nearest one (alt: true): a stretch of each where the path comes within NEAR of
  // it, kept as a place of its own where none of the nearest's places takes up that part (#1292: line 9 s 1173, seed 5,
  // lanes 30452-30456 on the rails of the route's return pass, s 27303, 2.0-2.6 m from the outbound pass's centre beside
  // it; the join 30454 > 30456 turns the car 28° and its rear corner swung 1.45 m into our tram passing there, unseen by
  // the car's rules, which read only the nearer pass, 26 km on along the route).
  // With `theirs`, a route view of another tram's (a timetable tram's on the city's page, #1193): the places against that
  // route alone, in its s, kept on the path by the view; their level is the caller's (_theirCrossings).
  _trackCrossings(path, theirs = null) {
    if (theirs) {
      const m = (path._xingsOf ||= new WeakMap());
      let got = m.get(theirs);
      if (!got) m.set(theirs, (got = this._trackCrossingsOn(path, [theirs])));
      return got;
    }
    if (path._xings && path._xingsAt === (this.routeEpoch || 0)) return path._xings;
    path._xingsAt = this.routeEpoch || 0;
    const out = this._trackCrossingsOn(path, [this.route, this.back]);
    const P = this.ground.profile, under = (x) => x.sLevel !== null && P.overBridge(x.sLevel)
      && !(path.hf && x.zAt && Math.abs(path.hf(x.zAt[0], x.zAt[1]) - P.height(x.sLevel)) <= LEVEL_APART);
    return (path._xings = out.filter((x) => !under(x)));
  }
  _trackCrossingsOn(path, routes) {
    const out = [], foreign = routes[0] !== this.route;
    for (const rt of routes) {
      if (!rt) continue;
      // one metre of a stretch: n the part's nearest point to p (s along the path); a new stretch where none goes on
      // (pushed onto list)
      const step = (cur, n, p, s, last, list, alt) => {
        const q = rt.at(n.s), side = Math.sign(q.hx * (p.y - q.y) - q.hy * (p.x - q.x)) || 1;
        const ours = () => { const o = rt === this.route || foreign ? n : this.route.nearest(p.x, p.y); return o && o.d < 10 ? o.s : null; };
        // (back in the band after SPLIT m and more out of it, near the track all the while: a place of its own, with its
        // own entry. Line 17 s 20609-20705, lane 1477 then the turn to 1651: on the rails with the trams, out beside them
        // for 50 m, and onto the rails again; taken as one place, held where it first turned in, a car past that turned
        // back onto the rails 10 m ahead of our tram, seed 15, #602)
        if (cur && n.d < BAND && cur.bIn !== null && s - cur.bOut >= SPLIT) { cur.sOut = s; cur.endsIn = false; cur = null; }
        if (!cur) {
          const sOurs = ours();
          cur = { sIn: s, sOut: path.length, sx: n.s, sxOut: n.s, bIn: null, bOut: null, bsx: null, bsxOut: null, rsx: null, spans: [], railsLen: 0, rt, sOurs, minD: Infinity,
            zAt: null, sLevel: null, sides: [side, side], flips: 0, startsIn: s === 0, endsIn: true, path, alt };
          list.push(cur);
        }
        if (n.d > 0.05) { if (side !== cur.sides[1]) cur.flips++; cur.sides[1] = side; }
        if (n.d < cur.minD) { cur.zAt = [p.x, p.y]; cur.sLevel = ours(); }
        cur.minD = Math.min(cur.minD, n.d);
        cur.sxOut = n.s;
        addSpan(cur.spans, n.s, n.d < BAND, s, Math.min(path.length, s + 1));
        if (n.d < BAND) {
          if (cur.bIn === null) { cur.bIn = s; cur.bsx = n.s; }
          // (it leaves the band at the next metre, or runs on in it past the path's end)
          cur.bOut = Math.min(path.length, s + 1); cur.bsxOut = n.s;
        }
        if (n.d < RAILS) { cur.railsLen += s - last; if (cur.rsx === null) cur.rsx = n.s; }
        return cur;
      };
      // A city run's route can include the return trip on the other track. Keep
      // following a pass as it becomes the nearest, for the turn below.
      const run = rt === this.route && this.game?.data?.line === 'city';
      const alts = [];
      let cur = null, last = 0, open = []; // (open: the other parts' stretches the last metre went on)
      for (let s = 0; ; s = Math.min(path.length, s + 1)) {
        const p = path.at(s), n = rt.nearest(p.x, p.y);
        if (n && n.d < NEAR) {
          cur = step(cur, n, p, s, last, out, false);
          const now = [];
          for (const m of rt.passes ? rt.passes(p.x, p.y, NEAR) : []) {
            const nearest = Math.abs(m.s - n.s) < PASS_APART;
            if (nearest && !run) continue;
            const prev = open.find((o) => Math.abs(m.s - o.sxOut) < PASS_APART);
            if (nearest && !prev) continue;
            now.push(step(prev || null, m, p, s, last, alts, true));
          }
          for (const o of open) if (!now.includes(o)) { o.sOut = s; o.endsIn = false; }
          open = now;
        } else {
          if (cur) { cur.sOut = s; cur.endsIn = false; cur = null; }
          for (const o of open) { o.sOut = s; o.endsIn = false; }
          open = [];
        }
        last = s;
        if (s >= path.length) break;
      }
      // (a part the nearest's stretches take up too is theirs: a way over a street the route takes out and back has each
      // pass nearest in turn, and one stretch with a span on each, #602)
      const mine = out.filter((x) => x.rt === rt);
      for (const a of alts) {
        const same = mine.find((x) => x.spans.some((o) => a.spans.some((q) => q.lo <= o.hi + PASS_APART && q.hi >= o.lo - PASS_APART)));
        // A car already on one pass still has to wait before turning against
        // trams on another. At Lazarská (city23 seed 4) the first track began at
        // metre 0 of a 93 m turn, the opposing one at 31. As one crossing, the
        // car was committed to both from the first metre.
        if (!same || (run && same.spans.length > 1 && same.bIn !== null && a.bIn > same.bIn
          && Math.abs(a.bsx - same.bsx) >= PASS_APART && a.bsx - a.bsxOut > 2)) out.push(a);
      }
    }
    return out;
  }

  // A car's places on its way (seq) against our route's (xs0, _wayCrossings) and the tracks of the timetable's trams within
  // THEIRS_NEAR m of it (#1193: this._othersNow, the city's page), nearest first. Each of theirs carries its trams (x.trams),
  // whom the car gives way to there as to ours: their body on it, or coming. Not where the way and the track are on two
  // levels by the city's files: the road edge's level (data/city.roads.json, a connector's of either lane it joins) against
  // the track's where the way comes to it, its edge's bridges and tunnels (data/city.structures.json) LEVEL_END m past
  // their ends still on them, as tools/city_lanes.py lays the lanes on the rails and the user had the give-way bench read
  // them (2026-12-15, #1355). Before, a car crossed in front of two of them, each stood for it, and it for their bodies.
  _theirCrossings(c, seq, xs0) {
    const by = this._theirTracks(this.carPoint(c, PA), THEIRS_NEAR);
    let out = null;
    for (let i = 0; i < by.length; i++) {
      const trams = by[i][1], xs = this._wayCrossings(seq, 45, c, by[i][0]);
      for (let j = 0; j < xs.length; j++) {
        const x = xs[j], path = seq[x.k]?.[0], t = this._trackLevel(trams[0].R, x.sx);
        const apart = path?.levs ? path.levs[0] !== t && path.levs[1] !== t : path?.lev !== undefined && path.lev !== t;
        if (apart) continue;
        x.trams = trams;
        (out ||= [...xs0]).push(x);
      }
    }
    return out ? out.sort(byDC) : xs0;
  }
  // the level of the track at s on a graph route: 1 on a bridge, -1 in a tunnel, else 0 (LEVEL_END m past their ends too)
  _trackLevel(R, s) {
    const S = this.cityStruct, q = S && R.placeAt?.(s, ON_TRACK);
    if (!q) return 0;
    for (let k = 0; k < 2; k++) {
      const runs = k ? S.tunnels[q.edge] : S.bridges[q.edge];
      if (runs) for (let i = 0; i < runs.length; i++) if (q.off >= runs[i][0] - LEVEL_END && q.off <= runs[i][1] + LEVEL_END) return k ? -1 : 1;
    }
    return 0;
  }

  // How near a car on a stretch of a path gets to a T3's body passing there: the least separation of the car's box (every half
  // metre of the stretch) and the body with its middle at the nearest route position and 3.5 and 7 m either side (< 0:
  // they overlap; cached on the stretch per car size: a traffic car's type, the give-way audit's car by default)
  _stretchReach(st, half = REF_HALF, halfW = REF_HALFW) {
    const key = `${half}|${halfW}`;
    if ((st.reach ??= {})[key] !== undefined) return st.reach[key];
    let least = Infinity;
    for (let s = st.sIn; s <= st.sOut + 1e-6; s += 0.5) {
      const p = st.path.at(Math.min(s, st.path.length)), n = st.alt ? this._partNear(st, p.x, p.y) : st.rt.nearest(p.x, p.y);
      if (!n) continue;
      const car = carBox(p, half, halfW);
      for (const dc of [-7, -3.5, 0, 3.5, 7]) least = Math.min(least, boxesApart(car, bodyAt(st.rt, n.s + dc, BODY)));
    }
    return (st.reach[key] = least);
  }

  // Whether a car spawned on `lane` s m along it could not give way at a place on the tracks ahead of it: it is in one, or
  // its front nearer than SPAWN_STOP m to one (what it needs to stop from the fastest it comes in at, 13 m/s), and a tram's
  // body is on it or a tram is within SPAWN_TRAM m before it. Not a place along the rails with their trams it is already
  // on: trams stop behind cars on their track. Its next lanes too where the lane ends within that (all of them: which it
  // takes is drawn later). A car came in at 7.9 m/s 3.2 m inside a place on our rails, a lane on them towards our trams,
  // with our tram 30 m off at 45 km/h in the rain; it stopped there for it and was hit at 9 km/h (line 17 s 1165, seed 1,
  // #1292)
  _spawnXing(lane, s) {
    // Peek at the same id _identify will use. A rejected site consumes
    // neither the id nor a draw from the run's stream.
    const type = carTypeOf((this.nextCarId || 0) + 1);
    const half = type.length / 2, halfW = (type.mirrors ?? type.width) / 2;
    // A tram cannot see a new car until it fades in. Leave its body and the ground it covers in that time
    // clear, including the second car of a set. On city17 two cars appeared at lane starts, one just ahead of
    // tram 1/9, the other inside 17/5, and both stopped there for the trams (#1193).
    if (this._othersNow.length) {
      const p = lane.path.at(s), z = lane.path.hf?.(p.x, p.y);
      for (const t of this._othersNow) for (const b of t.boxes) {
        if (z !== undefined && Math.abs(b.z - z) > LEVEL_APART) continue;
        const d = t.v * FADE / 2;
        if (Math.hypot(b.x - p.x, b.y - p.y) > 2 * d + BODY_L + BODY_W + half + halfW + SIDE_BY_SIDE) continue;
        const swept = { ...b, x: b.x + d * b.hx, y: b.y + d * b.hy, l: BODY_L + d, w: BODY_W };
        if (boxesApart({ ...p, l: half, w: halfW }, swept) < SIDE_BY_SIDE) return true;
      }
    }
    const ways = [[[lane.path, -s, false]]], off = lane.path.length - s;
    if (off < SPAWN_STOP + half) {
      for (const b of this.nextLanes(lane)) {
        const cn = this.connector(lane, b);
        ways.push(cn ? [[lane.path, -s, false], [cn.path, off, true, cn], [b.path, off + cn.path.length]] : [[lane.path, -s, false], [b.path, off]]);
      }
    }
    const tram = this.game.tram, P = this.ground.profile;
    return ways.some((seq) => this._wayCrossings(seq, SPAWN_STOP + half, { half, halfW }).some((x) => {
      if (x.dC - half >= SPAWN_STOP || (x.along && x.dC - half <= 0)) return false;
      // (not on another level: the way's height where it comes nearest the track, as the give-way loop reads it)
      const sl = x.zWay !== null && x.zWay !== undefined ? x.sLevel : x.sOurs;
      if (x.zWay !== null && x.zWay !== undefined && sl !== null && Math.abs(x.zWay - P.height(sl)) > LEVEL_APART) return false;
      return (x.rt === this.route ? [tram, ...this.ahead] : this.oncoming).some((t) => t && (t === tram || (t.alpha ?? 0) >= 0.3)
        && x.spans.some(({ lo, hi }) => hi > t.s - t.length - 2 && lo < t.s + 2 + SPAWN_TRAM));
    }));
  }

  // The nearest point to (x, y) of the part of the route a stretch of another part than the nearest lies by (st.alt,
  // _trackCrossings): of the parts within NEAR + 4 m, the one whose s falls within PASS_APART of the stretch's; or null
  _partNear(st, x, y) {
    const lo = Math.min(st.sx, st.sxOut) - PASS_APART, hi = Math.max(st.sx, st.sxOut) + PASS_APART;
    return st.rt.passes(x, y, NEAR + 4).find((m) => m.s >= lo && m.s <= hi) || null;
  }

  // The places on a car's way (seq, as _seq gives it) where it meets the tracks, nearest first: [{ dC, dOut, sx, sxOut,
  // spans, rt, sOurs, k, kind, along, against, g }]. A path's approach goes on into the next path's where the one ends near the track
  // and the other starts there (one place). dC and dOut: where the way comes into the band and leaves it (k: the path it
  // comes in on), or, never in it, where it comes within NEAR and leaves that. Its kind: 'rails' (on them RAILS_RUN m and
  // more: a lane along the rails), 'cross' (out on the other side, or over the centre line), 'reach' (beside the track,
  // within a passing body's reach); one clear of the body is no place. spans: the stretches of track it takes up, [{ lo, hi,
  // along, against, slo, shi, sIn, sOut, wa, wb }], one per part of the route it comes near (where the car turns onto the
  // rails with the trams, only where it turns in: from the band to the rails; a way over a street the route takes out and
  // back, one for each way: line 9 s 907 and 27560, seed 4, taken as one stretch, the car watched only the second and was
  // hit on the first, #602); against: the car goes along it towards the trams.
  // One place seen twice (a loop of the route) counts once; places with no room for a car between them are one group,
  // crossed as one (g: its first band and its end). Those within `ahead` m.
  // `rt`: another tram's route view (a timetable tram's on the city's page, #1193), its places against that alone
  _wayCrossings(seq, ahead = 45, car = REF_CAR, rt = null) {
    let any = false;
    for (let k = 0; k < seq.length && !any; k++) any = this._trackCrossings(seq[k][0], rt).length > 0;
    if (!any) return []; // (most ways by most tracks)
    const xs = [];
    for (let k = 0; k < seq.length; k++) {
      const path = seq[k][0], off = seq[k][1], sts = this._trackCrossings(path, rt);
      for (let i = 0; i < sts.length; i++) {
        const st = sts[i];
        // (the stretch before on the same part: a nearest's goes on into the next path's nearest's, another part's into
        // the next path's stretch by that part, #1292)
        let prev = null;
        for (let j = xs.length - 1; j >= 0 && !prev; j--) {
          const o = xs[j];
          if (o.rt === st.rt && !!o.alt === !!st.alt && (!st.alt || Math.abs(o.sxNearOut - st.sx) < PASS_APART)) prev = o;
        }
        // (not where the way was out of the band SPLIT m and more before it comes back into it: a place of its own, as within
        // one path, _trackCrossings)
        const apart = prev && prev.dBandOut !== null && st.bIn !== null && off + st.bIn - prev.dBandOut >= SPLIT;
        let x = prev && prev.endsIn && st.startsIn && !apart && Math.abs(prev.dNearOut - (off + st.sIn)) < 0.01 ? prev : null;
        if (x) {
          x.flips += st.flips + (x.sides[1] !== st.sides[0] ? 1 : 0);
          x.sides = [x.sides[0], st.sides[1]]; x.minD = Math.min(x.minD, st.minD); x.parts.push(st);
        } else {
          x = { dNear: off + st.sIn, sxNear: st.sx, dBand: null, dBandOut: null, sxBand: null, sxBandOut: null, rt: st.rt, sOurs: st.sOurs, k, kBand: null, alt: !!st.alt,
            sides: [st.sides[0], st.sides[1]], flips: st.flips, minD: st.minD, railsLen: 0, sxRails: null, parts: [st], spans: [],
            dNearOut: 0, sxNearOut: 0, endsIn: false, dC: 0, dOut: 0, sx: 0, sxOut: 0, zWay: null, sLevel: null, kind: null, against: false, along: false, trams: undefined, g: null };
          xs.push(x);
        }
        for (let j = 0; j < st.spans.length; j++) addShifted(x.spans, st.spans[j], off);
        x.dNearOut = off + st.sOut; x.sxNearOut = st.sxOut; x.endsIn = st.endsIn; x.railsLen += st.railsLen;
        if (x.sxRails === null) x.sxRails = st.rsx;
        if (st.bIn !== null) {
          if (x.dBand === null) { x.dBand = off + st.bIn; x.sxBand = st.bsx; x.kBand = k; }
          x.dBandOut = off + st.bOut; x.sxBandOut = st.bsxOut;
        }
      }
    }
    const out = [];
    for (let i = 0; i < xs.length; i++) {
      const x = xs[i], band = x.dBand !== null;
      x.dC = band ? x.dBand : x.dNear; x.dOut = band ? x.dBandOut : x.dNearOut;
      x.sx = band ? x.sxBand : x.sxNear; x.sxOut = band ? x.sxBandOut : x.sxNearOut;
      if (band) x.k = x.kBand;
      if (x.dC >= ahead || x.dOut + car.half < 0) continue; // (beyond 45 m; or left behind)
      // (its level: the way's height where it comes nearest the track, now, and our route's position there)
      let lv = x.parts[0];
      for (let j = 1; j < x.parts.length; j++) if (x.parts[j].minD < lv.minD) lv = x.parts[j];
      x.zWay = lv.zAt && lv.path.hf ? lv.path.hf(lv.zAt[0], lv.zAt[1]) : null; x.sLevel = lv.sLevel;
      x.kind = !band ? (this._reaches(x, car) ? 'reach' : null) : x.railsLen >= RAILS_RUN ? 'rails'
        : (!x.endsIn && x.sides[0] !== x.sides[1]) || x.flips > 0 || x.minD < CROSSES ? 'cross' : this._reaches(x, car) ? 'reach' : null;
      if (!x.kind) continue;
      // (the parts of the route it comes into the band at, there; never in the band, those it comes near)
      // (which way along the track: against its trams where the track's s falls over the stretch, on any part of the route)
      let nSpans = 0, first = null;
      for (let j = 0; j < x.spans.length; j++) {
        const o = band ? x.spans[j].band : x.spans[j];
        if (!o) continue;
        x.spans[nSpans++] = o;
        if (o.a - o.b > 2) x.against = true;
        if (!first && x.sx >= o.lo && x.sx <= o.hi) first = o;
      }
      x.spans.length = nSpans;
      // (a car turning onto the rails with the trams does not clear them in a few seconds: it goes only when the tram could
      // stop behind it; s 9903: a bold driver turned in 36 m ahead of the tram at 45 km/h, crawled on along the track and
      // was hit. One on them against the trams meets a tram anywhere on the stretch: the whole of it, as a crossing; line
      // 17 s 2893 to 2932, a lane on our rails 40 m towards our tram, was taken at its entry, #602)
      // (on the rails with the trams: the point where it turns in, on that part of the route, holds it; any other part,
      // whole. slo and shi: the whole stretch on each part, where a car on it is)
      x.along = x.kind === 'rails' && !!first && first.a - first.b <= 2;
      // (where it turns in: from where it comes into the band to where it is on the rails, on that part. A way coming in
      // shallow held its car only at the point where it came into the band, short of where it reached the rails; line 22
      // s 13078, seed 1 on #850: the car went in beside the tram's front and was hit on the rails, #602)
      const onRails = x.along && x.sxRails !== null && x.sxRails > x.sx && x.sxRails <= first.hi + S_JUMP ? x.sxRails : x.sx;
      // (sIn and sOut: the s where the way comes onto that part and leaves it; wa and wb: where along the way, from the car's
      // middle)
      for (let j = 0; j < nSpans; j++) {
        const o = x.spans[j], turns = o === first && x.along;
        x.spans[j] = { lo: turns ? x.sx : o.lo, hi: turns ? onRails : o.hi, along: turns, against: !turns && o.a - o.b > 2, slo: o.lo, shi: o.hi, sIn: o.a, sOut: o.b, wa: o.wa, wb: o.wb };
      }
      out.push(x);
    }
    if (out.length > 1) out.sort(byDC);
    // (one place seen twice counts once: the route loops round past it)
    for (let i = out.length - 1; i > 0; i--) {
      let twice = false;
      for (let j = 0; j < i && !twice; j++) twice = out[j].rt === out[i].rt && Math.abs(out[j].sx - out[i].sx) < 4;
      if (twice) out.splice(i, 1);
    }
    for (let i = 0; i < out.length; i++) {
      const g = i > 0 && out[i].dC - out[i - 1].g.dOut < 2 * car.half + 2 * YIELD_GAP ? out[i - 1].g : { dC: out[i].dC, dOut: out[i].dOut, k: out[i].k };
      g.dOut = Math.max(g.dOut, out[i].dOut);
      out[i].g = g;
    }
    return out;
  }

  // whether a passing body reaches a car on any stretch of place x
  _reaches(x, car) {
    for (let j = 0; j < x.parts.length; j++) if (this._stretchReach(x.parts[j], car.half, tramHalfW(car)) < 0) return true;
    return false;
  }

  // A turn against the trams can end the plan while still on the track. Follow forced
  // exits to find the full stretch a tram would occupy (two 1 m lanes at Brusnice, #1188).
  // Only extend the track test. The car follows the same leader and makes no new choice.
  _approachCrossings(c, seq) {
    const xs = this._wayCrossings(seq, 45, c);
    if (!xs.length) return xs;
    if (!xs.some((x) => x.against && x.dC > c.half && x.endsIn)) return xs;
    const [path, off] = seq[seq.length - 1];
    const end = off + path.length;
    if (!xs.some((x) => x.against && x.dBandOut === end && x.dC > c.half)) return xs;
    const more = this._forcedExits(c, seq, end + 45);
    return more.length > seq.length ? this._wayCrossings(more, 45, c) : xs;
  }

  _forcedExits(c, seq, limit) {
    const [path, off] = seq[seq.length - 1], more = seq.slice();
    let end = off + path.length;
    let lane = [c.turnAhead?.to, c.next2, c.next].find((l) => l?.path === path);
    while (lane && end < limit) {
      const outs = this.nextLanes(lane);
      if (outs.length !== 1) break;
      const next = outs[0], cn = this.connector(lane, next);
      if (cn) { more.push([cn.path, end, true, cn]); end += cn.path.length; }
      more.push([next.path, end]);
      if (next.path.length <= 0) break;
      end += next.path.length;
      lane = next;
    }
    return more;
  }

  // Whether a car past its group's first band goes on over a later place of it (x, of xs) instead of waiting before it:
  // only where waiting there would leave it standing in a place it is crossing or within a passing body's reach. One on a
  // lane along the rails with their trams waits there as cars queue on them anyway. (Line 17 s 2882, seed 4: a car on the
  // opposite track's rails, its way then cutting across ours for 15 m towards our tram, went on as one already across
  // the group with our tram 15 m off, and met it head on, #602)
  _goesOn(x, xs, half = REF_HALF) {
    const tail = x.dC - YIELD_GAP - 2 * half, front = x.dC - YIELD_GAP;
    for (let k = 0; k < xs.length; k++) { const o = xs[k]; if (o !== x && o.g === x.g && !o.along && o.dC < front && o.dOut > tail) return true; }
    return false;
  }

  // Whether the queue ahead of a car leaves it less than `need` m to drive on (its front) before it must stand: the car it
  // follows `gap` m ahead (bumper to bumper), then each one's leader as the last step left it. The first standing one (under
  // 1 m/s) is where the queue stands; each moving one before it will stop behind it with its own length and the 8 m
  // following() halts short of the car ahead, and this car 8 m short of the last. Returns that standing car, or null:
  // nothing stands within 8 cars or 120 m, or the room is enough (#602)
  _queueRoom(gap, lead, need) {
    let d = gap, o = lead, taken = 0;
    for (let n = 0; o && o.active && d !== null && n < 8 && d < 120; n++) {
      if ((o.vNow ?? 0) < 1) return d - taken - 8 < need ? o : null;
      taken += 2 * o.half + 8;
      const l = o.lead, g = l && this._gapTo(o, l);
      if (g === null || g === undefined) return null;
      d += 2 * o.half + g;
      o = l;
    }
    return null;
  }

  // The car whose way cuts across c's where c would stand on the tracks for it (from..to m along c's way from its middle: the
  // place's bands and past them a car's length and the 8 m it halts short of what is in its way), and which is there first:
  // c would drive on and stand in the place for it. Line 23 s 329, seed 31: a car on the connector over our track stopped
  // 3.4 m short of one that came off a short lane in the junction at 5 m/s, its middle 2.4 m from our track's centre, for
  // 1.4 s; the maintainer's picture of a car in the tram's side there (#602). Lanes inside a junction have no turns
  // there: the first to get to where the ways cross goes, the other waits before the tracks. A car standing on that stretch
  // of c's way, not one ahead of c on it (the queue, _queueRoom), holds c too; one standing short of it does not.
  _crossedBy(c, seq, from, to, live) {
    // (c's stretch: a point a metre from `first` on, its place and heading)
    const first = Math.max(from, 0), K = STRETCH;
    let n = 0;
    for (let d = first; d <= to; d += 1) {
      const q = onWay(seq, d, PC);
      if (!q) break;
      K[5 * n] = d; K[5 * n + 1] = q.x; K[5 * n + 2] = q.y; K[5 * n + 3] = q.hx; K[5 * n + 4] = q.hy;
      n++;
    }
    if (!n) return null;
    const mx = K[5 * (n >> 1) + 1], my = K[5 * (n >> 1) + 2];
    const vc = Math.max(c.vNow ?? 0, 2);
    for (let i = 0; i < live.length; i++) {
      const o = live[i];
      if (o === c || isOn(seq, o.path)) continue;
      const p = o.path.at(o.s, PD);
      if ((p.x - mx) ** 2 + (p.y - my) ** 2 > 40 * 40) continue;
      const near = c.halfW + o.halfW + 0.3, near2 = near * near, sq = this._seq(o), vo = o.vNow ?? 0;
      let hit = -1, hitD = 0; // (the point of c's stretch, and the m along o's way it is hit at)
      for (let d = -o.half; d <= 25 && hit < 0; d += 1) { // (from its tail: one over it now)
        const q = onWay(sq, d, PC);
        if (!q) { if (d < 0) continue; break; }
        const x = q.x, y = q.y;
        for (let j = 0; j < n; j++) if ((x - K[5 * j + 1]) ** 2 + (y - K[5 * j + 2]) ** 2 < near2) { hit = j; hitD = d; break; }
      }
      if (hit < 0) continue;
      const hitC = K[5 * hit];
      if (hitD <= o.half) { // (on it now: holds c unless it is leaving along c's way)
        if (vo > 2 && p.hx * K[5 * hit + 3] + p.hy * K[5 * hit + 4] > 0.5) continue;
        // (unless o is held off its tracks for c the same way, each on the other's stretch past them: then one goes, by the
        // order the circles take, the one from the right, else the lower id, read alike from both. Each held the other
        // for good and no circle let one go, as one held off the tracks is never let go: line 17 at (3006, 4461), seeds 3
        // and 4 on #683's branch, a connector whose junction lanes loop back by the lane the other entered, #1075)
        if (o.kcFor0 === c) {
          const pc = c.path.at(c.s, PC), cR = fromRight(p, pc), oR = fromRight(pc, p);
          if (cR !== oR ? cR : c.id < o.id) continue;
        }
        return o;
      }
      if (vo < 0.5) continue; // (standing short of it: not coming)
      // (one waiting for it keeps waiting until it is by: else, slowing for it, it would get there later, find it by first
      // and go on, and slow again)
      if (c.keepClear && c.kcFor === o) return o;
      const tO = (hitD - o.half) / vo;
      const tC = Math.max(0, hitC - c.half) / vc, tCout = (hitC + c.half) / vc;
      // (c is over it before the other comes, by 2 s: their speeds now, and the other slows for its turns; seed 31's came on
      // at 8.8 m/s, slowed to 2.7 for the junction and was 1 s later than so foreseen. Not the other way round: one foreseen
      // by first was held at its own junction meanwhile, and the car went in and stood on the rails for it, line 9 s 24330,
      // seed 2; waiting for one that is there first costs little, it would follow it anyway)
      if (tCout + 2 < tO) continue;
      // (who goes: one that could not stop short of it any more; else the one from the right, as the circles (#560);
      // else the first there. Each decides the same of the other, so one waits: by the times alone, both
      // nearly alike and changing with each one's speed, the two cars took turns to wait, and both went, seed 31)
      if (hitD - o.half < (vo * vo) / 8) return o;
      const pc = c.path.at(c.s, PC);
      if (fromRight(pc, p)) return o;
      if (fromRight(p, pc)) continue;
      if (tO < tC || (tO === tC && o.id < c.id)) return o;
    }
    return null;
  }

  // a car's bumper gap to car l on its way (its paths ahead, _seq), or null where l is not on it
  _gapTo(o, l) {
    const seq = this._seq(o);
    for (let k = 0; k < seq.length; k++) {
      const path = seq[k][0], off = seq[k][1];
      if (l.path !== path) continue;
      const d = off + l.s - l.half - o.half;
      return d > -2 && (path !== o.path || l.s > o.s) ? d : null;
    }
    return null;
  }

  // The paths a car drives next, each with the distance from the car to its start. Past a short next
  // lane (under 45 m) it also chooses the one after it (c.next2, kept when it gets there): a track
  // crossing two lanes ahead, beyond a 4 m piece in a junction's mouth, was seen only 5 m before the
  // track, too late to give way to the tram (line 17 s 16855).
  // The list is the car's own, written again at each call (#1481): the same way each time in a step, whoever asks.
  _seq(c) {
    const W = (c.ways ||= { seq: [], all: [] }), seq = W.seq;
    let n = way(W, 0, c.path, -c.s, !!c.conn, c.conn); // [path, offset, a junction's connector, that connector]
    let lane = null, off = 0;
    if (c.conn) { lane = c.conn.to; off = c.conn.path.length - c.s; n = way(W, n, lane.path, off, false, null); }
    else if (c.next) {
      off = c.path.length - c.s;
      if (c.plan) { n = way(W, n, c.plan.path, off, true, c.plan); off += c.plan.path.length; }
      lane = c.next;
      n = way(W, n, lane.path, off, false, null);
    }
    if (lane && lane.path.length < 45) {
      if (c.next2 === undefined || c.next2From !== lane) {
        c.next2 = c.turnAhead?.from === lane && !c.turnAhead.forced ? c.turnAhead.to : this._nextOf(c, lane);
        c.next2From = lane; c.turnAhead = null;
      }
      if (c.next2) {
        const cn = this.connector(lane, c.next2);
        off += lane.path.length;
        if (cn) { n = way(W, n, cn.path, off, true, cn); off += cn.path.length; }
        n = way(W, n, c.next2.path, off, false, null);
        // A short second lane can end on the first of a pair of tracks (line 37 seed 4, #1188).
        // Plan through it while the car can wait before both. A car already on the tracks, one
        // following the rails or one that sees both tracks needs no earlier turn decision.
        const last = c.next2, end = off + last.path.length;
        if (c.turnAhead?.from !== last && end < 45 && this.back && this._trackCrossings(last.path).some((x) => x.bOut === last.path.length)) {
          if (seq.length > n) seq.length = n;
          const xs = this._wayCrossings(seq, 45, c);
          if (xs.length === 1 && xs[0].kind === 'cross' && xs[0].dC > c.half && xs[0].dOut === end) {
            const outs = this.nextLanes(last);
            // A forced exit needs no early draw. Leave its normal choice in place on the next lane.
            const forced = outs.length === 1;
            if (outs.length) c.turnAhead = { from: last, to: forced ? outs[0] : this._nextOf(c, last), forced };
          }
        }
        if (c.turnAhead?.from === last) {
          const exit = this.connector(last, c.turnAhead.to);
          if (exit) n = way(W, n, exit.path, end, true, exit);
          n = way(W, n, c.turnAhead.to.path, end + (exit ? exit.path.length : 0), false, null);
        }
      }
    }
    if (seq.length > n) seq.length = n;
    return seq;
  }

  // (_seqAt on one way: _waitBack's `at`)
  _onWay(seq) { return (d) => this._seqAt(seq, d); }

  // the point d m along a car's way (_seq: [path, its start's m from the car's middle]) and its heading; before the way's
  // start and past its end straight on
  _seqAt(seq, d) {
    for (let i = seq.length - 1; i >= 0; i--) {
      if (d < seq[i][1] && i > 0) continue;
      const path = seq[i][0], ls = d - seq[i][1], q = path.at(Math.max(0, Math.min(path.length, ls)));
      const e = ls < 0 ? ls : ls > path.length && i === seq.length - 1 ? ls - path.length : 0;
      return { x: q.x + q.hx * e, y: q.y + q.hy * e, hx: q.hx, hy: q.hy };
    }
    return null;
  }

  // How much farther back than d0 (its middle's m along its way; at(d) the way's point and heading there) a car of half
  // sizes (half, halfW) waits before place x, so that its box keeps WAIT_CLEAR from every body passing over the place
  // (_placeBodies): in steps of half a metre, less than WAIT_BACK (none: 0); never behind dMin (where it stands). Kept by the spot,
  // the car's size and the place (a car standing there asks it every step). The giveway check (tools/bench/giveway.js)
  // reads it for its spots with the reference car.
  _waitBack(x, half, halfW, d0, dMin, at) {
    if (!x || d0 <= dMin) return 0;
    const B = this._placeBodies(x), p0 = at(d0);
    const key = `${B.key}|${half}|${halfW}|${Math.round(p0.x * 4)},${Math.round(p0.y * 4)},${Math.round(p0.hx * 50)},${Math.round(p0.hy * 50)}`;
    const C = (this._waitBacks ||= new Map());
    let back = C.get(key);
    if (back === undefined) {
      for (back = 0; back < WAIT_BACK; back += 0.5) {
        const p = back ? at(d0 - back) : p0, box = { x: p.x, y: p.y, hx: p.hx, hy: p.hy, l: half, w: halfW };
        if (B.list.every((b) => boxesApart(box, b) >= WAIT_CLEAR)) break;
      }
      // (none within WAIT_BACK: a way within the bodies' reach all along, beside the track, as a lane on the rails; the
      // loop's spot stays)
      if (back >= WAIT_BACK) back = 0;
      if (C.size > 20000) C.clear();
      C.set(key, back);
    }
    return Math.min(back, d0 - dMin);
  }

  // the bodies passing over place x: a T3's body with its middle every metre along its route from WAIT_SWEEP m before the
  // stretches of track the place takes up to WAIT_SWEEP m past them (kept per route and stretch)
  _placeBodies(x) {
    let lo = Infinity, hi = -Infinity;
    for (const o of x.spans?.length ? x.spans : [{ lo: x.sx, hi: x.sx }]) { lo = Math.min(lo, o.lo); hi = Math.max(hi, o.hi); }
    lo = Math.round(lo); hi = Math.round(hi);
    const R = (this._bodies ||= new WeakMap());
    if (!R.has(x.rt)) R.set(x.rt, { id: (this._routes = (this._routes || 0) + 1), places: new Map() });
    const r = R.get(x.rt), key = `${r.id}:${lo}:${hi}`;
    let B = r.places.get(key);
    if (!B) {
      const list = [];
      for (let s = Math.max(0, lo - WAIT_SWEEP); s <= Math.min(x.rt.length, hi + WAIT_SWEEP); s++) list.push(bodyAt(x.rt, s));
      B = { key, list };
      r.places.set(key, B);
    }
    return B;
  }

  // Everything a car must not drive into, as boxes with a velocity: the cars of our tram and of the
  // AI trams, and the walkers. _box gives the same pool's boxes in order every step (#723).
  // The city reuses lists of these slots. _obstacleAhead copies what it reports.
  // (the list is as long as the last step's until the cars are in it too: _updateRoadCars cuts it then. Emptied first, its
  // store was allotted anew a dozen times a step as it filled, as every list filled in the steps, #1481)
  _pathObstacles() {
    const out = (this._obstacles ||= []), g = this.game, tram = g.tram;
    this._boxes ||= []; this._nBoxes = 0;
    // (our tram's cars placed by the running gear as the AI trams' are, #602: before, a box on the track's tangent at the
    // car's middle less 0.6 m, which a car beside a tight curve's ends did not see)
    const at = (q, o = [0, 0, 0, 0]) => { const p = this.route.at(q, PW); o[0] = p.x; o[1] = p.y; o[2] = this.ground.profile.height(q); o[3] = 0; return o; };
    this._ourBoxes = tramBoxes(tram.s, tram.cars || 1, at, this._ourBoxes);
    this._tramObstacles(out, this._ourBoxes, tram.v, 'our tram', undefined);
    for (const list of [this.ahead, this.oncoming]) {
      for (const t of list) if ((t.alpha ?? 0) >= 0.3 && t.boxes) this._tramObstacles(out, t.boxes, t.v, 'tram', t);
    }
    this._othersNow = this.others?.() || [];
    for (const t of this._othersNow) this._tramObstacles(out, t.boxes, t.v, 'tram', t);
    const slots = this.slots;
    if (slots) for (let i = 0; i < slots.length; i++) {
      const w = slots[i];
      if (!w || !(w.alpha > 0.5) || w.x === undefined) continue;
      const o = this._box(out);
      o.x = w.x; o.y = w.y; o.z = w.z ?? NaN; o.hx = 1; o.hy = 0; o.l = 0.4; o.w = 0.4; o.vx = 0; o.vy = 0;
      o.what = 'walker'; o.car = undefined; o.walker = w; o.tram = undefined;
    }
    return out;
  }

  // a tram's cars (their boxes, tramBoxes) going v m/s among the obstacles
  _tramObstacles(out, boxes, v, what, tram) {
    for (let k = 0; k < boxes.length; k++) {
      const b = boxes[k], o = this._box(out), hx = b.hx, hy = b.hy;
      o.x = b.x; o.y = b.y; o.z = b.z ?? NaN; o.hx = hx; o.hy = hy; o.l = 7.2; o.w = 1.3; o.vx = hx * v; o.vy = hy * v;
      o.what = what; o.car = undefined; o.walker = undefined; o.tram = tram;
    }
  }

  // Timetable trams all see the same traffic between updates. Project the live cars once, in
  // fleet order (ties), keeping the boxes private to this traffic instance (#705).
  tramCars() {
    const boxes = this._tramCars ||= [];
    let i = 0;
    for (const c of this.cars) {
      if (!c.active || c.alpha < 0.5 || !c.path) continue;
      const p = this.carPoint(c, boxes[i] ||= { x: 0, y: 0, hx: 0, hy: 0, car: null, l: 0, w: 0 });
      p.car = c; p.l = c.half; p.w = tramHalfW(c);
      i++;
    }
    boxes.length = i;
    return boxes;
  }

  // and the walkers it asks about, out of the ground: the first n of `list`, their places x, y in `at`. Read from the
  // walkers themselves by every tram, 400 of them for each of 30 trams, the numbers were made anew at each look (#1481).
  tramWalkers() {
    const W = (this._tramWalkers ||= { n: 0, list: [], at: new Float64Array(0) }), slots = this.slots || [];
    if (W.at.length < 2 * slots.length) W.at = new Float64Array(2 * slots.length);
    let n = 0;
    for (let i = 0; i < slots.length; i++) {
      const w = slots[i];
      if (!w || w.alpha < 0.5 || w.x === undefined) continue;
      W.list[n] = w; W.at[2 * n] = w.x; W.at[2 * n + 1] = w.y;
      n++;
    }
    W.n = n;
    return W;
  }

  // What stands in another tram's way (#1193). Across its track the nearest centre wins
  // (cars before walkers). A car along the track can beat that only with a strictly nearer
  // rear. Keep these decisions separate even though the two searches now share one pass.
  // `railZ(s)`: the track's height there, where known (a walker on another level is not in the way, #449)
  inWay(rt, s0, look, cars = this.tramCars(), walkers = this.tramWalkers(), railZ = null) {
    // (the nearest across it, and the nearest along it: whom, its s and half length; Infinity while none)
    let best = null, bestS = Infinity, bestHalf = 0, walker = false, along = null, alongS = Infinity, alongHalf = 0;
    const p0 = rt.at(s0, PW), x0 = p0.x, y0 = p0.y, r = look + 15, s1 = s0 + look;
    for (let i = 0; i < cars.length; i++) {
      const p = cars[i];
      if (Math.abs(p.x - x0) > r || Math.abs(p.y - y0) > r) continue;
      const c = p.car, half = c.half, width = BODY_W + half + 1;
      const n = rt.nearest(p.x, p.y, NEAR_A, width);
      if (n && n.s > s0 && n.s <= s1 && n.s < bestS && boxesApart(p, bodyAt(rt, n.s, BODY)) < SIDE_BY_SIDE) { best = c; bestS = n.s; bestHalf = half; }
      const a = rt.nearestOnHeading(p.x, p.y, p.hx, p.hy, CAR_ALIGN, width, NEAR_B);
      if (a && a.s > s0 && a.s <= s1 && (!along || a.s - half < alongS - alongHalf)
        && (a.d < RAILS || (a.d < width && boxesApart(p, bodyAt(rt, a.s, BODY)) < SIDE_BY_SIDE))) { along = c; alongS = a.s; alongHalf = half; }
    }
    const at = walkers.at;
    for (let i = 0; i < walkers.n; i++) {
      const x = at[2 * i], y = at[2 * i + 1];
      if (Math.abs(x - x0) > r || Math.abs(y - y0) > r) continue;
      const n = rt.nearest(x, y, NEAR_A, BODY_W + 1);
      if (n && n.s > s0 && n.s <= s1 && n.d < BODY_W + WAY_CLEAR && n.s < bestS
        && !(railZ && Math.abs(walkers.list[i].z - railZ(n.s)) > LEVEL_APART)) { best = walkers.list[i]; bestS = n.s; bestHalf = 0.3; walker = true; }
    }
    if (along && (!best || alongS - alongHalf < bestS - bestHalf)) return { s: alongS, half: alongHalf, who: along, kind: 'car' };
    return best && { s: bestS, half: bestHalf, who: best, kind: walker ? 'walker' : 'car' };
  }

  // the pool's next box, put in `out`, for its caller to write: x, y, z (NaN: not known, on no other level), its heading,
  // its half length l and half width w, its velocity, what it is and whose
  _box(out) {
    const n = this._nBoxes++;
    return (out[n] = (this._boxes[n] ||= { x: 0, y: 0, z: 0, hx: 0, hy: 0, l: 0, w: 0, vx: 0, vy: 0, what: null, car: undefined, walker: undefined, tram: undefined, scanX: NaN, scanY: NaN }));
  }

  // a car's middle: its way's point c.s m along, moved its place across (c.d m right of the heading, #1191); `out` as
  // Path.at's
  carPoint(c, out) {
    const p = c.path.at(c.s, out);
    if (c.d) { p.x += p.hy * c.d; p.y -= p.hx * c.d; }
    return p;
  }

  // where a city lane runs beside a track (#1191): every ACROSS_STEP m along it, the signed distance from its middle to the
  // nearest centre of our route's or the opposite route's track along it (m, + right of its heading; NaN: none within
  // ACROSS_NEAR), and its strip's half width there. Read when a car first drives it; null where no track runs along it
  _across(lane) {
    if (lane.across !== undefined) return lane.across;
    if (!lane.wAt) return (lane.across = null);
    const n = Math.floor(lane.path.length / ACROSS_STEP) + 1, t = new Float64Array(n).fill(NaN), half = new Float64Array(n);
    let any = false;
    for (let i = 0; i < n; i++) {
      const s = Math.min(lane.path.length, i * ACROSS_STEP), q = lane.path.at(s);
      half[i] = lane.wAt(s) / 2;
      for (const rt of [this.route, this.back]) {
        const m = rt && rt.nearest(q.x, q.y);
        if (!m || m.d > ACROSS_NEAR) continue;
        const a = rt.at(m.s);
        if (Math.abs(a.hx * q.hx + a.hy * q.hy) < ACROSS_ALIGN) continue;
        const sd = (a.x - q.x) * q.hy - (a.y - q.y) * q.hx;
        if (Number.isNaN(t[i]) || Math.abs(sd) < Math.abs(t[i])) { t[i] = sd; any = true; }
      }
    }
    return (lane.across = any ? { t, half } : null);
  }

  // where car c wants its middle across its strip (m right of its heading, #1191): beside a track its side ACROSS_CLEAR
  // clear of a passing body, as far as the strip has room, over the stretch it reaches soon; else its strip's middle. On a
  // path through a junction, the middle
  _acrossWant(c) {
    if (c.conn || this.switchedOff?.has('across')) return 0;
    const A = this._across(c.lane);
    if (!A) return 0;
    const need = BODY_W + ACROSS_CLEAR + tramHalfW(c), ahead = c.s + ACROSS_LOOK + 2 * (c.vNow ?? 0);
    const i1 = Math.min(A.t.length - 1, Math.ceil(ahead / ACROSS_STEP));
    let want = 0;
    for (let i = Math.max(0, Math.floor(c.s / ACROSS_STEP)); i <= i1; i++) {
      const t = A.t[i], at = Math.abs(t);
      if (!(at >= RAILS && at < need)) continue; // (none there, or on the rails: a shared lane's car stays on them)
      const room = Math.max(0, A.half[i] - c.halfW - KERB_GAP), w = Math.max(-room, Math.min(room, t - Math.sign(t) * need));
      if (Math.abs(w) > Math.abs(want)) want = w;
    }
    return want;
  }

  // An AI tram whose body, where it stands or will stand (its stop point within 150 m), lies over car c's way (seq, as _seq
  // gives it) from `from` to `to` m from its middle, its box's width there; or null (#1191)
  _tramInWay(c, seq, from, to) {
    if (!this.ahead.length && !this.oncoming.length) return null;
    for (const [list, rt] of [[this.ahead, this.route], [this.oncoming, this.back]]) {
      if (!rt) continue;
      for (const t of list) {
        if ((t.alpha ?? 0) < 0.3) continue;
        const s = t.v < 1 ? t.s : t.stop && t.stop.s - t.s < 150 ? t.stop.s : null;
        if (s === null) continue;
        const boxes = boxesOn(rt, s, t.cars);
        for (let d = Math.max(0, from); d <= to; d += 1) {
          const q = this._seqAt(seq, d);
          if (!q) break;
          const box = { x: q.x, y: q.y, hx: q.hx, hy: q.hy, l: 0.5, w: tramHalfW(c) };
          if (boxes.some((b) => boxesApart(box, { ...b, l: BODY_L, w: BODY_W }) < SIDE_BY_SIDE)) return t;
        }
      }
    }
    return null;
  }

  // a stop with no platform on the car's way within 60 m whose area a tram holds (_stopHeld): [m for following() to halt
  // with its front 1 m short of the area, the tram], or null. A car in the area already, or too close to stop short of
  // it (as on amber), drives on; one held keeps to it until the tram lets it go, also if it crept past (c.stopHold). #1191
  _stopGap(c) {
    const H = this.ground.roadHeights;
    if (!H || !H.stopLane || !H.stopLane.size || this.switchedOff?.has('stopHold')) return null;
    if (H.stopLanesOf != null && this.city?.build != null && H.stopLanesOf !== this.city.build) {
      if (!this._stopWarned) { this._stopWarned = true; console.warn(`the tiles' stop lanes are of lanes ${H.stopLanesOf}, data/city.lanes.json is ${this.city.build}`); }
      return null;
    }
    for (let k = 0; k < (c.conn ? 1 : 2); k++) { // (its lanes on its way, each with the m to its start)
      const lane = c.conn ? c.conn.to : k ? c.next : c.lane, recs = lane && H.stopLane.get(lane.ln);
      if (!recs) continue;
      const off = c.conn ? c.conn.path.length - c.s : k ? c.toEnd + (c.plan ? c.plan.path.length : 0) : -c.s;
      for (const r of recs) {
        const A = this._stopArea(r);
        if (!A || A.lane !== lane) continue;
        const front = off + A.lo - c.half - 1;
        if (front > 60 || (front < -0.5 && c.stopHold !== r)) continue;
        const t = this._stopHeld(A);
        if (!t) continue;
        const v = c.vNow ?? 0;
        if (c.stopHold !== r && front < (v * v) / 6) continue;
        c.stopHold = r;
        return [Math.max(0, front) + 8, t];
      }
    }
    c.stopHold = null;
    return null;
  }

  // a stop record's area (src/roadHeights.js stopLane): its lane, the span on it (lo..hi, m along the lane), the track
  // beside it going the lane's way and the span on that (a..b); null for a lane on the rails (STOP_PASS: its cars are
  // behind the tram anyway), one this traffic does not hold, or one by no track of ours
  _stopArea(r) {
    const M = (this._stopAreas ||= new WeakMap());
    if (M.has(r)) return M.get(r);
    let A = null;
    if (!this._byLn) { this._byLn = new Map(); for (const l of this.laneList || []) if (!this._byLn.has(l.ln)) this._byLn.set(l.ln, l); }
    const lane = r[4] / 100 > STOP_PASS ? this._byLn.get(r[1]) : null;
    if (lane && lane.sOf) {
      const s0 = lane.sOf(r[2] / 100), s1 = lane.sOf(r[3] / 100);
      const lo = Math.max(0, Math.min(s0, s1)), hi = Math.min(lane.path.length, Math.max(s0, s1)), p = lane.path.at(lo), q = lane.path.at(hi);
      // (on a run the tile and the call have the same stop id; the line game needs the track to identify it)
      if (this.game.stopStart) A = { lane, lo, hi, id: r[0] };
      else for (const rt of [this.route, this.back]) {
        const a = rt && rt.nearest(p.x, p.y), b = rt && rt.nearest(q.x, q.y);
        if (!a || !b || a.d > 12 || b.d > 12) continue;
        const h = rt.at((a.s + b.s) / 2);
        if (h.hx * p.hx + h.hy * p.hy < 0.7) continue;
        A = { lane, lo, hi, rt, a: Math.min(a.s, b.s), b: Math.max(a.s, b.s) };
        break;
      }
    }
    M.set(r, A);
    return A;
  }

  // the tram holding a stop's area (_stopArea), or null: one heading for its stop point by the area from STOP_ENTER m
  // before it, or standing there, until it moves again (ours: departClock, set as it moves off served; an AI tram: its
  // dwell over)
  _stopHeld(A) {
    if (this.game.stopStart) {
      const start = this.game.stopStart(A.id), tr = this.game.tram;
      return start != null && tr.s > start - STOP_ENTER ? tr : null;
    }
    const by = (x) => x >= A.a - 2 && x <= A.b + STOP_AREA, near = (front, x) => front > A.a - STOP_ENTER && front < x + 3;
    if (A.rt === this.route) {
      const tr = this.game.tram, st = this.game.stops?.[this.game.nextStop];
      if (tr && st && st.departClock == null && by(st.target) && near(tr.s, st.target)) return tr;
    }
    for (const t of A.rt === this.route ? this.ahead : this.oncoming) {
      if ((t.alpha ?? 1) < 0.3) continue;
      if (t.dwell > 0 ? by(t.s) && t.s > A.a - 1 : t.stop?.why === 'stop' && by(t.stop.s) && near(t.s, t.stop.s)) return t;
    }
    return null;
  }

  // m along its edge of the place s m along city lane `lane` (its sOf's inverse, #1191)
  _mOf(lane, s) {
    let a = lane.lo, b = lane.hi;
    const up = lane.sOf(b) >= lane.sOf(a);
    for (let k = 0; k < 30; k++) { const m = (a + b) / 2; if ((lane.sOf(m) < s) === up) a = m; else b = m; }
    return (a + b) / 2;
  }

  // whether car c changes lane now (#1191): to the lane beside it, left first, past `lead` (gap m ahead on its way) standing
  // STOPPED s for nothing on its way or to turn, or FASTER m/s slower within FASTER_GAP m where the lane beside leaves
  // more room; where that lane has room for it (the cars there as the step began). { to, from, d (m across to its
  // middle), why } or null
  _wantChange(c, lead, gap, live) {
    const A = c.lane;
    if (c.conn || !A || (!A.left && !A.right) || this.switchedOff?.has('change') || !lead || gap === null || gap > 40) return null;
    if (c.toEnd < CHANGE_ROOM || this.game.clock - (c.changedAt ?? -Infinity) < CHANGE_AGAIN) return null;
    const v = c.vNow ?? 0, vl = lead.vNow ?? 0;
    const why = vl < 0.3 && (lead.stood || 0) >= STOPPED && (lead.why === 'speed' || lead.why === 'junction') ? 'pass'
      : gap < FASTER_GAP && vl < c.v - FASTER && v > FASTER ? 'faster' : null;
    if (!why) return null;
    const m = this._mOf(A, c.s), pA = A.path.at(c.s);
    for (const B of [A.left, A.right]) {
      if (!B || m < Math.max(B.lo, B.m0) + 1 || m > Math.min(B.hi, B.m1) - CHANGE_ROOM) continue;
      const sB = B.sOf(m);
      let ahead = Infinity, ok = true;
      for (const o of live) {
        if (o === c) continue;
        const at = o.path === B.path ? o.s : o.change?.to === B ? B.sOf(this._mOf(o.lane, o.s)) : null;
        if (at === null) continue;
        const ov = o.vNow ?? 0;
        if (at >= sB) {
          const d = at - sB - o.half - c.half;
          ahead = Math.min(ahead, d);
          if (d < Math.max(6, v)) { ok = false; break; }
        } else if (sB - at - o.half - c.half < Math.max(6, ov * 1.5 + (ov - v) * 2)) { ok = false; break; }
      }
      if (!ok || (why === 'faster' && ahead < gap + 15)) continue;
      const pB = B.path.at(sB);
      // On the city's page leave a tram on the other lane the same room as a car. The lane can look empty
      // of cars while our set or a timetable tram occupies it. On city17 two passing cars braked halfway
      // across the strip, one inside both cars of 17/34 and one inside ours on Čechův most (#1193).
      if (this.others && this._obstacles.some((b) => {
        if (b.what !== 'tram' && b.what !== 'our tram') return false;
        if (c.z !== undefined && Math.abs(b.z - c.z) > LEVEL_APART) return false;
        const along = (b.x - pB.x) * pB.hx + (b.y - pB.y) * pB.hy, speed = Math.hypot(b.vx, b.vy);
        const room = along > 0 ? Math.max(6, v) : Math.max(6, speed * 1.5 + (speed - v) * 2);
        if (Math.abs(along) > room + c.half + b.l + b.w) return false;
        return boxesApart({ ...pB, l: c.half + room, w: tramHalfW(c) }, b) < SIDE_BY_SIDE;
      })) continue;
      return { to: B, from: A, d: (pB.x - pA.x) * pA.hy - (pB.y - pA.y) * pA.hx, why };
    }
    return null;
  }

  // car c onto the lane it changes to, at the same place along their edge, its place across kept (#1191)
  _changeLane(c) {
    const { to: B, d } = c.change;
    if (c.change.why === 'turn') this.turns.handedOver(c.change);
    c.s = Math.max(0, Math.min(B.path.length, B.sOf(this._mOf(c.lane, c.s))));
    c.d -= d;
    c.lane = B; c.path = B.path; c.road = B.road; c.dir = B.dir;
    c.next = undefined; c.next2 = undefined; c.next2From = null; c.turnAhead = null; c.plan = null; c.lightGo = null; c.lightHold = null;
    c.change = null; c.changedAt = this.game.clock;
    this.laneChanges = (this.laneChanges || 0) + 1;
  }

  // The last live.length boxes are the cars, in live order. The pool rewrites
  // every box in place, so the lists always read this tick's positions. Rebuild
  // early if the layout changed or either centre used more than its margin.
  _scanObstacles(live, boxes, dt) {
    const first = boxes.length - live.length;
    if (this._scanLeft > dt + 1e-9 && this._boxCount === boxes.length && this._firstCar === first) {
      let valid = true;
      for (let i = 0; i < boxes.length; i++) {
        const o = boxes[i];
        if (!(Math.abs(o.x - o.scanX) <= CAR_PAD && Math.abs(o.y - o.scanY) <= CAR_PAD)) { valid = false; break; }
      }
      if (valid) { this._scanLeft -= dt; return; }
    }
    this._scanLeft = CAR_SCAN; this._boxCount = boxes.length; this._firstCar = first;
    for (let i = 0; i < boxes.length; i++) { const o = boxes[i]; o.scanX = o.x; o.scanY = o.y; }
    const lists = this._carLists ||= [], reach = OBSTACLE_BOX + 2 * CAR_PAD;
    for (let i = 0; i < live.length; i++) {
      const p = boxes[first + i], list = lists[i] ||= [], x = p.x, y = p.y;
      let n = 0;
      for (let k = 0; k < boxes.length; k++) { const o = boxes[k]; if (Math.abs(o.x - x) <= reach && Math.abs(o.y - y) <= reach) list[n++] = o; }
      if (list.length > n) list.length = n;
    }
  }

  // the first obstacle on a car's path within 40 m: gap to it (bumper to bumper) and its speed
  // along the car's heading
  _obstacleAhead(c, seq, obstacles) {
    const p0 = this.carPoint(c, PA);
    // (something whose centre is behind the car can never be in its way: a car beside the front of
    // a tram waited for it while the tram waited for the car)
    // (nor something on another level: the bridge above, the road below)
    // (nor a car behind it on its own path, however near: one 0.95 m behind on the same lane, the two inside each other
    // after a merge, was in its way here and it in that one's; the circle let the one behind go, which the one ahead on
    // its own path still held, and our tram stood behind the two for good, line 17 s 18762, seed 13, #602)
    // (the first n of `near`: never cut, its store stays)
    const near = this._nearObstacles ||= [], x0 = p0.x, y0 = p0.y, ux = p0.hx, uy = p0.hy, z0 = c.z ?? NaN;
    let n = 0;
    for (let i = 0; i < obstacles.length; i++) {
      const o = obstacles[i], dx = o.x - x0, dy = o.y - y0;
      if (Math.abs(dx) < OBSTACLE_BOX && Math.abs(dy) < OBSTACLE_BOX && dx * ux + dy * uy > -1
        && !(Math.abs(o.z - z0) > LEVEL_APART)
        && !(o.car && o.car.path === c.path && o.car.s < c.s)) near[n++] = o;
    }
    if (!n) return null;
    // At Kobylisy two lanes, 1.66 and 0.71 m, ended the plan just before a standing tram. A car saw 17/5 only
    // after the turn at 8.5 m/s and stopped inside its tail. Look for timetable trams along the only exit without
    // making a turn choice or changing whom the car follows past the junction (#1193).
    let planned = Infinity;
    if (this._othersNow.length) {
      let theirs = false;
      for (let i = 0; i < n && !theirs; i++) theirs = !!near[i].tram?.view;
      if (theirs) {
        const last = seq[seq.length - 1];
        planned = last[1] + last[0].length;
        if (planned < 40) seq = this._forcedExits(c, seq, 40);
      }
    }
    const half = c.half, halfW = c.halfW, dq = c.change ? c.change.d : c.d; // (where it is across its strip; changing lane, where it goes, #1191)
    for (let d = 2; d <= 40; d += 2) {
      let q = null;
      for (let k = 0; k < seq.length; k++) {
        const path = seq[k][0], ls = d - seq[k][1];
        if (ls >= 0 && ls <= path.length) { q = path.at(ls, PB); break; }
      }
      if (!q) return null;
      if (dq) { q.x += q.hy * dq; q.y -= q.hx * dq; }
      const qx = q.x, qy = q.y, qhx = q.hx, qhy = q.hy;
      for (let i = 0; i < n; i++) {
        const o = near[i];
        if (o.car === c || (d > planned && !o.tram?.view)) continue;
        const dx = qx - o.x, dy = qy - o.y;
        // (a walker going along beside its path, clear of its body, on a footway, not a crossing: passed, as on a kerb.
        // #683: a sidewalk 1.3 m from an edge lane's centre, walkers streaming along it held a car for good, line 9
        // s 11447, seed 5)
        if (o.walker && !o.walker.walk?.cross && Math.abs(o.walker.hx * qhx + o.walker.hy * qhy) > 0.8
          && Math.abs(dx * qhy - dy * qhx) > halfW + 0.2) continue;
        // (a walker is as wide as long: the car's box lies along the car's way. Laid along the walker's axes, the map's, a car
        // going north or south stopped for one 3 m beside it: the walkers at their red before our tracks at Kobylisy, #1160)
        // (one walking towards its way counts as far aside as it comes in STEP_OUT s, whichever way the car goes; one that
        // waits, goes along or away does not: line 9's cars turning into walkers on a crossing, 12 -> 22 a run without it)
        const w = o.walker, ax = w ? qhx : o.hx, ay = w ? qhy : o.hy, across = -dx * ay + dy * ax;
        const steps = w && !w.waitKerb && !w.leave ? Math.max(0, (-w.hx * ay + w.hy * ax) * Math.sign(across)) * (w.v ?? 0) * STEP_OUT : 0;
        if (Math.abs(dx * ax + dy * ay) < o.l + half && Math.abs(across) < o.w + (o.tram || o.what === 'our tram' ? tramHalfW(c) : halfW) + 0.1 + (steps || 0)) {
          return { gap: d - 2.6, v: Math.max(0, o.vx * qhx + o.vy * qhy), car: o.car, what: o.what, walker: o.walker, tram: o.tram };
        }
      }
    }
    return null;
  }

  // past the end of the current path: lane -> connector -> next lane; at the edge of the data the
  // car rolls on straight while fading out
  _advance(c) {
    const over = c.s - c.path.length;
    c.change = null; // (#1191: a lane change ends with its lane)
    // (onto the next lane: the one after it, if already chosen in _seq, stays the plan)
    const keep = (lane) => (c.next2From === lane ? c.next2 : undefined);
    if (c.conn) {
      c.lane = c.conn.to; c.conn = null; c.next = keep(c.lane);
    } else {
      if (c.next === undefined) c.next = this._nextOf(c, c.lane);
      if (!c.next) {
        const end = c.path.at(c.path.length);
        c.active = false;
        c.s = c.path.length;
        c.coast = { x: end.x, y: end.y, hx: end.hx, hy: end.hy, d: over };
        return;
      }
      const conn = this.connector(c.lane, c.next);
      if (conn) c.conn = conn;
      else { c.lane = c.next; c.next = keep(c.lane); }
    }
    c.path = c.conn ? c.conn.path : c.lane.path;
    c.road = c.lane.road; c.dir = c.lane.dir;
    c.s = over;
  }

  // The footway network, as the build linked it (tools/network.py link_walks): the walks are pieces (OSM footways, the
  // sidewalks of each street side, cut where the survey has no sidewalk) and every end links to the other walks passing
  // within 3 m of it, else to the nearest one within 15 m (across a side street), by a short straight link walk, never
  // across the tram's tracks. walk.links = [at its start, at its end], each a list of { walk, s }; a link walk
  // (walk.link) is a walk of its own, linked at both ends.
  // Doors: where a building meets the footway network (tools/network.py find_doors), for walkers to come out of and go
  // into. this.doors: { walk, s, x, y, ix, iy } (ix, iy: 1.5 m inside the building), by 50 m cell in this.doorIdx;
  // walk.doors: those on it, by s.
  _loadDoors(N) {
    for (const w of this.walks) if (!w.link) w.doors = [];
    this.doors = [];
    this.doorIdx = new Map();
    for (const [k, s, x, y, ix, iy, metro] of N.doors) {
      const door = { walk: this.walks[k], s: s / 100, x: x / 100, y: y / 100, ix: ix / 100, iy: iy / 100 };
      if (metro) door.metro = true;
      this.doors.push(door);
      door.walk.doors.push(door);
      const kk = `${Math.floor(door.x / 50)},${Math.floor(door.y / 50)}`;
      if (!this.doorIdx.has(kk)) this.doorIdx.set(kk, []);
      // (a metro entrance, #683: METRO_DOORS times a building's door, where the walkers come from and go to)
      for (let n = metro ? METRO_DOORS : 1; n > 0; n--) this.doorIdx.get(kk).push(door);
    }
    for (const w of this.walks) w.doors?.sort((a, b) => a.s - b.s);
  }

  // D2, traffic lights. The junction controllers are the street signals' (game._runController); the build bound each
  // lane ending at a junction of such a signal to it (tools/network.py Signals: the game's signals, each lane's stop
  // line `back` m before its end, OSM's or the junction's edge, never on a zebra): 'along' the tram street (green with
  // the trams going straight, the opposite direction's GO; amber while it blinks) or 'cross' (green in the cross phase,
  // 3 s amber, 3 s all red). lane.light = { sig, kind, head, back, src }; a car signal head 4 m past each stop line,
  // 2.2 m right of the lane, on the street's surface (read at the load). (On-demand and single-track signals have no car
  // approaches.)
  // Pedestrian signal heads at OSM's signalled crossings (data/lineN.signals.json) of one of our signals: one on each
  // kerb of the street the node lies on, facing the people waiting across. Phases as _pedRed: walking across the tram
  // street (or a road along it) with the cross phase, across a side street with the trams going straight.
  // this.pedCross: [{ x, y, cx, cy, sig, along, heads }].
  _loadSignals(N, cityHeads = null) {
    // (a signal by its index in the line data: game.js keeps it on each of its signals)
    const sigOf = new Map(this.game.signals.filter((s) => s.i !== undefined).map((s) => [s.i, s]));
    const sig = (i) => {
      const s = sigOf.get(i);
      if (!s) throw new Error(`line ${this.game.data.line}: the network binds signal ${i}, the game has none such: the network is older than the data (python -P -E tools/network.py --lines ${this.game.data.line})`);
      return s;
    };
    // (each head on the street's surface, the build's: tools/network.py heights, #682)
    // (the heads for the drawing, src/trafficView.js: world x, z, the street's height h, the turn `face` about the vertical)
    const head = (h) => ({ x: h.p[0] / 100, z: -h.p[1] / 100, h: h.z / 100, face: h.face / 1000 });
    this.lightLanes = [];
    this.lightSigs = [];
    // (the city's lanes: their own lights, _cityLights, #1190)
    for (const L of this.city ? [] : N.lights) {
      const lane = this.laneList[L.lane];
      lane.light = { sig: sig(L.sig), kind: L.kind, head: L.head, back: L.back / 100, src: L.src };
      this.lightLanes.push(lane);
    }
    for (const { sig: i } of N.lightSigs) {
      const s = sig(i), P = this.route.at(s.cross), h = this.route.heading(s.cross, 6);
      this.lightSigs.push({ sig: s, x: P.x, y: P.y, hx: h.hx, hy: h.hy });
    }
    this.heads = this.city ? [] : N.heads.map(head);
    this.pedCross = N.pedCross.map((c) => ({ x: c.p[0] / 100, y: c.p[1] / 100, cx: c.c[0] / 1e4, cy: c.c[1] / 1e4, sig: sig(c.sig), along: c.along, heads: c.heads }));
    this.pedHeads = N.pedHeads.map(head);
    if (this.city) { this._cityLights(this.city, cityHeads); if (this.foot) this._cityWalkLights(cityHeads); return; }
    const osm = this.lightLanes.filter((l) => l.light.src === 'osm').length;
    console.log(`traffic lights: ${N.heads.length} car heads at ${this.lightSigs.length} junctions (stop lines: ${osm} from OSM, ${this.lightLanes.length - osm} at the junction edge); pedestrian signals: ${N.pedHeads.length} heads at ${this.pedCross.length} crossings`);
  }

  // The city's lights (#1190): a lane's light is its approach's car head's group (data/city.lanes.json `group`, an index
  // into `groups`), shown by its junction's controller (src/junction.js), which the line game runs for every junction a
  // lane read here has a group of (src/lineJunctions.js carGroups); its stop line the approach's stop place (`stops`, mm
  // along the lane's edge): lane.light = { group, J, head, back, src: 'city' }. A lane with no group, or whose junction
  // runs no controller (?junctions=0), has none: it gives way (no stand-in rule, the record's §2). The heads drawn: the
  // car heads of those groups (data/city.heads.json) at their poles, facing their approach; this.headLights [head, light]
  // sets each one's aspect (src/trafficView.js).
  _cityLights(C, H) {
    const gOf = new Map(), stopOf = new Map();
    for (const [ln, g] of C.group || []) gOf.set(ln, C.groups[g]);
    for (const [ln, mm] of C.stops || []) stopOf.set(ln, mm / 1000);
    const want = new Set();
    for (const lane of this.laneList) { const g = gOf.get(lane.ln); if (g) want.add(g); }
    const J = this.game.junctions?.carGroups ? this.game.junctions.carGroups([...want].sort()) : new Map();
    const R = this.cityRoads, headOf = new Map();
    this.headLights = [];
    this.headsPlaced = [];
    for (const h of H?.heads || []) {
      if (h.kind !== 'car' || !h.pole || !J.has(h.group)) continue;
      const road = this.roadOf?.get(h.stop?.[0]);
      let face = 0;
      if (road && h.stop) { // (facing the cars that come to its stop line: against its edge's way there)
        const q = road.path.at(h.stop[1] / 1000), d = h.stop[2] < 0 ? -1 : 1;
        face = Math.atan2(-q.hx * d, q.hy * d);
      } else if (R) continue;
      const [x, y] = h.pole;
      if (!headOf.has(h.group)) headOf.set(h.group, []);
      headOf.get(h.group).push(this.heads.length);
      this.headLights.push([this.heads.length, { group: h.group, J: J.get(h.group) }]);
      // (its height once its tile holds the ground's lookup: Start reads no ground past its window, #658; the view places
      // it then, this.headsPlaced)
      const head = { x, z: -y, h: null, face }, i = this.heads.length;
      this.heads.push(head);
      const place = () => { head.h = this.ground.surface(x, y); this.headsPlaced.push(i); };
      if (this.ground.later) this.ground.later(x, y, place); else place();
    }
    let n = 0;
    for (const lane of this.laneList) {
      const g = gOf.get(lane.ln), ctl = g && J.get(g);
      if (!ctl) continue;
      const stop = stopOf.get(lane.ln);
      let back = stop === undefined ? 0 : Math.max(0, Math.min(lane.path.length, lane.path.length - lane.sOf(stop)));
      // (outside its edge: the line lies that far before the lane, which its cars come onto past it, #1035)
      const len = R?.edges.length[lane.k] / 1000, out = lane.dir > 0 ? -stop : stop - len;
      if (out > 0) back = lane.path.length + out + (lane.dir > 0 ? lane.lo : len - lane.hi);
      lane.light = { group: g, J: ctl, head: headOf.get(g)?.[0] ?? -1, back, src: 'city' };
      this.lightLanes.push(lane);
      n++;
    }
    console.log(`traffic lights (the city's lanes): ${n} lanes of ${want.size} groups, ${J.size} with a controller, at ${new Set(J.values()).size} junctions; ${this.heads.length} car heads; pedestrian signals: ${this.pedHeads.length} heads at ${this.pedCross.length} crossings`);
  }

  // The walkers' heads where the walkers cross by their groups (the tiles' footways, #1192): data/city.heads.json's heads
  // of kind 'walk' within the city's reach, each at its pole facing the walkers across (`faces`), shown by its group's
  // controller (src/lineJunctions.js walkGroup, made here in the heads' order), standing once its tile holds the
  // ground's lookup (this.pedPlaced). The line's own (data/lineN.network.json pedCross) are not drawn then.
  _cityWalkLights(H) {
    const LJ = this.game.junctions;
    this.pedCross = [];
    this.pedHeads = [];
    this.pedLights = []; // [head index, group, J]
    this.pedPlaced = [];
    if (!LJ?.walkGroup) return;
    for (const h of H?.heads || []) {
      if (h.kind !== 'walk' || !h.pole || !h.faces || (this.cityArea && !this.cityArea(h.pole[0], h.pole[1]))) continue;
      const J = LJ.walkGroup(h.group);
      if (!J) continue;
      const [x, y] = h.pole, fx = h.faces[0] - x, fy = h.faces[1] - y;
      const head = { x, z: -y, h: null, face: Math.atan2(fx, -fy) }, i = this.pedHeads.length;
      this.pedHeads.push(head);
      this.pedLights.push([i, h.group, J]);
      const place = () => { head.h = this.ground.surface(x, y); this.pedPlaced.push(i); };
      if (this.ground.later) this.ground.later(x, y, place); else place();
    }
  }

  // the light an approach shows: 'green' | 'amber' | 'red' | 'redamber' (the last 2 s before green)
  lightAspect(L) {
    if (L.J) { const a = L.J.aspect(L.group); return a === 'green' || a === 'amber' || a === 'redamber' ? a : 'red'; } // (the city's, #1190)
    const sig = L.sig, Y = sig.cycle, t = sig.t;
    if (sig.jn) return this.game.junctions.carAspect(sig, L.kind); // (its junction's car groups, src/lineJunctions.js)
    if (L.kind === 'along') return sig.backState === 'go' ? 'green' : sig.backState === 'warn' ? 'amber' : Y.C - t < 2 ? 'redamber' : 'red';
    if (t >= Y.cross && t < Y.C - 6) return 'green';
    if (t >= Y.C - 6 && t < Y.C - 3) return 'amber';
    return t >= Y.cross - 2 && t < Y.cross ? 'redamber' : 'red';
  }

  // a crossing's pedestrian aspect (green while its walkers may go)
  pedAspect(x) {
    const sig = x.sig, Y = sig.cycle, t = sig.t;
    if (sig.jn) return this.game.junctions.walkAspect(sig, x.along);
    return (x.along ? sig.backState === 'go' : t >= Y.cross && t < Y.C - 6) ? 'green' : 'red';
  }

  // a walker at the kerb by a controlled junction, about to cross heading (hx, hy): red for it? Across
  // the tram street it walks with the cross phase, across the side street with the trams going straight.
  // (At a crossing with pedestrian heads, those decide: within 6 m of its node, walking along it.)
  _pedRed(x, y, hx, hy) {
    for (const c of this.pedCross || []) {
      if (Math.hypot(x - c.x, y - c.y) < 6 && Math.abs(hx * c.cx + hy * c.cy) > 0.7) return this.pedAspect(c) === 'red';
    }
    for (const L of this.lightSigs) {
      if (Math.hypot(x - L.x, y - L.y) > 30) continue;
      const sig = L.sig, Y = sig.cycle, t = sig.t;
      if (sig.jn) return this.game.junctions.walkAspect(sig, Math.abs(hx * L.hx + hy * L.hy) >= 0.5) === 'red';
      if (Math.abs(hx * L.hx + hy * L.hy) < 0.5) return !(t >= Y.cross && t < Y.C - 6); // across the tram street
      return sig.backState !== 'go'; // along it: across the side street
    }
    return false;
  }

  // (#1192) a walker at the end of a crossing of the tiles' footways (src/footways.js: its walk's `cross`) with walkers'
  // groups: red for it while none of its groups whose junction runs a controller shows green (src/lineJunctions.js
  // walkGroup). It presses the button once, on reaching the crossing (the group asks for its stage, src/junction.js
  // request). A crossing whose groups no controller runs has no light here: the walker waits for a gap, as at one with
  // none. (w.why 'light' where red.)
  _groupRed(w) {
    const X = w.walk.cross, LJ = this.game.junctions;
    if (!X || !X.groups.length || !LJ?.walkGroup) return false;
    let any = false, green = false;
    for (const g of X.groups) {
      const J = LJ.walkGroup(g);
      if (!J) continue;
      any = true;
      if (J.aspect(g) === 'green') green = true;
      else if (X.button && w.pressed !== X) J.request(g);
    }
    if (any) w.pressed = X;
    if (!any || green) return false;
    w.why = 'light';
    return true;
  }

  // a car whose box (CAR_GAP m round it) holds (x, y), or null (#683: walkers walked through the cars queued over a crossing)
  _carAt(x, y) {
    for (const c of this.cars || []) {
      if (!c.active || c.kind !== 'road' || !c.pose) continue;
      const P = c.pose, dx = x - P.x, dy = y - P.y;
      if (Math.abs(dx) > 8 || Math.abs(dy) > 8) continue;
      if (Math.abs(dx * P.hx + dy * P.hy) < c.half + CAR_GAP && Math.abs(-dx * P.hy + dy * P.hx) < c.halfW + CAR_GAP) return c;
    }
    return null;
  }

  // a moving car that would reach (x, y) within 4 s (a walker at the kerb waits for it), or null
  _carComing(x, y) {
    for (let i = 0; i < this.cars.length; i++) {
      const c = this.cars[i];
      if (!c.active || (c.vNow ?? 0) < 1) continue;
      const p = c.path.at(c.s, PA), dx = x - p.x, dy = y - p.y, d = hyp(dx, dy);
      if (d > 40 || d < 0.5) continue;
      // coming towards the spot (within ~25° of its heading) and close in time
      if ((dx * p.hx + dy * p.hy) / d > 0.9 && d / c.vNow < 4) return c;
    }
    return null;
  }

  // whether somebody may cross from (x0, y0) to (x1, y1) now: no car on the way and none coming to it (a stop's crowd going
  // to the tram over the roadway, src/crowdWalk.js #1203). late: they have waited long, a car standing there holds them no more
  wayClear(x0, y0, x1, y1, late = false) {
    for (let k = 0; k <= 4; k++) {
      const c = this._carAt(x0 + (x1 - x0) * k / 4, y0 + (y1 - y0) * k / 4);
      if (c && !(late && (c.vNow ?? 0) < 0.3)) return false;
    }
    return !this._carComing((x0 + x1) / 2, (y0 + y1) / 2);
  }

  // (B9) what a walker about to step into a car lane at `ahead` waits for, noted for the waits-for graph (#560): its red
  // (w.why 'light') or a car coming (w.why 'car', w.waitFor that car); false when nothing holds it
  _kerbWait(w, ahead, here) {
    if (this.foot ? this._groupRed(w) : this._pedRed(ahead.x, ahead.y, here.p.hx * w.dir, here.p.hy * w.dir)) { w.why = 'light'; return true; }
    const car = this._carComing(ahead.x, ahead.y) ?? this._carLetGo(ahead.x, ahead.y);
    // (not for one that has seen it and stops for it: the two waited for each other while it braked, a circle of waits,
    // at every kerb of #683's crossings)
    if (!car || car.seen?.walker === w) return false;
    w.why = 'car'; w.waitFor = car;
    return true;
  }

  // (#683) a car standing over KERB_TURN s for walkers crossing in front of it, whose front (x, y) is just before: the
  // walkers at the kerb let it go (each stepping out as the one before was across held it for good, line 9 s 10549,
  // seed 3: a chain of 227 behind)
  _carLetGo(x, y) {
    for (const c of this.cars) {
      // (only while walkers hold it, or nothing: one standing for our tram held a walker, who held a car before our tram,
      // a circle, line 22 s 11379, seed 1)
      if (!c.active || !c.kerbTurn || !c.pose || (c.waitFor ? c.waitFor.walk === undefined : !!c.why)) continue;
      const P = c.pose, dx = x - P.x, dy = y - P.y, a = dx * P.hx + dy * P.hy;
      if (a > c.half - 1 && a < c.half + 8 && Math.abs(-dx * P.hy + dy * P.hx) < c.halfW + 1) return c;
    }
    return null;
  }

  // (#683) what a walker at the edge of the tracks, about to step onto them at `ahead`, waits for: a tram, ours or an AI
  // one, over the spot or whose front reaches it within TRAM_LOOK s (w.why 'tram', w.waitFor that tram); false when none
  // per track: before stepping nearer to it while still off its rails (RAILS), so between two tracks as at the first
  // (waiting only at the crossing's first edge, it walked into trams on a junction's further tracks: line 23 s 3630)
  _tramWait(w, ahead, here) {
    const ours = this.game.tram, theirs = this._theirTracks(ahead, THEIRS_NEAR);
    for (let r = -2; r < theirs.length; r++) {
      const route = r === -2 ? this.route : r === -1 ? this.back : theirs[r][0];
      const trams = r === -2 ? [ours, ...this.ahead] : r === -1 ? this.oncoming : theirs[r][1];
      if (!route || !trams.length) continue;
      // (within TRACK_CLEAR and a little: what is further does not count here, and the edges' lookup, src/trackView.js,
      // searches no further, #1193)
      const n = route.nearest(ahead.x, ahead.y, NEAR_TRAM, TRACK_CLEAR + 0.1);
      if (!n || n.d > TRACK_CLEAR) continue;
      const sA = n.s, dA = n.d; // (NEAR_TRAM is the next call's too)
      const h = route.nearest(here.x, here.y, NEAR_TRAM, TRACK_CLEAR + 0.1);
      if (h && (h.d < RAILS || h.d < dA + 0.05)) continue;
      for (const t of trams) {
        if (!t || (t !== ours && (t.alpha ?? 1) < 0.3)) continue;
        // (its front s on the route, its body behind it; standing, it holds the walker only right in front of it)
        const gap = sA - t.s, len = t.length ?? 15 * (t.cars || 1);
        if (gap > -len - 1 && gap < TRAM_FRONT + (t.v ?? 0) * TRAM_LOOK) { w.why = 'tram'; w.waitFor = t; return true; }
      }
    }
    return false;
  }

  // the timetable trams' tracks within `near` m of p (#1193, the city's page: this._othersNow), as [view, trams] of each
  // route view with the trams on it (one route's trams read their places in its s)
  _theirTracks(p, near) {
    // (the traffic's own list, its entries written again: read before the next is asked, #1481)
    const by = this._theirs ||= { list: [], all: [] }, list = by.list;
    let n = 0;
    for (let i = 0; i < this._othersNow.length; i++) {
      const t = this._othersNow[i];
      if (!t.view || !t.boxes?.length) continue;
      const b = t.boxes[0];
      if (Math.abs(b.x - p.x) > near || Math.abs(b.y - p.y) > near) continue;
      let k = 0;
      while (k < n && list[k][0] !== t.view) k++;
      if (k === n) {
        const e = (by.all[n] ||= [null, null]);
        e[0] = t.view; e[1] = []; // (its trams: the places found keep them, x.trams)
        list[n++] = e;
      }
      list[k][1].push(t);
    }
    if (list.length > n) list.length = n;
    return list;
  }

  // _tramWait at each metre of the next 15 m of its walk (left: the metres left of its walk; `on`: on into the crossing's
  // next piece, _onCrossing)
  _tramWaitAll(w, here, on, left) {
    // Press the button even with a tram there. The tram still blocks the crossing on red: hiding that wait
    // between greens reset the 30 s circle through our tram and a car every time (city17 s 14968, #1193).
    // (one in the cars' way is past its kerb and goes on over the tracks, but for a tram: walker 22 stood at red in front of
    // a car, the car on the track before our tram, whose call held the red: 6 min, line 1 before Líbeznická, seed 11, #1160)
    const red = this.foot && this._groupRed(w) && !this._inWay(here);
    for (let k = 1.5; k <= Math.min(15, left); k += 1) if (this._tramWait(w, on ? this._onCrossing(w, k) : walkAt(w, w.s + w.dir * k, WALK_AT), here)) return true;
    return !!red;
  }

  // (#1192) a walker's place k m on along its crossing over the tracks, on into the crossing's next piece past its walk's
  // end (the tiles' footways cut a crossing at each track's node: a walker on the 3 m between two tracks looked only to
  // its piece's end, and walked into our tram on the far one, line 9 seed 2 s 2141)
  _onCrossing(w, k) {
    const left = w.dir > 0 ? w.walk.path.length - w.s : w.s;
    if (k <= left) return walkAt(w, w.s + w.dir * k, WALK_AT);
    let walk = w.walk, s = w.dir > 0 ? walk.path.length : 0, dir = w.dir, rest = k - left;
    for (let hop = 0; hop < 4 && rest > 0; hop++) {
      const here = walk.path.at(s), hx = here.hx * dir, hy = here.hy * dir;
      let best = null, bestC = 0.5;
      for (const o of walk.links?.[dir > 0 ? 1 : 0] || []) {
        if (!o.walk.cross?.trk || o.walk === walk) continue;
        const len = o.walk.path.length, d = o.s < 0.5 ? 1 : o.s > len - 0.5 ? -1 : 0;
        if (!d) continue;
        const q = o.walk.path.at(o.s), c = (q.hx * hx + q.hy * hy) * d;
        if (c > bestC) { bestC = c; best = [o.walk, o.s, d]; }
      }
      if (!best) break;
      [walk, s, dir] = best;
      const room = dir > 0 ? walk.path.length - s : s;
      if (rest <= room) { const q = walk.path.at(s + dir * rest); return { x: q.x, y: q.y }; }
      rest -= room; s = dir > 0 ? walk.path.length : 0;
    }
    const q = walk.path.at(s);
    return { x: q.x, y: q.y };
  }

  // (#683) a ramp's height at (x, y): its ends' [x, y, way] (cm; way: data.roads' index of the deck it meets, null for
  // the ground), evenly between them along the line from one to the other
  _rampFn(R) {
    const [a, b] = R.map(([x, y, way]) => ({ x: x / 100, y: y / 100, f: way === null ? (u, v) => this.ground.surface(u, v) : this.surfaceFn({ b: 1, way }) }));
    const dx = b.x - a.x, dy = b.y - a.y, l2 = dx * dx + dy * dy || 1;
    return (x, y) => {
      const t = Math.max(0, Math.min(1, ((x - a.x) * dx + (y - a.y) * dy) / l2));
      return a.f(a.x, a.y) * (1 - t) + b.f(b.x, b.y) * t;
    };
  }

  // a random door at a distance between rMin and rMax from (cx, cy), or null
  _ringDoor(cx, cy, rMin, rMax) {
    for (let tries = 0; tries < 8; tries++) {
      const a = this.rand() * Math.PI * 2, d = rMin + this.rand() * (rMax - rMin);
      const arr = (this.foot ? this.foot.doorIdx : this.doorIdx).get(`${Math.floor((cx + Math.cos(a) * d) / 50)},${Math.floor((cy + Math.sin(a) * d) / 50)}`);
      if (arr?.length) return arr[Math.floor(this.rand() * arr.length)];
    }
    return null;
  }

  // A walk into a tunnel fades over the mouth. The surface at both ends of that link can be
  // the rock above it. Keep the walker at the approach's height one station back while fading.
  _walkHeight(w, x, y) {
    const walk = w.walk;
    if (walk.hf) return walk.hf(x, y);
    const z = this.ground.surface(x, y);
    // (on a deck the layer has it on, not on the ground under it: the platforms of the station Zahradni Mesto, 6 m over the
    // tram stop, #449; its surface 0.12 m over the layer's height as over the ground's)
    const over = walk.zAt ? walk.zAt(w.s) + 0.12 : NaN;
    if (over > z + DECK_OVER) return over;
    if (!this.foot || !walk.links || !this.railPortals?.length) return z;
    const step = this.foot.step || 3;
    for (let end = 0; end < 2; end++) {
      if ((end ? walk.path.length - w.s : w.s) > step) continue;
      for (const link of walk.links[end]) {
        if (!!walk.under === !!link.walk.under) continue;
        const approach = walk.under ? link.walk : walk;
        const fromEnd = walk.under ? link.s > 0 : end;
        // 'under' also marks stairs and bridges. Only the sidewalk alongside a shared portal
        // (within the two stations used for its lanes) needs the same correction as the cars.
        const [u, v] = approach.path.p.at(fromEnd ? -1 : 0);
        if (!this.railPortals.some(([a, b]) => (a - u) ** 2 + (b - v) ** 2 <= (2 * step) ** 2)) continue;
        const p = approach.path.at(fromEnd ? approach.path.length - step : step);
        const floor = this.ground.surface(p.x, p.y);
        if (z > floor + 0.3 && this.ground.surface(u, v) > floor + LEVEL_APART) return floor;
      }
    }
    return z;
  }

  // a random place on a walk at a distance between rMin and rMax from (cx, cy): [walk, s], or null (the tiles' footways
  // where the traffic reads them, src/footways.js; else the line's walks)
  _ringWalk(cx, cy, rMin, rMax) {
    if (!this.foot) { const e = this._ringIndex(cx, cy, 'w', rMin, rMax); return e && [this.walks[e[1]], e[2]]; }
    for (let tries = 0; tries < 8; tries++) {
      const a = this.rand() * Math.PI * 2, d = rMin + this.rand() * (rMax - rMin);
      const arr = this.foot.cellAt(Math.floor((cx + Math.cos(a) * d) / this.cell), Math.floor((cy + Math.sin(a) * d) / this.cell));
      if (arr?.length) return arr[Math.floor(this.rand() * arr.length)];
    }
    return null;
  }

  // random index entry at a distance between rMin and rMax from (cx, cy)
  _ringIndex(cx, cy, kind, rMin, rMax) {
    for (let tries = 0; tries < 8; tries++) {
      const a = this.rand() * Math.PI * 2, d = rMin + this.rand() * (rMax - rMin);
      const x = cx + Math.cos(a) * d, y = cy + Math.sin(a) * d;
      const arr = this.index.get(`${Math.floor(x / this.cell)},${Math.floor(y / this.cell)}`);
      if (!arr) continue;
      const cand = arr.filter((e) => e[0] === kind);
      if (cand.length) return cand[Math.floor(this.rand() * cand.length)];
    }
    return null;
  }

  // (#1203) a walker set on the footways from outside the traffic's own spawning (a run's comers and those getting off,
  // src/rideGame.js): on `walk` at s going dir, faded in from `alpha`. `to`: { s, done(w, slot) } its way's end, a
  // platform's access, where done takes it off (true) or it walks on as any (false). With no slot free it takes the slot of
  // the walker farthest from where it starts (not one bound for a stop): the stop's own come first. The walker, or null
  walkerAt(walk, s, dir, to = null, alpha = 0, person = null) {
    if (!this.slots) this.slots = new Array(this.walkerCap).fill(null);
    let i = this.slots.indexOf(null);
    if (i < 0) {
      const q = walk.path.at(s);
      let far = -1;
      this.slots.forEach((o, k) => { const d = o.to ? -1 : (o.x - q.x) ** 2 + (o.y - q.y) ** 2; if (d > far) { far = d; i = k; } });
    }
    if (i < 0) return null;
    const w = newWalker(walk, s, dir, 1.1 + this.rand() * 0.5, walk.plat ? 0 : (this.rand() - 0.5) * 1.2, alpha, 80 + this.rand() * 400);
    w.to = to;
    // A rider's appearance and identity travel with them, independently of the pool slot. A
    // slot can be reused by the next arrival while its previous walker is still in the saloon.
    if (to && !person) {
      this.arrivals = (this.arrivals ?? 0) + 1;
      person = { key: `w${this.arrivals}`, n: Math.imul(this.arrivals, 0x9e3779b1) >>> 0 };
    }
    w.person = person;
    if (to) w.goal = Infinity; // (no door on the way: it goes to the stop)
    this.slots[i] = w;
    return w;
  }

  // The city's lane samples and track graph are static. A clear disk around the
  // point ahead stays clear for a short move, even at a corner. A longer move,
  // including a jump to another walk, goes straight back to the exact tests.
  _clearWalk(w, ahead) {
    if (!this.trafficScan || !this.game.walkerTrackDist) return false;
    if (w.scanAt === undefined || this._walkTime + 1e-9 >= w.scanAt) {
      w.scanAt = this._walkTime + WALK_SCAN;
      w.scanX = ahead.x; w.scanY = ahead.y;
      const reach = TRACK_CLEAR + WALK_PAD;
      w.clear = this.game.walkerTrackDist(ahead.x, ahead.y, reach) >= reach
        && !this.inLane(ahead.x, ahead.y, LANE_RADIUS + WALK_PAD) && !this.inConnector(ahead.x, ahead.y, LANE_RADIUS + WALK_PAD);
    }
    return w.clear && Math.abs(ahead.x - w.scanX) + Math.abs(ahead.y - w.scanY) < WALK_PAD;
  }

  // Pedestrians: each keeps its own instance slot (stable colour). Most come out of a building's door
  // (it hides them until they are out) and, after a walk of 80-480 m on the footway network, go into
  // one they pass; the rest appear on a footway far enough away to fade in unseen (parks, squares).
  // At the end of a walk they go on along one of its links (not straight back where they came from if
  // there is another way), turning back only at a dead end; they turn back before the tracks. One with nowhere to go
  // (turned back twice within a few metres, or held in one place) leaves, fading where it stands.
  // Each walker's place for the drawing (src/trafficView.js): x, y, its heading hx, hy and the height z under it.
  _updateWalkers(dt, cx, cy) {
    if (this.trafficScan) this._walkTime = (this._walkTime || 0) + dt;
    if (!this.slots) this.slots = new Array(this.walkerCap).fill(null);
    // (as many as the footway km round the focus hold at the level's density, up to its cap: tried the more often the
    // more are missing, as the cars, _density)
    const free = this.slots.indexOf(null);
    let short = this._density(cx, cy).walkers;
    for (let i = 0; i < this.slots.length; i++) { const w = this.slots[i]; if (w && !w.leave) short--; }
    if (free >= 0 && this.rand() < dt * 8 * Math.max(1, short / 50) && short > 0) {
      const v = 1.1 + this.rand() * 0.5, side = (this.rand() - 0.5) * 1.2, goal = 80 + this.rand() * 400;
      const door = this.rand() < 0.75 ? this._ringDoor(cx, cy, 30, REACH - 40) : null;
      if (door) this.slots[free] = newWalker(door.walk, door.s, this.rand() < 0.5 ? 1 : -1, v, side, 1, goal, { x: door.ix, y: door.iy, t: 0, out: true });
      else {
        const near = this._ringWalk(cx, cy, 30, REACH - 40);
        if (near) {
          const [walk, s0] = near, s = s0 + this.rand() * 20, dir = this.rand() < 0.5 ? 1 : -1, q = walk.path.at(s);
          // (not by the tracks, where it would only turn back: three appeared on a crossing between the two tracks
          // and stood there turning, line 17 s 2918, #366)
          // (nor where it is walked unseen, an underpass, nor on a platform: as the line's walks, which had no such entries)
          if (!walk.under && !walk.plat && (this.trackDist(q.x, q.y) >= TRACK_CLEAR || this.inLane(q.x, q.y))) this.slots[free] = newWalker(walk, s, dir, v, side, 0, goal);
        }
      }
    }
    for (let i = 0; i < this.slots.length; i++) {
      const w = this.slots[i];
      if (!w) continue;
      w.why = null; w.waitFor = null; // (what it waits for: only at the kerb, _kerbWait)
      // (its place at s: walkAt, into the step's own objects, WALK_*, no garbage a walker, #723)
      // (a walk of the tiles' footways gone with its tile: the walker leaves at once, far off as it is, src/footways.js)
      if (w.walk.gone) { this.slots[i] = null; continue; }
      let x, y, hx, hy;
      if (w.door) {
        // stepping out of a building onto the footway (or back in), at walking pace
        const d = w.door, f = walkAt(w, w.s, WALK_AT), L = hyp(f.x - d.x, f.y - d.y) || 1;
        d.t = Math.min(1, d.t + (dt * w.v) / L);
        const u = d.out ? d.t : 1 - d.t;
        x = d.x + (f.x - d.x) * u; y = d.y + (f.y - d.y) * u;
        hx = ((f.x - d.x) / L) * (d.out ? 1 : -1); hy = ((f.y - d.y) / L) * (d.out ? 1 : -1);
        if (d.t >= 1) {
          if (!d.out) { this.slots[i] = null; continue; }
          w.door = null;
        }
      } else {
        const ahead = walkAt(w, w.s + w.dir * 1.5, WALK_AHEAD);
        // (it may have spawned past the end)
        if (w.s > w.walk.path.length) { w.s = w.walk.path.length; w.dir = -1; }
        if (w.s < 0) { w.s = 0; w.dir = 1; }
        // turn back before the tracks: where its step ahead comes within TRACK_CLEAR of a track and nearer to it than
        // where it stands (one walking along a track keeps on: turning back there flipped it every frame and it stood
        // in a car's way for good, line 23 s 662, #366), but never while standing in a car lane (finish crossing first:
        // a walker turning back and forth there blocked the cars). One with nowhere to go leaves (_turnBack, below).
        // (at its walk's end: within this step of it. Taken 1 m before it, it went on from the next walk's end at the node,
        // a 1 m hop in one frame at every join: the slides of #683's graph, whose walks meet only at their ends)
        const step = Math.max(0.05, w.v * dt);
        // A platform access is on this walk, often at its very end. Take the last step to it below:
        // following a link first would test its station on the next walk and lose the arrival (#1203).
        const here = walkAt(w, w.s, WALK_HERE), end = !w.to && (w.s + w.dir * step < 0 || w.s + w.dir * step > w.walk.path.length);
        // (its height before its first step: without one it turned back there from a track deep under it, #449)
        if (this.foot && w.z === undefined) w.z = this._walkHeight(w, here.x, here.y);
        let dA = Infinity, dH = Infinity, cAt = null, X, laneAhead, clear;
        if (w.leave) { /* it stands while it fades */ } else if (end) {
          // the way it is going (kept across link walks: a link's own direction is sideways)
          const H = w.walk.link && w.travel ? w.travel : { x: here.p.hx * w.dir, y: here.p.hy * w.dir };
          // how well each way on continues it: a link walk by its direction, a walk by its tangent there
          // (either way along it); not back where it came from if there is another way. (Taking any
          // link at random sent walkers onto the parallel sidewalk / footway and back: a U-turn every 7 m.)
          const links = w.walk.links?.[w.dir > 0 ? 1 : 0] || [];
          const score = (o) => {
            if (o.walk.link) { const a = o.walk.path.at(0), b = o.walk.path.at(o.walk.path.length); return o.s < 0.5 ? a.hx * H.x + a.hy * H.y : -(b.hx * H.x + b.hy * H.y); }
            const t = o.walk.path.at(o.s), len = o.walk.path.length, c = t.hx * H.x + t.hy * H.y;
            return o.s < 0.5 ? c : o.s > len - 0.5 ? -c : Math.abs(c);
          };
          const scored = links.filter((o) => o.walk !== w.prev).map((o) => [o, score(o)]);
          const best = scored.reduce((a, b) => Math.max(a, b[1]), -Infinity);
          const good = scored.filter(([, sc]) => sc > 0.3 && sc >= best - 0.4);
          let pick = good.length ? good[Math.floor(this.rand() * good.length)][0] : best > -0.3 ? scored.find(([, sc]) => sc === best)[0] : null;
          // nor round a loop: onto a walk it entered less than 15 m ago it turns back instead, as at a dead end. (Four
          // short pieces joined 1 m from each other's ends made a 7 m ring across a driveway; each end's least bad way
          // on led round it, and six walkers circled there for good in front of a car, whose queue stood on our
          // track: line 23 s 3349, seed 1, #496.) Counted per place in walkLoops (window.traffic).
          if (pick && w.trail?.some((o) => o.walk === pick.walk && w.walked - o.at < 15)) {
            const k = `${Math.round(here.x)},${Math.round(here.y)}`;
            this.walkLoops.set(k, (this.walkLoops.get(k) || 0) + 1);
            pick = null;
          }
          if (pick) {
            w.trail = [...(w.trail || []).slice(-5), { walk: pick.walk, at: w.walked }];
            const nq = pick.walk.path.at(pick.s), len = pick.walk.path.length;
            // (not a car it turned back from just now: the way back to a blind end may be cut in two, below)
            if (w.turnedBy && w.walked - w.turnedAt > TURN_KEPT) w.turnedBy = null;
            w.prev = w.walk; w.walk = pick.walk; w.s = pick.s; w.travel = H;
            w.dir = pick.s < 0.5 ? 1 : pick.s > len - 0.5 ? -1 : nq.hx * H.x + nq.hy * H.y >= 0 ? 1 : -1;
            // (its sideways offset is along the way's drawing direction: onto a way drawn the other way it
            // flipped sides, a 1.2 m hop at the join; keep the side nearer to where it stands)
            const pa = walkAt(w, w.s, walkPoint());
            w.side = -w.side;
            const pb = walkAt(w, w.s, walkPoint());
            if (Math.hypot(pa.x - here.x, pa.y - here.y) < Math.hypot(pb.x - here.x, pb.y - here.y)) w.side = -w.side;
            // (by the tracks, on a platform or a crossing over them: on the walk's line, not 0.6 m off it into the
            // tram's outline, #683)
            if (w.walk.plat || w.walk.cross?.trk) w.side = 0;
            // (#1192, the tiles' footways: a street's sidewalk is its street's line moved out 2-13 m, and meets the
            // footways and crossings at the street's node; the walker keeps the place it stood at and walks out of it over
            // CARRY times the distance, at under a walker's sideways pace: a hop of up to the sidewalk's offset in one step
            // before)
            if (this.foot) {
              w.carry = null;
              const pc = walkAt(w, w.s, walkPoint()), cx = here.x - pc.x, cy = here.y - pc.y;
              if (Math.hypot(cx, cy) > 0.05) { w.carry = [cx, cy]; w.carryAt = w.walked; }
            }
          } else if (w.turnedBy?.active && w.turnedBy.id === w.turnedById && w.turnedBy.kerbTurn) {
            // Back at a blind end after turning away from a car still held by walkers. Do not send
            // this walker back into its way again (line 37, seed 4, #1188: 9 m each way for 117 s).
            // (Nor where that way is of two walks, a piece of it to the rails: line 23 at Vodičkova, seed 6, a car
            // stood 225 s for one pacing 9 m so, our tram behind the car that gave way to it, #1160)
            this._leave(w, here, 'turns');
          } else this._turnBack(w, here); // a dead end: back
        } else if (w.walk.under || (w.walk.deck && !w.walk.cross)) {
          // (in an underpass, or on a bridge's deck: under or over the tracks and the lanes, it walks on, #683)
          w.waitKerb = false; w.s += w.dir * w.v * dt; w.walked += w.v * dt;
        } else if (!(clear = this._clearWalk(w, ahead)) && (dA = this.trackDist(ahead.x, ahead.y, w.z)) < TRACK_CLEAR
          && dA < (dH = this.trackDist(here.x, here.y, w.z)) - 0.05
          && !this.inLane(here.x, here.y) && !w.walk.cross?.trk && !w.walk.plat && !w.to) this._turnBack(w, here); // (one bound for a platform goes on to it)
        // (#683) on a crossing over the tracks, before each: it waits while a tram comes (once on its rails, it goes on)
        // At its edge for every track it crosses from there (the walk's next 15 m: not stopping between a junction's
        // tracks, 3.2 m apart); between two tracks only where off the rails of all (tracks apart).
        // (#1192: and at a signalled one of the tiles' footways, before the tracks, for its group's green)
        // A crossing whose walk begins inside TRACK_CLEAR, after a lane's crossing that ends 2.1 m from the first track, has
        // no such edge: there the first step on it is the edge (w.edgeX, the crossing it has looked across). Looking at the
        // first track only, it walked into a tram coming on the second, 3.3 m on (city 9's (1033, 163), #733).
        else if (w.walk.cross?.trk && dA < TRACK_CLEAR && ((dH >= TRACK_CLEAR || (dH >= RAILS && w.edgeX !== w.walk.cross))
          ? (this.foot ? this._tramWaitAll(w, here, true, 15)
            : this._tramWaitAll(w, here, false, w.dir > 0 ? w.walk.path.length - w.s : w.s))
          : dH >= RAILS && this._tramWait(w, ahead, here))) w.waitKerb = true;
        // (#1192) at the kerb of a signalled crossing of the tiles' footways, its step ahead the first into the street (the
        // crossing's `kerb` from its place): for its group's green, a car coming, as below. By the crossing's place, not
        // the lanes: the city's lanes end at a junction's mouth, where most signalled crossings are, and no walker waited
        // there. (Not on a street's sidewalk passing the crossing's place, `street` or with sides: it crosses nothing there.)
        else if (this.foot && (X = w.walk.cross) && X.groups.length && !X.trk && !w.walk.street && !w.walk.offAt
          && hyp(ahead.x - X.x, ahead.y - X.y) <= X.kerb && hyp(here.x - X.x, here.y - X.y) > X.kerb - 0.05
          && this._kerbWait(w, ahead, here)) w.waitKerb = true;
        // (#1160) and before the roadway of one that leads over the road and the tracks in one piece: past the lanes' ends it
        // walked out at red and stopped at the tracks' edge, in the way of the cars
        else if (this.foot && X?.trk && X.groups.length && !clear && this._inWay(ahead) && !this._inWay(here)
          && this.trackDist(here.x, here.y, w.z) >= TRACK_CLEAR && this._kerbWait(w, ahead, here)) w.waitKerb = true;
        // (B9) at the kerb, about to step into a car lane: wait while a car is coming (it would reach the
        // spot within 4 s); once in the lane, go on (cars stop for walkers on their path)
        else if (!clear && (laneAhead = this.inLane(ahead.x, ahead.y)) && !this.inLane(here.x, here.y) && this._kerbWait(w, ahead, here)) w.waitKerb = true; // (D2: and for its red)
        // (#683) a car standing where its next step goes (queued over the crossing): it waits, at the kerb or halfway;
        // from a car that stands for it it steps back (the car saw it ahead, the walker the car: neither went, a jam
        // behind the car, line 23 s 4709, seed 1; walking on, it walked into the car's front). In a lane or on a junction's
        // connector a car has taken: one stood in a junction, on the footway's crossing past the lanes' ends (inConnector)
        else if ((laneAhead || (!clear && this.inConnector(ahead.x, ahead.y))) && (cAt = this._carAt(ahead.x, ahead.y)) && !this._carAt(here.x, here.y)) {
          // (where the car sees it and stands for it: at once, or the two wait for each other a moment, a circle of waits.
          // _obstacleAhead's first look, 2 m on, reaches back a half length and a walker's: from about its middle forward;
          // beside its back half, it waits)
          const P = cAt.pose, ex = here.x - P.x, ey = here.y - P.y;
          if (cAt.seen?.walker === w || (ex * P.hx + ey * P.hy > -1 && Math.abs(-ex * P.hy + ey * P.hx) < cAt.halfW + 0.6)) this._turnBack(w, here, cAt);
          else { w.waitKerb = true; w.why = 'car'; w.waitFor = cAt; }
        }
        else {
          w.waitKerb = false;
          // (on a crossing over the tracks, off their rails within TRACK_CLEAR: it has looked across it, above; off one, none)
          if (w.walk.cross?.trk) { if (dA < TRACK_CLEAR && dH >= RAILS) w.edgeX = w.walk.cross; } else if (w.edgeX) w.edgeX = null;
          const s0 = w.s;
          w.s += w.dir * w.v * dt;
          w.walked += w.v * dt;
          // its walk done: into the first door it passes
          if (w.walked > w.goal && w.walk.doors?.length) {
            const lo = Math.min(s0, w.s), hi = Math.max(s0, w.s), d = w.walk.doors.find((o) => o.s >= lo && o.s <= hi);
            if (d) { w.s = d.s; w.door = { x: d.ix, y: d.iy, t: 0, out: false }; }
          }
        }
        // (#1203) at its way's end, a platform's access (walkerAt): off the footways into the stop's crowd, or on as any
        if (w.to && !w.leave && (w.dir > 0 ? w.s >= w.to.s : w.s <= w.to.s)) {
          const to = w.to;
          w.to = null; w.s = to.s;
          if (to.done(w, i)) { this.slots[i] = null; continue; }
          w.goal = w.walked + 80 + this.rand() * 400;
        }
        // the backstop: one that keeps within STILL_R of a place for STILL_T while not waiting at a kerb is held by
        // something (a loop of walks, a turn) and leaves: a car on its way would wait for it for good, and the car's
        // queue on our track held the tram (line 22 s 7656, #393; line 23 s 5059, #269)
        if (!w.leave && !w.door) {
          const a = w.still;
          if (!a) w.still = { x: here.x, y: here.y, t: 0 };
          else if (w.waitKerb || hyp(here.x - a.x, here.y - a.y) > STILL_R) { a.x = here.x; a.y = here.y; a.t = 0; }
          else if ((a.t += dt) > STILL_T) this._leave(w, here, 'stuck');
        }
        const pp = walkAt(w, w.s, WALK_AT);
        x = pp.x; y = pp.y; hx = pp.p.hx * w.dir; hy = pp.p.hy * w.dir;
      }
      w.x = x; w.y = y; w.hx = hx; w.hy = hy;
      const going = w.leave || hyp(x - cx, y - cy) > REACH; // (far off, or leaving)
      // (in an underpass it sinks out of sight as down the steps, and comes up at the other end, #683)
      w.alpha = Math.max(0, Math.min(1, w.alpha + (going || w.walk?.under ? -dt : dt) / FADE));
      if (going && w.alpha <= 0) { this.slots[i] = null; continue; }
      // the ground height again only after 0.3 m (a lookup costs ~7 us; walkers go 1.1-1.6 m/s, so
      // most steps reuse it: the step it makes is a few mm on a sloping footway)
      if (w.zx === undefined || Math.abs(x - w.zx) + Math.abs(y - w.zy) > 0.3) {
        w.z = this._walkHeight(w, x, y);
        w.zx = x; w.zy = y;
      }
    }
  }

  // A walker turns back (a dead end, a loop, the tracks ahead). One that turned back less than TURN_ROOM of walking ago
  // has nowhere to go (the tracks or a dead end both ways: between the two tracks of a crossing, a short piece by a
  // track; turning there flipped it every frame, line 17 s 2918, #366) and leaves.
  // A turn frees the way back it came (the walk it left, its trail): on a link onto a crossing over a reserved track, the
  // track ahead turned it back to the link's start, where only the walk it came from led on.
  _turnBack(w, here, car = null) {
    w.turnedBy = car; w.turnedById = car?.id;
    if (w.turnedAt !== undefined && w.walked - w.turnedAt < TURN_ROOM) { this._leave(w, here, 'turns'); return; }
    w.turnedAt = w.walked; w.dir = -w.dir; w.waitKerb = false;
    w.travel = null; w.prev = null; w.trail = null;
  }

  // a walker that leaves stands and sinks into the ground where it is, as one far off fades (cars see it until it is
  // half gone); counted per place and why in walkLeaves (window.traffic): 'turns' (_turnBack), 'stuck' (STILL_T)
  _leave(w, here, why) {
    w.leave = true; w.waitKerb = false;
    const k = `${why} ${Math.round(here.x)},${Math.round(here.y)}`;
    this.walkLeaves.set(k, (this.walkLeaves.get(k) || 0) + 1);
  }

  // --------------------------------------------------------------------- other trams
  // An AI tram after its step, on `route` (`trackZ(s, p)` the track bed's height there): its brake lamps' state (#436:
  // lit while it slows or stands), its doors (t.doorU 0..1: open while it dwells at a stop, shut 2 s before it leaves, 2 s
  // to move) and its cars' boxes for the rules (tramBoxes; only while it is solid enough to be in a car's way)
  _tramState(t, route, trackZ, dt = 0) {
    t.braking = t.v < 0.05 || t.v < (t.vWas ?? t.v) - 0.2 * dt;
    t.vWas = t.v;
    t.doorU = Math.max(0, Math.min(1, (t.doorU ?? 0) + ((t.dwell ?? 0) > 2 ? dt : -dt) / 2));
    t.boxes = (t.alpha ?? 0) < 0.3 ? null : tramBoxes(t.s, t.cars, (q, o = [0, 0, 0, 0]) => {
      const p = route.at(q, PW);
      o[0] = p.x; o[1] = p.y; o[2] = trackZ(q, p); o[3] = 0; // (the roll: a box has none)
      return o;
    }, t.boxes || []);
  }

  // Another line serving our stop i (GTFS), and how far it shares our route: from stop i it
  // runs with us while the consecutive stops are served by it, then turns off (it fades out
  // there; it does not take its own branch). dir +1 = our direction, -1 = oncoming.
  _otherLine(i, dir) {
    const stops = this.game.data.stops, me = this.game.line;
    const cand = (stops[i]?.lines || []).filter((l) => l !== me);
    if (!cand.length) return null;
    const line = cand[Math.floor(this.rand() * cand.length)];
    let k = i;
    while (stops[k + dir] && (stops[k + dir].lines || []).includes(line)) k += dir;
    const end = this.game.stops[k].target;
    return { line, endS: k === (dir > 0 ? stops.length - 1 : 0) ? null : end + dir * 40 };
  }

  // a tram of one of the other lines serving these stops: two-car set, except heritage line 23
  _newTram(line = this.otherLines[Math.floor(this.rand() * this.otherLines.length)]) {
    const cars = line === '23' ? 1 : 2;
    // (a run number from a counter, not this.rand: the seeded traffic runs stay as they were; no
    // destination card: where another line's tram goes is not in our data)
    this.tramCount = (this.tramCount || 0) + 1;
    // (its type and fleet numbers dealt from the run's fleet, src/vehicles.js FleetDealer: none twice on the street)
    return { id: this.tramCount, line, cars, run: `8${String(1 + ((this.tramCount * 17) % 40)).padStart(2, '0')}`, dealt: this.game.opts.dealer?.deal(cars),
      alpha: 0, length: T3.length * cars + COUPLING_GAP * (cars - 1) };
  }

  // An AI tram's place on the city's track graph (#32), on `route`'s route over it where the line has one: it runs over
  // the graph's switches as ours does, each counted in the game's `aiSwitchLog` (src/trackPlace.js log)
  _place(t, route) {
    if (!route?.graphRoute) return;
    t.place = new TrackPlace(route.graphRoute, t.s, t.length);
    t.place.log = this.game.aiSwitchLog;
  }

  // Its route request: the switches it faces within AI_REQUEST m asked for its route's legs. It stops before one that
  // stays against it (a tram over it), and at one it stands at the tip of (src/trackPlace.js blocked).
  _switchStop(t, stop) {
    if (!t.place) return;
    const against = t.place.requestAhead(AI_REQUEST);
    if (t.place.blocked !== null) stop(t.s, 'switch');
    else if (against !== null) {
      if (t.switchWait !== against) { t.switchWait = against; this.game.aiSwitchLog.waits++; }
      stop(against - 1, 'switch');
    }
  }

  // (its fleet numbers back to the dealer; the drawing drops its model once it is in neither list)
  _tramGone(t) {
    this.game.opts.dealer?.give(t.dealt?.numbers);
  }

  _tramFade(t, dt, leaving) {
    t.alpha = Math.max(0, Math.min(1, (t.alpha ?? 0) + (leaving ? -dt : dt) / FADE));
  }

  // Trams of other lines ahead of us: they stop at stops and at signals not showing GO. They keep their
  // head start as a dispatcher would have them: at the speed limit, and with our tram within 300 m they
  // only let people on and off (6-8 s) instead of a full dwell (maintainer: catching up with them kept
  // delaying the tram; line 17: 173 s behind them over the line at 85 % of the limit, 12-24 s dwells,
  // spawned 450-900 m ahead).
  _updateAhead(dt, tram) {
    const g = this.game;
    for (const sig of g.signals) { sig.aheadCommitted = false; sig.aiRequest = false; } // (set again below, read by the controller)
    this.spawnTimer -= dt;
    if (this.spawnTimer <= 0 && this.ahead.length < 2) {
      this.spawnTimer = 40 + this.rand() * 80;
      const st = g.stops.find((x) => x.target > tram.s + 700 && x.target < tram.s + 1300 && x.i > g.nextStop);
      const other = st && this._otherLine(st.i, 1);
      if (other && !this.ahead.some((t) => Math.abs(t.s - st.target) < 60)) {
        const t = { ...this._newTram(other.line), endS: other.endS, s: st.target, v: 0, dwell: 10 + this.rand() * 15, lastStop: st.i };
        this._place(t, this.route);
        this.ahead.push(t);
      }
    }
    const profile = this.ground.profile;
    for (const t of this.ahead) {
      let vt = Math.max(0, limitSpeed(g.limits, t.s, t.length) - AI_UNDER);
      const close = t.s - t.length - tram.s < 300; // (our tram closing in)
      let stopAt = null;
      t.waitFor = null; t.stop = null;
      const stop = (s, why, who = null) => { if (s < (stopAt ?? Infinity)) { stopAt = s; t.stop = { s, why }; t.waitFor = who; } };
      const st = g.stops.find((x) => x.target > t.s + 0.5);
      if (st) stop(st.target, 'stop');
      // our signals, as the oncoming trams do theirs (_updateOncoming): stop when still able to as the GO
      // starts blinking (or on red), keep stopping for it until GO; too close: go on, the controller holds
      // the phase (sig.aheadCommitted). Every signal within 150 m, not only the next one: a driver sees
      // the red one beyond the junction ahead (it saw it only after passing the first, line 17 s 10251).
      t.redStops ||= new Set();
      for (const x of t.redStops) if (x.state === 'go') t.redStops.delete(x);
      for (const sig of g.signals) {
        // (D2: an AI tram asks for priority like ours, from 140 m)
        if (sig.s > t.s && sig.s - t.s < 140 && !t.leaving) sig.aiRequest = true;
        // (and the cars queued on its track before the head, at a light of its junction, first: as for ours, #1190)
        if (sig.jn && !t.leaving) g.junctions.queue(sig.jn.J, sig.jn.g, t.s, sig.s, g.carsOnTrack);
        const stands = t.v < 0.5;
        if (sig.s <= t.s + (stands ? 0 : 0.5) || sig.s - t.s > 150 || sig.state === 'go') continue;
        // (a tram standing at a platform whose signal stands at its head, 2 m past the stop point, is
        // already past "3 m before the signal": it stays as long as it is before the head itself. At Palackého náměstí
        // the switch leaves 0.1 m for it: one within 0.5 m of it left its stop on red, line 9 seed 1 s 19868, #733)
        const d = sig.s - 3 - t.s;
        if ((d > 0 && d > stopDistance(t.v, sig.state)) || stands) t.redStops.add(sig);
        // (too close to stop comfortably for a blinking GO, it goes on only if it is there while the GO lasts: the rest of the blinking
        // and what the controller can still hold for it. Slowing for a junction's 15 km/h past the signal, one took 12 s from 91 m out
        // at 44 km/h, past the 10 s hold, and ran the red 1.4 s late, line 17 seed 5; 11 s at line 22 s 4211, #394. Not there in
        // time and able to stop on full service braking, it stops)
        else if (sig.state === 'warn' && d > 0 && d > stopDistance(t.v, 'stop')) {
          const vSig = Math.min(limitSpeed(g.limits, sig.s, t.length) - AI_UNDER, stopAt !== null && stopAt > sig.s ? Math.sqrt(1.8 * Math.max(0, stopAt - 0.5 - sig.s)) : Infinity);
          if (timeTo(sig.s - t.s, t.v, Math.max(0, vSig)) + 1 > (sig.timer ?? 0) + (sig.aheadHoldLeft ?? 0)) t.redStops.add(sig);
        }
        if (t.redStops.has(sig)) {
          stop(sig.s - 3, 'signal');
          if (sig.jn && t.v < 0.1 && d < 12) g.junctions.stand(sig, t, dt); // (no call lit: by hand, src/lineJunctions.js)
        } else if (sig.state === 'warn' && d > -3) sig.aheadCommitted = true;
      }
      const other = this.ahead.find((o) => o !== t && o.s > t.s);
      // (2 m behind the tram ahead, D 1/2 § 27.6: at least 1 m; 6 m kept two 2-car sets off long platforms, #258)
      if (other) stop(other.s - other.length - 2, 'tram', other);
      const clear = other && g.keepClear(t.s, other.s - other.length);
      if (clear !== null && clear !== undefined) stop(clear, 'keep clear', other);
      // a car on the track ahead (along it, or crossing it: it gives way to our tram only)
      for (const c of g.carsOnTrack || []) if (c.s > t.s) stop(c.s - c.car.half - 0.3 - 4, 'car on track', c.car);
      for (const c of g.carsCrossing || []) if (c.s > t.s) stop(c.s - 6, 'crossing car', c.car);
      this._switchStop(t, stop);
      // (on its braking curve it brakes as hard as it takes to stop at the point, as _updateOncoming)
      let aStop = Infinity;
      if (close && t.dwell > 8) t.dwell = 6 + (t.dwell % 2); // (only boarding while we close in)
      if (t.dwell > 0) { t.stop = { s: t.s, why: 'dwell' }; t.waitFor = null; }
      if (t.dwell > 0) { t.dwell -= dt; vt = 0; }
      else if (stopAt !== null) {
        const d = stopAt - t.s;
        vt = Math.min(vt, Math.sqrt(Math.max(0, 2 * 0.9 * Math.max(0, d - 0.5))));
        if (t.v > vt - 0.05 && t.v > 0.05) aStop = -(t.v * t.v) / (2 * Math.max(0.1, d - 0.5));
        if (d < 0.8 && t.v < 0.3) {
          t.v = 0;
          if (st && stopAt === st.target && t.lastStop !== st.i) {
            t.lastStop = st.i; t.dwell = close ? 6 + this.rand() * 2 : 12 + this.rand() * 12;
            g.junctions?.later(t, t.dwell); // (its call at the stop before a junction: ready as it leaves, #33)
          }
        }
      }
      const a = Math.max(-1.3, Math.min(1.0, (vt - t.v) * 0.8, aStop));
      t.a = a;
      t.v = Math.max(0, t.v + a * dt);
      t.s = t.place ? t.place.advance(t.v * dt) : t.s + t.v * dt;
      g.junctions?.pass(t, t.s, false, null, t.cars); // (its pantographs over the contacts, #33)
      t.leaving = t.s - tram.s > 1000 || t.s > this.route.length - 20 || (t.endS !== null && t.s > t.endS);
      this._tramFade(t, dt, t.leaving);
      this._tramState(t, this.route, (s) => profile.height(s), dt);
    }
    this.ahead = this.ahead.filter((t) => {
      if (t.leaving && t.alpha <= 0) { this._tramGone(t); return false; }
      return true;
    });
    g.aiTrams = this.ahead;
  }

  // What the other trams draw, for the voltage at our pantograph (src/electric.js), twice a second: a tram on either
  // track hangs on the same wire feed.
  _wireLoads(dt) {
    this._wireT = (this._wireT ?? 0) - dt;
    if (this._wireT > 0) return;
    this._wireT = 0.5;
    const out = [];
    for (const t of this.ahead) out.push({ s: t.s, i: aiLineCurrent(2, t.v, t.a ?? 0) });
    for (const t of this.oncoming) {
      const p = this.back.at(t.s), n = this.route.nearest(p.x, p.y);
      if (n) out.push({ s: n.s, i: aiLineCurrent(2, t.v, t.a ?? 0) });
    }
    this.game.otherTrams = out;
  }

  // Oncoming trams on the opposite track; they obey the single-track (gauntlet) signals.
  _updateOncoming(dt, tram) {
    const br = this.back;
    if (!br) return;
    if (this.oncoming.length < 2 && this.rand() < dt / 25) {
      const s0 = Math.min(this.route.length - 5, tram.s + 550 + this.rand() * 400);
      const o = this.route.at(s0);
      const n = br.nearestOnHeading(o.x, o.y, -o.hx, -o.hy);
      // a line that serves the stop just beyond, coming towards us
      const st = this.game.stops.find((x) => x.target > s0);
      const other = st && this._otherLine(st.i, -1);
      // (not within braking distance of a red stop line: it appears already moving)
      const redAhead = this.game.signals.some((sig) => sig.backCross !== undefined && sig.backState !== 'go' && sig.backCross - 6 - n?.s > -2 && sig.backCross - 6 - n?.s < 80);
      if (other && n && n.d < 25 && !redAhead && !this.oncoming.some((t) => Math.abs(t.s - n.s) < 120)) {
        const t = { ...this._newTram(other.line), endS: other.endS, s: n.s, v: 7, dwell: 0, served: new Set() };
        this._place(t, br);
        this.oncoming.push(t);
      }
    }
    // (the build's limits along the opposite route, src/game.js; the general speed where it has no route over the graph)
    if (!this.backLimits) this.backLimits = this.game.backLimits || { at: () => this.game.opts.speedFacts.general, restriction: () => 99 };
    const ground = this.ground;
    const gauntlets = this.game.gauntlets || [];
    for (const G of gauntlets) G.theirs = { requested: false, occupied: false };
    for (const sig of this.game.signals) sig.backCommitted = false; // (set again below, read by the controller)
    for (const t of this.oncoming) {
      let vt = Math.max(0, limitSpeed(this.backLimits, t.s, t.length) - AI_UNDER);
      let stopAt = this.backStops.find((s) => s > t.s + 0.5 && !t.served.has(s)) ?? null;
      const isStop = stopAt !== null, platformAt = stopAt;
      t.waitFor = null; t.stop = stopAt === null ? null : { s: stopAt, why: 'stop' };
      const stop = (s, why, who = null) => { if (s < (stopAt ?? Infinity)) { stopAt = s; t.stop = { s, why }; t.waitFor = who; } };
      for (const c of this.carsOnBack || []) if (c.s > t.s) stop(c.s - c.car.half - 0.3 - 4, 'car on track', c.car);
      // keep a distance to the oncoming tram in front
      for (const o of this.oncoming) if (o !== t && o.s > t.s) stop(o.s - o.length - 2, 'tram', o);
      this._switchStop(t, stop);
      // junction signals: the opposite direction has GO together with our straight phase; a tram
      // that can still stop comfortably when its GO starts blinking (or is red) waits at its stop
      // line, and keeps waiting for that signal until it shows GO again. One that cannot is in the
      // dilemma zone: it goes on, and the controller holds the phase for it (sig.backCommitted).
      // (Every signal decided on is kept: with a single "red stop", two red signals close together
      // took it from each other and the tram drove through the nearer one, line 17 s 9791, 20819.)
      t.redStops ||= new Set();
      for (const sig of t.redStops) if (sig.backState === 'go') t.redStops.delete(sig);
      for (const sig of this.game.signals) {
        if (sig.backCross === undefined || sig.backState === 'go') continue;
        const line = sig.backCross - 6, d = line - t.s;
        // (the cars queued on its track before its head, at a light of that junction, first: as for ours, #1190)
        if (sig.jn?.back) this.game.junctions.queue(sig.jn.bJ, sig.jn.back, t.s, line, this.carsOnBack);
        // (stopDistance: comfortable for a blinking GO, full service braking for a red; a tram standing
        // or just starting can always stay)
        if (d > 0 && d < 150 && (d > stopDistance(t.v, sig.backState) || t.v < 0.5)) t.redStops.add(sig);
        if (t.redStops.has(sig)) {
          if (d > -1) stop(line - 3, 'signal'); // a little before the line
          if (sig.jn && t.v < 0.1 && d > -1 && d < 12) this.game.junctions.stand(sig, t, dt, true); // (no call lit: by hand)
        }
        // (not a tram that stops at its platform before the line anyway: the controller held the green up to 10 s for it, line 37
        // holds 1.6 → 4.6 a run once #385 put three platform points just before their lines. Behind a car it may still be committed:
        // the car can move on)
        else if (d > 0 && d < 150 && sig.backState === 'warn' && !(isStop && platformAt < line)) sig.backCommitted = true;
      }
      for (const G of gauntlets) {
        if (t.s > G.b0 && t.s - t.length < G.b1) G.theirs.occupied = true;
        if (t.s <= G.b0 && G.b0 - t.s < 150) {
          G.theirs.requested = true;
          const allowed = G.state === 'theirs' && !G.entered;
          if (!allowed) stop(G.b0 - 4, 'gauntlet');
        }
      }
      // (on its braking curve a tram brakes as hard as it takes to stop at the point, up to 1.3 m/s2:
      // following the curve's speed with a lag over-ran stop points by 3-4 m, onto red stop lines)
      let aStop = Infinity;
      if (t.dwell > 0) { t.stop = { s: t.s, why: 'dwell' }; t.waitFor = null; }
      if (t.dwell > 0) { t.dwell -= dt; vt = 0; }
      else if (stopAt !== null) {
        const d = stopAt - t.s;
        vt = Math.min(vt, Math.sqrt(Math.max(0, 2 * 0.9 * Math.max(0, d - 0.5))));
        if (t.v > vt - 0.05 && t.v > 0.05) aStop = -(t.v * t.v) / (2 * Math.max(0.1, d - 0.5));
        if (d < 0.8 && t.v < 0.3 && isStop && this.backStops.includes(stopAt)) {
          t.served.add(stopAt); t.dwell = 10 + this.rand() * 10;
          this.game.junctions?.later(t, t.dwell); // (its call at the stop before a junction: ready as it leaves, #33)
        }
      }
      const a = Math.max(-1.3, Math.min(1.0, (vt - t.v) * 0.8, aStop));
      t.a = a;
      t.v = Math.max(0, t.v + a * dt);
      t.s = t.place ? t.place.advance(t.v * dt) : t.s + t.v * dt;
      this.game.junctions?.pass(t, t.s, true, null, t.cars); // (its pantographs over the back route's contacts, #33)
      const p = br.at(t.s), me = this.route.at(tram.s);
      // past the last stop it shares with our line it turns off
      const ourS = t.endS !== null ? this.route.nearestOnHeading(p.x, p.y, -p.hx, -p.hy)?.s : null;
      t.leaving = (p.x - me.x) * me.hx + (p.y - me.y) * me.hy < -150 || t.s > br.length - 20 || (ourS != null && ourS < t.endS);
      this._tramFade(t, dt, t.leaving);
      this._tramState(t, br, (s, q) => ground.trackAt(q.x, q.y), dt);
    }
    this.oncoming = this.oncoming.filter((t) => {
      if (t.leaving && t.alpha <= 0) { this._tramGone(t); return false; }
      return true;
    });
  }
}
