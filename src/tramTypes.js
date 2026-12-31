// SPDX-License-Identifier: AGPL-3.0-or-later
// The timetable's modern trams as geometry built from src/tramShapes.js (#1520): one whole tram a geometry, its sections,
// bogies and collector told apart by the vertex (its `bone`) and posed by the instance (src/cityTramTypes.js), so every tram
// of a type is one draw. Colours ride on the vertices; what lights up or moves is told by a vertex's `code`:
//   aCol   [r, g, b (sRGB), CODE]
//   aBone  [bone, second bone, its weight / 255, 0]: a bellows' ring between two sections has a share of each
//   aOpen  int16 [x, y, z in mm, matrix band or -1]: how far the vertex goes as the doors open; on a bellows (99 the
//          fourth) the shift of the second bone's frame along z. On a sign: UV in thousandths, 0, band.
// The bones in order: the sections front to rear, the bogies front to rear, the collector's lower arm, upper arm and head.
// A section's frame: its origin on the rail plane in the middle of its from..to, +z ahead, +x left (src/consist.js
// poseSection). Two levels: near (windows, doors, lamps, bogies, the number), far (a box train in the livery's areas with
// its lamps). Written as a generator, a section a step, so that a page can build it between frames.
import { SHAPES, COLOURS } from './tramShapes.js';
import { gearOf } from './articulated.js';

export const CODE = { paint: 0, glass: 1, cab: 2, saloon: 3, head: 4, pos: 5, tail: 6, brake: 7, left: 8, right: 9, digit: 10 };
const ON = { head: ['lamp', CODE.head], pos: ['lamp', CODE.pos], tail: ['red', CODE.tail], brake: ['red', CODE.brake], tail0: ['red', CODE.paint], off: ['lamp', CODE.paint] };
const GLASS = { glass: CODE.glass, cab: CODE.cab, saloon: CODE.saloon };
const RGB = Object.fromEntries(Object.entries(COLOURS).map(([k, h]) => [k, [1, 3, 5].map((i) => parseInt(h.slice(i, i + 2), 16))]));
const mix = (a, b, t) => a.map((x, i) => Math.round(x + (b[i] - x) * t));

// --- the mesh: vertices as numbers in plain arrays, equal ones shared
class Mesh {
  constructor() { this.P = []; this.N = []; this.C = []; this.B = []; this.O = []; this.I = []; this.seen = new Map(); }

  vertex(p, n, c, code, b, o) {
    const k = `${Math.round(p[0] * 2e3)},${Math.round(p[1] * 2e3)},${Math.round(p[2] * 2e3)},${Math.round(n[0] * 40)},${Math.round(n[1] * 40)},${Math.round(n[2] * 40)},${c[0]},${c[1]},${c[2]},${code},${b},${o}`;
    let i = this.seen.get(k);
    if (i === undefined) {
      this.seen.set(k, (i = this.P.length / 3));
      this.P.push(p[0], p[1], p[2]);
      this.N.push(n[0], n[1], n[2]);
      this.C.push(c[0], c[1], c[2], code);
      this.B.push(b[0], b[1] ?? b[0], b[2] ?? 0, 0);
      this.O.push(Math.round((o[0] || 0) * 1000), Math.round((o[1] || 0) * 1000), Math.round((o[2] || 0) * 1000), o[3] ?? -1);
    }
    return i;
  }

  // a convex face, its corners in order either way round, seen from the side `out` points to. `opt`: { n: a normal or one
  // a corner, glass: the sky's reflection growing with the height, code, open: one shift or one a corner, seg, bones: one a corner }
  face(b, pts, out, colour, opt = {}) {
    const a = pts[0], u = [0, 1, 2].map((i) => pts[1][i] - a[i]), v = [0, 1, 2].map((i) => pts[2][i] - a[i]);
    let w = pts.length > 3 ? [0, 1, 2].map((i) => pts[3][i] - a[i]) : v;
    const cr = (p, q) => [p[1] * q[2] - p[2] * q[1], p[2] * q[0] - p[0] * q[2], p[0] * q[1] - p[1] * q[0]];
    const f1 = cr(u, v), f2 = pts.length > 3 ? cr(v, w) : f1;
    let n = [f1[0] + f2[0], f1[1] + f2[1], f1[2] + f2[2]];
    const l = Math.hypot(...n);
    if (l < 1e-7) return;
    n = n.map((x) => x / l);
    const flip = n[0] * out[0] + n[1] * out[1] + n[2] * out[2] < 0;
    if (flip) n = n.map((x) => -x);
    const id = pts.map((p, i) => this.vertex(p, Array.isArray(opt.n?.[0]) ? opt.n[i] : opt.n || n, opt.glass ? mix(colour, RGB.sky, opt.glass * Math.max(0, Math.min(1, (p[1] - 1.1) / 1.7))) : colour, opt.code || 0,
      opt.bones ? opt.bones[i] : [b], Array.isArray(opt.open?.[0]) ? opt.open[i] : opt.open || [0, 0, 0, opt.seg ?? -1]));
    if (flip) id.reverse();
    for (let i = 2; i < id.length; i++) {
      const T = [id[0], id[i - 1], id[i]];
      if (T[0] !== T[1] && T[1] !== T[2] && T[2] !== T[0]) this.I.push(...T);
    }
  }

