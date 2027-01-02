// SPDX-License-Identifier: AGPL-3.0-or-later
// Prague's street lamps (#1089), each built in code from the dimensions in docs/research/street-lamps.md: the swan-neck
// lamp, the one with a level arm, the historic lantern, the park and platform lamp, and the heads that stand on an
// overhead-line mast (one, two or four luminaires, or the lantern), and the luminaire hung on a wire across the street.
// Fetched and drawn with ?gfx=lamps, after dark without it too (src/tileObjects.js standLamps, src/daylight.js), and by tools/street_lamps.py.
//
// A part is one geometry at two levels, near and far, drawn as instances of one material. A lamp stands on y 0, its arm
// along +x; a head stands on y 0 at its mast's top. Which type stands where, which way it turns and which mast it hangs
// on are the records' (tools/lamp_types.py), never decided here.
import * as THREE from 'three';
import { ShineSolid, uLit } from './shine.js';
import { GLOW, lampMaterial } from './lampMaterials.js';
export { GLOW, uLit as lampLevel, lampMaterial };

// m; each with its source in docs/research/street-lamps.md, which tools/test_street_lamps.py reads against the geometry
export const DIM = {
  column: [[0.159, 5.2], [0.133, 9.2]], // the tubes from the foot up: [diameter, the height each ends at]
  foot: [0.42, 0.34, 0.95],             // the cast shell round the foot: its width below and under the dome, its height
  armPipe: 0.060,
  crookCrest: 10.5, crookReach: 2.0,    // the pipe's axis at its highest; the luminaire's end out from the column
  levelTop: 10.3, levelReach: 2.6, levelStub: 0.85, // (the thicker piece by the column)
  luminaire: [0.75, 0.30, 0.17], bowl: 0.10, // length, width, depth of the shell; the clear bowl under it
  headCrest: 2.2, headReach: 2.0,       // over the mast's top, out from its axis
  socket: 1.6,                          // a head's pipe goes this far down inside its mast (a lower mast shows it)
  twinCrest: [2.0, 1.3], twinReach: 1.6, twinSpread: 35, // the arms' degrees either side of the way across the road
  quadCrest: [2.6, 1.7], quadReach: [2.8, 1.6], quadSpread: 40,
  lantern: [[0.33, 4.6], [0.24, 8.5], [0.14, 11.0]], lanternTop: 11.5, // the stepped mast, and its finial's tip
  lanternOut: 0.92, lanternCrest: 11.0, globe: 0.46, globeAt: 9.3,     // the scroll bracket; the glass and its middle
  park: [[0.114, 3.2], [0.076, 5.2]], parkTop: 5.3, parkFoot: [0.36, 0.26, 0.80], parkBox: [0.42, 0.24, 0.16],
  // hung on a wire across the street: its seal's height over it; the housing over the seal, the seal and the bowl's bottom,
  // each across the street, along it and high; the bar on the wire: its length, thickness and axis over the seal; how much
  // higher the wire's ends are
  spanHigh: 8.5, spanBox: [0.45, 0.31, 0.15], spanRim: [0.48, 0.34, 0.025], spanBowl: [0.36, 0.22, 0.12], spanBar: [0.36, 0.036, 0.26], spanSag: 0.3,
  // the Christmas figures (src/xmasModels.js): their lowest and highest point over the pavement, how far out from the mast
  star: [5.5, 8.2, 1.25], comet: [3.55, 6.05, 1.9], angel: [4.5, 6.7, 2.3], girl: [4.6, 7.0, 1.5], bell: [3.05, 5.35, 1.75],
  tree: [3.65, 6.25, 1.55], gift: [4.7, 7.1, 1.5], reindeer: [4.35, 6.7, 2.1], snowman: [3.9, 6.45, 2.0], nicholas: [4.2, 6.6, 1.35],
  church: [4.5, 7.1, 1.7], carp: [4.2, 6.55, 1.3], ribbon: [3.0, 5.95, 1.1], wave: [3.0, 5.95, 1.1], sheaf: [3.6, 6.8, 1.15],
  fountain: [3.95, 5.85, 1.35], arc: [4.3, 7.15, 1.1], trio: [3.55, 5.3, 0.85], band: [3.5, 5.8, 1.05],
  kite: [3.1, 5.8, 1.0], butterfly: [4.5, 7.2, 1.05], // (these two as far out on the mast's other side)
};

// the instances' colours
export const PAINTS = { grey: 0xa3a8aa, green: 0x3f5a4c, black: 0x2f3234, light: 0xc3c8c9 };
// the lights' kinds: the glow round one, its colour and width (m), and what it throws on the street (src/nightLight.js)
const KINDS = {
  lamp: { colour: GLOW, size: 3.2, power: 1.25 },
  led: { colour: 0xe7eeff, size: 2.4, power: 1.1 },
  // (a Christmas figure's rope and the whole of it, by its light: src/xmasModels.js LIGHTS)
  ...Object.fromEntries([['', 0xffc850, 0xffd070], ['Cream', 0xffeccc, 0xffecd0], ['White', 0xd4e2ff, 0xdce8ff], ['Blue', 0x3c5cff, 0x5070ff]].flatMap(([k, rope, all]) =>
    [[`rope${k}`, { colour: rope, size: 0.7 }], [`figure${k}`, { colour: all, size: 4.5, power: 0.22, glow: 0.2 }]])),
};
const UNDER = 6; // m: a light under a roof is reckoned from ground so much lower (LampField.cast)
export const ROPE = 170, CREAM = 115, COLD = 85, BLUE = 45; // (the fourth byte of a face that shines gold, warm white, cold white or blue; a luminaire's is 255)
const WHITE = 0xffffff, SHELL = 0x3b3f41, BOWL = 0xc9cdcc, GLOBE = 0xd9dad4, CONCRETE = 0xb4b2ab, CAST = 0xb8bbba;
const RAD = Math.PI / 180;

