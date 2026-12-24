// SPDX-License-Identifier: AGPL-3.0-or-later
// Route geometry along the line: arc-length parameterised polyline in local metres
// (x = east, y = north). Three.js world uses (x, height, -y).
import { hyp } from './hypot.js';

// Resample a polyline every `step` metres of its arc length and smooth it with a Gaussian
// window (the window shrinks symmetrically at the ends, so end points stay put). OSM draws
// streets as straight segments; this turns them into continuous curves (the cars' and walkers'
// paths). Returns the points and their arc-length positions along the ORIGINAL polyline. `radius`
// may be a function of that arc length. A radius of 0 resamples only (a window under one step
// still averaged three points). The track is not smoothed: the build draws it as curves (#204, #477).
export function smoothPolyline(pts, step = 1, radius = 6) {
  const cum = [0];
  for (let i = 1; i < pts.length; i++) cum.push(cum[i - 1] + Math.hypot(pts[i][0] - pts[i - 1][0], pts[i][1] - pts[i - 1][1]));
  const L = cum[cum.length - 1];
  const n = Math.max(2, Math.round(L / step) + 1);
  const xs = new Float64Array(n), ys = new Float64Array(n), ss = new Float64Array(n);
  let j = 0;
  for (let i = 0; i < n; i++) {
    const s = (L * i) / (n - 1);
    while (j < pts.length - 2 && cum[j + 1] < s) j++;
    const seg = cum[j + 1] - cum[j] || 1e-9, t = Math.max(0, Math.min(1, (s - cum[j]) / seg));
    xs[i] = pts[j][0] + (pts[j + 1][0] - pts[j][0]) * t;
    ys[i] = pts[j][1] + (pts[j + 1][1] - pts[j][1]) * t;
    ss[i] = s;
  }
  const kOf = (rad) => (rad > 0 ? Math.max(1, Math.round(rad / (L / (n - 1) || 1))) : 0);
  const weights = new Map(), win = (k) => {
    if (!weights.has(k)) { const w = []; for (let d = 0; d <= k; d++) w.push(Math.exp(-0.5 * (d / (k / 2)) ** 2)); weights.set(k, w); }
    return weights.get(k);
  };
  const out = [];
  for (let i = 0; i < n; i++) {
    const k = kOf(typeof radius === 'function' ? radius(ss[i]) : radius);
    if (!k) { out.push([xs[i], ys[i]]); continue; }
    const w = win(k), r = Math.min(k, i, n - 1 - i);
    let sx = 0, sy = 0, sw = 0;
    for (let d = -r; d <= r; d++) { const ww = w[Math.abs(d)]; sx += xs[i + d] * ww; sy += ys[i + d] * ww; sw += ww; }
    out.push([sx / sw, sy / sw]);
  }
  return { pts: out, s: ss };
}

// The line data is built with its track drawn as curves (`trackCurve`, tools/track_curve.py, #204), the run past
// both termini (`pathExt`, tools/route.py, #477) and the route's radius and cant (`curvature`, `cant`, tools/cant.py,
// #478), its track styles with the rails' height over the bed (`styles`, `lift`, tools/track_styles.py, #479, #480),
// its top of rail (`heights`, tools/line_heights.py), its structures (`spans`, `realDecks`, `underpasses`,
// tools/line_structures.py, #480) and its paved track's cross level (`crossLevel`, tools/cross_level.py, #538): the page smooths no track, walks none and works out no curve, style or profile
// (#276 step 2). Data built before them does not load.
export function checkBuiltRoute(data) {
  const missing = ['trackCurve', 'pathExt', 'curvature', 'cant', 'styles', 'lift', 'heights', 'spans', 'realDecks', 'underpasses', 'crossLevel'].filter((k) => !data[k]);
  if (missing.length) throw new Error(`line ${data.line} data lacks ${missing.join(', ')}: built before #480, rebuild it (tools/rebuild.py)`);
}

// (distance's own nearest point, read and let go)
const NEAR = { d: 0, s: 0 };

