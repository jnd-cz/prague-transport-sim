// SPDX-License-Identifier: AGPL-3.0-or-later
// Tram platforms and stop furniture as drawn (#419, #228): the OSM platforms of both directions where the build placed
// them, our stops' signs, shelters and stand-in platforms, the opposite direction's signs and shelters. Where they are
// and what kind each stop is: src/platformRules.js (game.platforms, stop.vienna, standIn, shelterOuter); this draws it
// (src/gameView.js).
import * as THREE from 'three';
import { yaw } from './features.js';
import { makeStopSign } from './models.js';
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
const NARROW = (1.438 + 1.858) / 2; // m: a footprint narrower than the mean of the catalogue's two depths is the narrow P.12
const RULE_DEPTH = 1.858; // m: the depth of the P.3 a rule stands where the survey has no footprint
export const SHELTER_NEAR = 25; // m along the track: a rule's shelter gives way to a surveyed one this near on its side

// A placed shelter's local matrices once: it never moves (the scene's root still multiplies them into the world each
// frame, three.js's force from an automatic root)
function settle(obj) {
  obj.updateMatrixWorld(true);
  obj.traverse((o) => { o.matrixAutoUpdate = false; });
  return obj;
}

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

// a rule's shelter of the catalogue's `variant` with its stop's name (the city's page stands the build's, src/cityDrive.js)
export const ruleShelter = (variant, name) => iprShelter(variant, name);

function iprShelter(variant, name = '', opts = {}) {
  const lod = new OneLevelLOD();
  for (const [level, d] of SHELTER_LEVELS) lod.addLevel(makeIprShelter(variant, level, name, opts), d);
  lod.name = `shelter ${variant}`;
  return lod;
}

// A surveyed footprint's shelter (the feature layer's `shelter` record, tools/zps_shelters.py): its catalogue variant,
// or why it is none. A fact's variant first (data/truth.json `features`); else by its size: over 6 m a double (P.7, with
// closed sides and no citylight, as the single P.3), narrower than NARROW the P.12 (no narrow double in the catalogue:
// the P.7, logged as ambiguous). Under 1 m, or a metre wide or less, it is no shelter.
export function shelterOf(rec) {
  if (rec.length < 1 || rec.width <= 1) return { reject: `${rec.length} x ${rec.width} m: no shelter` };
  if (rec.variant) return { variant: rec.variant, compactBench: rec.bench === 'compact', from: 'fact' };
  const narrow = rec.width < NARROW;
  if (rec.length >= 6) return narrow ? { variant: 'P.7', ambiguous: `a narrow double, ${rec.width} m: the P.7 drawn` } : { variant: 'P.7' };
  return { variant: narrow ? 'P.12' : 'P.3' };
}

// The surveyed shelters, into `group`; log.shelters: what was placed, rejected or ambiguous (the dev overlay colours the
// footprints by it). Returns the placed ones' [x, y]: a rule's shelter near one gives way. Each stands where its record
// is, by its heading, on the ground the build found under it (`gz`, a city tile's: tools/tile_features.py), else the
// survey's paving (`z`), else `ground.at`; its stop's name the record's (`name`, a city tile's), else its platform's.
export function buildSurveyedShelters({ data, ground, group, log }) {
  const names = new Map((data.platforms || []).map((p) => [p.id, p.name]));
  log.shelters = { placed: [], rejected: [], ambiguous: [], rule: [] };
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
    if (k.ambiguous) log.shelters.ambiguous.push({ id: rec.id, why: k.ambiguous });
    out.push([rec.x, rec.y]);
  }
  return out;
}
// A city tile's shelters (src/tileObjects.js): its feature records' (data.features), with no route, as a group; the
// line's world draws the same records with buildSurveyedShelters. ground.at: for a record with neither height.
export function buildShelters(data, ground, log = {}) {
  const group = new THREE.Group();
  buildSurveyedShelters({ data, ground, group, log });
  return group;
}