// a hull's section [x, half width, bottom, top]: its corners, the underside's two first
const corners = ([x, w, a, b]) => [[x, a, -w], [x, a, w], [x, b, w * 0.72], [x, b, -w * 0.72]];

// a solid whose faces may shine, with where their lights are
export class LampSolid extends ShineSolid {
  constructor() { super(); this.lights = []; }

  // faces added by `draw` shine at night, with a glow round `at`: [x, y, z, its kind], or a list of them
  shining(at, draw, shines = 255) { this.shine(shines, draw).lights.push(...(at.length && !Array.isArray(at[0]) ? [at] : at)); return this; }

  // another solid's faces, turned `deg` about y and moved
  add(o, deg = 0, at = [0, 0, 0]) {
    const c = Math.cos(deg * RAD), s = Math.sin(deg * RAD), i0 = this.pos.length / 3;
    const put = (to, a, d) => { for (let i = 0; i < a.length; i += 3) to.push(c * a[i] + s * a[i + 2] + d[0], a[i + 1] + d[1], c * a[i + 2] - s * a[i] + d[2]); };
    put(this.pos, o.pos, at); put(this.nor, o.nor, [0, 0, 0]);
    this.col.push(...o.col); this.lit.push(...o.lit);
    for (const i of o.idx) this.idx.push(i0 + i);
    for (const [x, y, z, ...kind] of o.lights) this.lights.push([c * x + s * z + at[0], y + at[1], c * z - s * x + at[2], ...kind]);
    return this;
  }

  // a four-sided body along x through sections [x, half width, bottom, top]; the ends closed
  hull(sections, under = true) {
    const Q = sections.map(corners);
    for (let i = 0; i + 1 < Q.length; i++) for (let j = under ? 0 : 1; j < 4; j++) { const k = (j + 1) % 4; this.quad(Q[i][j], Q[i + 1][j], Q[i + 1][k], Q[i][k]); }
    const e = Q.at(-1);
    this.quad(Q[0][0], Q[0][1], Q[0][2], Q[0][3]);
    return this.quad(e[3], e[2], e[1], e[0]);
  }

  // the far level's luminaire: one length of hull, its underside shining from the share `f` of it outwards
  farHead(a, b, f, at) {
    const A = corners(a), B = corners(b), [m, n] = [0, 1].map((j) => A[j].map((v, i) => v + (B[j][i] - v) * f));
    this.hull([a, b], false).quad(A[0], m, n, A[1]);
    return this.shining(at, () => this.paint(BOWL).quad(m, B[0], B[1], n));
  }

  // a pipe with both ends closed (src/solids.js leaves them open), for one that ends in the air
  rod(line, r, n) {
    const i0 = this.pos.length / 3, at = (i) => this.pos.slice(3 * i, 3 * i + 3), all = Array.from({ length: n }, (_, j) => j);
    this.pipe(line, r, n);
    const i1 = this.pos.length / 3 - n - 1, a = all.map((j) => at(i0 + n - 1 - j)), b = all.map((j) => at(i1 + j));
    return this.fan(a).fan(b);
  }

  geometry(name) {
    const g = super.geometry(name);
    g.userData.lights = this.lights;
    return g;
  }
}

const UP = [0, 1, 0], sides = (far) => (far ? 3 : 8);

// stepped tubes from y0 up, a short cone at each step
function tubes(s, steps, y0, far) {
  const p = [[steps[0][0] / 2, y0]];
  steps.forEach(([d, top], i) => { const next = steps[i + 1]; p.push([d / 2, next ? top - 0.05 : top]); if (next) p.push([next[0] / 2, top + 0.05]); });
  // (far: one tapered tube)
  return s.paint(WHITE).turned([0, 0, 0], UP, far ? [p[0], p.at(-1)] : p, sides(far), 1);
}

// the shell round the foot, closing on a column `d` thick
function foot(s, [wide, under, h], d, colour, far) {
  s.paint(colour);
  if (far) return s.tube([0, 0, 0], [0, h, 0], wide / 2, d / 2, 3, 0);
  return s.turned([0, 0, 0], UP, [[wide / 2, 0], [under / 2, h - 0.14], [under * 0.38, h - 0.03], [d / 2, h]], 8, 0);
}

// a pipe from (0, y0) up, over a quarter of an ellipse rx wide and ry high to `crest`, and on to x, `drop` lower
function bend(y0, crest, rx, ry, x, drop = 0, far = false) {
  const n = far ? 1 : 5, out = [[0, y0]];
  for (let i = y0 < crest - ry - 1e-6 ? 0 : 1; i <= n; i++) { const f = i / n * Math.PI / 2; out.push([rx * (1 - Math.cos(f)), crest - ry + ry * Math.sin(f)]); }
  if (x > rx + 1e-6) out.push([x, crest - drop]);
  return out;
}

