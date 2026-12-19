// SPDX-License-Identifier: AGPL-3.0-or-later
// A timetable's shapes as routes over the city's track graph, made in the page (#1017): what tools/graph_routes.py
// makes of the pinned timetable's shapes (data/city.routes.json), made here of a timetable the build has not seen (a
// newer feed, the host's pack, a feed the player loads), to the same numbers. A port of its steps:
// - the shape's points matched over the graph's drawn edges: tools/di_network.py Match, a hidden Markov model whose
//   states are the edges within RADIUS of samples STEP m apart, never against the way trams run on an edge
//   (graph_routes.py one_way_match, data/city.speeds.json `dir`);
// - its breaks mended by the graph's shortest way (repair), its ends moved to their platforms' tracks (anchor_ends) and
//   to their stops' signs (to_signs), cut at those signs (cut_edges);
// - its stops placed along it (stop_s) and its status;
// - the ends' turns between the routes (ends: `routeEnds`), which also move a loop's arriving route onto the leg its
//   loop takes.
// Each constant and step is named as in the tools. What the build adds for it is in data/city.routes.json: the lat/lon
// to the city frame (`frame`, frame_fit: within 13 mm of tools/geo.py's), the depots' tracks, the stops' signs and the
// loop tracks. Pure: no DOM; a worker may run it (src/routeMatchWorker.js).
//
//   const net = new MatchNet(graph, speeds.dir);             // graph: src/trackGraph.js TrackGraph
//   const ctx = matchContext(net, routesFile, stops, names);  // stops: Map(stop ID -> [x, y]); names: Map(ID -> name)
//   const rec = routeOf(ctx, shape);                          // shape: { shape, route, route_id, direction, trips,
//                                                             //   pullIn, pullOut, stops: [IDs], xy: [[x, y], ...] }
//   routeEnds(ctx, recs);                                     // their turns, in place (graph_routes.py ends)

// tools/di_network.py Match's weights
const STEP = 2.0, RADIUS = 8.0, SIGMA = 1.5, HEADING = 45.0, TURN_COST = 2.0, BETA = 1.0, OFF_COST = 8.0,
  OFF_SWITCH = 20.0, ZONE_WEIGHT = 0.05;
const ZONE = 2.7; // m: another track this near makes a junction (di_network.py ZONE)
// tools/graph_routes.py's
const GAP = 50.0, AT_NODE = 0.05, REPAIR = [150.0, 300.0, 500.0], REPAIR_FIT = [0.05, 15.0];
const TURN_BOUND = 5000.0, JOIN_WITHIN = 300.0, LEAVE_WITHIN = 50.0, FORWARD = 300.0, BACK = 250.0, DEPOT_REACH = 2000.0,
  REST_NEAR = 4.0, PAIR_NEAR = 500.0, PAIR_SHARE = 0.5, KINDS = ['loop', 'depot', 'triangle', 'single'];
const STOP_TRACK = 3.5, RIGHT_REACH = 5.0, ANCHOR_JOIN = 300.0;
const STOP_AHEAD = 6.0, SIGN_NEAR = 5.0, SIGN_LOOK = 150.0, SIGN_REACH = 60.0, END_AT = 2.0;
const CELL = 10.0; // m: the grid cells the edges' segments are found by
const EMPTY = [];

// ---------------------------------------------------------------------------------------------------- numbers
// Python's round(x, n): the nearest, an exact tie to the even (JS's toFixed takes a tie up)
export function pyRound(x, n) {
  const m = 10 ** n, y = x * m, f = Math.floor(y);
  if (y - f === 0.5 && (f + 0.5) / m === x) return (f % 2 === 0 ? f : f + 1) / m;
  return Number(x.toFixed(n));
}
const r1 = (x) => pyRound(x, 1), r2 = (x) => pyRound(x, 2);
const dist = (p, q) => Math.sqrt((p[0] - q[0]) * (p[0] - q[0]) + (p[1] - q[1]) * (p[1] - q[1]));
const unit = (vx, vy) => { const l = Math.hypot(vx, vy) || 1.0; return [vx / l, vy / l]; };

// lat/lon to the city frame by data/city.routes.json `frame` (tools/graph_routes.py frame_fit): its cubic and the
// residuals' grid between its nodes
export function frameXY(f, lat, lon) {
  const u = (lon - f.lon0) * 100, v = (lat - f.lat0) * 100;
  let x = 0, y = 0, k = 0;
  for (let i = 0; i <= f.deg; i++) for (let j = 0; j <= f.deg - i; j++, k++) { const t = u ** i * v ** j; x += f.cx[k] * t; y += f.cy[k] * t; }
  const fi = (lat - f.lat) / f.step, fj = (lon - f.lon) / f.lstep;
  const i = Math.min(f.rows - 2, Math.max(0, Math.floor(fi))), j = Math.min(f.cols - 2, Math.max(0, Math.floor(fj)));
  const a = fi - i, b = fj - j, at = (R) => (R[i * f.cols + j] * (1 - a) * (1 - b) + R[(i + 1) * f.cols + j] * a * (1 - b) +
    R[i * f.cols + j + 1] * (1 - a) * b + R[(i + 1) * f.cols + j + 1] * a * b) / 1000;
  return [x + at(f.rx), y + at(f.ry)];
}

// a binary heap by `less`
class Heap {
  constructor(less) { this.a = []; this.less = less; }
  get size() { return this.a.length; }
  push(v) {
    const a = this.a;
    a.push(v);
    for (let i = a.length - 1; i > 0;) {
      const p = (i - 1) >> 1;
      if (!this.less(a[i], a[p])) break;
      [a[i], a[p]] = [a[p], a[i]];
      i = p;
    }
  }
  pop() {
    const a = this.a, top = a[0], last = a.pop();
    if (a.length) {
      a[0] = last;
      for (let i = 0; ;) {
        const l = 2 * i + 1, r = l + 1;
        let m = i;
        if (l < a.length && this.less(a[l], a[m])) m = l;
        if (r < a.length && this.less(a[r], a[m])) m = r;
        if (m === i) break;
        [a[i], a[m]] = [a[m], a[i]];
        i = m;
      }
    }
    return top;
  }
}
// (Python's tuples (d, x, end) in heapq: the least first, a tie by the next)
const lessDXE = (p, q) => p[0] < q[0] || (p[0] === q[0] && (p[1] < q[1] || (p[1] === q[1] && p[2] < q[2])));

// ---------------------------------------------------------------------------------------------------- lines
// A polyline as GEOS measures it (shapely's LineString): its points and running lengths
export class Line {
  constructor(pts, cum = null) {
    this.pts = pts;
    if (!cum) {
      cum = new Float64Array(pts.length);
      for (let k = 1; k < pts.length; k++) cum[k] = cum[k - 1] + dist(pts[k - 1], pts[k]);
    }
    this.cum = cum;
    this.length = pts.length ? cum[pts.length - 1] : 0;
  }
  // the point d m along (GEOS LengthIndexedLine extractPoint: clamped, the first segment that passes d)
  at(d) {
    const p = this.pts, c = this.cum, n = p.length;
    if (d <= 0 || n < 2) return [p[0][0], p[0][1]];
    if (d >= this.length) return [p[n - 1][0], p[n - 1][1]];
    let lo = 0, hi = n - 2; // (the first segment k with c[k] + its length > d)
    while (lo < hi) { const mid = (lo + hi) >> 1; if (c[mid + 1] > d) hi = mid; else lo = mid + 1; }
    const L = c[lo + 1] - c[lo], f = L > 0 ? (d - c[lo]) / L : 0, a = p[lo], b = p[lo + 1];
    return [a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f];
  }
  // [distance, m along] of the nearest point to (x, y) (GEOS: the first nearest segment)
  near(x, y, k0 = 0, k1 = this.pts.length - 1) {
    const p = this.pts, c = this.cum;
    let best = Infinity, at = 0;
    if (p.length === 1) return [Math.hypot(x - p[0][0], y - p[0][1]), 0];
    for (let k = k0; k < k1; k++) {
      const [d, f] = segment(p[k], p[k + 1], x, y);
      if (d < best) { best = d; at = c[k] + f * (c[k + 1] - c[k]); }
    }
    return [best, at];
  }
  distance(x, y) { return this.near(x, y)[0]; }
  project(x, y) { return this.near(x, y)[1]; }
  // shapely.ops.substring (lo <= hi): a Line, or a point [x, y] where they meet
  substring(lo, hi) {
    if (lo === hi) return this.at(lo);
    if (lo >= this.length && hi >= this.length) return this.at(this.length);
    const a = this.at(lo), b = this.at(hi), out = [a], p = this.pts;
    lo = Math.max(lo, 0);
    let s = 0;
    for (let k = 0; k < p.length - 1; k++) {
      if (lo < s && s < hi) out.push(p[k]);
      else if (s >= hi) break;
      s += ((p[k + 1][0] - p[k][0]) ** 2 + (p[k + 1][1] - p[k][1]) ** 2) ** 0.5;
    }
    out.push(b);
    return new Line(out);
  }
}

