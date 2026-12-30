// SPDX-License-Identifier: AGPL-3.0-or-later
// The street vehicles as drawn (#250, #723): the types' models (src/carTypes.js, assets/cars/) where the box cars
// stand. As with the walkers' figures (src/people.js), the rules and the checks keep the box cars (src/models.js makeCar,
// sized to their type by fitCar), posed by the steps and between them (src/between.js); before a draw this moves them
// to a camera layer no camera draws and draws each type's models instanced at their poses.
// Near and street cars share registration and animated lamps. The distant mesh keeps the moving light signals.
// The larger projection in the mirror or main view wins. ?boxcars leaves the original boxes in place.
import * as THREE from 'three';
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js';
import { CAR_TYPES, CAR_PACK, carModel } from './carTypes.js';
import { LABEL, fillMiddle } from './fonts.js';
import { gltfLoader } from './later.js';

export const CAR_FILES = [CAR_PACK];
const HIDDEN = 1; // (src/people.js: the camera layer of the box figures, which no camera draws)
// the plates' atlas: COLS × ROWS plates of PW × PH px; a car keeps its plate's cell while it is about (a cell is taken
// back from one no longer near, the longest gone first, when none is free)
const COLS = 4, ROWS = 16, PW = 256, PH = 64;
// The two animated levels share a bounded atlas. Enter at 100 / 28 projected pixels of body width.
// Stay until 88 / 25 px, so small changes of zoom, scale or head motion do not flip levels every frame.
export const NEAR_MAX = COLS * ROWS;
const CLOSE = 100, CLOSE_OUT = 88, STREET = 28, STREET_OUT = 25;
const pixelScale = (cam, height) => height * cam.projectionMatrix.elements[5] / 2;
const FAR_MAX = 64;
const BODY = new Set(['paint', 'glass', 'trim', 'mirror_cap']);
const LAMPS = ['headlamp', 'brake', 'indicator_left', 'indicator_right', 'high_brake'];
const TURN = new THREE.Matrix4().makeRotationY(-Math.PI / 2); // the models face +X (right +Z), the game's cars +Z (right -X)
// the lamps as lit (linear): headlamps warm white, brake lamps red, indicators amber; the headlamps by day as daytime
// running lamps
const LIT = { head: 0.45 };
const STEER_MAX = 0.55; // rad (the lab's "±30° visual steering")

// Like the street furniture, each scene has a single named root. Scene order
// is independent of the order used to assign a type to a traffic slot.
export async function loadCars([response]) {
  if (!response?.ok) throw new Error(`${CAR_PACK} missing`);
  const GLTFLoader = await gltfLoader();
  const { scenes } = await new GLTFLoader().parseAsync(await response.arrayBuffer(), '');
  const models = new Map(scenes.map(({ children: [root] }) => [root.name, root]));
  const get = (id, level) => {
    const name = carModel(id, level);
    if (!models.has(name)) throw new Error(`${CAR_PACK} missing ${name}`);
    return models.get(name);
  };
  return Object.fromEntries(CAR_TYPES.map(({ id }) => [id, {
    near: get(id, 'near'), street: get(id, 'street'), far: get(id, 'far'),
  }]));
}

// a vertex attribute of n floats a vertex, every vertex `v`
const filled = (count, n, v) => new THREE.BufferAttribute(new Float32Array(count * n).fill(v), n);
// a geometry's vertex colours as rgb (the GLBs' COLOR_0 is rgba): or every vertex `c`
function rgb(g, c) {
  const n = g.attributes.position.count, a = new Float32Array(n * 3), col = g.attributes.color;
  for (let i = 0; i < n; i++) {
    a[3 * i] = col ? col.getX(i) : c.r; a[3 * i + 1] = col ? col.getY(i) : c.g; a[3 * i + 2] = col ? col.getZ(i) : c.b;
  }
  return new THREE.BufferAttribute(a, 3);
}
// a mesh's geometry in its model's frame with only the attributes named (and its colours as rgb)
function baked(mesh, keep, local = false) {
  mesh.updateWorldMatrix(true, false);
  const src = mesh.geometry, g = new THREE.BufferGeometry().setIndex(src.index);
  // Read normalized values before applying transforms in metres. Writing
  // those metres into the shared integer attributes would clip them at 1.
  for (const key of keep) {
    const a = src.attributes[key];
    if (key === 'color') g.setAttribute(key, rgb(src, mesh.material.color));
    else if (key === 'position' || key === 'normal') {
      const v = filled(a.count, 3, 0);
      for (let i = 0; i < a.count; i++) v.setXYZ(i, a.getX(i), a.getY(i), a.getZ(i));
      g.setAttribute(key, v);
    } else if (a) g.setAttribute(key, a);
  }
  return g.applyMatrix4(local ? mesh.matrix : mesh.matrixWorld);
}
const meshesOf = (root) => { const out = []; root.traverse((o) => { if (o.isMesh) out.push(o); }); return out; };

