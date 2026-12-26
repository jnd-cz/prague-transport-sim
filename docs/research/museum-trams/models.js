// SPDX-License-Identifier: AGPL-3.0-or-later
// Exterior models of historic trams from their type drawings (#1519): each car of cars.js built from its figures. Nothing
// in the game loads this file. README.md says which drawing each car is from, what was read and what is assumed.
//
// The car's frame is src/historicTrams.js's: metres, y up from the rail's top, z ahead, x to the car's left, its middle at
// the origin. A car is two meshes: the body (a colour a vertex) and the glass.
import * as THREE from 'three';
import { Solid } from '../../../src/solids.js';
import { axle, band, grown, ledge, outline, rect, round, sheet, strip, wall } from '../../../src/historicTrams.js';
import { CARS } from './cars.js';

const C = { iron: 0x2a2928, black: 0x1a1918, tyre: 0x4a443d, brass: 0x8d7a4a, lens: 0xe8e4d0, wood: 0x9c5f2c, slat: 0xb98a4e, board: 0x5e452c, wire: 0x8d8f8c };
const PALE = 0xb9b9b4;

class Car {
  constructor() { this.body = new Solid(); this.glass = new Solid(); this.glass.paint(0xffffff); }
  // another's parts, as they stand or turned half round
  add(k, turn = 1) {
    for (const name of ['body', 'glass']) {
      const a = this[name], b = k[name], i0 = a.pos.length / 3;
      for (let i = 0; i < b.pos.length; i += 3) { a.pos.push(b.pos[i] * turn, b.pos[i + 1], b.pos[i + 2] * turn); a.nor.push(b.nor[i] * turn, b.nor[i + 1], b.nor[i + 2] * turn); }
      for (const v of b.col) a.col.push(v);
      for (const v of b.idx) a.idx.push(v + i0);
    }
  }
}

// ---- faces
const back = (s, w, u0, u1, h0, h1, d = 0) => s.quad(w.at(u1, h0, d), w.at(u0, h0, d), w.at(u0, h1, d), w.at(u1, h1, d)); // (rect's other side)
const both = (s, w, u0, u1, h0, h1, d = 0.015) => { rect(s, w, u0, u1, h0, h1, d); back(s, w, u0, u1, h0, h1, -d); };
const level = (s, p, h, up) => s.fan((up ? [...p].reverse() : p).map(([x, z]) => [x, h, z])); // a convex outline going right to left
const THICK = 0.05; // m, a wall seen from both sides

// A wall in its bands of colour [[from, to, colour], ...], with what opens in it: { kind, u: [u0, u1], h: [h0, h1], ... }.
// `inside`: the colour of its inner side, where that shows
function clad(k, w, bands, holes, look, inside = null) {
  const s = k.body, plain = (u0, u1, h0, h1) => {
    if (u1 - u0 < 1e-4) return;
    for (const [a, b, colour] of bands) {
      const lo = Math.max(a, h0), hi = Math.min(b, h1);
      if (hi - lo < 1e-4) continue;
      rect(s.paint(colour), w, u0, u1, lo, hi);
      if (inside !== null) back(s.paint(inside), w, u0, u1, lo, hi, -THICK);
    }
  };
  const foot = bands[0][0], head = bands[bands.length - 1][1];
  let u = 0;
  for (const o of [...holes].sort((a, b) => a.u[0] - b.u[0])) {
    const [u0, u1] = o.u, h0 = Math.max(foot, o.h[0]), h1 = Math.min(head, o.h[1]);
    plain(u, u0, foot, head); plain(u0, u1, foot, h0); plain(u0, u1, h1, head);
    OPENING[o.kind](k, w, { ...o, h: [h0, h1] }, look, inside, bands);
    u = u1;
  }
  plain(u, w.l, foot, head);
}
const glazed = (k, w, [u0, u1], [h0, h1], look, { rise = 0, bar = 0, frame = look.frame, deep = 0.03, inside = null } = {}) => {
  const F = Math.min(0.04, (u1 - u0) / 5), n = rise ? 6 : 1, i = [u0 + F, u1 - F, h0 + F, h1 - F], s = k.body.paint(frame);
  const outer = outline(w, u0, u1, h0, h1, 0, n), edge = outline(w, ...i, rise, n), sunk = outline(w, ...i, rise, n, -deep);
  band(s, outer, edge); band(s, edge, sunk); k.glass.fan(sunk);
  if (bar) rect(s, w, i[0], i[1], bar - 0.02, bar + 0.02, -deep + 0.008);
  if (inside !== null) { band(k.body.paint(inside), outline(w, ...i, rise, n, -THICK), outline(w, u0, u1, h0, h1, 0, n, -THICK)); k.glass.fan(outline(w, ...i, rise, n, -THICK + 0.005).reverse()); }
};
const OPENING = {
  // a window; `rise`: the arch of its head, `bar`: the height of a transom's
  w: (k, w, o, look, inside) => glazed(k, w, o.u, o.h, look, { rise: o.rise, bar: o.bar, inside }),
  // a door of `leaves`, each a pane over a panel in the wall's own colours
  d: (k, w, o, look, inside, bands) => {
    const s = k.body, [u0, u1] = o.u, [h0, h1] = o.h, d = -0.025, n = o.leaves ?? 1, l = (u1 - u0) / n, at = (u, h, e = 0) => w.at(u, h, e + d), q = { ...w, at };
    s.paint(C.black); s.quad(w.at(u0, h0, d), w.at(u0, h0), w.at(u0, h1), w.at(u0, h1, d)); s.quad(w.at(u1, h0), w.at(u1, h0, d), w.at(u1, h1, d), w.at(u1, h1)); s.quad(w.at(u0, h1, d), w.at(u0, h1), w.at(u1, h1), w.at(u1, h1, d));
    rect(s, w, u0, u1, h0, h1, d - 0.01); if (inside !== null) back(s.paint(inside), w, u0, u1, h0, h1, -THICK);
    for (let i = 0; i < n; i++) {
      const a = u0 + i * l + 0.012, b = a + l - 0.024, m = Math.min(0.09, l / 6), sill = o.sill;
      for (const [y0, y1, colour] of bands) { const lo = Math.max(y0, h0 + 0.01), hi = Math.min(y1, sill); if (hi - lo > 1e-3) rect(s.paint(colour), q, a, b, lo, hi); }
      const upper = bands[bands.length - 1][2], O = [a, b, sill, h1 - 0.02], I = [a + m, b - m, sill + 0.03, h1 - 0.09];
      band(s.paint(upper), outline(q, ...O, 0, 1), outline(q, ...I, 0, 1)); glazed(k, q, [I[0], I[1]], [I[2], I[3]], look, { rise: o.rise, deep: 0.012 });
      // the panel's moulding
      const P = [a + m, b - m, h0 + 0.1, sill - 0.1];
      if (P[3] - P[2] > 0.2) band(s.paint(look.line), outline(q, ...P, 0, 1, 0.004), outline(q, P[0] + 0.014, P[1] - 0.014, P[2] + 0.014, P[3] - 0.014, 0, 1, 0.004));
    }
  },
  // an open entrance: the wall's thickness round it, its head arched by `rise`; `gate`: a folding lattice between two heights
  o: (k, w, o, look, inside, bands) => {
    const s = k.body, [u0, u1] = o.u, [h0, h1] = o.h, upper = bands[bands.length - 1][2], n = o.rise ? 6 : 1, top = outline(w, u0, u1, h0, h1, o.rise ?? 0, n).slice(2), low = outline(w, u0, u1, h0, h1, o.rise ?? 0, n, -THICK).slice(2);
    s.paint(upper);
    s.quad(w.at(u0, h0, -THICK), w.at(u0, h0), top[top.length - 1], low[low.length - 1]); s.quad(w.at(u1, h0), w.at(u1, h0, -THICK), low[0], top[0]);
    for (let i = 0; i + 1 < top.length; i++) {
      s.quad(top[i], low[i], low[i + 1], top[i + 1]);
      if (!o.rise) continue;
      const u = [u1 + (u0 - u1) * i / n, u1 + (u0 - u1) * (i + 1) / n];
      s.quad(top[i], w.at(u[0], h1 + 1e-3), w.at(u[1], h1 + 1e-3), top[i + 1]);
      if (inside !== null) s.quad(low[i + 1], w.at(u[1], h1 + 1e-3, -THICK), w.at(u[0], h1 + 1e-3, -THICK), low[i]);
    }
    if (o.gate) {
      const [a, b] = o.gate, t = (p, q, r = 0.011) => s.paint(C.iron).tube(w.at(...p, -THICK / 2), w.at(...q, -THICK / 2), r, r, 4);
      t([u0, b], [u1, b], 0.016); t([u0, a], [u1, a]);
      const m = 4, l = (u1 - u0) / m; for (let i = 0; i < m; i++) { t([u0 + i * l, a], [u0 + (i + 1) * l, b]); t([u0 + (i + 1) * l, a], [u0 + i * l, b]); }
    } else for (const u of [u0 + 0.03, u1 - 0.03]) s.paint(C.brass).tube(w.at(u, 1.15, 0.03), w.at(u, 1.9, 0.03), 0.014, 0.014, 5);
  },
  // a window boarded over
  b: (k, w, o, look, inside, bands) => {
    const s = k.body, [u0, u1] = o.u, [h0, h1] = o.h; rect(s.paint(bands[bands.length - 1][2]), w, u0, u1, h0, h1);
    band(s.paint(look.line), outline(w, u0 + 0.02, u1 - 0.02, h0 + 0.02, h1 - 0.02, 0, 1, 0.006), outline(w, u0 + 0.045, u1 - 0.045, h0 + 0.045, h1 - 0.045, 0, 1, 0.006));
  },
  // a bare opening (a cab's)
  v: () => {},
};

