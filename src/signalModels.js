// SPDX-License-Identifier: AGPL-3.0-or-later
// Signal heads as Prague has them (#1234): the trams' four lamps on their board with the call signal, the distant
// signal's P plate, the cars' heads of 200 and 300 mm, the walkers' and the cyclists', and the posts and arms that carry
// them, built in code from the dimensions in docs/research/signal-heads.md. Drawn only in tools/street_models.py until the
// maintainer chooses the styles: the game draws src/models.js makeTrafficLights, makePedLights and makeTramSignal, whose
// `set` and `place` a unit here answers alike.
//
// A part is one geometry at two levels, near and far, drawn as instances in one material; the lamps are instances too, a
// colour each, unlit by the sky. A unit stands on y 0 and faces +z, the way its light goes; a mast's arm runs to -x, over
// the carriageway from its right-hand side. Where a unit stands and which it is come from the record, never from here.
import * as THREE from 'three';
import { Solid } from './solids.js';
import { supportMaterial, SWITCH } from './supportModels.js';
import { callLeds, CALL_LIT } from './ledPanels.js';

// m; each with its source in docs/research/signal-heads.md, which tools/test_street_models.py reads against the geometry
export const DIM = {
  // a chamber's width, its pitch down the head, what the head adds to its chambers, depth; the lens; the visor
  car200: { w: 0.270, pitch: 0.280, caps: 0.066, d: 0.187, lens: 0.200, visor: 0.235, out: 0.220 },
  car300: { w: 0.350, pitch: 0.354, caps: 0.080, d: 0.187, lens: 0.300, visor: 0.330, out: 0.300 },
  cycle100: { w: 0.160, pitch: 0.165, caps: 0.030, d: 0.140, lens: 0.100, visor: 0.120, out: 0.110 },
  tramFace: [0.270, 0.360], tramBody: 0.090, hood: 0.150, boardAt: 0.040, // the housing, the hood before it; the board round
  // the housing, this far before its back
  lamp: 0.060, across: 0.076, down: 0.084, rowAt: 0.30,   // the lamps; the row of three this share of the face down
  boardOld: [0.470, 0.470], cut: 0.050, edgeOld: 0.025,
  boardNew: [0.450, 0.500], round: 0.065, edgeNew: 0.010, white: 0.048,
  callFace: 0.230, callGap: 0.110,                         // the call signal's face; from the board down to its box
  pPlate: [0.170, 0.270], pEdge: 0.030, pHigh: 0.120, pStroke: 0.030,
  button: [0.110, 0.190, 0.080], buttonAt: 1.10,
  lock: [0.100, 0.210, 0.100],
  post: [[0.133, 1.4], [0.089, 3.5]],                      // from the foot up: diameter, the height it ends at
  mast: [[0.159, 1.6], [0.114, 6.3]], bend: 1.05, rise: 4, // the arm mast; its bend's radius, the arm's rise (degrees)
  arm: [0.114, 0.068], armReach: 3.5, armPast: 0.5,        // the arm at its root and tip; to the head; past it
  figure: 0.88,                                            // of the lens
  carBottom: 2.44, walkBottom: 2.30, tramBottom: 2.86, distantBottom: 2.73,
};
export const headHeight = (kind, n) => n * DIM[kind].pitch + DIM[kind].caps;

export const LIGHT = { red: 0xff1a0c, amber: 0xff7900, green: 0x00ff9c, tram: 0xfffdf4, bulb: 0xffc98a, call: CALL_LIT, off: 0x3a3a3c, callOff: 0x2b2620 };
export const BACKS = { black: 0x222427, grey: 0xb9b8af }; // a head's back: all black since, light grey before (2006)
const ZINC = 0xa2a7a9, BLACK = 0x222427, VISOR = 0x3a3d42, WHITE = 0xffffff, LENS = 0x3c3c40, YELLOW = 0xf2b90c, SHEET = 0x8f9396, FRAME = 0x45494d;

