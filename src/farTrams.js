// SPDX-License-Identifier: AGPL-3.0-or-later
// The timetable's trams far from the camera, all in three draws (#908). A hybrid T3 car near the player is 69 meshes, and
// at Palackého náměstí about 28 sets stand or drive within the 800 m they are drawn in: some 900 of the page's 1,200 draw
// calls went to trams mostly a few dozen pixels long. From FAR_PX px a metre down (about 95 m off on a 1080 px screen) a
// set is drawn from here instead: every car an instance of one geometry, the car's own full level merged with its saloon,
// with what its state moves told apart by the vertex and set by the instance:
// - the doors shut or open (its leaves in both places, the ones not wanted folded away; the 2 s they take are not drawn),
// - the collector at the wire's height (its frame drawn lower or higher as a whole, not folded),
// - the lamps: the brake, tail, head and position lamps and the indicators, as src/lamps.js lights them,
// - the cards in the leading car, blank at their mean colour as the number plates are (a digit is under 2 px there); the
//   fleet numbers are left out.
// A set's own model stays as it is while it is drawn here, hidden: nothing of it is posed, walked or drawn, and it is
// posed again as it comes near (src/cityTrams.js CityTrams.near's `far`).
import * as THREE from 'three';
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js';
import { makeT3, poseT3, disposeModel, CONTACT_WIRE, RAIL_TOP } from './models.js';
import { lightsForCar } from './lamps.js';

export const FAR_PX = 10, NEAR_PX = 12; // px a metre: far under the first, near again over the second (no flicker between)
export const MAX = 160;                 // cars drawn far at most; a set past it stays at its own model
const REACH = 9;                        // m round a car's middle that hold all of it (its collector and couplers too)
const FN = ['corner', 'extra', 'rev', 'head', 'pos', 'indL', 'indR'];
const DIM = 0.2, LIT = 2, TAIL = 0.75;  // (src/lamps.js setLamps)
const SHOW = { always: 0, shut: 1, open: 2, lead: 3 };

const filled = (n, v) => new THREE.BufferAttribute(new Float32Array(n).fill(v), 1);

// a texture's mean colour (linear), its clear parts left out; null where it is mostly clear
function meanOf(map) {
  const c = document.createElement('canvas');
  c.width = c.height = 32;
  const x = c.getContext('2d', { willReadFrequently: true });
  x.drawImage(map.image, 0, 0, 32, 32);
  const d = x.getImageData(0, 0, 32, 32).data, out = new THREE.Color(0, 0, 0), q = new THREE.Color();
  let w = 0;
  for (let i = 0; i < d.length; i += 4) {
    const a = d[i + 3] / 255;
    q.setRGB(d[i] / 255, d[i + 1] / 255, d[i + 2] / 255, THREE.SRGBColorSpace);
    out.r += q.r * a; out.g += q.g * a; out.b += q.b * a; w += a;
  }
  return w < 0.5 * 32 * 32 ? null : out.multiplyScalar(1 / w);
}
// a texture's colour at each of a mesh's corners (linear), read from it at 64 px: the lamps' and the collector's
function texels(map, uv) {
  const n = 64, c = document.createElement('canvas');
  c.width = c.height = n;
  const x = c.getContext('2d', { willReadFrequently: true });
  x.drawImage(map.image, 0, 0, n, n);
  const d = x.getImageData(0, 0, n, n).data, out = new Float32Array(uv.count * 3), q = new THREE.Color();
  const at = (t) => Math.min(n - 1, Math.floor((t - Math.floor(t)) * n));
  for (let i = 0; i < uv.count; i++) {
    const v = uv.getY(i), k = 4 * (at(map.flipY ? 1 - v : v) * n + at(uv.getX(i)));
    q.setRGB(d[k] / 255, d[k + 1] / 255, d[k + 2] / 255, THREE.SRGBColorSpace);
    out[3 * i] = q.r; out[3 * i + 1] = q.g; out[3 * i + 2] = q.b;
  }
  return out;
}

