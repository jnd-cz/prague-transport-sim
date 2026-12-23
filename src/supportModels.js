// SPDX-License-Identifier: AGPL-3.0-or-later
// The overhead wire's supports as Prague has them (#1234): masts, bracket arms with their rope stays, the wall rosette,
// the span rope's end, a lamp on the mast, and a gate over the tracks, each built in code from the dimensions in
// docs/research/overhead-supports.md. Drawn only with ?gfx=supports (src/tileOverhead.js) and in tools/street_models.py
// until the maintainer chooses the styles; without either this module is not fetched.
//
// A part is one geometry at two levels, near and far, drawn as instances: what differs between supports is in the
// instance's matrix and colour. A mast stands on y 0 and is stretched to its height; an arm runs along +x from the
// mast's axis and is stretched within its class (ARM_CLASSES); ropes are lines, as the wires are. All parts share one
// material. Heights and reaches come from the support's record, never from here.
import * as THREE from 'three';
import { Solid } from './solids.js';

// m; each with its source in docs/research/overhead-supports.md, which tools/test_street_models.py reads against the
// geometry
export const DIM = {
  mastHeight: 8.5,           // top over the foot
  shoulder: 0.18,            // a step's length, from one tube to the next
  collar: 0.30, collarOver: 0.012, // the foot's sleeve: its height, and how far it stands out of the tube
  // the tubes from the foot up: [diameter, the height it ends at on a mast of 8.5 m]
  threeStep: [[0.324, 3.3], [0.245, 5.85], [0.168, 8.5]],     // IPR's C
  threeStepLight: [[0.273, 3.3], [0.219, 5.85], [0.159, 8.5]], // IPR's B
  twoStep: [[0.324, 4.0], [0.245, 8.5]],                       // IPR's D
  octagon: [0.370, 0.170],   // foot and top across the flats
  heb: [0.300, 0.320], hebWeb: 0.0115, hebFlange: 0.0205, // the rolled section: flange's width, its depth
  arm: 0.055, sleeve: 0.075, // the glass-fibre rod, and the insulated piece by the mast
  armOver: 0.35,             // the arm over the contact wire
  stayUp: 2.0, stayIn: 0.28, // the stay on the mast over the arm, and its foot in from the arm's tip
  farStay: 5.0,              // an arm longer than this has a second stay, to its middle
  vee: 0.4,                  // half the wire's length under an arm that a V of hangers takes
  underTop: 0.5,             // the highest rope at least this far under the mast's top
  rope: 0.0075,
  insulator: [0.210, 0.030], insulatorAt: 1.5, // length and thickness, from the support
  rosette: [0.370, 0.240],
  lampUp: 2.0, lampOut: 1.0, lampPipe: 0.060,
  gateSpan: 9.6, gateHeight: 6.9, gateTube: 0.245, // Barrandov's by the surface model
};

export const PAINTS = {
  grey: 0xa3a8aa,   // most masts standing today: light to mid grey
  black: 0x2f3234,  // RAL 7021, the city's colour for new masts
  green: 0x748988,  // Chotkova's
};
const ROD = 0x23282a, BRONZE = 0x4a3a2c;

// an arm's classes: each drawn from its own length, stretched to the arm's reach. Stretching moves only the plain rod's
// and the sleeve's ends; no class is stretched by more than about a third
export const ARM_CLASSES = { short: 3.0, mid: 5.0, long: 8.0 };
export const armClass = (reach) => (reach <= 3.9 ? 'short' : reach <= 6.3 ? 'mid' : 'long');

const WHITE = 0xffffff, SHADE = 0x5a5a5a, BITUMEN = 0x3c3c3c;