  // a box from-to in the bone's frame; `skip`: the sides left out ('x-', 'y+', ...)
  box(b, x, y, z, colour, { skip = '', open, code } = {}) {
    const p = (i, j, k) => [x[i], y[j], z[k]], o = { open, code };
    if (!skip.includes('x-')) this.face(b, [p(0, 0, 0), p(0, 0, 1), p(0, 1, 1), p(0, 1, 0)], [-1, 0, 0], colour, o);
    if (!skip.includes('x+')) this.face(b, [p(1, 0, 0), p(1, 0, 1), p(1, 1, 1), p(1, 1, 0)], [1, 0, 0], colour, o);
    if (!skip.includes('y-')) this.face(b, [p(0, 0, 0), p(1, 0, 0), p(1, 0, 1), p(0, 0, 1)], [0, -1, 0], colour, o);
    if (!skip.includes('y+')) this.face(b, [p(0, 1, 0), p(1, 1, 0), p(1, 1, 1), p(0, 1, 1)], [0, 1, 0], colour, o);
    if (!skip.includes('z-')) this.face(b, [p(0, 0, 0), p(1, 0, 0), p(1, 1, 0), p(0, 1, 0)], [0, 0, -1], colour, o);
    if (!skip.includes('z+')) this.face(b, [p(0, 0, 1), p(1, 0, 1), p(1, 1, 1), p(0, 1, 1)], [0, 0, 1], colour, o);
  }

  done() {
    const n = this.P.length / 3;
    return { position: new Float32Array(this.P), normal: Int8Array.from(this.N, (x) => Math.round(x * 127)), aCol: new Uint8Array(this.C), aBone: new Uint8Array(this.B),
      aOpen: new Int16Array(this.O), index: n < 65536 ? new Uint16Array(this.I) : new Uint32Array(this.I), vertices: n, triangles: this.I.length / 3 };
  }
}

const uniq = (L) => [...new Set(L.map((x) => Math.round(x * 1e4) / 1e4))].sort((a, b) => a - b);
const lerpAt = (P, y) => {
  if (y <= P[0][0]) return P[0][1];
  for (let i = 1; i < P.length; i++) if (y <= P[i][0]) { const [a, u] = P[i - 1], [b, v] = P[i]; return u + (v - u) * (y - a) / (b - a || 1); }
  return P[P.length - 1][1];
};
const within = (x, [a, b]) => x > a - 1e-6 && x < b + 1e-6;

// a type's half width at height y (upright sides, the roof's shoulder over the eaves)
export const halfWidth = (T, y) => T.body.width / 2 - (y <= T.body.roof[0][0] ? 0 : lerpAt(T.body.roof, y));
// the way an end's face lies back from the type's length at height y (its nose)
export const noseAt = (T, end, y) => lerpAt(T.ends[end].nose, y);

// how a bone's index is counted for a type
export function bonesOf(T) {
  const S = T.gear.sections.length, B = gearOf(T.gear).bogies.length;
  return { sections: S, bogies: B, lower: S + B, upper: S + B + 1, head: S + B + 2, count: S + B + 3 };
}

// the paint at (d, y) on a side: [colour key, code]
function paintAt(T, d, y, side, far) {
  let c = null;
  for (const [a, b, k] of T.bands) if (y >= a && y <= b) c = k;
  for (const b of T.blocks) if ((!b.side || b.side === side) && within(d, b.d) && within(y, b.y)) c = b.c;
  if (far) return [c, 0];
  for (const w of T.windows) if ((!w.side || w.side === side) && within(d, w.d) && within(y, w.y)) return [w.c || 'glass', GLASS[w.c || 'glass']];
  return [c, 0];
}