// a mesh's geometry in its car's frame: position, normal, colour, and `part`: [when it shows, whether it is the collector's]
function part(o, inv, show, pan) {
  const src = o.geometry, g = new THREE.BufferGeometry(), P = src.attributes.position, n = P.count, m = o.material;
  g.setAttribute('position', P.clone());
  if (src.attributes.normal) g.setAttribute('normal', src.attributes.normal.clone());
  g.setIndex(src.index ? src.index.clone() : [...Array(n).keys()]);
  const colour = new Float32Array(3 * n), C = m.vertexColors ? src.attributes.color : null;
  const card = m.map && m.map.image instanceof HTMLCanvasElement, mean = card ? meanOf(m.map) : null;
  const tex = m.map && !card && src.attributes.uv ? texels(m.map, src.attributes.uv) : null;
  for (let i = 0; i < n; i++) {
    const r = C ? C.getX(i) : tex ? tex[3 * i] : mean ? mean.r : 1, gr = C ? C.getY(i) : tex ? tex[3 * i + 1] : mean ? mean.g : 1, b = C ? C.getZ(i) : tex ? tex[3 * i + 2] : mean ? mean.b : 1;
    colour[3 * i] = r * m.color.r; colour[3 * i + 1] = gr * m.color.g; colour[3 * i + 2] = b * m.color.b;
  }
  g.setAttribute('color', new THREE.BufferAttribute(colour, 3));
  g.applyMatrix4(new THREE.Matrix4().multiplyMatrices(inv, o.matrixWorld));
  if (!g.attributes.normal) g.computeVertexNormals();
  g.setAttribute('show', filled(n, show));
  g.setAttribute('pan', filled(n, pan ? 1 : 0));
  return g;
}

// A car's lamps: src/lamps.js's own geometry, its functions named by the vertex (`fn`), and the indicators' glows beside
// them. `signals`: the glows' meshes by side, `inv`: from the world to the car's frame (src/nearTrams.js draws them too)
export function lampGeometry(lamps, signals, inv) {
  const g = lamps.clone(), at = new Float32Array(g.attributes.position.count), lit = [g];
  for (const { fn, start, count } of lamps.userData.lamps) at.fill(FN.indexOf(fn), start, start + count);
  g.setAttribute('fn', new THREE.BufferAttribute(at, 1));
  for (const [side, fn] of [['left', 5], ['right', 6]]) for (const o of signals[side]) {
    const q = part(o, inv, 0, false), m = o.material, C = q.attributes.color, e = m.emissive, k = m.emissiveIntensity;
    for (let i = 0; i < C.count; i++) C.setXYZ(i, Math.min(1, C.getX(i) + e.r * k), Math.min(1, C.getY(i) + e.g * k), Math.min(1, C.getZ(i) + e.b * k));
    q.setAttribute('fn', filled(C.count, fn));
    lit.push(q);
  }
  for (const q of lit) for (const a of Object.keys(q.attributes)) if (!['position', 'color', 'fn'].includes(a)) q.deleteAttribute(a);
  return mergeGeometries(lit);
}
// car k's lamps in a set whose lamp state is L (src/lamps.js), as instance i of the two attributes that light them
export function lampLevels(A, B, i, k, L) {
  const on = lightsForCar(k, L);
  A.setXYZW(i, on.corner === 2 ? LIT : on.corner ? TAIL : DIM, on.extra ? LIT : DIM, on.rev ? LIT : DIM, on.head ? LIT : DIM);
  B.setXYZ(i, on.pos ? LIT : DIM, on.indL ? 1 : 0, on.indR ? 1 : 0);
}