// the four lamps' aspects, by decree 294/2015 S 15a-g (L M R the row, B under the middle)
export const ASPECTS = {
  stop: 'LR', straight: 'MB', left: 'LB', right: 'RB', 'straight-right': 'MRB', 'straight-left': 'LMB', 'left-right': 'LRB', dark: '',
};

// ---- the parts: a head's middle at x 0, y 0, its back on z 0
function carHead(kind, n, far) {
  const s = new Solid(), D = DIM[kind], h = headHeight(kind, n);
  // (the back and sides take the instance's colour; the doors and visors are black)
  s.paint(WHITE).box([0, 0, D.d / 2], [D.w, h, D.d], 'z+');
  s.paint(BLACK).quad([-D.w / 2, -h / 2, D.d], [D.w / 2, -h / 2, D.d], [D.w / 2, h / 2, D.d], [-D.w / 2, h / 2, D.d]);
  for (let i = 0; i < n; i++) {
    const y = ((n - 1) / 2 - i) * D.pitch;
    s.paint(VISOR).visor([0, y, D.d], D.visor / 2, D.out, 1.9, 0.62, far ? 4 : 9);
    s.paint(LENS).disc([0, y, D.d + 0.004], [0, 0, 1], D.lens / 2, far ? 6 : 14);
    // (the joint between two chambers)
    if (!far && i) s.paint(0x08080a).box([0, y + D.pitch / 2, D.d], [D.w + 0.004, 0.006, 0.006], 'z-x+x-');
  }
  if (!far) for (const k of [-1, 1]) s.paint(SHEET).box([0, k * (h / 2 - 0.05), -0.04], [0.05, 0.04, 0.08], 'z+z-');
  return s;
}

const cutOutline = (w, h, c, z, k = 0) => {
  // (k: how far in from the edge; a cut corner's own edge moves in by as much)
  const x = w / 2 - k, y = h / 2 - k, q = c - k * (2 - Math.SQRT2);
  return [[-x + q, -y, z], [x - q, -y, z], [x, -y + q, z], [x, y - q, z], [x - q, y, z], [-x + q, y, z], [-x, y - q, z], [-x, -y + q, z]];
};
const roundOutline = (w, h, r, z, k = 0, n = 3) => {
  const x = w / 2 - r, y = h / 2 - r, q = Math.max(0.004, r - k), dx = r - k < 0.004 ? k - r + 0.004 : 0, p = [];
  for (const [i, [sx, sy]] of [[1, -1], [1, 1], [-1, 1], [-1, -1]].entries()) {
    for (let j = 0; j <= n; j++) {
      const f = -Math.PI / 2 + (i + j / n) * Math.PI / 2;
      p.push([sx * (x - dx) + q * Math.cos(f), sy * (y - dx) + q * Math.sin(f), z]);
    }
  }
  return p;
};

// a square hood: a top and two sides narrowing downwards, open below; from z `z` out
function hood(s, w, h, z, d) {
  const x = w / 2, y = h / 2, low = d * 0.25;
  const top = [[-x, y, z], [x, y, z], [x, y, z + d], [-x, y, z + d]];
  s.quad(top[3], top[2], top[1], top[0]).quad(...top);
  for (const k of [-1, 1]) {
    const q = [[k * x, -y, z], [k * x, -y, z + low], [k * x, y, z + d], [k * x, y, z]];
    s.quad(q[3], q[2], q[1], q[0]).quad(...q);
  }
}