// the shaders' changes: a dissolve by the instance's fade (a fragment drawn where a fixed per-pixel threshold is under the
// fade), and `decl` / `vert` in the vertex shader (attributes; the colour, replacing three's color_vertex)
function patch(mat, name, decl, vert, uv = '', fragment = '', surface = '', shape = '') {
  mat.onBeforeCompile = (sh) => {
    sh.vertexShader = sh.vertexShader
      .replace('#include <common>', `#include <common>\nattribute float instanceFade;\nvarying float vFade;\n${decl}`)
      .replace('#include <begin_vertex>', '#include <begin_vertex>\n  vFade = instanceFade;\n' + shape)
      .replace('#include <color_vertex>', vert || '#include <color_vertex>')
      .replace('#include <uv_vertex>', `#include <uv_vertex>\n${uv}`);
    sh.fragmentShader = sh.fragmentShader
      .replace('#include <common>', '#include <common>\n' + (fragment ? 'varying vec3 vCarData;' : ''))
      .replace('#include <color_fragment>', '#include <color_fragment>\n' + surface)
      .replace('#include <opaque_fragment>', fragment + '\n#include <opaque_fragment>')
      .replace('#include <common>', '#include <common>\nvarying float vFade;')
      .replace('#include <clipping_planes_fragment>', '#include <clipping_planes_fragment>\n'
        + '  if (vFade < 0.999 && fract(52.9829189 * fract(dot(gl_FragCoord.xy, vec2(0.06711056, 0.00583715)))) >= vFade) discard;');
  };
  mat.customProgramCacheKey = () => `cars-${name}`;
  return mat;
}
// Lit paint takes the traffic colour. Opaque panes give stable sorting even in a dense queue.
// On a close pass the gradient, seat backs and dash show through a shallow sky reflection.
const CABIN = `
  if (vCarData.z > 0.5) {
    vec2 p = vCarData.xy;
    bool screen = p.x > 1.0;
    if (screen) p.x -= 1.0;
    float seatX = screen ? abs(p.x - .5) - .234 : p.x - .37;
    vec2 rest = max(abs(vec2(seatX, (p.y-.489)*.64)) - vec2(.032, .027), vec2(0.0));
    float seat = 1.0 - smoothstep(.012, .043, length(rest));
    seat = max(seat, (1.0 - smoothstep(.092, .147, abs(seatX))) * (1.0 - smoothstep(.31, .45, p.y)));
    float frame = smoothstep(.0, .13, min(p.x, 1.0-p.x)) * smoothstep(.0, .17, min(p.y, 1.0-p.y));
    vec3 pane = mix(vec3(.029,.044,.058), vec3(.115,.177,.223), smoothstep(.08,.98,p.y));
    float dash = smoothstep(.08, .15, p.y + .05*abs(p.x-.5));
    float sky = smoothstep(.43, .73, p.y + .15*(p.x-.5));
    diffuseColor.rgb = pane * (.60+.40*frame) * (.56+.44*dash) * (1.0-.31*seat)
                     + sky*frame*vec3(.017, .021, .023);
  }
`;
const PAINT_VERT = `
  vColor = vec4(mix(color, instanceColor, paint), 1.0);
`;
const bodyMaterial = () => patch(new THREE.MeshPhongMaterial({
  vertexColors: true, specular: 0x383c41, shininess: 28,
}), 'body', 'attribute float paint; attribute float glass; varying vec3 vCarData;',
  PAINT_VERT + 'vCarData = vec3(uv, glass);', '', `
    if (vCarData.z > 0.5) {
      float grazing = 1.0 - clamp(dot(normalize(vViewPosition), normal), 0.0, 1.0);
      outgoingLight *= 1.0 + grazing * grazing * vec3(0.52, 0.66, 0.76);
    }`, CABIN);