// the luminaire along +x, its neck at (x, y): a dark shell, wider and deeper outwards, the clear bowl under its outer half
function luminaire(s, x, y, far) {
  const [l, w, d] = DIM.luminaire, b = DIM.bowl;
  const y1 = y - d * 0.4, x0 = x + l * 0.44, x1 = x + l * 0.9, W = w * 0.42, at = [(x0 + x1) / 2, y1 - b / 2, 0];
  s.paint(SHELL);
  if (far) return s.farHead([x, w * 0.4, y1, d * 0.6 + y], [x + l, w * 0.5, y1, d * 0.4 + y], 0.44, at);
  s.hull([[x, 0.05, y - 0.045, y + 0.045], [x + l * 0.42, w / 2, y - d * 0.4, y + d * 0.6], [x + l * 0.86, w / 2, y - d * 0.4, y + d * 0.5], [x + l, w * 0.3, y - d * 0.3, y + d * 0.2]]);
  return s.shining(at, () => s.paint(BOWL).hull([[x0, W * 0.8, y1 - b * 0.6, y1 + 0.005], [(x0 + x1) / 2, W, y1 - b, y1 + 0.005], [x1, W * 0.7, y1 - b * 0.7, y1 + 0.005]]));
}

// an arm with its luminaire: the pipe from y0 up to `crest` and out, the luminaire's far end at `reach`
function arm(y0, crest, reach, rx, ry, far, drop = 0) {
  const s = new LampSolid(), x = reach - DIM.luminaire[0];
  const line = bend(y0, crest, rx, ry, x + 0.02, drop, far);
  s.paint(WHITE).pipe(line, DIM.armPipe / 2, far ? 3 : 6);
  return luminaire(s, x, crest - drop, far);
}

function crook(far) {
  const s = new LampSolid(), top = DIM.column.at(-1)[1];
  tubes(s, DIM.column, far ? 0 : DIM.foot[2] - 0.05, far);
  foot(s, DIM.foot, DIM.column[0][0], WHITE, far);
  return s.add(arm(top - 0.05, DIM.crookCrest, DIM.crookReach, 0.95, 1.0, far));
}

function level(far) {
  const s = new LampSolid(), [l] = DIM.luminaire, x = DIM.levelReach - l, y = DIM.levelTop - 0.05, r = DIM.armPipe / 2;
  tubes(s, [DIM.column[0], [DIM.column[1][0], DIM.levelTop]], far ? 0 : DIM.foot[2] - 0.05, far);
  foot(s, DIM.foot, DIM.column[0][0], WHITE, far);
  s.paint(WHITE).tube([0, y, 0], [x + 0.02, y, 0], r, r, far ? 3 : 6, 0);
  if (!far) s.box([DIM.levelStub / 2, y, 0], [DIM.levelStub, 0.10, 0.08], 'x-');
  return luminaire(s, x, y, far);
}

const head = (far) => new LampSolid().add(arm(-DIM.socket, DIM.headCrest, DIM.headReach, 0.95, 0.9, far));

function twin(far) {
  const s = new LampSolid();
  DIM.twinCrest.forEach((y, i) => s.add(arm(i ? 0.2 : -DIM.socket, y, DIM.twinReach, 0.7, 0.75, far), DIM.twinSpread * (i ? -1 : 1)));
  return s;
}

function quad(far) {
  const s = new LampSolid(), a = DIM.quadSpread;
  DIM.quadCrest.forEach((y, i) => { for (const k of [-1, 1]) s.add(arm(k > 0 && !i ? -DIM.socket : 0, y, DIM.quadReach[i], i ? 0.75 : 1.7, i ? 0.8 : 1.8, far), k * a); });
  if (!far) { // (the bar that ties the two long arms)
    const x = DIM.quadReach[0] - 1.05, y = DIM.quadCrest[0] - 0.02, c = Math.cos(a * RAD) * x, z = Math.sin(a * RAD) * x;
    s.paint(WHITE).tube([c, y, z], [c, y, -z], 0.018, 0.018, 4, 0);
  }
  return s;
}

