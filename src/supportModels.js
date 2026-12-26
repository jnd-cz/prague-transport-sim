// SPDX-License-Identifier: AGPL-3.0-or-later
// The overhead wire's supports as Prague has them (#1234): masts, bracket arms with their rope stays, the wall rosette,
// the span rope's end, a lamp on the mast, and the gates over both tracks, each built in code from the dimensions in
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
  sunk: [3.7, 4.7],          // a rope tied this low over the foot, the ground high over the track: a mast as tall as the rope asks; from the second on the whole mast
  shoulder: 0.18,            // a step's length, from one tube to the next
  collar: 0.30, collarOver: 0.012, // the foot's sleeve: its height, and how far it stands out of the tube
  coat: 0.52,                // the foot's black paint, up to here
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
  insulator: [0.210, 0.030], insulatorAt: 1.5, insulatorNear: 0.7, // length and thickness, from the support; where the rope's first piece is short
  rosette: [0.370, 0.240], drum: [0.110, 0.110], // over its arms; its drum's diameter and height
  lampUp: 2.0, lampOut: 1.0, lampPipe: 0.060,
  // the leaning portal of the bridge below Krejcárek: between its feet, its beam's axis up, each leg's lean, the bend's radius
  portalSpan: 11.5, portalHeight: 6.5, portalLean: 1.23, portalBend: 0.50, portalTube: 0.250,
  // Barrandov's arch: between its feet, its crown's axis up, how far each leg draws in below the half circle, the tube
  archSpan: 10.06, archHeight: 7.0, archIn: 0.10, archTube: 0.245,
  twinApart: 0.74, rung: 0.15, rungs: 5, // a twin arch: two side by side, the rungs between them
  archOver: 6.9, portalOver: 6.5, // the crowns over the rail
  archSag: 0.26, portalSag: 0.12, // the span rope over the tracks, under its ends on the legs
  bridle: 0.25,              // half the piece of an arch's rope that a V down to the wire takes
  pullOff: 1.03, oblique: 0.8, // a portal's rod beside the wire, and half the wire its two oblique ropes take
  // the supply (#1234): a section insulator's body, its two runners from end to end, the hook of its V over the wire
  body: [0.60, 0.075, 0.05], runners: 1.65, hook: 0.27,
  diamond: 0.40,             // the green sign's side
  cable: 0.030, pair: 0.07,  // a feeder's thickness over its sheath, and two of them apart on a rope
  beads: 0.60,               // between the clamps that hold them to it
  feedAt: 0.95, bridgeAt: 1.15, // along the wire to a cable's clamp: at a feeding point, and each side of an insulator
  ropeUp: 0.45,              // the cables' own rope over the span's
  arrester: [0.61, 0.13], arresterUp: 0.55, // the bar with two surge arresters: its width, their height, over the rope
  lineAt: 2.15, lineUnder: 0.20, // each track's feeder line over the arches: from their middle, under the crown's axis
  dome: 0.38, domeAt: 0.35, // the lamp under its crown: its width, its rim under the crown's axis
};

export const PAINTS = {
  grey: 0xa3a8aa,   // most masts standing today: light to mid grey
  black: 0x2f3234,  // RAL 7021, the city's colour for new masts
  green: 0x748988,  // Chotkova's
};
const SHEATH = 0x1b1d1f; // a feeder's rubber
const ROD = 0x23282a, CAST = 0x8d949b; // (the rosettes in Spálená are painted grey)

// an arm's classes: each drawn from its own length and stretched whole to the arm's reach, its joint, sleeve and stay's
// eye with it. Of the city's 2,043 arms (graph dc3f5662) every one is drawn at 0.67 to 1.33 of its class's length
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
  const r = tubes[0][0] / 2;
  p[0][1] = DIM.coat;
  if (far) return s.turned([0, 0, 0], [0, 1, 0], p, n, 1).paint(BITUMEN).turned([0, 0, 0], [0, 1, 0], [[r, 0], [r, DIM.coat]], n, 0);
  s.turned([0, 0, 0], [0, 1, 0], [...p.slice(0, -1), [p.at(-1)[0], H - 0.02], [p.at(-1)[0] * 0.8, H]], n, 1);
  s.paint(BITUMEN).turned([0, 0, 0], [0, 1, 0], [[r + DIM.collarOver, 0], [r + DIM.collarOver, DIM.collar], [r, DIM.collar]], n, 0);
  // (the sleeve hides the tube below its top)
  return s.turned([0, 0, 0], [0, 1, 0], [[r, DIM.collar], [r, DIM.coat]], n, 0);
}