// _ROLE in the far GLB: trim, paint, glazing, then LAMPS in order.
const LIGHT_ATTR = `
  attribute float lamp;
  attribute vec4 instanceLamps;
  attribute float instancePixel;
  attribute vec2 signalSize;
  varying vec3 vCarData;
`;
// Keep the lens and its indicator joined as they shrink. Grow vertically only,
// by at most 14 cm per edge, leaving the wheels and silhouette alone.
const LIGHT_SHAPE = `
  transformed.y += signalSize.x * clamp(instancePixel - signalSize.y, 0.0, .28);
`;
const LIGHT_VERT = `
  float lv = lamp > 3.5 ? step(.99, instanceLamps.y) : lamp < 0.5 ? instanceLamps.x : lamp < 1.5 ? instanceLamps.y : lamp < 2.5 ? instanceLamps.z : instanceLamps.w;
  vec3 lit = lamp < .5 ? vec3(1., .94, .78) : (lamp < 1.5 || lamp > 3.5) ? vec3(1., .018, .008) : vec3(1., .43, .004);
  vec3 lens = color * .42;
  if (lamp > 1.5 && lamp < 3.5) {
    float sky = smoothstep(-.25, .24, signalSize.x);
    lens = mix(vec3(.21, .078, .012), vec3(.13, .091, .065), sky);
  }
  vec3 signalColor = mix(lens, lit, lv);
`;
const farMaterial = () => patch(new THREE.MeshLambertMaterial({ vertexColors: true }), 'far',
  'attribute float paint;' + LIGHT_ATTR, PAINT_VERT + LIGHT_VERT +
  'vCarData = lamp < -.5 ? vec3(-1.) : signalColor;', '',
  'if (vCarData.x >= 0.) outgoingLight = vCarData;', '', LIGHT_SHAPE);

// An opaque curved cover over silver cups. A small view-dependent shift
// separates the reflector from the surface highlight. Fade the detail out
// below a few pixels per cup to avoid sparkle in moving traffic.
const headlightMaterial = () => patch(new THREE.MeshBasicMaterial({ vertexColors: true }), 'lamps',
  LIGHT_ATTR, LIGHT_VERT + `
    vColor = vec4(signalColor, 1.);
    vCarData = vec3(0., 0., -1.);
    if (lamp < .5) {
      mat4 mv = modelViewMatrix * instanceMatrix;
      vec3 eye = normalize(-(mv * vec4(position, 1.)).xyz);
      float angle = dot(eye, normalize(mv[2].xyz)) * sign(position.z);
      float sky = clamp(dot(eye, normalize(mv[1].xyz)), -.4, .8);
      vCarData = vec3(uv, lv);
      vColor = vec4(angle, sky, color.b, 1.);
    }`, '', `
    if (vCarData.z >= 0.) {
      vec2 p = vCarData.xy;
      vec2 view = vColor.xy;
      float power = vCarData.z;
      float detail = 1. - smoothstep(.16, .5, fwidth(p.y));
      vec2 q = vec2(fract(p.x) - .5, (p.y - .51) * 1.15);
      vec2 bulb = q + view * .095;
      float r = mix(length(q), max(abs(q.x), abs(q.y)), .36);
      float dish = 1. - smoothstep(.42, .46, r);
      float chrome = .016 + .58*smoothstep(.03, .20, -bulb.y + .56*bulb.x*bulb.x);
      chrome += .23*smoothstep(.22, .31, bulb.y);
      float bevel = .02 + .46*smoothstep(-.06, .22, bulb.x + .32*bulb.y);
      chrome = mix(chrome, bevel, smoothstep(.365, .39, r));
      float core = 1. - smoothstep(.043, .115, length(vec2(.82*bulb.x, 1.44*(bulb.y+.04))));
      float glare = 1. - smoothstep(.0, .051, abs(p.y - .79 + .14*view.y + .035*view.x));
      vec3 shell = vec3(.64,.8,1.) * (.016 + .29*vColor.z);
      vec3 cup = vec3(.86,.94,1.) * chrome + vec3(1.,.92,.74)*core*(.32+1.35*power);
      vec3 glass = mix(shell, cup, dish) + vec3(.18,.21,.24)*glare;
      glass += vec3(1.,.94,.76)*power*(.10+.56*power*power);
      outgoingLight = mix(vec3(1.,.94,.8)*power + .10, glass, detail);
    }`, '', LIGHT_SHAPE);