// the lantern above `y0` of its mast: the scroll bracket, the hanging lamp, the finial; `mast` its top tube too
function scroll(far) {
  const s = new LampSolid(), out = DIM.lanternOut, g = DIM.globe / 2, y = DIM.globeAt, crest = DIM.lanternCrest, n = far ? 4 : 8, top = DIM.lantern.at(-1);
  if (!far) {
    s.paint(WHITE).turned([0, 0, 0], UP, [[top[0] / 2, top[1] - 0.08], [0.13, top[1]], [0.05, top[1] + 0.1], [0.06, top[1] + 0.2], [0.01, DIM.lanternTop]], 6, 1);
    const rx = (out - 0.24) / 2, line = [[0.24, y - 0.1], [0.24, crest - rx * 1.4]];
    for (let i = 1; i <= 8; i++) { const f = Math.PI - i / 8 * Math.PI * 1.02; line.push([0.24 + rx + rx * Math.cos(f), crest - rx * 1.4 + rx * 1.4 * Math.sin(f)]); }
    s.rod(line, 0.028, 5);
    // (the scroll inside the bow, as one flat curl of iron)
    const curl = Array.from({ length: 9 }, (_, i) => { const f = i / 8 * Math.PI * 1.7, r = 0.20 - 0.013 * i; return [0.24 + rx + r * Math.cos(f), crest - 0.42 + r * Math.sin(f)]; });
    s.rod(curl.reverse(), 0.014, 4);
    s.box([0.13, y - 0.02, 0], [0.26, 0.05, 0.05], 'x-').box([0.13, crest - rx * 1.4 - 0.25, 0], [0.26, 0.04, 0.04], 'x-');
  } else {
    s.paint(WHITE).rod([[0, crest - 0.5], [out * 0.55, crest], [out, y + 0.5]], 0.035, 3);
  }
  s.paint(0x9a9a9a);
  const cap = y + g * 0.75;
  if (far) s.tube([out, cap, 0], [out, y + 0.95, 0], 0.12, 0, 4, 0);
  else s.turned([out, 0, 0], UP, [[0.15, cap], [0.17, cap + 0.12], [0.09, cap + 0.18], [0.10, cap + 0.55], [0.03, cap + 0.62], [0.025, crest - 0.45]], n, 3);
  return s.shining([out, y, 0], () => {
    s.paint(GLOBE);
    if (far) s.tube([out, y - g, 0], [out, y, 0], 0, g, 4, 0).tube([out, y, 0], [out, cap, 0], g, 0.12, 4, 0);
    else s.turned([out, 0, 0], UP, [[0, y - g], [g * 0.62, y - g * 0.8], [g, y - g * 0.1], [g * 0.92, y + g * 0.4], [0.15, cap]], n, 0);
  });
}

function lantern(far) {
  const s = new LampSolid();
  tubes(s, DIM.lantern, 0, far);
  if (!far) for (const y of [0.6, 3.0, 6.2]) s.turned([0, 0, 0], UP, [[0.19, y], [0.19, y + 0.06]], 8, 3);
  return s.add(scroll(far));
}

// (on a mast of 8.5 m the lantern's own mast goes on from there: its top tube, the same height over the street)
function lanternHead(far) {
  const s = new LampSolid(), y = DIM.lantern[1][1], [d, top] = DIM.lantern[2], n = sides(far);
  s.paint(WHITE).tube([0, y - DIM.socket, 0], [0, top, 0], d / 2, d / 2, n, far ? 1 : 0); // (near: the finial's foot closes it)
  s.add(scroll(far));
  return new LampSolid().add(s, 0, [0, -y, 0]);
}

function park(far) {
  const s = new LampSolid(), [l, w, h] = DIM.parkBox, T = DIM.parkTop, x0 = -0.1, x1 = x0 + l * 0.5, x2 = x0 + l;
  tubes(s, DIM.park, far ? 0 : DIM.parkFoot[2] - 0.05, far);
  foot(s, DIM.parkFoot, DIM.park[0][0], CONCRETE, far);
  // (a box over the post, its lid going on over the bowl)
  s.paint(CAST);
  const at = [(x1 + x2) / 2, T - h * 0.8, 0];
  if (far) return s.farHead([x0, w / 2, T - h * 0.8, T], [x2, w / 2, T - h * 0.4, T - 0.02], 0.3, at);
  s.hull([[x0, w / 2, T - h, T], [x1, w / 2, T - h, T], [x2, w * 0.4, T - h * 0.4, T - 0.03]]);
  return s.shining(at, () => s.paint(BOWL).hull([[x1 + 0.005, w * 0.46, T - h * 0.98, T - h * 0.6], [x2 - 0.03, w * 0.34, T - h * 0.62, T - h * 0.35]]));
}

// A luminaire on a wire, its long side along the wire (+x): a grey housing with rounded shoulders, a dark seal, a tapered
// glass bowl under it; a neck and a bar on top, which holds the wire
function span(far) {
  const s = new LampSolid(), y = DIM.spanHigh, [l, w, h] = DIM.spanBox, [rl, rw, rh] = DIM.spanRim, [bl, bw, bh] = DIM.spanBowl, [cl, d, up] = DIM.spanBar;
  const x = l / 2, r = d / 2, b0 = y - rh, b1 = b0 - bh, at = [0, (b0 + b1) / 2, 0];
  const ring = (a, b, c) => [[a / 2, c, b / 2], [a / 2, c, -b / 2], [-a / 2, c, -b / 2], [-a / 2, c, b / 2]];
  const T = far ? ring(l, w, b0) : ring(rl * 0.94, rw * 0.94, b0), B = ring(bl, bw, b1);
  s.paint(WHITE);
  if (far) s.box([0, y + h / 2 - rh / 2, 0], [l, h + rh, w], 'y-').box([0, y + (h + up + r) / 2, 0], [0.08, up + r - h, 0.05], 'y-');
  else {
    s.hull([[-x, w * 0.46, y, y + h * 0.7], [-x * 0.82, w / 2, y, y + h], [x * 0.82, w / 2, y, y + h], [x, w * 0.46, y, y + h * 0.7]], false);
    s.turned([0, y, 0], UP, [[0.075, h], [0.075, h + 0.03], [0.03, h + 0.035], [0.03, up]], 6, 1).rod([[-cl / 2, y + up], [cl / 2, y + up]], r, 6);
    s.paint(SHELL).box([0, y - rh / 2, 0], [rl, rh, rw]);
    s.paint(CAST);
    for (const k of [-1, 1]) for (const e of [-1, 1]) s.box([e * l * 0.25, y + 0.025, k * (w / 2 + 0.006)], [0.05, 0.04, 0.02], k > 0 ? 'z-' : 'z+');
  }
  return s.shining(at, () => { s.paint(BOWL); for (let i = 0; i < 4; i++) { const j = (i + 1) % 4; s.quad(B[i], B[j], T[j], T[i]); } s.quad(B[3], B[2], B[1], B[0]); });
}

