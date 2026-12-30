// SPDX-License-Identifier: AGPL-3.0-or-later
// IPR's street furniture on the feature layer's records (#889): benches (src/benches.js), waste baskets, bicycle stands,
// bollards and railing modules (assets/furniture/ipr-street.glb, packed by tools/pack_street_furniture.py; ASSETS.md for the credits).
// Each kind at its middle detail level, one instanced mesh per material for the whole line, drawn near the camera by
// src/nearbatch.js's rule for upright things (a thing goes when it would stand under 1.5 px tall, nothing past the
// fog). A model's length is on X, its front +Z (the bench's sitter, the bin's opening), Y = 0 the paving: turned by the
// record's heading (src/features.js yaw), stood on the drawn ground. A record of a kind or variant no model stands for
// (a bicycle rack on a wall, a post box, an advertising column) keeps its placeholder in the dev overlay.
import * as THREE from 'three';
import { makeIprBench } from './benches.js';
import { yaw } from './features.js';
import { patient } from './patient.js';
import { missing, came } from './missing.js';
import { gltfLoader } from './later.js';

const LEVEL = 'middle';
const STAND_GAP = 1.0; // m between a bicycle parking's stands, side by side (docs/research/osm2world/objects.md, idea 8)
// kind -> the pack's scene (or a bench variant), the thing's height for the near rule (m)
const KINDS = {
  bench: { bench: (o) => (o.variant === 'backless' ? 'backless' : 'backrest'), size: 0.8 },
  waste_basket: { scene: () => 'bin-large', size: 1.0 }, // (the sloped UK.2, #252; which bin stands where no source says)
  bicycle_parking: { scene: (o) => (!o.variant || o.variant === 'stands' ? 'cycle-stand' : null), size: 0.9 },
  bollard: { scene: () => 'bollard', size: 1.1 },
  // (the survey's railings along platforms and islands, as IPR's modules: the record's variant, tools/features.py)
  railing: { scene: (o) => o.variant || 'railing-glass', size: 1.1 },
};

// The pack's scenes by name (`<kind>--<level>`), loaded once; one that got lost is fetched anew when it is asked for again
// (kept as a failure, it left every tile of the city without its buildings too, #1590)
let pack = null;
export function loadFurniturePack(url = 'assets/furniture/ipr-street.glb') {
  pack ||= Promise.all([gltfLoader(), patient(url)]).then(async ([GLTFLoader, r]) => {
    if (!r.ok) throw new Error(`${url}: HTTP ${r.status}`);
    const gltf = await new GLTFLoader().parseAsync(r.bytes.buffer, url.slice(0, url.lastIndexOf('/') + 1)), out = new Map();
    for (const s of gltf.scenes) for (const root of s.children) out.set(root.name, root);
    came(url);
    return out;
  }).catch((e) => { pack = null; missing(url); throw e; });
  return pack;
}

// A model's meshes with their transforms within it baked into their geometry: [{ geometry, material }]; made once a
// model (`key`), so a tile's furniture shares them (src/tileObjects.js)
const PARTS = new Map();
function parts(root, key) {
  if (PARTS.has(key)) return PARTS.get(key);
  const out = [];
  root.updateMatrixWorld(true);
  root.traverse((o) => {
    if (!o.isMesh) return;
    const g = o.geometry.clone();
    g.applyMatrix4(o.matrixWorld);
    // (a railing's glass: sorted with the transparent, drawn in one pass, as the pack marks it, #889)
    if (o.userData.singlePass) o.material.forceSinglePass = true;
    out.push({ geometry: g, material: o.material });
  });
  PARTS.set(key, out);
  return out;
}

// Where a kind's records stand: [record, turn (rad about y), x, y, the build's ground there] each. A bicycle parking's
// stands, each loop at right angles to the way it faces, the row along it: where the build gives them, at its places and
// heights (a tile's `stands`, tools/tile_features.py stands, #720); else (capacity + 1) / 2 of them side by side along its
// front, on the record's height
export function placesOf(kind, list) {
  const places = [], stands = kind === 'bicycle_parking', off = new THREE.Vector3(), q = new THREE.Quaternion(), up = new THREE.Vector3(0, 1, 0);
  for (const o of list) {
    const turn = yaw(o.heading ?? 0) + (stands ? Math.PI / 2 : 0);
    if (o.stands) {
      for (let k = 0; k + 2 < o.stands.length; k += 3) places.push([o, turn, o.stands[k], o.stands[k + 1], o.stands[k + 2]]);
      continue;
    }
    const n = stands ? Math.max(1, Math.ceil((o.capacity ?? 2) / 2)) : 1;
    q.setFromAxisAngle(up, turn);
    for (let k = 0; k < n; k++) {
      off.set(0, 0, (k - (n - 1) / 2) * STAND_GAP).applyQuaternion(q);
      places.push([o, turn, o.x + off.x, o.y - off.z, o.gz]);
    }
  }
  return places;
}

// The furniture group: data.features' records, ground.surface(x, y) the drawn ground, near the line's NearBatches.
// log: { kind: { drawn, without } } (records drawn, and those of a variant no model stands for).
export async function buildFurniture(data, ground, near = null) {
  const group = new THREE.Group(), log = {};
  group.name = 'furniture';
  const feats = data.features;
  if (!feats) return group;
  const scenes = await loadFurniturePack();
  const m = new THREE.Matrix4(), q = new THREE.Quaternion(), s = new THREE.Vector3(1, 1, 1), p = new THREE.Vector3(), up = new THREE.Vector3(0, 1, 0);
  for (const [kind, def] of Object.entries(KINDS)) {
    const recs = feats.of(kind), byModel = new Map();
    log[kind] = { drawn: 0, without: 0 };
    for (const o of recs) {
      const model = def.bench ? `bench:${def.bench(o)}` : def.scene(o);
      if (!model) { log[kind].without++; continue; }
      if (!byModel.has(model)) byModel.set(model, []);
      byModel.get(model).push(o);
    }
    for (const [model, list] of byModel) {
      const root = model.startsWith('bench:') ? makeIprBench(model.slice(6), LEVEL) : scenes.get(`${model}--${LEVEL}`);
      if (!root) { log[kind].without += list.length; continue; }
      const places = placesOf(kind, list);
      const meshes = parts(root, model).map(({ geometry, material }) => new THREE.InstancedMesh(geometry, material, places.length));
      places.forEach(([o, turn, x, y, gz], i) => {
        q.setFromAxisAngle(up, turn);
        p.set(x, gz ?? ground.surface(x, y), -y); // (a tile's record: the build's ground under it, tools/tile_features.py)
        m.compose(p, q, s);
        for (const mesh of meshes) mesh.setMatrixAt(i, m);
      });
      for (const mesh of meshes) {
        mesh.computeBoundingSphere();
        mesh.name = `furniture:${kind}:${model}`;
        mesh.userData.records = list.length;
        if (near) near.add(mesh, `${kind}:${model}`, def.size, false);
        group.add(mesh);
      }
      log[kind].drawn += list.length;
    }
  }
  group.userData.log = log;
  return group;
}