// ---- a saloon car
const list = (c, side) => (c.sides[side] ?? c.sides).flatMap(([kind, z0, z1, o]) => (z0 < 0 || c.sides[side] ? [[kind, z0, z1, o]] : [[kind, z0, z1, o], [kind, -z1, -z0, o]]));
const isOpen = (c) => list(c, 'left').some(([kind]) => kind === 'o');
// half an end in plan, from the side's corner to the middle; n facets round the corner
function plan(e, X, z = e.nose, n = e.shape === 'round' ? e.facets ?? 2 : 1, d = 0) {
  const h = e.half ?? 0, out = [];
  for (let i = 0; i <= n; i++) { const a = Math.PI / 2 * i / n; out.push(n === 1 ? (i ? [h, z] : [X, e.from]) : [h + (X - h) * Math.cos(a), e.from + (z - e.from) * Math.sin(a)]); }
  return d ? grown(round(out), d) : round(out);
}
const smooth = (e) => (e.shape === 'round' ? 7 : 1);
const bandsOf = (c, h0, h1) => { // the wall's colours between two heights: under the line, to the belt, over it
  const { low, mid, top } = c.paint;
  return [[c.bottom, c.line ?? c.bottom, low], [c.line ?? c.bottom, c.belt, mid], [c.belt, 9, top]].map(([a, b, v]) => [Math.max(a, h0), Math.min(b, h1), v]).filter(([a, b]) => b - a > 1e-4);
};
function side(k, c, name) {
  const X = c.x, sign = name === 'left' ? 1 : -1, [zr, zf] = [-c.rear.from, c.front.from], open = isOpen(c), all = list(c, name);
  // the saloon, and the platforms beyond its ends where these stand open
  const cuts = open ? [zr, -c.saloon, c.saloon, zf] : [zr, zf];
  for (let i = 0; i + 1 < cuts.length; i++) {
    const [a, b] = [cuts[i], cuts[i + 1]], w = sign > 0 ? wall([X, a], [X, b]) : wall([-X, b], [-X, a]), U = (z0, z1) => (sign > 0 ? [b - z1, b - z0] : [z0 - a, z1 - a]);
    const inside = open && i !== 1 ? c.paint.inside : null, floor = c.floor ?? c.bottom;
    const holes = all.filter(([, z0, z1]) => (z0 + z1) / 2 > a && (z0 + z1) / 2 < b).map(([kind, z0, z1, o = {}]) => ({
      kind, u: U(z0, z1), sill: o.sill ?? c.sill, ...o,
      h: o.h ?? (kind === 'w' ? [c.sill, c.top] : [kind === 'o' ? floor : o.foot ?? c.bottom, o.top ?? (kind === 'o' ? c.top + 0.12 : c.eave - 0.05)]) }));
    clad(k, w, bandsOf(c, c.bottom, c.eave), holes, c.paint, inside);
    // the belt's moulding and the line under it, between the doors
    const cut = holes.filter((o) => o.h[0] < c.belt - 0.05).map((o) => o.u).sort((p, q) => p[0] - q[0]); let u = 0;
    for (const [u0, u1] of [...cut, [w.l, w.l]]) {
      if (u0 - u > 0.02) { rect(k.body.paint(c.paint.trim), w, u, u0, c.belt - 0.025, c.belt + 0.025, 0.012); if (c.line) rect(k.body.paint(c.paint.line), w, u, u0, c.line - 0.01, c.line + 0.01, 0.006); }
      u = u1;
    }
    // the steps: a board under each entrance and what it hangs on
    for (const o of holes) if ((o.kind === 'o' || o.kind === 'd') && o.h[0] > 0.6) {
      const p = w.at((o.u[0] + o.u[1]) / 2, 0), l = o.u[1] - o.u[0], y = o.h[0] / 2;
      k.body.paint(C.board).box([p[0] - sign * 0.06, y, p[2]], [0.3, 0.04, l - 0.04]).paint(C.iron).box([p[0] - sign * 0.2, y + 0.16, p[2]], [0.03, 0.34, l - 0.08]);
    }
  }
}
// the end ahead; `e`: from (where the side ends), nose, half (of its flat front), shape, dash (the dash's own nose),
// front (the front's windows), split (the windows of a tapered side), sill and top, roof (the roof's
// own nose), taper ({ left, right }: what opens in its tapered sides where doors stand in them, as in `sides`);
// `open`: no glass over the dash
function end(k, c, e) {
  const s = k.body, X = c.x, open = isOpen(c), dashTop = e.belt ?? c.belt, foot = e.bottom ?? c.bottom, floor = c.floor ?? c.bottom, inside = c.paint.inside;
  const P = plan(e, X), O = plan(e, X, e.dash ?? e.nose, smooth(e)), n = P.length - 1, Q = e.taper ? O.slice(1, -1) : O; // (the dash: all of the end, or its flat front alone)
  if (e.taper) for (const [name, i] of [['left', 0], ['right', n - 1]]) {
    const w = wall(P[i], P[i + 1]), u = (z) => (i ? z - e.from : e.nose - z) / (e.nose - e.from) * w.l;
    clad(k, w, bandsOf(c, c.bottom, c.eave), e.taper[name].map(([kind, z0, z1, o]) => ({ kind, u: [u(z0), u(z1)].sort((a, b) => a - b), sill: c.sill, h: kind === 'w' ? [c.sill, c.top] : [c.bottom, c.eave - 0.05], ...o })), c.paint);
  }
  const bands = c.paint.dash ? [[foot, dashTop, c.paint.dash]] : [...bandsOf(c, foot, Math.min(dashTop, c.belt)), ...(dashTop > c.belt ? [[c.belt, dashTop, c.paint.mid]] : [])];
  for (const [a, b, colour] of bands) {
    if (e.shape === 'round') strip(s.paint(colour), Q, a, b); else for (let i = 0; i + 1 < Q.length; i++) { const w = wall(Q[i], Q[i + 1]); rect(s.paint(colour), w, 0, w.l, a, b); }
  }
  const rim = grown(Q, 0.02); strip(s.paint(c.paint.trim), rim, dashTop - 0.04, dashTop + 0.02); ledge(s, rim, grown(Q, -0.05), dashTop + 0.02);
  if (open) {
    strip(s.paint(inside), [...grown(Q, -THICK)].reverse(), floor, dashTop + 0.02);
    level(s.paint(C.board), [[X, c.saloon], ...Q, [-X, c.saloon]], floor, true);
    // the saloon's end wall: its door in the middle, a window either side
    const w = wall([X, c.saloon], [-X, c.saloon]), m = w.l / 2;
    clad(k, w, bandsOf(c, floor, c.eave), [{ kind: 'd', u: [m - 0.36, m + 0.36], h: [floor, c.top + 0.06], sill: c.sill }, { kind: 'w', u: [0.14, m - 0.46], h: [c.sill, c.top] }, { kind: 'w', u: [m + 0.46, w.l - 0.14], h: [c.sill, c.top] }], c.paint);
  }
  if (e.open) { // a roof on posts
    for (const [x, z] of [Q[0], Q[Q.length - 1], ...Q.filter(([x]) => Math.abs(Math.abs(x) - (e.half || 0.5)) < 0.06)]) s.paint(c.paint.frame).box([x * 0.97, (dashTop + c.eave) / 2, z - 0.03], [0.05, c.eave - dashTop, 0.05]);
  } else {
    if (!e.taper) { if (!open) level(s.paint(PALE), Q, dashTop + 0.015, true); level(s.paint(c.paint.trim), P, dashTop + 0.0005, false); }
    for (let i = 0; i < n; i++) {
      if (e.taper && (!i || i === n - 1)) continue;
      const w = wall(P[i], P[i + 1]), flat = e.half && Math.abs(P[i][0] + P[i + 1][0]) < 1e-6, m = flat ? e.front ?? 1 : e.split ?? 1, p = Math.min(0.05, w.l / 7), l = (w.l - p) / m;
      const h = [e.sill ?? c.sill, e.top ?? c.top], holes = Array.from({ length: m }, (_, j) => ({ kind: 'w', u: [p + j * l, (j + 1) * l], h, rise: e.rise }));
      clad(k, w, [[dashTop, c.eave, c.paint.top]], w.l > 0.2 ? holes : [], c.paint, open ? inside : null);
    }
  }
  // the lamp in the dash
  const z = e.dash ?? e.nose, L = e.lamp;
  if (L) { s.paint(C.brass).turned([0, L, z - 0.03], [0, 0, 1], [[0.15, 0], [0.16, 0.08], [0.13, 0.13]], 14, 0); s.paint(C.lens).disc([0, L, z + 0.1], [0, 0, 1], 0.132, 14); }
}
// The roof over the half ahead: from the eave up to the ridge, which ends over `ridge`; under it the ceiling, where it shows
function roof(k, c, line, ridge, { eave = c.eave, crown = c.crown, over = 0.06, ceiling = false, colour = c.paint.roof } = {}) {
  const s = k.body, p = grown(line, over), o = p[0][0], q = [[o, 0], ...p, [-o, 0]], y = eave + 0.05, near = (z) => Math.min(z, ridge);
  strip(s.paint(c.paint.trim), q, eave, y); level(s.paint(ceiling ? c.paint.top : PALE), q, eave, false);
  const steps = [0, 0.12, 0.3, 0.55, 0.8, 1];
  sheet(s.paint(colour), steps.map((t) => q.map(([x, z]) => [x * (1 - t), y + (crown - y) * (1 - (1 - t) ** 2), near(z) + (z - near(z)) * (1 - t)])));
  return (x) => y + (crown - y) * (1 - (x / o) ** 2); // (its height at x, over the saloon)
}
// The raised middle of the roof with its row of panes, for z over 0: `line` its top's profile [z, height], going down
// to the roof before it where the car's does
function clerestory(k, c, at) {
  const { x, line, panes, over = 0.12 } = c.clerestory, s = k.body, foot = at(x) - 0.04, X = x + over, t = 0.05, zc = line.filter(([, h]) => h >= line[0][1] - 1e-6).pop()[0];
  for (let i = 0; i + 1 < line.length; i++) {
    const [[a, h0], [b, h1]] = [line[i], line[i + 1]], H = [h0 - t, h1 - t].map((h) => Math.max(h, foot + 0.005));
    s.paint(c.paint.top).quad([x, foot, b], [x, foot, a], [x, H[0], a], [x, H[1], b]).quad([-x, foot, a], [-x, foot, b], [-x, H[1], b], [-x, H[0], a]);
    s.quad([X, h0 - t, a], [-X, h0 - t, a], [-X, h1 - t, b], [X, h1 - t, b]);
    s.paint(c.paint.trim).quad([X, h1 - t, b], [X, h0 - t, a], [X, h0 - t / 2, a], [X, h1 - t / 2, b]).quad([-X, h0 - t, a], [-X, h1 - t, b], [-X, h1 - t / 2, b], [-X, h0 - t / 2, a]);
    s.paint(c.paint.roof).quad([X, h0 - t / 2, a], [0, h0, a], [0, h1, b], [X, h1 - t / 2, b]).quad([0, h0, a], [-X, h0 - t / 2, a], [-X, h1 - t / 2, b], [0, h1, b]);
  }
  const [zl, hl] = line[line.length - 1];
  s.paint(c.paint.trim).fan([[-X, hl - t, zl], [X, hl - t, zl], [X, hl - t / 2, zl], [0, hl, zl], [-X, hl - t / 2, zl]]);
  if (hl - t > foot + 0.02 && line.length < 3) s.paint(c.paint.top).quad([-x, foot, zl - 0.1], [x, foot, zl - 0.1], [x, hl - t, zl - 0.1], [-x, hl - t, zl - 0.1]);
  // (the panes stand a little proud of the wall, which has no thickness of its own)
  const l = (zc - 0.12) / panes, y0 = Math.max(foot + 0.045, at(x) + 0.02), y1 = line[0][1] - t - 0.02;
  for (let i = 0; i < panes; i++) for (const w of [wall([x, 0], [x, zc]), wall([-x, zc], [-x, 0])]) {
    const a = 0.04 + i * l, b = a + l - 0.06, u = w.at(0, 0)[0] > 0 ? [w.l - b, w.l - a] : [a, b];
    rect(k.glass, w, ...u, y0, y1, 0.006);
  }
}