// one section's two sides and roof between its ends (or its whole shell), the doors, the wells
function shell(M, T, k, far) {
  const S = T.gear.sections[k], mid = (S.from + S.to) / 2, [d0, d1] = T.shells[k], first = k === 0, last = k === T.shells.length - 1;
  const a = first ? T.ends.f.from : d0, b = last ? T.length - T.ends.r.from : d1, eave = T.body.roof[0][0], bottom = T.body.bottom;
  const z = (d) => mid - d;
  const roofY = far ? [T.body.roof[0][0], T.body.roof[2][0], T.body.height] : T.body.roof.map((r) => r[0]);
  // (the shoulder's normals, rounded along the profile)
  const slopeN = (i) => { const s = (p, q) => { const dx = halfWidth(T, roofY[q]) - halfWidth(T, roofY[p]), dy = roofY[q] - roofY[p], l = Math.hypot(dx, dy); return [dy / l, -dx / l]; };
    const p = i > 0 ? s(i - 1, i) : [1, 0], q = i < roofY.length - 1 ? s(i, i + 1) : p, n = [p[0] + q[0], p[1] + q[1]], l = Math.hypot(...n); return [n[0] / l, n[1] / l]; };
  for (const [side, sg] of [['R', -1], ['L', 1]]) {
    const doors = far ? [] : T.doors.filter((q) => q.side === side && q.d[0] >= a && q.d[1] <= b), wells = far ? [] : T.wells;
    const slopes = far ? [] : (T.slopes || []);
    const rects = far ? [] : T.windows.filter((w) => !w.side || w.side === side), blocks = T.blocks.filter((q) => !q.side || q.side === side);
    const D = uniq([a, b, ...[...blocks, ...rects, ...doors, ...slopes].flatMap((r) => r.d), ...wells.flatMap((w) => [w[0], w[1]])].filter((d) => d >= a - 1e-6 && d <= b + 1e-6));
    const win = far ? T.windows.filter((w) => (!w.side || w.side === side) && within((w.d[0] + w.d[1]) / 2, [a, b])) : [];
    const farBand = win.length ? { d: [Math.min(...win.map((w) => w.d[0])), Math.max(...win.map((w) => w.d[1]))], y: [Math.min(...win.map((w) => w.y[0])), Math.max(...win.map((w) => w.y[1]))] } : null;
    if (farBand) D.push(...farBand.d);
    const DD = uniq(D);
    const Y = uniq([bottom, eave, ...T.bands.flatMap((q) => [q[0], q[1]]), ...blocks.flatMap((r) => r.y), ...rects.flatMap((r) => r.y), ...doors.flatMap((r) => r.y), ...slopes.flatMap((r) => r.y), ...wells.map((w) => w[2]), ...(farBand ? farBand.y : [])]
      .filter((y) => y >= bottom - 1e-6 && y <= eave + 1e-6));
    const key = (d, y) => {
      if (doors.some((q) => within(d, q.d) && within(y, q.y)) || slopes.some((q) => within(d, q.d) && within(y, q.y)) || wells.some((w) => within(d, [w[0], w[1]]) && y < w[2])) return null;
      if (farBand && within(d, farBand.d) && within(y, farBand.y)) return 'glass|1';
      return paintAt(T, d, y, side, far).join('|');
    };
    const x = sg * T.body.width / 2, nx = DD.length - 1, ny = Y.length - 1, grid = [];
    for (let i = 0; i < nx; i++) for (let j = 0; j < ny; j++) grid[i * ny + j] = key((DD[i] + DD[i + 1]) / 2, (Y[j] + Y[j + 1]) / 2);
    // (equal cells merged into the largest rectangle from each, along the side first)
    for (let j = 0; j < ny; j++) for (let i = 0; i < nx; i++) {
      const g = grid[i * ny + j];
      if (!g) continue;
      let i1 = i + 1, j1 = j + 1;
      while (i1 < nx && grid[i1 * ny + j] === g) i1++;
      grow: while (j1 < ny) { for (let q = i; q < i1; q++) if (grid[q * ny + j1] !== g) break grow; j1++; }
      for (let q = i; q < i1; q++) for (let r = j; r < j1; r++) grid[q * ny + r] = null;
      const [c, code] = g.split('|'), pts = [[x, Y[j], z(DD[i])], [x, Y[j], z(DD[i1])], [x, Y[j1], z(DD[i1])], [x, Y[j1], z(DD[i])]];
      M.face(k, pts, [sg, 0, 0], RGB[c], { n: [sg, 0, 0], code: +code, glass: +code ? 0.7 : 0 });
    }
    // the roof's shoulder, in its livery's areas
    for (let j = 1; j < roofY.length; j++) {
      const w0 = halfWidth(T, roofY[j - 1]), w1 = halfWidth(T, roofY[j]), n0 = slopeN(j - 1), n1 = slopeN(j), ym = (roofY[j - 1] + roofY[j]) / 2;
      for (let i = 0; i < nx;) {
        const c = paintAt(T, (DD[i] + DD[i + 1]) / 2, ym, side, true)[0];
        let i1 = i + 1;
        while (i1 < nx && paintAt(T, (DD[i1] + DD[i1 + 1]) / 2, ym, side, true)[0] === c) i1++;
        const A = [sg * n0[0], n0[1], 0], B = [sg * n1[0], n1[1], 0];
        M.face(k, [[sg * w0, roofY[j - 1], z(DD[i])], [sg * w0, roofY[j - 1], z(DD[i1])], [sg * w1, roofY[j], z(DD[i1])], [sg * w1, roofY[j], z(DD[i])]], [sg, 0.5, 0], RGB[c], { n: [A, A, B, B] });
        i = i1;
      }
    }
    for (const q of slopes.filter((s) => within(s.d[0], [a, b]))) {
      const [p0, p1] = q.d, [y0, y1] = q.y, [l0, l1] = q.low, w = q.line;
      const strip = (u0, u1, v0, v1, c) => M.face(k, [[x, u0, z(p0)], [x, u1, z(p1)], [x, v1, z(p1)], [x, v0, z(p0)]], [sg, 0, 0], RGB[c], { n: [sg, 0, 0] });
      strip(y0, y0, l0, l1, q.under); strip(l0, l1, l0 + w, l1 + w, q.c); strip(l0 + w, l1 + w, y1, y1, q.over);
    }
    for (const q of doors) door(M, T, k, q, sg, x, z);
    // the wells' dark insides, over the bogies
    for (const w of wells) {
      const u = Math.max(w[0], a), v = Math.min(w[1], b);
      if (v - u < 0.05) continue;
      const xi = sg * (T.body.width / 2 - 0.5);
      M.face(k, [[xi, bottom, z(u)], [xi, bottom, z(v)], [xi, w[2], z(v)], [xi, w[2], z(u)]], [sg, 0, 0], RGB.gap);
      M.face(k, [[xi, w[2], z(u)], [xi, w[2], z(v)], [x, w[2], z(v)], [x, w[2], z(u)]], [0, -1, 0], RGB.gap);
    }
    // a dark wall just inside, so that no sky shows through the seams of the merged cells; not across a doorway
    if (!far) {
      let u = a;
      const xi = sg * (T.body.width / 2 - 0.03), y0 = wells.length ? Math.max(...wells.map((w) => w[2])) : bottom;
      for (const e of [...doors.filter((q) => q.kind !== 'shut').map((q) => q.d).sort((p, q) => p[0] - q[0]), [b, b]]) {
        if (e[0] - u > 0.02) M.face(k, [[xi, y0, z(u)], [xi, y0, z(e[0])], [xi, eave, z(e[0])], [xi, eave, z(u)]], [sg, 0, 0], RGB.gap);
        u = e[1];
      }
    }
  }
  // the roof's top, the floor, and the walls at the bellows
  const w = halfWidth(T, T.body.height), h = T.body.height, hw = T.body.width / 2;
  const tops = uniq([a, b, ...T.blocks.filter((q) => q.y[1] >= h - 1e-6).flatMap((q) => q.d)].filter((d) => within(d, [a, b])));
  for (let i = 1; i < tops.length; i++) M.face(k, [[-w, h, z(tops[i - 1])], [w, h, z(tops[i - 1])], [w, h, z(tops[i])], [-w, h, z(tops[i])]], [0, 1, 0], RGB[paintAt(T, (tops[i - 1] + tops[i]) / 2, h, 'R', true)[0]]);
  M.face(k, [[-hw, bottom, z(a)], [hw, bottom, z(a)], [hw, bottom, z(b)], [-hw, bottom, z(b)]], [0, -1, 0], RGB.under);
  for (const [d, o, at] of [[d0, 1, !first], [d1, -1, !last]]) if (at) {
    const s = roofY.map((y) => [halfWidth(T, y), y]), P = [[hw, bottom], ...s, ...s.slice().reverse().map(([q, y]) => [-q, y]), [-hw, bottom]];
    M.face(k, P.map(([q, y]) => [q, y, z(d)]), [0, 0, o], RGB.gap);
  }
  for (const q of far ? [] : T.boxes) if (within((q.d[0] + q.d[1]) / 2, [k ? S.from : 0, k < T.shells.length - 1 ? S.to : T.length])) M.box(k, q.x, q.y, [z(q.d[1]), z(q.d[0])], RGB[q.c]);
}

