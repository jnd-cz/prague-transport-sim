// SPDX-License-Identifier: AGPL-3.0-or-later
// A route's lists at `s` read from the city graph's edges on the page (#34, #32 step 2): tools/edge_lists.py's rules
// (tools/test_edge_lists_js.py holds the two to the same lists), for any route, in either direction, where the line
// file has them only for the line's own. `pieces`: the route's [[edge, dir, from, to, s0, s1], ...] (src/routeFile.js;
// metres along the graph's edge from its first node, `s` along the route). Within a piece `s` and the edge's metres run
// in proportion.
//
//   speeds(pieces, speedsJson.runs, n, 5)        // km/h every 5 m, as the line's `speed.osm` (0: untagged)
//   curvature(pieces, curvJson.curvature, n)     // K / radius every metre, as the line's `curvature.path`
//   intervals(pieces, structures.bridges, 8)     // [[s0, s1], ...] where the route runs an edge's stretches
//   samples(pieces, heightsJson.z, 2, n, 2)      // an edge's values every `step` m, every `every` m of the route
//   samples(pieces, cantJson.cant, 2, n, 2, true) // the same signed by the way the route runs (cant: + left rail lower)

// A route's pieces in order of s, to find where an s lies on the graph.
export class Along {
  constructor(pieces) {
    this.pieces = pieces.filter((p) => p[5] > p[4]);
    this.starts = this.pieces.map((p) => p[4]);
  }

  // [edge, metres along it from its first node, dir] at route position s, or null off the pieces
  at(s) {
    const P = this.pieces;
    if (!P.length) return null;
    let lo = 0, hi = P.length;
    while (lo < hi) { const m = (lo + hi) >> 1; if (this.starts[m] <= s) lo = m + 1; else hi = m; }
    const [e, d, t0, t1, s0, s1] = P[Math.max(0, lo - 1)];
    if (s < s0 - 1e-6 || s > s1 + 1e-6) return null;
    const u = (s - s0) / (s1 - s0);
    return [e, t0 + (t1 - t0) * u, d];
  }

  // the same, the last piece's end for an s a hair past it (the path's last sample)
  atOrEnd(s) {
    return this.at(s) ?? (this.pieces.length ? this.at(Math.min(s, this.pieces[this.pieces.length - 1][5])) : null);
  }
}

// the value of the run [from, to, value] holding t (the last whose `from` is at or before t)
export function runValue(runs, t) {
  let v = 0;
  for (const [f, , x] of runs) { if (f <= t + 1e-9) v = x; else break; }
  return v;
}

// km/h at s = k * step for k < n (0: untagged or off the graph), from each edge's runs (data/city.speeds.json `runs`)
export function speeds(pieces, runsByEdge, n, step = 5) {
  const a = new Along(pieces), out = new Array(n);
  for (let k = 0; k < n; k++) {
    const hit = k ? a.atOrEnd(k * step) : a.at(0);
    out[k] = hit ? runValue(runsByEdge[hit[0]], hit[1]) : 0;
  }
  return out;
}

// K / radius at every metre s < n, from each edge's values every metre from its first node (data/city.curvature.json;
// unsigned: a route the other way along an edge reads the same), interpolated between the edge's metres
export function curvature(pieces, curvByEdge, n) {
  const a = new Along(pieces), out = new Array(n);
  for (let s = 0; s < n; s++) {
    const hit = a.atOrEnd(s);
    const vals = hit && curvByEdge[hit[0]];
    if (!vals || !vals.length) { out[s] = 0; continue; }
    const t = Math.min(Math.max(hit[1], 0), vals.length - 1);
    const i = vals.length > 1 ? Math.min(Math.floor(t), vals.length - 2) : 0, w = vals.length > 1 ? t - i : 0;
    out[s] = pyRound(vals[i] * (1 - w) + vals[Math.min(i + 1, vals.length - 1)] * w);
  }
  return out;
}

// m: two stretches this near are one (tools/edge_lists.py JOIN)
const JOIN = 2.5;

// [[s0, s1], ...] where the route runs an edge's stretches [[from, to], ...] (metres from its first node), joined where
// they meet, those longer than minLen (data/city.structures.json `bridges`, `tunnels`)
export function intervals(pieces, byEdge, minLen = 0) {
  const spans = [];
  for (const [e, , t0, t1, s0, s1] of pieces) {
    const lo = Math.min(t0, t1), hi = Math.max(t0, t1);
    for (const x of byEdge[e] || []) {
      const a = Math.max(x[0], lo), b = Math.min(x[1], hi);
      if (b <= a) continue;
      const span = t1 - t0 || 1e-9, ua = (a - t0) / span, ub = (b - t0) / span;
      spans.push([s0 + (s1 - s0) * ua, s0 + (s1 - s0) * ub].sort((p, q) => p - q));
    }
  }
  spans.sort((p, q) => p[0] - q[0] || p[1] - q[1]);
  const out = [];
  for (const [sa, sb] of spans) {
    if (out.length && sa - out[out.length - 1][1] <= JOIN) out[out.length - 1][1] = Math.max(out[out.length - 1][1], sb);
    else out.push([sa, sb]);
  }
  return out.filter(([a, b]) => b - a > minLen).map(([a, b]) => [pyRound1(a), pyRound1(b)]);
}

// An edge's values every `step` m from its first node (data/city.heights.json `z`, data/city.cant.json `cant`) read
// every `every` m of the route for k < n, interpolated; `signed`: a value + to the left as the edge is drawn, negated
// where the route runs against the edge. null where the edge has none (level throughout, or no heights).
export function samples(pieces, byEdge, step, n, every = step, signed = false) {
  const a = new Along(pieces), out = new Array(n);
  for (let k = 0; k < n; k++) {
    const hit = a.atOrEnd(k * every);
    const vals = hit && byEdge[hit[0]];
    if (!vals || !vals.length) { out[k] = hit && signed ? 0 : null; continue; }
    const t = Math.min(Math.max(hit[1] / step, 0), vals.length - 1);
    const i = vals.length > 1 ? Math.min(Math.floor(t), vals.length - 2) : 0, w = vals.length > 1 ? t - i : 0;
    const v = vals[i] * (1 - w) + vals[Math.min(i + 1, vals.length - 1)] * w;
    out[k] = signed && hit[2] < 0 ? -v : v;
  }
  return out;
}

// Python's round (half to even) for the integers the tool writes, and its round(x, 1) (the value's own decimals)
function pyRound(x) {
  const f = Math.floor(x);
  if (x - f === 0.5) return f % 2 === 0 ? f : f + 1;
  return Math.round(x);
}
function pyRound1(x) { return parseFloat(x.toFixed(1)); }
