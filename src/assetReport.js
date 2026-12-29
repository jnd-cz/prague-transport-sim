// SPDX-License-Identifier: AGPL-3.0-or-later
// What a model file holds and what is odd about it (#726), for the asset viewer (asset-viewer.html, src/assetViewer.js): the
// file's own header, read before three.js sees it, then the loaded model counted and measured. Nothing is drawn here.
// A finding is { code, ...its numbers }; its words are in src/assetText.js.
import * as THREE from 'three';

export const SCALE = { least: 0.15, most: 30 }; // m, the largest side: a push button's box is 0.19, a portal 11.5
const STANDS = 0.05, BESIDE = 0.1;              // m a foot may be off the origin, in height and to the side
// m a post may reach into the paving, and the share of the model's height: the deepest of the game's own, a tubular railing's
// 0.20 m and 0.151, with a margin (the maintainer, 2026-12-29). Without the share a small box whose origin is in its
// middle would pass
const POST = { deep: 0.25, share: 0.2, told: 0.01 }; // (told: from what depth the page says how deep, as a note)
// compressions the game has no loader for (src/rigged.js and src/models.js give GLTFLoader none)
const DRACO = 'KHR_draco_mesh_compression', KTX2 = 'KHR_texture_basisu';
const PACKED = { [DRACO]: 'Draco', EXT_meshopt_compression: 'meshopt', KHR_meshopt_compression: 'meshopt', [KTX2]: 'KTX2' };
const TYPICAL = [1, 15]; // m, the largest side of most of ours
const UNITS = [[100, 'cm'], [1000, 'mm'], [39.37, 'in'], [3.281, 'ft']];

export class Unreadable extends Error {
  constructor(code, facts = {}) { super(code); this.finding = { code, ...facts }; }
}

// the JSON of a .glb or a .gltf
export function header(buffer) {
  const v = new DataView(buffer), utf = new TextDecoder();
  let text = null, json;
  if (buffer.byteLength >= 20 && v.getUint32(0, true) === 0x46546c67) { // ('glTF')
    if (v.getUint32(4, true) < 2) throw new Unreadable('old');
    const length = v.getUint32(12, true); // (the first chunk's, the JSON)
    if (v.getUint32(8, true) > buffer.byteLength || 20 + length > buffer.byteLength) throw new Unreadable('cut');
    text = utf.decode(new Uint8Array(buffer, 20, length));
  }
  try { json = JSON.parse(text ?? utf.decode(buffer)); } catch { throw new Unreadable('notGltf'); }
  if (!json?.asset?.version) throw new Unreadable('notGltf');
  if (!(parseFloat(json.asset.version) >= 2)) throw new Unreadable('old');
  return json;
}