// GEOS's point to segment: [distance, the projection's fraction along it, clamped]
function segment(a, b, x, y) {
  const ex = b[0] - a[0], ey = b[1] - a[1], l2 = ex * ex + ey * ey;
  if (l2 <= 0) return [Math.sqrt((x - a[0]) ** 2 + (y - a[1]) ** 2), 0];
  const r = ((x - a[0]) * ex + (y - a[1]) * ey) / l2;
  if (r <= 0) return [Math.sqrt((x - a[0]) ** 2 + (y - a[1]) ** 2), 0];
  if (r >= 1) return [Math.sqrt((x - b[0]) ** 2 + (y - b[1]) ** 2), 1];
  const s = ((a[1] - y) * ex - (a[0] - x) * ey) / l2;
  return [Math.abs(s) * Math.sqrt(l2), r];
}

// ---------------------------------------------------------------------------------------------------- the network
// The graph as the matcher reads it: each edge's line (as drawn), its passes, the way trams run on it, the edges near
// a point (a grid of their segments), the junctions' zones and the reaches over the passes (di_network.py Network's)
export class MatchNet {
  constructor(graph, dir) {
    const n = graph.edgeCount;
    this.graph = graph;
    this.n = n;
    this.dir = dir; // 1 along the edge, -1 against it, 0 both (data/city.speeds.json)
    this.lines = [];
    this.len = new Float64Array(n);
    for (let e = 0; e < n; e++) {
      const p = graph.points(e), c = new Float64Array(p.length);
      for (let k = 1; k < p.length; k++) c[k] = c[k - 1] + dist(p[k - 1], p[k]);
      this.lines.push(new Line(p, c));
      this.len[e] = c[p.length - 1];
    }
    this.passes = new Map(); // endKey (edge * 2 + end) -> [[edge, end], ...]
    for (const [x, ys] of graph.passes) this.passes.set(x, ys.map((k) => [k >> 1, k & 1]));
    this.cells = new Map();
    for (let e = 0; e < n; e++) {
      const p = this.lines[e].pts;
      for (let k = 0; k < p.length - 1; k++) {
        const i0 = Math.floor(Math.min(p[k][0], p[k + 1][0]) / CELL), i1 = Math.floor(Math.max(p[k][0], p[k + 1][0]) / CELL);
        const j0 = Math.floor(Math.min(p[k][1], p[k + 1][1]) / CELL), j1 = Math.floor(Math.max(p[k][1], p[k + 1][1]) / CELL);
        for (let i = i0; i <= i1; i++) for (let j = j0; j <= j1; j++) {
          const key = i * 65536 + j, c = this.cells.get(key);
          if (c) c.push(e, k); else this.cells.set(key, [e, k]);
        }
      }
    }
    this.zones = new Map();
    this.reaches = new Map();
  }

  passesOf(e, end) { return this.passes.get(e * 2 + end) || EMPTY; }

  // [[edge, distance, m along it], ...] of the edges within r of (x, y), by edge
  near(x, y, r) {
    const i0 = Math.floor((x - r) / CELL), i1 = Math.floor((x + r) / CELL), j0 = Math.floor((y - r) / CELL), j1 = Math.floor((y + r) / CELL);
    const best = new Map(); // edge -> [distance, segment, fraction]
    for (let i = i0; i <= i1; i++) for (let j = j0; j <= j1; j++) {
      const c = this.cells.get(i * 65536 + j);
      if (!c) continue;
      for (let q = 0; q < c.length; q += 2) {
        const e = c[q], k = c[q + 1], p = this.lines[e].pts, [d, f] = segment(p[k], p[k + 1], x, y), b = best.get(e);
        if (!b || d < b[0] || (d === b[0] && k < b[1])) best.set(e, [d, k, f]);
      }
    }
    const out = [];
    for (const [e, [d, k, f]] of best) {
      if (d > r) continue;
      const c = this.lines[e].cum;
      out.push([e, d, c[k] + f * (c[k + 1] - c[k])]);
    }
    return out.sort((a, b) => a[0] - b[0]);
  }

  // whether t m along edge e lies in a junction: another track within ZONE, not one e continues into (in_zone)
  inZone(e, t) {
    let z = this.zones.get(e);
    if (!z) {
      const line = this.lines[e], L = line.length, n = Math.max(1, Math.floor(L)), skip = new Set([e]);
      for (const end of [0, 1]) for (const [f] of this.passesOf(e, end)) skip.add(f);
      const inside = new Uint8Array(n + 1);
      for (let i = 0; i <= n; i++) {
        const [x, y] = line.at(L * i / n);
        if (this.near(x, y, ZONE).some(([f, d]) => !skip.has(f) && d < ZONE)) inside[i] = 1;
      }
      z = [];
      for (let i = 0; i <= n; i++) {
        if (!inside[i]) continue;
        const a = L * Math.max(0, i - 1) / n, b = L * Math.min(n, i + 1) / n;
        if (z.length && a <= z[z.length - 1][1]) z[z.length - 1][1] = b; else z.push([a, b]);
      }
      this.zones.set(e, z);
    }
    return z.some(([a, b]) => a <= t && t <= b);
  }

  // Map(endKey entered by -> metres) from leaving edge e by its end `end`, over the passes, up to `bound` m (the edges
  // passed whole count, not the one entered: di_network.py Network.reach)
  reach(e, end, bound) {
    const key = (e * 2 + end) * 65536 + bound;
    let out = this.reaches.get(key);
    if (out) return out;
    out = new Map();
    const heap = new Heap(lessDXE), seen = new Set();
    heap.push([0.0, e, end]);
    while (heap.size) {
      const [d, x, xe] = heap.pop();
      if (seen.has(x * 2 + xe)) continue;
      seen.add(x * 2 + xe);
      for (const [y, ye] of this.passesOf(x, xe)) {
        const k = y * 2 + ye, was = out.get(k);
        if (was === undefined || d < was) out.set(k, d);
        const nd = d + this.len[y];
        if (nd <= bound) heap.push([nd, y, 1 - ye]);
      }
    }
    this.reaches.set(key, out);
    return out;
  }
}