export class Route {
  // `ext` = {before, after}: the track past the ends (the line data's `pathExt`), at negative s / past length
  constructor(pts, ext = null) {
    // the build's points as they are, s along them (stops, switches and signals are measured along the path).
    // (Resampled every metre, the chords cut each point of a curve by about a quarter of its turn: 1.0-1.9 cm on
    // lines 9, 22 and 23, over the 1 cm the build is held to, #477)
    const before = ext?.before || [], after = ext?.after || [];
    const all = [...before, ...pts, ...after];
    const s = new Float64Array(all.length);
    for (let i = 1; i < all.length; i++) s[i] = s[i - 1] + Math.hypot(all[i][0] - all[i - 1][0], all[i][1] - all[i - 1][1]);
    const s0 = s[before.length]; // arc length of the run-in = where the path starts
    let L = 0;
    for (let i = 1; i < pts.length; i++) L += Math.hypot(pts[i][0] - pts[i - 1][0], pts[i][1] - pts[i - 1][1]);
    this.pts = all.map((p) => [p[0], p[1]]);
    this.s = Array.from(s, (v) => v - s0);
    this.length = L; // the route itself ends here; the run-out continues past it
    this.coarse = this.pts.filter((_, i) => i % 8 === 0); // for the minimap
    this._buildSamples();
  }

  _index(s) {
    let lo = 0, hi = this.s.length - 1;
    if (s <= this.s[0]) return 0;
    if (s >= this.s[hi]) return hi - 1;
    while (hi - lo > 1) {
      const mid = (lo + hi) >> 1;
      if (this.s[mid] <= s) lo = mid; else hi = mid;
    }
    return lo;
  }

  // Position and unit heading at arc length s.
  at(s, out = {}) {
    const i = this._index(s);
    const a = this.pts[i], b = this.pts[i + 1];
    const seg = this.s[i + 1] - this.s[i] || 1e-9;
    const t = Math.max(0, Math.min(1, (s - this.s[i]) / seg));
    out.x = a[0] + (b[0] - a[0]) * t;
    out.y = a[1] + (b[1] - a[1]) * t;
    const dl = hyp(b[0] - a[0], b[1] - a[1]) || 1e-9;
    out.hx = (b[0] - a[0]) / dl;
    out.hy = (b[1] - a[1]) / dl;
    return out;
  }

  // Smoothed heading: chord between two points around s (avoids kinks at OSM nodes).
  heading(s, span = 6) {
    const a = this.at(s - span), b = this.at(s + span);
    const dx = b.x - a.x, dy = b.y - a.y, l = Math.hypot(dx, dy) || 1;
    return { hx: dx / l, hy: dy / l };
  }

  // Point at s shifted sideways; lateral > 0 is to the left of the direction of travel.
  offset(s, lateral) {
    const p = this.at(s);
    const h = this.heading(s, 3);
    return { x: p.x - h.hy * lateral, y: p.y + h.hx * lateral, hx: h.hx, hy: h.hy };
  }

  // Samples every 4 m with a spatial hash, used for distance-to-track queries.
  _buildSamples() {
    this.cell = 40;
    this.grid = new Map();
    this.samples = [];
    const p = {};
    for (let s = 0; s <= this.length; s += 4) {
      this.at(s, p);
      const q = [p.x, p.y, s, this.samples.length];
      this.samples.push(q);
      const k = this.key(p.x, p.y);
      if (!this.grid.has(k)) this.grid.set(k, []);
      this.grid.get(k).push(q);
    }
  }

  key(x, y) {
    return Math.floor(x / this.cell) * 100003 + Math.floor(y / this.cell);
  }

  // Nearest distance from (x, y) to the route (only accurate below ~40 m).
  distance(x, y) {
    const n = this.nearest(x, y, NEAR);
    return n ? n.d : Infinity;
  }