// No type: a lamp of a tile whose records name none (built before tools/lamp_types.py) has a place and nothing else, so its
// light stands on a plain post of the common column's height, after dark only
function post(far) {
  const s = new LampSolid(), T = DIM.column.at(-1)[1], n = sides(far);
  tubes(s, DIM.column, 0, far);
  s.paint(SHELL).tube([0, T + 0.05, 0], [0, T + 0.2, 0], 0.27, 0.12, n, 1);
  return s.shining([0, T, 0], () => s.paint(BOWL).tube([0, T - 0.05, 0], [0, T + 0.05, 0], 0.2, 0.27, n, 0));
}

const MAKE = { crook, level, lantern, park, head, twin, quad, 'lantern-head': lanternHead, span };
export const PARTS = Object.keys(MAKE);
MAKE.post = post;
export const HEADS = ['head', 'twin', 'quad', 'lantern-head']; // (they stand on a mast)
export const register = (parts) => Object.assign(MAKE, parts); // (more parts drawn the same way: src/xmasModels.js)
const made = new Map();
export function lampPart(key, lv = 'near') {
  const k = `${key}/${lv}`;
  if (!made.has(k)) made.set(k, MAKE[key](lv === 'far').geometry(`lamp:${k}`));
  return made.get(k);
}

// the glow round a lit luminaire: one set of points for every lamp, added over the picture, no light on what is near
function glowMaterial() {
  const c = document.createElement('canvas'); c.width = c.height = 64;
  const g = c.getContext('2d'), r = g.createRadialGradient(32, 32, 0, 32, 32, 32);
  for (const [at, a] of [[0, 1], [0.12, 0.55], [0.35, 0.16], [1, 0]]) r.addColorStop(at, `rgba(255,255,255,${a})`);
  g.fillStyle = r; g.fillRect(0, 0, 64, 64);
  const m = new THREE.PointsMaterial({ map: new THREE.CanvasTexture(c), vertexColors: true, size: 1, transparent: true, depthWrite: false, blending: THREE.AdditiveBlending, fog: false });
  m.onBeforeCompile = (s) => { s.vertexShader = s.vertexShader.replace('uniform float size;', 'uniform float size;\nattribute float wide;').replace('gl_PointSize = size;', 'gl_PointSize = size * wide;'); };
  m.customProgramCacheKey = () => 'lamp-glow';
  return m;
}

const MAST = 8.5;          // m: an overhead mast's top over its foot (src/supportModels.js DIM.mastHeight)
// m over its foot a head stands on the mast `p` drawn (src/tileOverhead.js: `stood`, how far it stands out of the ground):
// at MAST at least where its pipe reaches down into the mast, else on the top of one that ground high over its track hides
export const headAt = (p) => { const h = p.stood ?? p.top - p.zg; return h < MAST - DIM.socket ? h : Math.max(MAST, h); };
export const SWITCH = 60;  // m from the camera: the near level inside, the far one outside (as src/supportModels.js)
const WIRES = 200;         // m: the lamps' wires over the street are drawn inside, a line a pixel wide
const POWER = { park: 0.6, twin: 0.7, quad: 0.7, span: 0.8 }; // (a lamp's light on the street, of the common one's)
// a lamp left out of a roadway whose light is kept (`light`: tools/lamp_wires.py, the maintainer on 28 December 2026): nobody has
// seen it at its point, so nothing is drawn, no glow either, and the light of a hung lamp falls from over the point, the middle
// of that lamp's bowl high
const UNSEEN = DIM.spanHigh - DIM.spanRim[2] - DIM.spanBowl[2] / 2;
export const REACH = 500;  // m: no lamp's body beyond (its column of 0.16 m is a third of a pixel at 1080p)
const PAINT = { crook: 'grey', level: 'green', lantern: 'green', park: 'light', head: 'grey', twin: 'light', quad: 'grey', 'lantern-head': 'green', span: 'grey' };
const _c = new THREE.Color(), _q = new THREE.Quaternion(), _m = new THREE.Matrix4(), _v = new THREE.Vector3(), ONE = new THREE.Vector3(1, 1, 1), Y = new THREE.Vector3(0, 1, 0);

