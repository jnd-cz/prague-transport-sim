// SPDX-License-Identifier: AGPL-3.0-or-later
// What lies by a tram's route, found on the track graph's edges (#1193; docs/decisions/2026-12-10-city-traffic.md §5):
// a point's nearest places on the track are (edge, metres along it from its first node), and a route reads each in its
// own `s` through its pieces (src/graphRoute.js), every piece on that edge one part of the route. So a car near a track
// is found by the track, not by a route's drawn line: the line game's routes, the free ride's (made again at each
// switch thrown) and a timetable tram's read the same edges, and a route that takes an edge twice (out and back, a
// loop) sees each pass as a part of its own.
//
// trackView(graph, routeOf, base) gives the lookups src/traffic.js reads of a route (Route's nearest, passes,
// nearestOnHeading, src/route.js) by the edges; `base`, a Route, keeps everything else (its drawn path for at(), the
// heading, the length); without one, at() and the length are the graph route's own.

const CELL = 10;      // m: the route's index cells
const REACH = 40;     // m: nearest()'s reach (Route.nearest's, about)
const FIRST = 8;      // m: nearest() looks this far first; a hit there is the nearest of all (the walkers ask it twice a step)
const SAME_PART = 2;  // m: two pieces' hits this near in s are one part of the route (the pieces meet at a node)

// A view without a drawn route. Its getters are the class's, never the view's own: V8 keeps an object's own getter in the
// shape it shares with every object that begins with the same properties, and there a ride's `routeOf` held the whole ride
// after it was replaced (the next ride's `inspectTrack`, src/cityDrive.js, begins with `nearest` too; #1481)
class GraphView {
  constructor(routeOf) { this.routeOf = routeOf; }
  get length() { return this.routeOf()?.length ?? 0; }
  get graphRoute() { return this.routeOf(); }
}

