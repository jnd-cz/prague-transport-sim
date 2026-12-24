// SPDX-License-Identifier: AGPL-3.0-or-later
// Low-poly models built from primitives: cars, pedestrians, signals and signs; the T3 sets (the built-in car
// in src/t3simple.js, rigged glTF vehicles as the hybrid in src/rigged.js, conflig's classic loaded here).
import * as THREE from 'three';
import { riggedReady, riggedIds, loadRigged, makeRiggedSet, setRiggedLine, poseRigged, forgetRigged } from './rigged.js';
import { localUrl } from './localFiles.js';
import { makeSimpleSet, poseSimple, detailSimple, ROUTE_BOX, MIRROR_EYE } from './t3simple.js';
import { vehicles, byId, fileUrl, variantOf, fleetNumbers, liveries, liveryVehicle, liveryUrl } from './vehicles.js';
import { hangConsist, poseSection } from './consist.js';
import { placeUnit } from './articulated.js';
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js';
import { signalsAt, updateLights, lightsForCar, mergeLamps, carLamps, setLamps, beamsMesh } from './lamps.js';
import { CAR_PITCH, VEHICLE_TYPES } from './tram.js';
import { drawCallSignal, drawSwitchSignal } from './ledPanels.js';
import { drawSign, drawLedPanel, drawNumberPlate, shownSize, SIGN_SCALE } from './speedSigns.js';

const lambert = (color, extra = {}) => new THREE.MeshLambertMaterial({ color, ...extra });

// The plain parts of a sign, a signal or a lamp (a colour each, no texture) drawn as one mesh, their colours the
// corners' (#908: each was a draw call and a material of its own); a hidden one (the pole of a sign that hangs) goes.
// `key`: a kind whose parts are always the same, its geometry then made once for all of them. `keep`: parts left as they are
const PLAIN = new THREE.MeshLambertMaterial({ vertexColors: true });
PLAIN.userData.shared = true;
const plainGeometry = new Map();
export function onePiece(g, key = null, keep = []) {
  const own = g.children.filter((m) => m.isMesh && m.material.isMeshLambertMaterial && !m.material.map && !m.material.transparent && !keep.includes(m));
  if (!own.length) return null;
  let geo = key && plainGeometry.get(key);
  if (!geo) {
    geo = mergeGeometries(own.filter((m) => m.visible).map((m) => {
      m.updateMatrix();
      const p = m.geometry.clone().applyMatrix4(m.matrix), n = p.attributes.position.count, c = new Float32Array(3 * n), was = p.attributes.color;
      // (one merged before keeps its corners' colours: a hung signal's, its rod added since)
      if (was) c.set(was.array); else for (let i = 0; i < n; i++) m.material.color.toArray(c, 3 * i);
      p.deleteAttribute('uv');
      return p.setAttribute('color', new THREE.BufferAttribute(c, 3));
    }));
    if (key) { geo.userData.shared = true; plainGeometry.set(key, geo); }
  }
  for (const m of own) { g.remove(m); disposeModel(m); }
  const one = new THREE.Mesh(geo, PLAIN);
  g.add(one);
  return one;
}

// Resources that outlive one object carry userData.shared: the detailed T3's geometry and textures
// (every set shares them), the cached sign and leaf textures. disposeModel leaves them alone.
const shared = (x) => !!x.userData?.shared;
const texturesOf = (m) => Object.values(m).filter((v) => v?.isTexture);

// Frees the GPU memory of an object that leaves for good (an AI tram, a cross-street car, the last
// shift's objects): its geometries, materials and their textures. It skips the shared ones and the
// world's geometry, whose arrays are dropped after upload (src/world.js uploadWorld), so it could not be
// uploaded again. (Without it, every AI tram left 5 canvas textures and a material on the GPU.)
export function disposeModel(root) {
  root.traverse((o) => {
    const g = o.geometry;
    if (g && !g.userData.release && !shared(g)) g.dispose();
    if (o.isInstancedMesh) o.dispose();
    for (const m of [o.material].flat()) {
      if (!m || shared(m)) continue;
      for (const tex of texturesOf(m)) if (!shared(tex)) tex.dispose();
      m.dispose();
    }
  });
}

// Fade a model in/out by its materials' opacity (each model owns its materials).
export function setOpacity(obj, a) {
  obj.visible = a > 0.01;
  obj.traverse((o) => {
    const m = o.material;
    if (!m) return;
    // (glass keeps its own opacity: userData.opacity, src/rigged.js. A material blended from the start
    // stays blended: the hybrid's fleet numbers are a decal on a clear canvas, whose clear pixels drew
    // black once the faded-in tram went opaque)
    const base = m.userData.opacity ?? 1;
    m.userData.blend ??= m.transparent;
    m.userData.fade = a;
    m.transparent = a < 0.999 || base < 1 || m.userData.blend;
    m.opacity = a * base;
    m.depthWrite = a > 0.5 && base === 1 && !m.userData.blend;
  });
}

function canvasTexture(w, h, draw) {
  const cv = document.createElement('canvas');
  cv.width = w; cv.height = h;
  draw(cv.getContext('2d'), w, h);
  const t = new THREE.CanvasTexture(cv);
  t.colorSpace = THREE.SRGBColorSpace;
  t.anisotropy = 4;
  return t;
}

// a texture cached for the whole page (signs, plates): marked shared, so disposeModel keeps it
const keptTexture = (w, h, draw) => { const tex = canvasTexture(w, h, draw); tex.userData.shared = true; return tex; };

// The T3's number plates and cards (the maintainer's photos, 2026-10-23): the route number on the roof box at
// the front and on the mirror arm (white digits on DPP blue, no border; the mirror one smaller and
// taller than wide), on the rear at the bottom of the rear window inverted (blue digits on white),
// and behind the windscreen the destination card (blue capitals on white with a blue frame, two
// lines, centred) and the run number card (white on black, on the side pane left of the frame support
// as seen from the front).
const DPP_BLUE = '#1f57a8';
// (fill: the font size as a share of the plate height; digits are ~0.72 of it)
function numberTexture(line, w, h, fg, bg, fill = 0.85) {
  return canvasTexture(w, h, (g) => {
    g.fillStyle = bg;
    g.fillRect(0, 0, w, h);
    g.fillStyle = fg;
    const text = String(line);
    let size = h * fill;
    g.font = `bold ${size}px "Arial Narrow", Arial, sans-serif`;
    while (g.measureText(text).width > w * 0.86 && size > 10) { size -= 2; g.font = `bold ${size}px "Arial Narrow", Arial, sans-serif`; }
    g.textAlign = 'center';
    g.textBaseline = 'middle';
    g.fillText(text, w / 2, h / 2 + h * 0.04);
  });
}
// A T3M's displays are green dot-matrix LEDs (the maintainer's photos of 8015 and 8080, 2026-11-09: the top number plate
// and the panel with the destination and the next stop): the text drawn in white on black, then sampled into round
// diodes on a pitch, lit where the text covers their centre, dim where not.
function ledDots(g, w, h, pitch, draw) {
  const src = document.createElement('canvas');
  src.width = w; src.height = h;
  const s = src.getContext('2d');
  s.fillStyle = '#000'; s.fillRect(0, 0, w, h);
  s.fillStyle = '#fff'; s.textBaseline = 'middle';
  draw(s, w, h);
  const px = s.getImageData(0, 0, w, h).data;
  g.fillStyle = '#0a0f0a'; g.fillRect(0, 0, w, h);
  for (let y = pitch / 2; y < h; y += pitch) for (let x = pitch / 2; x < w; x += pitch) {
    g.fillStyle = px[(Math.floor(y) * w + Math.floor(x)) * 4] > 110 ? '#a8f06e' : '#172414';
    g.beginPath(); g.arc(x, y, pitch * 0.38, 0, 2 * Math.PI); g.fill();
  }
}
const ledFace = (w, h, pitch, draw) => canvasTexture(w, h, (g) => ledDots(g, w, h, pitch, draw));
// The route box on the built-in car's front cap (src/t3simple.js ROUTE_BOX): in a dark rim, white digits on DPP
// blue, or a T3M's green display; the corners square on a T3, rounded on a T3SUCS and a T3M (maintainer,
// 2026-11-10: a T3SUCS's plate sits behind a window of the shape of a T3M's display), clear outside them (the plate's material tests the alpha). The digits 0.8 of
// the box's height, bold and wide as on 6892 and 7290. No variant: conflig's classic, over the box in its texture.
function routeBoxTexture(line, variant) {
  if (!variant) return numberTexture(line, 160, 128, '#ffffff', DPP_BLUE, 0.9);
  const H = 128, W = Math.round((H * ROUTE_BOX.w) / ROUTE_BOX.h), rim = 5, r = variant === 'T3' ? 0 : (H * ROUTE_BOX.r) / ROUTE_BOX.h;
  return canvasTexture(W, H, (g) => {
    g.fillStyle = '#1b1c1d';
    g.beginPath(); g.roundRect(0, 0, W, H, r); g.fill();
    const w = W - 2 * rim, h = H - 2 * rim, text = String(line);
    g.save();
    g.beginPath(); g.roundRect(rim, rim, w, h, Math.max(0, r - rim)); g.clip();
    g.translate(rim, rim);
    if (variant === 'T3M') {
      ledDots(g, w, h, 5, (s) => { s.font = `bold ${h * 0.8}px "Arial Narrow", Arial, sans-serif`; s.textAlign = 'center'; s.fillText(text, w / 2, h / 2 + 4); });
    } else {
      g.fillStyle = DPP_BLUE; g.fillRect(0, 0, w, h);
      g.fillStyle = '#ffffff';
      g.font = 'bold 100px Arial, sans-serif';
      // (the digits' own box scaled to 0.8 of the box, squeezed only past 0.88 of its width)
      const m = g.measureText(text), L = m.actualBoundingBoxLeft, R = m.actualBoundingBoxRight, A = m.actualBoundingBoxAscent, D = m.actualBoundingBoxDescent;
      const k = (0.8 * H) / (A + D), kx = Math.min(k, (0.88 * w) / (L + R));
      g.setTransform(kx, 0, 0, k, W / 2 - (kx * (R - L)) / 2, H / 2 - (k * (D - A)) / 2);
      g.fillText(text, 0, 0);
    }
    g.restore();
  });
}
// the T3M's side panel: the route number large on the left, the destination over the next stop beside it (each only
// when the set has it)
function ledPanelTexture(line, dest, next) {
  return ledFace(512, 160, 4, (s, w, h) => {
    const fit = (text, x, y, size, max, weight = 'bold') => {
      let px = size;
      do { s.font = `${weight} ${px}px "Arial Narrow", Arial, sans-serif`; px -= 2; } while (s.measureText(text).width > max && px > 12);
      s.fillText(text, x, y);
    };
    s.textAlign = 'center';
    fit(String(line), 76, h / 2 + 6, 134, 140);
    s.textAlign = 'left';
    if (dest) fit(dest.toUpperCase(), 168, next ? 48 : h / 2 + 4, 60, w - 180);
    if (next) fit(next, 168, 118, 44, w - 180, 'normal');
  });
}
const mirrorPlateTexture = (line) => numberTexture(line, 104, 128, '#ffffff', DPP_BLUE, 0.85);
// in the rear window: navy on white, or a T3M's green display as on its front (#600, a tester's note of 2026-11-14:
// "The end panel with line number on T3M type should be same led dot style as in front")
const rearPlateTexture = (line, variant) => variant === 'T3M'
  ? ledFace(144, 128, 5, (s, w, h) => { s.font = `bold ${h * 0.8}px "Arial Narrow", Arial, sans-serif`; s.textAlign = 'center'; s.fillText(String(line), w / 2, h / 2 + 4); })
  : numberTexture(line, 144, 128, '#1d3f86', '#f4f4f0', 1.0);
