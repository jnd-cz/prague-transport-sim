// SPDX-License-Identifier: AGPL-3.0-or-later
// The stops' furniture as drawn (#419, #228, #1058): the surveyed shelters (the feature layer's records) and, from a
// city tile's platforms layer, every stop's sign at its pole and its rule's shelter (tools/tile_platforms.py: where
// each stands, at what height, for every track and direction). The strips of the platforms the survey does not draw
// are the tile's mesh (src/tileObjects.js _platforms). What kind each of our stops is: src/platformRules.js.
import * as THREE from 'three';
import { yaw } from './features.js';
import { disposeModel, makeStopSign } from './models.js';
import { settle } from './settle.js';
import { makeIprShelter } from './shelters.js';

// Place an object at route position s with lateral offset, facing direction of travel
// (or facing the tram when `faceBack`). Within 9 m of the track (or on a bridge) it stands at the track's profile; past
// it on the ground there, read once its tile holds its lookup (ground.later: what Start places reads no lookup past the
// window, #658), at the track's level until then. `z`: the height the build stored for it (tools/network.py heights).
export function place(obj, route, s, lateral, h = 0, faceBack = false, z = null) {
  const o = route.offset(s, lateral), g = route.ground;
  if (z !== null) obj.position.set(o.x, z, -o.y);
  else if (Math.abs(lateral) < 9 || g.profile.onBridge(s) || !g.later) obj.position.set(o.x, h + g.atRoute(s, lateral), -o.y);
  else {
    obj.position.set(o.x, h + g.profile.heightAt(s, 0), -o.y);
    g.later(o.x, o.y, () => { obj.position.y = h + g.at(obj.position.x, -obj.position.z); });
  }
  const fx = faceBack ? -o.hx : o.hx, fy = faceBack ? -o.hy : o.hy;
  obj.rotation.y = Math.atan2(fx, -fy);
}

// The stop shelters are IPR's (src/shelters.js, #252, #889): their length on local X, their front +Z, Y = 0 the paving
// at their middle. Each at three detail levels by distance (THREE.LOD: the renderer picks one a frame).
const SHELTER_LEVELS = [['near', 0], ['middle', 30], ['far', 90]];

// THREE.LOD keeps all its levels as children, and the scene's matrix update walks all of them every frame: 63 shelters'
// ~25 nodes took line 17's from 0.5 to 0.8 ms (tools/frametime.py, #889). This one keeps only the level it draws.
class OneLevelLOD extends THREE.LOD {
  update(camera) {
    super.update(camera);
    const want = this.levels[this.getCurrentLevel()].object;
    if (this.children.length === 1 && this.children[0] === want) return;
    for (const c of [...this.children]) if (c !== want) this.remove(c);
    if (want.parent !== this) { this.add(want); want.updateMatrixWorld(true); }
  }

  // its own geometries and name plates (a city tile's shelters go with their tile: src/tileObjects.js _drop); the
  // materials of src/shelters.js are shared
  dispose() {
    for (const { object } of this.levels) {
      object.traverse((o) => {
        o.geometry?.dispose();
        if (o.name === 'stop-name') { o.material.map?.dispose(); o.material.dispose(); }
      });
    }
  }
}

function iprShelter(variant, name = '', opts = {}) {
  const lod = new OneLevelLOD();
  for (const [level, d] of SHELTER_LEVELS) lod.addLevel(makeIprShelter(variant, level, name, opts), d);
  lod.name = `shelter ${variant}`;
  return lod;
}

// A surveyed footprint's shelter (the feature layer's `shelter` record): its catalogue variant as the build chose it (a
// fact's, else by the footprint's size: tools/features.py shelter_model, #1058), or why it is none: 'none' a footprint
// too small for a shelter; no variant: data built before the build chose.
export function shelterOf(rec) {
  if (!rec.variant) return { reject: 'no model from the build (built before #1058: tools/features.py)' };
  if (rec.variant === 'none') return { reject: `${rec.length} x ${rec.width} m: no shelter` };
  return { variant: rec.variant, compactBench: rec.bench === 'compact' };
}