// a doorway: the lit saloon behind it and its leaves, which move by the instance's opening (0..1)
function door(M, T, k, q, sg, x, z) {
  const [a, b] = q.d, [y0, y1] = q.y, m = (a + b) / 2, out = [sg, 0, 0], c = RGB[q.c];
  const leaf = (u, v, open, edge) => {
    const at = (d) => (Array.isArray(open?.[0]) ? open[d === u ? 0 : 1] : open || [0, 0, 0]);
    const rect = (p0, p1, h0, h1, colour, opt = {}) => {
      // (a leaf's inner corners go with its outer ones, in proportion)
      const mv = (p) => { const t = (p - u) / (v - u), A = at(u), B = at(v); return [A[0] + (B[0] - A[0]) * t, 0, A[2] + (B[2] - A[2]) * t]; };
      M.face(k, [[x - sg * 0.02, h0, z(p0)], [x - sg * 0.02, h0, z(p1)], [x - sg * 0.02, h1, z(p1)], [x - sg * 0.02, h1, z(p0)]], out, colour, { ...opt, n: out, open: [mv(p0), mv(p1), mv(p1), mv(p0)] });
    };
    const fr = Math.min(0.09, (v - u) * 0.18), g0 = q.low ? q.lowY + 0.05 : y0 + 0.38, g1 = y1 - 0.12;
    // the closing edge's strip (the 15T's red one), on the side the leaves meet
    const s0 = q.edge && edge === 'u' ? u + 0.13 : u, s1 = q.edge && edge === 'v' ? v - 0.13 : v;
    if (q.edge && edge) rect(edge === 'u' ? u : s1, edge === 'u' ? s0 : v, y0, y1, RGB[q.edge]);
    rect(s0, s1, y0, g0, RGB[q.low || q.c]);
    rect(s0, s1, g1, y1, c);
    rect(s0, s0 + fr, g0, g1, c); rect(s1 - fr, s1, g0, g1, c);
    rect(s0 + fr, s1 - fr, g0, g1, RGB.glass, { code: CODE.glass, glass: 0.7 });
  };
  if (q.kind === 'shut') { // (never opened here: the left side's, or the driver's)
    const n = q.leaves || 4, w = (b - a) / n;
    for (let i = 0; i < n; i++) leaf(a + i * w, a + (i + 1) * w);
    return;
  }
  const xi = x - sg * 0.95, s = { code: CODE.saloon }, C = RGB.saloon;
  M.face(k, [[xi, y0, z(a)], [xi, y0, z(b)], [xi, y1, z(b)], [xi, y1, z(a)]], out, C, s);
  M.face(k, [[xi, y0, z(a)], [xi, y0, z(b)], [x, y0, z(b)], [x, y0, z(a)]], [0, 1, 0], RGB.step, s);
  M.face(k, [[xi, y1, z(a)], [xi, y1, z(b)], [x, y1, z(b)], [x, y1, z(a)]], [0, -1, 0], C, s);
  for (const [d, o] of [[a, -1], [b, 1]]) M.face(k, [[xi, y0, z(d)], [x, y0, z(d)], [x, y1, z(d)], [xi, y1, z(d)]], [0, 0, o], C, s);
  if (q.kind === 'slide') {
    const way = sg * 0.09;
    if (q.leaves === 1) leaf(a, b, [way, 0, z(b) - z(a) + 0.06]);
    else { leaf(a, m, [way, 0, (b - a) / 2 - 0.13], 'v'); leaf(m, b, [way, 0, -(b - a) / 2 + 0.13], 'u'); }
    return;
  }
  // (folding: each half's two leaves fold in at their hinge, the outer edge staying)
  for (const [e, h, i] of [[a, (a + m) / 2, m], [b, (b + m) / 2, m]]) {
    const o = Math.sign(e - m), E = [0, 0, 0], H = [-sg * 0.30, 0, -(e - o * 0.05 - h)], I = [0, 0, -(e - o * 0.10 - i)];
    if (e < h) { leaf(e, h, [E, H]); leaf(h, i, [H, I]); } else { leaf(h, e, [H, E]); leaf(i, h, [I, H]); }
  }
}