// Measure a whole cluster once, across material boundaries. A stop strip
// and a wing repeater need less space than a two-colour corner lamp.
function signalSizes(g, t) {
  const { position: p, lamp } = g.attributes;
  const groups = new Map(), sizes = new THREE.BufferAttribute(new Float32Array(p.count * 2), 2);
  for (let i = 0; i < p.count; i++) {
    if (lamp.getX(i) < 0) continue;
    const x = p.getX(i), y = p.getY(i);
    const end = Math.abs(x) > t.length / 2 - .6;
    const key = lamp.getX(i) === 4 ? 'stop' : end ? (x > 0 ? 'front' : 'rear') : 'wing';
    if (!groups.has(key)) groups.set(key, { lo: y, hi: y, indices: [] });
    const group = groups.get(key);
    group.lo = Math.min(group.lo, y); group.hi = Math.max(group.hi, y);
    group.indices.push(i);
  }
  for (const [key, { lo, hi, indices }] of groups) {
    const height = hi - lo, scale = key === 'stop' || key === 'wing' ? .5 : 1;
    for (const i of indices) sizes.setXY(i, ((p.getY(i) - lo) / height - .5) * scale, height / scale);
  }
  g.setAttribute('signalSize', sizes);
}

function instanced(geo, mat, n, colours = false) {
  geo.setAttribute('instanceFade', new THREE.InstancedBufferAttribute(new Float32Array(n).fill(1), 1));
  const m = new THREE.InstancedMesh(geo, mat, n);
  m.count = 0;
  m.visible = false;
  m.frustumCulled = false; // (its instances are anywhere: the geometry's bounds at the origin say nothing)
  if (colours) m.setColorAt(0, new THREE.Color()); // (creates the instance colours, which the shader needs from the start)
  return m;
}

// The ten types reserve space for a full queue each. Only upload occupied slots, even if several
// syncs run between renders (three clears ranges after an upload).
function upload(attr, n) {
  attr.clearUpdateRanges();
  attr.addUpdateRange(0, n * attr.itemSize);
  attr.needsUpdate = true;
}

function publish(mesh) {
  const n = mesh.count;
  mesh.visible = n > 0;
  if (!n) return;
  upload(mesh.instanceMatrix, n);
  if (mesh.instanceColor) upload(mesh.instanceColor, n);
  const a = mesh.geometry.attributes;
  upload(a.instanceFade, n);
  if (a.instanceLamps) upload(a.instanceLamps, n);
  if (a.instancePixel) upload(a.instancePixel, n);
  if (a.instancePlate) upload(a.instancePlate, n);
}

// One soft contact patch for each animated car. Its basis follows the same road pitch and
// camber as the axles. Feather the edges before the corners so it vanishes under the bumpers.
function contactBatch() {
  const geo = new THREE.PlaneGeometry(1.13, 1.30).rotateX(-Math.PI / 2).translate(0, .018, 0);
  const mat = patch(new THREE.MeshBasicMaterial({
    color: 0x080c10, transparent: true, opacity: .46, depthWrite: false, fog: false,
  }), 'contact', 'varying vec3 vCarData;', 'vCarData = vec3(uv, 0.0);', '', `
    vec2 edge = abs(vCarData.xy * 2.0 - 1.0);
    float radius = length(edge * edge);
    diffuseColor.a *= 1.0 - smoothstep(.36, 1.0, radius);`);
  return instanced(geo, mat, NEAR_MAX);
}

function bodyFor(parts) {
  const geos = parts.filter(m => BODY.has(m.material.name)).map(m => {
    const g = baked(m, ['position', 'normal', 'color', 'uv']);
    const n = g.attributes.position.count;
    if (!g.attributes.uv) g.setAttribute('uv', filled(n, 2, 0));
    g.setAttribute('paint', filled(n, 1, m.material.name === 'paint' || m.material.name === 'mirror_cap' ? 1 : 0));
    g.setAttribute('glass', filled(n, 1, m.material.name === 'glass' ? 1 : 0));
    return g;
  });
  return instanced(mergeGeometries(geos), bodyMaterial(), NEAR_MAX, true);
}

