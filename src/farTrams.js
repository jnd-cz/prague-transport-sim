// SPDX-License-Identifier: AGPL-3.0-or-later
// The timetable's trams far from the camera, all in five draws at most (#908). A hybrid T3 car near the player is 69 meshes, and
// at Palackého náměstí about 28 sets stand or drive within the 800 m they are drawn in: some 900 of the page's 1,200 draw
// calls went to trams mostly a few dozen pixels long. From FAR_PX px a metre down (about 95 m off on a 1080 px screen) a
// set is drawn from here instead: every car an instance of one geometry, the car's own full level merged with its saloon
// and simplified to its size on the screen (LEVELS), with what its state moves told apart by the vertex and set by the
// instance:
// - the doors shut or open (its leaves in both places, the ones not wanted folded away; the 2 s they take are not drawn),
// - the collector at the wire's height (its frame drawn lower or higher as a whole, not folded),
// - the lamps: the brake, tail, head and position lamps and the indicators, as src/lamps.js lights them,
// - the cards in the leading car, blank at their mean colour as the number plates are (a digit is under 2 px there); the
//   fleet numbers are left out.
// A set's own model stays as it is while it is drawn here, hidden: nothing of it is posed, walked or drawn, and it is
// posed again as it comes near (src/cityTrams.js CityTrams.near's `far`). One with something of its own on it that these
// shapes do not have, as a Christmas tram's strings of lights (`festive` in its userData, #1547), stays its own model.
import * as THREE from 'three';
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js';
import { makeT3, poseT3, disposeModel, CONTACT_WIRE, RAIL_TOP } from './models.js';
import { lightsForCar } from './lamps.js';

export const FAR_PX = 10, NEAR_PX = 12; // px a metre: far under the first, near again over the second (no flicker between)
export const MAX = 160;                 // cars drawn far at most; a set past it stays at its own model
// The body's levels, the finest first: from `px` px a metre on, its corners within `cell` m of one another drawn as one, half a
// pixel at most: a smaller change than the car's own model makes as it moves by half a pixel (tools/test_far_trams.py).
// Whole, a car is 50,000 triangles, most of them its saloon's handles and seats, and 29 cars stood in one view at Karlovo
// náměstí, 16 of them under 50 px long: 1.5 million, more than all the rest of the scene
export const LEVELS = [{ px: 5, cell: 0.05 }, { px: 2.5, cell: 0.08 }, { px: 0, cell: 0.1 }];
const PAN_CELL = 0.05;                  // the collector's thin arms at every level: a wider cell would drop them
const MIDDLE = 1.6;                     // m: the middle of a car's height, which its outer faces look away from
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
// a car's lamps as they are `on` (src/lamps.js lightsForCar), as instance i of the two attributes that light them
export function lampLevels(A, B, i, on) {
  A.setXYZW(i, on.corner === 2 ? LIT : on.corner ? TAIL : DIM, on.extra ? LIT : DIM, on.rev ? LIT : DIM, on.head ? LIT : DIM);
  B.setXYZ(i, on.pos ? LIT : DIM, on.indL ? 1 : 0, on.indR ? 1 : 0);
}