const runCardTexture = (run) => numberTexture(run, 112, 72, '#f4f4f0', '#151515', 0.8);
// the destination in capitals on two lines when it is more than one word (split nearest the middle)
function destinationTexture(name) {
  return canvasTexture(320, 128, (g, w, h) => {
    g.fillStyle = '#f4f4f0';
    g.fillRect(0, 0, w, h);
    g.strokeStyle = DPP_BLUE;
    g.lineWidth = 6;
    g.strokeRect(5, 5, w - 10, h - 10);
    if (!name) return;
    const words = name.toUpperCase().split(/\s+/);
    let lines = [words.join(' ')];
    if (words.length > 1) {
      let best = null;
      for (let k = 1; k < words.length; k++) {
        const a = words.slice(0, k).join(' '), b = words.slice(k).join(' ');
        if (!best || Math.abs(a.length - b.length) < Math.abs(best[0].length - best[1].length)) best = [a, b];
      }
      lines = best;
    }
    g.fillStyle = DPP_BLUE;
    g.textAlign = 'center';
    g.textBaseline = 'middle';
    let size = lines.length > 1 ? 46 : 56;
    const fit = () => lines.every((l) => g.measureText(l).width < w - 28);
    g.font = `bold ${size}px "Arial Narrow", Arial, sans-serif`;
    while (!fit() && size > 14) { size -= 2; g.font = `bold ${size}px "Arial Narrow", Arial, sans-serif`; }
    lines.forEach((l, i) => g.fillText(l, w / 2, h / 2 + (i - (lines.length - 1) / 2) * size * 1.05 + 2));
  });
}

// A T3 set of one or two cars (Prague ran most T3s as two-car multiple units). The cars are
// separate children so each can follow the track on its own bogies: see placeConsist().
// Each set owns its materials (traffic fades them individually).
// dest: the destination card's text (none: no card); run: the run number card
// vehicle: a vehicle's id (assets/vehicles.json); one not loaded gives way to the first loaded one in the index
// (pickVehicle). dealt: { type, numbers, livery } from the run's FleetDealer (src/vehicles.js), the set's type, its
// cars' fleet numbers and the livery it wears (its id, null for the vehicle's own). Without it (a test page, a
// picture): variant, one of the vehicle's types ('T3', 'T3SUCS', 'T3M' for the built-in car), else one from the run
// number (variantOf), the numbers from the run number too; `livery` an id.
export function makeT3({ line = '22', cars = 1, vehicle = null, dest = null, run = '', variant = null, dealt = null, livery = null } = {}) {
  const root = new THREE.Group(), v = pickVehicle(vehicle), loader = v?.loader ?? loadedLoader();
  const type = dealt?.type ?? variant ?? variantOf(v, run) ?? 'T3SUCS', fleet = dealt?.numbers ?? fleetNumbers(v, type, run, cars);
  const look = lookOf(v, dealt ? dealt.livery : livery);
  root.userData.line = line;
  root.userData.vehicle = v?.id ?? null;
  root.userData.fleet = fleet;   // (the cars' fleet numbers: the dealt ones, else from the run number)
  root.userData.livery = look?.id ?? null;
  if (loader === 'gltf-classic') { makeDetailedSet(root, detailedProto, line, cars, dest, run); root.userData.kind = 'classic'; return root; }
  if (loader === 'gltf') { makeDetailedSet(root, gltfProtos.get(v.id), line, cars, dest, run); root.userData.kind = 'gltf'; return root; }
  if (loader === 'gltf-rigged') { makeRiggedSet(v?.id ?? riggedIds()[0], root, line, cars, dest, run, CONTACT_WIRE - RAIL_TOP, fleet, look); root.userData.kind = 'rigged'; return root; }
  makeSimpleSet(root, cars, dest, plateMats(line, dest, run, type), CONTACT_WIRE - RAIL_TOP, {
    variant: type, fleet, paint: look?.colours, numbers: look?.numbers,
    body: look?.bySlot.get('body'), lights: look?.bySlot.get('lights'),
  });
  Object.assign(root.userData, { kind: 'simple', dest, run, mirrorEye: MIRROR_EYE });
  return root;
}

// A livery's look on vehicle v (#529; src/vehicles.js liveryProblems has checked its slots): by each slot material's
// name, its texture (loaded once, shared by every set that wears it) and colour; the built-in car's painted
// colours; the fleet numbers' font and colour. null: the vehicle's own (an id that is not v's livery too).
const LOOKS = new Map(), LIVERY_MAPS = new Map();
function lookOf(v, id) {
  const l = id && liveries.get(id);
  if (!l || liveryVehicle(l) !== v?.id) return null;
  if (LOOKS.has(id)) return LOOKS.get(id);
  const bySlot = new Map(), colours = {};
  const slotOf = (s) => [v.slots?.[s] || []].flat();
  for (const [s, path] of Object.entries(l.textures || {})) for (const m of slotOf(s)) bySlot.set(m, { ...bySlot.get(m), map: liveryMap(liveryUrl(l, path), v.loader === 'builtin') });
  for (const [s, c] of Object.entries(l.colours || {})) {
    if (v.colours?.includes(s)) colours[s] = c;
    for (const m of slotOf(s)) bySlot.set(m, { ...bySlot.get(m), colour: c });
  }
  const look = { id, bySlot, colours, numbers: l.numbers || null };
  LOOKS.set(id, look);
  return look;
}
function liveryMap(url, flipY) {
  if (!LIVERY_MAPS.has(url)) {
    const t = new THREE.TextureLoader().load(localUrl(url));
    t.colorSpace = THREE.SRGBColorSpace;
    t.flipY = flipY;   // The built-in canvas starts at the top. glTF uses v down the image.
    t.wrapS = t.wrapT = THREE.RepeatWrapping;
    t.anisotropy = 8;
    t.userData.shared = true;
    LIVERY_MAPS.set(url, t);
  }
  return LIVERY_MAPS.get(url);
}

// The vehicle a set is built as: the one asked for when it is loaded, else the first loaded one in the index's order
// (the built-in car is always loaded); null without a registry (a test page that loads a model by itself, which
// then builds with loadedLoader).
const loaded = (v) => v.loader === 'builtin' || (v.loader === 'gltf-rigged' ? riggedReady(v.id)
  : v.loader === 'gltf-classic' ? !!detailedProto : gltfProtos.has(v.id));
export function pickVehicle(id) {
  const v = byId.get(id);
  return v && loaded(v) ? v : vehicles.find(loaded) ?? null;
}
const loadedLoader = () => (riggedIds().length ? 'gltf-rigged' : detailedProto ? 'gltf-classic' : 'builtin');

// Load a vehicle's files and make its template, once. get(url) -> a fetch-like body (the loading screen's
// Loader.get counts its bytes): the files first, all of them, then the loader its manifest names.
const loads = new Map();
const MIME = { gltf: 'model/gltf+json', glb: 'model/gltf-binary', bin: 'application/octet-stream', jpg: 'image/jpeg', jpeg: 'image/jpeg', png: 'image/png', webp: 'image/webp', json: 'application/json' };
// (without the loading screen: a fetch-like body as its Loader.get gives, an installed package's file from its blob)
const fetchBody = async (u) => {
  const r = await fetch(localUrl(u)), buf = r.ok ? await r.arrayBuffer() : null;
  return { ok: r.ok, url: u, arrayBuffer: async () => buf, json: async () => JSON.parse(new TextDecoder().decode(buf)), blobUrl: (type) => URL.createObjectURL(new Blob([buf], { type })) };
};
export function loadVehicle(v, get = fetchBody) {
  if (!loads.has(v.id)) loads.set(v.id, (async () => {
    const res = await Promise.all((v.files || []).map((f) => get(fileUrl(v, f.path))));
    const missing = v.files.filter((f, i) => !res[i].ok).map((f) => f.path);
    if (missing.length) throw new Error(`vehicle ${v.id}: files missing: ${missing.join(', ')}`);
    const body = (path) => res[v.files.findIndex((f) => f.path === path)];
    // (the glTF's own references to its buffers and images resolve to the files already downloaded)
    const blobs = () => Object.fromEntries(v.files.map((f, i) => [fileUrl(v, f.path), res[i].blobUrl(MIME[f.path.split('.').pop().toLowerCase()])]));
    if (v.loader === 'gltf-rigged') await loadRigged(v, body(v.model), body(v.rig), VEHICLE_TYPES[v.type], CONTACT_WIRE - RAIL_TOP);
    else if (v.loader === 'gltf-classic') await loadDetailedT3(fileUrl(v, v.model), blobs());
    else if (v.loader === 'gltf') await loadGltfVehicle(v, blobs());
    return v;
  })());
  return loads.get(v.id);
}
// whether vehicle `id`'s load has begun (a ride's start names the model's load on its loading screen where not, #1315)
export const vehicleAsked = (id) => loads.has(id);

// A vehicle's template forgotten (an installed package removed, or refused by its check: src/packages.js)
export function forgetVehicle(id) { loads.delete(id); gltfProtos.delete(id); forgetRigged(id); }

// One car of vehicle v as the game draws it at its full level (#530, the package check: src/packages.js): its
// triangles and draw calls, and its box in the car's frame (x across, y up from the rail plane, z along).
export function vehicleFit(v) {
  const set = makeT3({ vehicle: v.id, cars: 1, line: '22', run: '801', dest: 'Test' });
  set.updateMatrixWorld(true);
  const box = new THREE.Box3(), b = new THREE.Box3();
  let triangles = 0, drawCalls = 0;
  set.traverseVisible((o) => {
    if (!o.isMesh) return;
    const g = o.geometry, groups = Array.isArray(o.material) ? Math.max(1, g.groups.length) : 1;
    drawCalls += groups;
    triangles += (g.index ? g.index.count : g.attributes.position.count) / 3;
    if (!g.boundingBox) g.computeBoundingBox();
    box.union(b.copy(g.boundingBox).applyMatrix4(o.matrixWorld));
  });
  set.updateMatrixWorld(true);
  const inv = new THREE.Matrix4().copy(set.matrixWorld).invert();
  box.applyMatrix4(inv);
  return { triangles: Math.round(triangles), drawCalls, size: box.getSize(new THREE.Vector3()).toArray(), low: box.min.y, kind: set.userData.kind };
}