// ---------------------------------------------------------------------------------------------------- the matcher
// di_network.py Match with graph_routes.py one_way_match: `pts` the shape's points (city frame) -> { pieces
// ([e, dir, t0, t1] or { off: [[x, y], ...] }), points (the matched line), length }
export function match(net, pts) {
  const samples = [], owner = [];
  const clean = [pts[0]];
  for (let i = 1; i < pts.length; i++) if (dist(pts[i], pts[i - 1]) > 1e-6) clean.push(pts[i]);
  for (let i = 0; i < clean.length; i++) {
    const p = clean[i];
    if (i) {
      const q = clean[i - 1], n = Math.ceil(dist(p, q) / STEP);
      for (let k = 1; k < n; k++) { samples.push([q[0] + (p[0] - q[0]) * k / n, q[1] + (p[1] - q[1]) * k / n]); owner.push(null); }
    }
    samples.push([p[0], p[1]]);
    owner.push(i);
  }
  const K = samples.length, heads = [];
  for (let k = 0; k < K; k++) {
    const a = samples[Math.max(0, k - 1)], b = samples[Math.min(K - 1, k + 1)];
    heads.push(unit(b[0] - a[0], b[1] - a[1]));
  }
  const steps = [0.0];
  for (let k = 1; k < K; k++) steps.push(dist(samples[k - 1], samples[k]));
  const cands = samples.map((s, k) => candidates(net, s, heads[k]));
  // Viterbi over each sample's states: its candidates [e, dir, t, cost], and null (off the network). `order`: the
  // states as the tool's dicts hold them (ties go to the first): the first sample's off first, the others' last
  let prev = { order: [], cost: new Map(), from: new Map() };
  prev.order.push(-1); prev.cost.set(-1, OFF_COST + OFF_SWITCH); prev.from.set(-1, null);
  cands[0].forEach((c, i) => { prev.order.push(i); prev.cost.set(i, c[3]); prev.from.set(i, null); });
  const back = [prev];
  for (let k = 1; k < K; k++) {
    const cur = { order: [], cost: new Map(), from: new Map() }, ck = cands[k], cp = cands[k - 1];
    const states = ck.map((_, i) => i);
    states.push(-1);
    for (const c of states) {
      const info = c >= 0 ? ck[c] : null, emit = info ? info[3] : OFF_COST;
      let best = null, bf = null;
      for (const pc of prev.order) {
        const tr = transition(net, pc >= 0 ? cp[pc] : null, info, steps[k]);
        if (tr === null) continue;
        const v = prev.cost.get(pc) + tr;
        if (best === null || v < best) { best = v; bf = pc; }
      }
      if (best !== null) { cur.order.push(c); cur.cost.set(c, best + emit); cur.from.set(c, bf); }
    }
    back.push(cur);
    prev = cur;
  }
  let c = prev.order[0];
  for (const x of prev.order) if (prev.cost.get(x) < prev.cost.get(c)) c = x;
  const seq = new Array(K);
  for (let k = K - 1; k >= 0; k--) { seq[k] = c; c = back[k].from.get(c); }
  const states = seq.map((x, k) => (x >= 0 ? cands[k][x].slice(0, 3) : null));
  return pieces(net, samples, states);
}

// [[e, dir, t, cost], ...] of the edges within RADIUS of sample `s` running within HEADING of its heading `h`, the way
// trams may run them (Match._candidates, OneWay)
function candidates(net, s, h) {
  const cos = Math.cos(HEADING * Math.PI / 180), out = [];
  for (const [e, d, t] of net.near(s[0], s[1], RADIUS)) {
    const line = net.lines[e], a = line.at(Math.max(0.0, t - 0.5)), b = line.at(Math.min(line.length, t + 0.5));
    const v = unit(b[0] - a[0], b[1] - a[1]), c = v[0] * h[0] + v[1] * h[1];
    if (Math.abs(c) < cos) continue;
    const dr = c > 0 ? 1 : -1;
    if (net.dir[e] && dr !== net.dir[e]) continue;
    const w = net.inZone(e, t) ? ZONE_WEIGHT : 1.0;
    out.push([e, dr, t, w * (0.5 * (d / SIGMA) ** 2 + TURN_COST * (1 - Math.abs(c)))]);
  }
  return out;
}

// the cost from state p to state c over a route step, null where c cannot follow p (Match._transition)
function transition(net, p, c, step) {
  if (p === null && c === null) return 0.0;
  if (p === null || c === null) return OFF_SWITCH;
  const [e1, d1, t1] = p, [e2, d2, t2] = c;
  if (e1 === e2 && d1 === d2) {
    const run = (t2 - t1) * d1;
    if (run < -0.5) return null;
    return Math.abs(run - step) / BETA;
  }
  const rem = d1 > 0 ? net.len[e1] - t1 : t1, bound = step * 2 + 10.0;
  if (rem > bound) return null;
  const reach = net.reach(e1, d1 > 0 ? 1 : 0, pyRoundHalf(bound - rem + 0.5)), got = reach.get(e2 * 2 + (d2 > 0 ? 0 : 1));
  if (got === undefined) return null;
  const run = rem + got + (d2 > 0 ? t2 : net.len[e2] - t2);
  return Math.abs(run - step) / BETA;
}
// Python's round(x): the nearest integer, a tie to the even
function pyRoundHalf(x) {
  const f = Math.floor(x);
  return x - f === 0.5 ? (f % 2 === 0 ? f : f + 1) : Math.round(x);
}

// the matched line: its pieces along edges and off the network (Match._pieces)
function pieces(net, samples, states) {
  const out = [];
  let s = 0.0, prev = null;
  const add = (e, dr, t0, t1) => {
    const z = out[out.length - 1];
    if (z && !z.off && z[0] === e && z[1] === dr) out[out.length - 1] = [e, dr, z[2], t1];
    else out.push([e, dr, t0, t1]);
    s += Math.abs(t1 - t0);
  };
  for (let k = 0; k < states.length; k++) {
    const st = states[k], z = out[out.length - 1];
    if (st === null) {
      const p = samples[k];
      if (z && z.off) { s += dist(z.off[z.off.length - 1], p); z.off.push(p); }
      else if (z && prev !== null) {
        const q = net.lines[prev[0]].at(prev[2]);
        s += dist(q, p);
        out.push({ off: [q, p] });
      } else out.push({ off: [p] });
      prev = null;
      continue;
    }
    const [e, dr, t] = st;
    if (prev === null) {
      if (z && z.off) { const q = net.lines[e].at(t); s += dist(z.off[z.off.length - 1], q); z.off.push(q); }
      out.push([e, dr, t, t]);
    } else if (prev[0] === e && prev[1] === dr) add(e, dr, prev[2], dr > 0 ? Math.max(t, prev[2]) : Math.min(t, prev[2]));
    else for (const [x, xd, a, b] of between(net, prev, st)) add(x, xd, a, b);
    const last = out[out.length - 1];
    prev = !last.off ? [last[0], last[1], last[3]] : st;
  }
  const kept = out.filter((p) => p.off || Math.abs(p[3] - p[2]) > 1e-6 || out.length === 1);
  const points = [];
  for (const p of kept) {
    let seg;
    if (p.off) seg = p.off;
    else {
      const line = net.lines[p[0]], lo = Math.min(p[2], p[3]), hi = Math.max(p[2], p[3]), inner = [];
      for (let k = 0; k < line.pts.length; k++) if (lo < line.cum[k] && line.cum[k] < hi) inner.push(line.pts[k]);
      if (p[1] < 0) inner.reverse();
      seg = [line.at(p[2]), ...inner, line.at(p[3])];
    }
    for (const q of seg) if (!points.length || dist(points[points.length - 1], q) > 0.01) points.push(q);
  }
  return { pieces: kept, points, length: s };
}

// [[e, dir, t0, t1], ...] from state a to state b over the passes, a's edge to its end first (Match._between: the
// parents as first found)
function between(net, a, b) {
  const [e1, d1, t1] = a, [e2, d2, t2] = b, len1 = net.len[e1], len2 = net.len[e2];
  const out = [[e1, d1, t1, d1 > 0 ? len1 : 0.0]];
  const start = e1 * 2 + (d1 > 0 ? 1 : 0), goal = e2 * 2 + (d2 > 0 ? 0 : 1);
  const heap = new Heap(lessDXE), par = new Map([[start, null]]), seen = new Set();
  heap.push([0.0, e1, d1 > 0 ? 1 : 0]);
  let found = null;
  while (heap.size) {
    const [d, x, xe] = heap.pop();
    if (seen.has(x * 2 + xe)) continue;
    seen.add(x * 2 + xe);
    for (const [y, ye] of net.passesOf(x, xe)) {
      if (y * 2 + ye === goal) { found = x * 2 + xe; break; }
      const nxt = y * 2 + (1 - ye);
      if (!par.has(nxt)) { par.set(nxt, x * 2 + xe); heap.push([d + net.len[y], y, 1 - ye]); }
    }
    if (found !== null) break;
  }
  if (found === null) return [...out, [e2, d2, d2 > 0 ? 0.0 : len2, t2]];
  const chain = [];
  for (let cur = found; cur !== start; cur = par.get(cur)) chain.push(cur);
  for (const k of chain.reverse()) {
    const x = k >> 1, xe = k & 1, l = net.len[x];
    out.push([x, xe === 1 ? 1 : -1, xe === 1 ? 0.0 : l, xe === 1 ? l : 0.0]);
  }
  out.push([e2, d2, d2 > 0 ? 0.0 : len2, t2]);
  return out;
}