// whether a surveyed shelter stands near a rule's spot at s, lat (+ left) of route rt: within SHELTER_NEAR along it, on the
// same side and within 4 m across (Palackého náměstí's opposite platform's two stand 10 m from ours, across the tracks)
function nearOne(surveyed, rt, s, lat) {
  const o = rt.at(s);
  return surveyed.some(([x, y]) => {
    const dx = x - o.x, dy = y - o.y, along = dx * o.hx + dy * o.hy, across = -dx * o.hy + dy * o.hx;
    return Math.abs(along) < SHELTER_NEAR && Math.sign(across) === Math.sign(lat) && Math.abs(across - lat) < 4;
  });
}

// A platform strip along rt from s0 to s1 (`side` +1 left), from `inner` to `outer` m off the axis, its top 0.18 m over
// the top of rail (src/heights.js), kerb faces where it starts, ends and breaks: triangles into pos/col. A cross-section
// within STRIP_CLEAR m of a drawn track's axis is left out with the segments beside it (#581: at Bílá Hora's loop the
// first stop's own platform ran as one straight box across the loop's tracks, at Spojovací OSM's platform A crossed
// one). Returns the metres left out. `zo`: the street's surface at the outer kerb of each cross-section, the build's
// (tools/network.py heights, #682: Start reads no lookup past the window, #658).
const STRIP_CLEAR = 0.8;
// the strip's cross-sections along its track, about every 2 m
const sections = (s0, s1) => { const n = Math.max(2, Math.ceil((s1 - s0) / 2)), out = []; for (let k = 0; k <= n; k++) out.push(s0 + ((s1 - s0) * k) / n); return out; };
export function platformStrip(rt, s0, s1, side, inner, outer, ground, pos, col, cTop, cKerb, zo = null) {
  const V = (o, z) => [o.x, z, -o.y];
  const tri = (a, b, c, k) => { pos.push(...a, ...b, ...c); for (let i = 0; i < 3; i++) col.push(k.r, k.g, k.b); };
  const quad = (a, b, c, d, k) => { tri(a, b, c, k); tri(a, c, d, k); };
  const clear = (s) => {
    if (!ground?.trackWithin) return true;
    for (let o = inner + STRIP_CLEAR; o <= outer + 1e-6; o += 0.5) {
      const p = rt.offset(s, side * o);
      if (ground.trackWithin(p.x, p.y, STRIP_CLEAR)) return false;
    }
    return true;
  };
  const end = (c) => quad(V(c.I, c.zt - 0.06), V(c.O, c.zg), V(c.O, c.top), V(c.I, c.top), cKerb);
  let prev = null, left = 0;
  const S = sections(s0, s1), n = S.length - 1;
  for (let k = 0; k <= n; k++) {
    const s = S[k];
    if (!clear(s)) {
      if (prev) end(prev);
      if (k) left += (s1 - s0) / n;
      prev = null;
      continue;
    }
    const c = rt.at(s), I = rt.offset(s, side * inner), O = rt.offset(s, side * outer);
    const zt = ground.trackAt(c.x, c.y), top = zt + 0.18, zg = Math.min(top - 0.05, (zo ? zo[k] : ground.surface(O.x, O.y)) - 0.05);
    const cur = { I, O, zt, top, zg };
    if (prev) {
      quad(V(prev.I, prev.top), V(I, top), V(O, top), V(prev.O, prev.top), cTop);
      quad(V(prev.I, prev.zt - 0.06), V(I, zt - 0.06), V(I, top), V(prev.I, prev.top), cKerb);
      quad(V(prev.O, prev.zg), V(O, zg), V(O, top), V(prev.O, prev.top), cKerb);
    } else end(cur);
    prev = cur;
  }
  if (prev) end(prev);
  return left;
}

const TOP = 0xa7a197, KERB = 0x8e8a82;
function platformMesh(pos, col) {
  const g = new THREE.BufferGeometry();
  g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3));
  g.setAttribute('color', new THREE.Float32BufferAttribute(col, 3));
  g.computeVertexNormals();
  const m = new THREE.Mesh(g, new THREE.MeshLambertMaterial({ vertexColors: true, side: THREE.DoubleSide }));
  m.userData.surface = 'platform'; // (the checks find it: tools/lint.js)
  return m;
}