// A tier-1 glTF vehicle (loader 'gltf', docs/vehicles.md): a still model in metres, its origin on the rail plane
// midway between the bogie pivots, +Y up, facing the manifest's `forward` ('+Z', the game's, unless it says '+X',
// '-X' or '-Z'). Its meshes are baked into the game's axes once; its pivots are its type's (src/tram.js).
const gltfProtos = new Map();
const TURN = { '+Z': 0, '+X': -Math.PI / 2, '-Z': Math.PI, '-X': Math.PI / 2 };
async function loadGltfVehicle(v, files) {
  const { GLTFLoader } = await import('three/addons/loaders/GLTFLoader.js');
  const manager = new THREE.LoadingManager();
  manager.setURLModifier((u) => files[u] || localUrl(u));
  const gl = await new GLTFLoader(manager).loadAsync(fileUrl(v, v.model));
  const turn = new THREE.Matrix4().makeRotationY(TURN[v.forward ?? '+Z'] ?? 0);
  gl.scene.updateMatrixWorld(true);
  const proto = new THREE.Group(), box = new THREE.Box3();
  gl.scene.traverse((o) => {
    if (!o.isMesh) return;
    const g = o.geometry.clone().applyMatrix4(new THREE.Matrix4().multiplyMatrices(turn, o.matrixWorld));
    g.computeBoundingBox(); g.computeBoundingSphere();
    box.union(g.boundingBox);
    const m = new THREE.Mesh(g, o.material);
    m.name = o.name;
    proto.add(m);
  });
  if (!proto.children.length) throw new Error(`vehicle ${v.id}: no meshes in ${v.model}`);
  const type = VEHICLE_TYPES[v.type];
  if (!type) throw new Error(`vehicle ${v.id}: unknown type ${v.type}`);
  proto.userData = { bogie: type.bogies / 2, bodyFront: box.max.z };
  for (const m of proto.children) for (const x of [m.geometry, ...texturesOf(m.material)]) x.userData.shared = true;
  gltfProtos.set(v.id, proto);
  return proto;
}

// the plates' and cards' materials of a set: route box and mirror plate glowing, the cards on the glass lit like the body
function plateMats(line, dest, run, variant) {
  const plate = (map, extra) => new THREE.MeshBasicMaterial({ map, polygonOffset: true, polygonOffsetFactor: -2, ...extra });
  const card = (map) => new THREE.MeshLambertMaterial({ map, polygonOffset: true, polygonOffsetFactor: -2 });
  return {
    rbMat: plate(routeBoxTexture(line, variant), { alphaTest: 0.5 }), mirMat: plate(mirrorPlateTexture(line)), rearMat: (variant === 'T3M' ? plate : card)(rearPlateTexture(line, variant)),
    destMat: card(destinationTexture(dest)), runMat: card(runCardTexture(run)),
    ...(variant === 'T3M' ? { ledMat: plate(ledPanelTexture(line, dest, null)) } : {}),
  };
}

// The classic detailed T3 (Sketchfab "Tatra T3" low-poly model, CC BY-NC 4.0; see assets/t3/LICENSE.txt), the
// player's choice beside the hybrid (src/rigged.js): simpler, no saloon and no moving parts.
// reduced to a single 2048 px colour texture with the ambient occlusion baked in. Its axes were
// found by principal component analysis of the body: length e1 (front = wipers), width e2
// (doors on +e2 = right), height e3 (wheels on +e3 = down); units are metres (body 14.0 m).
let detailedProto = null;
export const CONTACT_WIRE = 5.34;  // contact wire over top of rail (the track profile; src/heights.js)
export const RAIL_TOP = 0;         // the wheels stand on the profile: it is the top of rail (src/heights.js)

// files: { url: blob URL } of parts already downloaded (the loading screen counts their bytes)
export async function loadDetailedT3(url, files = {}) {
  const { GLTFLoader } = await import('three/addons/loaders/GLTFLoader.js');
  const manager = new THREE.LoadingManager();
  manager.setURLModifier((u) => files[u] || localUrl(u));
  const gl = await new GLTFLoader(manager).loadAsync(url);
  const src = gl.scene;
  src.updateMatrixWorld(true);
  // The car's axes come from its 8 wheels (the body is too box-like for a reliable principal
  // axis analysis): forward from the rear to the front axle midpoints, left from the right to the
  // left wheels, up square to both. A rough length axis only sorts the wheels into groups.
  const rough = new THREE.Vector3(0.678, -0.157, 0.718).normalize();
  const wheelPts = [];
  const v = new THREE.Vector3();
  src.traverse((o) => {
    if (!o.isMesh || !o.name.startsWith('wheels')) return;
    const p = o.geometry.attributes.position;
    for (let i = 0; i < p.count; i++) wheelPts.push(v.fromBufferAttribute(p, i).applyMatrix4(o.matrixWorld).clone());
  });
  const mid = wheelPts.reduce((a, b) => a.add(b), new THREE.Vector3()).divideScalar(wheelPts.length);
  const bodyMid = new THREE.Vector3(); let nb = 0;
  src.traverse((o) => {
    if (!o.isMesh || !o.name.startsWith('body')) return;
    const p = o.geometry.attributes.position;
    for (let i = 0; i < p.count; i++) { bodyMid.add(v.fromBufferAttribute(p, i).applyMatrix4(o.matrixWorld)); nb++; }
  });
  bodyMid.divideScalar(nb);
  const roughUp = bodyMid.clone().sub(mid);
  roughUp.addScaledVector(rough, -roughUp.dot(rough)).normalize();
  const roughLeft = new THREE.Vector3().crossVectors(roughUp, rough); // up x forward = left
  const groups = new Map(); // "front/rear" + "left/right" -> mean point
  for (const p of wheelPts) {
    const d = p.clone().sub(mid);
    const k = (d.dot(rough) > 0 ? 'F' : 'B') + (d.dot(roughLeft) > 0 ? 'L' : 'R');
    if (!groups.has(k)) groups.set(k, { c: new THREE.Vector3(), n: 0 });
    const g = groups.get(k); g.c.add(p); g.n++;
  }
  const G = (k) => groups.get(k).c.clone().divideScalar(groups.get(k).n);
  const fwd = G('FL').add(G('FR')).sub(G('BL')).sub(G('BR')).normalize();
  const left = G('FL').add(G('BL')).sub(G('FR')).sub(G('BR'));
  left.addScaledVector(fwd, -left.dot(fwd)).normalize();
  const up = new THREE.Vector3().crossVectors(fwd, left); // forward x left = up
  // local car axes: x = left, y = up, z = forward
  const rot = new THREE.Matrix4().set(left.x, left.y, left.z, 0, up.x, up.y, up.z, 0, fwd.x, fwd.y, fwd.z, 0, 0, 0, 0, 1);
  const proto = new THREE.Group();
  src.traverse((o) => {
    if (!o.isMesh) return;
    const g = o.geometry.clone().applyMatrix4(new THREE.Matrix4().multiplyMatrices(rot, o.matrixWorld));
    const m = new THREE.Mesh(g, o.material);
    m.name = o.name;
    proto.add(m);
  });
  // origin: on the rails (bottom of the wheels), centred between the wheels across and along
  const wb = new THREE.Box3();
  for (const m of proto.children) if (m.name.startsWith('wheels')) { m.geometry.computeBoundingBox(); wb.union(m.geometry.boundingBox); }
  const shift = new THREE.Matrix4().makeTranslation(-(wb.min.x + wb.max.x) / 2, -wb.min.y, -(wb.min.z + wb.max.z) / 2);
  for (const m of proto.children) m.geometry.applyMatrix4(shift);
  // bogie pivots (between each bogie's two axles) and the pantograph
  const wheelZ = [];
  for (const m of proto.children) if (m.name.startsWith('wheels')) {
    const p = m.geometry.attributes.position;
    for (let i = 0; i < p.count; i++) wheelZ.push(p.getZ(i));
  }
  const front = wheelZ.filter((z) => z > 0), rear = wheelZ.filter((z) => z < 0);
  const bogie = ((front.reduce((a, b) => a + b, 0) / front.length) - (rear.reduce((a, b) => a + b, 0) / rear.length)) / 2;
  // raise the pantograph head to the contact wire: stretch the frame up from its base
  const pan = proto.children.filter((m) => m.name.startsWith('power'));
  const pb = new THREE.Box3();
  for (const m of pan) { m.geometry.computeBoundingBox(); pb.union(m.geometry.boundingBox); }
  const base = pb.min.y, k = (CONTACT_WIRE - RAIL_TOP - 0.01 - base) / (pb.max.y - base);
  for (const m of pan) {
    const p = m.geometry.attributes.position;
    for (let i = 0; i < p.count; i++) p.setY(i, base + (p.getY(i) - base) * k);
    p.needsUpdate = true;
  }
  for (const m of proto.children) { m.geometry.computeBoundingBox(); m.geometry.computeBoundingSphere(); }
  const body = new THREE.Box3();
  for (const m of proto.children) if (m.name.startsWith('body')) body.union(m.geometry.boundingBox);
  proto.userData = { bogie, panto: (pb.min.z + pb.max.z) / 2, bodyFront: body.max.z, boxes: paintedBoxes(proto), cards: glassCards(proto) };
  proto.userData.lamps = classicLamps(proto);
  const mat = proto.children[0].material;
  mat.metalness = 0; mat.roughness = 0.75;
  // (not the material: each set clones it, and a clone copies userData)
  for (const m of proto.children) for (const x of [m.geometry, ...texturesOf(m.material)]) x.userData.shared = true;
  detailedProto = proto;
  return proto;
}

// The route number boxes painted in the model's texture (pixel rectangles in its colour map, found
// by colour): map each rectangle's corners onto the model through the triangle whose texture
// coordinates contain its centre (glTF texture v runs downwards), then make an upright quad over
// it, a little proud of the surface and a little larger. The rear box mirrors the front one.
const PAINTED = [[513, 46, 550, 92], [1873, 1078, 1909, 1124]]; // front dome, front right corner
function paintedBoxes(proto, W = 2048, H = 2048) {
  const boxes = [];
  for (const [x0, y0, x1, y1] of PAINTED) {
    const uc = (x0 + x1) / 2 / W, vc = (y0 + y1) / 2 / H;
    let tri = null;
    for (const m of proto.children) {
      const g = m.geometry, P = g.attributes.position, U = g.attributes.uv;
      if (!U || tri) continue;
      const cnt = g.index ? g.index.count : P.count;
      for (let t = 0; t < cnt && !tri; t += 3) {
        const ii = [0, 1, 2].map((q) => (g.index ? g.index.getX(t + q) : t + q));
        const a = ii.map((i) => [U.getX(i), U.getY(i)]);
        const w = bary(a, uc, vc);
        if (w && w.every((x) => x > -1e-4)) tri = { a, p: ii.map((i) => new THREE.Vector3().fromBufferAttribute(P, i)) };
      }
    }
    if (!tri) continue;
    const at = (u, v) => { const w = bary(tri.a, u, v); return tri.p[0].clone().multiplyScalar(w[0]).addScaledVector(tri.p[1], w[1]).addScaledVector(tri.p[2], w[2]); };
    const corners = [[x0, y0], [x1, y0], [x1, y1], [x0, y1]].map(([x, y]) => at(x / W, y / H));
    const n = new THREE.Vector3().crossVectors(tri.p[1].clone().sub(tri.p[0]), tri.p[2].clone().sub(tri.p[0])).normalize();
    const c = corners.reduce((s, v) => s.add(v), new THREE.Vector3()).divideScalar(4);
    if (n.dot(c.clone().setY(0)) < 0) n.negate(); // outwards
    const up = new THREE.Vector3(0, 1, 0).addScaledVector(n, -n.y).normalize();
    const right = new THREE.Vector3().crossVectors(up, n).normalize();
    let r0 = Infinity, r1 = -Infinity, u0 = Infinity, u1 = -Infinity;
    for (const v of corners) { const d = v.clone().sub(c); r0 = Math.min(r0, d.dot(right)); r1 = Math.max(r1, d.dot(right)); u0 = Math.min(u0, d.dot(up)); u1 = Math.max(u1, d.dot(up)); }
    boxes.push({ c: c.addScaledVector(n, 0.012), n, up, right, w: (r1 - r0) * 1.12, h: (u1 - u0) * 1.12 });
  }
  return boxes;
}