// A body simplified: its corners in one cube of `cell` m drawn at one spot, their mean weighed by the area they bear (a
// large panel keeps its plane beside small parts), one corner there for each of the six ways a face looks and each paint (the
// red band beside the cream, averaged, was a pale one).
// A triangle within a cell or two goes, and of two at the same three spots the one that looks outwards stays: a panel's
// inner face would lie in its outer one
const shade = (c) => Math.min(3, Math.floor(4 * Math.sqrt(Math.max(0, c)))); // (one of four, even to the eye)
export function coarse(g, cell) {
  const P = g.attributes.position.array, N = g.attributes.normal.array, C = g.attributes.color.array, show = g.attributes.show.array, pan = g.attributes.pan.array;
  const I = g.index.array, n = show.length, area = new Float32Array(n), outward = new Uint8Array(I.length / 3);
  for (let t = 0; t < I.length; t += 3) {
    const a = 3 * I[t], b = 3 * I[t + 1], c = 3 * I[t + 2];
    const ux = P[b] - P[a], uy = P[b + 1] - P[a + 1], uz = P[b + 2] - P[a + 2], vx = P[c] - P[a], vy = P[c + 1] - P[a + 1], vz = P[c + 2] - P[a + 2];
    const x = uy * vz - uz * vy, y = uz * vx - ux * vz, z = ux * vy - uy * vx, w = Math.hypot(x, y, z);
    for (let k = 0; k < 3; k++) area[I[t + k]] += w;
    outward[t / 3] = x * (P[a] + P[b] + P[c]) + y * (P[a + 1] + P[b + 1] + P[c + 1] - 3 * MIDDLE) + z * (P[a + 2] + P[b + 2] + P[c + 2]) > 0 ? 1 : 0;
  }
  const spots = new Map(), corners = new Map(), spotOf = new Uint32Array(n), cornerOf = new Uint32Array(n), at = [], bear = [];
  for (let i = 0; i < n; i++) {
    const x = P[3 * i], y = P[3 * i + 1], z = P[3 * i + 2], q = pan[i] ? Math.min(cell, PAN_CELL) : cell, w = area[i] + 1e-9;
    const key = (((Math.round(x / q) + 512) * 1024 + Math.round(y / q) + 512) * 1024 + Math.round(z / q) + 512) * 8 + show[i] * 2 + pan[i];
    let s = spots.get(key);
    if (s === undefined) { s = at.length; spots.set(key, s); at.push([0, 0, 0, 0]); }
    const p = at[s];
    p[0] += x * w; p[1] += y * w; p[2] += z * w; p[3] += w;
    const nx = N[3 * i], ny = N[3 * i + 1], nz = N[3 * i + 2], ax = Math.abs(nx), ay = Math.abs(ny), az = Math.abs(nz);
    const way = ax > ay && ax > az ? (nx > 0 ? 0 : 1) : ay > az ? (ny > 0 ? 2 : 3) : nz > 0 ? 4 : 5;
    const paint = shade(C[3 * i]) * 16 + shade(C[3 * i + 1]) * 4 + shade(C[3 * i + 2]), look = (s * 6 + way) * 64 + paint;
    let c = corners.get(look);
    if (c === undefined) { c = bear.length; corners.set(look, c); bear.push([s, 0, 0, 0, 0, 0, 0, 0, show[i], pan[i]]); }
    const r = bear[c];
    r[1] += nx * w; r[2] += ny * w; r[3] += nz * w; r[4] += C[3 * i] * w; r[5] += C[3 * i + 1] * w; r[6] += C[3 * i + 2] * w; r[7] += w;
    spotOf[i] = s; cornerOf[i] = c;
  }
  const kept = new Map(), S = at.length;
  for (let t = 0; t < I.length; t += 3) {
    const a = spotOf[I[t]], b = spotOf[I[t + 1]], c = spotOf[I[t + 2]];
    if (a === b || b === c || a === c) continue;
    const lo = Math.min(a, b, c), hi = Math.max(a, b, c), key = (lo * S + (a + b + c - lo - hi)) * S + hi, was = kept.get(key);
    if (was === undefined || outward[t / 3] > outward[was / 3]) kept.set(key, t);
  }
  const used = new Map(), index = [], out = { position: [], normal: [], color: [], show: [], pan: [] };
  for (const t of kept.values()) for (let k = 0; k < 3; k++) {
    const c = cornerOf[I[t + k]];
    let j = used.get(c);
    if (j === undefined) {
      used.set(c, j = used.size);
      const [s, nx, ny, nz, cr, cg, cb, w, sh, pn] = bear[c], p = at[s], l = Math.hypot(nx, ny, nz) || 1;
      out.position.push(p[0] / p[3], p[1] / p[3], p[2] / p[3]); out.normal.push(nx / l, ny / l, nz / l); out.color.push(cr / w, cg / w, cb / w);
      out.show.push(sh); out.pan.push(pn);
    }
    index.push(j);
  }
  const G = new THREE.BufferGeometry();
  for (const [k, v] of Object.entries(out)) G.setAttribute(k, new THREE.Float32BufferAttribute(v, g.attributes[k].itemSize));
  G.setIndex(index);
  return G;
}