// the part a record is drawn with, or null: `lamp` its type, with a paint of its own after a colon (`crook:green`), `mast`
// where it stands on an overhead mast. One hung on a wire (`span`) needs its `wire`: [x, y, x, y] of the ends, then the share of
// the length at which each of its lamps hangs (tools/lamp_wires.py). `none` and `light` have none: no lamp is drawn
export const partOf = (r) => {
  if (r.lamp === 'span' && !r.wire) return null;
  const t = r.lamp?.split(':')[0], k = r.mast ? { crook: 'head', level: 'head', park: 'head', lantern: 'lantern-head' }[t] ?? t : t;
  return MAKE[k] ? k : null;
};
const paintOf = (r, part) => r.paint ?? PAINTS[r.mast ? PAINT[part] : r.lamp.split(':')[1] ?? PAINT[part]];

// The lamps of the tiles held, drawn as one mesh a part and level for the whole page (a mesh a tile, part and level was
// 5 to 9 draw calls a tile): refilled when a tile comes or goes and when the camera has moved a tenth of SWITCH.
export class LampField {
  // `days`: drawn by day too, not after dark only
  constructor(group, { days = true, bridgeDays = true } = {}) {
    Object.assign(this, { group, days, bridgeDays, level: 0, standing: false, light: null, tiles: new Map(), roofs: new Map(), meshes: new Map(), wires: null, at: null, dirty: false });
    this.drawn = { near: 0, far: 0, glow: 0, roofs: 0, unseen: 0, wires: 0, triangles: 0, calls: 0, refills: 0, ms: 0 };
    uLit.value = 0;
  }

  // how far the lamps are up, 0 (by day) to 1; `light`: the picture of their light on the street (src/nightLight.js NightLight)
  shine(level, light = this.light) {
    if ((level > 0) !== (this.level > 0) || light !== this.light) this.dirty = true;
    Object.assign(this, { level, light });
    uLit.value = level;
    if (this.points) this.points.material.opacity = level;
  }

  // from the first dusk they stand unlit, a new part a frame (`days` false: not by day)
  stand(on) { if (on !== this.standing) { this.standing = on; this.dirty = true; } }

  // what is drawn with a program of its own once they burn, to have it made ahead (src/daylight.js): a lamp's body, its glow
  parts() {
    const body = new THREE.InstancedMesh(lampPart('post', 'far'), lampMaterial(), 1);
    body.instanceColor = new THREE.InstancedBufferAttribute(new Float32Array(3), 3);
    this.glow ??= glowMaterial();
    return [body, new THREE.Points(new THREE.BufferGeometry(), this.glow)];
  }

  // a tile's lamp records (src/features.js `of`), or null when the tile goes; `masts` the overhead masts drawn
  // there by their place (src/tileOverhead.js), for a head on one taller than usual;
  // `figures`: with the Christmas lights the records name
  set(key, records, masts = null, figures = true) {
    if (!records) { if (this.tiles.delete(key)) this.dirty = true; return; }
    const by = new Map(), counts = {}, wires = [], unseen = [];
    for (const r of records) {
      const k = r.lamp && `${r.lamp}/${r.lampBy}`;
      if (k) counts[k] = (counts[k] || 0) + 1;
      if (r.lamp === 'light') { if (r.gz !== undefined) unseen.push(r.x, -r.y, r.gz); continue; } // (its light and no body)
      const part = r.lamp === undefined && r.lampBy === undefined ? 'post' : partOf(r);
      if (!part || r.gz === undefined) continue;
      if (part === 'span') { this._hang(r, by, wires, paintOf(r, part)); continue; }
      const [x, y] = r.mast ?? [r.x, r.y], p = r.mast && masts?.get(`${x},${y}`), z = p ? p.zg + headAt(p) : r.gz + (r.mast ? MAST : 0);
      _q.setFromAxisAngle(Y, ((90 - (r.heading ?? 0)) * Math.PI) / 180);
      _m.compose(_v.set(x, z, -y), _q, ONE);
      const add = (key, hex) => {
        if (!by.has(key)) by.set(key, { m: [], c: [], g: [], day: [] });
        const b = by.get(key);
        if (this.bridgeDays && r.day && key === part) b.day.push(b.g.length);
        b.m.push(..._m.elements); b.c.push(..._c.set(hex).toArray()); b.g.push(p ? p.zg : r.gz);
      };
      add(part, part === 'post' ? PAINTS.grey : paintOf(r, part));
      // (a Christmas figure hangs from the same mast or column, its heights over the ground)
      if (figures && r.xmas && MAKE[r.xmas]) { _m.setPosition(x, p ? p.zg : r.gz, -y); add(r.xmas, WHITE); }
    }
    let x0 = Infinity, x1 = -Infinity, z0 = Infinity, z1 = -Infinity;
    for (const b of by.values()) {
      b.m = new Float32Array(b.m); b.c = new Float32Array(b.c);
      for (let i = 12; i < b.m.length; i += 16) { x0 = Math.min(x0, b.m[i]); x1 = Math.max(x1, b.m[i]); z0 = Math.min(z0, b.m[i + 2]); z1 = Math.max(z1, b.m[i + 2]); }
    }
    for (let i = 0; i < unseen.length; i += 3) { x0 = Math.min(x0, unseen[i]); x1 = Math.max(x1, unseen[i]); z0 = Math.min(z0, unseen[i + 1]); z1 = Math.max(z1, unseen[i + 1]); }
    this.tiles.set(key, { by, counts, wires, unseen, box: [x0, x1, z0, z1] });
    this.dirty = true;
  }