// Tram platforms of both directions (src/platformRules.js platformsOf), each along the path the build put it on, drawn
// as a strip curved along it from 1.5 m off the track centre out to its width, 0.18 m over top of rail (src/heights.js),
// kerb faces on both sides: not where the survey draws a platform, island or sidewalk there, nor a Vienna-type stop's (the
// sidewalk is its platform), nor one drawn for the other path already (`shared`). The opposite direction's platforms get
// a stop sign at their head and a shelter where OSM has one. The heights the strip's outer kerb, a Vienna-type one's sign
// and a shelter stand on are the build's (zo, zs, zh, tools/network.py heights, #682): Start reads no ground (#658).
// Into `group`; `log.platformGaps` collects the strips left out over tracks.
export function buildPlatforms({ data, route, platforms, group, log, surveyed = [] }) {
  const ground = route.ground, pos = [], col = [];
  const cTop = new THREE.Color(TOP), cKerb = new THREE.Color(KERB);
  for (const p of platforms) {
    if (p.shared || p.kerb !== null || p.surveyed) continue;
    const left = platformStrip(p.rt, p.s0, p.s1, p.side, p.inner, p.outer, ground, pos, col, cTop, cKerb, p.zo?.map((v) => v / 100));
    if (left) log.platformGaps.push(`${p.name} ${p.code ?? ''}: ${left.toFixed(0)} m over a track left out`);
  }
  if (pos.length) group.add(platformMesh(pos, col));
  // the opposite direction's stops: sign where PID has the stop (GTFS position, name and lines;
  // their driving direction is along the back route), shelter where OSM has one. Not on our own platforms (`ours`:
  // our stop's sign and shelter stand there). One sign per platform: where OSM draws a platform as several ways, the
  // others (`twin`, tools/platforms.py) got a blank sign beside its own (Flora, Malostranská). A platform no tram stops
  // at (`unused`) has its sign without the lines' plate (#407)
  for (const p of platforms) {
    if (!p.back || p.ours || p.shared) continue;
    if (!p.twin) {
      const at = p.stop ? p.rt.nearest(p.stop[0], p.stop[1]).s : p.s1 - 0.5;
      const o = p.rt.offset(at, p.side * (p.inner + 0.8)), h = p.rt.at(at);
      const zt = p.kerb !== null ? p.zs - 0.18 : ground.trackAt(o.x, o.y);
      const sign = makeStopSign(p.name || '', false, p.unused ? [] : p.lines || [String(data.line)], p.code ?? null);
      sign.position.set(o.x, zt + 0.18, -o.y);
      sign.rotation.y = Math.atan2(-h.hx, h.hy);
      group.add(sign);
    }
    // (a P.3 at the platform's back, its front to the track, where OSM tags a shelter and the survey has none near)
    const mid = (p.s0 + p.s1) / 2, lat = p.side * (p.outer - 0.1 - RULE_DEPTH / 2), m = p.shelter ? p.rt.offset(mid, lat) : null;
    if (m && !nearOne(surveyed, p.rt, mid, lat)) {
      const sh = iprShelter('P.3', p.name || '');
      sh.position.set(m.x, p.zh + 0.18, -m.y);
      sh.rotation.y = Math.atan2(m.hx, -m.hy) - (p.side * Math.PI) / 2;
      group.add(settle(sh));
      log.shelters?.rule.push({ platform: `${p.name} ${p.code ?? ''}`.trim(), variant: 'P.3' });
    }
  }
}

