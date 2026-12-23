// SPDX-License-Identifier: AGPL-3.0-or-later
// The lamps' common parts (#436), for every tram model: the indicators' rhythm and the high beams' glow.
import * as THREE from 'three';

// ČKD 1-38-370444 F, §7.5 and DPP p.7. The driver normally leaves the tails on even by day (#436).
// BK10 follows the pedal, including its parking latch. K2 bypasses it. K1 (wire 268) adds the inner pair.
export function tramLights(tram, lamps) {
  const { eq, trackMagnets: track } = tram, control = eq.control;
  const highBeam = lamps.high || lamps.held;
  return { control, braking: control && (eq.stopContact || track >= 1), track, reverse: control && eq.direction === -1,
    tail: lamps.night, head: control || highBeam, highBeam };
}

// Partial poses (e.g. just the doors) leave the other circuits alone. AI cars have no pedal equipment
// and give us an ordinary stop command only. The lower corner lens has two levels, tail and stop.
export function updateLights(st, { control, braking, track, reverse, tail, head, signals }) {
  if (control !== undefined) st.control = control;
  if (braking !== undefined) st.braking = braking;
  if (track !== undefined) st.track = track;
  if (reverse !== undefined) st.reverse = reverse;
  if (tail !== undefined) st.tail = tail;
  if (head !== undefined) st.head = head;
  if (signals !== undefined) st.signals = signals;
}

export function lightsForCar(k, { control = true, braking, track = 0, reverse, tail = true, head = true, signals = {} }) {
  return { head: !k && head, pos: !k && tail, corner: control && (braking || track > 0) ? 2 : tail ? 1 : 0,
    extra: track >= 2, rev: !!reverse, indL: !!signals.left, indR: !!signals.right };
}

export function mergeLamps(L, fns, mergeGeometries) {
  const g = mergeGeometries(L);
  let at = 0;
  g.userData.lamps = L.map((p, i) => { const n = p.attributes.position.count, r = { fn: fns[i], start: at, count: n }; at += n; return r; });
  return g;
}

// A car's lamps: its own copy of the lamps' colours, each function lit or dimmed to LAMP_DIM of its colour when
// its state changes. A lamp off shows its lens, darker; the reflectors are not lamps and stay as they are.
const LAMP_DIM = 0.2;
// a lamp lit at twice its colour, not tone mapped: as bright as the hybrid's glows (maintainer,
// 2026-11-10)
const LAMP_LIT = 2;
export function carLamps(shared) {
  const geo = shared.clone(), lit = shared.attributes.color.array, byFn = {};
  geo.userData = {}; // (its own: disposeModel frees it; clone shares the userData)
  for (const r of shared.userData.lamps) (byFn[r.fn] ||= []).push(r);
  delete byFn.refl;
  return { geo, lit, byFn, on: {} };
}
export function setLamps(lp, want) {
  const C = lp.geo.attributes.color;
  let dirty = false;
  for (const [fn, ranges] of Object.entries(lp.byFn)) {
    const on = want[fn] || false;
    if (lp.on[fn] === on) continue;
    lp.on[fn] = on;
    dirty = true;
    const k = !on ? LAMP_DIM : fn === 'corner' && on === 1 ? 0.75 : LAMP_LIT;
    for (const { start, count } of ranges) for (let i = start * 3; i < (start + count) * 3; i++) C.array[i] = lp.lit[i] * k;
  }
  if (dirty) C.needsUpdate = true;
}

// the indicators blink 1.5 times a second, lit half of it (UN ECE R48: 90 +- 30 flashes a minute)
export const BLINK_HZ = 1.5;
// the sides lit at time t (s) for an indicator state: 'left', 'right', 'hazard' or none
// (`out`: an object written over instead of a new one)
export function signalsAt(indicate, t, out = null) {
  const on = !!indicate && ((t * BLINK_HZ) % 1 + 1) % 1 < 0.5, o = out || { left: false, right: false };
  o.left = on && indicate !== 'right'; o.right = on && indicate !== 'left';
  return o;
}

// The high beams by day: a soft glow over each headlight (an additive radial gradient, so it brightens what is
// behind it and has no edge), drawn only while they are on. `points`: the headlights' centres in the car's frame,
// facing +z.
let glow = null;
function glowTexture() {
  if (glow) return glow;
  const cv = document.createElement('canvas');
  cv.width = cv.height = 64;
  const g = cv.getContext('2d'), r = g.createRadialGradient(32, 32, 0, 32, 32, 32);
  r.addColorStop(0, 'rgba(255,255,255,1)'); r.addColorStop(0.25, 'rgba(255,250,235,0.85)');
  r.addColorStop(0.6, 'rgba(255,240,210,0.25)'); r.addColorStop(1, 'rgba(255,240,210,0)');
  g.fillStyle = r; g.fillRect(0, 0, 64, 64);
  glow = new THREE.CanvasTexture(cv);
  glow.colorSpace = THREE.SRGBColorSpace;
  glow.userData.shared = true;
  return glow;
}
export function beamsMesh(points, size = 0.75) {
  const g = new THREE.BufferGeometry(), pos = [], uv = [], idx = [];
  for (const [x, y, z] of points) {
    const i = pos.length / 3, h = size / 2;
    pos.push(x - h, y - h, z, x + h, y - h, z, x + h, y + h, z, x - h, y + h, z);
    uv.push(0, 0, 1, 0, 1, 1, 0, 1);
    idx.push(i, i + 1, i + 2, i, i + 2, i + 3);
  }
  g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3));
  g.setAttribute('uv', new THREE.Float32BufferAttribute(uv, 2));
  g.setIndex(idx);
  const m = new THREE.Mesh(g, new THREE.MeshBasicMaterial({ map: glowTexture(), transparent: true, blending: THREE.AdditiveBlending, depthWrite: false }));
  m.name = 'beams';
  m.visible = false;
  return m;
}