// ---- what every car stands on. `axles`: [z, wheel]; `trucks`: the frames on them, [from, to]; default one over all
function gear(s, c) {
  const X = c.x, y = c.sole ?? (c.floor ?? c.bottom) - 0.06;
  for (const [z, d] of c.axles) {
    const i0 = s.pos.length;
    axle(s, { wheel: d }, z, 0.2);
    if (c.gauge) for (let i = i0; i < s.pos.length; i += 3) if (Math.abs(s.pos[i]) < 0.84) s.pos[i] -= Math.sign(s.pos[i]) * (1.435 - c.gauge) / 2; // (the wheels of a narrow gauge, the boxes stay)
    for (const x of [-0.92, 0.92]) for (const [l, h] of [[0.8, 0.12], [0.5, 0.085]]) s.paint(C.iron).box([x, d / 2 + h + 0.03, z], [0.07, 0.032, l]);
  }
  const zs = c.axles.map(([z]) => z);
  for (const [a, b] of c.trucks ?? [[Math.min(...zs) - 0.5, Math.max(...zs) + 0.5]]) for (const x of [-0.92, 0.92]) s.paint(C.black).box([x, 0.5, (a + b) / 2], [0.05, 0.09, b - a]);
  if (c.motor !== false) for (const [z, d] of c.axles) if (d > 0.7 && c.kind !== 'trailer') s.paint(C.black).box([0, d / 2 + 0.05, z - Math.sign(z) * 0.45], [1.0, 0.4, 0.5]);
  const [zr, zf] = c.under ?? [-(c.rear?.dash ?? c.rear?.nose ?? c.ends) + 0.1, (c.front?.dash ?? c.front?.nose ?? c.ends) - 0.1];
  // (as wide as the body where its sides are straight, narrower under its ends)
  const [ar, af] = [Math.max(zr, -(c.rear?.from ?? 9)), Math.min(zf, c.front?.from ?? 9)], tip = c.front ? 1.6 * (c.front.half || 0.5) : 0;
  s.paint(C.black).box([0, y, (ar + af) / 2], [2 * X - 0.3, 0.1, af - ar]); if (tip) for (const [a, b] of [[zr, ar], [af, zf]]) if (b - a > 0.02) s.box([0, y, (a + b) / 2], [tip, 0.1, b - a]);
  for (const x of [-X + 0.05, X - 0.05]) s.box([x, y, (ar + af) / 2], [0.06, 0.12, af - ar - 0.1]);
  // the boards that keep feet from the wheels, between and beside them
  if (c.guard !== false) for (const x of [-0.98, 0.98]) s.paint(C.black).box([x, 0.2, 0], [0.04, 0.16, Math.max(0.4, Math.min(...zs.map(Math.abs)) * 2 - 0.7)]);
}
function couplers(s, { kind, z, y = 0.53, from, ends = [1, -1] }) {
  for (const e of ends) {
    s.paint(C.iron).tube([0, y, e * from], [0, y, e * (z - 0.02)], 0.035, 0.035, 6);
    if (kind === 'buffer') s.turned([0, y, e * (z - 0.09)], [0, 0, e], [[0.05, 0], [0.13, 0.05], [0.13, 0.09]], 12, 1).box([0, y - 0.1, e * (z - 0.16)], [0.05, 0.16, 0.06]);
    else s.paint(C.black).box([0, y, e * (z - 0.12)], [0.16, 0.14, 0.24]).box([0.07, y + 0.02, e * (z - 0.03)], [0.05, 0.05, 0.06]);
  }
}
const WIRE = 5.3; // m, a wire's height, for how far a collector is drawn up [assumed]
function collector(s, { kind, z = 0, y, dir = -1, to = WIRE }) {
  const bar = (a, b, r) => s.paint(C.iron).tube(a, b, r, r * 0.8, 6);
  if (kind === 'pole') { // a trolley pole, leaning back
    const l = 4.6, h = to - y - 0.15, r = Math.sqrt(Math.max(1, l * l - h * h));
    s.paint(C.black).turned([0, y, z], [0, 1, 0], [[0.22, 0], [0.12, 0.1], [0.08, 0.2]], 10, 1); bar([0, y + 0.15, z], [0, to, z + dir * r], 0.028); s.paint(C.brass).tube([-0.03, to, z + dir * r], [0.03, to, z + dir * r], 0.06, 0.06, 10, 3);
  } else if (kind === 'bow') { // a bow on two arms, leaning back
    const h = to - y - 0.12, back_ = dir * h * 0.75, top = [z + back_, to];
    s.paint(C.black).box([0, y + 0.05, z], [0.95, 0.07, 0.5]);
    for (const x of [-0.4, 0.4]) { bar([x, y + 0.12, z], [x * 1.25, to - 0.28, z + back_ * 0.9], 0.022); bar([x * 1.25, to - 0.28, z + back_ * 0.9], [x * 1.0, to, top[0]], 0.018); }
    bar([-0.4, to, top[0]], [0.4, to, top[0]], 0.022); bar([-0.43, y + (to - y) * 0.45, z + back_ * 0.42], [0.43, y + (to - y) * 0.45, z + back_ * 0.42], 0.014);
  } else if (kind === 'pantograph') {
    const h = to - y - 0.1, m = y + 0.1 + h * 0.48;
    s.paint(C.black).box([0, y + 0.04, z], [1.1, 0.06, 1.0]);
    for (const e of [-1, 1]) { for (const x of [-0.45, 0.45]) { bar([x, y + 0.08, z + e * 0.4], [x * 1.1, m, z + e * 1.15], 0.025); bar([x * 1.1, m, z + e * 1.15], [x * 0.9, to - 0.03, z + e * 0.1], 0.018); } bar([-0.5, m, z + e * 1.15], [0.5, m, z + e * 1.15], 0.02); }
    s.paint(C.black).box([0, to - 0.02, z], [1.5, 0.04, 0.25]);
  }
}
// what stands on the roof and hangs on the walls: [kind, ...]
const EXTRA = {
  box: (s, c, x, y, z, w, h, d, colour = C.black) => s.paint(colour).box([x, y, z], [w, h, d]),
  sign: (s, c, x, y, z, w, h, d, foot) => { s.paint(C.black).box([x, y, z], [w, h, d]); for (const e of [-1, 1]) s.box([x + e * (w / 2 - 0.05), (y - h / 2 + foot) / 2, z], [0.04, y - h / 2 - foot, 0.04]); }, // (on two feet)
  vent: (s, c, z, y) => s.paint(c.paint.roof).turned([0, y - 0.05, z], [0, 1, 0], [[0.09, 0], [0.09, 0.12], [0.18, 0.13], [0.18, 0.2], [0.05, 0.26]], 10, 1),
  lamp: (s, c, y, z, r = 0.1) => { const e = Math.sign(z); s.paint(C.black).turned([0, y, z - e * 0.12], [0, 0, e], [[r, 0], [r * 1.15, 0.12]], 10, 2); s.paint(C.lens).disc([0, y, z + e * 0.001], [0, 0, e], r * 1.1, 10); },
  tube: (s, c, a, b, r, colour = C.iron) => s.paint(colour).tube(a, b, r, r, 8, 3),
};
const fit = (s, c) => { for (const [kind, ...a] of c.extras ?? []) EXTRA[kind](s, c, ...a); };