// ---------------------------------------------------------------------------------------------------- over the graph
// graph_routes.py breaks: [[index of the piece, its edge, the next piece's edge], ...] where the next does not continue
export function breaks(net, edges) {
  const out = [];
  for (let k = 0; k + 1 < edges.length; k++) {
    const [e, , , t1] = edges[k], [f, , u0] = edges[k + 1];
    if (f === e && Math.abs(u0 - t1) < 1.0) continue;
    const end = t1 >= net.len[e] - AT_NODE ? 1 : t1 <= AT_NODE ? 0 : null;
    const start = u0 <= AT_NODE ? 0 : u0 >= net.len[f] - AT_NODE ? 1 : null;
    if (end !== null && start !== null && net.passesOf(e, end).some(([y, ye]) => y === f && ye === start)) continue;
    out.push([k, e, f]);
  }
  return out;
}

// graph_routes.py shortest_way: [metres, [[edge, dir, from, to], ...]] from t m along e running d to u m along f running
// fd over the passes, never against the way trams run (`oneway`), or null within `bound`. A tie of the heap goes by
// the tool's tuples: the edge, its end, then the trail.
function shortestWay(net, oneway, e, d, t, f, fd, u, bound) {
  const len = net.len, heap = new Heap(lessTrail), seen = new Set();
  heap.push([d > 0 ? len[e] - t : t, e, d > 0 ? 1 : 0, { p: [e, d, t, d > 0 ? len[e] : 0.0], up: null, n: 1 }]);
  while (heap.size) {
    const [m, x, end, trail] = heap.pop();
    if (seen.has(x * 2 + end) || m > bound) continue;
    seen.add(x * 2 + end);
    for (const [y, yend] of net.passesOf(x, end)) {
      const yd = yend === 0 ? 1 : -1;
      if (oneway[y] && oneway[y] !== yd) continue;
      if (y === f && yd === fd) return [m + (fd > 0 ? u : len[f] - u), [...trailOf(trail), [f, fd, fd > 0 ? 0.0 : len[f], u]]];
      heap.push([m + len[y], y, 1 - yend, { p: [y, yd, yd > 0 ? 0.0 : len[y], yd > 0 ? len[y] : 0.0], up: trail, n: trail.n + 1 }]);
    }
  }
  return null;
}
const trailOf = (t) => { const out = new Array(t.n); for (let k = t.n - 1; t; t = t.up, k--) out[k] = t.p.slice(); return out; };
function lessTrail(p, q) {
  if (p[0] !== q[0]) return p[0] < q[0];
  if (p[1] !== q[1]) return p[1] < q[1];
  if (p[2] !== q[2]) return p[2] < q[2];
  const a = trailOf(p[3]), b = trailOf(q[3]);
  for (let k = 0; k < Math.min(a.length, b.length); k++) for (let j = 0; j < 4; j++) if (a[k][j] !== b[k][j]) return a[k][j] < b[k][j];
  return a.length < b.length;
}

// graph_routes.py _at: [piece index, m along its edge] at s along the route's edges
function atS(edges, s) {
  let acc = 0.0;
  for (let k = 0; k < edges.length; k++) {
    const [, , t0, t1] = edges[k], run = Math.abs(t1 - t0);
    if (acc + run >= s) return [k, t0 + (s - acc) * (t1 >= t0 ? 1 : -1)];
    acc += run;
  }
  return [edges.length - 1, edges[edges.length - 1][3]];
}

// graph_routes.py repair: the route's breaks mended where the graph has the way, as long as the shape between the same
// points within REPAIR_FIT; [edges, how many mended]
function repair(net, edges, shape, oneway) {
  let mended = 0;
  for (let it = 0; it < 20; it++) {
    const cut = breaks(net, edges);
    if (!cut.length) break;
    const k = cut[0][0];
    let sGap = 0.0, total = 0.0;
    for (let q = 0; q <= k; q++) sGap += Math.abs(edges[q][3] - edges[q][2]);
    for (const p of edges) total += Math.abs(p[3] - p[2]);
    let done = false;
    for (const reach of REPAIR) {
      const [kb, tb] = atS(edges, Math.max(0.0, sGap - reach)), [ka, ta] = atS(edges, Math.min(total, sGap + reach));
      if (kb > k || ka <= k) continue;
      const pb = net.lines[edges[kb][0]].at(tb), pa = net.lines[edges[ka][0]].at(ta);
      const want = Math.abs(shape.project(pa[0], pa[1]) - shape.project(pb[0], pb[1]));
      const w = shortestWay(net, oneway, edges[kb][0], edges[kb][1], tb, edges[ka][0], edges[ka][1], ta, want * (1 + REPAIR_FIT[0]) + REPAIR_FIT[1]);
      if (w && Math.abs(w[0] - want) <= Math.max(REPAIR_FIT[1], REPAIR_FIT[0] * want)) {
        const way = w[1].map(([e, d, a, b]) => [e, d, r2(a), r2(b)]);
        edges = [...edges.slice(0, kb), [edges[kb][0], edges[kb][1], edges[kb][2], way[0][3]], ...way.slice(1, -1),
          [edges[ka][0], edges[ka][1], way[way.length - 1][2], edges[ka][3]], ...edges.slice(ka + 1)];
        mended++;
        done = true;
        break;
      }
    }
    if (!done) break;
  }
  return [edges, mended];
}

// the unit heading of a route piece at its start (or end), the way it runs (graph_routes.py _heading)
function heading(net, piece, atStart) {
  const [e, d, t0, t1] = piece, ln = net.lines[e], t = atStart ? t0 : t1;
  const a = ln.at(Math.max(0.0, t - 1.0)), b = ln.at(Math.min(ln.length, t + 1.0));
  const vx = (b[0] - a[0]) * d, vy = (b[1] - a[1]) * d, n = Math.hypot(vx, vy) || 1.0;
  return [vx / n, vy / n];
}

