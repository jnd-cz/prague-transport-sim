// SPDX-License-Identifier: AGPL-3.0-or-later
// What a step costs for a few hundred cars and walkers round the player (#1140 step 1,
// docs/decisions/2026-12-10-city-traffic.md), measured two ways on one street grid (N x N junctions, `gap` m apart,
// two-way streets, a ring of footway round each inner block):
//
// - `core(...)`: today's rules (src/traffic.js, through tools/bench/scenes.js as the traffic scenes drive it: a flat
//   ground, no tram, no spawning) with so many cars and walkers. Everything the game's traffic step does but the
//   ground under the wheels (#245 measured that apart). The walkers' rings are joined across the streets between
//   them (a link walk over the carriageway, as the build's crossings), so walkers cross in front of cars. The game
//   steps MAX_WALKERS walkers at most (a constant of src/traffic.js): more are stepped here by its own walkers' step
//   called once more per further MAX_WALKERS of them, while the cars see them all.
// - `kernels(...)`: only the movement and the search for who is in front, with no rules, for the three road models and
//   the two walker models the decision weighs:
//     rail   a car is (lane, s): the car in front is the next on its lane;
//     strip  a car is (lane, s, d), d its place across the lane's strip: the car in front is the next on its lane whose
//            body overlaps its own across the strip, and it moves across at a rate its speed allows;
//     free   a car is (x, y, heading): a bicycle model steered to a point ahead on its lane's line, the cars round it
//            from a grid of cells, its four corners tested against the carriageway's 0.5 m cells every step;
//     graph  a walker is (walk, s, side);
//     area   a walker is (x, y) walking to the next point of its walk, kept apart from those within 1.2 m (a grid of
//            cells), its place tested against the walkable cells.
//   All five follow with the same law (IDM) and take a random way on at a lane's end, the junction itself passed in no
//   time: the kernels compare what the state costs, not the rules laid on it.
import { build, addCar, addWalker, STEP } from './scenes.js';
import { MAX_WALKERS } from '../../src/traffic.js';
import { rng } from '../../src/random.js';

// the grid: junction (i, j) at ((i - (n - 1) / 2) * gap, (j - (n - 1) / 2) * gap); roads [{ p }] between neighbours
function grid(n, gap) {
  const at = (i, j) => [(i - (n - 1) / 2) * gap, (j - (n - 1) / 2) * gap];
  const roads = [];
  for (let i = 0; i < n; i++) for (let j = 0; j < n; j++) {
    if (i + 1 < n) roads.push({ p: [at(i, j), at(i + 1, j)] });
    if (j + 1 < n) roads.push({ p: [at(i, j), at(i, j + 1)] });
  }
  return { roads, at };
}

// a ring of four footway pieces `inset` m inside each block (i, j) .. (i + 1, j + 1) of the middle `m` x `m` blocks
function rings(n, gap, at, m, inset = 6) {
  const walks = [], lo = Math.floor((n - 1 - m) / 2);
  for (let i = lo; i < lo + m; i++) for (let j = lo; j < lo + m; j++) {
    const [x0, y0] = at(i, j), a = [x0 + inset, y0 + inset], b = [x0 + gap - inset, y0 + inset], c = [x0 + gap - inset, y0 + gap - inset],
      d = [x0 + inset, y0 + gap - inset], k = walks.length, L = gap - 2 * inset;
    [[a, b], [b, c], [c, d], [d, a]].forEach(([p, q], e) => walks.push({ p: [p, q], link: false, links: [[[k + ((e + 3) % 4), L]], [[k + ((e + 1) % 4), 0]]] }));
  }
  // a crossing straight on from each block's south side to the next block's, over the street between them (a walker
  // takes the way on that continues its own, src/traffic.js: so those walking along the south sides cross)
  const ringOf = (i, j) => ((i - lo) * m + (j - lo)) * 4;
  for (let i = lo; i + 1 < lo + m; i++) for (let j = lo; j < lo + m; j++) {
    const A = ringOf(i, j), B = ringOf(i + 1, j), k = walks.length, L = gap - 2 * inset;
    walks.push({ p: [walks[A].p[1], walks[B].p[0]], link: true, links: [[[A, L]], [[B, 0]]] });
    walks[A].links[1].push([k, 0]);
    walks[B].links[0].push([k, 2 * inset]);
  }
  return walks;
}