// The geometries of a vehicle's car from a set of its own (one car, posed): the body with its saloon at each level, the
// glass, the lamps. `foot`: the height the collector's frame stands on, `reach`: its contact strip's over that, `whole`: the
// body's triangles before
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
    const whole = mergeGeometries(body), fine = coarse(whole, LEVELS[0].cell), bodies = [fine, ...LEVELS.slice(1).map((l) => coarse(fine, l.cell))];
    return { bodies, whole: whole.index.count / 3, glass: mergeGeometries(glass), lamps: lampGeometry(lamps, r.signals, inv), foot, reach: wire - foot };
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

// What one camera draws of the far cars: the body at each level, the glass and the lamps, every car an instance with its
// state. The mirror has one of its own: of 29 cars far off at Karlovo náměstí 3 stood in its view, and all were drawn in it
class View {
  constructor(G, mats) {
    this.group = new THREE.Group();
    this.sphere = new THREE.Sphere(); this.box = new THREE.Box3();
    this.frustum = new THREE.Frustum(); this.pv = new THREE.Matrix4(); this.eye = new THREE.Vector3();
    const per = (size) => new THREE.InstancedBufferAttribute(new Float32Array(size * MAX), size);
    // (the geometry's own buffers shared by the views, the cars' its own)
    const make = (geo, mat, cars) => {
      const g = new THREE.BufferGeometry();
      g.setIndex(geo.index);
      for (const [k, a] of Object.entries({ ...geo.attributes, ...cars })) g.setAttribute(k, a);
      const m = new THREE.InstancedMesh(g, mat, MAX);
      m.count = 0; m.visible = false; m.boundingSphere = this.sphere;
      this.group.add(m);
      return m;
    };
    this.bodies = G.bodies.map((g) => make(g, mats.body, { instancePose: per(3) }));
    this.pose = per(3); this.lampA = per(4); this.lampB = per(3);
    this.glass = make(G.glass, mats.glass, { instancePose: this.pose });
    this.lamps = make(G.lamps, mats.lamps, { instanceLampA: this.lampA, instanceLampB: this.lampB });
    this.lamps.instanceMatrix = this.glass.instanceMatrix; // (one buffer of places for the two)
    this.meshes = [...this.bodies, this.glass, this.lamps];
  }

  // `k`: pixels a metre at one metre off
  begin(camera, k) {
    this.k = camera ? k : 0;
    for (const m of this.meshes) m.count = 0;
    this.box.makeEmpty();
    if (!camera) return;
    camera.updateMatrixWorld();
    this.frustum.setFromProjectionMatrix(this.pv.multiplyMatrices(camera.projectionMatrix, camera.matrixWorldInverse));
    this.eye.setFromMatrixPosition(camera.matrixWorld);
  }

  add(car, S, stretch, open, lead, on) {
    if (!this.k || !this.frustum.intersectsSphere(S)) return;
    const px = this.k / Math.max(1, S.center.distanceTo(this.eye)), body = this.bodies[LEVELS.findIndex((l) => px >= l.px)], j = body.count++, i = this.glass.count++;
    this.lamps.count = this.glass.count;
    this.box.expandByPoint(S.center);
    body.setMatrixAt(j, car.matrix); this.glass.setMatrixAt(i, car.matrix);
    body.geometry.attributes.instancePose.setXYZ(j, stretch, open, lead); this.pose.setXYZ(i, stretch, open, lead);
    lampLevels(this.lampA, this.lampB, i, on);
  }