function steppedMast(tubes, far) {
  const s = new Solid(), n = far ? 5 : 10, H = DIM.mastHeight, h2 = DIM.shoulder / 2;
  const p = [[tubes[0][0] / 2, 0]];
  tubes.forEach(([d, top], i) => {
    const next = tubes[i + 1];
    if (!next) { p.push([d / 2, H]); return; }
    p.push([d / 2, top - h2], [next[0] / 2, top + h2]);
  });
  s.paint(WHITE);
  if (far) return s.turned([0, 0, 0], [0, 1, 0], p, n, 1);
  // the foot's sleeve hides the tube below its top
  const r = tubes[0][0] / 2;
  p[0][1] = DIM.collar;
  s.turned([0, 0, 0], [0, 1, 0], [...p.slice(0, -1), [p.at(-1)[0], H - 0.02], [p.at(-1)[0] * 0.8, H]], n, 1);
  s.paint(BITUMEN).turned([0, 0, 0], [0, 1, 0], [[r + DIM.collarOver, 0], [r + DIM.collarOver, DIM.collar], [r, DIM.collar]], n, 0);
  return s;
}

function octagonalMast(far) {
  const s = new Solid().paint(WHITE), [d0, d1] = DIM.octagon, n = far ? 4 : 8, H = DIM.mastHeight, k = 1 / Math.cos(Math.PI / n);
  const at = (i, d, y) => { const f = 2 * Math.PI * (i + 0.5) / n; return [d / 2 * k * Math.cos(f), y, d / 2 * k * Math.sin(f)]; };
  for (let i = 0; i < n; i++) s.quad(at(i + 1, d0, 0), at(i, d0, 0), at(i, d1, H), at(i + 1, d1, H));
  if (n === 8) {
    s.quad(at(0, d1, H), at(6, d1, H), at(4, d1, H), at(2, d1, H));
    for (const i of [0, 2, 4, 6]) s.tri(at(i, d1, H), at((i + 7) % 8, d1, H), at((i + 6) % 8, d1, H));
  }
  return s;
}

// the rolled H of a tensioning mast: flanges square to x, a half-round cap over them
function hebMast(far) {
  const s = new Solid().paint(WHITE), [b, h] = DIM.heb, t = DIM.hebFlange, w = DIM.hebWeb, H = DIM.mastHeight;
  if (far) return s.box([0, H / 2, 0], [h, H, b], 'y-');
  for (const k of [-1, 1]) s.box([k * (h - t) / 2, H / 2, 0], [t, H, b], 'y-');
  s.box([0, H / 2, 0], [h - 2 * t, H, w], 'x+x-y+y-');
  // (the cap: half a drum across the flanges)
  const n = 6, r = h / 2, P = (i, z) => [r * Math.cos(Math.PI * i / n), H + r * Math.sin(Math.PI * i / n), z];
  for (let i = 0; i < n; i++) s.quad(P(i, b / 2), P(i, -b / 2), P(i + 1, -b / 2), P(i + 1, b / 2));
  for (let i = 1; i + 1 <= n; i++) {
    if (i < n) { s.tri(P(0, b / 2), P(i, b / 2), P(i + 1, b / 2)); s.tri(P(0, -b / 2), P(i + 1, -b / 2), P(i, -b / 2)); }
  }
  return s;
}

function arm(L, far) {
  const s = new Solid(), r = DIM.arm / 2, R = DIM.sleeve / 2;
  if (far) return s.paint(WHITE).tube([0.05, 0, 0], [L, 0, 0], R, r, 3, 1);
  const x0 = 0.24, x1 = Math.min(0.24 + 0.34 * L, 1.75);
  s.paint(WHITE).tube([x1, 0, 0], [L, 0, 0], r, r, 6, 1);
  s.turned([0, 0, 0], [1, 0, 0], [[R, x0], [R, x1], [r, x1 + 0.03]], 6, 0);
  // the swivel joint and its band on the mast; the stay's eye near the tip
  s.box([0.155, 0, 0], [0.17, 0.09, 0.06], 'x-').box([L - DIM.stayIn, r + 0.02, 0], [0.05, 0.05, 0.02], 'y-');
  return s;
}

// the rope's end at a mast or a wall: an eye, a turnbuckle and, 1.5 m out, the loop insulator (near only: the rope
// itself is a line). Along +x from the support's axis.
function ropeEnd() {
  const s = new Solid().paint(WHITE), [l, d] = DIM.insulator, x = DIM.insulatorAt;
  s.box([0.13, 0, 0], [0.12, 0.07, 0.03], 'x-').tube([0.19, 0, 0], [0.45, 0, 0], 0.012, 0.012, 4, 0);
  s.turned([x, 0, 0], [1, 0, 0], [[0.008, 0], [d / 2, 0.035], [d / 2, l - 0.035], [0.008, l]], 6, 3);
  return s;
}