const median = (v) => { const s = [...v].sort((a, b) => a - b); return s[s.length >> 1]; };

// Today's rules with `cars` cars and `walkers` walkers for `t` s: ms a step (the mean, the median and the 95th
// percentile of the steps), the cars still driving at the end
export function core({ cars = 30, walkers = MAX_WALKERS, n = 6, gap = 110, t = 20, seed = 1 } = {}) {
  const { roads, at } = grid(n, gap);
  const walks = rings(n, gap, at, 3);
  const T = build({ roads, walks, seed });
  const rand = rng(seed + 7);
  const per = Math.ceil(cars / (roads.length * 2));
  let id = 0;
  for (let c = 0; c < per; c++) for (let r = 0; r < roads.length; r++) for (const dir of [1, -1]) {
    if (id >= cars) break;
    const L = T.laneList.find((l) => l.k === r && l.dir === dir).path.length;
    addCar(T, { road: r, dir, s: 2 + ((c + rand() * 0.6) * (L - 8)) / per, v: 8 + rand() * 5, id: ++id });
  }
  const W = walkers, rings4 = 36; // (the rings' own pieces: the crossings are entered from them)
  T.slots = new Array(Math.max(W, MAX_WALKERS)).fill(null);
  for (let w = 0; w < W; w++) addWalker(T, { walk: w % rings4, s: 4 + rand() * 80, dir: rand() < 0.5 ? 1 : -1, v: 1.1 + rand() * 0.5 });
  const all = T.slots, steps = Math.round(t / STEP), ms = new Float64Array(steps);
  let held = 0, onCross = 0;
  for (let k = 0; k < steps; k++) {
    T.game.clock += STEP;
    const t0 = performance.now();
    T.update(STEP, [0, 0]); // (the cars, and the first MAX_WALKERS walkers)
    for (let a = MAX_WALKERS; a < all.length; a += MAX_WALKERS) {
      const part = all.slice(a, a + MAX_WALKERS);
      T.slots = part;
      T._updateWalkers(STEP, 0, 0);
      for (let i = 0; i < part.length; i++) all[a + i] = part[i];
    }
    T.slots = all;
    ms[k] = performance.now() - t0;
    if (k % 30 === 0) { for (const c of T.cars) if (c.active && c.seen?.walker && !(c.vNow > 0.5)) held++; for (const w of all) if (w && w.walk.link) onCross++; }
  }
  const sorted = [...ms].sort((a, b) => a - b);
  const laneKm = (roads.length * 2 * gap) / 1000, walkKm = walks.reduce((a, w) => a + Math.hypot(w.p[1][0] - w.p[0][0], w.p[1][1] - w.p[0][1]), 0) / 1000;
  return { cars, walkers: W, steps, carsPerLaneKm: cars / laneKm, walkersPerKm: W / walkKm, heldByWalkers: held / (steps / 30), walkersCrossing: onCross / (steps / 30),
    meanSpeed: T.cars.filter((c) => c.active).reduce((a, c) => a + (c.vNow || 0), 0) / Math.max(1, T.cars.filter((c) => c.active).length), mean: ms.reduce((a, b) => a + b, 0) / steps, median: sorted[steps >> 1], p95: sorted[Math.floor(steps * 0.95)],
    driving: T.cars.filter((c) => c.active).length, moving: T.cars.filter((c) => c.active && c.vNow > 0.5).length,
    walking: T.slots.filter(Boolean).length };
}