// an end of the vehicle: the nose lofted over its plan, its paint, lamps and the line's number
function end(M, T, which, far) {
  const E = T.ends[which], k = which === 'f' ? 0 : T.shells.length - 1, S = T.gear.sections[k], mid = (S.from + S.to) / 2, fw = which === 'f' ? 1 : -1;
  const zOf = (r) => (fw > 0 ? mid - r : mid - (T.length - r)); // (r: m behind this end's foremost point)
  const plan = far ? E.farPlan.map((i) => [...E.plan[i], i]) : E.plan.map((p, i) => [...p, i]);
  const Y = far ? E.far.map((i) => E.nose[i][0]) : uniq([...E.nose.map((n) => n[0]), ...E.paint.flatMap((p) => p.y)]);
  const at = (y, [a, b]) => { const n = noseAt(T, which, y); return [halfWidth(T, y) * a, y, zOf(E.from - (E.from - n) * b)]; };
  const G = Y.map((y) => plan.map((p) => at(y, p)));
  // (a corner's normal: the mean of its faces' own)
  const fn = (i, j) => { const u = [0, 1, 2].map((q) => G[i + 1][j + 1][q] - G[i][j][q]), v = [0, 1, 2].map((q) => G[i + 1][j][q] - G[i][j + 1][q]);
    let n = [u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0]];
    const l = Math.hypot(...n) || 1; n = n.map((x) => x / l);
    return n[2] * fw + n[0] < 0 ? n.map((x) => -x) : n; };
  const F = Y.slice(1).map((_, i) => plan.slice(1).map((_, j) => fn(i, j)));
  const N = Y.map((_, i) => plan.map((_, j) => {
    const L = [[i - 1, j - 1], [i - 1, j], [i, j - 1], [i, j]].map(([p, q]) => F[p]?.[q]).filter(Boolean);
    const s = [0, 1, 2].map((q) => L.reduce((t, n) => t + n[q], 0));
    if (j === plan.length - 1) s[0] = 0;
    const l = Math.hypot(...s) || 1; return s.map((x) => x / l);
  }));
  for (const [side, sg] of [['R', -1], ['L', 1]]) for (let i = 0; i < Y.length - 1; i++) for (let j = 0; j < plan.length - 1; j++) {
    const ym = (Y[i] + Y[i + 1]) / 2, k0 = plan[j][2], k1 = plan[j + 1][2], km = (k0 + k1) / 2;
    const d = fw > 0 ? E.from - 0.01 : T.length - E.from + 0.01;
    let [c, code] = [paintAt(T, d, ym, side, true)[0], 0];
    for (const p of E.paint) if ((!p.side || p.side === side) && km > p.k[0] && km < p.k[1] && ym > p.y[0] && ym < p.y[1]) { c = p.c; code = GLASS[p.c] || 0; }
    const pts = [[i, j], [i, j + 1], [i + 1, j + 1], [i + 1, j]], X = (q) => [sg * q[0], q[1], q[2]];
    M.face(k, pts.map(([p, q]) => X(G[p][q])), X(F[i][j]), RGB[c], { n: pts.map(([p, q]) => X(N[p][q])), code, glass: code ? 0.45 : 0 });
  }
  // the roof over it and its floor
  for (const [i, o, c] of [[Y.length - 1, 1, null], [0, -1, 'under']]) for (let j = 0; j < plan.length - 1; j++) {
    const [p, q] = [G[i][j], G[i][j + 1]];
    M.face(k, [[p[0], p[1], p[2]], [-p[0], p[1], p[2]], [-q[0], q[1], q[2]], [q[0], q[1], q[2]]], [0, o, 0], RGB[c || paintAt(T, fw > 0 ? E.from - 0.01 : T.length - E.from + 0.01, T.body.height, 'R', true)[0]]);
  }
  // a point x to the left, height y on the face, off it by `off`, with its normal in plan
  const onFace = (x, y, off) => {
    const w = halfWidth(T, y), A = Math.abs(x) / w, P = E.plan, sg = Math.sign(x) || 1;
    for (let j = P.length - 1; j > 0; j--) if (A <= P[j - 1][0] + 1e-9 || j === 1) {
      const t = Math.min(1, (A - P[j][0]) / (P[j - 1][0] - P[j][0] || 1)), p = at(y, P[j]), q = at(y, P[j - 1]), tx = q[0] - p[0], tz = q[2] - p[2], l = Math.hypot(tx, tz) || 1;
      const n = [sg * Math.abs(tz) / l, 0, fw * Math.abs(tx) / l];
      return { p: [sg * (p[0] + tx * t) + n[0] * off, y, p[2] + tz * t + n[2] * off], n };
    }
    return null;
  };
  const plate = (x, y, w, h, off, colour, opt) => {
    const c = onFace(x, y, off), up = 0.02, a = onFace(x, y - up, off), b = onFace(x, y + up, off), lean = (b.p[2] - a.p[2]) / (2 * up);
    const t = [c.n[2] * fw, 0, -c.n[0] * fw], q = ([u, v]) => [c.p[0] + t[0] * u, y + v, c.p[2] + t[2] * u + lean * v];
    const P = opt.r ? Array.from({ length: far ? 4 : 8 }, (_, i) => { const s = ((i + 0.5) / (far ? 4 : 8)) * 2 * Math.PI; return [opt.r * Math.cos(s), opt.r * Math.sin(s)]; }) : [[-w / 2, -h / 2], [w / 2, -h / 2], [w / 2, h / 2], [-w / 2, h / 2]];
    M.face(k, P.map(q), [c.n[0], 0, c.n[2]], colour, opt);
    return (u, v) => {
      const p = q([u * fw, v]);
      p[2] += fw * 0.004;
      return p;
    };
  };
  for (const L of E.lamps) for (const sg of [1, -1]) {
    if (far && !['head', 'tail', 'brake', 'ind'].includes(L.on)) continue;
    const [c, code] = L.on === 'ind' ? ['amber', sg > 0 ? CODE.left : CODE.right] : ON[L.on], grow = far ? 1.5 : 1;
    plate(sg * L.x, L.y, (L.w || 0) * grow, (L.h || 0) * grow, 0.012, RGB[c], { r: L.r && L.r * grow, code });
  }
  if (!far) {
    const B = E.board, at = plate(B.x, B.y, B.w, B.h, 0.014, RGB.board, {});
    panel(M, k, [0, 0, fw], fw > 0 || T.id === 'KT8' ? 0 : 2, B.w, B.h, at);
  }
}