function tramHead(board, far) {
  const s = new Solid(), [w, h] = DIM.tramFace, z = DIM.tramBody, at0 = DIM.boardAt;
  s.paint(BLACK).box([0, 0, z / 2], [w, h, z], 'z+');
  const [W, H] = board === 'old' ? DIM.boardOld : DIM.boardNew;
  const line = board === 'old' ? (k, at = at0) => cutOutline(W, H, DIM.cut, at, k) : (k, at = at0) => roundOutline(W, H, DIM.round, at, k, far ? 1 : 3);
  const bands = board === 'old' ? [[BLACK, 0], [WHITE, DIM.edgeOld], [null, (W - w) / 2]] : [[BLACK, 0], [WHITE, DIM.edgeNew], [BLACK, DIM.edgeNew + DIM.white]];
  for (let i = 0; i + 1 < bands.length; i++) {
    if (board === 'old' && i === 1) s.paint(WHITE).fan(line(bands[1][1]));
    else s.paint(bands[i][0]).band(line(bands[i][1]), line(bands[i + 1][1]));
  }
  if (board === 'new') s.paint(FRAME).fan(line(bands[2][1]));
  s.paint(SHEET).fan(line(0).reverse());
  // the face the lamps sit in, and the hood round it
  s.paint(BLACK).quad([-w / 2, -h / 2, z], [w / 2, -h / 2, z], [w / 2, h / 2, z], [-w / 2, h / 2, z]);
  s.paint(VISOR); hood(s, w, h, z, DIM.hood);
  if (!far) s.paint(SHEET).box([0, 0, -0.03], [0.06, 0.20, 0.06], 'z+z-');
  return s;
}
const FACE = DIM.tramBody + 0.004; // the lamps' face over the housing's back

function callBox(far) {
  const s = new Solid(), [w, h] = DIM.tramFace, z = DIM.tramBody;
  s.paint(BLACK).box([0, 0, z / 2], [w, h, z]);
  s.paint(VISOR); hood(s, w, h, z, DIM.hood);
  if (!far) s.paint(SHEET).box([0, 0, -0.03], [0.06, 0.12, 0.06], 'z+z-');
  return s;
}

// the distant signal's yellow plate with its letter
function pPlate(far) {
  const s = new Solid(), [w, h] = DIM.pPlate, e = DIM.pEdge, z = 0.012;
  const face = (W, H, at) => [[-W / 2, -H / 2, at], [W / 2, -H / 2, at], [W / 2, H / 2, at], [-W / 2, H / 2, at]];
  s.paint(WHITE).band(face(w, h, z), face(w - 2 * e, h - 2 * e, z)).paint(0xffd400).fan(face(w - 2 * e, h - 2 * e, z));
  s.paint(SHEET).fan(face(w, h, z).reverse());
  const t = DIM.pStroke, H = DIM.pHigh, r = 0.036, x0 = -0.040, y1 = H / 2, ym = y1 - r, k = 0.004, n = far ? 2 : 6, at = z + 0.004;
  s.paint(0x111111).quad([x0, -H / 2, at], [x0 + t, -H / 2, at], [x0 + t, y1, at], [x0, y1, at]);
  const xc = x0 + t + 0.008, ring = (R, i) => [xc + R * Math.sin(Math.PI * i / n), ym + R * Math.cos(Math.PI * i / n), at];
  s.quad([x0 + t, y1 - r + k, at], [xc, y1 - r + k, at], [xc, y1, at], [x0 + t, y1, at]);
  s.quad([x0 + t, ym - r, at], [xc, ym - r, at], [xc, ym - k, at], [x0 + t, ym - k, at]);
  for (let i = 0; i < n; i++) s.quad(ring(r, i + 1), ring(r, i), ring(k, i), ring(k, i + 1));
  return s;
}

function buttonBox(far) {
  const s = new Solid(), [w, h, d] = DIM.button;
  s.paint(YELLOW).box([0, 0, d / 2], [w, h, d], 'z-');
  if (far) return s;
  s.paint(0x141414).quad([-0.03, -0.055, d + 0.002], [0.03, -0.055, d + 0.002], [0.03, 0.02, d + 0.002], [-0.03, 0.02, d + 0.002]);
  s.paint(0x5a1512).quad([-0.035, 0.04, d + 0.002], [0.035, 0.04, d + 0.002], [0.035, 0.07, d + 0.002], [-0.035, 0.07, d + 0.002]);
  return s;
}