  // Nearest point of the route to (x, y) within ~40 m: { d, s } or null. The nearest 4 m sample,
  // refined onto the chords to its neighbours (the sample alone was up to 2 m off: two tracks 0.4 m
  // apart read 0.4-1.9 m, and the Letenská interlaced track fell apart into 3 m pieces). Into `out` when given (distance:
  // the walkers ask it twice a step each, #723), else a new object.
  nearest(x, y, out = null) {
    const cx = Math.floor(x / this.cell), cy = Math.floor(y / this.cell);
    let best = null, bd = Infinity;
    for (let dx = -1; dx <= 1; dx++) for (let dy = -1; dy <= 1; dy++) {
      const arr = this.grid.get((cx + dx) * 100003 + (cy + dy));
      if (!arr) continue;
      for (const q of arr) {
        const d = (q[0] - x) ** 2 + (q[1] - y) ** 2;
        if (d < bd) { bd = d; best = q; }
      }
    }
    if (!best) return null;
    let od = Math.sqrt(bd), os = best[2];
    for (let o = -1; o <= 1; o += 2) {
      const r = this.samples[best[3] + o];
      if (!r) continue;
      const ex = r[0] - best[0], ey = r[1] - best[1], l2 = ex * ex + ey * ey;
      if (l2 < 1e-9) continue;
      const t = Math.max(0, Math.min(1, ((x - best[0]) * ex + (y - best[1]) * ey) / l2));
      const d = hyp(best[0] + ex * t - x, best[1] + ey * t - y);
      if (d < od) { od = d; os = best[2] + (r[2] - best[2]) * t; }
    }
    if (!out) return { d: od, s: os };
    out.d = od; out.s = os;
    return out;
  }

  // Every part of the route within `reach` m (under 36) of (x, y), the nearest point of each: [{ d, s }], nearest first. A
  // part is a run of 4 m samples next to each other along the route: a street the route takes out and back is two, and
  // nearest() gives only the nearer (#1292: a car on the rails of line 9's return pass, s 27303, swung its rear into our
  // tram passing 3 m beside it on the outbound pass, s 1173). Each refined onto its chords as nearest() does, so the
  // nearest part's point is nearest()'s.
  passes(x, y, reach) {
    const cx = Math.floor(x / this.cell), cy = Math.floor(y / this.cell), lim = (reach + 4) ** 2, hits = [], out = [];
    for (let dx = -1; dx <= 1; dx++) for (let dy = -1; dy <= 1; dy++) {
      for (const q of this.grid.get((cx + dx) * 100003 + (cy + dy)) || []) {
        const d = (q[0] - x) ** 2 + (q[1] - y) ** 2;
        if (d < lim) hits.push(q[3], d);
      }
    }
    if (!hits.length) return out;
    const order = [];
    for (let i = 0; i < hits.length; i += 2) order.push(i);
    order.sort((a, b) => hits[a] - hits[b]);
    let bi = -1, bd = Infinity, prev = -Infinity;
    const part = () => {
      const best = this.samples[bi];
      let od = Math.sqrt(bd), os = best[2];
      for (let o = -1; o <= 1; o += 2) {
        const r = this.samples[bi + o];
        if (!r) continue;
        const ex = r[0] - best[0], ey = r[1] - best[1], l2 = ex * ex + ey * ey;
        if (l2 < 1e-9) continue;
        const t = Math.max(0, Math.min(1, ((x - best[0]) * ex + (y - best[1]) * ey) / l2));
        const d = Math.hypot(best[0] + ex * t - x, best[1] + ey * t - y);
        if (d < od) { od = d; os = best[2] + (r[2] - best[2]) * t; }
      }
      if (od < reach) out.push({ d: od, s: os });
    };
    for (const i of order) {
      if (hits[i] - prev > 2 && bi >= 0) { part(); bi = -1; bd = Infinity; }
      if (hits[i + 1] < bd) { bd = hits[i + 1]; bi = hits[i]; }
      prev = hits[i];
    }
    part();
    return out.sort((a, b) => a.d - b.d);
  }

  // A combined run may visit this street in both directions. Select a traversal, not just
  // the closest piece of track (9 -> 10 otherwise picked its own track as "oncoming").
  nearestOnHeading(x, y, hx, hy, minAlign = 0.5) {
    const near = this.nearest(x, y);
    if (near) {
      const h = this.heading(near.s, 3);
      if (h.hx * hx + h.hy * hy > minAlign) return near;
    }
    const cx = Math.floor(x / this.cell), cy = Math.floor(y / this.cell);
    let out = null;
    for (let dx = -1; dx <= 1; dx++) for (let dy = -1; dy <= 1; dy++) {
      for (const q of this.grid.get((cx + dx) * 100003 + cy + dy) || []) {
        const r = this.samples[q[3] + 1];
        if (!r) continue;
        const ex = r[0] - q[0], ey = r[1] - q[1], l2 = ex * ex + ey * ey;
        if (l2 < 1e-9 || (ex * hx + ey * hy) / Math.sqrt(l2) <= minAlign) continue;
        const t = Math.max(0, Math.min(1, ((x - q[0]) * ex + (y - q[1]) * ey) / l2));
        const d = Math.hypot(q[0] + ex * t - x, q[1] + ey * t - y);
        if (!out || d < out.d) out = { d, s: q[2] + (r[2] - q[2]) * t };
      }
    }
    return out;
  }