// ---------------------------------------------------------------------------------------------------------- kernels
// the lanes of the grid as flat arrays: each a polyline every 2 m (xs, ys, its arc lengths), 1.75 m right of its road
function lanesOf(n, gap) {
  const { roads } = grid(n, gap), lanes = [], from = new Map();
  for (const r of roads) for (const dir of [1, -1]) {
    const [a, b] = dir > 0 ? r.p : [r.p[1], r.p[0]], L = gap - 10, hx = (b[0] - a[0]) / gap, hy = (b[1] - a[1]) / gap;
    const m = Math.ceil(L / 2) + 1, xs = new Float64Array(m), ys = new Float64Array(m), ss = new Float64Array(m);
    for (let i = 0; i < m; i++) { const s = 5 + (L * i) / (m - 1); xs[i] = a[0] + hx * s + hy * 1.75; ys[i] = a[1] + hy * s - hx * 1.75; ss[i] = (L * i) / (m - 1); }
    const lane = { id: lanes.length, xs, ys, ss, L, hx, hy, a: a.join(), b: b.join(), next: [] };
    lanes.push(lane);
    if (!from.has(lane.a)) from.set(lane.a, []);
    from.get(lane.a).push(lane);
  }
  for (const l of lanes) l.next = (from.get(l.b) || []).filter((o) => o.b !== l.a).map((o) => o.id);
  return lanes;
}

// the point s along a lane (a binary search over its arc lengths, as src/traffic.js Path.at) into out
function at(l, s, out) {
  let lo = 0, hi = l.ss.length - 1;
  while (hi - lo > 1) { const m = (lo + hi) >> 1; if (l.ss[m] <= s) lo = m; else hi = m; }
  const t = (s - l.ss[lo]) / (l.ss[hi] - l.ss[lo] || 1e-9);
  out.x = l.xs[lo] + (l.xs[hi] - l.xs[lo]) * t; out.y = l.ys[lo] + (l.ys[hi] - l.ys[lo]) * t;
  return out;
}

const idm = (v, v0, gap, dv) => {
  const sStar = 2 + Math.max(0, v * 1.2 + (v * dv) / (2 * Math.sqrt(1.5 * 2)));
  return 1.5 * (1 - (v / v0) ** 4 - (sStar / Math.max(0.1, gap)) ** 2);
};

// the carriageway's cells (0.5 m): 1 within `half` m of a street's line
function mask(n, gap, half) {
  const size = (n - 1) * gap + 40, side = Math.ceil(size / 0.5), m = new Uint8Array(side * side), o = size / 2;
  for (let r = 0; r < side; r++) for (let c = 0; c < side; c++) {
    const x = c * 0.5 - o + (((n - 1) * gap) / 2), y = r * 0.5 - o + (((n - 1) * gap) / 2);
    const dx = Math.abs(x - Math.round(x / gap) * gap), dy = Math.abs(y - Math.round(y / gap) * gap);
    if (dx < half || dy < half) m[r * side + c] = 1;
  }
  const off = o - ((n - 1) * gap) / 2 + ((n - 1) * gap) / 2;
  return (x, y) => { const c = Math.floor((x + off) / 0.5), r = Math.floor((y + off) / 0.5); return c >= 0 && r >= 0 && c < side && r < side ? m[r * side + c] : 0; };
}

