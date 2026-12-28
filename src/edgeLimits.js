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
// Returns { step, values, restriction(s), at(s), speedSwitches } as src/route.js speedLimits did: `at` the lowest of the
// curves' and posted speeds (`base`) and the trackwork's (`fine`) at the metre, `restriction` the trackwork's alone (NONE
// where none). `speedSwitches`: the speed switches' stretches on the route (the file's `speedSwitches`, #380), each
// { number, trunk, leg, a, b, v, open } from route metre a to b: held at the facing switch's speed (`fine`, as any facing
// switch) until the game sets `open`, while the switch signal shows the number, and then at `v` (src/game.js,
// src/rideGame.js). `values` holds them shut.
export function limitsAlong(file, pieces, length, { top = Infinity, gentle = false } = {}) {
  const n = Math.ceil(length) + 1;
  const base = new Float32Array(n).fill(NONE), fine = new Float32Array(n).fill(NONE);
  const B = gentle ? file.gentle : file.base;
  const P = pieces.map((p) => (Array.isArray(p) ? { edge: p[0], dir: p[1], from: p[2], to: p[3], s0: p[4], s1: p[5] } : p));
  const fill = (arr, m0, m1, v) => { for (let m = Math.max(0, m0); m <= Math.min(n - 1, m1); m++) if (v < arr[m]) arr[m] = v; };
  // (the speed switches' stretches, by edge and side: the same stretch of `fine` to the decimetre, tools/edge_limits.py)
  const fast = new Map(), speedSwitches = [], facing = file.facts?.facing ?? 15;
  if (!gentle) for (const q of file.speedSwitches || []) fast.set(`${q.edge}:${q.dir}:${q.from}:${q.to}`, q);
  let hold = null;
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
      const a = sOf(f), b = sOf(t), q = v === facing && fast.size ? fast.get(`${p.edge}:${side}:${f}:${t}`) : null;
      if (q) {
        // (held apart: `at` applies it, open or shut; a metre's other trackwork stays in `fine`)
        const m0 = Math.max(0, Math.floor(Math.min(a, b))), m1 = Math.min(n - 1, Math.floor(Math.max(a, b)));
        if (m1 < m0) continue;
        hold ||= new Int16Array(n).fill(-1);
        for (let m = m0; m <= m1; m++) if (hold[m] < 0) hold[m] = speedSwitches.length;
        speedSwitches.push({ number: q.number, trunk: q.trunk, leg: q.leg, a: m0, b: m1, v: q.v, open: false });
        continue;
      }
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
    if (i < values.length) values[i] = Math.min(values[i], base[m], fine[m], hold && hold[m] >= 0 ? facing : NONE);
  }
  if (values.length > 1 && values[values.length - 1] === NONE) values[values.length - 1] = values[values.length - 2];
  const metre = (s) => Math.max(0, Math.min(n - 1, Math.floor(s)));
  // (a speed switch's stretch: its number while open, else the facing switch's speed)
  const held = (m) => { const k = hold ? hold[m] : -1; if (k < 0) return NONE; const q = speedSwitches[k]; return q.open ? q.v : facing; };
  return { step: STEP, values, speedSwitches, restriction: (s) => { const m = metre(s); return Math.min(fine[m], held(m)); },
    at: (s) => { const m = metre(s); return Math.min(base[m], fine[m], held(m)); } };
}

// The lower limits ahead of a tram whose front is at s: [{ v, d, point? }], `d` metres on, each under `cur` (the limit
// under the tram now). `at(s)` the limit at a metre, an entry where it changes; `points` those the front alone keeps
// ({ s, v }: a stop's sign passed without stopping), until the front is at them. Looked for `reach` m ahead.
export function lowerAhead(at, cur, s, points = [], reach = 300) {
  const out = [];
  let was = cur;
  for (let d = 1; d < reach; d += 1) {
    const v = at(s + d);
    if (v < cur && v !== was) out.push({ v, d });
    was = v;
  }
  for (const p of points) { const d = p.s - s; if (d > 0 && d < reach && p.v < cur) out.push({ v: p.v, d, point: true }); }
  return out;
}