// graph_routes.py anchor_ends: the route's start (end) on the track nearest its first (last) stop's platform where the
// matcher put it on a parallel one; `first`, `last` [x, y] or null
function anchorEnds(net, edges, first, last, oneway) {
  if (!edges.length) return edges;
  const candidates = (p, h) => {
    const out = [];
    for (const [c, dd, u] of net.near(p[0], p[1], RIGHT_REACH)) {
      const ln = net.lines[c], a = ln.at(Math.max(0.0, u - 1.0)), b = ln.at(Math.min(ln.length, u + 1.0));
      const dot = (b[0] - a[0]) * h[0] + (b[1] - a[1]) * h[1], d = dot > 0 ? 1 : -1;
      if (oneway[c] && oneway[c] !== d) continue;
      const vx = (b[0] - a[0]) * d, vy = (b[1] - a[1]) * d, right = (p[0] - a[0]) * vy - (p[1] - a[1]) * vx > 0;
      if (!right && dd > STOP_TRACK) continue;
      out.push([right ? 0 : 1, dd, c, d, u]);
    }
    return out.sort((x, y) => { for (let j = 0; j < 5; j++) if (x[j] !== y[j]) return x[j] - y[j]; return 0; });
  };
  const beforeOwn = (cs, e) => { const out = []; for (const x of cs) { if (x[2] === e) break; out.push(x); } return out; };
  if (first) {
    const cs = beforeOwn(candidates(first, heading(net, edges[0], true)), edges[0][0]);
    let best = null;
    for (const [, , c, d, u] of cs) {
      let acc = 0.0;
      for (let k = 0; k < edges.length; k++) {
        const [f, fd, t0, t1] = edges[k];
        if (acc > ANCHOR_JOIN) break;
        const w = shortestWay(net, oneway, c, d, u, f, fd, t0, ANCHOR_JOIN);
        if (w && (best === null || w[0] + acc < best[0])) best = [w[0] + acc, k, w[1]];
        acc += Math.abs(t1 - t0);
      }
      if (best) break;
    }
    if (best) {
      const [, k, way] = best;
      edges = [...way.slice(0, -1).map(([e, d, a, b]) => [e, d, r2(a), r2(b)]), [edges[k][0], edges[k][1], r2(way[way.length - 1][2]), edges[k][3]],
        ...edges.slice(k + 1).map((q) => q.slice())];
    }
  }
  if (last) {
    const cs = beforeOwn(candidates(last, heading(net, edges[edges.length - 1], false)), edges[edges.length - 1][0]);
    let best = null;
    for (const [, , c, d, u] of cs) {
      let acc = 0.0;
      for (let k = edges.length - 1; k >= 0; k--) {
        const [f, fd, t0, t1] = edges[k];
        if (acc > ANCHOR_JOIN) break;
        const w = shortestWay(net, oneway, f, fd, t1, c, d, u, ANCHOR_JOIN);
        if (w && (best === null || w[0] + acc < best[0])) best = [w[0] + acc, k, w[1]];
        acc += Math.abs(t1 - t0);
      }
      if (best) break;
    }
    if (best) {
      const [, k, way] = best;
      edges = [...edges.slice(0, k).map((q) => q.slice()), [edges[k][0], edges[k][1], edges[k][2], r2(way[0][3])],
        ...way.slice(1).map(([e, d, a, b]) => [e, d, r2(a), r2(b)])];
    }
  }
  return edges;
}

// graph_routes.py to_signs: the start moved back to its first stop's sign where that stands behind it, within
// SIGN_REACH; the end on to its last's (`first`, `last`: [edge, m, x, y] or null)
function toSigns(net, edges, first, last, oneway) {
  edges = edges.map((p) => p.slice());
  const len = net.len;
  if (first && edges.length) {
    const [e, d, f] = edges[0], [se, m] = first;
    if (se === e && 0 < (f - m) * d && (f - m) * d <= SIGN_REACH) edges[0][2] = r2(m);
    else if (se !== e) {
      for (const [y, yend] of net.passesOf(e, d > 0 ? 0 : 1)) {
        const yd = yend === 1 ? 1 : -1, run = yd > 0 ? len[y] - m : m;
        if (y === se && !(oneway[y] && oneway[y] !== yd) && run + Math.abs(f - (d > 0 ? 0 : len[e])) <= SIGN_REACH) {
          edges[0][2] = r2(d > 0 ? 0.0 : len[e]);
          edges.unshift([y, yd, r2(m), r2(yd > 0 ? len[y] : 0.0)]);
          break;
        }
      }
    }
  }
  if (last && edges.length) {
    const z = edges[edges.length - 1], [e, d, , t] = z, [se, m] = last;
    if (se === e && 0 < (m - t) * d && (m - t) * d <= SIGN_REACH) z[3] = r2(m);
    else if (se !== e) {
      for (const [y, yend] of net.passesOf(e, d > 0 ? 1 : 0)) {
        const yd = yend === 0 ? 1 : -1, run = yd > 0 ? m : len[y] - m;
        if (y === se && !(oneway[y] && oneway[y] !== yd) && run + Math.abs((d > 0 ? len[e] : 0) - t) <= SIGN_REACH) {
          z[3] = r2(d > 0 ? len[e] : 0.0);
          edges.push([y, yd, r2(yd > 0 ? 0.0 : len[y]), r2(m)]);
          break;
        }
      }
    }
  }
  return edges;
}

// graph_routes.py stop_s: [s, offset] of a stop on the route's line: beside its sign where that lies on the route within
// SIGN_LOOK of the timetable's point q, else STOP_AHEAD past that point
function stopS(rl, q, sign) {
  const [off, s0] = rl.near(q[0], q[1]);
  if (sign) {
    const lo = Math.max(0.0, s0 - SIGN_LOOK), hi = Math.min(rl.length, s0 + SIGN_LOOK), part = rl.substring(lo, hi);
    if (part instanceof Line && part.distance(sign[2], sign[3]) <= SIGN_NEAR) return [r1(lo + part.project(sign[2], sign[3])), r1(off)];
  }
  return [r1(Math.min(s0 + STOP_AHEAD, rl.length)), r1(off)];
}

// graph_routes.py cut_edges: the route's pieces from s = lo to s = hi
function cutEdges(edges, lo, hi) {
  const out = [];
  let acc = 0.0;
  for (const [e, d, f, t] of edges) {
    const a = acc, b = acc + Math.abs(t - f);
    acc = b;
    if (b <= lo + 1e-9 || a >= hi - 1e-9) continue;
    out.push([e, d, r2(f + d * (Math.max(lo, a) - a)), r2(f + d * (Math.min(hi, b) - a))]);
  }
  return out;
}

// graph_routes.py _piece_points: a piece's points, the way it runs
function piecePoints(net, piece) {
  const [e, , t0, t1] = piece, seg = net.lines[e].substring(Math.min(t0, t1), Math.max(t0, t1));
  const c = seg instanceof Line ? seg.pts.map((p) => [p[0], p[1]]) : [seg];
  return t0 > t1 ? c.reverse() : c;
}
const lineOf = (net, edges) => edges.flatMap((p) => piecePoints(net, p));
const same = (a, b) => a.length === b.length && a.every((p, k) => p.length === b[k].length && p.every((v, j) => v === b[k][j]));

// ---------------------------------------------------------------------------------------------------- a route
// What the routes are made with: the network, the way trams run on each edge, the file's signs, depots and loop tracks,
// the timetable's stops (Map(ID -> [x, y]) in the city frame) and their names (Map(ID -> name))
export function matchContext(net, file, stops, names) {
  return {
    net, oneway: net.dir, stops, names,
    signs: new Map(Object.entries(file.signs || {})),
    depots: new Set(file.depots || []),
    loops: (file.loops || []).map((f) => ({ terminus: f.terminus, arrive: f.arrive, lines: new Set(f.lines), points: f.points })),
  };
}