// Our stop's platform letter (GTFS platform_code, the circle on its sign: the maintainer on #940): of the platforms of
// its name whose stretch along our route (`ours`, a route platform's own, its `also` on the route) takes in its stop
// point within 15 m, the one whose GTFS point is nearest it (one OSM platform can carry two: Zahradní Město, Bílá labuť);
// null where none (a terminus loop, a stop no platform was matched to: 7 of 174 on the five lines)
function platformCode(data, route, st) {
  const on = (p) => [p.ours, p.path === 'route' ? [p.s0, p.s1] : null, ...(p.also || []).filter((a) => a.path === 'route').map((a) => [a.s0, a.s1])]
    .some((r) => r && st.s >= r[0] - 15 && st.s <= r[1] + 15);
  const q = route.at(st.s);
  let best = null, bd = Infinity;
  for (const p of data.platforms || []) {
    if (p.name !== st.name || !p.code || !on(p)) continue;
    const d = p.stop ? Math.hypot(p.stop[0] - q.x, p.stop[1] - q.y) : 0;
    if (d < bd) { best = p.code; bd = d; }
  }
  return best;
}

// One of our stops (src/platformRules.js stopOf): its stand-in platform, sign and shelter, into `group`, placed once from
// its stop point, the sign for every set (src/game.js _stopZone, #694). The heights a Vienna-type stop's sign and shelter
// and a stand-in platform stand on are the build's (data/lineN.network.json `stops`, tools/network.py Stops and heights):
// Start reads no ground (#658). Returns the sign.
export function buildStop({ stop, data, route, group, log, surveyed = [] }) {
  const g = new THREE.Group(), ground = route.ground, N = data.network.stops[stop.i], cm = (v) => (v === undefined ? null : v / 100);
  const len = 30;
  // (a strip along the route as the OSM platforms, 1.5-4.1 m to the right, 0.18 m over the top of rail; before #581 a
  // straight box along the chord, its top 0.44 m over the rails, which at a first stop in a loop (Bílá Hora) ran
  // across the loop's tracks; not where the survey draws a platform, an island or a sidewalk there, as the OSM ones)
  if (stop.standIn) {
    const pos = [], col = [];
    const left = platformStrip(route, stop.target - len - 1, stop.target - 1, -1, 1.5, 4.1, ground, pos, col, new THREE.Color(TOP), new THREE.Color(KERB), N.zo.map((v) => v / 100));
    if (left) log.platformGaps.push(`stop ${stop.name}: ${left.toFixed(0)} m over a track left out`);
    if (pos.length) g.add(platformMesh(pos, col));
  }
  // the classic red Prague stop sign (zastávkový označník) where the tram front stops: at its pole where the build
  // knows it on our side, the maintainer's placed sign or the DTM's (#685), else half a metre past the stop point (a
  // Vienna-type stop's at the kerb, on the sidewalk's height)
  const sign = makeStopSign(stop.name, stop.request, data.stops[stop.i].lines || [String(data.line)], platformCode(data, route, data.stops[stop.i]));
  const { sign: at, signOff: off, city } = data.stops[stop.i];
  // (the build's pole and shelter where the stop has its city record, #1058: tools/stop_platform.py)
  if (city?.post) place(sign, route, city.post[0], city.post[1], 0.18, true, cm(N.zs));
  else if (off !== undefined) place(sign, route, at, off, 0.18, true, cm(N.zs));
  else place(sign, route, stop.target + 0.5, stop.vienna ? -(stop.kerb + 0.6) : -2.3, 0.18, true, cm(N.zs));
  g.add(sign);
  // the shelter: a P.3 at the back of the OSM platform where there is one (stop.shelterOuter), its front to the track,
  // where the survey has none near (buildSurveyedShelters)
  const lat = stop.vienna ? -(stop.kerb + 2.4) : stop.shelterOuter !== null ? -(stop.shelterOuter - 0.1 - RULE_DEPTH / 2) : -3.4;
  const sh = city ? city.shelter || null : nearOne(surveyed, route, stop.target - 12, lat) ? null : [stop.target - 12, lat, 'P.3'];
  if (sh) {
    const shelter = ruleShelter(sh[2], stop.name);
    place(shelter, route, sh[0], sh[1], 0.18, false, cm(N.zh));
    shelter.rotation.y += Math.PI / 2; // (place() turns +Z along the track; the front faces it, to the left)
    g.add(settle(shelter));
    log.shelters?.rule.push({ stop: stop.name, variant: sh[2] });
  }
  group.add(g);
  return sign;
}
