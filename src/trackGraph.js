// SPDX-License-Identifier: AGPL-3.0-or-later
// The city's track graph on the page (#32; docs/decisions/2026-11-29-city-data-model.md §2): data/city.graph.json as
// tools/track_graph.py writes it, its switches as entities a route request sets, and the routes over it
// (src/graphRoute.js) that the trams' places (src/trackPlace.js) run on.
//
// The file is column-wise: nodes `xy` (flat, mm of the city frame) and `kind`; edges `a`, `b` (node numbers), `length`
// (mm) and `xy` (flat, mm, each point after the first the difference from the one before); `passes` [edge, end, edge,
// end, ...]: a tram arriving by the first edge's end (0: its a, 1: its b) may leave the node by the second's, and back.
//
// A switch is keyed by its trunk: an edge's end with two or more passes. A tram leaving by the trunk end faces it and
// takes the leg it is set to; one arriving by a leg trails through it and pushes it over to that leg (a trailable
// switch, as the network's are). A request sets it unless a tram stands over it.
//
// Where the page keeps the graph's clock (`tick`: the city's), a switch moving to another leg takes MOVE s, and a
// tram may not pass its tip meanwhile (src/switchRadio.js, #1254); the line game's graph has no clock and none.
import { MOVE } from './switchRadio.js';

const MM = 1000;

// an edge's end as one number: edge * 2 + end (0: its a, 1: its b)
export const endKey = (edge, end) => edge * 2 + end;

export class Switch {
  constructor(graph, trunk, legs) {
    this.graph = graph;
    this.trunk = trunk;          // endKey of the edge end it is faced from
    this.legs = legs;            // endKeys of the edges' ends it leads into
    this.node = graph.nodeAt(trunk);
    this.set = legs[0];          // the leg it lies in
    this.over = 0;               // trams over its blades (a request waits until none is)
    this.requests = 0;           // requests that moved it
    this.lock = null;            // the tram's place whose route request holds it until that tram has passed (#35), or null
    this.until = 0;              // the graph's clock when it lies still again (#1254)
  }

  // whether a tram's place `by` may pass its receiver: no other tram's request holds it and none stands over it
  // (D 1/2 § 29.14-16, src/switchRadio.js; `by` itself over it, round a loop, does not count)
  freeFor(by) {
    if (this.lock && this.lock !== by) return false;
    if (this.over === 0) return true;
    let mine = 0;
    for (const h of by?.held ?? []) if (h[0] === this) mine++;
    return this.over === mine;
  }

  // whether it lies still: not moving to another leg at the graph's clock
  get still() { const g = this.graph; return !g.timed || this.until <= g.now || this.until - g.now > MOVE; }

  // set the switch to `leg` (an endKey of one of its legs) for a route: refused while a tram stands over it, or while
  // another tram's request holds it. `by` (a src/trackPlace.js place that locks, #35) holds it for that tram until it
  // has passed it; without `by` nothing is held (the line game's requests: unchanged)
  request(leg, by = null) {
    if (!this.legs.includes(leg)) throw new Error(`switch at node ${this.node}: ${leg} is not one of its legs`);
    if (leg !== this.set) {
      if (this.over > 0 || (this.lock && this.lock !== by)) return false;
      this.set = leg;
      this.requests++;
      this.until = this.graph.now + MOVE;
    }
    if (by && !this.lock) { this.lock = by; by.locks?.add(this); }
    return true;
  }
}

export class TrackGraph {
  // `g`: data/city.graph.json as read
  constructor(g) {
    if (g.format !== 1) throw new Error(`data/city.graph.json is of format ${g.format}, the page reads 1`);
    this.build = g.build;
    this.now = 0;          // the clock (s) its switches move by, once the page keeps it (`tick`)
    this.timed = false;
    const xy = g.nodes.xy;
    this.nodeX = new Float64Array(xy.length / 2);
    this.nodeY = new Float64Array(xy.length / 2);
    for (let i = 0; i < this.nodeX.length; i++) { this.nodeX[i] = xy[2 * i] / MM; this.nodeY[i] = xy[2 * i + 1] / MM; }
    this.nodeKind = g.nodes.kind;
    const E = g.edges;
    this.a = E.a;
    this.b = E.b;
    this.length = Float64Array.from(E.length, (v) => v / MM);
    this._xy = E.xy;
    this._pts = new Array(E.a.length);
    this._cum = new Array(E.a.length); // (each edge's running lengths, made as first asked: pointAlong)
    // the passes: from an edge's end, the ends a tram may go on by
    this.passes = new Map();
    const P = g.passes, add = (x, y) => { const l = this.passes.get(x); if (l) l.push(y); else this.passes.set(x, [y]); };
    for (let i = 0; i < P.length; i += 4) {
      const x = endKey(P[i], P[i + 1]), y = endKey(P[i + 2], P[i + 3]);
      add(x, y);
      if (y !== x) add(y, x);
    }
    this.switches = new Map(); // trunk endKey -> Switch
    for (const [x, ys] of this.passes) if (ys.length > 1) this.switches.set(x, new Switch(this, x, ys));
  }