// The cards on the windows: the model's windows are painted in its (opaque) texture, so the cards lie
// on the glass, 5 mm proud, following its slope: found by casting a ray at the window from outside.
// [name, x (left +), bottom height, width, height, end (+1 front, -1 rear)] in metres; the windscreen's
// flat middle pane runs from x −0.62 to +0.58 between the frame supports (measured by raycasting), from
// 1.71 m up; a wiper arm stands out at x −0.36; the side panes curve back beyond the supports. The
// destination card in the middle pane's middle, the run number on the right-hand side pane (left as
// seen from the front), just past the frame support.
const CARDS = [
  ['dest', -0.02, 1.75, 0.46, 0.19, 1],
  ['run', -0.75, 1.75, 0.15, 0.1, 1],
  ['rear', 0, 1.75, 0.34, 0.3, -1],
];
function glassCards(proto, cards = CARDS) {
  proto.updateMatrixWorld(true);
  const ray = new THREE.Raycaster(), out = {};
  for (const [name, x, y0, w, h, end] of cards) {
    const y = y0 + h / 2;
    ray.set(new THREE.Vector3(x, y, end * 20), new THREE.Vector3(0, 0, -end));
    const hit = ray.intersectObjects(proto.children, false)[0];
    if (!hit) continue;
    const n = hit.face.normal.clone();
    if (n.z * end < 0) n.negate(); // outwards
    const up = new THREE.Vector3(0, 1, 0).addScaledVector(n, -n.y).normalize();
    const right = new THREE.Vector3().crossVectors(up, n).normalize();
    out[name] = { c: hit.point.clone().addScaledVector(n, 0.005), n, up, right, w, h };
  }
  return out;
}
// Classic 6938 has two copies of lights_low (opposite winding). Use one for the
// lenses only, leaving the backing plates and the original texture in place.
const CLASSIC_HEADS = [-0.549, 0.521].map(x => [x, 1.121, 7.002]);
function classicLamps(proto) {
  const lamps = [], fns = [];
  const add = (fn, g, color) => {
    const part = g.index ? g.toNonIndexed() : g;
    part.deleteAttribute('normal'); part.deleteAttribute('uv');
    const c = new THREE.Color(color), attr = new THREE.BufferAttribute(new Float32Array(part.attributes.position.count * 3), 3);
    for (let i = 0; i < attr.count; i++) attr.setXYZ(i, c.r, c.g, c.b);
    lamps.push(part.setAttribute('color', attr));
    fns.push(fn);
  };
  const src = proto.children.find(m => m.name.startsWith('lights_low')).geometry;
  const p = (src.index ? src.toNonIndexed() : src).attributes.position;
  const lenses = new Map();
  for (let i = 0; i < p.count; i += 3) {
    const x = p.getX(i), z = p.getZ(i), y = p.getY(i);
    // The lenses stop 10 mm inside the backing plate at top and bottom.
    const bottom = y > 2 ? 2.21 : y > 1.17 ? 1.18 : 1.03, top = y > 2 ? 2.37 : y > 1.17 ? 1.31 : 1.16;
    if ([i, i + 1, i + 2].some(j => p.getY(j) < bottom || p.getY(j) > top)) continue;
    const fn = y > 1.17 ? (x > 0 ? 'indL' : 'indR') : z > 0 ? 'pos' : 'corner';
    const key = fn + Math.sign(x);
    if (!lenses.has(key)) lenses.set(key, { fn, points: [] });
    for (let j = i; j < i + 3; j++) lenses.get(key).points.push(p.getX(j), p.getY(j), p.getZ(j));
  }
  for (const { fn, points } of lenses.values()) {
    const g = new THREE.BufferGeometry().setAttribute('position', new THREE.Float32BufferAttribute(points, 3));
    add(fn, g, fn === 'corner' ? '#d8261a' : fn === 'pos' ? '#f2efe4' : '#ff9a22');
  }
  // The asset lacks the inner cluster. Fit it to the curved rear like the route cards.
  const rear = glassCards(proto, [['left', 0.47, 0.915, 0.2, 0.07, -1], ['right', -0.47, 0.915, 0.2, 0.07, -1],
    ['white', 0, 0.923, 0.16, 0.055, -1]]);
  for (const b of [rear.left, rear.right]) add('extra', boxQuad(b), '#d8261a');
  add('rev', boxQuad(rear.white), '#f4f4ee');
  for (const head of CLASSIC_HEADS) add('head', new THREE.CircleGeometry(0.073, 20).translate(...head), '#f2ecd6');
  return mergeLamps(lamps, fns, mergeGeometries);
}

function bary(a, u, v) {
  const d = (a[1][1] - a[2][1]) * (a[0][0] - a[2][0]) + (a[2][0] - a[1][0]) * (a[0][1] - a[2][1]);
  if (Math.abs(d) < 1e-12) return null;
  const w1 = ((a[1][1] - a[2][1]) * (u - a[2][0]) + (a[2][0] - a[1][0]) * (v - a[2][1])) / d;
  const w2 = ((a[2][1] - a[0][1]) * (u - a[2][0]) + (a[0][0] - a[2][0]) * (v - a[2][1])) / d;
  return [w1, w2, 1 - w1 - w2];
}
function boxQuad(b) {
  // upright quad: x along `right`, y along `up`, facing `n`
  const g = new THREE.PlaneGeometry(b.w, b.h);
  g.applyMatrix4(new THREE.Matrix4().makeBasis(b.right, b.up, b.n).setPosition(b.c));
  return g;
}

// A set of a still model (the classic, a tier-1 glTF): the template's meshes with the set's own copies of its
// materials (traffic fades sets individually), the geometry shared
function makeDetailedSet(root, proto, line, cars, dest, run) {
  const own = new Map(), mat = (m) => { if (!own.has(m)) own.set(m, m.clone()); return own.get(m); };
  const mats = { ...plateMats(line, dest, run), body: mat(proto.children[0].material) };
  root.userData.mats = mats;
  root.userData.dest = dest;
  root.userData.run = run;
  root.userData.bogie = proto.userData.bogie;
  root.userData.bodyFront = proto.userData.bodyFront;
  root.userData.cars = [];
  const { boxes = [], cards = {}, lamps } = proto.userData;
  if (lamps) {
    root.userData.lampState = {};
    mats.lamps = new THREE.MeshBasicMaterial({ vertexColors: true, toneMapped: false, side: THREE.DoubleSide,
      polygonOffset: true, polygonOffsetFactor: -1, polygonOffsetUnits: -1 });
  }
  for (let k = 0; k < cars; k++) {
    const car = new THREE.Group();
    car.rotation.order = 'YXZ';
    for (const m of proto.children) { const c = new THREE.Mesh(m.geometry, mat(m.material)); c.name = m.name; car.add(c); }
    // the leading car: the roof and mirror plates over the boxes painted in the texture, the cards
    // behind the windscreen (no destination card on a tram whose destination we do not know); the
    // last car: the inverted plate in the rear window
    if (k === 0) {
      if (boxes[0]) car.add(new THREE.Mesh(boxQuad(boxes[0]), mats.rbMat));
      // (the mirror plate is smaller than the box painted there, and taller than wide)
      if (boxes[1]) car.add(new THREE.Mesh(boxQuad({ ...boxes[1], w: 0.22, h: 0.28 }), mats.mirMat));
      if (cards.dest && dest) car.add(new THREE.Mesh(boxQuad(cards.dest), mats.destMat));
      if (cards.run) car.add(new THREE.Mesh(boxQuad(cards.run), mats.runMat));
    }
    if (k === cars - 1 && cards.rear) car.add(new THREE.Mesh(boxQuad(cards.rear), mats.rearMat));
    if (lamps) {
      const lp = car.userData.lamps = carLamps(lamps);
      car.add(new THREE.Mesh(lp.geo, mats.lamps));
      setLamps(lp, lightsForCar(k, root.userData.lampState));
      if (!k) car.add(car.userData.beams = beamsMesh(CLASSIC_HEADS));
    }
    root.add(car);
    root.userData.cars.push(car);
  }
  return root;
}

// Change the route number on the plates, the destination card and the run number (a new shift, a run
// continuing as another line). (A set made without a destination has no card to change.)
export function setConsistLine(model, line, dest = model.userData.dest, run = model.userData.run) {
  if (model.userData.rigged) { setRiggedLine(model, line, dest, run); return; }
  const u = model.userData, { mats } = u;
  const swap = (m, tex) => { if (!m) return; const old = m.map; m.map = tex; m.needsUpdate = true; old?.dispose(); };
  if (u.line !== line) {
    swap(mats.rbMat, routeBoxTexture(line, u.variant));
    swap(mats.mirMat, mirrorPlateTexture(line));
    swap(mats.rearMat, rearPlateTexture(line, u.variant));
  }
  if (u.dest !== dest) swap(mats.destMat, destinationTexture(dest));
  if (u.run !== run) swap(mats.runMat, runCardTexture(run));
  if (u.line !== line || u.dest !== dest) swap(mats.ledMat, ledPanelTexture(line, dest, u.next));
  Object.assign(u, { line, dest, run });
}

// The next stop on a T3M's side panel (the built-in car; other sets have none to show)
export function setNextStop(model, next) {
  const u = model.userData;
  if (!u.mats?.ledMat || u.next === next) return;
  const old = u.mats.ledMat.map;
  u.mats.ledMat.map = ledPanelTexture(u.line, u.dest, next);
  u.mats.ledMat.needsUpdate = true;
  old?.dispose();
  u.next = next;
}