// The surveyed shelters, into `group`; log.shelters: what was placed or rejected (the dev overlay colours the
// footprints by it). Returns the placed ones' [x, y]: a rule's shelter near one gives way. Each stands where its record
// is, by its heading, on the ground the build found under it (`gz`, a city tile's: tools/tile_features.py), else the
// survey's paving (`z`), else `ground.at`; its stop's name the record's (`name`, a city tile's), else its platform's.
export function buildSurveyedShelters({ data, ground, group, log }) {
  const names = new Map((data.platforms || []).map((p) => [p.id, p.name]));
  log.shelters = { placed: [], rejected: [] };
  const out = [];
  for (const rec of data.features?.of('shelter') || []) {
    const k = shelterOf(rec);
    if (k.reject) { log.shelters.rejected.push({ id: rec.id, why: k.reject }); continue; }
    const name = rec.name ?? names.get(rec.stop) ?? '';
    const sh = iprShelter(k.variant, name, { compactBench: !!k.compactBench });
    sh.position.set(rec.x, rec.gz ?? rec.z ?? ground.at(rec.x, rec.y), -rec.y);
    sh.rotation.y = yaw(rec.heading ?? 0);
    Object.assign(sh.userData, { feature: rec.id, stop: name });
    group.add(settle(sh));
    log.shelters.placed.push({ id: rec.id, variant: k.variant, stop: rec.stop ?? null });
    out.push([rec.x, rec.y]);
  }
  return out;
}
// A city tile's shelters (src/tileObjects.js): its feature records' (data.features), with no route, as a group;
// ground.at: for a record with neither height.
export function buildShelters(data, ground, log = {}) {
  const group = new THREE.Group();
  buildSurveyedShelters({ data, ground, group, log });
  return group;
}

// A city tile's stop signs and rule's shelters (the platforms layer's `signs` and `shelters`, tools/tile_platforms.py
// furniture): each where the build stood it, x, y, z and h, the way trams run there (radians from east). The classic red
// Prague stop sign (zastávkový označník) faces the tram coming; a shelter's front faces the track on its left. Each
// frees its own name plate with its tile (`dispose`, src/tileObjects.js _drop); userData.stop: the stop's id. What every
// sign has alike (userData.common: its frame, its pictures) is drawn for all of the tile's at once, an instance a sign:
// a sign was 13 draw calls, and the 19 near Palackého náměstí a tenth of all of them (#908).
export function buildStopFurniture({ signs = [], shelters = [] }) {
  const out = [];
  for (const g of signs) {
    const sign = makeStopSign(g.name, !!g.request, g.lines || [], g.code ?? null);
    sign.position.set(g.x, g.z, -g.y);
    sign.rotation.y = Math.atan2(-Math.cos(g.h), Math.sin(g.h));
    Object.assign(sign.userData, { stop: g.id, sign: true });
    sign.dispose = () => disposeModel(sign);
    out.push(settle(sign));
  }
  const alike = new Map(); // a common part's name -> its mesh on each sign
  for (const sign of out) for (const m of sign.children) if (m.userData.common) (alike.get(m.userData.common) ?? alike.set(m.userData.common, []).get(m.userData.common)).push(m);
  for (const [name, ms] of alike) {
    const all = new THREE.InstancedMesh(ms[0].geometry, ms[0].material, ms.length);
    all.name = `stop signs: ${name}`;
    ms.forEach((m, i) => { all.setMatrixAt(i, m.matrixWorld); m.removeFromParent(); });
    all.computeBoundingSphere();
    out.push(settle(all));
  }
  for (const g of shelters) {
    const sh = iprShelter(g.model, g.name);
    sh.position.set(g.x, g.z, -g.y);
    sh.rotation.y = Math.atan2(Math.cos(g.h), -Math.sin(g.h)) + Math.PI / 2;
    Object.assign(sh.userData, { stop: g.id, rule: g.model });
    out.push(settle(sh));
  }
  return out;
}