function typeOf(t, { near, street, far }) {
  const parts = meshesOf(near);
  const lampGeos = parts.filter(m => LAMPS.includes(m.material.name)).map(m => {
    const g = baked(m, ['position', 'normal', 'color', 'uv']);
    if (!g.attributes.uv) g.setAttribute('uv', filled(g.attributes.position.count, 2, 0));
    g.setAttribute('lamp', filled(g.attributes.position.count, 1, LAMPS.indexOf(m.material.name)));
    return g;
  });
  const lamps = instanced(mergeGeometries(lampGeos), headlightMaterial(), NEAR_MAX);
  const plateGeo = mergeGeometries(parts.filter(m => m.material.name === 'plate_text')
    .map(m => baked(m, ['position', 'normal', 'uv'])));
  const wheels = ['FL', 'FR', 'RL', 'RR'].map(w => ({
    p: near.getObjectByName(near.name + '--wheel_' + w).getWorldPosition(new THREE.Vector3()), front: w[0] === 'F',
  }));
  const fg = baked(meshesOf(far)[0], ['position', 'normal', 'color', '_role']);
  const roles = fg.attributes._role.array;
  fg.setAttribute('paint', new THREE.BufferAttribute(roles.map(v => v === 1 ? 1 : 0), 1));
  fg.setAttribute('lamp', new THREE.BufferAttribute(roles.map(v => v - 3), 1));
  fg.deleteAttribute('_role');
  for (const [g, limit] of [[lamps.geometry, NEAR_MAX], [fg, FAR_MAX]]) {
    signalSizes(g, t);
    g.setAttribute('instanceLamps', new THREE.InstancedBufferAttribute(new Float32Array(limit * 4), 4));
    g.setAttribute('instancePixel', new THREE.InstancedBufferAttribute(new Float32Array(limit), 1));
  }
  return { t, wheels, body: bodyFor(parts), street: bodyFor(meshesOf(street)), lamps, plateGeo,
    far: instanced(fg, farMaterial(), FAR_MAX, true) };
}

function wheelBatch(t, asset) {
  const w = meshesOf(asset).find(m => m.material.name === 'wheel_vertex');
  const wg = baked(w, ['position', 'normal', 'color'], true);
  wg.scale(1 / t.wheelRadius, 1 / t.wheelRadius, 1);
  return instanced(wg, patch(new THREE.MeshLambertMaterial({ vertexColors: true }), 'wheels', '', ''), NEAR_MAX * 4);
}

function lampsAt(mesh, i, r, dusk) {
  // Target four pixels for the whole corner and two for a single strip.
  mesh.geometry.attributes.instancePixel.setX(i, 4 * r.type.width / Math.max(1, r.px));
  const head = r.parked ? 0 : LIT.head + (1 - LIT.head) * dusk;
  const brake = r.parked ? 0 : r.s.brake > 0 ? 1 : dusk * .32;
  mesh.geometry.attributes.instanceLamps.setXYZW(i, head, brake, r.signal === 'left' ? 1 : 0, r.signal === 'right' ? 1 : 0);
}

// a fictional registration (the lab's: "fictional generated plates tied to the canonical internal entity id"): a Prague
// one's shape, a digit, A, a digit or letter, then four digits, from the car's number
function registration(n) {
  let h = Math.imul((n | 0) ^ 0x2545f491, 0x9e3779b1);
  const next = (k) => { h = Math.imul(h ^ (h >>> 15), 0x2c1b3c6d); return ((h >>> 0) % k); };
  const mid = '0123456789ABCDEFHJKLMNPRSTUVXYZ';
  return `${1 + next(9)}A${mid[next(mid.length)]} ${String(next(10000)).padStart(4, '0')}`;
}