// Put each car of a set on the track (`at(s)` -> [x, y, track bed height, roll]): each car rests on its two bogie
// pivots, so it yaws, pitches and leans with them, wheels on the rail heads. The hybrid and the built-in car hang
// each next car on the coupling and pose their bogies, wheels and couplers (src/consist.js); the still models (the
// classic, a tier-1 glTF) stand their cars CAR_PITCH apart, the body 0.6 m behind the coupler face, on their pivots
// (their type's running gear, src/articulated.js).
export function placeConsist(model, sFront, at) {
  const u = model.userData;
  if (u.kind !== 'classic' && u.kind !== 'gltf') { hangConsist(model, sFront, at); return; }
  const T = VEHICLE_TYPES.T3;
  u.cars.forEach((car, k) => {
    const c = sFront - k * CAR_PITCH - 0.6 - u.bodyFront; // car origin (midway between the bogies)
    car.rotation.order = 'YXZ'; // heading, then pitch, then the lean into a canted curve
    poseSection(car, placeUnit(T, c + T.length / 2, at).sections[0], RAIL_TOP);
  });
}

// A set's mechanisms from the game's state, whichever model (each acts only on what changes): the doors (0..1),
// the collector's contact height, the track brakes' magnets (a rigged vehicle's: src/rigged.js poseRigged); the brake lamps
// (`braking`), the indicators (`indicate`: 'left', 'right', 'hazard' or none, blinking by `clock` in s), the high
// beams (`highBeam`) on it, the built-in car (src/t3simple.js poseSimple) and the classic.
export function poseT3(model, state) {
  const k = model.userData.kind;
  if (k !== 'rigged' && k !== 'simple' && k !== 'classic') return;
  const s = 'indicate' in state ? { ...state, signals: signalsAt(state.indicate, state.clock ?? 0) } : state;
  if (k === 'rigged') poseRigged(model, s);
  else if (k === 'simple') poseSimple(model, s);
  else {
    const { cars, lampState } = model.userData;
    updateLights(lampState, s);
    cars.forEach((car, i) => setLamps(car.userData.lamps, lightsForCar(i, lampState)));
    if (s.highBeam !== undefined) cars[0].userData.beams.visible = s.highBeam;
  }
}

// A set's small parts drawn by their size on screen (the built-in car's: src/t3simple.js detailSimple; the hybrid has
// its levels, src/rigged.js setRiggedLevel; the still models are one mesh). `pxPerM`: the pixels a metre takes at the set.
export function setConsistDetail(model, pxPerM) {
  if (model.userData.kind === 'simple') detailSimple(model, pxPerM);
}

const CAR_COLORS = [0x2f4f7f, 0xa0a4a8, 0x1c1c1c, 0xe8e8e8, 0x7a1f1f, 0x3d5c3a, 0xc8b47a, 0x5a6f80, 0xd8d2c0, 0x324a63];
export function makeCar(seed = 0) {
  const g = new THREE.Group();
  const body = lambert(CAR_COLORS[seed % CAR_COLORS.length]);
  const lower = new THREE.Mesh(new THREE.BoxGeometry(1.8, 0.75, 4.3), body);
  lower.position.y = 0.6;
  const upper = new THREE.Mesh(new THREE.BoxGeometry(1.6, 0.55, 2.3), lambert(0x22303a));
  upper.position.set(0, 1.25, -0.2);
  const roof = new THREE.Mesh(new THREE.BoxGeometry(1.62, 0.06, 2.0), body);
  roof.position.set(0, 1.55, -0.2);
  g.add(lower, upper, roof);
  for (const [x, z] of [[-0.8, 1.4], [0.8, 1.4], [-0.8, -1.4], [0.8, -1.4]]) {
    const w = new THREE.Mesh(new THREE.CylinderGeometry(0.32, 0.32, 0.2, 10), lambert(0x111111));
    w.rotation.z = Math.PI / 2;
    w.position.set(x, 0.32, z);
    g.add(w);
  }
  // turn indicators at the four corners (+X is the car's left), lit by userData.blink(side, on)
  const amber = new THREE.MeshBasicMaterial({ color: 0xffa31a });
  const lamps = { left: [], right: [] };
  for (const [side, x] of [['left', 0.78], ['right', -0.78]]) {
    for (const z of [2.16, -2.16]) {
      const l = new THREE.Mesh(new THREE.BoxGeometry(0.18, 0.1, 0.04), amber);
      l.position.set(x, 0.82, z);
      l.visible = false;
      lamps[side].push(l);
      g.add(l);
    }
  }
  g.userData.blink = (side, on) => {
    for (const s of ['left', 'right']) for (const l of lamps[s]) l.visible = s === side && on;
    g.userData.signal = on ? side ?? null : null; // (the lit side: src/cars.js draws it)
  };
  return g; // facing +Z
}
// the box car stretched to a car type's size (src/carTypes.js: its length, width over the tyres, height), the size the
// traffic rules give it (#250; the box car is 4.3 × 1.8 × 1.58 m)
export function fitCar(car, type) {
  if (!type) return;
  car.scale.set(type.width / 1.8, type.height / 1.58, type.length / 4.3);
  car.userData.type = type; // (src/cars.js draws the type's model where it stands)
}

export const SHIRTS = [0x8b2f2f, 0x2f4f8b, 0x3c6b3c, 0x666666, 0xc29a3a, 0x222222, 0x8a5a9a, 0xd0d0d0, 0x2a5c63, 0xa8523a];
export function makePerson(seed = 0) {
  const g = new THREE.Group();
  const legs = new THREE.Mesh(new THREE.BoxGeometry(0.34, 0.85, 0.22), lambert(0x2a2f3a));
  legs.position.y = 0.43;
  const torso = new THREE.Mesh(new THREE.BoxGeometry(0.46, 0.66, 0.26), lambert(SHIRTS[seed % SHIRTS.length]));
  torso.position.y = 1.18;
  const head = new THREE.Mesh(new THREE.SphereGeometry(0.13, 8, 6), lambert(0xd9b38c));
  head.position.y = 1.65;
  g.add(legs, torso, head);
  return g;
}

// Traffic lights for cars (D2), all heads of the line in a few instanced meshes: a grey pole, a black
// housing with a black backplate, and three lamps (red, amber, green from the top) whose colour is set
// per instance, bright when lit, dark when not. heads: [{ x, z, h, face }] in world coordinates (h:
// the ground height; face: the turn about Y that points the lamps, local +Z, towards the drivers).
// Returns { group, set(i, aspect) } with aspect 'red' | 'redamber' | 'amber' | 'green' | 'dark'.
export function makeTrafficLights(heads) {
  const n = Math.max(1, heads.length);
  const group = new THREE.Group();
  const pole = new THREE.InstancedMesh(new THREE.CylinderGeometry(0.06, 0.07, 3.3, 6).translate(0, 1.65, 0), lambert(0x6f7377), n);
  const box = new THREE.InstancedMesh(new THREE.BoxGeometry(0.34, 0.95, 0.24).translate(0, 2.85, -0.02), lambert(0x161616), n);
  const plate = new THREE.InstancedMesh(new THREE.BoxGeometry(0.56, 1.18, 0.02).translate(0, 2.85, -0.15), lambert(0x101010), n);
  const lamp = new THREE.InstancedMesh(new THREE.CircleGeometry(0.11, 12), new THREE.MeshBasicMaterial({ color: 0xffffff }), n * 3);
  const m = new THREE.Matrix4(), q = new THREE.Quaternion(), s = new THREE.Vector3(1, 1, 1), p = new THREE.Vector3(), up = new THREE.Vector3(0, 1, 0);
  // (a head whose height is not known yet, h null, stands hidden until place(i, h): the city's heads, placed as their
  // tiles come, src/traffic.js _cityLights)
  const place = (i, hh) => {
    const h = heads[i];
    q.setFromAxisAngle(up, h.face);
    p.set(h.x, hh ?? 0, h.z);
    s.setScalar(hh === null || hh === undefined ? 0 : 1);
    m.compose(p, q, s);
    pole.setMatrixAt(i, m); box.setMatrixAt(i, m); plate.setMatrixAt(i, m);
    for (let k = 0; k < 3; k++) {
      const off = new THREE.Vector3(0, 3.15 - k * 0.3, 0.105).applyQuaternion(q);
      m.compose(p.clone().add(off), q, s);
      lamp.setMatrixAt(i * 3 + k, m);
    }
    for (const x of [pole, box, plate, lamp]) x.instanceMatrix.needsUpdate = true;
  };
  heads.forEach((h, i) => place(i, h.h));
  s.setScalar(1);
  group.add(pole, box, plate, lamp);
  const LIT = [new THREE.Color(0xff2a1a), new THREE.Color(0xffb000), new THREE.Color(0x2bff6a)];
  const OFF = [new THREE.Color(0x2a0806), new THREE.Color(0x2a1f04), new THREE.Color(0x05220e)];
  const ON = { red: [1, 0, 0], redamber: [1, 1, 0], amber: [0, 1, 0], green: [0, 0, 1], dark: [0, 0, 0] };
  const state = new Array(n).fill(null);
  const set = (i, aspect) => {
    if (state[i] === aspect) return;
    state[i] = aspect;
    ON[aspect].forEach((on, k) => lamp.setColorAt(i * 3 + k, on ? LIT[k] : OFF[k]));
    lamp.instanceColor.needsUpdate = true;
  };
  heads.forEach((_, i) => set(i, 'red'));
  return { group, set, place, count: heads.length };
}

// Pedestrian signal heads, instanced like the car heads: a pole, a narrow black housing and two square
// lamps (red standing figure above, green walking figure below; plain squares here). heads: [{ x, z, h,
// face }] as for makeTrafficLights (face turns local +Z towards the people waiting across the street).
// Returns { group, set(i, 'red' | 'green' | 'dark'), count }.
export function makePedLights(heads) {
  const n = Math.max(1, heads.length);
  const group = new THREE.Group();
  const pole = new THREE.InstancedMesh(new THREE.CylinderGeometry(0.05, 0.06, 2.6, 6).translate(0, 1.3, 0), lambert(0x6f7377), n);
  const box = new THREE.InstancedMesh(new THREE.BoxGeometry(0.28, 0.62, 0.2).translate(0, 2.3, 0.02), lambert(0x161616), n);
  const lamp = new THREE.InstancedMesh(new THREE.PlaneGeometry(0.2, 0.2), new THREE.MeshBasicMaterial({ color: 0xffffff }), n * 2);
  const m = new THREE.Matrix4(), q = new THREE.Quaternion(), s = new THREE.Vector3(1, 1, 1), p = new THREE.Vector3(), up = new THREE.Vector3(0, 1, 0);
  // (a head whose height is not known yet, h null, stands hidden until place(i, h): the city's walkers' heads, placed as
  // their tiles come, src/traffic.js _cityWalkLights, #1192)
  const place = (i, hh) => {
    const h = heads[i];
    q.setFromAxisAngle(up, h.face);
    p.set(h.x, hh ?? 0, h.z);
    s.setScalar(hh === null || hh === undefined ? 0 : 1);
    m.compose(p, q, s);
    pole.setMatrixAt(i, m); box.setMatrixAt(i, m);
    for (let k = 0; k < 2; k++) {
      const off = new THREE.Vector3(0, 2.45 - k * 0.29, 0.125).applyQuaternion(q);
      m.compose(p.clone().add(off), q, s);
      lamp.setMatrixAt(i * 2 + k, m);
    }
    for (const x of [pole, box, lamp]) x.instanceMatrix.needsUpdate = true;
  };
  heads.forEach((h, i) => place(i, h.h));
  s.setScalar(1);
  group.add(pole, box, lamp);
  const LIT = [new THREE.Color(0xff2a1a), new THREE.Color(0x2bff6a)];
  const OFF = [new THREE.Color(0x2a0806), new THREE.Color(0x05220e)];
  const ON = { red: [1, 0], green: [0, 1], dark: [0, 0] };
  const state = new Array(n).fill(null);
  const set = (i, aspect) => {
    if (state[i] === aspect) return;
    state[i] = aspect;
    ON[aspect].forEach((on, k) => lamp.setColorAt(i * 2 + k, on ? LIT[k] : OFF[k]));
    lamp.instanceColor.needsUpdate = true;
  };
  heads.forEach((_, i) => set(i, 'red'));
  return { group, set, place, count: heads.length };
}