// The shape's route as graph_routes.py main() makes it: { route, route_id, direction, shape, trips, pullIn, pullOut,
// edges, off, length, stops, status }. `sh.xy`: the shape's points (city frame) as the timetable gives them.
export function routeOf(ctx, sh) {
  const { net, oneway, stops, signs } = ctx, xy = sh.xy;
  const path = xy.filter((p, i) => !i || dist(p, xy[i - 1]) > 0.5);
  const m = match(net, path);
  let edges = [], line = m.points, length = m.length;
  const off = [];
  for (const p of m.pieces) {
    if (p.off) {
      let ln = 0;
      for (let k = 1; k < p.off.length; k++) ln += dist(p.off[k - 1], p.off[k]);
      off.push([r1(p.off[0][0]), r1(p.off[0][1]), r1(ln)]);
      continue;
    }
    edges.push([p[0], p[1] > 0 ? 1 : -1, r2(p[2]), r2(p[3])]);
  }
  let mended;
  [edges, mended] = repair(net, edges, new Line(path), oneway);
  const ids = sh.stops, at = (k) => (ids.length && stops.has(ids[k]) ? stops.get(ids[k]) : null);
  const moved = anchorEnds(net, edges, at(0), at(ids.length - 1), oneway);
  if (!same(moved, edges)) { edges = moved; mended++; }
  if (mended) { line = lineOf(net, edges); length = new Line(line).length; }
  // (a route matched from its shape starts and ends at its first and last stops' timetable points; it starts and ends
  // at those stops' points instead, beside their signs, #1241)
  const [at0, at1] = atEnds(line, ids, stops);
  const sign = (k) => (ids.length ? signs.get(ids[k]) ?? null : null);
  const signed = toSigns(net, edges, sign(0), sign(ids.length - 1), oneway);
  if (!same(signed, edges)) { edges = signed; line = lineOf(net, edges); length = new Line(line).length; }
  let st = stopsOn(ctx, line, ids);
  const bySign = (stop) => {
    const q = signs.get(stop[0]);
    if (!q || stop[1] === null || line.length < 2) return false;
    const p = new Line(line).at(stop[1]);
    return Math.hypot(p[0] - q[2], p[1] - q[3]) <= SIGN_NEAR;
  };
  const lo = st.length && at0 && bySign(st[0]) && st[0][1] > 0.05 && st[0][1] <= SIGN_REACH ? st[0][1] : 0.0;
  const z = st[st.length - 1], hi = st.length && at1 && bySign(z) && length - z[1] > 0.05 && length - z[1] <= SIGN_REACH ? z[1] : length;
  if ((lo > 0.0 || hi < length) && hi - lo > 1.0) {
    edges = cutEdges(edges, lo, hi);
    line = lineOf(net, edges);
    length = new Line(line).length;
    st = stopsOn(ctx, line, ids);
  }
  let gap = null;
  for (const o of off) if (!gap || o[2] > gap[2]) gap = o;
  const cut = breaks(net, edges);
  let status = 'covered';
  if (gap && gap[2] >= GAP) status = `no track for ${gap[2].toFixed(0)} m at (${gap[0].toFixed(0)}, ${gap[1].toFixed(0)})`;
  else if (cut.length) {
    const q = net.lines[cut[0][1]].at(edges[cut[0][0]][3]);
    status = `no connection at (${q[0].toFixed(0)}, ${q[1].toFixed(0)})`;
  }
  return { route: sh.route, route_id: sh.route_id, direction: sh.direction, shape: sh.shape, trips: sh.trips, pullIn: sh.pullIn,
    pullOut: sh.pullOut, edges, off, length: r1(length), stops: st, status };
}

// ---------------------------------------------------------------------------------------------------- by the stops
// A trip's route from the order of its stops alone, for a shape the timetable does not draw, or draws where no track or
// connection is, or away from its stops (#1017): the shortest way trams run from each stop's track to the next's, the
// stops' tracks chosen together. A stop's track is its sign's (file.signs), or any other within STOP_OUT m of its
// timetable point where the sign's costs more than OFF_SIGN m of way (Kubánské náměstí's is on a track that does not run
// to the next stop), the nearer and those with the stop on their right first. A leg more than LEG_OVER m and half as
// much again over the straight line is no leg: on the pinned feed's and the December pack's 791 legs the most is 650 m
// over (Malostranská - Královský letohrádek). The result as routeOf's, with `by: 'stops'`.
const STOP_OUT = 20.0, LEG_OVER = 1500.0, OFF_WEIGHT = 10.0, LEFT_COST = 20.0, OFF_SIGN = 300.0;
const STOP_AWAY = 40.0; // m: a stop this far off its shape's route is not on it (the most on the known routes: 17.3 m)
export function stopsRoute(ctx, sh) {
  const { net, oneway, stops, signs, names } = ctx, ids = sh.stops, name = (id) => names.get(id) || id;
  const rec = { route: sh.route, route_id: sh.route_id, direction: sh.direction, shape: sh.shape, trips: sh.trips, pullIn: sh.pullIn,
    pullOut: sh.pullOut, edges: [], off: [], length: 0, stops: ids.map((id) => [id, null, null]), status: '', by: 'stops' };
  const at = []; // the stops with a place: [ID, [x, y], [[edge, dir, m, cost], ...]]
  for (const id of ids) {
    const q = signs.get(id), p = stops.get(id) ?? (q ? [q[2], q[3]] : null);
    if (!p) continue;
    const tracks = [];
    const put = (e, m, cost) => { for (const d of [1, -1]) if (!oneway[e] || oneway[e] === d) tracks.push([e, d, m, cost(d)]); };
    const signed = q && Math.hypot(p[0] - q[2], p[1] - q[3]) <= SIGN_LOOK;
    if (signed) put(q[0], q[1], () => 0);
    for (const [e, off, m] of net.near(p[0], p[1], STOP_OUT)) {
      if (signed && e === q[0]) continue;
      const ln = net.lines[e], a = ln.at(Math.max(0, m - 1)), b = ln.at(Math.min(ln.length, m + 1));
      const right = (p[0] - a[0]) * (b[1] - a[1]) - (p[1] - a[1]) * (b[0] - a[0]);
      put(e, m, (d) => (signed ? OFF_SIGN : 0) + OFF_WEIGHT * off + (right * d > 0 ? 0 : LEFT_COST));
    }
    if (!tracks.length) return { ...rec, status: `no track within ${STOP_OUT} m of the stop ${name(id)} (its route by its stops)` };
    at.push([id, p, tracks]);
  }
  if (at.length < 2) return { ...rec, status: 'fewer than two of its stops have a place (its route by its stops)' };
  // (the cheapest way to each of a stop's tracks over those of the stop before)
  let best = at[0][2].map((t) => ({ cost: t[3], way: null, up: null }));
  for (let k = 1; k < at.length; k++) {
    const [, p, tracks] = at[k], [, p0, from] = at[k - 1], over = 1.5 * dist(p0, p) + LEG_OVER;
    const next = tracks.map(([f, fd, u, cost]) => {
      let b = null;
      from.forEach(([e, d, t], i) => {
        if (!best[i]) return;
        const w = e === f && d === fd && (u - t) * d > 0 ? [Math.abs(u - t), [[e, d, t, u]]] : shortestWay(net, oneway, e, d, t, f, fd, u, over);
        if (w && w[0] <= over && (!b || best[i].cost + w[0] + cost < b.cost)) b = { cost: best[i].cost + w[0] + cost, way: w[1], up: best[i] };
      });
      return b;
    });
    if (!next.some(Boolean)) return { ...rec, status: `no way over the tracks from ${name(at[k - 1][0])} to ${name(at[k][0])} (its route by its stops)` };
    best = next;
  }
  const ways = [];
  for (let b = best.filter(Boolean).sort((x, y) => x.cost - y.cost)[0]; b.way; b = b.up) ways.unshift(b.way);
  const edges = [];
  for (const way of ways) way.forEach(([e, d, a, b], i) => {
    const z = edges[edges.length - 1];
    if (i === 0 && z && z[0] === e && z[1] === d) z[3] = r2(b); else edges.push([e, d, r2(a), r2(b)]);
  });
  const line = lineOf(net, edges);
  return { ...rec, edges, length: r1(new Line(line).length), stops: stopsOn(ctx, line, ids), status: breaks(net, edges).length ? 'no connection (its route by its stops)' : 'covered' };
}

// Why a matched route is not its trips': its status, or a stop of theirs STOP_AWAY m off it; null where it is
export function notItsWay(r) {
  if (r.status !== 'covered') return r.status;
  const q = r.stops.find((s) => s[2] !== null && s[2] > STOP_AWAY);
  return q ? `its shape runs ${q[2].toFixed(0)} m off its stop ${q[0]}` : null;
}

// A shape's route in the page: matched from its points, and where those give none that is its trips' (none drawn, no track
// or connection there, away from the stops) `mine`, the file's route of its line with its stops, else one made of its
// stops, with `why`
export function wayOf(ctx, sh, mine = null) {
  const r = sh.xy.length > 1 ? routeOf(ctx, sh) : null, why = r ? notItsWay(r) : 'the timetable draws no way for it';
  if (!why) return r;
  if (mine) return mine;
  const x = stopsRoute(ctx, sh);
  if (x.status === 'covered') return { ...x, why };
  return r?.status === 'covered' ? r : { ...(r ?? x), status: `${why}; ${x.status}` };
}