// IPR's cast rosette: four pointed lobes, a hub and a barrel the rope's eye sits in; its back on the wall at x 0, out +x
function rosette(far) {
  const s = new Solid().paint(WHITE), [w, h] = DIM.rosette;
  if (far) return s.box([0.03, 0, 0], [0.06, h * 0.7, w * 0.7], 'x-');
  const T = 0.022, edge = [];
  for (let i = 0; i < 16; i++) {
    const f = Math.PI * i / 8, r = [1, 0.50, 0.60, 0.50][i % 4];
    edge.push([r * h / 2 * Math.sin(f), r * w / 2 * Math.cos(f)]);
  }
  for (let i = 0; i < 16; i++) {
    const [y0, z0] = edge[i], [y1, z1] = edge[(i + 1) % 16];
    // (each lobe rises to the hub)
    s.tri([T * 2, 0, 0], [T, y1, z1], [T, y0, z0]);
    s.quad([0, y0, z0], [T, y0, z0], [T, y1, z1], [0, y1, z1]);
  }
  s.turned([T, 0, 0], [1, 0, 0], [[0.055, 0], [0.048, 0.03], [0.03, 0.035], [0.03, 0.10], [0.022, 0.115]], 8, 1);
  return s;
}

// a street lamp on the mast's top: a pipe up and over, a flat luminaire at its end; y 0 the mast's top, out +x
function lamp(far) {
  const s = new Solid().paint(WHITE), r = DIM.lampPipe / 2, U = DIM.lampUp, O = DIM.lampOut, n = far ? 3 : 6;
  const c = far ? [[0, -0.1], [0, U - 0.2], [O, U]] : [[0, -0.1], [0, U - 0.55], [0.09, U - 0.25], [0.32, U - 0.07], [O, U]];
  for (let i = 0; i + 1 < c.length; i++) s.tube([c[i][0], c[i][1], 0], [c[i + 1][0], c[i + 1][1], 0], r, r, n, 0);
  s.paint(SHADE).box([O + 0.28, U + 0.02, 0], [0.62, far ? 0.10 : 0.07, 0.27], far ? '' : 'y-');
  if (!far) s.box([O + 0.2, U + 0.07, 0], [0.3, 0.04, 0.18], 'y-').paint(0xf4f1e6).box([O + 0.28, U - 0.025, 0], [0.62, 0.02, 0.27], 'y+');
  return s;
}

// a gate over the tracks, both its feet on y 0, in the x-y plane about x 0: `round` 1 a half-round top on short legs
// (Barrandov's), 0 a level beam on two masts
function gate(round, far) {
  const s = new Solid().paint(WHITE), H = DIM.gateHeight, w = DIM.gateSpan / 2, r = DIM.gateTube / 2, n = far ? 4 : 8;
  const line = [[-w, 0]];
  if (round) {
    const k = far ? 6 : 14, leg = H - w * 0.78; // (a flat arc: 0.78 of half its span high)
    for (let i = 0; i <= k; i++) line.push([-w * Math.cos(Math.PI * i / k), leg + w * 0.78 * Math.sin(Math.PI * i / k)]);
  } else line.push([-w, H], [w, H]);
  line.push([w, 0]);
  // (mitred joints: every ring lies in the plane between its two pieces)
  const ring = (i) => {
    const p = line[i], a = line[Math.max(0, i - 1)], b = line[Math.min(line.length - 1, i + 1)];
    const u = new THREE.Vector2(b[0] - a[0], b[1] - a[1]).normalize();
    const v = new THREE.Vector2((i ? p[0] - a[0] : b[0] - p[0]), (i ? p[1] - a[1] : b[1] - p[1])).normalize();
    const k = 1 / Math.max(0.5, u.dot(v)), out = new THREE.Vector3(-u.y * k, u.x * k, 0), across = new THREE.Vector3(0, 0, 1);
    return Array.from({ length: n + 1 }, (_, j) => {
      const f = 2 * Math.PI * (j % n) / n, d = out.clone().multiplyScalar(r * Math.cos(f)).addScaledVector(across, r * Math.sin(f));
      return [new THREE.Vector3(p[0], p[1], 0).add(d), out.clone().multiplyScalar(Math.cos(f)).addScaledVector(across, Math.sin(f)).normalize()];
    });
  };
  const rings = line.map((_, i) => ring(i)), at = rings.map((q) => q.map(([p, d]) => s.vertex(p, d)));
  for (let i = 0; i + 1 < at.length; i++) for (let j = 0; j < n; j++) {
    s.idx.push(at[i][j], at[i][j + 1], at[i + 1][j], at[i][j + 1], at[i + 1][j + 1], at[i + 1][j]);
  }
  if (!far) for (const x of [-w, w]) s.paint(BITUMEN).tube([x, 0, 0], [x, DIM.collar, 0], r + DIM.collarOver, r + DIM.collarOver, n, 0).ring([x, DIM.collar, 0], [0, 1, 0], r + DIM.collarOver, r, n);
  return s;
}