// a file's name at the end of an address in a .gltf
export function baseName(uri) {
  const name = uri.split(/[?#]/)[0].split(/[\\/]/).pop();
  try { return decodeURIComponent(name); } catch { return name; }
}
// the addresses of what a .gltf keeps beside it, as it writes them: { buffers, images }
export function beside(json) {
  const of = (list) => [...new Set((list ?? []).map((o) => o.uri).filter((u) => typeof u === 'string' && u && !/^data:/i.test(u)))];
  return { buffers: of(json.buffers), images: of(json.images) };
}

// the compressions a file uses: `stop` those without which nothing can be shown, `copy` those with a plain copy beside them
export function packing(json) {
  const must = json.extensionsRequired ?? [], stop = new Set(), copy = new Set();
  for (const [ext, name] of Object.entries(PACKED)) {
    if (!json.extensionsUsed?.includes(ext) && !must.includes(ext)) continue;
    // (three.js refuses a Draco file even where a plain copy lies in it; a KTX2 texture may name a plain one)
    const plain = ext !== DRACO && !must.includes(ext) && (ext !== KTX2 || (json.textures ?? []).every((t) => !t.extensions?.[ext] || t.source !== undefined));
    (plain ? copy : stop).add(name);
  }
  return { stop: [...stop], copy: [...copy] };
}

export const drawable = (o) => o.isMesh || o.isLine || o.isPoints;
// how often three.js draws a mesh: a glass seen from both sides is drawn twice, its back first
export const passes = (m) => (m.transparent && m.side === THREE.DoubleSide && m.forceSinglePass === false ? 2 : 1);

// triangles, vertices and draw calls of meshes, as drawn once: [{ geometry, material, count }]
export function count(meshes) {
  const out = { triangles: 0, vertices: 0, calls: 0 };
  for (const { geometry: g, material, count: n = 1, lines = false, shared = false } of meshes) {
    if (!lines) out.triangles += Math.floor((g.index ?? g.attributes.position).count / 3) * n;
    if (!shared) out.vertices += g.attributes.position.count * n;
    out.calls += passes(material);
  }
  return out;
}

// the textures a material of the file names, by their index
function texturesOf(def, out = new Set()) {
  for (const [k, v] of Object.entries(def ?? {})) {
    if (!v || typeof v !== 'object' || k === 'extras') continue;
    if (/texture$/i.test(k) && Number.isInteger(v.index)) out.add(v.index);
    texturesOf(v, out);
  }
  return out;
}

// (`sizes`: the bytes of the files given beside a .gltf, by its addresses)
async function pictures(parser, json, materials, sizes) {
  const by = new Map();
  for (const i of new Set(materials.flatMap((m) => [...texturesOf(json.materials?.[m])]))) {
    const def = json.textures?.[i], source = def?.extensions?.EXT_texture_webp?.source ?? def?.extensions?.EXT_texture_avif?.source ?? def?.source, image = json.images?.[source];
    if (!image || by.has(source)) continue;
    const t = await parser.getDependency('texture', i), uri = image.uri ?? '', inline = /^data:([^;,]*)/i.exec(uri);
    by.set(source, { name: t?.name || image.name || (uri && !inline ? baseName(uri) : `#${source}`), width: t?.image?.width ?? null, height: t?.image?.height ?? null,
      type: (image.mimeType ?? inline?.[1] ?? /\.(\w+)$/.exec(baseName(uri))?.[1] ?? '').replace('image/', ''), uri: uri && !inline ? uri : null,
      bytes: json.bufferViews?.[image.bufferView]?.byteLength ?? (inline ? Math.floor((uri.length - uri.indexOf(',') - 1) * 0.75) : sizes.get(uri) ?? null) });
  }
  return [...by.values()];
}

// every vertex as it stands, in the model's own metres
function eachVertex(root, f) {
  const v = new THREE.Vector3(), M = new THREE.Matrix4();
  root.traverse((o) => {
    const p = drawable(o) && o.geometry.attributes.position;
    for (let k = 0; p && k < (o.isInstancedMesh ? o.count : 1); k++) {
      if (o.isInstancedMesh) { o.getMatrixAt(k, M); M.premultiply(o.matrixWorld); } else M.copy(o.matrixWorld);
      for (let i = 0; i < p.count; i++) {
        (o.isMesh ? o.getVertexPosition(i, v) : v.fromBufferAttribute(p, i)).applyMatrix4(M);
        if (Number.isFinite(v.x + v.y + v.z)) f(v);
      }
    }
  });
}

export function bounds(root) {
  const box = new THREE.Box3();
  root.updateMatrixWorld(true);
  eachVertex(root, (v) => box.expandByPoint(v));
  return box;
}

// Each object three.js made of a node -> the node's number, in every scene. three.js keeps the numbers of one scene alone; in
// all of them a node's children come in the file's order, after what it draws itself
export function numbered(gltf, json) {
  const out = new Map();
  const go = (o, i) => { out.set(o, i); const under = json.nodes?.[i]?.children ?? []; if (under.length) o.children.slice(-under.length).forEach((c, k) => go(c, under[k])); };
  gltf.scenes?.forEach((s, k) => (json.scenes?.[k]?.nodes ?? []).forEach((i, n) => { if (s.children[n]) go(s.children[n], i); }));
  return out;
}

// What stands under `scene`, the file's own scene or a group of its models, at its own origin: its numbers, and its parts
// for the list
export async function measure(gltf, json, sizes = new Map(), scene = gltf.scene, numbers = numbered(gltf, json)) {
  const { parser } = gltf, of = (o) => parser.associations.get(o), meshes = [], nodes = [], materials = new Map(), seen = new Map();
  const isNode = (o) => (numbers.size ? numbers.has(o) : !of(o) || of(o).nodes !== undefined);
  const walk = (o, depth) => {
    // (a node of several materials is a group whose meshes are no nodes)
    const node = numbers.get(o), name = json.nodes?.[node]?.name ?? o.userData.name ?? null;
    const own = [o, ...o.children.filter((c) => !isNode(c))].filter(drawable), listed = o !== scene && isNode(o) && (name || own.length > 0);
    if (listed) nodes.push({ object: o, name, index: node ?? nodes.length, depth, triangles: count(own.map((m) => ({ geometry: m.geometry, material: m.material, count: m.isInstancedMesh ? m.count : 1, lines: !m.isMesh }))).triangles });
    if (drawable(o)) {
      const key = of(o.material)?.materials ?? -1, owner = isNode(o) ? o : o.parent, p = o.geometry.attributes.position;
      if (!materials.has(key)) materials.set(key, { index: key, name: json.materials?.[key]?.name ?? null, material: o.material, lit: !o.material.isMeshBasicMaterial, through: o.material.transmission > 0 });
      if (!seen.has(owner)) seen.set(owner, new Set());
      meshes.push({ object: o, key, geometry: o.geometry, material: o.material, count: o.isInstancedMesh ? o.count : 1, lines: !o.isMesh, shared: seen.get(owner).has(p) });
      seen.get(owner).add(p);
    }
    for (const c of o.children) walk(c, depth + (listed ? 1 : 0));
  };
  if (scene) walk(scene, 0);
  const box = scene ? bounds(scene) : new THREE.Box3(), foot = new THREE.Box2(), at = new THREE.Vector2();
  const empty = box.isEmpty(), size = box.getSize(new THREE.Vector3()), low = box.min.y + 0.02 * size.y;
  if (!empty) eachVertex(scene, (v) => { if (v.y <= low) foot.expandByPoint(at.set(v.x, v.z)); });
  const known = (e) => e in PACKED || e in parser.extensions || e in parser.plugins;
  return { ...count(meshes), meshes, nodes, materials: [...materials.values()], empty, box, size: size.toArray(), foot,
    scenes: json.scenes?.length ?? 1, textures: await pictures(parser, json, [...materials.keys()], sizes), unknown: (json.extensionsRequired ?? []).filter((e) => !known(e)) };
}

// What an author would want to know of a measured model `r`; `largest`: the largest side of ours beside it, m, which tells
// what a file in other units was meant to be; null where none stands beside it: then centimetres or millimetres alone are
// guessed, by what comes out as large as a street object (TYPICAL). One of level `note` is told and is nothing to mend
export function oddities(r, largest = null) {
  if (r.empty) return [{ code: 'empty' }];
  const out = [], [x, y, z] = r.size, { min, max } = r.box, L = Math.max(x, y, z), big = L > SCALE.most, odd = big || L < SCALE.least;
  if (odd) {
    const tries = (big ? UNITS : [[10], [100], [1000]]).map(([by, unit]) => ({ by, unit, then: big ? L / by : L * by })), far = (t) => Math.abs(Math.log(t.then / largest));
    const best = (largest ? tries.sort((a, b) => far(a) - far(b)).slice(0, 1).filter((t) => far(t) < Math.log(3))
      : tries.filter((t) => t.by % 100 === 0 && t.then >= TYPICAL[0] && t.then <= TYPICAL[1]))[0] ?? null;
    out.push({ code: big ? (best ? 'largeUnits' : 'large') : best ? 'smallUnits' : 'small', m: L, ...best });
  }
  // Lying: longer than high, its body round the height of the origin instead of over it, and the origin at its end, where a
  // lamp exported with Z up has its foot; without that end only when it is very long
  const axis = x > z ? 'x' : 'z', long = Math.max(x, z), end = Math.min(Math.abs(min[axis]), Math.abs(max[axis])) < 0.03 * long;
  if (min.y < -0.003 * long && long > (end ? 1.5 : 5) * y) { out.push({ code: 'lying', long, axis: axis.toUpperCase(), high: y }); return out; } // (where its foot is cannot be told)
  const stands = odd ? 0.01 * y : STANDS, deep = odd ? stands : Math.max(STANDS, Math.min(POST.deep, POST.share * y)) + 0.001, side = Math.hypot(Math.max(r.foot.min.x, -r.foot.max.x, 0), Math.max(r.foot.min.y, -r.foot.max.y, 0));
  if (min.y < -deep) out.push({ code: 'sunk', m: -min.y });
  else if (min.y < -POST.told && !odd) out.push({ code: 'post', m: -min.y, most: deep, level: 'note' }); // (nothing to mend)
  else if (min.y > stands) out.push({ code: 'floating', m: min.y });
  if (side > (odd ? 0.02 * y : BESIDE)) out.push({ code: 'aside', m: r.foot.getCenter(new THREE.Vector2()).length() });
  return out;
}