  // The radius and the cant the build worked out for this route (tools/cant.py, #478): `curv` the line data's
  // `curvature` (K / r every metre, 0 where straight) for this path, `cant` the line data's `cant` (our route only);
  // `cross` this path's cross level in paved track where the road tilts across it (tools/cross_level.py, #538:
  // `crossLevel.path` or `.pathBack`, in `unit`): it adds to the lean and the rails' tilt, not to the curves' speed.
  useBuilt(curv, unit, cant = null, cross = null) {
    this.curv = curv;
    this.curvUnit = unit;
    this.radii = null;
    if (cant) this.cant = { step: cant.step, c: Float32Array.from(cant.c, (v) => v * cant.unit) };
    if (cross?.c) this.cross = { step: cross.step, c: Float32Array.from(cross.c, (v) => v * cross.unit) };
  }

  // Curve radius (m) at s: the heading change over 16 m around the nearest metre, as the build read it
  _radius(s) {
    const k = this.curv[Math.max(0, Math.min(this.curv.length - 1, Math.round(s)))];
    return k ? 1 / (k * this.curvUnit) : 1e6;
  }

  // The same at the nearest 5 m, for what is read many times a frame.
  radiusAt(s) {
    if (!this.radii) {
      const n = Math.ceil(this.length / 5) + 1;
      this.radii = new Float32Array(n);
      for (let i = 0; i < n; i++) this.radii[i] = this._radius(i * 5);
    }
    return this.radii[Math.max(0, Math.min(this.radii.length - 1, Math.round(s / 5)))];
  }

  // Posted speed and dedicated track at s from `speedInfo` (data.speed, tools/osm_speeds.py: the
  // OSM maxspeed of the tram way, as OpenRailwayMap shows it, and "no vehicle road along it"). The limits themselves are
  // the build's (data/city.limits.json, src/edgeLimits.js, #1056).
  _speedInfo(s) {
    const I = this.speedInfo;
    if (!I) return { osm: 0, dedicated: false };
    const k = Math.max(0, Math.min(I.osm.length - 1, Math.round(s / I.step)));
    return { osm: I.osm[k], dedicated: !!I.dedicated[k] };
  }

  // Cant (superelevation) along the route, every 2 m, signed (+ = the left rail lower, the tram leans left): the build's
  // (tools/cant.py, `useBuilt`). Only on dedicated track, level at stops and near the route's ends, ramps of at most
  // 100 mm per 30 m.
  _cantSigned(s) {
    const C = this.cant;
    if (!C) return 0;
    const f = Math.max(0, Math.min(C.c.length - 1.001, s / C.step)), i = Math.floor(f), u = f - i;
    return C.c[i] * (1 - u) + C.c[i + 1] * u;
  }

  // cant (m) at s
  cantAt(s) { return Math.abs(this._cantSigned(s)); }

  // cross level (m, signed as the cant) at s: the road's tilt across paved track (useBuilt)
  crossAt(s) {
    const C = this.cross;
    if (!C) return 0;
    const f = Math.max(0, Math.min(C.c.length - 1.001, s / C.step)), i = Math.floor(f), u = f - i;
    return C.c[i] * (1 - u) + C.c[i + 1] * u;
  }

  // signed lean of a tram at s (rad, + = towards the left): the curve's cant and the road's cross level (at most the
  // cant's 100 mm together, tools/cant.py CANT_MAX)
  rollAt(s) { return Math.atan2(Math.max(-0.1, Math.min(0.1, this._cantSigned(s) + this.crossAt(s))), 1.5); }
}