// Top-down UV in the door attribute. A sign already moves with its section.
// Inset the active area inside the dark backing without a second material.
function panel(M, k, normal, band, w, h, at) {
  const uv = [[0, 1], [1, 1], [1, 0], [0, 0]];
  M.face(k, uv.map(([u, v]) => at((u - 0.5) * (w - 0.04), (0.5 - v) * (h - 0.035))),
    normal, RGB.board, { code: CODE.digit, open: uv.map(([u, v]) => [u, v, 0, band]) });
}

// Retained for the seven-segment reference in the geometry bench.
const SEG = ['abcdef', 'bc', 'abdeg', 'abcdg', 'bcfg', 'acdfg', 'acdefg', 'abc', 'abcdefg', 'abcdfg'].map((s) => [...s].reduce((m, c) => m | (1 << (c.charCodeAt(0) - 97)), 0));
// a line's lit segments as bits: its last two digits; none for a line with no digit
export function digitBits(line) {
  const d = String(line ?? '').replace(/\D/g, '').slice(-2);
  if (!d) return 0;
  return d.length === 1 ? SEG[+d] << 7 : SEG[+d[0]] | (SEG[+d[1]] << 7);
}

// the bellows between sections k and k + 1: rings that share the two sections' poses, in pleats
function bellows(M, T, k, far) {
  const S = T.gear.sections, m0 = (S[k].from + S[k].to) / 2, m1 = (S[k + 1].from + S[k + 1].to) / 2, d0 = T.shells[k][1], d1 = T.shells[k + 1][0], n = far ? 1 : 8;
  const { bottom, top, in: inn, c: paint = ['bellows', 'pleat'] } = T.bellows, e = T.body.roof[0][0], scale = (top - e) / (T.body.height - e);
  const ring = (i) => {
    const t = i / n, x = inn + (i % 2 ? 0.07 : 0);
    const half = [[T.body.width / 2, bottom], ...(far ? [T.body.roof[0], T.body.roof[2]] : T.body.roof).map(([y]) => [halfWidth(T, y), e + (y - e) * scale])].map(([w, y]) => [w - x, y - (y > e ? x * 0.5 : 0)]);
    return [...half, ...half.slice().reverse().map(([w, y]) => [-w, y])].map(([q, y]) => ({ p: [q, y, m0 - (d0 + (d1 - d0) * t)], b: [k, k + 1, Math.round(t * 255)] }));
  };
  const shift = [0, 0, m1 - m0, 99]; // (99: not moved by the doors)
  for (let i = 0; i < n; i++) {
    const A = ring(i), B = ring(i + 1);
    for (let j = 0; j < A.length - 1; j++) {
      const Q = [A[j], A[j + 1], B[j + 1], B[j]], c = [0, 1].map((q) => (A[j].p[q] + A[j + 1].p[q]) / 2);
      M.face(k, Q.map((q) => q.p), [c[0], c[1] - 1.7, 0], RGB[paint[i % 2 ? 0 : 1]], { bones: Q.map((q) => q.b), open: shift });
    }
  }
}