// the crews' contact lock: a yellow box, its window over a black field with a white tram
function lockBox(far) {
  const s = new Solid(), [w, h, d] = DIM.lock, z = d + 0.002;
  const q = (x0, y0, x1, y1, at) => s.quad([x0, y0, at], [x1, y0, at], [x1, y1, at], [x0, y1, at]);
  s.paint(YELLOW).box([0, 0, d / 2], [w, h, d], 'z-');
  if (far) return s;
  s.paint(0x141414); q(-0.036, -0.085, 0.036, 0.045, z);
  s.paint(0x5a1512); q(-0.025, 0.06, 0.025, 0.085, z);
  s.paint(WHITE); q(-0.024, -0.03, 0.024, -0.012, z + 0.002);
  return s;
}

// a stepped tube from y 0 up: [[diameter, the height it ends at], ...]
function stepped(tubes, far, cap = 1) {
  const p = [[tubes[0][0] / 2, 0]], j = 0.03;
  tubes.forEach(([d, top], i) => (tubes[i + 1] ? p.push([d / 2, top - j], [tubes[i + 1][0] / 2, top + j]) : p.push([d / 2, top])));
  return new Solid().paint(WHITE).turned([0, 0, 0], [0, 1, 0], p, far ? 5 : 8, cap);
}

// the arm mast's upright and its bend towards -x, up to where the arm begins (armRoot)
const BENT = (90 - DIM.rise) * Math.PI / 180;
const bendAt = (f) => [-DIM.bend * (1 - Math.cos(f)), DIM.mast[1][1] - DIM.bend + DIM.bend * Math.sin(f)];
export const armRoot = bendAt(BENT);
function mast(far) {
  const [[d0, y0], [d1]] = DIM.mast, y1 = DIM.mast[1][1] - DIM.bend, n = far ? 5 : 8, k = far ? 2 : 6;
  const s = stepped([[d0, y0], [d1, y1]], far, 0);
  // (rings of the bend square to it)
  const rings = Array.from({ length: k + 1 }, (_, i) => {
    const f = BENT * i / k, [x, y] = bendAt(f), out = new THREE.Vector3(Math.cos(f), Math.sin(f), 0);
    return Array.from({ length: n + 1 }, (_, j) => {
      const a = 2 * Math.PI * (j % n) / n, d = out.clone().multiplyScalar(Math.cos(a)); d.z = Math.sin(a);
      return s.vertex(new THREE.Vector3(x, y, 0).addScaledVector(d, d1 / 2), d);
    });
  });
  for (let i = 0; i < k; i++) for (let j = 0; j < n; j++) {
    const a = rings[i], b = rings[i + 1];
    s.idx.push(a[j], b[j], a[j + 1], a[j + 1], b[j], b[j + 1]);
  }
  return s;
}
// the arm: 1 m along -x from its root, stretched to its length and turned to its rise by the unit
const armPiece = (far) => new Solid().paint(WHITE).tube([0, 0, 0], [-1, 0, 0], DIM.arm[0] / 2, DIM.arm[1] / 2, far ? 4 : 8, 1);

const MAKE = {
  'car:200:3': (far) => carHead('car200', 3, far),
  'car:200:1': (far) => carHead('car200', 1, far),
  'car:300:3': (far) => carHead('car300', 3, far),
  'walk:200:2': (far) => carHead('car200', 2, far),
  'cycle:100:3': (far) => carHead('cycle100', 3, far),
  'tram:old': (far) => tramHead('old', far),
  'tram:new': (far) => tramHead('new', far),
  call: callBox,
  'p-plate': pPlate,
  button: buttonBox,
  lock: lockBox,
  post: (far) => stepped(DIM.post, far),
  mast,
  arm: armPiece,
};
export const PARTS = Object.keys(MAKE);