const MAKE = {
  'mast:three-step': (far) => steppedMast(DIM.threeStep, far),
  'mast:three-step-light': (far) => steppedMast(DIM.threeStepLight, far),
  'mast:two-step': (far) => steppedMast(DIM.twoStep, far),
  'mast:octagon': octagonalMast,
  'mast:heb': hebMast,
  'arm:short': (far) => arm(ARM_CLASSES.short, far),
  'arm:mid': (far) => arm(ARM_CLASSES.mid, far),
  'arm:long': (far) => arm(ARM_CLASSES.long, far),
  'rope-end': (far) => (far ? null : ropeEnd()),
  rosette,
  lamp,
  'gate:round': (far) => gate(1, far),
  'gate:level': (far) => gate(0, far),
};
export const PARTS = Object.keys(MAKE);
export const MASTS = PARTS.filter((k) => k.startsWith('mast:')).map((k) => k.slice(5));

const made = new Map();
// a part's geometry, `level` 'near' or 'far', made once; null where the far level leaves the part out
export function supportPart(key, level = 'near') {
  const id = `${key}/${level}`;
  if (!Object.hasOwn(MAKE, key)) throw new RangeError(`no support part "${key}"`);
  if (!made.has(id)) made.set(id, MAKE[key](level === 'far')?.geometry(id) ?? null);
  return made.get(id);
}

let material = null;
export const supportMaterial = () => (material ||= new THREE.MeshLambertMaterial({ vertexColors: true }));

// Supports gathered as parts, ropes and colours, drawn by meshes(). Places in the world's axes: x east, y up, z south.
const X = new THREE.Vector3(1, 0, 0), Y = new THREE.Vector3(0, 1, 0), ONE = new THREE.Vector3(1, 1, 1);
export class SupportKit {
  constructor() { this.parts = new Map(); this.ropes = []; }

  put(key, at, turn, scale, paint) {
    if (!this.parts.has(key)) this.parts.set(key, []);
    this.parts.get(key).push([new THREE.Matrix4().compose(at, turn, scale), paint]);
  }

  // a mast from its foot to `height` m over it; `turn` (rad about y) matters for the H and the octagon only
  mast(kind, foot, height, paint = PAINTS.grey, turn = 0) {
    this.put(`mast:${kind}`, foot, new THREE.Quaternion().setFromAxisAngle(Y, turn), new THREE.Vector3(1, height / DIM.mastHeight, 1), paint);
  }

  // a level arm from the mast's axis at `at` to `tip`; its stays from `stayAt` m up (the world's height) on the mast
  arm(at, tip, stayAt) {
    const d = new THREE.Vector3(tip.x - at.x, 0, tip.z - at.z), L = d.length() || 1e-3, u = d.divideScalar(L);
    const cls = armClass(L);
    this.put(`arm:${cls}`, at, new THREE.Quaternion().setFromUnitVectors(X, u), new THREE.Vector3(L / ARM_CLASSES[cls], 1, 1), ROD);
    const top = new THREE.Vector3(at.x, stayAt, at.z).addScaledVector(u, 0.09);
    const feet = L > DIM.farStay ? [L - DIM.stayIn, L * 0.45] : [L - DIM.stayIn];
    for (const x of feet) this.ropes.push(top, at.clone().addScaledVector(u, x));
  }