function kernel(model, N, lanes, rand, inRoad, steps) {
  const lane = new Int32Array(N), s = new Float64Array(N), v = new Float64Array(N), d = new Float64Array(N), dT = new Float64Array(N),
    x = new Float64Array(N), y = new Float64Array(N), th = new Float64Array(N), v0 = new Float64Array(N);
  const P = { x: 0, y: 0 };
  for (let i = 0; i < N; i++) {
    lane[i] = i % lanes.length; s[i] = rand() * (lanes[lane[i]].L - 1); v[i] = 6 + rand() * 4; v0[i] = 9 + rand() * 5;
    const l = lanes[lane[i]]; at(l, s[i], P); x[i] = P.x; y[i] = P.y; th[i] = Math.atan2(l.hy, l.hx);
  }
  const onLane = lanes.map(() => []), order = (a, b) => s[a] - s[b];
  const cells = new Map(), CELL = 16;
  let sink = 0;
  const t0 = performance.now();
  for (let k = 0; k < steps; k++) {
    if (model !== 'free') {
      for (const a of onLane) a.length = 0;
      for (let i = 0; i < N; i++) onLane[lane[i]].push(i);
      for (const a of onLane) {
        a.sort(order);
        for (let q = 0; q < a.length; q++) {
          const i = a[q];
          let gap = 1e9, dv = 0;
          if (model === 'rail') { if (q + 1 < a.length) { gap = s[a[q + 1]] - s[i] - 4.5; dv = v[i] - v[a[q + 1]]; } } else {
            for (let u = q + 1; u < a.length; u++) { const o = a[u]; if (Math.abs(d[o] - d[i]) < 1.9) { gap = s[o] - s[i] - 4.5; dv = v[i] - v[o]; break; } }
            // (a car in the way and slow: aim past it, a metre and a half over; else back to the strip's middle)
            dT[i] = gap < 12 && dv > 2 ? 1.5 : 0;
            const rate = Math.min(1.2, v[i] * 0.25) * STEP;
            d[i] += Math.max(-rate, Math.min(rate, dT[i] - d[i]));
          }
          v[i] = Math.max(0, v[i] + idm(v[i], v0[i], gap, dv) * STEP);
          s[i] += v[i] * STEP;
        }
      }
      for (let i = 0; i < N; i++) {
        let l = lanes[lane[i]];
        if (s[i] >= l.L) { s[i] -= l.L; lane[i] = l.next[Math.floor(rand() * l.next.length)]; l = lanes[lane[i]]; }
        at(l, s[i], P); // (its pose: what the view draws)
        x[i] = P.x + l.hy * d[i]; y[i] = P.y - l.hx * d[i]; sink += x[i] + y[i];
      }
    } else {
      cells.clear();
      for (let i = 0; i < N; i++) { const key = Math.floor(x[i] / CELL) * 100003 + Math.floor(y[i] / CELL); const c = cells.get(key); if (c) c.push(i); else cells.set(key, [i]); }
      for (let i = 0; i < N; i++) {
        let l = lanes[lane[i]];
        // its place along its lane's line, and the point ahead it steers to
        s[i] = (x[i] - l.xs[0]) * l.hx + (y[i] - l.ys[0]) * l.hy;
        if (s[i] >= l.L) { lane[i] = l.next[Math.floor(rand() * l.next.length)]; l = lanes[lane[i]]; s[i] = (x[i] - l.xs[0]) * l.hx + (y[i] - l.ys[0]) * l.hy; }
        at(l, Math.max(0, Math.min(l.L, s[i] + 5 + v[i] * 0.8)), P);
        const ch = Math.cos(th[i]), sh = Math.sin(th[i]), lx = (P.x - x[i]) * ch + (P.y - y[i]) * sh, ly = -(P.x - x[i]) * sh + (P.y - y[i]) * ch;
        let steer = Math.max(-0.6, Math.min(0.6, Math.atan2(2 * 2.7 * ly, lx * lx + ly * ly)));
        // the nearest car in its way: those of the cells round it, in its own frame
        let gap = 1e9, dv = 0;
        const ci = Math.floor(x[i] / CELL), cj = Math.floor(y[i] / CELL);
        for (let a = ci - 2; a <= ci + 2; a++) for (let b = cj - 2; b <= cj + 2; b++) {
          const c = cells.get(a * 100003 + b);
          if (!c) continue;
          for (let q = 0; q < c.length; q++) {
            const o = c[q];
            if (o === i) continue;
            const ox = (x[o] - x[i]) * ch + (y[o] - y[i]) * sh, oy = -(x[o] - x[i]) * sh + (y[o] - y[i]) * ch;
            if (ox > 0 && ox - 4.5 < gap && Math.abs(oy) < 1.9) { gap = ox - 4.5; dv = v[i] - v[o] * Math.cos(th[o] - th[i]); }
          }
        }
        // its four corners on the carriageway, else steer back to the line
        let out = 0;
        for (const [fx, fy] of [[2.2, 0.9], [2.2, -0.9], [-2.2, 0.9], [-2.2, -0.9]]) if (!inRoad(x[i] + fx * ch - fy * sh, y[i] + fx * sh + fy * ch)) out++;
        if (out) steer = Math.max(-0.6, Math.min(0.6, steer * 1.5));
        v[i] = Math.max(0, v[i] + idm(v[i], v0[i], gap, dv) * STEP);
        x[i] += v[i] * ch * STEP; y[i] += v[i] * sh * STEP; th[i] += ((v[i] * Math.tan(steer)) / 2.7) * STEP;
        sink += x[i] + y[i];
      }
    }
  }
  const ms = performance.now() - t0;
  return { us: (ms * 1000) / steps / N, ms: ms / steps, moving: [...v].filter((q) => q > 0.5).length, sink: Math.round(sink) % 7 };
}