function saloon(car, c) {
  for (const name of ['left', 'right']) side(car, c, name);
  const open = isOpen(c);
  for (const [e, turn] of [[c.front, 1], [c.rear, -1]]) {
    const k = new Car();
    end(k, c, e);
    const at = roof(k, c, plan(e, c.x, e.roof ?? Math.max(e.nose, e.dash ?? 0), smooth(e)), e.ridge ?? c.saloon ?? e.from, { ceiling: open });
    if (c.clerestory) clerestory(k, c, at);
    car.add(k, turn);
  }
}

// ---- an open car: a roof on posts, benches, no walls. `posts`: their z; `benches`: across the car, or `spine` along it
function openCar(car, c) {
  const s = car.body, X = c.x, zs = c.posts.flatMap((z) => (z ? [z, -z] : [0])), last = Math.max(...zs), P = c.paint, eaveAt = c.eave;
  const e = { from: c.from ?? last, nose: c.ends, half: c.half ?? X * 0.7, shape: 'round' };
  s.paint(C.board).box([0, c.floor - 0.03, 0], [2 * X, 0.06, 2 * e.from]); for (const x of [X, -X]) s.paint(P.mid).box([x, c.floor - 0.09, 0], [0.05, 0.2, 2 * e.from]);
  for (const z of zs) for (const x of [X, -X]) s.paint(P.frame).box([x, (c.floor + eaveAt) / 2, z], [0.06, eaveAt - c.floor, 0.07]);
  if (c.brackets) for (const z of zs) for (const x of [X, -X]) for (const d of [-1, 1]) if (Math.abs(z + d * 0.2) < last + 0.01) s.tube([x, eaveAt - 0.3, z], [x, eaveAt - 0.02, z + d * 0.26], 0.018, 0.018, 5);
  const slats = (n, f) => { for (let i = 0; i < n; i++) f(i); };
  for (const [z, face] of c.benches ?? []) { // a slatted bench across: its seat, its back behind it, its end boards
    slats(4, (i) => s.paint(C.slat).box([0, c.seat, z + face * (0.05 + i * 0.1)], [2 * X - 0.14, 0.03, 0.08]));
    slats(4, (i) => s.box([0, c.seat + 0.14 + i * (c.rail - c.seat - 0.16) / 3.5, z - face * (0.02 + i * 0.018)], [2 * X - 0.14, 0.08, 0.025]));
    for (const x of [X - 0.09, -X + 0.09]) s.paint(P.frame).box([x, (c.floor + c.seat) / 2, z + face * 0.18], [0.05, c.seat - c.floor, 0.34]);
  }
  if (c.spine) { // two benches back to back along the middle
    const l = 2 * c.spine;
    for (const x of [-1, 1]) { slats(4, (i) => s.paint(C.slat).box([x * (0.1 + i * 0.1), c.seat, 0], [0.08, 0.03, l])); slats(4, (i) => s.box([x * 0.03, c.seat + 0.12 + i * 0.11, 0], [0.025, 0.09, l])); s.paint(P.mid).box([x * 0.42, (c.floor + c.seat) / 2, 0], [0.03, c.seat - c.floor - 0.04, l]); }
  }
  if (c.panel) { // slatted panels along the sides, in each bay
    const z = [...zs].sort((a, b) => a - b);
    for (let i = 0; i + 1 < z.length; i++) if (Math.abs(z[i]) <= c.panel.to + 0.01 && Math.abs(z[i + 1]) <= c.panel.to + 0.01) for (const x of [X, -X]) {
      const l = z[i + 1] - z[i] - 0.08, m = (z[i] + z[i + 1]) / 2, [h0, h1, hr] = c.panel.h;
      slats(5, (j) => s.paint(P.mid).box([x, h0 + (j + 0.5) * (h1 - h0) / 5, m], [0.03, (h1 - h0) / 5 - 0.015, l])); s.paint(P.trim).box([x, hr, m], [0.04, 0.05, l]);
    }
  }
  for (const turn of [1, -1]) {
    const k = new Car(), Q = plan(e, X, c.ends, 7), foot = c.dash[0];
    {
      strip(k.body.paint(P.dash ?? P.mid), Q, foot, c.dash[1]); strip(k.body.paint(P.inside), [...grown(Q, -0.02)].reverse(), foot, c.dash[1]);
      const rim = grown(Q, 0.02); strip(k.body.paint(P.trim), rim, c.dash[1], c.dash[1] + 0.05); strip(k.body, [...grown(Q, -0.04)].reverse(), c.dash[1], c.dash[1] + 0.05); ledge(k.body, rim, grown(Q, -0.04), c.dash[1] + 0.05);
      level(k.body.paint(C.board), Q, c.floor, true); level(k.body.paint(C.black), Q, c.floor - 0.1, false);
      if (c.lampAt) { k.body.paint(C.brass).turned([0, c.lampAt, c.ends - 0.02], [0, 0, 1], [[0.14, 0], [0.15, 0.1]], 14, 0); k.body.paint(C.lens).disc([0, c.lampAt, c.ends + 0.075], [0, 0, 1], 0.146, 14); }
    }
    // the roof's end posts stand on the dash
    if (c.endPosts) for (const x of [1, -1]) k.body.paint(P.frame).box([x * e.half, (c.dash[1] + eaveAt) / 2, c.ends - 0.04], [0.05, eaveAt - c.dash[1], 0.05]);
    const r = { from: (c.roof ?? c.ends) - 0.25, nose: c.roof ?? c.ends, half: X * 0.75, shape: 'round' };
    roof(k, c, plan(r, X, r.nose, 4), r.from, { over: c.over ?? 0.08, ceiling: true });
    if (c.valance) { const o = X + 0.07; for (const x of [o, -o]) { const w = x > 0 ? wall([x, 0], [x, r.from]) : wall([x, r.from], [x, 0]), n = Math.round(r.from / 0.25); for (let i = 0; i < n; i++) { const p = outline(w, w.l * i / n, w.l * (i + 1) / n, eaveAt - 0.13, eaveAt, 0, 1); k.body.paint(P.top).fan([p[0], p[1], p[2], p[3]].map((q, j) => (j === 0 ? [q[0], q[1] + 0.05, q[2]] : j === 1 ? [q[0], q[1] + 0.05, q[2]] : q))); } } }
    car.add(k, turn);
  }
  // the running boards along the sides
  if (c.board) for (const x of [1, -1]) { s.paint(C.board).box([x * (X + 0.1), c.board, 0], [0.24, 0.04, 2 * last]); for (const z of zs) s.paint(C.iron).box([x * (X + 0.02), (c.board + c.floor) / 2, z], [0.03, c.floor - c.board, 0.04]); }
}