export function trackView(graph, routeOf, base = null) {
  const view = base ? Object.create(base) : new GraphView(routeOf);
  // the route's pieces' stretches of their edges, as segments in cells of CELL m: each segment of a piece's edge within
  // the piece, [ax, ay, bx, by] its part of the segment, s0 and s1 the route's s at its ends; made again when the route is
  // (the free ride's at each switch thrown). Only the route's own edges: the city's others are not looked at.
  let gr = null, X = null, cells = null, stamp = null, tick = 0;
  const index = () => {
    const R = routeOf();
    if (R === gr) return;
    gr = R;
    const seg = [];
    for (const p of R?.pieces || []) {
      if (Math.abs(p.k) < 1e-12) continue; // (a node passed)
      const P = graph.points(p.edge), C = graph.lengths(p.edge), lo = Math.min(p.from, p.to), hi = Math.max(p.from, p.to);
      for (let k = 0; k < P.length - 1; k++) {
        const m0 = Math.max(lo, C[k]), m1 = Math.min(hi, C[k + 1]), l = C[k + 1] - C[k];
        if (m1 - m0 < 1e-9 || l < 1e-9) continue;
        const u0 = (m0 - C[k]) / l, u1 = (m1 - C[k]) / l, A = P[k], B = P[k + 1];
        seg.push(A[0] + (B[0] - A[0]) * u0, A[1] + (B[1] - A[1]) * u0, A[0] + (B[0] - A[0]) * u1, A[1] + (B[1] - A[1]) * u1,
          p.s0 + (m0 - p.from) / p.k, p.s0 + (m1 - p.from) / p.k);
      }
    }
    X = Float64Array.from(seg);
    const lists = new Map();
    for (let i = 0; i < X.length; i += 6) {
      const i0 = Math.floor(Math.min(X[i], X[i + 2]) / CELL), i1 = Math.floor(Math.max(X[i], X[i + 2]) / CELL);
      const j0 = Math.floor(Math.min(X[i + 1], X[i + 3]) / CELL), j1 = Math.floor(Math.max(X[i + 1], X[i + 3]) / CELL);
      for (let ci = i0; ci <= i1; ci++) for (let cj = j0; cj <= j1; cj++) {
        const key = ci * 100003 + cj;
        let c = lists.get(key);
        if (!c) lists.set(key, (c = []));
        c.push(i / 6);
      }
    }
    cells = new Map([...lists].map(([k, v]) => [k, Int32Array.from(v)]));
    stamp = new Uint32Array(X.length / 6); tick = 0;
    view.made = (view.made || 0) + 1;
  };
  // the parts of the route within `reach` of (x, y): each segment's nearest point, into hits as [d, s, hx, hy] (hx, hy:
  // the route's heading there) in H (reused, never emptied: an array cut to 0 is allotted again as it fills, #1481)
  const H = [];
  const scan = (x, y, reach) => {
    index();
    if (++tick >= 0xffffffff) { stamp.fill(0); tick = 1; }
    const r2 = reach * reach, i0 = Math.floor((x - reach) / CELL), i1 = Math.floor((x + reach) / CELL);
    const j0 = Math.floor((y - reach) / CELL), j1 = Math.floor((y + reach) / CELL);
    let n = 0;
    for (let i = i0; i <= i1; i++) for (let j = j0; j <= j1; j++) {
      const c = cells.get(i * 100003 + j);
      if (!c) continue;
      for (let q = 0; q < c.length; q++) {
        const id = c[q];
        if (stamp[id] === tick) continue;
        stamp[id] = tick;
        const o = id * 6, ax = X[o], ay = X[o + 1], ex = X[o + 2] - ax, ey = X[o + 3] - ay, l2 = ex * ex + ey * ey;
        const u = Math.max(0, Math.min(1, ((x - ax) * ex + (y - ay) * ey) / l2));
        const px = ax + ex * u - x, py = ay + ey * u - y, d2 = px * px + py * py;
        if (d2 > r2) continue;
        const l = X[o + 5] >= X[o + 4] ? Math.sqrt(l2) : -Math.sqrt(l2); // (the route's way: s rising)
        const h = 4 * n++;
        H[h] = Math.sqrt(d2); H[h + 1] = X[o + 4] + (X[o + 5] - X[o + 4]) * u; H[h + 2] = ex / l; H[h + 3] = ey / l;
      }
    }
    return n;
  };
  // Route.nearest: { d, s } (into out when given) of the route's nearest point within `reach` (REACH), or null
  view.nearest = (x, y, out = null, reach = REACH) => {
    let n = scan(x, y, Math.min(FIRST, reach));
    if (!n && reach > FIRST) n = scan(x, y, reach);
    let b = -1;
    for (let i = 0; i < n; i++) if (b < 0 || H[i * 4] < H[b * 4]) b = i;
    if (b < 0) return null;
    if (!out) return { d: H[b * 4], s: H[b * 4 + 1] };
    out.d = H[b * 4]; out.s = H[b * 4 + 1];
    return out;
  };
  // Route.passes: every part of the route within `reach` of (x, y), the nearest point of each, nearest first
  view.passes = (x, y, reach) => {
    const n = scan(x, y, reach), order = [];
    for (let i = 0; i < n; i++) order.push(i);
    order.sort((p, q) => H[p * 4] - H[q * 4]);
    const out = [];
    for (const i of order) {
      const s = H[i * 4 + 1];
      // (a part is the route's run past the point: hits of the same part lie within the reach either side in s)
      if (!out.some((o) => Math.abs(o.s - s) < 2 * reach + SAME_PART)) out.push({ d: H[i * 4], s });
    }
    return out;
  };
  // Route.nearestOnHeading: the nearest point of the route whose heading is within acos(minAlign) of (hx, hy) (into `out`
  // when given)
  view.nearestOnHeading = (x, y, hx, hy, minAlign = 0.5, reach = REACH, out = null) => {
    let b = -1;
    for (let r = Math.min(FIRST, reach); ; r = reach) {
      const n = scan(x, y, r);
      for (let i = 0; i < n; i++) {
        if (H[i * 4 + 2] * hx + H[i * 4 + 3] * hy <= minAlign) continue;
        if (b < 0 || H[i * 4] < H[b * 4]) b = i;
      }
      if (b >= 0 || r >= reach) break;
    }
    if (b < 0) return null;
    if (!out) return { d: H[b * 4], s: H[b * 4 + 1] };
    out.d = H[b * 4]; out.s = H[b * 4 + 1];
    return out;
  };
  // without a drawn route: its point and heading at s (Route.at), and its length, from the graph
  if (!base) {
    const q = [0, 0], q2 = [0, 0], pl = {};
    view.at = (s, out = {}) => {
      const R = routeOf();
      if (!R.placeAt(Math.max(0, Math.min(R.length, s)), pl)) { out.x = 0; out.y = 0; out.hx = 1; out.hy = 0; return out; }
      graph.pointAlong(pl.edge, 0, pl.off, q);
      const L = graph.length[pl.edge], sg = pl.dir > 0 ? 1 : -1, o2 = Math.max(0, Math.min(L, pl.off + 0.5 * sg));
      graph.pointAlong(pl.edge, 0, o2 === pl.off ? pl.off - 0.5 * sg : o2, q2);
      const f = o2 === pl.off ? -1 : 1, dx = (q2[0] - q[0]) * f, dy = (q2[1] - q[1]) * f, l = Math.sqrt(dx * dx + dy * dy) || 1e-9;
      out.x = q[0]; out.y = q[1]; out.hx = dx / l; out.hy = dy / l;
      return out;
    };
    view.heading = (s, span = 6) => {
      const a = view.at(s - span), b = view.at(s + span), dx = b.x - a.x, dy = b.y - a.y, l = Math.hypot(dx, dy) || 1;
      return { hx: dx / l, hy: dy / l };
    };
  }
  view.graph = graph;
  // (the route's graph route as the route's own readers take it: src/trackPlace.js and others read route.graphRoute; over
  // `base` the view's own getter, its shape shared with no other base's)
  if (base) Object.defineProperty(view, 'graphRoute', { get: routeOf });
  return view;
}