  // the lamps of a wire across the street, over the ground at the record's point, and the wire from house to house
  _hang(r, by, wires, hex) {
    const [ax, ay, bx, by1, ...at] = r.wire, h = r.gz + DIM.spanHigh + DIM.spanBar[2], line = [ax, h + DIM.spanSag, -ay];
    if (!by.has('span')) by.set('span', { m: [], c: [], g: [], day: [] });
    const b = by.get('span');
    _q.setFromAxisAngle(Y, Math.atan2(by1 - ay, bx - ax));
    _c.set(hex);
    for (const t of at) {
      const x = ax + (bx - ax) * t, z = -(ay + (by1 - ay) * t);
      b.m.push(..._m.compose(_v.set(x, r.gz, z), _q, ONE).elements); b.c.push(_c.r, _c.g, _c.b); b.g.push(r.gz);
      line.push(x, h, z);
    }
    line.push(bx, h + DIM.spanSag, -by1);
    wires.push(line);
  }

  // other lights of a tile that fall on the street but are drawn elsewhere, a shelter's under its roof (src/stopModels.js
  // roofLights): [x, z, the ground's height, the light's over it, colour, power] each; null when the tile goes. The
  // picture of the light knows no roof (src/nightLight.js: a lamp lights what stands 7 m high and fades out by 14), so
  // their ground is reckoned UNDER lower: people are lit whole, the house front behind the shelter up to its roof or so
  cast(key, lights) {
    if (!lights?.length) { if (this.roofs.delete(key)) this.dirty = true; return; }
    this.roofs.set(key, lights); this.dirty = true;
  }

  // how many lamps of each type the tiles held have, by the rule that chose it (tools/lamp_types.py)
  counts() {
    const out = {};
    for (const t of this.tiles.values()) for (const [k, n] of Object.entries(t.counts)) out[k] = (out[k] || 0) + n;
    return out;
  }

  // before a draw: `fog` its end (m); by night `renderer` draws the light on the street first
  update(camera, fog, renderer = null) {
    this._fill(camera, fog);
    if (this.level > 0 && renderer) this.light?.update(renderer, camera);
  }

  // the paint of the masts that carry a lamp of `records`, by their place: the lantern's green goes down to the street
  paints(records) {
    return new Map(records.filter((r) => r.mast && partOf(r)).map((r) => [`${r.mast[0]},${r.mast[1]}`, paintOf(r, partOf(r))]));
  }

  _fill(camera, fog) {
    const { x, z } = camera.position;
    if (!this.dirty && this.at && Math.hypot(x - this.at[0], z - this.at[1]) < SWITCH / 10 && this.at[2] === fog) return;
    this.at = [x, z, fog]; this.dirty = false;
    const t0 = performance.now(), lit = this.level > 0, up = lit || this.standing, reach = Math.min(REACH, fog) + SWITCH / 10, fill = new Map(), glow = [], street = [], wires = [];
    let unseen = 0;
    if (up || this.days || this.bridgeDays) for (const t of this.tiles.values()) {
      const [x0, x1, z0, z1] = t.box, all = lit ? fog : reach;
      if (x < x0 - all || x > x1 + all || z < z0 - all || z > z1 + all) continue;
      for (const [part, b] of t.by) if (up || part !== 'post') for (let j = 0, n = up || this.days ? b.g.length : b.day.length; j < n; j++) {
        const i = up || this.days ? j : b.day[j]; // the bridge silhouettes stand even with the street-wide detail off
        const d2 = (b.m[i * 16 + 12] - x) ** 2 + (b.m[i * 16 + 14] - z) ** 2;
        if (d2 < all * all && lit) for (const l of lampPart(part, d2 < SWITCH * SWITCH ? 'near' : 'far').userData.lights) {
          const kind = KINDS[l[3] ?? 'lamp'];
          if (kind.size < 1 && d2 > reach * reach / 4) continue; // (a figure's rope: its own light past 250 m)
          _v.set(l[0], l[1], l[2]).applyMatrix4(_m.fromArray(b.m, i * 16));
          glow.push([_v.x, _v.y, _v.z, kind]);
          if (kind.power && d2 < 250 * 250) street.push([_v.x, _v.z, b.g[i], Math.max(2, _v.y - b.g[i]), kind.colour, kind.power * (POWER[part] ?? 1), d2]);
        }
        if (d2 > reach * reach) continue;
        const k = `${part}/${d2 < SWITCH * SWITCH ? 'near' : 'far'}`;
        let f = fill.get(k);
        if (!f) fill.set(k, f = []);
        f.push(b, i);
      }
      if (up || this.days) for (const w of t.wires) if ((w[3] - x) ** 2 + (w[5] - z) ** 2 < WIRES * WIRES) wires.push(w);
      if (lit) for (let i = 0, u = t.unseen; i < u.length; i += 3) {
        const d2 = (u[i] - x) ** 2 + (u[i + 1] - z) ** 2;
        if (d2 < 250 * 250) { street.push([u[i], u[i + 1], u[i + 2], UNSEEN, KINDS.lamp.colour, KINDS.lamp.power * POWER.span, d2]); unseen++; }
      }
    }
    let roofs = 0;
    if (lit) for (const list of this.roofs.values()) for (const [lx, lz, g, h, colour, power] of list) {
      const d2 = (lx - x) ** 2 + (lz - z) ** 2;
      if (d2 < 250 * 250) { street.push([lx, lz, g - UNDER, h, colour, power, d2]); roofs++; }
    }
    const d = Object.assign(this.drawn, { near: 0, far: 0, glow: glow.length, roofs, unseen, wires: wires.length, triangles: 0, calls: 0 });
    for (const [k, mesh] of this.meshes) if (!fill.has(k)) { mesh.count = 0; mesh.visible = false; }
    let fresh = 0;
    for (const [k, f] of fill) {
      if (!lit && this.standing && !this.meshes.has(k) && fresh++) { this.dirty = true; continue; } // (one new part a frame)
      const n = f.length / 2, mesh = this._mesh(k, n), M = mesh.instanceMatrix, C = mesh.instanceColor;
      for (let j = 0; j < n; j++) {
        const b = f[2 * j], i = f[2 * j + 1];
        for (let q = 0; q < 16; q++) M.array[j * 16 + q] = b.m[i * 16 + q];
        for (let q = 0; q < 3; q++) C.array[j * 3 + q] = b.c[i * 3 + q];
      }
      for (const [a, w] of [[M, 16], [C, 3]]) { a.clearUpdateRanges(); a.addUpdateRange(0, n * w); a.needsUpdate = true; }
      mesh.count = n; mesh.visible = true;
      d[k.endsWith('/near') ? 'near' : 'far'] += n; d.calls++; d.triangles += n * mesh.geometry.index.count / 3;
    }
    this._glow(glow);
    this._wires(wires);
    if (lit) this.light?.set(street.sort((a, b) => a[6] - b[6]));
    d.refills++; d.ms = +(performance.now() - t0).toFixed(2);
  }