// ---- the works cars' parts
// a body of one cross-section [x, y] (anticlockwise seen from ahead) between z0 and z1, both ends closed
function prism(s, section, z0, z1) {
  section.forEach((a, i) => { const b = section[(i + 1) % section.length]; s.quad([a[0], a[1], z1], [a[0], a[1], z0], [b[0], b[1], z0], [b[0], b[1], z1]); });
  s.fan(section.map(([x, y]) => [x, y, z1])); s.fan([...section].reverse().map(([x, y]) => [x, y, z0]));
}
const oval = (w, h0, h1, r) => { const out = []; for (const [cx, cy, a0] of [[w / 2 - r, h0 + r, -90], [w / 2 - r, h1 - r, 0], [-w / 2 + r, h1 - r, 90], [-w / 2 + r, h0 + r, 180]]) for (let i = 0; i <= 4; i++) { const a = (a0 + i * 22.5) * Math.PI / 180; out.push([cx + r * Math.cos(a), cy + r * Math.sin(a)]); } return out; };
// an open box: its four sides seen from both sides, its floor, upright ribs every `ribs` m
function tray(s, { x, z: [z0, z1], h: [h0, h1], ends = h1, colour, inner = C.board, ribs = 0 }) {
  for (const [a, b, top] of [[[x, z0], [x, z1], h1], [[x, z1], [-x, z1], ends], [[-x, z1], [-x, z0], h1], [[-x, z0], [x, z0], ends]]) {
    const w = wall(a, b); rect(s.paint(colour), w, 0, w.l, h0, top); back(s.paint(inner), w, 0, w.l, h0, top, -0.05);
    s.paint(colour).quad(w.at(0, top), w.at(w.l, top), w.at(w.l, top, -0.05), w.at(0, top, -0.05));
    const n = ribs ? Math.round(w.l / ribs) : 0; for (let i = 0; i <= n && n; i++) { const [px, , pz] = w.at(0.04 + (w.l - 0.08) * i / n, 0, 0.02); s.paint(C.iron).box([px, (h0 + top) / 2, pz], [0.05, top - h0, 0.05]); }
  }
  const p = [[x, z0], [x, z1], [-x, z1], [-x, z0]]; level(s.paint(inner), p, h0 + 0.04, true); level(s.paint(C.black), p, h0, false);
}
// a plough before the car: two boards meeting ahead of its middle, both sides
function plough(s, { x, z: [z0, z1], h0, back: b, tip, colour }) {
  for (const e of [1, -1]) for (const [p, q] of [[[x, z0], [0, z1]], [[0, z1], [-x, z0]]]) {
    const P = [p[0] * e, p[1] * e], Q = [q[0] * e, q[1] * e], hp = p[0] ? b : tip, hq = q[0] ? b : tip;
    const A = [P[0], h0, P[1]], B = [Q[0], h0, Q[1]], D = [Q[0], hq, Q[1]], E = [P[0], hp, P[1]];
    s.paint(colour).quad(B, A, E, D); const i = (v) => [v[0] * 0.99, v[1], v[2] - e * 0.03]; s.paint(C.iron).quad(i(A), i(B), i(D), i(E));
  }
}
// a dash of a works car: a curved sheet on its platform
function dash(s, c, { from, nose, half, h: [h0, h1], ends = [1, -1], lamp }) {
  for (const turn of ends) {
    const k = new Car(), Q = plan({ from, nose, half, shape: 'round' }, c.x, nose, 7);
    strip(k.body.paint(c.paint.mid), Q, h0, h1); strip(k.body.paint(c.paint.inside), [...grown(Q, -0.02)].reverse(), h0, h1); ledge(k.body.paint(c.paint.trim), grown(Q, 0.02), grown(Q, -0.04), h1 + 0.001); strip(k.body, grown(Q, 0.02), h1 - 0.05, h1);
    level(k.body.paint(C.board), Q, c.floor, true); level(k.body.paint(C.black), Q, h0 - 0.02, false);
    if (lamp) { k.body.paint(C.brass).turned([0, lamp, nose - 0.02], [0, 0, 1], [[0.14, 0], [0.15, 0.1]], 14, 0); k.body.paint(C.lens).disc([0, lamp, nose + 0.075], [0, 0, 1], 0.146, 14); }
    if (k.body.pos.length) { const t = new Car(); t.body = s; t.glass = new Solid(); t.add(k, turn); }
  }
}
const deck = (s, c, z, colour = C.board) => s.paint(colour).box([0, c.floor - 0.04, 0], [2 * c.x, 0.08, 2 * z]);
const handwheel = (s, x, z, y0, y1) => s.paint(C.iron).tube([x, y0, z], [x, y1, z], 0.025, 0.025, 6).ring([x, y1 + 0.01, z], [0, 1, 0], 0.17, 0.13, 14).ring([x, y1, z], [0, -1, 0], 0.17, 0.13, 14).box([x, y1, z], [0.28, 0.02, 0.03]);
const frameOver = (s, c, zs, x, h0, h1) => { for (const z of zs) { for (const q of [x, -x]) s.paint(C.iron).box([q, (h0 + h1) / 2, z], [0.07, h1 - h0, 0.07]); s.box([0, h1, z], [2 * x + 0.07, 0.07, 0.07]); } };
const spoked = (s, z, r, x) => { for (const e of [-1, 1]) { s.paint(C.tyre).tube([e * x, r, z], [e * (x + 0.06), r, z], r, r, 18).ring([e * (x + 0.06), r, z], [e, 0, 0], r, r - 0.05, 18).ring([e * x, r, z], [-e, 0, 0], r, r - 0.05, 18); for (let i = 0; i < 5; i++) { const a = i * Math.PI / 5, p = [0, Math.cos(a) * (r - 0.03), Math.sin(a) * (r - 0.03)]; s.paint(C.wood).tube([e * (x + 0.03), r - p[1], z - p[2]], [e * (x + 0.03), r + p[1], z + p[2]], 0.02, 0.02, 4); } s.paint(C.iron).turned([e * x, r, z], [e, 0, 0], [[0.06, 0], [0.05, 0.1]], 8, 1); } s.paint(C.iron).tube([-x, r, z], [x, r, z], 0.025, 0.025, 6); };