  // an arm at the height its wires ask, never over the span's own (a wire hung low under a structure keeps its arm by it):
  // `at` the span's height on the mast, `tip` the arm's end, `wires` [{ at (the contact wire), hx, hz (the way it runs) }],
  // each hung from the arm by a short V. Returns the height the mast has to reach (the world's).
  bracket(at, tip, wires) {
    const y = Math.min(at.y, Math.max(...wires.map((w) => w.at.y)) + DIM.armOver), stay = y + DIM.stayUp;
    this.arm(at.clone().setY(y), tip, stay);
    for (const w of wires) for (const k of [-1, 1]) {
      this.ropes.push(w.at.clone().setY(y), new THREE.Vector3(w.at.x + k * DIM.vee * w.hx, w.at.y, w.at.z + k * DIM.vee * w.hz));
    }
    return stay + DIM.underTop;
  }

  // the ends of a span rope between two supports, none in the air (`aAir`, `bAir`: a node between a bridge's poles)
  span(a, b, aAir = false, bAir = false) {
    if (a.distanceTo(b) < 2 * (DIM.insulatorAt + DIM.insulator[0])) return;
    if (!aAir) this.ropeEnd(a, b);
    if (!bAir) this.ropeEnd(b, a);
  }

  // a mast's height for one that has to reach `asked` m over its foot
  mastHeight(asked) { return Math.max(DIM.mastHeight, asked); }

  // the end of a rope from `at` towards `to`
  ropeEnd(at, to) {
    const u = to.clone().sub(at).normalize();
    this.put('rope-end', at, new THREE.Quaternion().setFromUnitVectors(X, u), ONE, ROD);
  }

  // a rosette on a wall, its rope leaving towards `to`
  rosette(at, to) {
    const u = new THREE.Vector3(to.x - at.x, 0, to.z - at.z).normalize();
    this.put('rosette', at, new THREE.Quaternion().setFromUnitVectors(X, u), ONE, BRONZE);
  }

  // a street lamp on a mast's top, reaching towards `turn` (rad about y)
  lamp(top, turn, paint = PAINTS.grey) { this.put('lamp', top, new THREE.Quaternion().setFromAxisAngle(Y, turn), ONE, paint); }

  // a gate standing on a and b, its top `height` m over a
  gate(kind, a, b, height, paint = PAINTS.grey) {
    const d = new THREE.Vector3(b.x - a.x, 0, b.z - a.z), L = d.length();
    this.put(`gate:${kind}`, a.clone().addScaledVector(d, 0.5), new THREE.Quaternion().setFromUnitVectors(X, d.divideScalar(L)), new THREE.Vector3(L / DIM.gateSpan, height / DIM.gateHeight, 1), paint);
  }

  // an instanced mesh a part. `near` (src/nearbatch.js NearBatches): both levels, each instance drawn by one of them,
  // the near one within SWITCH m; without it the `level` asked for alone
  meshes({ near = null, level = 'near' } = {}) {
    const out = [], c = new THREE.Color();
    for (const [key, all] of this.parts) {
      for (const lv of near ? ['near', 'far'] : [level]) {
        const geo = supportPart(key, lv);
        if (!geo) continue;
        const mesh = new THREE.InstancedMesh(geo, supportMaterial(), all.length);
        all.forEach(([m, paint], i) => { mesh.setMatrixAt(i, m); mesh.setColorAt(i, c.set(paint)); });
        mesh.name = `support:${key}/${lv}`;
        if (near) near.add(mesh, mesh.name, SIZE[key] ?? DIM.mastHeight, false, lv === 'near' ? { to: SWITCH } : { from: SWITCH });
        else mesh.computeBoundingSphere();
        out.push(mesh);
      }
    }
    return out;
  }
}

// m from the camera: the near level inside, the far one outside. A foot's 0.33 m is 9 px wide there at 1080p in the
// cab's 62 degrees, a tube's ten sides no longer told from five
export const SWITCH = 60;
// (the near rule's size where a part is not a mast's height, m: src/nearbatch.js)
const SIZE = { 'rope-end': 0.21, rosette: 0.24, 'arm:short': 1, 'arm:mid': 1, 'arm:long': 1 };