function octagonalMast(far) {
  const s = new Solid().paint(WHITE), [d0, d1] = DIM.octagon, n = far ? 4 : 8, H = DIM.mastHeight, k = 1 / Math.cos(Math.PI / n);
  const at = (i, d, y) => { const f = 2 * Math.PI * (i + 0.5) / n; return [d / 2 * k * Math.cos(f), y, d / 2 * k * Math.sin(f)]; };
  for (let i = 0; i < n; i++) s.quad(at(i + 1, d0, 0), at(i, d0, 0), at(i, d1, H), at(i + 1, d1, H));
  if (n === 4) s.quad(at(3, d1, H), at(2, d1, H), at(1, d1, H), at(0, d1, H));
  else {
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
function ropeEnd(x) {
  const s = new Solid().paint(WHITE), [l, d] = DIM.insulator;
  s.box([0.13, 0, 0], [0.12, 0.07, 0.03], 'x-').tube([0.19, 0, 0], [0.45, 0, 0], 0.012, 0.012, 4, 1);
  s.turned([x, 0, 0], [1, 0, 0], [[0.008, 0], [d / 2, 0.035], [d / 2, l - 0.035], [0.008, l]], 6, 3);
  return s;
}

// the cast rosette: four arms bolted to the wall and an upright drum the rope's fork turns on (IPR's drawing, and the ones
// in Spálená); its back on the wall at x 0, out +x
function rosette(far) {
  const s = new Solid().paint(WHITE), [w, h] = DIM.rosette, [d, high] = DIM.drum;
  if (far) return s.box([0.05, 0, 0], [0.10, h * 0.6, w * 0.6], 'x-');
  for (const [y, z, l] of [[1, 0, h / 2], [0, 1, w / 2], [-1, 0, h / 2], [0, -1, w / 2]]) {
    // (an arm narrows and thins to its end; `at`: out from the wall, along the arm, across it)
    const at = (x, a, b) => [x, y * a + z * b, z * a - y * b], b0 = 0.045, b1 = 0.020, x0 = 0.050, x1 = 0.022;
    s.quad(at(x0, 0, -b0), at(x0, 0, b0), at(x1, l, b1), at(x1, l, -b1));
    s.quad(at(0, 0, b0), at(0, l, b1), at(x1, l, b1), at(x0, 0, b0)).quad(at(0, l, -b1), at(0, 0, -b0), at(x0, 0, -b0), at(x1, l, -b1));
    s.quad(at(0, l, b1), at(0, l, -b1), at(x1, l, -b1), at(x1, l, b1));
    const c = at(0.035, l * 0.80, 0);
    s.box(c, [0.040, 0.022, 0.022], 'x-');
  }
  return s.turned([0.045 + d / 2, -high / 2, 0], [0, 1, 0], [[d / 2, 0], [d / 2, high]], 8, 3);
}

// a street lamp on the mast's top: a pipe up and over, a flat luminaire at its end; y 0 the mast's top, out +x
function lamp(far) {
  const s = new Solid().paint(WHITE), r = DIM.lampPipe / 2, U = DIM.lampUp, O = DIM.lampOut, n = far ? 3 : 6;
  const c = far ? [[0, -0.1], [0, U - 0.2], [O, U]] : [[0, -0.1], [0, U - 0.55], [0.09, U - 0.25], [0.32, U - 0.07], [O, U]];
  s.pipe(c, r, n);
  s.paint(SHADE).box([O + 0.28, U + 0.02, 0], [0.62, far ? 0.10 : 0.07, 0.27], far ? '' : 'y-');
  if (!far) s.box([O + 0.2, U + 0.07, 0], [0.3, 0.04, 0.18], 'y-').paint(0xf4f1e6).box([O + 0.28, U - 0.025, 0], [0.62, 0.02, 0.27], 'y+');
  return s;
}

// an arch's axis from foot to foot
function archLine(k) {
  const w = DIM.archSpan / 2, R = w + DIM.archIn, y0 = DIM.archHeight - R;
  return [[-w, 0], ...Array.from({ length: k + 1 }, (_, i) => [-R * Math.cos(Math.PI * i / k), y0 + R * Math.sin(Math.PI * i / k)]), [w, 0]];
}

// two arches side by side with rungs between, where the line is anchored or cut into sections
function twin(far) {
  const s = new Solid().paint(WHITE), z = DIM.twinApart / 2, r = DIM.archTube / 2, n = DIM.rungs, R = DIM.archSpan / 2 + DIM.archIn;
  for (const o of [-z, z]) {
    s.pipe(archLine(far ? 14 : 24), r, far ? 4 : 8, o);
    if (!far) for (const x of [-DIM.archSpan / 2, DIM.archSpan / 2]) s.box([x, 0.02, o], [0.50, 0.04, 0.50], 'y-');
  }
  for (let i = 0; i < n; i++) {
    const f = Math.PI / 2 + (i - (n - 1) / 2) * 1.9 / R, x = -R * Math.cos(f), y = DIM.archHeight - R + R * Math.sin(f);
    s.tube([x, y, -z + r * 0.8], [x, y, z - r * 0.8], DIM.rung / 2, DIM.rung / 2, far ? 3 : 6, 0);
  }
  return s;
}

// a section insulator in the contact wire, along x, the wire on y 0: a blue body between two pairs of runners, its two arc
// horns' discs, the V rope to the hook over it
function section(far) {
  const s = new Solid(), [l, h, b] = DIM.body, e = DIM.runners / 2;
  s.paint(0x2456a6).box([0, 0.02 + h / 2, 0], [l, h, b], far ? 'y-' : '');
  if (far) return s;
  s.paint(ROD);
  for (const k of [-1, 1]) {
    s.box([k * (l / 2 + e) / 2, 0.035, 0], [e - l / 2, 0.022, 0.016]).box([k * (l / 2 + 0.07), 0.03, 0], [0.16, 0.05, 0.05]);
    s.tube([k * (l / 2 + 0.02), 0.06, 0], [0, DIM.hook, 0], 0.006, 0.006, 3, 0);
    s.paint(CAST).tube([k * 0.045, 0.06, -b / 2 - 0.012], [k * 0.045, 0.06, b / 2 + 0.012], 0.038, 0.038, 6, 3).paint(ROD);
  }
  return s;
}

// the sign over it, "no traction current": a diamond hung by its top corner at y 0, seen along x from both sides (whether
// its back is blank, as one photo has it, the record does not tell)
function diamond(far) {
  const s = new Solid(), r = DIM.diamond * Math.SQRT1_2, y = -r - 0.06, t = 0.012;
  const face = (k, q, x) => { const P = [[0, q], [q, 0], [0, -q], [-q, 0]].map(([a, b]) => [k * x, y + b, k * a]); s.quad(P[0], P[1], P[2], P[3]); };
  s.paint(0xe9e9e2);
  for (let i = 0; i < 4; i++) { const f = Math.PI * i / 2, g = f + Math.PI / 2, P = (a, x) => [x, y + r * Math.cos(a), r * Math.sin(a)]; s.quad(P(f, t), P(f, -t), P(g, -t), P(g, t)); }
  for (const k of [-1, 1]) {
    s.paint(0xe9e9e2); face(k, r, t);
    if (!far) { s.paint(0x15181a); face(k, r * 0.84, t + 0.002); }
    s.paint(0x12715a); face(k, r * (far ? 0.84 : 0.70), t + 0.004);
    if (!far) { s.paint(0xf0efe2); for (const z of [-0.105, -0.050, 0.050, 0.105]) s.disc([k * (t + 0.006), y, z], [k, 0, 0], 0.021, 6); }
  }
  if (!far) s.paint(ROD).tube([0, 0.02, 0], [0, -0.07, 0], 0.006, 0.006, 3, 3);
  return s;
}

// a metre of cable along x; the clamp that holds two to a rope, a flat drum across them; the surge arresters on their bar
const cable = (far) => new Solid().paint(WHITE).tube([0, 0, 0], [1, 0, 0], DIM.cable / 2, DIM.cable / 2, far ? 3 : 6, 3);
const bead = (far) => (far ? null : new Solid().paint(WHITE).tube([-0.02, 0, 0], [0.02, 0, 0], 0.055, 0.055, 6, 3));
function arrester(far) {
  const s = new Solid().paint(ROD), [w, h] = DIM.arrester;
  s.box([0, 0, 0], [0.05, 0.05, w]);
  if (far) return s;
  s.paint(0x6b5a50);
  for (const k of [-1, 1]) s.turned([0, 0.025, k * (w / 2 - 0.04)], [0, 1, 0], [[0.022, 0], [0.022, h * 0.35], [0.055, h * 0.5], [0.03, h]], 6, 3);
  // (the switch's insulators under the rope, where the cables leave it for the mast's side)
  return s.box([0.10, -DIM.arresterUp - 0.16, 0], [0.16, 0.10, 0.34]);
}

// a portal's pull-off: a rod from the clip on the wire at y 0 out along +x, rising a little to the piece it hangs by
function pullOff(far) {
  const s = new Solid().paint(WHITE), L = DIM.pullOff;
  s.tube([0, 0.03, 0], [L, 0.17, 0], 0.017, 0.017, far ? 3 : 6, 3);
  return far ? s : s.box([0, 0.02, 0], [0.05, 0.06, 0.03]).box([L - 0.02, 0.19, 0], [0.16, 0.05, 0.03]);
}

// Barrandov's arch over both tracks: a half circle whose legs draw in a little to their feet, a dome lamp under its crown;
// in the x-y plane about x 0, its feet on y 0
function arch(far) {
  const s = new Solid().paint(WHITE), w = DIM.archSpan / 2;
  s.pipe(archLine(far ? 14 : 24), DIM.archTube / 2, far ? 4 : 8);
  if (far) return s;
  for (const x of [-w, w]) s.box([x, 0.02, 0], [0.50, 0.04, 0.50], 'y-');
  const d = DIM.dome / 2, rim = DIM.archHeight - DIM.domeAt;
  s.turned([0, rim, 0], [0, 1, 0], [[d, 0], [d * 0.8, 0.11], [0.03, 0.17], [0.03, DIM.domeAt - DIM.archTube / 2]], 8, 0);
  s.paint(0xf4f1e6).disc([0, rim, 0], [0, -1, 0], d, 8);
  return s;
}

// the portal of the bridge below Krejcárek: one bent tube, its legs leaning in, over both tracks and both parapets
function portal(far) {
  const s = new Solid().paint(WHITE), H = DIM.portalHeight, w = DIM.portalSpan / 2, k = far ? 2 : 5, R = DIM.portalBend;
  const turn = Math.atan2(H, DIM.portalLean), t = R * Math.tan(turn / 2), half = [[-w, 0]];
  // (the bend's middle lies under the beam, t in from where the leg's axis meets the beam's)
  const cx = -w + DIM.portalLean + t, cy = H - R;
  for (let i = 0; i <= k; i++) { const f = turn * (1 - i / k); half.push([cx - R * Math.sin(f), cy + R * Math.cos(f)]); }
  s.pipe([...half, ...half.map(([x, y]) => [-x, y]).reverse()], DIM.portalTube / 2, far ? 4 : 8);
  if (!far) for (const x of [-w, w]) s.box([x, 0.02, 0], [0.50, 0.04, 0.50], 'y-');
  return s;
}

// how far a gate's leg stands from its middle `y` m up, at its inner face, on the gate as made
function legAt(kind, y) {
  if (kind === 'portal') return DIM.portalSpan / 2 - DIM.portalLean * y / DIM.portalHeight - DIM.portalTube / 2;
  const w = DIM.archSpan / 2, R = w + DIM.archIn, y0 = DIM.archHeight - R;
  return (y > y0 ? Math.sqrt(Math.max(0, R * R - (y - y0) ** 2)) : w + DIM.archIn * y / y0) - DIM.archTube / 2;
}

// between its legs a gate's span rope is tied this high over the rail (tools/tile_features.py GATE_OVER)
const GATE_OVER = { 'gate:arch': 6.05, 'gate:twin': 6.05, 'gate:portal': 5.9 };
const CURVED = 2000;       // m: a wider curve is straight for a gate's rods
const world = (x, z, y) => new THREE.Vector3(x, z, -y);
const supplyOf = (a) => /^(ÚD|NB) /.exec(a.rec?.label ?? '')?.[1] ?? null;
const wireKey = (w) => `${w.at.x.toFixed(1)},${w.at.z.toFixed(1)}`;
const GATE_TRACK = 1.6; // m
const gateSag = (kind) => (kind === 'portal' ? DIM.portalSag : DIM.archSag);

const MAKE = {
  'mast:three-step': (far) => steppedMast(DIM.threeStep, far),
  'mast:three-step-light': (far) => steppedMast(DIM.threeStepLight, far),
  'mast:two-step': (far) => steppedMast(DIM.twoStep, far),
  'mast:octagon': octagonalMast,
  'mast:heb': hebMast,
  'arm:short': (far) => arm(ARM_CLASSES.short, far),
  'arm:mid': (far) => arm(ARM_CLASSES.mid, far),
  'arm:long': (far) => arm(ARM_CLASSES.long, far),
  'rope-end': (far) => (far ? null : ropeEnd(DIM.insulatorAt)),
  'rope-end:near': (far) => (far ? null : ropeEnd(DIM.insulatorNear)),
  rosette,
  lamp,
  'pull-off': pullOff,
  seat: (far) => (far ? null : new Solid().paint(WHITE).turned([0, -0.17, 0], [0, 1, 0], [[0.03, 0], [0.045, 0.06], [0.02, 0.18]], 6, 3)),
  section,
  diamond,
  cable,
  bead,
  arrester,
  'gate:arch': arch,
  'gate:twin': twin,
  'gate:portal': portal,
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
  constructor() { this.parts = new Map(); this.ropes = []; this.lines = []; this.fed = new Map(); this.done = new Set(); }

  put(key, at, turn, scale, paint) {
    if (!this.parts.has(key)) this.parts.set(key, []);
    this.parts.get(key).push([new THREE.Matrix4().compose(at, turn, scale), paint]);
  }

  // a mast from its foot to `height` m over it; `turn` (rad about y) matters for the H and the octagon only
  mast(kind, foot, height, paint = PAINTS.grey, turn = 0) {
    this.put(`mast:${kind}`, foot, new THREE.Quaternion().setFromAxisAngle(Y, turn), new THREE.Vector3(1, height / DIM.mastHeight, 1), paint);
  }

  // a level arm from the mast's axis at `at` to `tip`; its stays from `stayAt` m up (the world's height) on the mast, a
  // long arm's second one to `mid` m out, over its nearer wire
  arm(at, tip, stayAt, mid = null) {
    const d = new THREE.Vector3(tip.x - at.x, 0, tip.z - at.z), L = d.length() || 1e-3, u = d.divideScalar(L);
    const cls = armClass(L);
    this.put(`arm:${cls}`, at, new THREE.Quaternion().setFromUnitVectors(X, u), new THREE.Vector3(L / ARM_CLASSES[cls], 1, 1), ROD);
    const top = new THREE.Vector3(at.x, stayAt, at.z).addScaledVector(u, 0.09);
    const eye = L * (1 - DIM.stayIn / ARM_CLASSES[cls]), feet = L > DIM.farStay ? [eye, mid ?? L * 0.45] : [eye]; // (at the eye as stretched)
    for (const x of feet) this.ropes.push(top, at.clone().addScaledVector(u, x));
  }

  // the height of an arm its wires ask for (`bracket`)
  armY(at, wires) { return Math.min(at.y, Math.max(...wires.map((w) => w.at.y)) + DIM.armOver); }

  // an arm at the height its wires ask, never over the span's own (a wire hung low under a structure keeps its arm by it):
  // `at` the span's height on the mast, `tip` the arm's end, `wires` [{ at (the contact wire), hx, hz (the way it runs), on(d) (the wire d m on) }],
  // each hung from the arm by a short V. Returns the height the mast has to reach (the world's).
  bracket(at, tip, wires) {
    const y = this.armY(at, wires), stay = y + DIM.stayUp;
    const out = wires.map((w) => Math.hypot(w.at.x - at.x, w.at.z - at.z));
    this.arm(at.clone().setY(y), tip, stay, wires.length > 1 ? Math.min(...out) : null);
    for (const w of wires) for (const k of [-1, 1]) this.ropes.push(w.at.clone().setY(y), w.on(k * DIM.vee));
    return stay + DIM.underTop;
  }

  // the ends of a span rope between two supports, none in the air (`aAir`, `bAir`: a node between a bridge's poles)
  span(P, aAir = false, bAir = false) {
    const n = P.length - 1;
    if (!aAir) this.ropeEnd(P[0], P[1]);
    if (!bAir) this.ropeEnd(P[n], P[n - 1]);
  }

  // a mast's height for one that has to reach `asked` m over its foot, its rope tied `tie` m over it: on a slope or a wall's
  // top well above the track only the mast's upper part stands out of the ground
  mastHeight(asked, tie = Infinity) {
    const [low, full] = DIM.sunk, f = Math.min(1, Math.max(0, (tie - low) / (full - low)));
    return Math.max(asked, asked + (DIM.mastHeight - asked) * f);
  }

  // a mast standing in the ground at `foot`, whole: where mastHeight() is less than its length its foot is under the ground.
  // How far it stands out of the ground
  stand(kind, foot, asked, tie, paint) {
    const h = this.mastHeight(asked, tie);
    this.mast(kind, foot.clone().setY(foot.y + Math.min(0, h - DIM.mastHeight)), Math.max(DIM.mastHeight, h), paint);
    return h;
  }

  // the end of a rope from `at` towards `to`
  ropeEnd(at, to) {
    const u = to.clone().sub(at), L = u.length() - DIM.insulator[0];
    if (L < DIM.insulatorNear) return;
    u.normalize();
    this.put(L > DIM.insulatorAt ? 'rope-end' : 'rope-end:near', at, new THREE.Quaternion().setFromUnitVectors(X, u), ONE, ROD);
  }

  // a rosette on a wall, facing `out`, away from it
  rosette(at, out) {
    const u = new THREE.Vector3(out.x, 0, out.z).normalize();
    this.put('rosette', at, new THREE.Quaternion().setFromUnitVectors(X, u), ONE, CAST);
  }

  // a street lamp on a mast's top, reaching towards `turn` (rad about y)
  lamp(top, turn, paint = PAINTS.grey) { this.put('lamp', top, new THREE.Quaternion().setFromAxisAngle(Y, turn), ONE, paint); }

  // a gate standing on a and b, its top `height` m over a
  gate(kind, a, b, height, paint = PAINTS.grey) {
    const d = new THREE.Vector3(b.x - a.x, 0, b.z - a.z), L = d.length();
    const [w, h] = kind === 'portal' ? [DIM.portalSpan, DIM.portalHeight] : [DIM.archSpan, DIM.archHeight];
    this.put(`gate:${kind}`, a.clone().addScaledVector(d, 0.5), new THREE.Quaternion().setFromUnitVectors(X, d.divideScalar(L)), new THREE.Vector3(L / w, height / h, 1), paint);
  }

  // where a gate's rope is tied to its legs (p by a, q by b), and the gate's own foot and height
  ties(kind, a, b, hz, over) {
    const [w, h, top] = kind === 'portal' ? [DIM.portalSpan, DIM.portalHeight, DIM.portalOver] : [DIM.archSpan, DIM.archHeight, DIM.archOver];
    const foot = a.y <= b.y ? a.clone() : a.clone().setY(b.y), height = hz - over + top - foot.y;
    const x = legAt(kind, (hz - foot.y) * h / height), mid = a.clone().add(b).multiplyScalar(0.5).setY(hz);
    const u = new THREE.Vector3(b.x - a.x, 0, b.z - a.z), L = u.length();
    u.divideScalar(L);
    return { foot, height, mid, u, p: mid.clone().addScaledVector(u, -x * L / w), q: mid.clone().addScaledVector(u, x * L / w) };
  }

  // a gate over the track with its span rope: `hz` the height it is tied to the legs at, `over` that height over the rail
  // (tools/tile_features.py GATE_OVER). The rope runs between the legs' inner faces there, an insulator near each, and
  // sags to its wires (level between them: the two tracks lie GATE_TRACK m either side of the middle, near enough). A
  // twin's two arches carry a rope each (no photo shows a twin's ropes close by)
  gateSpan(kind, a, b, hz, over) {
    const { foot, height, p, q, mid, u } = this.ties(kind, a, b, hz, over);
    this.gate(kind, foot, b, height, kind === 'portal' ? PAINTS.black : PAINTS.grey);
    const low = mid.clone().setY(hz - gateSag(kind)), m = low.clone().addScaledVector(u, -GATE_TRACK), n = low.clone().addScaledVector(u, GATE_TRACK);
    const f = new THREE.Vector3(-u.z, 0, u.x).multiplyScalar(DIM.twinApart / 2);
    for (const k of kind === 'twin' ? [-1, 1] : [0]) {
      const [P, M, N, Q] = [p, m, n, q].map((v) => v.clone().addScaledVector(f, k));
      this.ropes.push(P, M, M, N, N, Q);
      this.lines.push({ P: [P, M, N, Q] });
      this.ropeEnd(P, M); this.ropeEnd(Q, N);
    }
  }

  // where the two feeder lines lie on an arch: its feet's places, the height its rope is tied at, `over` that over the rail
  linePoints(a, b, hz, over) {
    const u = new THREE.Vector3(b.x - a.x, 0, b.z - a.z), k = DIM.lineAt / DIM.archSpan, y = hz - over + DIM.archOver - DIM.lineUnder;
    return [-k, k].map((f) => a.clone().addScaledVector(u, 0.5 + f).setY(y));
  }

  // the feeder lines from one arch to the next, each on its insulator
  gateLines(p, q) {
    if (p[0].distanceTo(q[0]) + p[1].distanceTo(q[1]) > p[0].distanceTo(q[1]) + p[1].distanceTo(q[0])) q = [q[1], q[0]];
    for (const i of [0, 1]) this.ropes.push(p[i], q[i]);
  }
  lineSeat(p) { for (const at of p) this.put('seat', at, new THREE.Quaternion(), ONE, ROD); }

  // a wire hung in a gate: `wire` as bracket()'s, `hz` the height the gate's rope is tied at, `out` across the wire, to the outer side of a curve. An arch's rope takes it by a V in the rope's own plane; a portal's
  // by a hanger and two oblique ropes along the wire, held sideways by a rod on the outer side
  gateHang(kind, wire, hz, out) {
    const at = wire.at, rope = hz - gateSag(kind), y = Math.max(rope, at.y + 0.05), step = (v, d, h) => at.clone().addScaledVector(v, d).setY(h);
    if (kind !== 'portal') {
      for (const k of kind === 'twin' ? [-1, 1] : [0]) {
        const foot = wire.on(k * DIM.twinApart / 2);
        for (const s of [-1, 1]) this.ropes.push(foot, foot.clone().addScaledVector(out, s * DIM.bridle).setY(y));
      }
      return;
    }
    this.ropes.push(at, step(out, 0, y));
    for (const s of [-1, 1]) this.ropes.push(step(out, 0, y), wire.on(s * DIM.oblique));
    this.put('pull-off', at, new THREE.Quaternion().setFromUnitVectors(X, out), ONE, ROD);
    this.ropes.push(step(out, DIM.pullOff, at.y + 0.19), step(out, DIM.pullOff + 0.06, y));
  }

  // a cable through the points `P`
  lay(P) {
    for (let i = 1; i < P.length; i++) {
      const d = P[i].clone().sub(P[i - 1]), L = d.length();
      if (L > 1e-3) this.put('cable', P[i - 1], new THREE.Quaternion().setFromUnitVectors(X, d.divideScalar(L)), new THREE.Vector3(L, 1, 1), SHEATH);
    }
  }

  // whether an anchor (src/tileOverhead.js spans) is a gate's foot
  isGate(a) { return !!a && a.hz !== null && GATE_OVER[a.style] !== undefined; }

  // a tile's gates, each drawn once with its span rope, by the tile of its foot farther west, whose record has the other's
  // place in `ties` (13 of 81 stand across a tiles' border); over the arches each track's feeder line to the next one the
  // build names (tools/tile_features.py gate_lines). How many
  drawGates(supports) {
    let n = 0;
    for (const o of supports) {
      const [x, y] = o.ties?.[0] ?? [], over = GATE_OVER[o.style];
      if (over === undefined || (o.hz ?? null) === null || x === undefined || (x - o.x || y - o.y) < 0) continue;
      const z = o.gz ?? o.hz - over, a = world(o.x, z, o.y), b = world(x, z, y);
      this.gateSpan(o.style.slice(5), a, b, o.hz, over);
      n++;
      if (o.style === 'gate:portal') continue;
      const p = this.linePoints(a, b, o.hz, over), next = o.ties[1];
      this.lineSeat(p);
      if (next) this.gateLines(p, this.linePoints(world(next[0], 0, next[1]), world(next[2], 0, next[3]), next[4], over));
    }
    return n;
  }

  // a wire under a gate, whose feet are a and b (one of them in this tile at least): hung, and fed where the gate is numbered so.
  // `t` the track there, way(d) the track d m on. The rods lie to the outer side of a curve; on the straight, R over
  // CURVED m, to the west: both tracks' to one side
  gateWire(a, b, pair, wire, t, way) {
    const kind = a.style.slice(5), y = a.hz - gateSag(kind);
    for (const s of a === b ? [a] : [a, b]) if (supplyOf(s)) {
      const over = GATE_OVER[s.style], z = s.gz ?? s.hz - over, [x2, y2] = s.rec.ties?.[0] ?? [s.x, s.y];
      const p = this.ties(kind, world(s.x, z, s.y), world(x2, z, y2), s.hz, over).p, d = Math.hypot(wire.at.x - p.x, wire.at.z - p.z);
      this.feed(s, pair ?? 'gate', wire, p, [[0, s.hz], [Math.max(0.5, d - 2 * GATE_TRACK), y], [d + 9, y]]);
    }
    const p = way(-12) || t, q = way(12) || t, turn = p.hx * q.hy - p.hy * q.hx;
    const k = Math.abs(turn) > 24 / CURVED ? Math.sign(turn) : -(Math.sign(t.hy) || Math.sign(-t.hx));
    this.gateHang(kind, wire, a.hz, world(t.hy * k, 0, -t.hx * k));
  }

  // a wire at a support DPP numbers as a section insulator's, ÚD, or a feeding point's, NB: the wires of the span or the arm
  // (`rope` names it) that its record names first get the equipment, those it holds besides do not. `at` where the rope or the arm
  // meets the support, `line` the heights of what carries the cables, [[m from the support, height], ...]; `end`, a rope's
  // other end: the cables hang on a rope of their own over it
  feed(a, rope, wire, at, line, end = null) {
    const kind = supplyOf(a);
    if (!kind) return;
    const k = `${a.x},${a.y}|${rope}`;
    if (!this.fed.has(k)) this.fed.set(k, { a, kind, at, line, end, own: false, wires: [] });
    const f = this.fed.get(k);
    f.own ||= a.own; f.wires.push(wire);
  }

  // the supply of the tile's supports (`poles`: "x,y" -> { zg, top }, a mast's foot and the height asked of it, raised here
  // to what the supply needs): how many of each kind. One insulator a wire: a span may have a ÚD at both its ends
  supplies(poles) {
    const n = { 'ÚD': 0, NB: 0 };
    for (const f of this.fed.values()) {
      if (!f.own) continue;
      const wires = f.wires.filter((w) => { const k = f.kind + wireKey(w); return !this.done.has(k) && this.done.add(k); });
      if (!wires.length) continue;
      this.supply(f.kind, f.at, this.isGate(f.a) ? null : world(f.a.x, f.a.gz ?? poles.get(`${f.a.x},${f.a.y}`)?.zg ?? f.at.y - 6.74, f.a.y), wires, f.line, f.end);
      const asks = (p, y) => { if (p) p.top = Math.max(p.top, y); };
      asks(poles.get(`${f.a.x},${f.a.y}`), f.at.y + DIM.arresterUp + 0.15);
      if (f.end) asks(poles.get(`${f.end.x},${-f.end.z}`), f.end.y + DIM.ropeUp + 0.1);
      n[f.kind]++;
    }
    return n;
  }

  // a section insulator hangs by its own V: the height of its hook over the wire, where the wire has one
  hookAt(wire) { return this.done.has(`ÚD${wireKey(wire)}`) ? DIM.hook : undefined; }

  // the supply at a support: `kind` 'ÚD' (a section insulator in each wire, the cables bridging it, the sign between the
  // wires) or 'NB' (a feeding point, a cable to each wire). `at` where the rope or the arm meets the support, `foot` its
  // foot (null at a gate, whose legs lean: the cables down them and what stands on a mast are left out), `wires` as
  // bracket()'s, `line` the heights of the rope or the arm that carries it, [[m from the support, height], ...]; `end` a
  // span's rope's other end: the cables run along a rope of their own ropeUp over it, else along the arm or the gate's rope
  supply(kind, at, foot, wires, line, end = null) {
    const all = wires.map((w) => ({ ...w, d: Math.hypot(w.at.x - at.x, w.at.z - at.z) })).sort((a, b) => a.d - b.d), far = all[all.length - 1];
    if (!far || far.d < 0.5) return;
    const u = new THREE.Vector3((far.at.x - at.x) / far.d, 0, (far.at.z - at.z) / far.d), v = new THREE.Vector3(-u.z, 0, u.x), over = line[0][1], up = end ? DIM.ropeUp : DIM.cable;
    const under = (d) => {
      const i = line.findIndex((p) => p[0] >= d);
      if (i < 1) return i ? line[line.length - 1][1] : over;
      const [a, b] = [line[i - 1], line[i]];
      return a[1] + (b[1] - a[1]) * (d - a[0]) / (b[0] - a[0]);
    };
    const on = (d, k = 0) => at.clone().setY(under(d) + up).addScaledVector(u, d).addScaledVector(v, k * DIM.pair / 2);
    const turn = new THREE.Quaternion().setFromUnitVectors(X, u), side = foot?.clone().addScaledVector(u, -0.2), back = at.clone().addScaledVector(u, -0.2);
    if (end) for (let i = 1; i < line.length; i++) this.ropes.push(...[line[i - 1], line[i]].map(([d, y]) => at.clone().lerp(end, d / line[line.length - 1][0]).setY(y + up)));
    // (the pair along the rope to the farthest wire, clamped to it; down the support's outer side to the ground)
    for (const k of [-1, 1]) this.lay([...(foot ? [side.clone(), back.clone().setY(over + up - 0.35)].map((q) => q.addScaledVector(v, k * DIM.pair / 2)) : []), on(0.12, k), ...all.map((w) => on(w.d, k))]);
    for (let d = 0.6; d < far.d - 0.2; d += DIM.beads) this.put('bead', on(d), new THREE.Quaternion().setFromUnitVectors(X, on(d + 0.1).sub(on(d - 0.1)).normalize()), ONE, SHEATH);
    if (foot) this.put('arrester', at.clone().setY(over + DIM.arresterUp), turn, ONE, 0xffffff);
    for (const w of all) {
      const top = on(w.d);
      // (a cable leaves the rope downwards and comes to its clamp along the wire: a quarter of an ellipse)
      for (const k of kind === 'ÚD' ? [-1, 1] : [1]) {
        const clamp = w.on(k * (kind === 'ÚD' ? DIM.bridgeAt : DIM.feedAt)), low = clamp.y + 0.03;
        this.lay(Array.from({ length: 6 }, (_, i) => { const f = Math.PI / 2 * i / 5; return top.clone().lerp(clamp, 1 - Math.cos(f)).setY(top.y - (top.y - low) * Math.sin(f)); }));
      }
      if (kind === 'ÚD') this.put('section', w.at, new THREE.Quaternion().setFromUnitVectors(X, w.on(0.5).sub(w.on(-0.5)).normalize()), ONE, 0xffffff);
    }
    if (kind === 'ÚD') {
      const near = all[0], mid = near.at.clone().add(far.at).multiplyScalar(0.5).setY(under((near.d + far.d) / 2) - 0.05);
      if (near === far) mid.addScaledVector(u, -0.9); // (one track: beside its wire, towards the support)
      this.put('diamond', mid, new THREE.Quaternion().setFromUnitVectors(X, new THREE.Vector3(far.hx, 0, far.hz)), ONE, 0xffffff);
    }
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
const SIZE = { 'rope-end': 0.21, 'rope-end:near': 0.21, rosette: 0.24, 'pull-off': 0.21, section: 0.3, seat: 0.18, diamond: 0.4, cable: 0.21, bead: 0.1, arrester: 0.21, 'arm:short': 1, 'arm:mid': 1, 'arm:long': 1 };