// A graph of one edge per polyline and a graph route over each, for what has no track graph (the traffic scenes,
// tools/bench/scenes.js): [{ graph, route }] with route.pieces [[edge, 1, 0, L, 0, L]] as src/graphRoute.js makes them
export function lineGraph(polylines) {
  const pts = polylines.map((p) => p.map(([x, y]) => [x, y]));
  const cum = pts.map((p) => {
    const c = new Float64Array(p.length);
    for (let k = 1; k < p.length; k++) c[k] = c[k - 1] + Math.hypot(p[k][0] - p[k - 1][0], p[k][1] - p[k - 1][1]);
    return c;
  });
  const graph = {
    a: pts.map((_, i) => 2 * i), length: cum.map((c) => c[c.length - 1]),
    points: (i) => pts[i], lengths: (i) => cum[i],
    pointAlong(i, end, d, out = [0, 0]) {
      const p = pts[i], c = cum[i], L = c[c.length - 1], m = Math.min(L, Math.max(0, end ? L - d : d));
      let k = 1;
      while (k < p.length - 1 && c[k] < m) k++;
      const l = c[k] - c[k - 1], t = l > 0 ? (m - c[k - 1]) / l : 0;
      out[0] = p[k - 1][0] + (p[k][0] - p[k - 1][0]) * t; out[1] = p[k - 1][1] + (p[k][1] - p[k - 1][1]) * t;
      return out;
    },
  };
  const routes = graph.length.map((L, e) => ({
    length: L, pieces: [{ edge: e, dir: 1, from: 0, to: L, s0: 0, s1: L, k: 1 }],
    placeAt(s, out = {}) { out.edge = e; out.off = Math.max(0, Math.min(L, s)); out.dir = 1; return out; },
  }));
  return { graph, routes };
}
