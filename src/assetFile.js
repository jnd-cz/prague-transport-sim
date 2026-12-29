// SPDX-License-Identifier: AGPL-3.0-or-later
// A model file read as the game reads it (#726), for the asset viewer and the folder check (src/assetViewer.js,
// src/packageCheck.js): the file looked at first (src/assetReport.js), then three.js's loader on it, then measured. What a
// .gltf names is taken from the files given with it, never from an address.
import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { Unreadable, baseName, beside, drawable, header, measure, numbered, packing } from './assetReport.js';

const decoded = (uri) => { try { return decodeURIComponent(uri); } catch { return uri; } };
// an address in a file of folder `dir` ('' or 'a/b/') as a path, './' and '../' followed; null where it leads out
export function pathOf(dir, uri) {
  const out = dir.split('/').filter(Boolean);
  for (const part of decoded(uri.split(/[?#]/)[0]).split(/[\\/]/)) {
    if (part === '..') { if (!out.length) return null; out.pop(); } else if (part && part !== '.') out.push(part);
  }
  return out.join('/');
}

// The model `main` of `given`, [{ path, file }] (its file a File or a Blob): { path, bytes, root, report, notes, used: the
// paths it is made of }, of the file's default scene, as the game reads a vehicle; and for a file of several models
// (src/assetPack.js) { scenes, nameOf: what the file calls a scene's model or a node, view: { root, report, notes } of
// whatever part of it }. Throws src/assetReport.js Unreadable, its `finding` why. `loose`: files given one by one, which a
// browser hands over without their folders, are found by their names alone; in a folder a .gltf's own path has to lead there.
export async function readModel(main, given, loose = false) {
  const buffer = await main.file.arrayBuffer(), json = header(buffer), pack = packing(json), needs = beside(json);
  if (pack.stop.length) throw new Unreadable('packed', { what: pack.stop });
  const by = new Map(given.map((g) => [g.path, g])), dir = main.path.slice(0, main.path.lastIndexOf('/') + 1);
  const find = (uri) => by.get(pathOf(dir, uri)) ?? (loose ? by.get(baseName(uri)) : undefined), name = (uri) => (loose ? baseName(uri) : decoded(uri));
  const lost = (uris) => uris.filter((u) => !find(u)), all = [...needs.buffers, ...needs.images];
  if (lost(needs.buffers).length) throw new Unreadable('missing', { files: lost(all).map(name) });
  const urls = new Map(all.filter(find).map((u) => [u, URL.createObjectURL(find(u).file)])), manager = new THREE.LoadingManager();
  manager.setURLModifier((u) => (/^(blob|data):/i.test(u) ? u : urls.get(u) ?? 'data:,'));
  try {
    const gltf = await new GLTFLoader(manager).parseAsync(buffer, '').catch((e) => { throw new Unreadable('broken', { why: e.message }); });
    const numbers = numbered(gltf, json), sizes = new Map([...urls.keys()].map((u) => [u, find(u).file.size])), away = new Set(lost(needs.images)), lights = [];
    for (const s of gltf.scenes) s.traverse((o) => { if (o.isLight) lights.push(o); });
    for (const l of lights) l.removeFromParent();
    for (const s of gltf.scenes) s.traverse((o) => { if (drawable(o)) o.material.userData = {}; }); // (a file's own notes are nothing for the game's programs: src/nightLight.js)
    const view = async (root) => {
      const report = await measure(gltf, json, sizes, root, numbers), notes = [], broken = report.textures.filter((t) => t.width === null && !away.has(t.uri));
      if (pack.copy.length) notes.push({ code: 'packedCopy', what: pack.copy });
      if (away.size) notes.push({ code: 'pictureMissing', files: [...away].map(name) });
      if (broken.length) notes.push({ code: 'pictureBroken', files: broken.map((t) => t.name) });
      const through = report.materials.filter((m) => m.through).map((m) => m.name ?? `#${m.index}`);
      if (through.length) notes.push({ code: 'transmission', what: through });
      if (lights.length) notes.push({ code: 'lights', n: lights.length });
      if (report.unknown.length) notes.push({ code: 'unknown', what: report.unknown });
      return { root, report, notes };
    };
    const { report, notes } = await view(gltf.scene), nodeName = (i) => json.nodes?.[i]?.name || null;
    if (gltf.scenes.length > 1) notes.push({ code: 'scenes', n: gltf.scenes.length });
    // (a scene with one top node goes by that node's name, as the game takes it: src/furniture.js)
    const nameOf = (o) => { const k = gltf.scenes.indexOf(o), s = json.scenes?.[k]; return k < 0 ? nodeName(numbers.get(o)) : (s?.nodes?.length === 1 && nodeName(s.nodes[0])) || s?.name || null; };
    const used = [...new Set([main.path, ...all.filter(find).map((u) => find(u).path)])];
    return { path: main.path, bytes: used.reduce((n, p) => n + by.get(p).file.size, 0), root: gltf.scene, report, notes, used, scenes: gltf.scenes, nameOf, view, says: { copyright: json.asset.copyright ?? null, generator: json.asset.generator ?? null } };
  } finally { for (const u of urls.values()) URL.revokeObjectURL(u); }
}

// what a model held of the graphics card and the browser's pictures, given back; `more`: materials made beside its own
export function freeModel(got, more = new Map()) {
  const gone = new Set(), drop = (o) => { if (o && !gone.has(o)) { gone.add(o); o.dispose(); } };
  for (const s of got.scenes) s.traverse((o) => {
    if (!drawable(o)) return;
    const own = got.materials?.get(o) ?? o.material; // (the file's, where the page shows another in its place)
    drop(o.geometry); drop(more.get(own)); drop(own);
    for (const t of Object.values(own)) if (t?.isTexture) { drop(t); t.image?.close?.(); }
  });
}
