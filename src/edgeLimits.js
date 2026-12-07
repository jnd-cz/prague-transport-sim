// SPDX-License-Identifier: AGPL-3.0-or-later
// The speed limits along a route, read from the build (#1056): data/city.limits.json (tools/edge_limits.py) holds the
// limits of every edge of the city's graph either way as stretches [from, to, km/h] in metres along the edge from its
// first node, which may reach past the edge's ends onto the route's pieces either side. Read along a route's pieces
// (src/graphRoute.js) they are what src/route.js `speedLimits` worked out along a line's route at every start: the same
// { step, values, restriction, at }, for any route and either direction. tools/edge_limits.py `along` is the same
// reading; tools/test_edge_limits.py holds it to the page's old rule on the five lines.

// the 5 m bins of `values`, each its lowest (the signs, the overlay, the benches)
const STEP = 5;
// km/h where no stretch holds a metre (none on a route over the graph)
const NONE = 99;

// The file as read: checks its format and graph build.
export function checkLimits(file, graphBuild) {
  if (file.format !== 1) throw new Error(`data/city.limits.json is of format ${file.format}, the page reads 1`);
  if (graphBuild && file.graph !== graphBuild) throw new Error(`data/city.limits.json is of graph build ${file.graph}, data/city.graph.json is ${graphBuild}: tools/rebuild.py's city phase`);
  return file;
}

// The limits along `pieces` ([{edge, dir, from, to, s0, s1}] or [[edge, dir, from, to, s0, s1]]) from s 0 to `length`:
// `top` the car's highest speed (km/h); `gentle` the autopilot's milder curves alone (no trackwork).
// Returns { step, values, restriction(s), at(s) } as src/route.js speedLimits did: `at` the lowest of the curves' and
// posted speeds (`base`) and the trackwork's (`fine`) at the metre, `restriction` the trackwork's alone (NONE where none).
export function limitsAlong(file, pieces, length, { top = Infinity, gentle = false } = {}) {
  const n = Math.ceil(length) + 1;
  const base = new Float32Array(n).fill(NONE), fine = new Float32Array(n).fill(NONE);
  const B = gentle ? file.gentle : file.base;
  const P = pieces.map((p) => (Array.isArray(p) ? { edge: p[0], dir: p[1], from: p[2], to: p[3], s0: p[4], s1: p[5] } : p));
  const fill = (arr, m0, m1, v) => { for (let m = Math.max(0, m0); m <= Math.min(n - 1, m1); m++) if (v < arr[m]) arr[m] = v; };
  for (const p of P) {
    if (Math.abs(p.to - p.from) < 1e-9 || p.s1 - p.s0 < 1e-9) continue;
    const k = (p.to - p.from) / (p.s1 - p.s0), side = p.dir > 0 ? 0 : 1;
    const sOf = (t) => p.s0 + (t - p.from) / k;
    // (base: half-open, a metre each; fine: from floor(from) to floor(to), as the page's restrictions)
    for (const [f, t, v] of B[p.edge][side]) {
      const a = sOf(f), b = sOf(t), lo = Math.min(a, b), hi = Math.max(a, b);
      fill(base, Math.ceil(lo - 1e-9), Math.ceil(hi - 1e-9) - 1, v);
    }
    if (gentle) continue;
    for (const [f, t, v] of file.fine[p.edge][side]) {
      const a = sOf(f), b = sOf(t);
      fill(fine, Math.floor(Math.min(a, b)), Math.floor(Math.max(a, b)), v);
    }
  }
  if (!gentle) for (const [a, b] of loopsOn(file.loops, P)) fill(fine, Math.floor(a), Math.floor(b + file.facts.past), file.facts.loop);
  // (a metre no stretch holds half-open, the route's last at its edge's very end: the metre before it)
  for (let m = 0; m < n; m++) if (base[m] === NONE) base[m] = m ? base[m - 1] : (base.find((v) => v !== NONE) ?? NONE);
  for (let m = 0; m < n; m++) base[m] = Math.min(base[m], top);
  const values = new Float32Array(Math.ceil(length / STEP) + 1).fill(NONE);
  for (let m = 0; m < n; m++) {
    const i = Math.floor(m / STEP);
    if (i < values.length) values[i] = Math.min(values[i], base[m], fine[m]);
  }
  if (values.length > 1 && values[values.length - 1] === NONE) values[values.length - 1] = values[values.length - 2];
  const metre = (s) => Math.max(0, Math.min(n - 1, Math.floor(s)));
  return { step: STEP, values, restriction: (s) => fine[metre(s)], at: (s) => { const m = metre(s); return Math.min(base[m], fine[m]); } };
}

// [[from, to]] in route metres of the turning loops' paths (file.loops: [[edge, dir], ...]) the route follows whole, or
// starts or ends on (tools/track_loops.py on_route, tools/edge_limits.py loops_on)
export function loopsOn(paths, pieces) {
  const seq = [];
  for (const p of pieces) {
    const d = p.dir > 0 ? 1 : -1, last = seq[seq.length - 1];
    if (last && last[0] === p.edge && last[1] === d) last[3] = p.s1;
    else seq.push([p.edge, d, p.s0, p.s1]);
  }
  const out = [];
  for (const path of paths || []) {
    const k = path.length;
    for (let i = 0; i < seq.length; i++) {
      for (let j = 0; j < k; j++) {
        if (seq[i][0] !== path[j][0] || seq[i][1] !== path[j][1] || (j && i)) continue;
        let m = 0;
        while (j + m < k && i + m < seq.length && seq[i + m][0] === path[j + m][0] && seq[i + m][1] === path[j + m][1]) m++;
        if (j + m < k && i + m !== seq.length) continue;
        out.push([seq[i][2], seq[i + m - 1][3]]);
      }
    }
  }
  out.sort((a, b) => a[0] - b[0] || a[1] - b[1]);
  const merged = [];
  for (const [a, b] of out) {
    const last = merged[merged.length - 1];
    if (last && a <= last[1] + 0.5) last[1] = Math.max(last[1], b); else merged.push([a, b]);
  }
  return merged.filter(([a, b]) => b - a > 0.5);
}