// ---- what lights: flat faces towards +z about x 0, y 0, a lens of radius 1
function lens() { return new Solid().paint(WHITE).disc([0, 0, 0], [0, 0, 1], 1, 14); }
function standing() {
  const s = new Solid().paint(WHITE), k = DIM.figure;
  s.disc([0, k - 0.17, 0], [0, 0, 1], 0.17, 8);
  s.fan([[-0.24, -0.02, 0], [0.24, -0.02, 0], [0.26, 0.48, 0], [-0.26, 0.48, 0]]);
  for (const x of [-1, 1]) { s.bar([x * 0.33, 0.46], [x * 0.35, -0.10], 0.11); s.bar([x * 0.13, -0.02], [x * 0.13, -k], 0.20); }
  return s;
}
function walking() {
  const s = new Solid().paint(WHITE), k = DIM.figure;
  s.disc([-0.06, k - 0.17, 0], [0, 0, 1], 0.17, 8);
  s.fan([[-0.12, -0.08, 0], [0.20, -0.08, 0], [0.16, 0.48, 0], [-0.20, 0.48, 0]]);
  s.bar([-0.02, -0.02], [-0.26, -0.42], 0.20); s.bar([-0.24, -0.38], [-0.34, -k], 0.17);
  s.bar([0.10, -0.02], [0.24, -0.44], 0.20); s.bar([0.22, -0.40], [0.46, -k + 0.06], 0.17);
  s.bar([-0.16, 0.44], [-0.44, 0.08], 0.11); s.bar([0.12, 0.44], [0.42, 0.14], 0.11);
  return s;
}
function cycling() {
  const s = new Solid().paint(WHITE), W = 0.36;
  for (const x of [-0.46, 0.46]) s.ring([x, -0.22, 0], [0, 0, 1], W, W - 0.10, 10);
  for (const [a, b] of [[[-0.46, -0.22], [-0.16, 0.26]], [[-0.16, 0.26], [0.34, 0.26]], [[0.34, 0.26], [0.02, -0.22]], [[-0.46, -0.22], [0.02, -0.22]], [[0.02, -0.22], [-0.20, 0.38]], [[0.46, -0.22], [0.28, 0.44]]]) s.bar(a, b, 0.09);
  s.fan([[-0.34, 0.38, 0], [-0.06, 0.38, 0], [-0.06, 0.47, 0], [-0.34, 0.47, 0]]);
  s.fan([[0.12, 0.42, 0], [0.32, 0.42, 0], [0.32, 0.51, 0], [0.12, 0.51, 0]]);
  return s;
}
function arrow() { // (up; a unit turns it)
  const s = new Solid().paint(WHITE), k = 0.80;
  s.fan([[-0.14, -k, 0], [0.14, -k, 0], [0.14, 0.05, 0], [-0.14, 0.05, 0]]);
  return s.fan([[-0.58, 0.05, 0], [0.58, 0.05, 0], [0, k, 0]]);
}
// a call strip: its seven pairs of LEDs, the face 1 high
function callStrip(which) {
  const s = new Solid().paint(WHITE);
  for (const [x, y] of callLeds(1, 1)[which]) s.disc([x - 0.5, 0.5 - y, 0], [0, 0, 1], 0.020, 5);
  return s;
}
const LAMPS = {
  lens, standing, walking, cycling, arrow,
  'call:left': () => callStrip('left'), 'call:straight': () => callStrip('straight'), 'call:right': () => callStrip('right'),
};
export const LAMP_KINDS = Object.keys(LAMPS);

const made = new Map();
export function signalPart(key, level = 'near') {
  const id = `${key}/${level}`;
  if (!Object.hasOwn(MAKE, key)) throw new RangeError(`no signal part "${key}"`);
  if (!made.has(id)) made.set(id, MAKE[key](level === 'far').geometry(id));
  return made.get(id);
}
export function lampPart(kind) {
  if (!Object.hasOwn(LAMPS, kind)) throw new RangeError(`no lamp "${kind}"`);
  if (!made.has(kind)) made.set(kind, LAMPS[kind]().geometry(kind));
  return made.get(kind);
}
let lampMaterial = null;