function walkKernel(model, N, n, gap, rand, steps) {
  const { at: corner } = grid(n, gap), ring = rings(n, gap, corner, n - 1);
  const w = new Int32Array(N), s = new Float64Array(N), side = new Float64Array(N), x = new Float64Array(N), y = new Float64Array(N), v = new Float64Array(N);
  const L = gap - 12, walkable = mask(n, gap, 9);
  for (let i = 0; i < N; i++) { w[i] = Math.floor(rand() * ring.length); s[i] = rand() * L; side[i] = rand() * 1.6 - 0.8; v[i] = 1.1 + rand() * 0.5; const k = ring[w[i]]; x[i] = k.p[0][0] + ((k.p[1][0] - k.p[0][0]) * s[i]) / L; y[i] = k.p[0][1] + ((k.p[1][1] - k.p[0][1]) * s[i]) / L; }
  const cells = new Map();
  let sink = 0;
  const t0 = performance.now();
  for (let k = 0; k < steps; k++) {
    if (model === 'graph') {
      for (let i = 0; i < N; i++) {
        s[i] += v[i] * STEP;
        if (s[i] >= L) { s[i] -= L; w[i] = ring[w[i]].links[1][0][0]; }
        const q = ring[w[i]], hx = (q.p[1][0] - q.p[0][0]) / L, hy = (q.p[1][1] - q.p[0][1]) / L;
        x[i] = q.p[0][0] + hx * s[i] + hy * side[i]; y[i] = q.p[0][1] + hy * s[i] - hx * side[i]; sink += x[i] + y[i];
      }
    } else {
      cells.clear();
      for (let i = 0; i < N; i++) { const key = Math.floor(x[i] / 2) * 100003 + Math.floor(y[i] / 2); const c = cells.get(key); if (c) c.push(i); else cells.set(key, [i]); }
      for (let i = 0; i < N; i++) {
        const q = ring[w[i]];
        let gx = q.p[1][0] - x[i], gy = q.p[1][1] - y[i];
        const gd = Math.hypot(gx, gy) || 1;
        if (gd < 1) w[i] = q.links[1][0][0];
        gx /= gd; gy /= gd;
        const ci = Math.floor(x[i] / 2), cj = Math.floor(y[i] / 2);
        for (let a = ci - 1; a <= ci + 1; a++) for (let b = cj - 1; b <= cj + 1; b++) {
          const c = cells.get(a * 100003 + b);
          if (!c) continue;
          for (let u = 0; u < c.length; u++) { const o = c[u]; if (o === i) continue; const dx = x[i] - x[o], dy = y[i] - y[o], dd = Math.hypot(dx, dy); if (dd < 1.2 && dd > 1e-6) { gx += (dx / dd) * (1.2 - dd); gy += (dy / dd) * (1.2 - dd); } }
        }
        const nx = x[i] + gx * v[i] * STEP, ny = y[i] + gy * v[i] * STEP;
        if (walkable(nx, ny)) { x[i] = nx; y[i] = ny; }
        sink += x[i] + y[i];
      }
    }
  }
  const ms = performance.now() - t0;
  return { us: (ms * 1000) / steps / N, ms: ms / steps, sink: Math.round(sink) % 7 };
}

// µs a car (a walker) a step for each model with N of them, the median of `runs` runs of `t` s
export function kernels({ N = 300, n = 6, gap = 110, t = 20, runs = 5, seed = 1 } = {}) {
  const lanes = lanesOf(n, gap), inRoad = mask(n, gap, 5), steps = Math.round(t / STEP), out = { N, steps };
  for (const model of ['rail', 'strip', 'free']) {
    const r = [];
    for (let k = 0; k < runs; k++) r.push(kernel(model, N, lanes, rng(seed + k), inRoad, steps));
    out[model] = { us: median(r.map((q) => q.us)), ms: median(r.map((q) => q.ms)), moving: r[0].moving };
  }
  for (const model of ['graph', 'area']) {
    const r = [];
    for (let k = 0; k < runs; k++) r.push(walkKernel(model, N, n, gap, rng(seed + k), steps));
    out[model] = { us: median(r.map((q) => q.us)), ms: median(r.map((q) => q.ms)) };
  }
  return out;
}