export class Cars {
  constructor(scene, assets) {
    this.group = new THREE.Group();
    this.group.name = 'cars';
    scene.add(this.group);
    this.contact = contactBatch();
    this.group.add(this.contact);
    this.types = new Map();
    for (const t of CAR_TYPES) {
      const k = typeOf(t, assets[t.id]);
      this.types.set(t, k);
      this.group.add(k.body, k.street, k.lamps, k.far);
    }
    // the plates of all types, one mesh a type, from one atlas
    this.cv = document.createElement('canvas');
    this.cv.width = COLS * PW; this.cv.height = ROWS * PH;
    this.atlas = new THREE.CanvasTexture(this.cv);
    this.atlas.colorSpace = THREE.SRGBColorSpace;
    this.atlas.anisotropy = 4;
    const plateMat = patch(new THREE.MeshLambertMaterial({ map: this.atlas }), 'plates', 'attribute vec2 instancePlate;', '',
      `#ifdef USE_MAP\n  vMapUv = (vMapUv + instancePlate) * vec2(${1 / COLS}, ${1 / ROWS});\n#endif`);
    for (const k of this.types.values()) {
      k.plates = instanced(k.plateGeo, plateMat, NEAR_MAX);
      k.plates.geometry.setAttribute('instancePlate', new THREE.InstancedBufferAttribute(new Float32Array(NEAR_MAX * 2), 2));
      this.group.add(k.plates);
    }
    // Cast six-spoke, five-spoke and steel wheels. Radius is applied outside the steering frame.
    this.rims = new Map();
    for (const [t, k] of this.types) {
      const key = ['compact', 'small'].includes(t.id) ? 'six' : ['sedan', 'estate', 'suv'].includes(t.id) ? 'five' : 'steel';
      if (!this.rims.has(key)) {
        const pair = { close: wheelBatch(t, assets[t.id].near), street: wheelBatch(t, assets[t.id].street) };
        this.rims.set(key, pair);
        this.group.add(pair.close, pair.street);
      }
      k.rims = this.rims.get(key);
    }
    this.free = Array.from({ length: COLS * ROWS }, (_, i) => i); // the atlas's free cells
    this.cell = new Map();   // a near car's key -> its plate's cell
    this.track = new Map();  // key -> what it did: { x, z, yaw, t, speed, dist, steer, brake, seen }
    this.near = new Set();   // the keys drawn near
    this.recs = [];
    this.pool = [];
    this.sweep = 0;
    this.stats = { cars: 0, near: 0, far: 0 };
    this._m = new THREE.Matrix4(); this._w = new THREE.Matrix4(); this._body = new THREE.Matrix4(); this._q = new THREE.Quaternion();
    this._p = new THREE.Vector3(); this._s = new THREE.Vector3(); this._e = new THREE.Euler(0, 0, 0, 'YXZ');
    this._c = new THREE.Color(); this._cam = new THREE.Vector3();
    this._f = new THREE.Frustum(); this._pv = new THREE.Matrix4(); this._sp = new THREE.Sphere();
    this._mf = new THREE.Frustum(); this._mcam = new THREE.Vector3();
  }

  // a box car to draw: `key` its identity (a plate and a wheel's roll belong to it), `n` its number (its plate)
  _box(m, key, n, parked = false) {
    if (!m?.parent || !m.visible) return;
    const type = m.userData.type, alpha = m.userData.alpha ?? 1;
    if (!type || alpha <= 0) return;
    if (!m.userData.carsHidden) { m.traverse((o) => o.layers.set(HIDDEN)); m.userData.carsHidden = true; }
    m.updateWorldMatrix(true, false);
    const r = this.pool[this.recs.length] ||= { m: new THREE.Matrix4() }; // (the records are reused: no garbage a frame, #723)
    Object.assign(r, { key, n, type, alpha, parked, signal: m.userData.signal ?? null, paint: m.children[0]?.material?.color, s: null });
    m.matrixWorld.decompose(this._p, this._q, this._s);
    r.m.compose(this._p, this._q, this._s.set(1, 1, 1)).multiply(TURN);
    r.x = this._p.x; r.y = this._p.y; r.z = this._p.z;
    this._e.setFromQuaternion(this._q, 'YXZ');
    r.yaw = this._e.y;
    this.recs.push(r);
  }