// ---- the units: { parts: [[part, x, y, z, turn about y, scale (a number or [x, y, z]), colour, tilt about z]], lamps:
// [[name, kind, x, y, z, scale, lit, off, turn about z]], set(aspect, options) -> the names lit }
const BEFORE = 0.10; // m: a head's back before its post's axis
const chamberLamps = (kind, n, x, y, z, names, kinds = [], tag = '') => names.map((name, i) => [tag + name, kinds[i] || 'lens',
  x, y + ((n - 1) / 2 - i) * DIM[kind].pitch, z + DIM[kind].d + 0.014, DIM[kind].lens / 2, LIGHT[name], kinds[i] ? LENS : LIGHT.off, 0]);
const CAR = { red: ['red'], redamber: ['red', 'amber'], amber: ['amber'], green: ['green'], dark: [] };

function carHeadAt(u, size, x, y, z, back, tag = '') {
  const kind = `car${size}`;
  u.parts.push([`car:${size}:3`, x, y, z, 0, 1, BACKS[back]]);
  u.lamps.push(...chamberLamps(kind, 3, x, y, z, ['red', 'amber', 'green'], [], tag));
}

// a car's head on its own post; `arrow` ('left' | 'right' | 'straight'): the green arrow beside red (S 5); `walker`: the
// amber walker beside green (S 4a)
export function carPost({ back = 'black', arrow: way = null, walker = false } = {}) {
  const u = { parts: [['post', 0, 0, 0, 0, 1, ZINC]], lamps: [] }, y = DIM.carBottom + headHeight('car200', 3) / 2;
  carHeadAt(u, 200, 0, y, BEFORE, back);
  const D = DIM.car200, side = (at, name, kind, lit, turn) => {
    u.parts.push(['car:200:1', D.w, at, BEFORE, 0, 1, BACKS[back]]);
    u.lamps.push([name, kind, D.w, at, BEFORE + D.d + 0.014, D.lens / 2, lit, LENS, turn]);
  };
  if (way) side(y + D.pitch, 'arrow', 'arrow', LIGHT.green, { left: Math.PI / 2, straight: 0, right: -Math.PI / 2 }[way]);
  if (walker) side(y - D.pitch, 'walker', 'walking', LIGHT.amber, 0);
  u.lit = (a, o = {}) => [...CAR[a], ...(o.arrow ? ['arrow'] : []), ...(o.walker ? ['walker'] : [])];
  return u;
}

// a mast with a 300 mm head over the carriageway `reach` m out and, unless `low` is false, a 200 mm one on the mast;
// `tram`: a tram head and its call signal on the mast too, on its other side (Belohorska's order)
export function carMast({ reach = DIM.armReach, low = true, back = 'black', tram = null, scale = 1 } = {}) {
  const u = { parts: [['mast', 0, 0, 0, 0, 1, ZINC]], lamps: [] }, rise = DIM.rise * Math.PI / 180;
  const out = reach + armRoot[0], L = out / Math.cos(rise) + DIM.armPast;
  u.parts.push(['arm', armRoot[0], armRoot[1], 0, 0, [L, 1, 1], ZINC, -rise]);
  carHeadAt(u, 300, -reach, armRoot[1] + out * Math.tan(rise), BEFORE, back, 'high ');
  if (low) carHeadAt(u, 200, tram ? 0.30 : 0, DIM.carBottom + headHeight('car200', 3) / 2, tram ? 0.02 : BEFORE + 0.01, back);
  const names = (a) => CAR[a].flatMap((n) => (low ? [n, `high ${n}`] : [`high ${n}`]));
  if (!tram) { u.lit = names; return u; }
  const t = tramHeadAt(u, { board: tram, scale, bottom: DIM.tramBottom, call: true, x: -0.08 });
  u.lit = (a, o = {}) => (a in CAR ? [...names(a), ...t('stop')] : [...names('red'), ...t(a, o)]);
  return u;
}

