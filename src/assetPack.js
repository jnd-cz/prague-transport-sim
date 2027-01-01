// SPDX-License-Identifier: AGPL-3.0-or-later
// A file that holds several models (#1606), for the asset viewer (src/assetViewer.js): what they are, each alone at its own
// origin, all of them set out side by side, and the address that names one. Nothing is drawn here.
//
// Two kinds of file are a pack. One has several scenes, a model in each, as our furniture has (assets/furniture/ipr-street.glb:
// src/furniture.js takes a model by the name of its scene's top node). The other has one scene whose top nodes stand clear
// of each other in plan. A lamp's post, head and bulb are top nodes too, but they stand over one another: no pack.
import * as THREE from 'three';
import { bounds, drawable } from './assetReport.js';
import { clean } from './assetText.js';
import { CAR_PACK } from './carTypes.js';

const APART = 0.02, GAP = 0.4; // m: between two top nodes that are models of their own; between two models set out
// The game's own packs the page can open: the file, from the game's folder, and whose work it is (ASSETS.md)
export const OUR_PACKS = {
  cars: { path: CAR_PACK, credit: 'Prague Transport Sim · AGPL-3.0-or-later' },
  'ipr-street': { path: 'assets/furniture/ipr-street.glb', credit: 'studio Olgoj Chorchoj, spolupráce Aleš Boem. Datový podklad © IPR Praha.' },
};

// `<kind>--<level>`: the kind a model is a level of, or its own name
export const kindOf = (name) => name.split('--')[0];

// What the address asks for behind its #, which a browser sends to nobody: { pack: one of ours or null, model: a name or null }
export function asked(hash) {
  const q = new URLSearchParams(hash.replace(/^#/, '')), pack = q.get('pack');
  return { pack: Object.hasOwn(OUR_PACKS, pack ?? '') ? pack : null, model: q.get('model') || null };
}
export function addressOf(pack, model) {
  const q = new URLSearchParams([['pack', pack], ['model', model]].filter(([, v]) => v));
  return q.size ? `#${q}` : '';
}

const full = (o) => { let n = 0; o.traverse((c) => { n += drawable(c) ? 1 : 0; }); return n > 0; };
function clear(list) {
  const boxes = list.map(bounds), off = (a, b, k) => Math.max(a.min[k] - b.max[k], b.min[k] - a.max[k]) > APART;
  return boxes.every((a, i) => boxes.every((b, j) => j <= i || off(a, b, 'x') || off(a, b, 'z')));
}

// Where models of these { name, box } stand set out: rows one behind the other, the levels of a kind side by side in one
export function lay(models) {
  const wide = (m) => m.box.max.x - m.box.min.x + GAP, most = (k) => Math.max(...models.map((m) => m.box.max[k] - m.box.min[k]));
  const apart = most('z') + most('y') / 2 + GAP, groups = [], out = []; // (half their height: a row seen over the one before it)
  for (const m of models) if (groups.length && kindOf(groups.at(-1)[0].name) === kindOf(m.name)) groups.at(-1).push(m); else groups.push([m]);
  const length = (g) => g.reduce((n, m) => n + wide(m), 0), row = Math.max(...groups.map(length), Math.sqrt(length(models) * apart * 1.4));
  let x = 0, z = 0;
  for (const g of groups) {
    if (x && x + length(g) > row + 1e-6) { x = 0; z -= apart; }
    for (const m of g) { out.push(new THREE.Vector3(x - m.box.min.x, 0, z - (m.box.min.z + m.box.max.z) / 2)); x += wide(m); }
  }
  return out;
}

// The models of a file read by src/assetFile.js readModel, or null where it holds one: { models: [{ name, root, report, notes }],
// all: { root, report, notes }, set: whether we set them out, show(k): the k-th alone at its own origin, null: all of them }.
// `root` is what to put on the street, once show() has filled it
export async function packOf(got) {
  const set = got.scenes.length > 1, list = (set ? got.scenes : got.root?.children ?? []).filter(full);
  if (!list.length || (!set && (list.length < 2 || !clear(list)))) return null;
  const alone = new THREE.Group(), whole = set ? new THREE.Group() : got.root, models = [], names = new Map();
  for (const object of list) {
    const called = clean(got.nameOf(object) ?? '', 80) || `#${models.length + 1}`, n = (names.get(called) ?? 0) + 1, place = object.position.clone();
    names.set(called, n);
    alone.clear(); alone.add(object); object.position.set(0, 0, 0);
    models.push({ name: n > 1 ? `${called} (${n})` : called, object, place, ...await got.view(alone) });
  }
  if (set) lay(models.map((m) => ({ name: m.name, box: m.report.box }))).forEach((at, i) => { models[i].place = at; });
  let all = null;
  const show = (k) => {
    alone.clear();
    if (k !== null) { models[k].object.position.set(0, 0, 0); alone.add(models[k].object); return models[k]; }
    for (const m of models) { m.object.position.copy(m.place); whole.add(m.object); }
    return all;
  };
  show(null);
  all = await got.view(whole);
  return { models, all, set, show };
}