  _mesh(k, n) {
    let mesh = this.meshes.get(k);
    if (mesh && mesh.instanceMatrix.count >= n) return mesh;
    if (mesh) { this.group.remove(mesh); mesh.dispose(); }
    mesh = new THREE.InstancedMesh(lampPart(...k.split('/')), lampMaterial(), Math.ceil(n * 1.5) + 8);
    mesh.instanceColor = new THREE.InstancedBufferAttribute(new Float32Array(mesh.instanceMatrix.count * 3), 3);
    mesh.name = `lamp:${k}`;
    mesh.frustumCulled = false; // (they stand all round the camera)
    mesh.userData.part = 'furniture';
    this.group.add(mesh);
    this.group.userData.added?.([mesh]);
    this.meshes.set(k, mesh);
    return mesh;
  }

  // the wires as one set of lines, as the overhead line's ropes (src/tileOverhead.js)
  _wires(lines) {
    const n = lines.reduce((s, w) => s + 2 * (w.length / 3 - 1), 0);
    if (!n) { if (this.wires) this.wires.visible = false; return; }
    if (!this.wires || this.wires.geometry.attributes.position.count < n) {
      if (this.wires) { this.group.remove(this.wires); this.wires.geometry.dispose(); }
      const g = new THREE.BufferGeometry().setAttribute('position', new THREE.BufferAttribute(new Float32Array(Math.ceil(n * 1.5) * 3), 3));
      this.wires = new THREE.LineSegments(g, this.wires?.material ?? new THREE.LineBasicMaterial({ color: 0x222222 }));
      this.wires.name = 'lamp:wires';
      this.wires.frustumCulled = false;
      this.wires.userData.part = 'furniture';
      this.group.add(this.wires);
    }
    const p = this.wires.geometry.attributes.position;
    let at = 0;
    for (const w of lines) for (let i = 0; i + 3 < w.length; i += 3) { p.array.set(w.slice(i, i + 6), at); at += 6; }
    p.needsUpdate = true;
    this.wires.geometry.setDrawRange(0, n);
    this.wires.visible = true;
    this.drawn.calls++;
  }

  _glow(at) {
    if (!at.length) { if (this.points) this.points.visible = false; return; }
    if (!this.points || this.points.geometry.attributes.position.count < at.length) {
      if (this.points) { this.group.remove(this.points); this.points.geometry.dispose(); }
      const g = new THREE.BufferGeometry(), n = Math.ceil(at.length * 1.5);
      for (const [k, w] of [['position', 3], ['color', 3], ['wide', 1]]) g.setAttribute(k, new THREE.BufferAttribute(new Float32Array(n * w), w));
      this.points = new THREE.Points(g, this.glow ??= glowMaterial());
      this.points.name = 'lamp:glow';
      this.points.material.opacity = this.level;
      this.points.frustumCulled = false;
      this.group.add(this.points);
    }
    const { position, color, wide } = this.points.geometry.attributes;
    at.forEach(([x, y, z, k], i) => { position.setXYZ(i, x, y, z); _c.set(k.colour).multiplyScalar(k.glow ?? 1); color.setXYZ(i, _c.r, _c.g, _c.b); wide.setX(i, k.size); });
    position.needsUpdate = color.needsUpdate = wide.needsUpdate = true;
    this.points.geometry.setDrawRange(0, at.length);
    this.points.visible = true;
    this.drawn.calls++;
  }
}