// the walkers' head on its post; `button` for the push button; `cyclists`: the cyclists' own head of 3 x 100 instead
export function walkPost({ button = true, back = 'black', cyclists = false } = {}) {
  const u = { parts: [['post', 0, 0, 0, 0, 1, ZINC]], lamps: [] };
  const kind = cyclists ? 'cycle100' : 'car200', n = cyclists ? 3 : 2, y = DIM.walkBottom + headHeight(kind, n) / 2;
  u.parts.push([cyclists ? 'cycle:100:3' : 'walk:200:2', 0, y, BEFORE, 0, 1, BACKS[back]]);
  if (cyclists) u.lamps.push(...chamberLamps(kind, 3, 0, y, BEFORE, ['red', 'amber', 'green'], ['cycling', 'cycling', 'cycling']));
  else u.lamps.push(...chamberLamps(kind, 2, 0, y, BEFORE, ['red', 'green'], ['standing', 'walking']));
  if (button) u.parts.push(['button', 0, DIM.buttonAt, 0.05, 0, 1, WHITE]);
  u.lit = (a) => (cyclists ? CAR[a] : CAR[a].filter((c) => c !== 'amber'));
  return u;
}

// the tram head, its call signal or P plate under it, about x `x`; `scale` enlarges the heads about their own middles
function tramHeadAt(u, { board, scale: k, bottom, call = false, distant = false, x = 0, lit = LIGHT.tram }) {
  const H = (board === 'old' ? DIM.boardOld : DIM.boardNew)[1], y = bottom + H * k / 2, [, fh] = DIM.tramFace, z = BEFORE + (k - 1) * 0.05;
  u.parts.push([`tram:${board}`, x, y, z, 0, k, WHITE]);
  const row = (0.5 - DIM.rowAt) * fh;
  for (const [n, dx, dy] of [['L', -DIM.across, row], ['M', 0, row], ['R', DIM.across, row], ['B', 0, row - DIM.down]]) {
    u.lamps.push([n, 'lens', x + dx * k, y + dy * k, z + (FACE + 0.010) * k, DIM.lamp / 2 * k, lit, LIGHT.off, 0]);
  }
  if (call) {
    const yc = bottom - (DIM.callGap + fh / 2) * k;
    u.parts.push(['call', x, yc, z, 0, k, WHITE]);
    for (const w of ['left', 'straight', 'right']) u.lamps.push([`call ${w}`, `call:${w}`, x, yc, z + (DIM.tramBody + 0.010) * k, DIM.callFace * k, LIGHT.call, LIGHT.callOff, 0]);
  }
  if (distant) u.parts.push(['p-plate', x, bottom - (DIM.pPlate[1] / 2 + 0.03) * k, z + 0.02, 0, k, WHITE]);
  // (a call: 'on' for the way asked for, or the ways' names)
  return (a, { goDir = 'straight', blink = false, call: c = 'off' } = {}) => {
    const way = a === 'go' || a === 'warn' ? goDir : a;
    const calls = c === 'on' ? [goDir] : Array.isArray(c) ? c : [];
    return [...(blink ? '' : ASPECTS[way] ?? ''), ...calls.map((w) => `call ${w}`)];
  };
}
export function tramPost({ board = 'new', distant = false, lock = !distant, scale = 1, bulb = false } = {}) {
  const u = { parts: [['post', 0, 0, 0, 0, 1, ZINC]], lamps: [] };
  u.lit = tramHeadAt(u, { board, scale, bottom: distant ? DIM.distantBottom : DIM.tramBottom, call: !distant, distant, lit: bulb ? LIGHT.bulb : LIGHT.tram });
  if (lock) u.parts.push(['lock', 0, 1.25, 0.05, 0, 1, WHITE]);
  return u;
}

// Units gathered into a mesh a part and a mesh a kind of lamp. add() them all, meshes() once, then place() and set().
const Y = new THREE.Vector3(0, 1, 0), Z = new THREE.Vector3(0, 0, 1);
const local = (x, y, z, turn, scale, tilt = 0) => new THREE.Matrix4().compose(new THREE.Vector3(x, y, z),
  new THREE.Quaternion().setFromAxisAngle(Y, turn).multiply(new THREE.Quaternion().setFromAxisAngle(Z, tilt)),
  Array.isArray(scale) ? new THREE.Vector3(...scale) : new THREE.Vector3().setScalar(scale));