  end() {
    if (this.glass.count) { this.box.getBoundingSphere(this.sphere); this.sphere.radius += REACH; }
    const sent = (a, n) => { a.clearUpdateRanges(); a.addUpdateRange(0, n * a.itemSize); a.needsUpdate = true; };
    for (const m of this.meshes) {
      m.visible = m.count > 0;
      if (!m.visible) continue;
      sent(m.instanceMatrix, m.count);
      if (m.geometry.attributes.instancePose) sent(m.geometry.attributes.instancePose, m.count);
    }
    if (this.lamps.visible) { sent(this.lampA, this.lamps.count); sent(this.lampB, this.lamps.count); }
  }

  dispose() { for (const m of this.meshes) { m.geometry.dispose(); m.dispose(); } }
}

export class FarTrams {
  // `world`: the scene's group the trams stand in (it does not move)
  constructor(world, vehicle) {
    const G = farGeometry(vehicle);
    this.world = world; this.reach = G.reach; this.foot = G.foot;
    this.levels = G.bodies.map((g, i) => ({ ...LEVELS[i], triangles: g.index.count / 3 })); this.whole = G.whole;
    this.group = new THREE.Group();
    this.group.name = 'far trams';
    // (the materials of src/rigged.js's paint and glass)
    this.mats = { body: patched(new THREE.MeshStandardMaterial({ vertexColors: true, roughness: 0.75, metalness: 0, side: THREE.DoubleSide }), 'body', G.foot),
      glass: patched(new THREE.MeshStandardMaterial({ vertexColors: true, roughness: 0.2, metalness: 0, side: THREE.DoubleSide, transparent: true, opacity: 0.18, depthWrite: false, forceSinglePass: true }), 'body', G.foot),
      lamps: lampMaterial() };
    this.main = new View(G, this.mats); this.rear = new View(G, this.mats);
    this.group.add(this.main.group, this.rear.group);
    this.mirrored(false);
    world.add(this.group);
    this.cars = 0;      // cars drawn far now, in view or not
    this.asked = 0;     // cars wanted far since the last sync (never over MAX)
    this._s = new THREE.Sphere();
  }

  // cars drawn in the camera's view and in the mirror's
  get drawn() { return this.main.glass.count; }
  get drawnRear() { return this.rear.glass.count; }

  // the mirror's cars drawn, not the camera's: round its draw
  mirrored(on) { this.main.group.visible = !on; this.rear.group.visible = on; }

  // whether near tram n (src/cityTrams.js) is drawn from here at `px` px a metre: a hybrid set in its plain look
  wants(n, px) {
    const u = n.model.userData;
    const far = !!u.rigged && !!u.proto.lamps && !u.festive && !u.dealt?.livery && px < (n.far ? NEAR_PX : FAR_PX) && this.asked + u.cars.length <= MAX;
    if (far) this.asked += u.cars.length;
    return far;
  }

  // The far ones of `trams` as they stand (each frame, after the cameras): the ones in the camera's or the mirror's view.
  // `k`, `rearK`: the two views' pixels a metre at one metre off
  sync(trams, camera, k, rear = null, rearK = 0) {
    const S = this._s;
    let all = 0;
    this.main.begin(camera, k); this.rear.begin(rear, rearK);
    for (const n of trams) {
      if (!n.far) continue;
      const u = n.model.userData, stretch = n.collector == null ? 1 : Math.max(0.05, (n.collector - this.foot) / this.reach), open = (n.doorU ?? 0) > 0.5 ? 1 : 0;
      for (let i = 0; i < u.cars.length; i++) {
        all++;
        const car = u.cars[i], lead = i === 0 && u.dest ? 1 : 0, on = lightsForCar(i, u.lampState);
        S.center.copy(car.position); S.radius = REACH;
        car.updateMatrix();
        this.main.add(car, S, stretch, open, lead, on); this.rear.add(car, S, stretch, open, lead, on);
      }
    }
    this.cars = all; this.asked = 0;
    this.main.end(); this.rear.end();
  }

  dispose() {
    this.group.removeFromParent();
    this.main.dispose(); this.rear.dispose();
    for (const m of Object.values(this.mats)) m.dispose();
  }
}