  // after the game's and the traffic's step, before drawing (as People.sync); trafficView: src/trafficView.js, gameView:
  // src/gameView.js (the parked cars and the signalled crossings' cars, by their box cars there); mirror: the right
  // mirror's camera, posed for this frame, while the mirror is shown (else null)
  sync(camera, trafficView, gameView, mirror = null, height = 940, mirrorHeight = 304, dusk = 0) {
    this.recs.length = 0;
    if (trafficView) for (const [c, m] of trafficView.cars) this._box(m, c.id === undefined ? c : `t${c.id}`, c.id ?? 0);
    const game = gameView?.game;
    if (game) {
      game.obstacles.forEach((o, k) => { if (o.type === 'parked') this._box(gameView.obstacles.get(o), o, 50000 + k, o.state === 'idle' || o.state === 'waiting'); });
      game.signals.forEach((sig, i) => (sig.cars || []).forEach((c) => this._box(gameView.crossCars.get(c), c, 60000 + i * 100 + c.model)));
    }
    const t = game ? game.clock : 0, sweep = ++this.sweep;
    // what each did since the last drawn frame: its distance (the wheels' roll), speed (the brake lamps), the curve
    // driven (the steering: the heading's change by the distance, the wheelbase's angle to it)
    for (const r of this.recs) {
      let s = this.track.get(r.key);
      if (!s) { s = { x: r.x, z: r.z, yaw: r.yaw, t, speed: 0, dist: 0, steer: 0, brake: 0 }; this.track.set(r.key, s); }
      const dt = t - s.t, d = Math.hypot(r.x - s.x, r.z - s.z);
      if (dt > 0 && dt < 1 && d < 8) {
        const v = d / dt, a = (v - s.speed) / dt;
        let dy = r.yaw - s.yaw;
        dy -= Math.round(dy / (2 * Math.PI)) * 2 * Math.PI;
        // (backwards: the heading's opposite to the way it moved)
        const fwd = d > 1e-4 ? Math.sign((r.x - s.x) * Math.sin(r.yaw) + (r.z - s.z) * Math.cos(r.yaw)) || 1 : 1;
        s.dist += fwd * d;
        if (d > 0.02) {
          const want = Math.max(-STEER_MAX, Math.min(STEER_MAX, Math.atan((r.type.wheelbase * dy) / (fwd * d))));
          s.steer += (want - s.steer) * Math.min(1, dt * 4);
        }
        s.brake = v < 0.3 || a < -0.6 ? 0.25 : Math.max(0, s.brake - dt); // (held 0.25 s past the braking: no flicker)
        s.speed += (v - s.speed) * Math.min(1, dt * 6);
      } else if (dt >= 1 || d >= 8) { s.speed = 0; s.brake = 0; }
      s.x = r.x; s.z = r.z; s.yaw = r.yaw; s.t = t; s.seen = sweep;
      r.s = s;
    }
    for (const [k, s] of this.track) {
      if (s.seen === sweep) continue;
      this.track.delete(k);
      const i = this.cell.get(k);
      if (i !== undefined) { this.free.push(i); this.cell.delete(k); }
    }
    // Evaluate both frusta before choosing a single representation. Simulated poses and
    // wheel roll continue even off screen so an approaching car never resets as it changes level.
    const mainScale = pixelScale(camera, height), rearScale = mirror ? pixelScale(mirror, mirrorHeight) : 0;
    const c = camera.getWorldPosition(this._cam);
    camera.updateMatrixWorld();
    this._f.setFromProjectionMatrix(this._pv.multiplyMatrices(camera.projectionMatrix, camera.matrixWorldInverse));
    const mc = mirror && mirror.getWorldPosition(this._mcam);
    if (mirror) { mirror.updateMatrixWorld(); this._mf.setFromProjectionMatrix(this._pv.multiplyMatrices(mirror.projectionMatrix, mirror.matrixWorldInverse)); }
    for (const r of this.recs) {
      const was = this.near.has(r.key);
      this._sp.center.set(r.x, r.y + r.type.height / 2, r.z);
      this._sp.radius = r.type.length / 2 + (was ? 4 : 3);
      const main = this._f.intersectsSphere(this._sp) ? mainScale / Math.max(1, this._sp.center.distanceTo(c)) : 0;
      const rear = mc && this._mf.intersectsSphere(this._sp) ? rearScale / Math.max(1, this._sp.center.distanceTo(mc)) : 0;
      r.px = Math.max(main, rear) * r.type.width;
      r.view = r.px >= (was ? STREET_OUT : STREET);
      r.mirror = rear > main;
      r.s.close = r.px >= (r.s.close ? CLOSE_OUT : CLOSE);
    }
    const near = this.recs.filter(r => r.view).sort((a, b) => b.px - a.px).slice(0, NEAR_MAX);
    const keep = new Set(near.map((r) => r.key));
    // (one no longer near keeps its plate's cell, moved to the end of the order: the cells are taken back first-gone first)
    for (const k of this.near) {
      if (keep.has(k)) continue;
      this.near.delete(k);
      const i = this.cell.get(k);
      if (i !== undefined) { this.cell.delete(k); this.cell.set(k, i); }
    }
    for (const k of this.types.values()) k.body.count = k.street.count = k.lamps.count = k.plates.count = k.far.count = 0;
    for (const pair of this.rims.values()) pair.close.count = pair.street.count = 0;
    this.contact.count = 0;
    let close = 0;
    for (const r of near) {
      this.near.add(r.key);
      const k = this.types.get(r.type.base || r.type), i = k.lamps.count++;
      const shell = r.s.close ? k.body : k.street, j = shell.count++;
      const wheels = r.s.close ? k.rims.close : k.rims.street;
      if (r.s.close) close++;
      k.plates.count++;
      this._m.copy(r.m).scale(this._s.set(r.type.length, 1, r.type.width));
      this.contact.setMatrixAt(this.contact.count, this._m);
      this.contact.geometry.attributes.instanceFade.setX(this.contact.count++, r.alpha);
      const scale = r.type.scale || 1, body = this._bodyMatrix(r);
      shell.setMatrixAt(j, body); k.lamps.setMatrixAt(i, body); k.plates.setMatrixAt(i, body);
      shell.setColorAt(j, r.paint || this._c.set(0x808080));
      shell.geometry.attributes.instanceFade.setX(j, r.alpha);
      for (const mesh of [k.lamps, k.plates]) mesh.geometry.attributes.instanceFade.setX(i, r.alpha);
      lampsAt(k.lamps, i, r, dusk);
      let cell = this.cell.get(r.key);
      if (cell === undefined) {
        cell = this.free.pop();
        if (cell === undefined) for (const [k, i] of this.cell) if (!keep.has(k)) { cell = i; this.cell.delete(k); break; }
        this.cell.set(r.key, cell ??= 0);
        this._plate(cell, registration(r.n));
      }
      k.plates.geometry.attributes.instancePlate.setXY(i, cell % COLS, ROWS - 1 - Math.floor(cell / COLS));
      for (const w of k.wheels) {
        const rad = r.type.wheelRadius;
        this._w.makeRotationZ(-r.s.dist / rad);
        // (steered about Y: a left turn, the yaw growing, turns the model's +X towards its left, -Z; the GLB's four wheels
        // are one mesh, unmirrored)
        if (w.front) this._w.premultiply(this._m.makeRotationY(r.s.steer));
        this._w.premultiply(this._m.makeTranslation(w.p.x * scale, w.p.y * scale, w.p.z)).multiply(this._m.makeScale(rad, rad, 1));
        wheels.setMatrixAt(wheels.count, this._w.premultiply(r.m));
        wheels.geometry.attributes.instanceFade.setX(wheels.count++, r.alpha);
      }
    }
    let far = 0;
    for (const r of this.recs) {
      if (keep.has(r.key)) continue;
      const k = this.types.get(r.type.base || r.type);
      if (k.far.count >= FAR_MAX) continue;
      const i = k.far.count++;
      lampsAt(k.far, i, r, dusk);
      k.far.setMatrixAt(i, this._bodyMatrix(r));
      k.far.setColorAt(i, r.paint || this._c.set(0x808080));
      k.far.geometry.attributes.instanceFade.setX(i, r.alpha);
      far++;
    }
    for (const k of this.types.values()) {
      publish(k.body); publish(k.street); publish(k.lamps); publish(k.plates); publish(k.far);
    }
    publish(this.contact);
    for (const pair of this.rims.values()) { publish(pair.close); publish(pair.street); }
    Object.assign(this.stats, { cars: this.recs.length, near: near.length, mirror: near.filter((r) => r.mirror).length, close, street: near.length - close, far, clock: t });
  }