// graph_routes.py at_ends: whether the route starts at its first stop's timetable point, and ends at its last's
function atEnds(line, ids, stops) {
  if (line.length < 2 || !ids.length) return [false, false];
  const rl = new Line(line), s = [ids[0], ids[ids.length - 1]].map((k) => (stops.has(k) ? rl.project(...stops.get(k)) : null));
  return [s[0] !== null && s[0] <= END_AT, s[1] !== null && s[1] >= rl.length - END_AT];
}

// graph_routes.py main's stops_on: the route's `stops` on its line, [ID, s, offset] or [ID, null, null]
function stopsOn(ctx, line, ids) {
  const rl = line.length > 1 ? new Line(line) : null;
  return ids.map((id) => (!ctx.stops.has(id) || !rl ? [id, null, null] : [id, ...stopS(rl, ctx.stops.get(id), ctx.signs.get(id) ?? null)]));
}

// ---------------------------------------------------------------------------------------------------- the ends' turns
// graph_routes.py way_on: the metres from route a's end onto route b within JOIN_WITHIN of b's start, never reversing;
// null where it cannot. `how` gets the best way's `keep` and `way`.
function wayOn(net, oneway, a, b, bound = TURN_BOUND, how = null) {
  const [e, d, , t] = a[a.length - 1], froms = [[e, d, t, a.length]];
  let back = Math.abs(t - a[a.length - 1][2]);
  for (let k = a.length - 2; k >= 0; k--) {
    if (back > LEAVE_WITHIN) break;
    const [x, xd, x0, x1] = a[k];
    froms.push([x, xd, x1, k + 1]);
    back += Math.abs(x1 - x0);
  }
  let acc = 0.0, best = null;
  for (const [f, fd, u, u1] of b) {
    if (acc > JOIN_WITHIN) break;
    if (f === e && fd === d && (u - t) * d >= -1.0) return Math.max(0.0, (u - t) * d);
    if (a.some(([x, xd, x0, x1]) => x === f && xd === fd && Math.min(x0, x1) - 1.0 <= u && u <= Math.max(x0, x1) + 1.0)) return 0.0;
    for (const [x, xd, tx, keep] of froms) {
      const w = shortestWay(net, oneway, x, xd, tx, f, fd, u, best === null ? bound : Math.min(bound, best));
      if (w !== null && (best === null || w[0] < best)) {
        best = w[0];
        if (how) Object.assign(how, { keep, way: w[1] });
      }
    }
    acc += Math.abs(u1 - u);
  }
  return best;
}

// graph_routes.py backed: whether a tram from a's end, on at most FORWARD m and backing at most BACK m, comes to b's
// start moving b's way (`facing` 1) or against it (-1)
function backed(net, oneway, a, b, facing) {
  const [e, d, , t] = a[a.length - 1], [f, fd, u] = b[0], m = fd * facing, len = net.len, free = new Int8Array(net.n);
  const stops = [[e, d, t]], heap = new Heap(lessDXE), seen = new Set();
  heap.push([d > 0 ? len[e] - t : t, e, d > 0 ? 1 : 0]);
  while (heap.size) {
    const [dd, x, end] = heap.pop();
    if (seen.has(x * 2 + end) || dd > FORWARD) continue;
    seen.add(x * 2 + end);
    stops.push([x, end === 1 ? 1 : -1, end === 1 ? len[x] : 0.0]);
    for (const [y, yend] of net.passesOf(x, end)) {
      const yd = yend === 0 ? 1 : -1;
      if (!(oneway[y] && oneway[y] !== yd)) heap.push([dd + len[y], y, 1 - yend]);
    }
  }
  for (const [x, xd, tx] of stops) {
    if (x === f && -xd === m && (u - tx) * m >= -1.0) return true;
    if (shortestWay(net, free, x, -xd, tx, f, m, u, BACK) !== null) return true;
  }
  return false;
}

// graph_routes.py turn_of: ['loop', metres], ['triangle', null], ['single', null] or null
function turnOf(net, oneway, a, b, bound = TURN_BOUND, how = null) {
  const m = wayOn(net, oneway, a, b, bound, how);
  if (m !== null) return ['loop', m];
  for (const [kind, facing] of [['triangle', -1], ['single', 1]]) if (backed(net, oneway, a, b, facing)) return [kind, null];
  return null;
}

// graph_routes.py to_depot: the metres from t along e running d, never reversing, into a depot's track, or null
function toDepot(net, oneway, depots, e, d, t, bound = DEPOT_REACH) {
  if (depots.has(e)) return 0.0;
  const heap = new Heap(lessDXE), seen = new Set();
  heap.push([d > 0 ? net.len[e] - t : t, e, d > 0 ? 1 : 0]);
  while (heap.size) {
    const [m, x, end] = heap.pop();
    if (seen.has(x * 2 + end) || m > bound) continue;
    seen.add(x * 2 + end);
    for (const [y, yend] of net.passesOf(x, end)) {
      const yd = yend === 0 ? 1 : -1;
      if (oneway[y] && oneway[y] !== yd) continue;
      if (depots.has(y)) return m;
      heap.push([m + net.len[y], y, 1 - yend]);
    }
  }
  return null;
}

// graph_routes.py from_depots: Map(endKey -> metres) out of the depots' tracks, never reversing, to enter each edge there
function fromDepots(net, oneway, depots, bound = DEPOT_REACH) {
  const heap = new Heap(lessDXE), best = new Map();
  for (const x of depots) for (const end of [0, 1]) heap.push([0.0, x, end]);
  while (heap.size) {
    const [m, x, end] = heap.pop();
    if (best.has(x * 2 + end) || m > bound) continue;
    best.set(x * 2 + end, m);
    for (const [y, yend] of net.passesOf(x, end)) {
      const yd = yend === 0 ? 1 : -1;
      if (!(oneway[y] && oneway[y] !== yd)) heap.push([m + net.len[y], y, 1 - yend]);
    }
  }
  return best;
}

// graph_routes.py rest_way: the metres from a's end to b round a resting place's track (`points`), or null
function restWay(net, oneway, a, b, points, bound = TURN_BOUND) {
  const [e, d, , t] = a[a.length - 1];
  let best = null;
  for (const q of points) {
    for (const [c, dd, u] of net.near(q[0], q[1], REST_NEAR)) {
      if (dd > REST_NEAR) continue;
      for (const cd of oneway[c] ? [oneway[c]] : [1, -1]) {
        let m1;
        if (c === e && cd === d && (u - t) * d >= -1.0) m1 = Math.max(0.0, (u - t) * d);
        else {
          const w = shortestWay(net, oneway, e, d, t, c, cd, u, bound);
          if (w === null) continue;
          m1 = w[0];
        }
        const m2 = wayOn(net, oneway, [[c, cd, u, u]], b, bound);
        if (m2 !== null && (best === null || m1 + m2 < best)) best = m1 + m2;
      }
    }
  }
  return best;
}