// The three geometries of a vehicle's car from a set of its own (one car, posed): the body with its saloon, the glass, the
// lamps. `foot`: the height the collector's frame stands on, `reach`: its contact strip's over that
export function farGeometry(vehicle) {
  const set = makeT3({ line: '22', cars: 1, vehicle, dest: 'Sídliště Řepy', run: '05' }), car = set.userData.cars[0], r = car.userData.rig;
  const { rig, lamps } = set.userData.proto, info = rig.infoPlates || {};
  const under = (o, names) => { for (let q = o; q && q !== car; q = q.parent) if (names.has(q.name)) return true; return false; };
  const leaves = new Set((rig.doors || []).flatMap((d) => d.leaves.flatMap((l) => [l.outer, l.inner])));
  const pan = new Set([rig.pantograph?.root].filter(Boolean)), glows = new Set([...r.brakes, ...r.signals.left, ...r.signals.right]);
  const lead = new Set([info.frontDestination, info.runNumber, 'R_dest', 'R_run'].filter(Boolean)), numbers = new Set(rig.numberPlates || []);
  const body = [], glass = [], wire = CONTACT_WIRE - RAIL_TOP, inv = new THREE.Matrix4(), box = new THREE.Box3();
  try {
    for (const open of [false, true]) {
      poseT3(set, { doors: open ? 1 : 0, collector: wire });
      set.updateMatrixWorld(true);
      inv.copy(car.matrixWorld).invert();
      r.full.traverse((o) => {
        if (!o.isMesh || glows.has(o) || numbers.has(o.name)) return;
        const leaf = under(o, leaves);
        if (open && !leaf) return;
        const g = part(o, inv, leaf ? (open ? SHOW.open : SHOW.shut) : lead.has(o.name) ? SHOW.lead : SHOW.always, under(o, pan));
        if (under(o, pan)) box.expandByObject(o);
        (o.material.userData.glass ? glass : body).push(g);
      });
    }
    const foot = box.isEmpty() ? 0 : box.min.y;
    return { body: mergeGeometries(body), glass: mergeGeometries(glass), lamps: lampGeometry(lamps, r.signals, inv), foot, reach: wire - foot };
  } finally { disposeModel(set); }
}

// the vertex shader's part of it: a corner folded away or the collector's raised before the instance's matrix
const DECL = 'attribute vec3 instancePose;\nattribute float show;\nattribute float pan;';
const fold = (foot) => `#include <begin_vertex>
  transformed.y = mix(transformed.y, ${foot.toFixed(4)} + (transformed.y - ${foot.toFixed(4)}) * instancePose.x, pan);
  transformed *= show < 0.5 ? 1.0 : show < 1.5 ? 1.0 - instancePose.y : show < 2.5 ? instancePose.y : instancePose.z;`;
function patched(mat, key, foot) {
  mat.onBeforeCompile = (sh) => {
    sh.vertexShader = sh.vertexShader.replace('#include <common>', `#include <common>\n${DECL}`).replace('#include <begin_vertex>', fold(foot));
  };
  mat.customProgramCacheKey = () => `far-trams-${key}`;
  return mat;
}
export function lampMaterial() {
  const mat = new THREE.MeshBasicMaterial({ vertexColors: true, toneMapped: false, polygonOffset: true, polygonOffsetFactor: -1, polygonOffsetUnits: -1 });
  mat.onBeforeCompile = (sh) => {
    sh.vertexShader = sh.vertexShader
      .replace('#include <common>', '#include <common>\nattribute float fn;\nattribute vec4 instanceLampA;\nattribute vec3 instanceLampB;')
      .replace('#include <color_vertex>', `#include <color_vertex>\n  float lv = fn < 0.5 ? instanceLampA.x : fn < 1.5 ? instanceLampA.y : fn < 2.5 ? instanceLampA.z : fn < 3.5 ? instanceLampA.w
    : fn < 4.5 ? instanceLampB.x : fn < 5.5 ? instanceLampB.y : instanceLampB.z;\n  vColor.rgb = color * lv;`) // (over three's own: vColor is a vec3 on r160 and a vec4 since r183)
      // (an indicator's glow is there while it is lit, its lens is the body's)
      .replace('#include <begin_vertex>', '#include <begin_vertex>\n  if (fn > 4.5 && lv < 0.5) transformed *= 0.0;');
  };
  mat.customProgramCacheKey = () => 'far-trams-lamps';
  return mat;
}

