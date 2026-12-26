// SPDX-License-Identifier: AGPL-3.0-or-later
// The street's signal heads as drawn (D2): the cars' (a grey pole, a black housing with its backplate, three lamps, red
// at the top) and the walkers' (a narrower housing, two square lamps). Each kind is two instanced meshes, its solid
// parts and its lamps, and only the heads within REACH of the camera are among the instances (#908): the city's 5,800
// were 270,000 triangles of every main and every mirror picture, and one light's change sent the colours of them all.
import * as THREE from 'three';
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js';

export const REACH = 400; // m from the camera a head is drawn to: a backplate is two pixels wide there (1080 lines, 50 degrees)
const STEP = 20;          // m the camera moves before the heads round it are found again (they are kept to REACH + STEP)
const RED = 0xff2a1a, GREEN = 0x2bff6a, RED_OFF = 0x2a0806, GREEN_OFF = 0x05220e;

const painted = (g, hex) => {
  const c = new THREE.Color(hex), n = g.attributes.position.count, a = new Float32Array(3 * n);
  for (let i = 0; i < n; i++) c.toArray(a, 3 * i);
  g.deleteAttribute('uv');
  return g.setAttribute('color', new THREE.BufferAttribute(a, 3));
};
// solid: the parts that do not change, lamp: one lamp's face, at: each lamp's height, out: how far it stands before the
// pole, on: by aspect, which lamps are lit
const KINDS = {
  car: () => ({
    solid: [painted(new THREE.CylinderGeometry(0.06, 0.07, 3.3, 6).translate(0, 1.65, 0), 0x6f7377),
      painted(new THREE.BoxGeometry(0.34, 0.95, 0.24).translate(0, 2.85, -0.02), 0x161616),
      painted(new THREE.BoxGeometry(0.56, 1.18, 0.02).translate(0, 2.85, -0.15), 0x101010)],
    lamp: new THREE.CircleGeometry(0.11, 12), at: [3.15, 2.85, 2.55], out: 0.105,
    lit: [RED, 0xffb000, GREEN], off: [RED_OFF, 0x2a1f04, GREEN_OFF],
    on: { red: [1, 0, 0], redamber: [1, 1, 0], amber: [0, 1, 0], green: [0, 0, 1], dark: [0, 0, 0] } }),
  walk: () => ({
    solid: [painted(new THREE.CylinderGeometry(0.05, 0.06, 2.6, 6).translate(0, 1.3, 0), 0x6f7377),
      painted(new THREE.BoxGeometry(0.28, 0.62, 0.2).translate(0, 2.3, 0.02), 0x161616)],
    lamp: new THREE.PlaneGeometry(0.2, 0.2), at: [2.45, 2.16], out: 0.125,
    lit: [RED, GREEN], off: [RED_OFF, GREEN_OFF], on: { red: [1, 0], green: [0, 1], dark: [0, 0] } }),
};

export class StreetLights {
  // heads: [{ x, z, h, face }] in world coordinates (h: the ground's height, null until it is known: the head is not
  // drawn; face: the turn about Y that points the lamps, local +Z, at whom they are for); kind: 'car' | 'walk'
  constructor(heads, kind) {
    const K = this.kind = KINDS[kind](), n = Math.max(1, heads.length);
    this.heads = heads;
    this.h = heads.map((h) => h.h ?? null);
    this.aspect = new Array(heads.length).fill('red');
    this.slot = new Int32Array(heads.length).fill(-1); // where a head is among the instances, -1: not drawn
    this.shown = [];                                   // the heads drawn, by slot
    this.lit = K.lit.map((c) => new THREE.Color(c)); this.off = K.off.map((c) => new THREE.Color(c));
    this.solid = new THREE.InstancedMesh(mergeGeometries(K.solid), new THREE.MeshLambertMaterial({ vertexColors: true }), n);
    this.lamps = new THREE.InstancedMesh(K.lamp, new THREE.MeshBasicMaterial({ color: 0xffffff }), n * K.at.length);
    this.lamps.instanceColor = new THREE.InstancedBufferAttribute(new Float32Array(3 * n * K.at.length), 3);
    this.group = new THREE.Group();
    this.group.name = `street lights: ${kind}`;
    this.group.visible = false;
    for (const m of [this.solid, this.lamps]) { m.count = 0; m.boundingSphere = new THREE.Sphere(); this.group.add(m); }
    this.x = this.z = NaN; // the camera's place the instances are for
    this.stale = true;
    this._box = new THREE.Box3(); this._p = new THREE.Vector3();
  }

  // A head's ground height, once its tile is there
  place(i, h) { this.h[i] = h ?? null; this.stale = true; }

  set(i, aspect) {
    if (this.aspect[i] === aspect) return;
    this.aspect[i] = aspect;
    if (this.slot[i] < 0) return;
    this._colour(this.slot[i]);
    this._send(this.lamps.instanceColor, 3 * this.lamps.count);
  }

  // The heads round the camera at (x, z) are the ones drawn; nothing to do while it has hardly moved
  near(x, z) {
    if (!this.stale && Math.hypot(x - this.x, z - this.z) < STEP) return;
    this.stale = false; this.x = x; this.z = z;
    const H = this.heads, S = this.shown, L = this.kind.at, out = this.kind.out, A = this.solid.instanceMatrix.array, B = this.lamps.instanceMatrix.array;
    for (const i of S) this.slot[i] = -1;
    S.length = 0;
    this._box.makeEmpty();
    for (let i = 0; i < H.length; i++) {
      const h = H[i], y = this.h[i], dx = h.x - x, dz = h.z - z;
      if (y === null || dx * dx + dz * dz > (REACH + STEP) ** 2) continue;
      const k = S.length, c = Math.cos(h.face), s = Math.sin(h.face);
      this.slot[i] = k; S.push(i);
      turned(A, 16 * k, c, s, h.x, y, h.z);
      for (let j = 0; j < L.length; j++) turned(B, 16 * (k * L.length + j), c, s, h.x + s * out, y + L[j], h.z + c * out);
      this._colour(k);
      this._box.expandByPoint(this._p.set(h.x, y, h.z));
    }
    const n = S.length;
    this.group.visible = n > 0;
    this.solid.count = n; this.lamps.count = n * L.length;
    if (!n) return;
    for (const m of [this.solid, this.lamps]) { this._box.getBoundingSphere(m.boundingSphere); m.boundingSphere.radius += 4; }
    this._send(this.solid.instanceMatrix, 16 * n);
    this._send(this.lamps.instanceMatrix, 16 * n * L.length);
    this._send(this.lamps.instanceColor, 3 * n * L.length);
  }

  _colour(k) {
    const on = this.kind.on[this.aspect[this.shown[k]]], C = this.lamps.instanceColor.array, n = on.length;
    for (let j = 0; j < n; j++) (on[j] ? this.lit : this.off)[j].toArray(C, 3 * (k * n + j));
  }
  // (only what is drawn goes to the GPU, not the room for every head)
  _send(a, count) { a.clearUpdateRanges(); a.addUpdateRange(0, count); a.needsUpdate = true; }
}

// The matrix of a turn about Y (its cosine and sine) at a place, column by column
function turned(E, o, c, s, x, y, z) {
  E[o] = c; E[o + 1] = 0; E[o + 2] = -s; E[o + 3] = 0;
  E[o + 4] = 0; E[o + 5] = 1; E[o + 6] = 0; E[o + 7] = 0;
  E[o + 8] = s; E[o + 9] = 0; E[o + 10] = c; E[o + 11] = 0;
  E[o + 12] = x; E[o + 13] = y; E[o + 14] = z; E[o + 15] = 1;
}