export class SignalKit {
  constructor() { this.parts = new Map(); this.lamps = new Map(); this.units = []; }

  // a unit at { x, z, h, face } as makeTrafficLights has them (h null: hidden until place()); its number is returned
  add(unit, at) {
    const u = { at, lit: unit.lit, parts: [], lamps: [], shown: null, meshes: [] };
    const push = (map, key, own) => { if (!map.has(key)) map.set(key, []); map.get(key).push(own); return map.get(key).length - 1; };
    for (const [key, x, y, z, turn, scale, colour, tilt] of unit.parts) {
      const own = { u, m: local(x, y, z, turn, scale, tilt), colour };
      u.parts.push([key, push(this.parts, key, own), own]);
    }
    for (const [name, kind, x, y, z, scale, lit, off, turn] of unit.lamps) {
      const own = { u, name, m: local(x, y, z, 0, scale, turn), lit: new THREE.Color(lit), off: new THREE.Color(off) };
      u.lamps.push([kind, push(this.lamps, kind, own), own]);
    }
    this.units.push(u);
    return this.units.length - 1;
  }

  // `near` and `level` as SupportKit's; the lamps are one mesh a kind at every distance
  meshes({ near = null, level = 'near' } = {}) {
    const out = [], c = new THREE.Color(), split = [];
    lampMaterial ||= new THREE.MeshBasicMaterial();
    this.drawn = new Map();
    for (const [key, all] of this.parts) for (const lv of near ? ['near', 'far'] : [level]) {
      const mesh = new THREE.InstancedMesh(signalPart(key, lv), supportMaterial(), all.length);
      mesh.name = `signal:${key}/${lv}`;
      all.forEach((o, i) => mesh.setColorAt(i, c.set(o.colour)));
      if (!this.drawn.has(key)) this.drawn.set(key, []);
      this.drawn.get(key).push(mesh); out.push(mesh);
      if (near) split.push([mesh, key, lv]);
    }
    for (const [kind, all] of this.lamps) {
      const mesh = new THREE.InstancedMesh(lampPart(kind), lampMaterial, all.length);
      mesh.name = `signal:lamp:${kind}`;
      all.forEach((o, i) => mesh.setColorAt(i, o.off));
      this.drawn.set(`lamp ${kind}`, [mesh]); out.push(mesh);
    }
    this.units.forEach((u, i) => this.place(i, u.at.h));
    for (const [mesh, key, lv] of split) near.add(mesh, mesh.name, SIZE(key), false, lv === 'near' ? { to: SWITCH } : { from: SWITCH });
    return out;
  }

  place(i, h) {
    const u = this.units[i], hidden = h === null || h === undefined, m = new THREE.Matrix4();
    const root = local(u.at.x, hidden ? 0 : h, u.at.z, u.at.face, hidden ? 0 : 1);
    for (const [list, tag] of [[u.parts, ''], [u.lamps, 'lamp ']]) for (const [key, k, own] of list) {
      for (const mesh of this.drawn.get(tag + key)) { mesh.setMatrixAt(k, m.multiplyMatrices(root, own.m)); mesh.instanceMatrix.needsUpdate = true; mesh.boundingSphere = null; }
    }
  }

  // an aspect by its name: a car's or a walker's 'red' | 'redamber' | 'amber' | 'green' | 'dark', a tram's one of ASPECTS
  // or 'go' with `goDir`; options { goDir, blink, call, arrow, walker }
  set(i, aspect, options = {}) {
    const u = this.units[i], lit = u.lit(aspect, options), key = lit.join();
    if (u.shown === key) return;
    u.shown = key;
    for (const [kind, k, own] of u.lamps) {
      const [mesh] = this.drawn.get(`lamp ${kind}`);
      mesh.setColorAt(k, lit.includes(own.name) ? own.lit : own.off); mesh.instanceColor.needsUpdate = true;
    }
  }
}
const SIZE = (key) => (key === 'mast' ? DIM.mast[1][1] : key === 'post' ? DIM.post[1][1] : key === 'arm' ? 1 : 0.5);