// the one of them that needs braking soonest, at SERVICE m/s² for all (a 10 km/h curve shortly after a 40 km/h section
// matters more than the 40): what the desk shows. The autopilot plans on each of them (src/autopilot.js).
const SERVICE = 0.7;
export function bindsFirst(ahead) {
  let best = null, least = Infinity;
  for (const l of ahead) {
    const v = Math.sqrt((l.v / 3.6) ** 2 + 2 * SERVICE * l.d); // the speed allowed now to make it
    if (v < least) { least = v; best = l; }
  }
  return best;
}

// Diagnostic boards along a route (src/game.js, the city's src/cityTrackSigns.js): a curve's limit with no real sign (R 25
// m and more; kept for diagnosis until a more stable release, maintainer, 2026-11-08). Where the limit lies under both
// the posted speed and the restrictions for 25 m or more: the lowest at the start, 12 m before it, and the speed after
// it. They show only with the debug overlay (F8, src/debugOverlay.js; #389): in the old design they read as real signs,
// three to one against those. `lim`: limitsAlong's; `postedAt(s)`: km/h posted at route s (50 untagged, under the car's
// top); `plan`: signsAlong's boards (none near a curve's own board). [{ s, v, movable }], movable 'after' for one that
// raises the limit (mounted past a platform, not before it).
export function diagnosticBoards(lim, postedAt, plan) {
  const out = [], step = lim.step, vals = lim.values;
  const curveBin = (i) => vals[i] < Math.min(postedAt(i * step), lim.restriction(i * step + step / 2));
  const near = (s) => plan.some((g) => g.kind === 'smallRadius' && Math.abs(g.s - s) < 40);
  let last = -1e9;
  for (let i = 1; i < vals.length; i++) {
    if (!curveBin(i) || curveBin(i - 1)) continue;
    let k = i, low = vals[i];
    while (k < vals.length && curveBin(k)) low = Math.min(low, vals[k++]);
    if ((k - i) * step < 25 || near(i * step)) { i = k; continue; }
    for (const [s, v] of [[i * step - 12, low], [k * step, vals[Math.min(k, vals.length - 1)]]]) {
      if (s - last < 35 || s < 20) continue;
      last = s;
      out.push({ s, v, movable: v > low ? 'after' : true });
    }
    i = k;
  }
  return out;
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

// The speed boards along a route (data/city.limits.json `signs`, tools/edge_limits.py, #1056): each record a place
// {kind, at: [edge, m], dir, from, ...} that the route passes its way, coming onto its edge by one of the ends `from`
// lists (-1: the route starts on that edge); a warning only where the route goes on to the restriction it is for
// (`for`). As src/speedSigns.js planSigns gave them: [{kind, s, v?, digit?, arrow?, curve?, permille?}] by s, a speed
// over `top` (the car's highest) shown as `top`.
export function signsAlong(list, pieces, { top = Infinity } = {}) {
  const P = pieces.map((p) => (Array.isArray(p) ? { edge: p[0], dir: p[1], from: p[2], to: p[3], s0: p[4], s1: p[5] } : p));
  const on = new Map();
  P.forEach((p, k) => { const key = `${p.edge},${p.dir > 0 ? 1 : -1}`; if (!on.has(key)) on.set(key, []); on.get(key).push(k); });
  const exit = (p) => p.edge * 2 + (p.dir > 0 ? 1 : 0);
  // [piece index, s] where the route passes (edge, m) the way d, or null
  const find = (e, m, d) => {
    for (const k of on.get(`${e},${d}`) || []) {
      const p = P[k];
      if (Math.min(p.from, p.to) - 1e-6 <= m && m <= Math.max(p.from, p.to) + 1e-6) return [k, p.s0 + (p.s1 - p.s0) * Math.abs(m - p.from) / (Math.abs(p.to - p.from) || 1)];
    }
    return null;
  };
  const out = [];
  for (const r of list || []) {
    const hit = find(r.at[0], r.at[1], r.dir);
    if (!hit) continue;
    const [k, s] = hit, came = k ? exit(P[k - 1]) : -1;
    if (!r.from.includes(came)) continue;
    if (r.for) { const f = find(r.for[0], r.for[1], r.dir); if (!f || f[1] < s) continue; }
    const g = { kind: r.kind, s };
    for (const x of ['v', 'digit', 'arrow', 'curve', 'permille']) if (r[x] !== undefined) g[x] = r[x];
    if (g.v !== undefined && g.kind === 'higher') g.v = Math.min(g.v, top);
    out.push(g);
  }
  return out.sort((a, b) => a.s - b.s);
}