  // The GLB faces +X. Scale the body and axle positions, leaving the steering frame unscaled.
  _bodyMatrix(r) {
    const s = r.type.scale;
    return s ? this._body.copy(r.m).scale(this._s.set(s, s, 1)) : r.m;
  }

  // a plate in the atlas's cell: white with the blue EU band, black characters
  _plate(cell, text) {
    const g = this.cv.getContext('2d'), x = (cell % COLS) * PW, y = Math.floor(cell / COLS) * PH;
    g.fillStyle = '#f4f4f0'; g.fillRect(x, y, PW, PH);
    g.fillStyle = '#1d3f9a'; g.fillRect(x, y, PW * 0.1, PH);
    g.fillStyle = '#f4f4f0'; g.font = `bold ${PH * 0.28}px Arial, sans-serif`; g.textAlign = 'center'; g.textBaseline = 'middle';
    g.fillText('CZ', x + PW * 0.05, y + PH * 0.75);
    g.fillStyle = '#151515'; g.font = `bold ${PH * 0.66}px ${LABEL}`;
    fillMiddle(g, text, x + PW * 0.55, y + PH * 0.51, PW * 0.86);
    g.strokeStyle = '#151515'; g.lineWidth = 3; g.strokeRect(x + 1.5, y + 1.5, PW - 3, PH - 3);
    this.atlas.needsUpdate = true;
  }
}