function bogies(M, T, far) {
  const { bogies: B } = gearOf(T.gear), b0 = T.gear.sections.length, { wheel: r, cover } = T.bogie;
  B.forEach((g, i) => {
    const b = b0 + i, h = g.wheelbase / 2;
    if (far) { M.box(b, [-0.95, 0.95], [0.12, 0.62], [-h - r, h + r], RGB.gap, { skip: 'y+' }); } else {
      M.box(b, [-0.98, 0.98], [0.22, 0.56], [-h - 0.12, h + 0.12], RGB.under);
      for (const z of [h, -h]) for (const sg of [1, -1]) {
        const P = Array.from({ length: 12 }, (_, q) => { const a = (q / 12) * 2 * Math.PI; return [sg * 0.79, r + r * Math.cos(a), z + r * Math.sin(a)]; });
        M.face(b, P, [sg, 0, 0], RGB.steel);
        for (let q = 0; q < 12; q++) { const u = P[q], v = P[(q + 1) % 12], o = (p) => [p[0] - sg * 0.12, p[1], p[2]]; M.face(b, [u, v, o(v), o(u)], [0, (u[1] + v[1]) / 2 - r, (u[2] + v[2]) / 2 - z], RGB.gap); }
      }
    }
    if (cover) for (const sg of [1, -1]) {
      const [y0, y1] = cover.y, L = cover.half, x1 = sg * (T.body.width / 2 + (far ? 0.03 : 0.006)), x0 = x1 - sg * 0.28, xs = [Math.min(x0, x1), Math.max(x0, x1)];
      M.box(b, xs, [y0 - 0.06, y1], [-L, L], RGB[cover.rim], { skip: sg > 0 ? 'x-' : 'x+' });
      const q = 0.12, X = x1 + sg * (far ? 0.03 : 0.014);
      M.face(b, [[X, y0, -L + q * 2], [X, y0, L - q * 2], [X, y0 + q, L - 0.04], [X, y1 - q, L - 0.04], [X, y1 - 0.05, L - q * 2], [X, y1 - 0.05, -L + q * 2], [X, y1 - q, -L + 0.04], [X, y0 + q, -L + 0.04]], [sg, 0, 0], RGB[cover.c]);
    }
  });
}