  get edgeCount() { return this.a.length; }

  // the clock the switches move by (the city's timetable clock: src/cityTrams.js, src/rideGame.js)
  tick(now) { this.now = now; this.timed = true; }

  // every switch back in its first leg with nobody over it, and the clock not kept yet: a run starts on a graph of its
  // own (the page keeps one graph for its runs, and a seeded run must not find the last one's switches)
  reset() {
    this.now = 0;
    this.timed = false;
    for (const sw of this.switches.values()) { sw.set = sw.legs[0]; sw.over = 0; sw.requests = 0; sw.until = 0; sw.lock = null; }
  }

  // the node at an edge's end (an endKey)
  nodeAt(k) { return (k & 1) ? this.b[k >> 1] : this.a[k >> 1]; }

  // the ends a tram leaving by edge end `k` may enter by
  next(k) { return this.passes.get(k) || []; }

  // the switch faced from edge end `k` (its trunk), or null
  switchAt(k) { return this.switches.get(k) || null; }

  // edge i's points in metres of the city frame, from its a to its b
  points(i) {
    let p = this._pts[i];
    if (p) return p;
    const f = this._xy[i];
    let x = f[0], y = f[1];
    p = [[x / MM, y / MM]];
    for (let k = 2; k < f.length; k += 2) { x += f[k]; y += f[k + 1]; p.push([x / MM, y / MM]); }
    return (this._pts[i] = p);
  }

  // edge i's running lengths: m from its a to each of its points (a Float64Array, kept)
  lengths(i) {
    let c = this._cum[i];
    if (c) return c;
    const p = this.points(i), n = p.length;
    c = new Float64Array(n);
    for (let k = 1; k < n; k++) { const dx = p[k][0] - p[k - 1][0], dy = p[k][1] - p[k - 1][1]; c[k] = c[k - 1] + Math.sqrt(dx * dx + dy * dy); }
    return (this._cum[i] = c);
  }

  // the point `d` m along edge i from its end `end` (0: from a, 1: from b), clamped to the edge, into `out` (none: a
  // new [x, y]). Its segment by a binary search over the edge's running lengths, not a walk from its end with a
  // Math.hypot a segment, whose every call allocated: the timetable's trams ask it thousands of times a step (#1284)
  pointAlong(i, end, d, out = [0, 0]) {
    const p = this.points(i), c = this.lengths(i), n = p.length;
    if (n < 2) { out[0] = p[0][0]; out[1] = p[0][1]; return out; }
    const L = c[n - 1], m = Math.min(L, Math.max(0, end ? L - Math.max(0, d) : d)); // (m from a)
    let lo = 1, hi = n - 1; // (the first point at or past m: the segment's end)
    while (lo < hi) { const mid = (lo + hi) >> 1; if (c[mid] < m) lo = mid + 1; else hi = mid; }
    const a = p[lo - 1], b = p[lo], l = c[lo] - c[lo - 1], t = l > 0 ? Math.min(1, Math.max(0, (m - c[lo - 1]) / l)) : 0;
    out[0] = a[0] + (b[0] - a[0]) * t; out[1] = a[1] + (b[1] - a[1]) * t;
    return out;
  }

  // distance from (x, y) to edge i's line
  distanceTo(i, x, y) {
    const p = this.points(i);
    let best = Infinity;
    for (let k = 0; k < p.length - 1; k++) {
      const a = p[k], b = p[k + 1], ex = b[0] - a[0], ey = b[1] - a[1], l2 = ex * ex + ey * ey;
      const t = l2 > 0 ? Math.max(0, Math.min(1, ((x - a[0]) * ex + (y - a[1]) * ey) / l2)) : 0;
      best = Math.min(best, Math.hypot(a[0] + ex * t - x, a[1] + ey * t - y));
    }
    return best;
  }
}

// The line's route was made against the graph build it names (data/lineN.json `route.graph`): a graph of another build
// numbers its edges otherwise (the record §1, §6)
export function checkGraph(data, graph) {
  const want = data.route?.graph;
  if (want && want !== graph.build) {
    throw new Error(`line ${data.line}: its route is over graph build ${want}, data/city.graph.json is ${graph.build}: python -P -E tools/rebuild.py ${data.line}`);
  }
}