// each works car of its own shape, by the name its entry gives
const WORKS = {
  sprinkler(car, c) { // a tank on a platform car
    const s = car.body; deck(s, c, c.dashes.from); prism(s.paint(c.paint.mid), oval(c.tank.w, ...c.tank.h, c.tank.r), -c.tank.z, c.tank.z);
    for (const z of c.tank.hoops) prism(s.paint(C.iron), oval(c.tank.w + 0.03, c.tank.h[0] - 0.015, c.tank.h[1] + 0.015, c.tank.r), z - 0.03, z + 0.03);
    dash(s, c, c.dashes); if (c.frame) { frameOver(s, c, c.frame.z, c.frame.x, c.floor, c.frame.h); s.box([0, c.frame.h + 0.05, 0], [0.9, 0.05, 2 * Math.max(...c.frame.z) + 0.3]); }
    if (c.lid) s.paint(C.iron).turned([0, c.tank.h[1] - 0.02, c.lid], [0, 1, 0], [[0.28, 0], [0.28, 0.1]], 14, 1);
    for (const e of [1, -1]) { handwheel(s, 0.45, e * (c.dashes.nose - 0.35), c.floor, c.dashes.h[1] + 0.12); s.paint(C.iron).tube([-0.95, 0.36, e * (c.dashes.nose - 0.25)], [0.95, 0.36, e * (c.dashes.nose - 0.25)], 0.05, 0.05, 8, 3); }
  },
  ploughCanopy(car, c) { // planks round the driver, a roof on four pairs of posts
    const s = car.body; deck(s, c, c.box);
    tray(s, { x: c.x, z: [-c.box, c.box], h: [c.floor, c.belt], colour: c.paint.mid, inner: c.paint.inside, ribs: 0.45 });
    for (const z of c.posts) for (const x of [1, -1]) s.paint(c.paint.frame).box([x * (c.x - 0.06), (c.belt + c.eave) / 2, z], [0.07, c.eave - c.belt, 0.07]);
    const k = new Car(), r = { from: c.roof - 0.02, nose: c.roof, half: c.x, shape: 'facet' }; roof(k, c, [[c.x, c.roof], [-c.x, c.roof]], r.from, { ceiling: true }); car.add(k); car.add(k, -1);
    plough(s, c.plough);
  },
  ploughCab(car, c) { // a planked cab with ploughs before both ends
    saloon(car, c); plough(car.body, c.plough);
    const s = car.body, n = Math.round(2 * c.front.from / 0.28); // the planks' joints
    for (const x of [1, -1]) for (let i = 1; i < n; i++) s.paint(c.paint.line).box([x * (c.x + 0.001), (c.bottom + c.belt) / 2, -c.front.from + i * 0.28], [0.006, c.belt - c.bottom - 0.05, 0.012]);
  },
  goods(car, c) { // low sides, a collector on a portal
    const s = car.body; deck(s, c, c.dashes.from); tray(s, { ...c.tray, x: c.x, colour: c.paint.mid, ribs: 0.62 }); dash(s, c, c.dashes);
    frameOver(s, c, [0], 0.5, c.floor, c.portal); s.box([0, c.portal + 0.05, 0], [0.9, 0.05, 0.9]);
    for (const e of [1, -1]) handwheel(s, 0.45, e * (c.dashes.nose - 0.3), c.floor, c.dashes.h[1] + 0.12);
  },
  tipper(car, c) { // a body that tips over the side between two cabs
    const s = car.body; deck(s, c, c.cab[1] - 0.05);
    for (const [y, x] of [[c.floor + 0.08, 0.5], [c.floor + 0.2, 0.35]]) s.paint(C.iron).box([0, y, 0], [2 * x, 0.1, 2 * c.tray.z[1]]);
    tray(s, { ...c.tray, x: c.x, colour: c.paint.mid, ribs: 0.72 });
    for (const turn of [1, -1]) {
      const k = new Car(), [z0, z1] = c.cab, X = c.x, e = { from: z1 - 0.25, nose: z1, half: 0, shape: 'round', facets: 4 }, t = k.body, P = plan(e, X, z1, 7);
      strip(t.paint(c.paint.mid), P, c.bottom, c.belt); strip(t.paint(c.paint.trim), grown(P, 0.012), c.belt - 0.03, c.belt + 0.02);
      const F = plan(e, X, z1, 4); for (let i = 0; i + 1 < F.length; i++) { const w = wall(F[i], F[i + 1]); clad(k, w, [[c.belt, c.eave, c.paint.top]], [{ kind: 'w', u: [0.04, w.l - 0.04], h: [c.sill, c.top] }], c.paint, c.paint.inside); }
      strip(t.paint(c.paint.inside), [...grown(P, -0.04)].reverse(), c.floor, c.belt); level(t.paint(C.board), [[X, z0], ...P, [-X, z0]], c.floor, true);
      for (const x of [X, -X]) { const w = x > 0 ? wall([X, c.door[1]], [X, e.from]) : wall([-X, e.from], [-X, c.door[1]]); clad(k, w, [[c.bottom, c.belt, c.paint.mid], [c.belt, c.eave, c.paint.top]], [{ kind: 'w', u: [0.03, w.l - 0.03], h: [c.sill, c.top] }], c.paint, c.paint.inside); t.paint(c.paint.mid).box([x * 0.98, (c.floor + c.eave) / 2, z0 + 0.03], [0.06, c.eave - c.floor, 0.06]); }
      const w = wall([-X, z0], [X, z0]); both(t.paint(c.paint.mid), w, 0, w.l, c.floor, c.eave - 0.02); // the wall towards the load
      // its roof, from the wall to the nose
      const R = grown(P, 0.07), o = R[0][0], q = [[o, z0], ...R, [-o, z0]], ys = (f) => c.eave + 0.05 + (c.crown - c.eave - 0.05) * (1 - (1 - f) ** 2);
      strip(t.paint(c.paint.trim), q, c.eave, c.eave + 0.05); level(t.paint(c.paint.top), q, c.eave, false); sheet(t.paint(c.paint.roof), [0, 0.15, 0.4, 0.7, 1].map((f) => q.map(([x, z]) => [x * (1 - f), ys(f), Math.min(z, z1 - 0.8) + (z - Math.min(z, z1 - 0.8)) * (1 - f)])));
      t.paint(c.paint.trim).fan([[o, c.eave, z0], [-o, c.eave, z0], ...[0, 0.15, 0.4, 0.7, 1].map((f) => [-o * (1 - f), ys(f), z0]), ...[0.7, 0.4, 0.15, 0].map((f) => [o * (1 - f), ys(f), z0])]);
      if (c.lamp) { t.paint(C.brass).turned([0, c.lamp, z1 - 0.02], [0, 0, 1], [[0.14, 0], [0.15, 0.1]], 14, 0); t.paint(C.lens).disc([0, c.lamp, z1 + 0.075], [0, 0, 1], 0.146, 14); }
      car.add(k, turn);
    }
    s.paint(C.iron).box([0, c.beam, 0], [0.5, 0.1, 2 * c.cab[0] + 0.3]); for (const x of [-0.25, 0.25]) s.box([x, c.beam - 0.08, 0], [0.05, 0.1, 2 * c.cab[0]]);
  },
  flat(car, c) { // low sides on a flat frame, a brake column
    const s = car.body; tray(s, { ...c.tray, x: c.x, colour: c.paint.mid, ribs: 0.8 }); handwheel(s, 0.5, c.brake, c.floor, c.column); s.paint(C.iron).box([0, c.floor - 0.06, 0], [2 * c.x, 0.1, 2 * c.ends]);
  },
  tipTrailer(car, c) {
    const s = car.body, [p0, p1] = c.platform; s.paint(C.iron).box([0, c.floor - 0.06, 0], [2 * c.x - 0.3, 0.12, 2 * c.ends]);
    for (const z of c.saddles) s.box([0, (c.floor + c.tray.h[0]) / 2, z], [1.0, c.tray.h[0] - c.floor, 0.14]);
    tray(s, { ...c.tray, x: c.x, colour: c.paint.mid, ribs: 0.66 });
    s.paint(C.board).box([0, c.floor, (p0 + p1) / 2], [2 * c.x - 0.1, 0.06, p1 - p0]); for (const x of [-0.8, 0.8]) s.paint(C.iron).tube([x, c.floor, p0 + 0.05], [x, c.column - 0.05, p0 + 0.05], 0.02, 0.02, 6); s.tube([-0.8, c.column - 0.05, p0 + 0.05], [0.8, c.column - 0.05, p0 + 0.05], 0.02, 0.02, 6);
    handwheel(s, 0.4, p0 + 0.12, c.floor, c.column); if (c.saddles.length) handwheel(s, -0.4, p1 - 0.15, c.floor, c.column);
  },
  van(car, c) { // a light trailer on spoked wheels: a box or a gabled one, a seat and a footboard before it
    const s = car.body, [z0, z1] = c.box, X = c.x, w = [wall([X, z0], [X, z1]), wall([X, z1], [-X, z1]), wall([-X, z1], [-X, z0]), wall([-X, z0], [X, z0])];
    s.paint(c.paint.frame).box([0, c.floor - 0.06, (z0 + c.step) / 2], [1.3, 0.08, c.step - z0]); level(s.paint(c.paint.frame), [[X, z0], [X, z1], [-X, z1], [-X, z0]], c.floor, false);
    for (const q of w) { rect(s.paint(c.paint.mid), q, 0, q.l, c.floor, c.eave); for (const u of [0.02, q.l / 2, q.l - 0.02]) rect(s.paint(c.paint.frame), q, Math.max(0, u - 0.03), Math.min(q.l, u + 0.03), c.floor, c.eave, 0.012); for (const h of [c.floor + 0.03, c.eave - 0.03]) rect(s, q, 0, q.l, h - 0.03, h + 0.03, 0.014); }
    const o = X + (c.over ?? 0.03), n = c.gable ? 1 : 6, arc = Array.from({ length: 2 * n + 1 }, (_, i) => { const f = 1 - i / n; return [o * f, c.gable ? c.crown - (c.crown - c.eave) * Math.abs(f) : c.eave + (c.crown - c.eave) * (1 - f * f)]; });
    for (let i = 0; i + 1 < arc.length; i++) { const [a, b] = [arc[i], arc[i + 1]]; s.paint(c.paint.roof).quad([a[0], a[1], z1 + 0.03], [a[0], a[1], z0 - 0.03], [b[0], b[1], z0 - 0.03], [b[0], b[1], z1 + 0.03]); }
    for (const [z, e] of [[z1 + 0.03, 1], [z0 - 0.03, -1]]) s.paint(c.paint.frame).fan(e > 0 ? arc.map(([x, y]) => [x, y, z]) : [...arc].reverse().map(([x, y]) => [x, y, z]));
    if (c.sign) for (const x of [-1, 1]) { const q = x > 0 ? wall([0.02, z0], [0.02, z1]) : wall([-0.02, z1], [-0.02, z0]); rect(s.paint(c.paint.top), q, 0, q.l, c.crown - 0.02, c.sign); }
    // the seat, the footboard bent up before the feet
    s.paint(C.board).box([0, c.seat, z1 + 0.28], [2 * X * 0.8, 0.05, 0.4]).box([0, c.seat + 0.28, z1 + 0.09], [2 * X * 0.8, 0.3, 0.04]); for (const x of [-0.5, 0.5]) s.paint(C.iron).box([x, (c.seat + c.floor) / 2, z1 + 0.28], [0.04, c.seat - c.floor, 0.3]);
    s.paint(c.paint.mid).box([0, c.floor - 0.02, (z1 + c.step) / 2], [2 * X - 0.1, 0.04, c.step - z1]); const f = wall([X - 0.05, c.step], [-X + 0.05, c.step]); both(s, f, 0, f.l, c.floor - 0.04, c.shield);
    for (const z of c.wheels.z) spoked(s, z, c.wheels.d / 2, c.wheels.x); s.paint(C.iron).tube([0, c.floor - 0.12, c.step - 0.2], [0, 0.42, c.nose], 0.03, 0.03, 6).box([0, 0.42, c.nose - 0.05], [0.12, 0.1, 0.12]);
  },
  transformer(car, c) { // a flat frame with rails at its ends and two beams across for the load
    const s = car.body; s.paint(c.paint.mid).box([0, c.floor - 0.1, 0], [2 * c.x, 0.2, 2 * c.ends]); s.paint(C.board).box([0, c.floor + 0.02, 0], [2 * c.x - 0.1, 0.05, 2 * c.ends - 0.1]);
    for (const e of [1, -1]) { for (const x of [-c.x + 0.05, 0, c.x - 0.05]) s.paint(C.iron).tube([x, c.floor, e * (c.ends - 0.05)], [x, c.rail, e * (c.ends - 0.05)], 0.022, 0.022, 6); for (const h of [c.rail, (c.rail + c.floor) / 2]) s.tube([-c.x + 0.05, h, e * (c.ends - 0.05)], [c.x - 0.05, h, e * (c.ends - 0.05)], 0.022, 0.022, 6); }
    for (const z of c.beams) s.paint(C.iron).box([0, c.floor + 0.14, z], [c.beam, 0.2, 0.22]).box([0, c.floor + 0.25, z], [c.beam, 0.03, 0.3]);
    s.box([0, c.floor + 0.12, 0], [0.12, 0.12, c.beams[1] - c.beams[0]]); handwheel(s, 0.55, -c.ends + 0.2, c.floor, c.rail + 0.15);
  },
};

const SHAPES = new Map();
// a car's two geometries, made when first asked for
export function shape(id) {
  if (!SHAPES.has(id)) {
    const c = CARS[id], car = new Car();
    if (c.build === 'open') openCar(car, c); else if (c.build) WORKS[c.build](car, c); else saloon(car, c);
    if (c.axles) gear(car.body, c);
    if (c.coupler) couplers(car.body, c.coupler);
    if (c.collector) collector(car.body, c.collector);
    fit(car.body, c);
    SHAPES.set(id, { body: car.body.geometry(`museum:${id}/body`), glass: car.glass.pos.length ? car.glass.geometry(`museum:${id}/glass`) : null });
  }
  return SHAPES.get(id);
}
export function makeCar(id) {
  const g = shape(id), group = new THREE.Group(); group.name = `museum:${id}`;
  group.add(new THREE.Mesh(g.body, new THREE.MeshLambertMaterial({ vertexColors: true })));
  if (g.glass) group.add(new THREE.Mesh(g.glass, new THREE.MeshLambertMaterial({ color: 0x20272b })));
  return group;
}
export { CARS };