// Instanced people (one simple figure per instance, per-instance shirt colour).
export function makeCrowd(max) {
  const legs = new THREE.BoxGeometry(0.36, 0.85, 0.24).translate(0, 0.43, 0);
  const torso = new THREE.BoxGeometry(0.46, 0.66, 0.28).translate(0, 1.18, 0);
  const head = new THREE.BoxGeometry(0.22, 0.24, 0.22).translate(0, 1.64, 0);
  const geo = mergeBoxes([legs, torso, head], [0.25, 1, 0.85]);
  const mesh = new THREE.InstancedMesh(geo, lambert(0xffffff, { vertexColors: true }), max);
  const c = new THREE.Color();
  for (let i = 0; i < max; i++) {
    c.setHex(SHIRTS[(i * 7) % SHIRTS.length]);
    mesh.setColorAt(i, c);
  }
  mesh.count = 0;
  mesh.frustumCulled = false; // instances move around the whole map
  return mesh;
}

// merge simple geometries; `shade` darkens each part's vertex colour (legs dark, head pale)
function mergeBoxes(geos, shade) {
  const pos = [], nor = [], col = [], idx = [];
  let off = 0;
  geos.forEach((g, k) => {
    const p = g.attributes.position, n = g.attributes.normal;
    for (let i = 0; i < p.count; i++) {
      pos.push(p.getX(i), p.getY(i), p.getZ(i));
      nor.push(n.getX(i), n.getY(i), n.getZ(i));
      const v = shade[k];
      if (k === 2) col.push(1.0, 0.82, 0.68); else col.push(v, v, v);
    }
    for (let i = 0; i < g.index.count; i++) idx.push(g.index.getX(i) + off);
    off += p.count;
  });
  const geo = new THREE.BufferGeometry();
  geo.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3));
  geo.setAttribute('normal', new THREE.Float32BufferAttribute(nor, 3));
  geo.setAttribute('color', new THREE.Float32BufferAttribute(col, 3));
  geo.setIndex(idx);
  return geo;
}

// Prague tram signal (SSZ TRAM): black housing with four round white lamps (three in the
// top row, one below the middle) mounted on a white backplate with a black edge. Aspects:
//   stop           = the two outer top lamps
//   go straight    = top middle + bottom
//   go left/right  = top left/right + bottom
// Below it hangs the call signal (výzvové návěstidlo): three LED strips \ | / (src/ledPanels.js) —
// the strip for the direction about to get GO lights once the tram's request is registered and
// blinks just before GO. A distant signal (předvěst) has a yellow "P" plate instead.
const ASPECT = {
  stop: ['L', 'R'],
  straight: ['M', 'B'],
  left: ['L', 'B'],
  right: ['R', 'B'],
};
let pPlateTex = null, backplateTex = null;
const callTex = {};
function callTexture(dir) {
  if (callTex[dir]) return callTex[dir];
  callTex[dir] = keptTexture(160, 160, (c, w, h) => drawCallSignal(c, dir === 'none' ? [] : [dir], w, h));
  return callTex[dir];
}

// `whole`: its pole one piece with the rest of it (a head that never hangs)
const LENS = { L: [-0.17, 0.1], M: [0, 0.1], R: [0.17, 0.1], B: [0, -0.12] }, LENS_ON = new THREE.Color(0xfffdf0), LENS_OFF = new THREE.Color(0x2f3532);
export function makeTramSignal({ distant = false, whole = false } = {}) {
  const g = new THREE.Group();
  const top = distant ? 3.9 : 3.8;
  const pole = new THREE.Mesh(new THREE.CylinderGeometry(0.07, 0.08, top + 0.45, 8), lambert(0xa9adb0));
  pole.position.y = (top + 0.45) / 2;
  g.add(pole);
  g.userData.pole = pole;
  g.userData.boardTop = top + 0.43;
  if (!backplateTex) backplateTex = keptTexture(128, 128, (c, w, h) => {
    c.fillStyle = '#ffffff'; c.beginPath(); c.roundRect(0, 0, w, h, 10); c.fill();
    c.strokeStyle = '#111'; c.lineWidth = 5; c.beginPath(); c.roundRect(9, 9, w - 18, h - 18, 6); c.stroke();
  });
  const plate = new THREE.Mesh(new THREE.PlaneGeometry(0.86, 0.86), new THREE.MeshLambertMaterial({ map: backplateTex }));
  plate.position.set(0, top, 0.075);
  const plateBack = new THREE.Mesh(new THREE.PlaneGeometry(0.86, 0.86), lambert(0x8f9396));
  plateBack.position.set(0, top, 0.07);
  plateBack.rotation.y = Math.PI;
  const housing = new THREE.Mesh(new THREE.BoxGeometry(0.56, 0.56, 0.2), lambert(0x0e0e0e));
  housing.position.set(0, top, 0.12);
  g.add(plate, plateBack, housing);
  // (the four lenses one mesh, each lit by its corners' colour: userData.lit names the lit ones)
  const lensGeo = mergeGeometries(Object.values(LENS).map(([x, y]) => new THREE.CircleGeometry(0.07, 20).translate(x, top + y, 0.225)));
  const lensColour = new THREE.BufferAttribute(new Float32Array(lensGeo.attributes.position.count * 3), 3), lensN = lensColour.count / 4;
  lensGeo.setAttribute('color', lensColour);
  g.add(new THREE.Mesh(lensGeo, new THREE.MeshBasicMaterial({ vertexColors: true })));
  g.userData.lit = null;
  const light = (lit) => {
    if (lit === g.userData.lit) return;
    g.userData.lit = lit;
    Object.keys(LENS).forEach((k, i) => { for (let v = i * lensN; v < (i + 1) * lensN; v++) (lit.includes(k) ? LENS_ON : LENS_OFF).toArray(lensColour.array, v * 3); });
    lensColour.needsUpdate = true;
  };
  light('');
  let callFace = null;
  if (distant) {
    if (!pPlateTex) pPlateTex = keptTexture(96, 128, (c, w, h) => {
      c.fillStyle = '#fff'; c.fillRect(0, 0, w, h);
      c.fillStyle = '#ffe600'; c.fillRect(8, 8, w - 16, h - 16);
      c.strokeStyle = '#111'; c.lineWidth = 4; c.strokeRect(12, 12, w - 24, h - 24);
      c.fillStyle = '#111'; c.font = 'bold 96px Arial, sans-serif'; c.textAlign = 'center'; c.textBaseline = 'middle';
      c.fillText('P', w / 2, h / 2 + 6);
    });
    const pp = new THREE.Mesh(new THREE.PlaneGeometry(0.3, 0.4), new THREE.MeshLambertMaterial({ map: pPlateTex }));
    pp.position.set(0, top - 0.68, 0.1);
    g.add(pp);
  } else {
    const callBox = new THREE.Mesh(new THREE.BoxGeometry(0.42, 0.42, 0.18), lambert(0x0e0e0e));
    callBox.position.set(0, top - 0.72, 0.1);
    callFace = new THREE.Mesh(new THREE.PlaneGeometry(0.38, 0.38), new THREE.MeshBasicMaterial({ map: callTexture('none') }));
    callFace.position.set(0, top - 0.72, 0.195);
    g.add(callBox, callFace);
  }
  // state: 'stop' | 'go' | 'warn' (end of GO: the GO aspect blinks)
  // call: 'off' | 'on' (request registered) | 'blink-off' (blinking phase dark)
  g.userData.set = (state, { goDir = 'straight', blink = false, call: callState = 'off' } = {}) => {
    const aspect = state === 'stop' ? ASPECT.stop : state === 'go' || state === 'warn' ? ASPECT[goDir] : [];
    light(blink ? '' : Object.keys(LENS).filter((k) => aspect.includes(k)).join(''));
    if (callFace) {
      const tex = callTexture(callState === 'on' ? goDir : 'none');
      if (callFace.material.map !== tex) { callFace.material.map = tex; callFace.material.needsUpdate = true; }
    }
  };
  onePiece(g, `signal ${distant} ${whole}`, whole ? [] : [pole]);
  if (whole) delete g.userData.pole;
  return g;
}

// Switch position indicator (přestavníkové návěstidlo), newest DPP type: a black box hung from
// the span wire above the track, a matrix of red LEDs (src/ledPanels.js): a dart pointing left
// or right, a bar for straight. The symbol blinks while the switch is locked.
const arrowTextures = {};
function arrowTexture(dir) {
  if (arrowTextures[dir]) return arrowTextures[dir];
  arrowTextures[dir] = keptTexture(200, 160, (g, w, h) => drawSwitchSignal(g, dir, w, h));
  return arrowTextures[dir];
}

// A switch's number plate under its lamp (#1252; the maintainer's photo of switch 663's): black characters on white,
// each in a cell of its own, PLATE_CELL m wide (larger than the real one, ~0.08 m, to be read from the cab)
const PLATE_CELL = 0.11, PLATE_H = 0.22;
const plateTex = new Map();
function numberPlateTexture(text) {
  if (!plateTex.has(text)) plateTex.set(text, keptTexture(64 * text.length, 128, (c, w, h) => {
    c.fillStyle = '#f2f2ee'; c.fillRect(0, 0, w, h);
    c.strokeStyle = '#8a8a8a'; c.lineWidth = 3;
    for (let i = 0; i < text.length; i++) c.strokeRect(i * 64 + 1.5, 1.5, 61, h - 3);
    c.fillStyle = '#141414'; c.font = 'bold 92px Arial Narrow, Arial, sans-serif'; c.textAlign = 'center'; c.textBaseline = 'middle';
    for (let i = 0; i < text.length; i++) c.fillText(text[i], i * 64 + 32, h / 2 + 6, 58);
  }));
  return plateTex.get(text);
}