export class FarTrams {
  // `world`: the scene's group the trams stand in (it does not move)
  constructor(world, vehicle) {
    const G = farGeometry(vehicle);
    this.world = world; this.reach = G.reach; this.foot = G.foot;
    this.group = new THREE.Group();
    this.group.name = 'far trams';
    const pose = this.pose = new THREE.InstancedBufferAttribute(new Float32Array(3 * MAX), 3);
    this.lampA = new THREE.InstancedBufferAttribute(new Float32Array(4 * MAX), 4);
    this.lampB = new THREE.InstancedBufferAttribute(new Float32Array(3 * MAX), 3);
    const make = (geo, mat) => { const m = new THREE.InstancedMesh(geo, mat, MAX); m.count = 0; m.boundingSphere = new THREE.Sphere(); this.group.add(m); return m; };
    G.body.setAttribute('instancePose', pose); G.glass.setAttribute('instancePose', pose);
    G.lamps.setAttribute('instanceLampA', this.lampA); G.lamps.setAttribute('instanceLampB', this.lampB);
    // (the materials of src/rigged.js's paint and glass)
    this.body = make(G.body, patched(new THREE.MeshStandardMaterial({ vertexColors: true, roughness: 0.75, metalness: 0, side: THREE.DoubleSide }), 'body', G.foot));
    this.glass = make(G.glass, patched(new THREE.MeshStandardMaterial({ vertexColors: true, roughness: 0.2, metalness: 0, side: THREE.DoubleSide, transparent: true, opacity: 0.18, depthWrite: false, forceSinglePass: true }), 'body', G.foot));
    this.lamps = make(G.lamps, lampMaterial());
    // (one buffer of places for the three)
    this.glass.instanceMatrix = this.lamps.instanceMatrix = this.body.instanceMatrix;
    world.add(this.group);
    this.cars = 0;      // cars drawn far now, in view or not
    this.asked = 0;     // cars wanted far since the last sync (never over MAX)
    this.drawn = 0;     // of them in a view
    this._f = [new THREE.Frustum(), new THREE.Frustum()];
    this._pv = new THREE.Matrix4(); this._s = new THREE.Sphere(); this._box = new THREE.Box3();
  }

  // whether near tram n (src/cityTrams.js) is drawn from here at `px` px a metre: a hybrid set in its own look
  wants(n, px) {
    const u = n.model.userData;
    const far = !!u.rigged && !!u.proto.lamps && !u.dealt?.livery && px < (n.far ? NEAR_PX : FAR_PX) && this.asked + u.cars.length <= MAX;
    if (far) this.asked += u.cars.length;
    return far;
  }

  // The far ones of `trams` as they stand (each frame, after the cameras): the ones in the camera's or the mirror's view
  sync(trams, camera, rear = null) {
    const cams = rear ? [camera, rear] : [camera];
    cams.forEach((c, i) => { c.updateMatrixWorld(); this._f[i].setFromProjectionMatrix(this._pv.multiplyMatrices(c.projectionMatrix, c.matrixWorldInverse)); });
    const S = this._s, box = this._box.makeEmpty(), E = this.body.instanceMatrix.array;
    let i = 0, all = 0;
    for (const n of trams) {
      if (!n.far) continue;
      const u = n.model.userData, L = u.lampState;
      for (let k = 0; k < u.cars.length; k++) {
        all++;
        const car = u.cars[k];
        S.center.copy(car.position); S.radius = REACH;
        if (!this._f[0].intersectsSphere(S) && !(rear && this._f[1].intersectsSphere(S))) continue;
        car.updateMatrix(); car.matrix.toArray(E, 16 * i);
        box.expandByPoint(S.center);
        this.pose.setXYZ(i, n.collector == null ? 1 : Math.max(0.05, (n.collector - this.foot) / this.reach), (n.doorU ?? 0) > 0.5 ? 1 : 0, k === 0 && u.dest ? 1 : 0);
        lampLevels(this.lampA, this.lampB, i, k, L);
        i++;
      }
    }
    this.cars = all; this.drawn = i; this.asked = 0;
    if (i) box.getBoundingSphere(S);
    for (const m of [this.body, this.glass, this.lamps]) { m.count = i; m.visible = i > 0; m.boundingSphere.copy(S); m.boundingSphere.radius += REACH; }
    if (!i) return;
    for (const a of [this.body.instanceMatrix, this.pose, this.lampA, this.lampB]) a.needsUpdate = true;
  }

  dispose() {
    this.group.removeFromParent();
    for (const m of [this.body, this.glass, this.lamps]) { m.geometry.dispose(); m.material.dispose(); m.dispose(); }
  }
}