// the collector: each arm along +z in its bone's frame, the head across
function collector(M, T, far) {
  const b = bonesOf(T), [l, u] = T.pantograph.arms, y = RGB.arm, bar = (k, x, w, len, c) => M.box(k, [x - w, x + w], [-w, w], [0, len], c, far ? { skip: 'y-' } : {});
  bar(b.lower, 0, far ? 0.05 : 0.045, l, y);
  if (far) bar(b.upper, 0, 0.05, u, y);
  else for (const sg of [1, -1]) {
    const w = 0.02, at = (z) => sg * (0.05 + 0.33 * z / u);
    for (const [o, f] of [[[1, 0, 0], (z) => [[at(z) + w, w, z], [at(z) + w, -w, z]]], [[-1, 0, 0], (z) => [[at(z) - w, w, z], [at(z) - w, -w, z]]], [[0, 1, 0], (z) => [[at(z) - w, w, z], [at(z) + w, w, z]]], [[0, -1, 0], (z) => [[at(z) - w, -w, z], [at(z) + w, -w, z]]]]) {
      const [p, q] = f(0), [r, s] = f(u); M.face(b.upper, [p, q, s, r], o, y);
    }
  }
  for (const z of far ? [0] : [-0.18, 0.18]) {
    M.box(b.head, [-0.55, 0.55], [-0.03, 0], [z - 0.035, z + 0.035], RGB.head);
    if (!far) for (const sg of [1, -1]) M.face(b.head, [[sg * 0.55, 0, z - 0.035], [sg * 0.55, 0, z + 0.035], [sg * 0.86, -0.20, z + 0.025], [sg * 0.86, -0.20, z - 0.025]], [sg * 0.5, 1, 0], RGB.head);
    if (!far) for (const sg of [1, -1]) M.face(b.head, [[sg * 0.55, -0.01, z - 0.035], [sg * 0.55, -0.01, z + 0.035], [sg * 0.86, -0.21, z + 0.025], [sg * 0.86, -0.21, z - 0.025]], [-sg * 0.5, -1, 0], RGB.head);
  }
  if (!far) { const [d, h] = T.pantograph.base, S = T.gear.sections[0], z = (S.from + S.to) / 2 - d; M.box(0, [-0.42, 0.42], [T.body.height - 0.02, h - 0.05], [z - 0.5, z + 0.5], RGB.under, { skip: 'y-' }); }
}

// A type's geometry at a level, a section a step: `for (const _ of steps) ...; steps.return value`. { position, normal,
// aCol, aBone, aOpen, index, vertices, triangles }
export function* buildSteps(id, far = false) {
  const T = SHAPES[id], M = new Mesh();
  for (let k = 0; k < T.shells.length; k++) {
    shell(M, T, k, far);
    if (k === 0) end(M, T, 'f', far);
    if (k === T.shells.length - 1) end(M, T, 'r', far); else bellows(M, T, k, far);
    if (!far) for (const q of T.sideBoards.filter((s) => within(s.d, T.shells[k]))) {
      const S = T.gear.sections[k], z = (S.from + S.to) / 2 - q.d;
      const sg = q.side === 'R' ? -1 : 1, w = q.w, h = 0.225;
      const x = sg * (halfWidth(T, q.y) + 0.006);
      const at = (u, v, gap = 0) => [x + sg * gap, q.y + v, z - sg * u];
      M.face(k, [at(-w / 2, -h / 2), at(w / 2, -h / 2), at(w / 2, h / 2), at(-w / 2, h / 2)], [sg, 0, 0], RGB.board);
      const paired = T.id === '15T' && !q.number;
      panel(M, k, [sg, 0, 0], q.number ? 2 : q.short ? 3 : paired ? 4 : 1, w, h, (u, v) => at(u, v, 0.004));
      // Older 15T units also have a small, separate number immediately under
      // the main case. Collapse its two triangles on cars without that box.
      if (paired) panel(M, k, [sg, 0, 0], 5, 0.65, 0.245, (u, v) => at(u, v - 0.235, 0.004));
    }
    yield k;
  }
  bogies(M, T, far);
  collector(M, T, far);
  return M.done();
}
export function build(id, far = false) {
  const g = buildSteps(id, far);
  for (;;) { const r = g.next(); if (r.done) return r.value; }
}

// The collector's three bones over its section for the contact at height `wire`: the lower arm's and the upper arm's
// slopes (rad over the vertical plane's +z), their feet and the head's place, in the first section's frame
export function collectorPose(T, wire, out = {}) {
  const S = T.gear.sections[0], mid = (S.from + S.to) / 2, [d, y0] = T.pantograph.base, z0 = mid - d, z1 = mid - T.pantograph.head, [a, b] = T.pantograph.arms;
  const y1 = Math.max(y0 + 0.15, wire), dy = y1 - y0;
  let dz = z1 - z0, D = Math.sqrt(dy * dy + dz * dz);
  if (D > a + b - 0.02) { const m = a + b - 0.02; dz = Math.sign(dz) * Math.sqrt(Math.max(0, m * m - dy * dy)); D = Math.min(m, Math.sqrt(dy * dy + dz * dz)); }
  // (the knee on the type's side of the line from the foot to the head)
  const base = Math.atan2(dy, dz), c = Math.acos(Math.max(-1, Math.min(1, (a * a + D * D - b * b) / (2 * a * D))));
  const t0 = T.pantograph.knee > 0 ? base - c : base + c, ky = y0 + a * Math.sin(t0), kz = z0 + a * Math.cos(t0);
  out.lower = [y0, z0, t0]; out.upper = [ky, kz, Math.atan2(y1 - ky, z0 + dz - kz)]; out.head = [y1, z0 + dz, 0];
  return out;
}