export function makeSwitchIndicator({ y = 6.15, hang = true, number = null } = {}) {
  // hangs from the span wire: origin at track level, box at ~6.2 m; on a support (`hang` false) its box at `y` alone;
  // `number`: the switch's, on a plate under the box
  const g = new THREE.Group();
  const box = new THREE.Mesh(new THREE.BoxGeometry(0.62, 0.48, 0.3), lambert(0x111111));
  box.position.y = y;
  const mat = new THREE.MeshBasicMaterial({ map: arrowTexture('straight') });
  const face = new THREE.Mesh(new THREE.PlaneGeometry(0.56, 0.44), mat);
  face.position.set(0, y, 0.155);
  g.add(box, face);
  if (hang) {
    const hanger = new THREE.Mesh(new THREE.BoxGeometry(0.04, 0.5, 0.04), lambert(0x333333));
    hanger.position.set(0, y + 0.45, 0);
    g.add(hanger);
  }
  if (number) {
    const text = String(number).slice(0, 8);
    const plate = new THREE.Mesh(new THREE.PlaneGeometry(PLATE_CELL * text.length, PLATE_H), new THREE.MeshLambertMaterial({ map: numberPlateTexture(text) }));
    plate.position.set(0, y - 0.24 - 0.04 - PLATE_H / 2, 0.1);
    const stem = new THREE.Mesh(new THREE.BoxGeometry(0.04, 0.06, 0.04), lambert(0x8a8a8a));
    stem.position.set(0, y - 0.24 - 0.02, 0.1);
    g.add(plate, stem);
    g.userData.plate = text;
  }
  onePiece(g);
  g.userData.set = (dir, blinkOff = false) => {
    const tex = arrowTexture(blinkOff ? 'off' : dir);
    if (mat.map !== tex) { mat.map = tex; mat.needsUpdate = true; }
  };
  return g;
}

// Little yellow plate marking the overhead switch contact.
export function makeContactMarker() {
  const m = new THREE.Mesh(new THREE.BoxGeometry(0.5, 0.25, 0.05), new THREE.MeshBasicMaterial({ color: 0xf2c300 }));
  m.position.y = 5.95;
  return m;
}

// ----------------------------------------------------------------------------- signs
// A board on a pole, facing +Z. `face` is a texture; size in metres.
function signOnPole(tex, w, h, y, poleH = y + h / 2) {
  const g = new THREE.Group();
  const pole = new THREE.Mesh(new THREE.CylinderGeometry(0.04, 0.04, poleH, 6), lambert(0x6a6a6a));
  pole.position.y = poleH / 2;
  const board = new THREE.Mesh(new THREE.PlaneGeometry(w, h), new THREE.MeshLambertMaterial({ map: tex }));
  board.position.set(0, y, 0.05);
  const back = new THREE.Mesh(new THREE.PlaneGeometry(w, h), lambert(0x8a8a8a));
  back.position.set(0, y, 0.045);
  back.rotation.y = Math.PI;
  g.add(pole, board, back);
  g.userData.pole = pole;
  g.userData.boardTop = y + h / 2;
  return g;
}

const signTex = new Map();
const cached = (key, make) => { if (!signTex.has(key)) { const tex = make(); tex.userData.shared = true; signTex.set(key, tex); } return signTex.get(key); };

// The old board, black number on white with a black border: now only a diagnostic, where a limit comes from a curve
// alone and no real sign stands (kept for diagnosis until a more stable release, maintainer, 2026-11-08), shown with the debug overlay (F8) only (#389).
export function makeSpeedSign(v) {
  const tex = cached(`v${v}`, () => canvasTexture(128, 160, (g, w, h) => {
    g.fillStyle = '#111'; g.fillRect(0, 0, w, h);
    g.fillStyle = '#fff'; g.fillRect(10, 10, w - 20, h - 20);
    g.fillStyle = '#111';
    g.font = 'bold 84px "Arial Narrow", Arial, sans-serif';
    g.textAlign = 'center'; g.textBaseline = 'middle';
    g.fillText(String(v), w / 2, h / 2 + 4);
  }));
  return signOnPole(tex, 0.36, 0.45, 3.0);
}

// Working trolley contact sign: white square, black triangle with an orange square inside.
export function makeContactSign() {
  const tex = cached('contact', () => canvasTexture(128, 128, (g, w, h) => {
    g.fillStyle = '#fff'; g.fillRect(0, 0, w, h);
    g.strokeStyle = '#222'; g.lineWidth = 3; g.strokeRect(2, 2, w - 4, h - 4);
    g.fillStyle = '#111';
    g.beginPath(); g.moveTo(w / 2, 14); g.lineTo(w - 14, h - 18); g.lineTo(14, h - 18); g.closePath(); g.fill();
    g.fillStyle = '#ff7a00'; g.fillRect(w / 2 - 17, h - 62, 34, 34);
  }));
  return signOnPole(tex, 0.36, 0.36, 4.4);
}

// Radio (IRC) operated switch: white square with a black border and a radio pictogram.
export function makeRadioSwitchSign() {
  const tex = cached('radio', () => canvasTexture(128, 128, (g, w, h) => {
    g.fillStyle = '#111'; g.fillRect(0, 0, w, h);
    g.fillStyle = '#fff'; g.fillRect(10, 10, w - 20, h - 20);
    g.strokeStyle = '#111'; g.lineWidth = 6; g.lineCap = 'round';
    g.beginPath(); g.moveTo(w / 2, 98); g.lineTo(w / 2, 52); g.stroke();
    g.fillStyle = '#111'; g.beginPath(); g.arc(w / 2, 48, 7, 0, Math.PI * 2); g.fill();
    for (const r of [18, 30]) {
      g.beginPath(); g.arc(w / 2, 48, r, -Math.PI * 0.8, -Math.PI * 0.2); g.stroke();
    }
  }));
  return signOnPole(tex, 0.4, 0.4, 3.2);
}

// A D 1/2 speed or gradient sign (src/speedSigns.js: restriction, end, warning, Rychlostník, "r", zone, the gradient
// boards) on a pole, SIGN_SCALE times its real size, its bottom edge 2.6 m up (#364). Textures are kept per face, so
// they are drawn once: after loadFigureFont has settled (src/main.js), or a face keeps the font it was first drawn in.
export function makeSpeedBoard(sign) {
  const { s, ...face } = sign;
  const size = shownSize(face), H = 256, W = Math.round(H * size.w / size.h);
  const tex = cached('board' + JSON.stringify(face), () => canvasTexture(W, H, (g, w, h) => drawSign(g, face, w, h)));
  const g = signOnPole(tex, size.w, size.h, 2.6 + size.h / 2);
  // the warning triangle's corners are clear
  if (face.kind === 'warning') g.children[1].material.alphaTest = 0.5;
  g.userData.sign = face;
  return g;
}

// ------------------------------------------------------------------ the speed switch's elements (D 1/2 § 46, #365)
// Along the track at R01's distances (docs/decisions/2026-11-07-speed-switch-signals.md): the number plate (the radio
// receiver's place), the call signal, the entry sleeper signal, and at the frog the switch signal over its number box.

// "R 07": white on black, landscape as D 1/2 p. 45 draws it, 400 x 300 mm estimated, SIGN_SCALE times as the speed signs
export function makeSwitchNumberPlate(number) {
  const text = String(number).replace(/^R(\d)/, 'R $1');
  const w = 0.4 * SIGN_SCALE, h = 0.3 * SIGN_SCALE;
  const tex = cached('rplate' + text, () => canvasTexture(256, 192, (g, W, H) => drawNumberPlate(g, text, W, H)));
  return signOnPole(tex, w, h, 2.6 + h / 2);
}

// the call signal on its own pole: the junctions' box, dark until a request is registered; userData.set(lit) lights the
// strip of the way registered ('left' | 'straight' | 'right'; 'none' dark: src/speedSwitch.js)
export function makeCallSignal() {
  const g = new THREE.Group(), top = 3.6;
  const pole = new THREE.Mesh(new THREE.CylinderGeometry(0.06, 0.07, top + 0.25, 8), lambert(0xa9adb0));
  pole.position.y = (top + 0.25) / 2;
  const box = new THREE.Mesh(new THREE.BoxGeometry(0.42, 0.42, 0.18), lambert(0x0e0e0e));
  box.position.set(0, top, 0.1);
  const face = new THREE.Mesh(new THREE.PlaneGeometry(0.38, 0.38), new THREE.MeshBasicMaterial({ map: callTexture('none') }));
  face.position.set(0, top, 0.195);
  g.add(pole, box, face);
  g.userData.pole = pole;
  g.userData.boardTop = top + 0.21;
  g.userData.set = (lit) => {
    const tex = callTexture(lit || 'none');
    if (face.material.map !== tex) { face.material.map = tex; face.material.needsUpdate = true; }
  };
  return g;
}

// the entry sleeper signal: a round black disc low beside the rail, a white vertical bar (may enter) or horizontal one
const entryTex = {};
export function makeEntrySignal(state = 'go') {
  entryTex[state] ||= keptTexture(128, 128, (g, w, h) => drawLedPanel(g, { kind: 'entry', state }, w, h));
  const g = new THREE.Group();
  const post = new THREE.Mesh(new THREE.CylinderGeometry(0.04, 0.04, 0.35, 6), lambert(0x333333));
  post.position.y = 0.175;
  const disc = new THREE.Mesh(new THREE.CircleGeometry(0.15, 24), new THREE.MeshBasicMaterial({ map: entryTex[state], alphaTest: 0.5 }));
  disc.position.set(0, 0.5, 0.03);
  const back = new THREE.Mesh(new THREE.CylinderGeometry(0.16, 0.16, 0.05, 24), lambert(0x161616));
  back.rotation.x = Math.PI / 2; back.position.set(0, 0.5, 0);
  g.add(post, back, disc);
  return g;
}

// The switch signal: two boxes with cut corners on a pole bracket about 5 m up, the white LED dart above (the set way;
// blinking while locked; 'off' dark) and the number box below, lit with the speed where the switch was registered
// (src/speedSwitch.js; without, it is passed as a lockable one, 15 km/h, D 1/2 § 30.4). As makeSwitchIndicator:
// userData.set(dir, blinkOff, number), number null for a dark box.
const dartTex = {};
function dartTexture(dir) {
  return (dartTex[dir] ||= keptTexture(216, 150, (g, w, h) => drawLedPanel(g, dir === 'off' ? { kind: 'chevron', dark: true } : { kind: 'chevron', dir }, w, h)));
}
let numberDarkTex = null;
const numberTex = {};
function speedNumberTexture(v) {
  return (numberTex[v] ||= keptTexture(216, 150, (c, w, h) => drawLedPanel(c, { kind: 'number', v }, w, h)));
}
export function makeSpeedSwitchSignal() {
  const g = new THREE.Group(), y = 5.0;
  const pole = new THREE.Mesh(new THREE.CylinderGeometry(0.06, 0.07, y + 0.5, 8), lambert(0xa9adb0));
  pole.position.y = (y + 0.5) / 2;
  const mat = new THREE.MeshBasicMaterial({ map: dartTexture('straight'), alphaTest: 0.5 });
  numberDarkTex ||= keptTexture(216, 150, (c, w, h) => drawLedPanel(c, { kind: 'number', dark: true }, w, h));
  const num = new THREE.MeshBasicMaterial({ map: numberDarkTex, alphaTest: 0.5 });
  for (const [dy, m] of [[0.25, mat], [-0.25, num]]) {
    const box = new THREE.Mesh(new THREE.BoxGeometry(0.58, 0.4, 0.16), lambert(0x111111));
    box.position.set(0, y + dy, 0.12);
    const face = new THREE.Mesh(new THREE.PlaneGeometry(0.6, 0.42), m);
    face.position.set(0, y + dy, 0.205);
    g.add(box, face);
  }
  g.add(pole);
  g.userData.pole = pole;
  g.userData.boardTop = y + 0.46;
  g.userData.set = (dir, blinkOff = false, number = null) => {
    const tex = dartTexture(blinkOff ? 'off' : dir), nt = number === null ? numberDarkTex : speedNumberTexture(number);
    if (mat.map !== tex) { mat.map = tex; mat.needsUpdate = true; }
    if (num.map !== nt) { num.map = nt; num.needsUpdate = true; }
  };
  return g;
}