// graph_routes.py ends and main()'s after it: each covered route's `turn` [start, end] and `turnM`, in place, in the
// routes' order (the tool's: by line, direction, most trips first, shape); a route whose loop leaves it by a switch
// before its end ends on the loop's leg, its line and stops again. Returns the routes so moved.
export function routeEnds(ctx, routes) {
  const { net, oneway, names, depots, loops, stops: places } = ctx, len = net.len;
  const ok = routes.filter((r) => r.status === 'covered' && r.edges.length && r.stops.length);
  const last = (r) => names.get(r.stops[r.stops.length - 1][0]), first = (r) => names.get(r.stops[0][0]);
  for (const r of ok) { r.turn = [null, null]; r.turnM = [null, null]; }
  const rank = (k, m) => [k ? KINDS.indexOf(k[0]) : 9, m !== null && m !== undefined ? m : 0];
  const lessRank = (p, q) => p[0] < q[0] || (p[0] === q[0] && p[1] < q[1]);
  const better = (r, i, got) => {
    if (got && lessRank(rank(got, got[1]), rank(r.turn[i] ? [r.turn[i]] : null, r.turnM[i]))) {
      r.turn[i] = got[0];
      r.turnM[i] = got[1] !== null ? r1(got[1]) : null;
    }
  };
  const left = new Map(); // a -> [metres, a, how] of a's shortest loop
  const meet = (a, b) => {
    const how = {}, got = turnOf(net, oneway, a.edges, b.edges, TURN_BOUND, how);
    better(a, 1, got);
    better(b, 0, got);
    if (got && got[0] === 'loop' && (!left.has(a) || got[1] < left.get(a)[0])) left.set(a, [got[1], a, how]);
  };
  for (const a of ok) for (const b of ok) if (a !== b && last(a) !== undefined && last(a) === first(b)) meet(a, b);
  const alone = (r, i) => !ok.some((o) => o !== r && (i === 0 ? last(o) === first(r) : first(o) === last(r)));
  for (const a of ok) if (alone(a, 1)) for (const b of ok) if (b !== a && b.route === a.route && b.direction !== a.direction) meet(a, b);
  for (const b of ok) if (alone(b, 0)) for (const a of ok) if (a !== b && a.route === b.route && a.direction !== b.direction) meet(a, b);
  // (the timetable's pull-ins end in a depot and its pull-outs start in one: the depot turns the tram)
  const out = depots.size ? fromDepots(net, oneway, depots) : new Map();
  const passed = new Map();
  for (const r of ok) {
    if ((r.pullIn ?? 0) < 0.5 && (r.pullOut ?? 0) < 0.5) {
      if (!passed.has(r.route)) passed.set(r.route, new Set());
      for (const s of r.stops.slice(1, -1)) passed.get(r.route).add(s[0]);
    }
  }
  const tally = new Map(); // `line|direction|stop|i` -> [line, direction, stop, i, trips]
  for (const r of ok) for (const i of [0, 1]) {
    if (((i ? r.pullIn : r.pullOut) ?? 0) >= 0.5) continue;
    const s = r.stops[i ? r.stops.length - 1 : 0][0], k = `${r.route}|${r.direction}|${s}|${i}`, x = tally.get(k);
    if (x) x[4] += r.trips ?? 1; else tally.set(k, [r.route, r.direction, s, i, r.trips ?? 1]);
  }
  const pulled = (r, i) => {
    const s = r.stops[i ? r.stops.length - 1 : 0][0];
    if (!passed.get(r.route)?.has(s)) return false;
    const mine = tally.get(`${r.route}|${r.direction}|${s}|${i}`)?.[4] ?? 0;
    for (const [ln, d, t, j, n] of tally.values()) {
      if (ln !== r.route || d === r.direction || j === i) continue;
      const near = places.has(s) && places.has(t) && dist(places.get(s), places.get(t)) <= PAIR_NEAR;
      if ((names.get(t) === names.get(s) || (places.size && near)) && Math.min(n, mine) >= PAIR_SHARE * Math.max(n, mine)) return false;
    }
    return true;
  };
  for (const r of ok) for (const i of [0, 1]) {
    const marked = ((i === 1 ? r.pullIn : r.pullOut) ?? 0) >= 0.5;
    if (!marked && (r.turn[i] !== null || !depots.size) && !(depots.size && pulled(r, i))) continue;
    if (marked) { r.turn[i] = 'depot'; r.turnM[i] = null; }
    if (!depots.size) continue;
    let m;
    if (i === 1) { const [e, d, , t] = r.edges[r.edges.length - 1]; m = toDepot(net, oneway, depots, e, d, t); }
    else {
      const [f, fd, u] = r.edges[0];
      if (depots.has(f)) m = 0.0;
      else {
        m = null;
        for (const [y, ye] of net.passesOf(f, fd > 0 ? 0 : 1)) { const v = out.get(y * 2 + ye); if (v !== undefined && (m === null || v < m)) m = v; }
        m = m === null ? null : m + (fd > 0 ? u : len[f] - u);
      }
    }
    if (m !== null && m <= DEPOT_REACH) { r.turn[i] = 'depot'; r.turnM[i] = r1(m); }
  }
  // (a line's trams rest in a loop of several tracks where data/truth.json loopTracks says)
  for (const f of loops) {
    const arr = ok.filter((a) => last(a) === (f.arrive ?? f.terminus) && f.lines.has(String(a.route)));
    const dep = ok.filter((b) => first(b) === f.terminus && f.lines.has(String(b.route)));
    const got = new Map();
    for (const a of arr) for (const b of dep) {
      const m = restWay(net, oneway, a.edges, b.edges, f.points);
      if (m === null) continue;
      for (const [r, i] of [[a, 1], [b, 0]]) {
        const k = got.get(r)?.[i];
        if (!got.has(r)) got.set(r, {});
        got.get(r)[i] = k === undefined ? m : Math.min(m, k);
      }
    }
    for (const [r, x] of got) for (const i of [0, 1]) if (x[i] !== undefined) { r.turn[i] = 'loop'; r.turnM[i] = r1(x[i]); }
  }
  // (an end still without a way, and no depot near: any route ending (starting) near it, of any line)
  if (places.size) {
    const near = (s, t) => places.has(s) && places.has(t) && dist(places.get(s), places.get(t)) <= PAIR_NEAR;
    for (const a of ok) {
      if (a.turn[1] !== null) continue;
      for (const b of ok) if (b !== a && near(a.stops[a.stops.length - 1][0], b.stops[0][0])) meet(a, b);
    }
    for (const b of ok) {
      if (b.turn[0] !== null) continue;
      for (const a of ok) if (a !== b && near(a.stops[a.stops.length - 1][0], b.stops[0][0])) meet(a, b);
    }
  }
  // (a route whose loop leaves it by a switch before its end ends on the leg the loop takes, #1241)
  const moved = [];
  for (const [m, a, how] of left.values()) {
    const k = how.keep ?? a.edges.length;
    if (a.turn[1] !== 'loop' || k >= a.edges.length || a.turnM[1] !== r1(m)) continue;
    let past = 0;
    for (const [, , f, t] of a.edges.slice(k)) past += Math.abs(t - f);
    const tail = [];
    let run = 0.0;
    for (const [e, d, f, t] of how.way) {
      if (run + Math.abs(t - f) >= past) { tail.push([e, d, f, r2(f + d * (past - run))]); break; }
      tail.push([e, d, f, t]);
      run += Math.abs(t - f);
    }
    a.edges = [...a.edges.slice(0, k).map((x) => x.slice()), ...tail.filter((x) => Math.abs(x[3] - x[2]) > AT_NODE)];
    a.turnM[1] = r1(m - past);
    moved.push(a);
  }
  for (const r of moved) { // (its line, length and stops again)
    const line = lineOf(net, r.edges);
    r.length = r1(new Line(line).length);
    r.stops = stopsOn(ctx, line, r.stops.map((s) => s[0]));
  }
  return moved;
}

// the tool's order of the routes: by line (its number padded to three), direction, the most trips first, shape
// (Python's str.zfill and its strings' order: by code point)
const cmp = (x, y) => (x < y ? -1 : x > y ? 1 : 0);
export const routeOrder = (a, b) => cmp(a.route.padStart(3, '0'), b.route.padStart(3, '0')) || a.direction - b.direction ||
  b.trips - a.trips || cmp(a.shape, b.shape);

// Whether the shape's points `xy` run route `r`'s way: its length within SAME_LENGTH of the route's, and its points at
// tenths of it within SAME_NEAR of the route's line (a timetable giving a shape's ID to another way, #1183: the route
// of the file is not the shape's)
const SAME_NEAR = 12.0, SAME_LENGTH = [0.03, 200.0];
export function sameWay(net, r, xy) {
  if (r.status !== 'covered' || !r.edges.length || xy.length < 2) return false;
  const shape = new Line(xy), line = new Line(lineOf(net, r.edges));
  if (Math.abs(shape.length - line.length) > SAME_LENGTH[1] + SAME_LENGTH[0] * shape.length) return false;
  for (let k = 1; k < 20; k += 2) {
    const p = shape.at(shape.length * k / 20);
    if (line.distance(p[0], p[1]) > SAME_NEAR) return false;
  }
  return true;
}