// The stop's name on the sign's name plate (#674, the user: "too small text for long names like Krematorium Motol, I
// propose using two rows"; in capitals): `text` in capitals, `hand` the request hand after it (on its last row), `first`
// the room of the row beside the platform's letter and `second` of the row under it (px of the plate's canvas, c its 2d
// context). The largest of: one row at ONE down to NAME_MIN px; two rows split at a word at TWO down to NAME_MIN; else
// the better of those at NAME_MIN narrowed (the glyphs' height kept) to NARROW at most; else smaller at NARROW.
// Returns { size, rows, scale }. On the five lines (183 names) every one takes NAME_MIN or more (tools/test_stop_signs.py).
export const NAME_MIN = 26, NAME_ONE = 34, NAME_TWO = 30, NARROW = 0.7;
const NAME_FONT = (size) => `600 ${size}px Arial, sans-serif`;
export function stopNameLayout(c, text, hand, first, second) {
  const width = (t, size) => { c.font = NAME_FONT(size); return c.measureText(t).width; };
  const words = text.split(' ').filter(Boolean), tail = hand ? ` ${hand}` : '';
  const one = [text + tail];
  const splits = [];
  for (let k = 1; k < words.length; k++) splits.push([words.slice(0, k).join(' '), words.slice(k).join(' ') + tail]);
  // (how far a layout's rows must be narrowed to fit at size: 1 where they fit)
  const need = (rows, size) => Math.min(1, ...rows.map((r, i) => (i ? second : first) / width(r, size)));
  for (let size = NAME_ONE; size >= NAME_MIN; size -= 2) if (need(one, size) >= 1) return { size, rows: one, scale: 1 };
  for (let size = NAME_TWO; size >= NAME_MIN; size -= 2) {
    // (of the splits that fit, the one whose fuller row has the most room left)
    let best = null, bestFill = Infinity;
    for (const rows of splits) {
      const fill = Math.max(width(rows[0], size) / first, width(rows[1], size) / second);
      if (fill <= 1 && fill < bestFill) { best = rows; bestFill = fill; }
    }
    if (best) return { size, rows: best, scale: 1 };
  }
  let rows = one, scale = need(one, NAME_MIN);
  for (const s of splits) { const k = need(s, NAME_MIN); if (k > scale) { rows = s; scale = k; } }
  if (scale >= NARROW) return { size: NAME_MIN, rows, scale };
  let size = NAME_MIN;
  while (size > 10 && need(rows, size) < NARROW) size -= 1;
  return { size, rows, scale: Math.max(NARROW, need(rows, size)) };
}

// Prague tram stop post (zastávkový označník): a red frame column. From the top: the tram
// stop sign (blue square with a white field and a black tram), the white name plate with the
// platform's letter and the lines serving the stop, a red panel, the timetable case and the red base
// box with the electrical warning sticker. Faces +Z; origin at platform level.
// code: the platform's letter in the circle (GTFS platform_code: A, B, ...; the maintainer on #940), none without one.
let stopTopTex = null, timetableTex = null, baseTex = null;
const stopFaces = new Map(); // a common face's name -> [geometry, material]
export function makeStopSign(name, request = false, lines = ['22'], code = null) {
  const g = new THREE.Group();
  const red = lambert(0xd5161e);
  const W = 0.56;
  // the two side rails of the frame and cross pieces
  for (const x of [-W / 2, W / 2]) {
    const rail = new THREE.Mesh(new THREE.BoxGeometry(0.035, 3.45, 0.06), red);
    rail.position.set(x, 1.72, 0);
    g.add(rail);
  }
  const panel = (y, h, mat, depth = 0.08) => {
    const m = new THREE.Mesh(new THREE.BoxGeometry(W, h, depth), mat);
    m.position.set(0, y, 0);
    g.add(m);
    return m;
  };
  // (`common`: a face every sign has alike, its geometry and material one for all: src/platforms.js draws a tile's at once)
  const face = (y, h, tex, w = W - 0.04, common = null) => {
    let part = common && stopFaces.get(common);
    if (!part) {
      part = [new THREE.PlaneGeometry(w, h), new THREE.MeshLambertMaterial({ map: tex })];
      if (common) { for (const x of part) x.userData.shared = true; stopFaces.set(common, part); }
    }
    const m = new THREE.Mesh(...part);
    if (common) m.userData.common = common;
    m.position.set(0, y, 0.065); // in front of the deepest (12 cm) panel boxes
    g.add(m);
  };
  // tram stop sign
  if (!stopTopTex) stopTopTex = keptTexture(160, 160, (c, w, h) => {
    c.fillStyle = '#d5161e'; c.fillRect(0, 0, w, h);
    c.fillStyle = '#ffffff'; c.fillRect(10, 10, w - 20, h - 20);
    c.fillStyle = '#1f5fb4'; c.fillRect(16, 16, w - 32, h - 32);
    c.fillStyle = '#ffffff'; c.fillRect(28, 28, w - 56, h - 56);
    // black tram (side view) with pantograph
    c.fillStyle = '#111';
    c.fillRect(42, 76, 76, 20);
    c.beginPath(); c.moveTo(42, 76); c.lineTo(36, 86); c.lineTo(42, 96); c.fill();
    c.beginPath(); c.moveTo(118, 76); c.lineTo(124, 86); c.lineTo(118, 96); c.fill();
    c.fillStyle = '#fff';
    for (let x = 48; x < 114; x += 11) c.fillRect(x, 79, 7, 7);
    c.strokeStyle = '#111'; c.lineWidth = 2.5;
    c.beginPath(); c.moveTo(74, 76); c.lineTo(80, 68); c.lineTo(86, 76); c.moveTo(80, 68); c.lineTo(80, 63); c.moveTo(72, 63); c.lineTo(88, 63); c.stroke();
    c.fillStyle = '#111';
    for (const x of [52, 64, 96, 108]) { c.beginPath(); c.arc(x, 97, 3.2, 0, Math.PI * 2); c.fill(); }
  });
  panel(3.17, 0.58, red, 0.12);
  face(3.17, 0.54, stopTopTex, undefined, 'top');
  // name plate with the platform's letter and the lines: the name in capitals, on one row or two (stopNameLayout), the
  // letter beside its first row
  const nameTex = canvasTexture(256, 220, (c, w, h) => {
    c.fillStyle = '#d5161e'; c.fillRect(0, 0, w, h);
    c.fillStyle = '#f7f7f4'; c.fillRect(8, 8, w - 16, h - 16);
    c.fillStyle = '#222';
    c.textBaseline = 'middle';
    const x0 = 14, letter = code ? String(code) : '';
    const L = stopNameLayout(c, name.toLocaleUpperCase('cs'), request ? '✋' : '', (letter ? w - 51 : w - 14) - x0, w - 14 - x0);
    const ys = L.rows.length === 1 ? [42] : [31, 31 + L.size + 3]; // (the second row's foot above the rule at 84)
    c.font = NAME_FONT(L.size);
    L.rows.forEach((r, i) => {
      c.save(); c.translate(x0, ys[i]); c.scale(L.scale, 1); c.fillText(r, 0, 0); c.restore();
    });
    if (letter) {
      c.strokeStyle = '#222'; c.lineWidth = 3;
      c.beginPath(); c.arc(w - 30, ys[0], 15, 0, Math.PI * 2); c.stroke();
      c.font = 'bold 20px Arial, sans-serif'; c.textAlign = 'center';
      c.fillText(letter, w - 30, ys[0] + 1);
    }
    c.fillStyle = '#ccc'; c.fillRect(16, 84, w - 32, 2);
    c.fillStyle = '#222'; c.font = '40px Arial, sans-serif'; c.textAlign = 'left';
    const row = (arr, y) => arr.forEach((l, i) => c.fillText(l, 22 + i * 72, y));
    row(lines.slice(0, 3), 112);
    row(lines.slice(3, 6), 168);
  });
  panel(2.6, 0.5, red);
  face(2.6, 0.46, nameTex);
  // empty red panel and the timetable case
  panel(2.12, 0.38, red);
  const redGlass = new THREE.Mesh(new THREE.PlaneGeometry(W - 0.08, 0.32), lambert(0xc41018));
  redGlass.position.set(0, 2.12, 0.045);
  g.add(redGlass);
  if (!timetableTex) timetableTex = keptTexture(128, 160, (c, w, h) => {
    c.fillStyle = '#b8b8b2'; c.fillRect(0, 0, w, h);
    for (const [x, y, ww, hh, col] of [[6, 6, 56, 46, '#fafafa'], [66, 6, 56, 46, '#fafafa'], [6, 56, 56, 46, '#fafafa'], [66, 56, 56, 46, '#fafafa'], [6, 106, 56, 48, '#f3d24a'], [66, 106, 56, 48, '#fafafa']]) {
      c.fillStyle = col; c.fillRect(x, y, ww, hh);
      c.fillStyle = '#9a9a9a';
      for (let ly = y + 6; ly < y + hh - 3; ly += 5) c.fillRect(x + 4, ly, ww - 8, 1);
    }
  });
  panel(1.55, 0.7, red);
  face(1.55, 0.66, timetableTex, undefined, 'timetable');
  // base box with the "danger: electrical equipment" sticker
  if (!baseTex) baseTex = keptTexture(128, 128, (c, w, h) => {
    c.fillStyle = '#d5161e'; c.fillRect(0, 0, w, h);
    c.fillStyle = '#f5d000'; c.fillRect(44, 30, 40, 50);
    c.fillStyle = '#111';
    c.beginPath(); c.moveTo(64, 36); c.lineTo(80, 64); c.lineTo(48, 64); c.closePath(); c.fill();
    c.fillStyle = '#f5d000';
    c.beginPath(); c.moveTo(66, 44); c.lineTo(60, 55); c.lineTo(65, 55); c.lineTo(61, 62); c.lineTo(69, 51); c.lineTo(64, 51); c.closePath(); c.fill();
  });
  panel(0.42, 0.62, red, 0.12);
  face(0.42, 0.58, baseTex, undefined, 'base');
  // grey back of the panels
  const back = new THREE.Mesh(new THREE.PlaneGeometry(W, 3.2), lambert(0xb01218));
  back.position.set(0, 1.75, -0.05);
  back.rotation.y = Math.PI;
  g.add(back);
  onePiece(g, 'stop sign').userData.common = 'frame';
  return g;
}
