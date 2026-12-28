// SPDX-License-Identifier: AGPL-3.0-or-later
// Dev tool: lints for the loaded line. Each check counts one kind of problem over the
// whole line and lists the worst places, so a fix is judged by the count, not by one spot.
// In the browser console on a running shift (load the page with ?keepgeo, start a shift first):
//   const { lint } = await import('/tools/lint.js?v=' + Date.now());
//   await lint();                 // quick checks (a few seconds)
//   await lint({ bot: true });    // + the street bot (DTM lines, about a minute)
//   await lint({ traffic: true }); // + the whole line driven headless, traffic watched (a minute or two)
// The report is saved to reports/lineN.json by tools/serve.py; regressions:
//   python -P -E tools/headless.py --checks lint --compare
import { makeT3, placeConsist, CONTACT_WIRE } from '../src/models.js';
import { roofIndex } from '../src/buildings.js';
import { tramClearance, CAR_PITCH } from '../src/tram.js';
import * as THREE from 'three';
import { runStreetBot } from '../src/streetbot.js';
import { trafficRun, placesAt } from './traffic_lint.js';

const TOP = 12; // places listed per check

// one check's result: how many, out of how many, and the worst places
// Rays straight down against meshes, as THREE.Raycaster.intersectObjects(meshes, false) with a ray down from
// (x, y0, z) and `far`: every hit, nearest first ({ point, distance, object, faceIndex }), faces culled by their
// material's side as three.js does. The triangles are put in a grid in plan once, so a ray tests only those
// of its cell (#205: the lint's rays tested every triangle of the merged street meshes, 95 % of its time).
// Whether triangle t (ax, az, bx, bz, cx, cz) overlaps the rectangle [x0, x1] x [z0, z1] in plan (separating axes:
// the rectangle's two and the triangle's three edge normals)
function triInRect(t, x0, z0, x1, z1) {
  const P = [[t.ax, t.az], [t.bx, t.bz], [t.cx, t.cz]], R = [[x0, z0], [x1, z0], [x1, z1], [x0, z1]];
  if (Math.max(t.ax, t.bx, t.cx) < x0 || Math.min(t.ax, t.bx, t.cx) > x1) return false;
  if (Math.max(t.az, t.bz, t.cz) < z0 || Math.min(t.az, t.bz, t.cz) > z1) return false;
  for (let i = 0; i < 3; i++) {
    const [px, pz] = P[i], [qx, qz] = P[(i + 1) % 3], nx = qz - pz, nz = px - qx;
    const tri = P.map(([x, z]) => x * nx + z * nz), rect = R.map(([x, z]) => x * nx + z * nz);
    if (Math.max(...tri) < Math.min(...rect) || Math.min(...tri) > Math.max(...rect)) return false;
  }
  return true;
}

export class DownRays {
  constructor(meshes, cell = 4) {
    this.cell = cell;
    this.grid = new Map();
    this.tris = [];
    const a = new THREE.Vector3(), b = new THREE.Vector3(), c = new THREE.Vector3();
    for (const m of meshes) {
      m.updateWorldMatrix(true, false);
      const g = m.geometry, pos = g.attributes.position, idx = g.index;
      const count = idx ? idx.count : pos.count;
      const start = Math.max(0, g.drawRange.start), end = Math.min(count, g.drawRange.start + g.drawRange.count);
      const sideOf = (i) => {
        const mat = Array.isArray(m.material)
          ? m.material[(g.groups.find((gr) => i >= gr.start && i < gr.start + gr.count) || {}).materialIndex]
          : m.material;
        return mat ? mat.side : null;
      };
      for (let i = start - (start % 3); i + 2 < end; i += 3) {
        const side = sideOf(i);
        if (side === null || side === undefined) continue;
        const ia = idx ? idx.getX(i) : i, ib = idx ? idx.getX(i + 1) : i + 1, ic = idx ? idx.getX(i + 2) : i + 2;
        a.fromBufferAttribute(pos, ia).applyMatrix4(m.matrixWorld);
        b.fromBufferAttribute(pos, ib).applyMatrix4(m.matrixWorld);
        c.fromBufferAttribute(pos, ic).applyMatrix4(m.matrixWorld);
        const t = { m, face: Math.floor(i / 3), side, ax: a.x, ay: a.y, az: a.z, bx: b.x, by: b.y, bz: b.z, cx: c.x, cy: c.y, cz: c.z };
        const k = this.tris.push(t) - 1;
        const x0 = Math.floor(Math.min(a.x, b.x, c.x) / cell), x1 = Math.floor(Math.max(a.x, b.x, c.x) / cell);
        const z0 = Math.floor(Math.min(a.z, b.z, c.z) / cell), z1 = Math.floor(Math.max(a.z, b.z, c.z) / cell);
        // (a triangle over more than 4 cells only in the cells it overlaps: the survey's long slivers spanned
        // thousands of cells by their box, and sampling every drawn track ran for half an hour on line 17, #548)
        const big = (x1 - x0 + 1) * (z1 - z0 + 1) > 4;
        for (let gx = x0; gx <= x1; gx++) for (let gz = z0; gz <= z1; gz++) {
          if (big && !triInRect(t, gx * cell, gz * cell, (gx + 1) * cell, (gz + 1) * cell)) continue;
          const key = gx * 65536 + gz;
          let list = this.grid.get(key);
          if (!list) this.grid.set(key, list = []);
          list.push(k);
        }
      }
    }
  }

  cast(x, y0, z, far = Infinity) {
    const list = this.grid.get(Math.floor(x / this.cell) * 65536 + Math.floor(z / this.cell)) || [];
    const out = [];
    for (const k of list) {
      const t = this.tris[k];
      // the triangle's normal points up (front face for a ray down) when its winding is counter-clockwise
      // seen from above: in x, z (z towards the viewer) that is a negative cross product
      const cross = (t.bx - t.ax) * (t.cz - t.az) - (t.bz - t.az) * (t.cx - t.ax);
      if (cross === 0) continue;
      const up = cross < 0;
      if ((t.side === THREE.FrontSide && !up) || (t.side === THREE.BackSide && up)) continue;
      const w1 = ((t.bz - t.cz) * (x - t.cx) + (t.cx - t.bx) * (z - t.cz)) / ((t.bz - t.cz) * (t.ax - t.cx) + (t.cx - t.bx) * (t.az - t.cz));
      const w2 = ((t.cz - t.az) * (x - t.cx) + (t.ax - t.cx) * (z - t.cz)) / ((t.bz - t.cz) * (t.ax - t.cx) + (t.cx - t.bx) * (t.az - t.cz));
      const w3 = 1 - w1 - w2;
      if (w1 < 0 || w2 < 0 || w3 < 0) continue;
      const y = w1 * t.ay + w2 * t.by + w3 * t.cy, d = y0 - y;
      if (d < 0 || d > far) continue;
      out.push({ point: new THREE.Vector3(x, y, z), distance: d, object: t.m, faceIndex: t.face });
    }
    return out.sort((p, q) => p.distance - q.distance);
  }
}

function check(rule, of, items, key = (p) => p.mag) {
  const places = [...items].sort((a, b) => key(b) - key(a)).slice(0, TOP);
  return { rule, count: items.length, of, places, ...placesAt(items) };
}

// A two-car set standing at every stop: both cars on the track, coupled (centres CAR_PITCH apart
// along the track, a little less as a chord on curves). Catches routes that end at a terminus stop
// with no track behind it (the second car was drawn inside the first at Sídliště Řepy).
function consistAtStops(g) {
  const route = g.route, prof = g.route.ground?.profile;
  const model = window.tramModel?.userData.cars.length >= 2 ? window.tramModel : makeT3({ line: g.data.line, cars: 2, vehicle: 't3simple' });
  const keep = model === window.tramModel ? model.userData.cars.map((c) => [c.position.clone(), c.rotation.clone()]) : null;
  const at = (q) => { const p = route.at(q); return [p.x, p.y, prof ? prof.height(q) : 0]; };
  // distance from a point to the route curve near s (the route includes the run-in / run-out)
  const offTrack = (x, y, s) => {
    let best = Infinity;
    for (let q = s - 25; q <= s + 25; q += 0.5) { const p = route.at(q); best = Math.min(best, Math.hypot(p.x - x, p.y - y)); }
    return best;
  };
  const bad = [];
  for (const st of g.stops) {
    placeConsist(model, st.target, at);
    const c = model.userData.cars.map((m) => m.position);
    const gap = Math.hypot(c[0].x - c[1].x, c[0].z - c[1].z);
    const off = Math.max(...c.map((p, k) => offTrack(p.x, -p.z, st.target - 7.6 - k * CAR_PITCH)));
    if (gap < 14 || gap > 15.5 || off > 0.5) bad.push({ stop: st.name, s: Math.round(st.target), mag: Math.max(Math.abs(CAR_PITCH - gap), off), info: `gap ${gap.toFixed(2)} m, ${off.toFixed(2)} m off the track` });
  }
  if (keep) model.userData.cars.forEach((m, k) => { m.position.copy(keep[k][0]); m.rotation.copy(keep[k][1]); });
  return check('consist-coupled', g.stops.length, bad);
}

// Signal heads standing along a platform (an island-tip pole or a head on the wire is fine). (The heads as drawn: the
// game's view, src/gameView.js)
function signalsInPlatforms(g) {
  const bad = [], V = window.run.gameView;
  for (const sg of g.signals) {
    const head = V.meshOf(sg), p = head.position, n = g.route.nearest(p.x, -p.z);
    if (!n) continue;
    for (const st of g.stops) {
      if (st.p0 == null || n.s <= st.p0 || n.s >= st.p1 || head.userData.hung || head.userData.tip) continue;
      bad.push({ stop: st.name, s: Math.round(n.s), x: p.x, y: -p.z, mag: Math.min(n.s - st.p0, st.p1 - n.s), info: `${(st.p1 - n.s).toFixed(1)} m before the platform end` });
    }
  }
  return check('signal-not-in-platform', g.signals.length, bad);
}

// Each stop's stop point is its sign for every set (D 1/2 § 27.6, #694), else the GTFS point + 6 m (src/game.js
// STOP_AHEAD); the route's end only keeps it 2 m short (counted apart: `ends`). mag: metres off.
function stopsAtSign(g) {
  const bad = [], ends = [];
  for (const st of g.stops) {
    const d = g.data.stops[st.i], want = d.sign ?? d.s + 6, off = Math.abs(st.target - want);
    if (off < 0.05) continue;
    (st.target >= g.route.length - 2 - 0.05 ? ends : bad).push({ stop: st.name, s: Math.round(st.target), mag: off, info: `${(want - st.target).toFixed(1)} m short of the ${d.sign !== undefined ? 'sign' : 'GTFS point + 6 m'}` });
  }
  return { ...check('stop-at-sign', g.stops.length, bad), ends: ends.map((e) => `${e.stop} ${e.mag.toFixed(1)} m`) };
}

// Signals hung with their stop line before their stop's sign (src/game.js signalsBeforeSign, #694): the stop point stays
// at the sign and the tram passes the signal to serve the stop; the signals' placement is #406's.
function signalsBeforeSign(g) {
  const bad = (g.signalsBeforeSign || []).map((b) => ({ stop: b.stop, s: Math.round(b.s), mag: b.by, info: b.info }));
  return check('signal-before-sign', g.signals.length, bad);
}

// Oncoming trams' platform points with a junction's stop line inside the platform (traffic.js platformCaps, #385):
// moved to 3 m before the line, or kept where the front would no longer be 10 m into the platform. mag: metres moved.
function backPlatformCaps(g) {
  const tr = window.traffic, caps = tr?.platformCaps || [], br = g.backRoute;
  const items = caps.map((c) => {
    const p = br ? br.at(c.s) : { x: null, y: null };
    return { s: Math.round(c.s), x: p.x, y: p.y, mag: c.to === null ? 0 : +(c.s - c.to).toFixed(1), info: c.to === null ? `kept: the line ${(c.s - c.line).toFixed(1)} m before the point, too near the platform's start (signal s ${c.sig})` : `moved ${(c.s - c.to).toFixed(1)} m back from ${c.s.toFixed(1)}, ${(c.line - c.s).toFixed(1)} m to the line (signal s ${c.sig})${c.platform ? '' : ', no platform: our stop mapped across'}` };
  });
  return check('back-platform-before-line', (tr?.backStops || []).length, items);
}

// Our stops the opposite direction has no platform for (by name, on its right, in use; traffic.js noOppositeStop): its
// trams pass them. A stop served one way only, or a platform the data (PID, #407) lacks: for review.
function noOppositeStop(g) {
  const tr = window.traffic, items = (tr?.noOppositeStop || []).map((f) => {
    const p = g.route.at(f.s);
    return { s: Math.round(f.s), x: p.x, y: p.y, mag: 1, info: f.stop };
  });
  return check('no-opposite-stop', g.stops.length, items);
}

// Trees whose trunk stands inside a building, or whose crown reaches into one (the crown circle,
// sampled at 8 points, passes under a roof that is higher than the crown's bottom).
function treesInBuildings(world) {
  const roof = roofIndex(world);
  const crown = [];
  world.traverse((m) => { if (m.isInstancedMesh && m.userData.trees) crown.push(m); });
  const trunkIn = [], crownIn = [];
  const M = new crown[0].matrix.constructor();
  let n = 0;
  // (userData.total: every tree, also those not drawn from where the camera is, src/nearbatch.js)
  for (const mesh of crown) for (let i = 0; i < (mesh.userData.total ?? mesh.count); i++) {
    mesh.getMatrixAt(i, M);
    const e = M.elements, x = e[12], y = -e[14], zc = e[13];
    const sx = Math.hypot(e[0], e[1], e[2]), r = 2.6 * sx, bottom = zc - 2.6 * Math.hypot(e[4], e[5], e[6]);
    n++;
    const over = roof(x, y);
    if (over !== null && over > bottom) { trunkIn.push({ x, y, mag: r, info: `trunk under a roof at ${over.toFixed(1)} m` }); continue; }
    let deep = 0;
    for (let k = 0; k < 8; k++) for (const f of [0.5, 1]) {
      const a = (k / 8) * 2 * Math.PI, z = roof(x + Math.cos(a) * r * f, y + Math.sin(a) * r * f);
      if (z !== null && z > bottom) deep = Math.max(deep, r * f);
    }
    if (deep) crownIn.push({ x, y, mag: deep, info: `crown ${deep.toFixed(1)} m into a building (radius ${r.toFixed(1)} m)` });
  }
  return { trunk: check('tree-trunk-outside-buildings', n, trunkIn), crown: check('tree-crown-clear-of-buildings', n, crownIn) };
}

// Crowns over the tram (#649): a crown whose rim comes within 1.6 m of a track centre (the body, 1.25 m, and its
// swing) has its underside at least 6.4 m over that track's rail (src/trees.js lifts it to 6.5 m, above the wire).
function treesOverTram(world, ground) {
  const crown = [];
  world.traverse((m) => { if (m.isInstancedMesh && m.userData.trees) crown.push(m); });
  if (!crown.length || !ground?.trackDist) return check('tree-crown-over-wire', 0, []);
  const M = new crown[0].matrix.constructor(), bad = [];
  let n = 0;
  for (const mesh of crown) for (let i = 0; i < (mesh.userData.total ?? mesh.count); i++) {
    mesh.getMatrixAt(i, M);
    const e = M.elements, x = e[12], y = -e[14], r = 2.6 * Math.hypot(e[0], e[1], e[2]), bottom = e[13] - 2.6 * Math.hypot(e[4], e[5], e[6]);
    n++;
    const d = ground.trackDist(x, y);
    if (d - r >= 1.6) continue;
    const rail = ground.trackOwn?.heightAt(x, y, 10);
    if (rail === null || rail === undefined) continue;
    const low = rail + 6.4 - bottom;
    if (low > 0) bad.push({ x, y, mag: low, info: `crown ${(bottom - rail).toFixed(1)} m over the rail, ${Math.max(0, 1.6 - d + r).toFixed(1)} m into the tram's band` });
  }
  return check('tree-crown-over-wire', n, bad);
}

// What the tree rules decided (src/trees.js treeLog, #649), one check per class with its places, so a rebuild's
// moves show in --compare: dropped by a track, a facade, a building; row samples that repeat a register tree, that
// stay on the carriageway or move off it; crowns lifted over the wire or narrowed by a facade.
function treeDecisions(world) {
  let log = null;
  world.traverse((o) => { if (o.userData.treeLog) log = o.userData.treeLog; });
  const out = {};
  if (!log) return out;
  const what = {
    building: 'tree-dropped-in-building', track: 'tree-dropped-by-track', facade: 'tree-dropped-by-facade',
    rowDuplicate: 'tree-row-repeats-register', rowOnRoad: 'tree-row-dropped-on-road', rowMoved: 'tree-row-moved-off-road',
    lifted: 'tree-crown-lifted-over-wire', narrowed: 'tree-crown-narrowed',
  };
  const all = Object.values(log).reduce((a, l) => a + l.length, 0);
  for (const [k, rule] of Object.entries(what)) {
    out[k] = check(rule, all, (log[k] || []).map(([x, y, x1, y1]) => ({ x, y, mag: x1 === undefined ? 1 : Math.hypot(x1 - x, y1 - y), info: x1 === undefined ? rule : `moved ${Math.hypot(x1 - x, y1 - y).toFixed(1)} m` })));
  }
  return out;
}

// OSM bridge spans on the route without a surveyed deck (Mosty 3D) under the track.
function bridgesWithoutDeck(g) {
  const real = g.route.ground?.profile?.realDecks || [];
  const bad = g.data.bridges.filter(([a, b]) => !real.some(([x, y]) => y > a && x < b))
    .map(([a, b]) => ({ s: Math.round(a), mag: b - a, info: `${Math.round(b - a)} m span without a deck model` }));
  return check('bridge-has-deck', g.data.bridges.length, bad);
}

// Signals and signs inside the space the tram sweeps: up to the roof (3.6 m above the rails) the
// body width plus the overhang in curves (tramClearance), above it the pantograph (±1 m, to 5.8 m).
function mountedInEnvelope(g) {
  const V = window.run.gameView, heads = g.signals.map((x) => V.meshOf(x)), objs = [...heads];
  V.objects.traverse((o) => { if (o.userData.boardTop !== undefined && !objs.includes(o)) objs.push(o); });
  const bad = [], box = new THREE.Box3(), c = new THREE.Vector3();
  for (const o of objs) {
    box.setFromObject(o);
    if (box.isEmpty()) continue;
    box.getCenter(c);
    const n = g.route.nearest(c.x, -c.z);
    if (!n || n.d > 8) continue;
    const z0 = g.route.ground.profile.height(n.s); // rail top (the profile, src/heights.js)
    let worst = 0;
    // the box corners in plan, as lateral offsets from the track centre
    for (const [x, y] of [[box.min.x, box.min.z], [box.max.x, box.min.z], [box.min.x, box.max.z], [box.max.x, box.max.z], [c.x, c.z]]) {
      const q = g.route.at(n.s), lat = Math.abs(q.hx * (-y - q.y) - q.hy * (x - q.x));
      const body = tramClearance(g.route, n.s) - 0.25;
      if (box.min.y - z0 < 3.6) worst = Math.max(worst, body - lat);
      else if (box.min.y - z0 < 5.8) worst = Math.max(worst, 1.0 - lat);
    }
    if (worst > 0.05) bad.push({ s: Math.round(n.s), x: c.x, y: -c.z, mag: worst, info: `${o.userData.hung ? 'hung ' : ''}${o.userData.boardTop !== undefined && !heads.includes(o) ? 'sign' : 'signal'} ${worst.toFixed(2)} m inside the tram's envelope` });
  }
  return check('mounted-clear-of-tram', objs.length, bad);
}

// Grade separation: no signal, signalled crossing or pedestrian crossing of ours on a bridge span of
// the route (they belong to the road underneath; PLAN 9b).
function crossingsOnBridges(g) {
  const pr = g.route.ground.profile, bad = [];
  for (const sg of g.signals) if (pr.overBridge(sg.cross)) bad.push({ s: Math.round(sg.s), mag: 1, info: 'signal on a bridge span' });
  for (const s of g.data.crossings) if (pr.overBridge(s)) bad.push({ s: Math.round(s), mag: 0.5, info: 'pedestrian crossing in the data on a bridge span (no jaywalkers there)' });
  return check('grade-separated', g.signals.length, bad.filter((b) => b.info.startsWith('signal')));
}

// Two levels where our track is on a bridge: a car lane passing under the span stands on the road
// below (at least 2.5 m under the rails), a lane on the bridge itself on the deck (at the rails'
// level, ±0.5 m). Every car lane within 3 m of the route on a span, one sample per lane and span.
function levelsAtBridges(g) {
  const tr = window.traffic, r = g.route, pr = r.ground.profile, bad = [];
  let n = 0;
  for (const lane of tr?.laneList || []) {
    const seen = new Set();
    for (let s = 0; s <= lane.path.length; s += 2) {
      const p = lane.path.at(s), q = r.nearest(p.x, p.y);
      if (!q || q.d > 3 || !pr.onBridge(q.s)) continue;
      const span = pr.bridges.findIndex(([a, b]) => q.s > a - 4 && q.s < b + 4);
      if (seen.has(span)) continue;
      const dz = pr.height(q.s) - lane.road.hf(p.x, p.y), under = pr.overBridge(q.s) && !lane.road.b;
      if (!lane.road.b && !pr.overBridge(q.s)) continue; // at a bridge end or a low culvert: at grade
      seen.add(span);
      n++;
      if (under ? dz < 2.5 : Math.abs(dz + 0.12) > 0.5) bad.push({ s: Math.round(q.s), x: p.x, y: p.y, mag: Math.abs(dz), info: `${under ? 'road under the bridge' : 'road on the bridge'}: ${dz.toFixed(1)} m below the rails` });
    }
  }
  return check('two-levels-at-bridges', n, bad);
}

// Our track and the opposite one as drawn: within 6 m of the route every track lies on the track
// profile (a step between the two tracks, or a drawn track off the profile, is a vertical jump in the
// rails and the wire above them; the Modřany corridor had up to 6 m). The profile is read across the
// street (heightAt): with the build's heights the opposite track has its own (#197). Every 1.5 m of track,
// counted per 10 m.
function trackLevels(g) {
  const r = g.route, pr = r.ground.profile, bad = new Map();
  let n = 0;
  for (const t of g.data.tracks) {
    if (!t.z) continue;
    for (let i = 0; i < t.smooth.length; i++) {
      const [x, y] = t.smooth[i], q = r.nearest(x, y);
      if (!q || q.d > 5) continue;
      n++;
      const p = r.at(q.s), l = (y - p.y) * p.hx - (x - p.x) * p.hy; // (left > 0, as src/terrain.js near)
      const dev = t.z[i] - pr.heightAt(q.s, l), k = Math.round(q.s / 10);
      if (Math.abs(dev) > 0.3 && !(bad.get(k)?.mag >= Math.abs(dev))) bad.set(k, { s: Math.round(q.s), x, y, mag: Math.abs(dev), info: `track ${dev.toFixed(2)} m off the profile, ${q.d.toFixed(1)} m from the route` });
    }
  }
  return check('tracks-on-profile', n, [...bad.values()]);
}

// The oncoming trams' height (ground.trackAt along the opposite track, as src/traffic.js places them) every 0.25 m: a
// step over 4 cm (a 16 % grade, past any tram line's) is the tram jumping. trackAt switched from the route's profile to
// the street's surface 6 m from our route: 0.27 m at Ohrada, line 37 (#655). Counted per 20 m.
function oncomingSteps(g) {
  const b = g.backRoute, G = g.route.ground, bad = new Map();
  if (!b) return check('oncoming-tram-steps', 0, []);
  let n = 0, prev = null;
  for (let s = 0; s <= b.length; s += 0.25) {
    const p = b.at(s), z = G.trackAt(p.x, p.y);
    n++;
    const dz = prev === null ? 0 : z - prev, k = Math.round(s / 20);
    prev = z;
    if (Math.abs(dz) > 0.04 && !(bad.get(k)?.mag >= Math.abs(dz))) bad.set(k, { s: Math.round(s), x: p.x, y: p.y, mag: Math.abs(dz), info: `the opposite track's tram steps ${dz.toFixed(2)} m in 0.25 m` });
  }
  return check('oncoming-tram-steps', n, [...bad.values()]);
}

// Streets that wave: the drawn survey surface along lines parallel to the route (6-20 m either side,
// every 1 m), each sample against its 21 m running mean within the same surface class; a sample more
// than 8 cm off is a bump. Places: where samples deviate more than 15 cm, per 50 m.
const STREETS = new Set(['road', 'tram', 'parking', 'sidewalk', 'island', 'median', 'cycle', 'paved', 'platform']);
function streetWaviness(g) {
  const r = g.route, dtm = r.ground.dtm;
  if (!dtm) return check('streets-smooth', 0, []);
  let n = 0;
  const bad = new Map(), byClass = {};
  for (const lat of [-20, -14, -9, -6, 6, 9, 14, 20]) {
    const zs = [], cs = [];
    for (let s = 0; s < r.length; s += 1) { const o = r.offset(s, lat), t = dtm.surfaceAt(o.x, o.y); zs.push(t ? t.z : null); cs.push(t ? t.c : null); }
    for (let i = 10; i < zs.length - 10; i++) {
      if (zs[i] === null || !STREETS.has(cs[i])) continue; // (lawns follow the lidar ground; water is level)
      let sum = 0, ok = true;
      for (let k = -10; k <= 10 && ok; k++) { if (zs[i + k] === null || cs[i + k] !== cs[i]) ok = false; else sum += zs[i + k]; }
      if (!ok) continue;
      n++;
      const res = Math.abs(zs[i] - sum / 21);
      if (res <= 0.08) continue;
      byClass[cs[i]] = (byClass[cs[i]] || 0) + 1;
      const k = Math.round(i / 50);
      if (res > 0.15 && !(bad.get(k)?.mag >= res)) { const o = r.offset(i, lat); bad.set(k, { s: i, x: o.x, y: o.y, mag: res, info: `${cs[i]} ${res.toFixed(2)} m off its 21 m mean, ${lat} m from the route` }); }
    }
  }
  const c = check('streets-smooth', n, [...bad.values()]);
  c.count = Object.values(byClass).reduce((a, b) => a + b, 0);
  c.samples = byClass;
  return c;
}

// The prebuilt ground (#509). groundDrawn: cars and walkers stand on the triangle that is drawn: every DRAWN_EVERY-th
// flat triangle of the ground meshes, the drawn height at its centroid against the lookup's there (ground.lookup), more
// than DRAWN_TOL times (1 + its slope) apart (or no ground in the lookup) counted: the 32-bit positions hold about a mm in
// plan 10 km from the city's origin, that much along a steep slope is more in height. Triangles under DRAWN_THIN across (twice the area over the
// longest edge, in plan) are left out: the walls stand upright, and the slivers along a step, a fraction of a mm wide,
// are within the 32-bit positions' mm of the triangle beside them (line 37: 515 of 316 k, up to 2.3 m apart at a plot's
// step, before they were left out). groundHidden: on a HIDDEN_STEP m lattice over the lookup,
// the flat triangles holding each point strictly inside (not on an edge): more than one is ground drawn under another.
const DRAWN_EVERY = 7, DRAWN_TOL = 0.001, DRAWN_THIN = 0.005, HIDDEN_STEP = 7;
function groundDrawn(g, world) {
  const lk = g.route.ground.lookup;
  if (!lk) return check('ground-drawn', 0, []);
  let n = 0;
  const bad = new Map();
  world.traverse((o) => {
    if (o.userData.surface !== 'ground' || !o.geometry?.index) return;
    o.updateMatrixWorld();
    const P = o.geometry.attributes.position.array, I = o.geometry.index.array, e = o.matrixWorld.elements;
    for (let t = 0; t < I.length; t += 3 * DRAWN_EVERY) {
      const a = 3 * I[t], b = 3 * I[t + 1], c = 3 * I[t + 2];
      // (three.js frame: x, z up, -y)
      const cross = Math.abs((P[b] - P[a]) * (P[c + 2] - P[a + 2]) - (P[c] - P[a]) * (P[b + 2] - P[a + 2]));
      const longest = Math.max(Math.hypot(P[b] - P[a], P[b + 2] - P[a + 2]), Math.hypot(P[c] - P[b], P[c + 2] - P[b + 2]), Math.hypot(P[a] - P[c], P[a + 2] - P[c + 2]));
      if (!(cross > DRAWN_THIN * longest)) continue;
      const ux = P[b] - P[a], uy = P[b + 1] - P[a + 1], uz = P[b + 2] - P[a + 2], wx = P[c] - P[a], wy = P[c + 1] - P[a + 1], wz = P[c + 2] - P[a + 2];
      const slope = Math.hypot(uy * wz - uz * wy, ux * wy - uy * wx) / Math.abs(uz * wx - ux * wz);
      const X = (P[a] + P[b] + P[c]) / 3, Y = (P[a + 1] + P[b + 1] + P[c + 1]) / 3, Z = (P[a + 2] + P[b + 2] + P[c + 2]) / 3;
      const x = e[0] * X + e[4] * Y + e[8] * Z + e[12], z = e[1] * X + e[5] * Y + e[9] * Z + e[13], y = -(e[2] * X + e[6] * Y + e[10] * Z + e[14]);
      n++;
      const h = lk.height(x, y), dz = h === null ? Infinity : z - h;
      if (Math.abs(dz) <= DRAWN_TOL * (1 + slope)) continue;
      const k = `${Math.round(x / 20)},${Math.round(y / 20)}`;
      if (!(bad.get(k)?.mag >= Math.abs(dz))) bad.set(k, { x, y, mag: Math.abs(dz), info: h === null ? 'drawn where the lookup has no ground' : `drawn ${(dz * 1000).toFixed(1)} mm from the lookup's height, slope ${slope.toFixed(2)} (${o.userData.surfaceKind})` });
    }
  });
  return check('ground-drawn', n, [...bad.values()]);
}
function groundHidden(g) {
  const all = g.route.ground.lookup;
  if (!all) return check('ground-hidden', 0, []);
  let n = 0;
  const bad = new Map();
  // (each tile's lookup, #30: a tile holds its own triangles only, so two can't overlap across a tile's edge)
  for (const lk of all.parts ? all.parts() : [all]) {
  const { vx, vy, vz, tv, tris, start } = lk;
  for (let j = 0; j < lk.ny; j++) for (let i = 0; i < lk.nx; i++) {
    const k = j * lk.nx + i;
    if (start[k] === start[k + 1]) continue;
    for (let py = j * lk.cell + HIDDEN_STEP / 2; py < (j + 1) * lk.cell; py += HIDDEN_STEP) for (let px = i * lk.cell + HIDDEN_STEP / 2; px < (i + 1) * lk.cell; px += HIDDEN_STEP) {
      let held = 0, lo = Infinity, hi = -Infinity;
      for (let s = start[k], e = start[k + 1]; s < e; s++) {
        const t = 3 * tris[s], a = tv[t], b = tv[t + 1], c = tv[t + 2];
        const d = (vy[b] - vy[c]) * (vx[a] - vx[c]) + (vx[c] - vx[b]) * (vy[a] - vy[c]);
        if (!d) continue;
        const w0 = ((vy[b] - vy[c]) * (px - vx[c]) + (vx[c] - vx[b]) * (py - vy[c])) / d, w1 = ((vy[c] - vy[a]) * (px - vx[c]) + (vx[a] - vx[c]) * (py - vy[c])) / d;
        if (w0 <= 1e-6 || w1 <= 1e-6 || 1 - w0 - w1 <= 1e-6) continue;
        const z = w0 * vz[a] + w1 * vz[b] + (1 - w0 - w1) * vz[c];
        held++; lo = Math.min(lo, z); hi = Math.max(hi, z);
      }
      if (!held) continue;
      n++;
      if (held < 2) continue;
      const x = px + lk.x0, y = py + lk.y0, key = `${Math.round(x / 20)},${Math.round(y / 20)}`;
      if (!(bad.get(key)?.mag >= held)) bad.set(key, { x, y, mag: held, info: `${held} ground triangles over one point, ${((hi - lo) * 100).toFixed(1)} cm apart` });
    }
  }
  }
  return check('ground-hidden', n, [...bad.values()]);
}

// What carries the rails: every 2 m, a ray down from 2.5 m above the track bed onto the drawn
// ground, street, bridge deck or bridge model (not the bed itself). Something above the bed top
// covers the rails; nothing within 0.6 m under the bed is a gap (on a bridge: the deck lies below
// the tracks).
function railSupport(g, world) {
  const r = g.route, pr = r.ground.profile;
  const targets = [];
  // ('ground': the prebuilt ground, its beds on the ground included, #509)
  world.traverse((m) => { if (m.isMesh && (m.userData.building || ['ground', 'terrain', 'dtm', 'road', 'support'].includes(m.userData.surface))) targets.push(m); });
  const rays = new DownRays(targets);
  let n = 0;
  const bad = new Map();
  for (let s = 0; s < r.length; s += 2) {
    const p = r.at(s), zb = pr.height(s) - pr.lift(s); // bed top (src/heights.js)
    const hit = rays.cast(p.x, zb + 2.5, -p.y, 9)[0];
    n++;
    const top = hit ? hit.point.y : -Infinity, bridge = pr.onBridge(s);
    let info = null, mag = 0;
    if (top > zb + 0.05) { info = `${bridge ? 'bridge' : 'ground'} ${(top - zb).toFixed(2)} m above the bed top`; mag = top - zb; }
    else if (top < zb - 0.8) { info = hit ? `${bridge ? 'deck' : 'ground'} ${(zb - top).toFixed(2)} m below the bed top` : 'nothing under the bed within 6.5 m'; mag = hit ? zb - top : 6.5; }
    const k = Math.round(s / 20);
    if (info && !(bad.get(k)?.mag >= mag)) bad.set(k, { s: Math.round(s), x: p.x, y: p.y, mag, info });
  }
  return check('rails-supported', n, [...bad.values()]);
}

// The ground-level survey over the rails (#444): every 2 m, across the tram's width (1.25 m either side of the route,
// every 0.25 m), the highest ground-level surveyed surface over the rail top. railSupport's rays start 2.5 m over the
// bed: they missed the ridge of an 800 m tram area on Krejcárek's ramp (line 37 s 2566-2746), up to 6 m over the
// rails where earcut joined its outline's points far apart.
// (with the ground file, #509, the file's ground at the point: the survey's ground level is the file's)
function surveyOverTrack(g) {
  const r = g.route, pr = r.ground.profile, dtm = r.ground.dtm, lk = r.ground.lookup;
  if (!dtm) return check('survey-over-track', 0, []);
  let n = 0;
  const bad = new Map();
  for (let s = 0; s < r.length; s += 2) {
    if (pr.onBridge(s)) continue;
    const zr = pr.height(s);
    for (let lat = -1.25; lat <= 1.25; lat += 0.25) {
      const o = r.offset(s, lat);
      n++;
      const mag = (lk.height(o.x, o.y) ?? -Infinity) - zr, key = Math.round(s / 20);
      if (mag > 0.3 && !(bad.get(key)?.mag >= mag)) bad.set(key, { s: Math.round(s), x: o.x, y: o.y, mag, info: `ground ${mag.toFixed(2)} m over the rail top, ${lat} m from the route` });
    }
  }
  return check('survey-over-track', n, [...bad.values()]);
}

// The track a hit face was drawn for (the bed and rail meshes keep each track's face ranges with ?keepgeo)
function trackOf(hit) {
  const ranges = hit.object.userData.trackRanges || [];
  let lo = 0, hi = ranges.length;
  while (lo < hi) { const mid = (lo + hi) >> 1; if (ranges[mid][0] <= hit.faceIndex) lo = mid + 1; else hi = mid; }
  const range = ranges[lo - 1];
  return range && hit.faceIndex < range[1] ? range[2] : null;
}

// The survey area a hit face was drawn for: [class, level, area] (buildDtm keeps them with ?keepgeo)
function surveyOf(hit) {
  const ranges = hit.object.userData.surfaceRanges || [];
  const r = ranges.find(([a, b]) => hit.faceIndex >= a && hit.faceIndex < b);
  return r ? r.slice(2) : null;
}

// Every drawn track's rails against the ground over them, and the trough beside its bed (#548): every 2 m of every
// track off our bridges, each rail head (the rail mesh, cast down) against the surfaces over it: the terrain, the
// survey, roads, the track support and other tracks' beds. Over it by more than 1 mm buries it (line 17
// s 2366: on a cant the lower rail disappeared). Beside each bed, the ground 1 m past its edge lower than both the
// edge and the ground 4 m past it by more than SUNK m is a sunken ring (line 37 s 6315: "sunken ground around tram
// tracks"); deeper than DEEP m it is another level (a retaining wall, an embankment). Counted per sample; places per
// track and 20 m, the deepest.
export function buriedRails(g, world, SUNK = 0.1, DEEP = 1) {
  const rails = [], surfaces = [];
  world.traverse((m) => {
    if (!m.isMesh) return;
    const s = m.userData.surface;
    if (s === 'rail') rails.push(m);
    else if (['bed', 'ground', 'terrain', 'dtm', 'road', 'support'].includes(s)) surfaces.push(m);
  });
  const t0 = performance.now();
  // (one index of the surfaces, the beds left out by the hit where the ground is asked: two copies of line 17's survey
  // and terrain ran the page out of memory)
  const railRays = new DownRays(rails), surfaceRays = new DownRays(surfaces), notBed = (h) => h.object.userData.surface === 'bed';
  const t1 = performance.now(), step = g.data.heights?.step ?? 2;
  let samples = 0, missing = 0, sides = 0, sunk = 0;
  const bad = new Map(), troughs = new Map();
  const top = (rays, x, y, z0, skip = () => false) => rays.cast(x, z0, -y, 40).find((h) => !skip(h));
  for (const [id, t] of g.data.tracks.entries()) {
    if (t.b || !t.smooth || t.smooth.length < 2 || !t.z) continue;
    const L = t.smooth;
    let acc = 0, next = 0;
    for (let i = 0; i < L.length; i++) {
      if (i) acc += Math.hypot(L[i][0] - L[i - 1][0], L[i][1] - L[i - 1][1]);
      if (acc < next) continue;
      next = acc + 2;
      const n = g.route.nearest(L[i][0], L[i][1]);
      if (n && n.d < 6 && g.route.ground.profile.onBridge(n.s)) continue;
      const a = L[Math.max(0, i - 1)], b = L[Math.min(L.length - 1, i + 1)], l = Math.hypot(b[0] - a[0], b[1] - a[1]) || 1;
      const nx = -(b[1] - a[1]) / l, ny = (b[0] - a[0]) / l, z0 = t.z[i] + 3;
      for (const side of [-1, 1]) {
        const x = L[i][0] + nx * side * 0.72, y = L[i][1] + ny * side * 0.72;
        const head = top(railRays, x, y, z0, (h) => trackOf(h) !== id);
        if (!head) { missing++; continue; }
        samples++;
        const over = top(surfaceRays, x, y, z0, (h) => h.object.userData.surface === 'bed' && trackOf(h) === id);
        const mag = over ? over.point.y - head.point.y : -Infinity, key = `${id}:${Math.round(acc / 20)}`;
        if (mag > 0.001 && !(bad.get(key)?.mag >= mag))
          bad.set(key, { track: id, x, y, mag, info: `${over.object.userData.surface}${surveyOf(over) ? ` ${surveyOf(over).slice(0, 2).join(' ')}` : ''} ${(mag * 1000).toFixed(0)} mm over the rail head` });
        // (the trough beside the bed: its edge, the ground 1 m and 4 m past it)
        const k = Math.min((t.bed?.l.length ?? 1) - 1, Math.round(acc / step)), w = t.bed ? t.bed[side > 0 ? 'l' : 'r'][k] / 100 : 1.35;
        if (t.bed && t.bed.meet[k] & (side > 0 ? 1 : 2)) continue;
        const at = (o) => [L[i][0] + nx * side * o, L[i][1] + ny * side * o];
        // (with the ground file the bed is the ground's: its edge is the ground there, #509)
        const e = top(surfaceRays, ...at(w - 0.1), z0, (h) => h.object.userData.surface !== 'bed' || trackOf(h) !== id) ??
          (g.route.ground.lookup ? top(surfaceRays, ...at(w - 0.1), z0, notBed) : null);
        const near = top(surfaceRays, ...at(w + 1), z0, notBed), far = top(surfaceRays, ...at(w + 4), z0, notBed);
        if (!e || !near || !far) continue;
        sides++;
        const depth = Math.min(e.point.y, far.point.y) - near.point.y;
        // (deeper than DEEP the ground beyond is another level: a wall, an embankment's foot, a cutting)
        if (depth > SUNK && depth <= DEEP) {
          sunk++;
          if (!(troughs.get(key)?.mag >= depth)) troughs.set(key, { track: id, x: at(w + 1)[0], y: at(w + 1)[1], mag: depth, rise: far.point.y - e.point.y, info: `ground ${(depth * 100).toFixed(0)} cm under the bed's edge and the ground beyond` });
        }
      }
    }
  }
  const by = (f) => { const o = {}; for (const p of bad.values()) { const k = f(p); o[k] = (o[k] || 0) + 1; } return o; };
  const depth = by((p) => (p.mag > 0.2 ? 'over 20 cm' : p.mag > 0.05 ? '5-20 cm' : p.mag > 0.01 ? '1-5 cm' : 'under 1 cm'));
  const kinds = by((p) => p.info.split(' ').slice(0, p.info.startsWith('dtm') ? 2 : 1).join(' '));
  return { ...check('rail-under-ground', samples, [...bad.values()]), depth, kinds, ms: [Math.round(t1 - t0), Math.round(performance.now() - t1)], missing, buriedSamples: [...bad.values()].length,
           sunken: { ...check('sunken-beside-bed', sides, [...troughs.values()]), samples: sunk, metres: sunk * 2,
                     // (every place: x, y, its depth, the track, the ground 4 m out over the bed's edge; the review set,
                     // tools/bed_troughs.py)
                     all: [...troughs.values()].map((p) => [Math.round(p.x * 10) / 10, Math.round(p.y * 10) / 10, Math.round(p.mag * 100) / 100, p.track, Math.round(p.rise * 100) / 100]) } };
}

// Compare the drawn rail heads with actual bed and street triangles on each canted curve.
// A separate missing-ray count makes registration gaps visible instead of calling them clear.
export function cantedRailVisibility(g, world) {
  const r = g.route, prof = r.ground.profile, rails = [], surfaces = [];
  world.traverse((m) => {
    if (!m.isMesh) return;
    if (m.userData.surface === 'rail') rails.push(m);
    else if (['bed', 'ground', 'terrain', 'dtm', 'road', 'support'].includes(m.userData.surface)) surfaces.push(m);
  });
  const railRays = new DownRays(rails), surfaceRays = new DownRays(surfaces);
  // The meshes combine many tracks. Compare each rail with its own bed; an overlapping track's
  // ribbon is a separate obstruction, not a cant error on this one.
  const owner = trackOf;
  let samples = 0, missing = 0, missingBed = 0, curve = -1, inCurve = false;
  const bad = new Map(), other = new Map(), covered = new Map();
  for (let s = 0; s < r.length; s += 2) {
    const canted = r.cantAt(s) > 0.005;
    if (!canted) { inCurve = false; continue; }
    if (!inCurve) { curve++; inCurve = true; }
    for (const side of [-1, 1]) {
      const p = r.offset(s, side * 0.72);
      let o = [p.x, prof.height(s) + 1, -p.y];
      let head = railRays.cast(...o, 4)[0];
      // The route and the smoothed track axis can differ slightly at switches.
      for (const shift of [-0.1, 0.1, -0.2, 0.2, -0.3, 0.3, -0.4, 0.4]) {
        if (head) break;
        const q = r.offset(s, side * 0.72 + shift);
        o = [q.x, prof.height(s) + 1, -q.y];
        head = railRays.cast(...o, 4)[0];
      }
      if (!head) { missing++; continue; }
      const trackId = owner(head);
      if (trackId === null) throw new Error('canted rail check needs per-track geometry ranges');
      samples++;
      const hits = surfaceRays.cast(...o, 4).filter((h) => h.point.y <= head.point.y + 0.4);
      // (with the ground file a bed on the ground is the ground's: the first ground under the head, #509)
      const ownBed = hits.find((h) => h.object.userData.surface === 'bed' && owner(h) === trackId) ??
        (r.ground.lookup ? hits.find((h) => h.object.userData.surface === 'ground') : undefined);
      if (!ownBed) missingBed++;
      else covered.set(curve, (covered.get(curve) || 0) | (side < 0 ? 1 : 2));
      for (const [map, hit] of [[bad, ownBed],
                                [other, hits.find((h) => h !== ownBed && (h.object.userData.surface !== 'bed' || owner(h) !== trackId))]]) {
        const delta = hit ? hit.point.y - head.point.y : -Infinity;
        if (delta > 0.001 && !(map.get(curve)?.mag >= delta))
          map.set(curve, { s: Math.round(s), x: head.point.x, y: -head.point.z, side, mag: delta,
                           info: `${hit.object.userData.surface} ${(delta * 1000).toFixed(0)} mm above rail head` });
      }
    }
  }
  return { ...check('canted-bed-below-rail', samples, [...bad.values()]), curves: curve + 1, missing, missingBed,
           unmeasuredCurves: curve + 1 - [...covered.values()].filter((sides) => sides === 3).length,
           otherSurfaces: check('other-surfaces-above-rail', samples, [...other.values()]) };
}

// Vertical curves of the track profile: the radius of every crest and sag over 20 m (change of
// grade per metre), flagged under 500 m (R_MIN: data/truth.json `vertical-radius-street`, 1000 m preferred), and
// grades over 9 %.
export function verticalCurves(g, R_MIN) {
  const pr = g.route.ground.profile, L = g.route.length, bad = new Map();
  let n = 0, minR = Infinity;
  for (let s = 10; s < L - 10; s += 2) {
    n++;
    const dg = pr.grade(s + 10) - pr.grade(s - 10), R = 20 / Math.max(1e-6, Math.abs(dg)), gr = Math.abs(pr.grade(s));
    minR = Math.min(minR, R);
    const k = Math.round(s / 50);
    if (R < R_MIN && !(bad.get(k)?.mag >= R_MIN / R)) bad.set(k, { s: Math.round(s), mag: R_MIN / R, info: `${dg > 0 ? 'sag' : 'crest'} radius ${Math.round(R)} m` });
    else if (gr > 0.09 && !bad.has(k)) bad.set(k, { s: Math.round(s), mag: gr * 10, info: `grade ${(gr * 100).toFixed(1)} %` }); // (Hercovka - Kobylisy really climbs 8-8.8 %)
  }
  const c = check('vertical-curves', n, [...bad.values()]);
  c.minRadius = Math.round(minR);
  return c;
}

// Points at arc lengths along a polyline (linear between its points), with its length.
function along(p) {
  const cum = [0];
  for (let i = 1; i < p.length; i++) cum.push(cum[i - 1] + Math.hypot(p[i][0] - p[i - 1][0], p[i][1] - p[i - 1][1]));
  const L = cum[cum.length - 1];
  let j = 0;
  const at = (s) => {
    s = Math.max(0, Math.min(L, s));
    if (s < cum[j]) j = 0;
    while (j < p.length - 2 && cum[j + 1] < s) j++;
    const t = (s - cum[j]) / (cum[j + 1] - cum[j] || 1e-9);
    return [p[j][0] + (p[j + 1][0] - p[j][0]) * t, p[j][1] + (p[j + 1][1] - p[j][1]) * t];
  };
  return { L, at };
}

// The track in plan (#204): the radius over 5 m, the circle through a point and the farthest points within 2.5 m
// either side, at every point of the line's path, its opposite path and every track as the build drew them (its
// points lie on the fitted curves; a circle through points interpolated on the game's 1.5 m resample read a 19 m
// curve as 17.4 m: a 1 m chord sags 7 mm inside it). Flagged under 18 m (data/truth.json trackGeometry
// `min-radius-network`, maintainer: nothing under 18 m); 18-20 m are exceptions
// (`min-radius-passenger`), listed in `exceptions`. tools/track_curve.py holds 20 m within the points' accuracy
// class and 18 m past it. Places per 10 m of each line, counted per class (our, opposite, the track's source).
// (both radii read from data/truth.json, as tools/track_curve.py reads them: #224)
const SLACK = 0.995, HALF = 2.5;
function circleRadius(a, b, c) {
  const ab = Math.hypot(b[0] - a[0], b[1] - a[1]), bc = Math.hypot(c[0] - b[0], c[1] - b[1]), ca = Math.hypot(a[0] - c[0], a[1] - c[1]);
  const area2 = Math.abs((b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0]));
  return area2 > 1e-9 ? Math.min(1e6, (ab * bc * ca) / (2 * area2)) : 1e6;
}
export function trackRadius(g, MIN_RADIUS, EXCEPTION_RADIUS) {
  const d = g.data, lines = [['our', d.path], ['opposite', d.pathBack], ...(d.tracks || []).map((t) => [t.src || 'osm', t.p])];
  const bad = new Map(), near = new Map(), kinds = {}, nearKinds = {};
  let n = 0, minR = Infinity;
  lines.forEach(([kind, p], li) => {
    if (!p || p.length < 3) return;
    const cum = [0];
    for (let i = 1; i < p.length; i++) cum.push(cum[i - 1] + Math.hypot(p[i][0] - p[i - 1][0], p[i][1] - p[i - 1][1]));
    const L = cum[cum.length - 1];
    let j0 = 0, j1 = 0;
    for (let i = 0; i < p.length; i++) {
      if (cum[i] < HALF || cum[i] > L - HALF) continue;
      while (cum[i] - cum[j0] > HALF + 1e-9) j0++;
      j1 = Math.max(j1, i);
      while (j1 < p.length - 1 && cum[j1 + 1] - cum[i] <= HALF + 1e-9) j1++;
      if (cum[i] - cum[j0] < 0.6 * HALF || cum[j1] - cum[i] < 0.6 * HALF) continue; // (points far apart: a straight)
      const R = circleRadius(p[j0], p[i], p[j1]);
      n++;
      minR = Math.min(minR, R);
      const k = `${li}:${Math.round(cum[i] / 10)}`, map = R < MIN_RADIUS * SLACK ? bad : R < EXCEPTION_RADIUS * SLACK ? near : null;
      if (map && !(map.get(k)?.mag >= MIN_RADIUS / R))
        map.set(k, { kind, x: p[i][0], y: p[i][1], ...(kind === 'our' || kind === 'opposite' ? { s: Math.round(cum[i]) } : {}), mag: MIN_RADIUS / R, info: `${kind} track radius ${R.toFixed(1)} m over 5 m` });
    }
  });
  for (const k of near.keys()) if (bad.has(k)) near.delete(k);
  for (const b of bad.values()) kinds[b.kind] = (kinds[b.kind] || 0) + 1;
  for (const b of near.values()) nearKinds[b.kind] = (nearKinds[b.kind] || 0) + 1;
  const c = check('track-radius', n, [...bad.values()]);
  c.kinds = kinds;
  c.minRadius = Math.round(minR * 10) / 10;
  const e = check('track-radius-exceptions', n, [...near.values()]);
  c.exceptions = { count: e.count, kinds: nearKinds, places: e.places };
  return c;
}

// Curves drawn in steps (#358): trackRadius flags under 18 m and trackJoins looks only where chains end, so a curve of 250 m
// made of 17 m straights and 5 degree bends over 5 m passed both. Along our route and the opposite one: a place whose
// radius over 5 m is under a third of the radius over 25 m around it, on a curve under 1500 m. Per 10 m of route.
// Not in a reverse curve: where the two halves of the 25 m bend opposite ways, it reads as a wide curve over 25 m, its
// bends cancelling; it is one where the bend over 5 m is no tighter than the tighter half, the curvature passing through
// zero between them (#368: Královský letohrádek, line 23, a 65 m bend into a 20 m one the other way read 396 m in a
// 1221 m curve; the maintainer: such curves in opposite directions are kept). A kink between them is
// tighter than both (Čechovo náměstí, line 22: 44 m over 5 m between halves of 125 and 250 m) and stays flagged.
const STEP_SHORT = 2.5, STEP_LONG = 12.5, STEP_RATIO = 3, STEP_CURVE = 1500;
const turn = (a, b, c) => Math.sign((b[0] - a[0]) * (c[1] - b[1]) - (b[1] - a[1]) * (c[0] - b[0]));
export function steppedCurves(g) {
  const d = g.data, bad = new Map();
  let n = 0;
  [['our', d.path], ['opposite', d.pathBack]].forEach(([kind, p]) => {
    if (!p || p.length < 3) return;
    const { L, at } = along(p);
    for (let s = STEP_LONG; s < L - STEP_LONG; s += 2) {
      const R5 = circleRadius(at(s - STEP_SHORT), at(s), at(s + STEP_SHORT)), R25 = circleRadius(at(s - STEP_LONG), at(s), at(s + STEP_LONG));
      n++;
      if (R25 >= STEP_CURVE || R5 * STEP_RATIO >= R25) continue;
      const h = STEP_LONG / 2, a0 = at(s - STEP_LONG), a1 = at(s - h), b1 = at(s + h), b0 = at(s + STEP_LONG), m = at(s);
      if (turn(a0, a1, m) * turn(m, b1, b0) < 0 && R5 >= Math.min(circleRadius(a0, a1, m), circleRadius(m, b1, b0))) continue;
      const k = `${kind}:${Math.round(s / 10)}`, [x, y] = at(s), mag = R25 / R5;
      if (!(bad.get(k)?.mag >= mag)) bad.set(k, { kind, x, y, s: Math.round(s), mag, info: `${kind} track ${R5.toFixed(0)} m over 5 m in a ${R25.toFixed(0)} m curve` });
    }
  });
  return check('stepped-curves', n, [...bad.values()]);
}

// Where drawn tracks meet (#204): at every node where track chains end (a record or source joint, a switch, a
// crossing), the chains that continue each other (directions within 30°) are paired straightest first; a pair
// whose directions break by more than 1° is flagged, per class (joint: two ends, switch: three, crossing: four
// or more). The leg left over at a switch is the diverging track: its start angle against the through track is
// listed, not flagged (data/truth.json `switch-start`: most switches start tangentially, some abruptly). The
// direction at an end is the tangent of the parabola through the drawn track's first three points (a chord, or
// points between them, read a smooth 20 m curve as a 2-4° break). The bar stays 1° and the nodes are fixed
// (maintainer, 2026-11-03): 71 breaks on line 17 were the game's drawing (a three-point average and a 1.5 m resample
// at short pieces' ends). Where at least two drawn points lie within JOIN_REACH of the end, the tangent is the
// least-squares parabola's through them: three points whose first step was 0.17 m read a smooth 21 m curve's
// joint at a crossing as a 1.2° break (0.2° fitted over 2-3 m).
const JOIN_REACH = 2.0;

// Corners (#491): a vertex of the built track turning more than CORNER while its neighbours turn under CORNER_NEXT, its
// segments both at most CORNER_SEG (the build keeps every 1 m sample near a node, tools/track_curve.py KEEP). trackRadius
// leaves out 2.5 m at each end and reads a corner over its 5 m window as a gentle bend: a branch held tangent at a switch
// turned 4.5° in its first metre (line 9 s 15958) and neither saw it.
const CORNER = 1.5, CORNER_NEXT = 1.0, CORNER_SEG = 1.5;
export function trackCorners(g) {
  const d = g.data, lines = [['our', d.path], ['opposite', d.pathBack], ...(d.tracks || []).map((t) => [t.src || 'osm', t.smooth || t.p])];
  const bad = [], kinds = {};
  let n = 0;
  const turn = (a, b, c) => {
    const t = Math.atan2(c[1] - b[1], c[0] - b[0]) - Math.atan2(b[1] - a[1], b[0] - a[0]);
    return Math.abs(((t + 3 * Math.PI) % (2 * Math.PI)) - Math.PI) * 180 / Math.PI;
  };
  for (const [kind, p] of lines) {
    if (!p || p.length < 3) continue;
    const t = [0];
    for (let i = 1; i < p.length - 1; i++) t.push(turn(p[i - 1], p[i], p[i + 1]));
    t.push(0);
    const cum = [0];
    for (let i = 1; i < p.length; i++) cum.push(cum[i - 1] + Math.hypot(p[i][0] - p[i - 1][0], p[i][1] - p[i - 1][1]));
    for (let i = 1; i < p.length - 1; i++) {
      n++;
      if (t[i] <= CORNER || t[i - 1] >= CORNER_NEXT || t[i + 1] >= CORNER_NEXT) continue;
      if (cum[i] - cum[i - 1] > CORNER_SEG || cum[i + 1] - cum[i] > CORNER_SEG) continue;
      kinds[kind] = (kinds[kind] || 0) + 1;
      bad.push({ kind, x: p[i][0], y: p[i][1], ...(kind === 'our' || kind === 'opposite' ? { s: Math.round(cum[i]) } : {}), mag: t[i] / CORNER, info: `${kind} track turns ${t[i].toFixed(2)}° at one vertex` });
    }
  }
  const c = check('track-corners', n, bad);
  c.kinds = kinds;
  return c;
}

export function trackJoins(g) {
  const ends = [];
  for (const t of g.data.tracks || []) {
    const p = t.smooth || t.p;
    if (!p || p.length < 2) continue;
    const { L } = along(p);
    if (L < 0.5) continue;
    for (const fwd of [true, false]) {
      const q = fwd ? p : [...p].reverse(), p0 = q[0];
      let dx = q[1][0] - p0[0], dy = q[1][1] - p0[1];
      const near = [];
      for (let k = 1, c = 0; k < q.length; k++) {
        c += Math.hypot(q[k][0] - q[k - 1][0], q[k][1] - q[k - 1][1]);
        if (c > JOIN_REACH) break;
        near.push(q[k]);
      }
      if (near.length >= 2) {
        // y = a x + b x² through the end, least squares, in the frame of the chord to the farthest point
        const f = near[near.length - 1], cl = Math.hypot(f[0] - p0[0], f[1] - p0[1]), ux = (f[0] - p0[0]) / cl, uy = (f[1] - p0[1]) / cl;
        let x2 = 0, x3 = 0, x4 = 0, xy = 0, x2y = 0;
        for (const [qx, qy] of near) {
          const x = (qx - p0[0]) * ux + (qy - p0[1]) * uy, y = -(qx - p0[0]) * uy + (qy - p0[1]) * ux;
          x2 += x * x; x3 += x * x * x; x4 += x * x * x * x; xy += x * y; x2y += x * x * y;
        }
        const a = (xy * x4 - x2y * x3) / (x2 * x4 - x3 * x3 || 1e-12);
        dx = ux - a * uy;
        dy = uy + a * ux;
      } else if (q.length > 2) {
        const h1 = Math.hypot(dx, dy), h2 = Math.hypot(q[2][0] - q[1][0], q[2][1] - q[1][1]);
        if (h1 > 1e-6 && h2 > 1e-6) {
          const a = -(2 * h1 + h2) / (h1 * (h1 + h2)), b = (h1 + h2) / (h1 * h2), c = -h1 / (h2 * (h1 + h2));
          dx = a * p0[0] + b * q[1][0] + c * q[2][0];
          dy = a * p0[1] + b * q[1][1] + c * q[2][1];
        }
      }
      const l = Math.hypot(dx, dy) || 1;
      ends.push({ x: p0[0], y: p0[1], dx: dx / l, dy: dy / l, src: t.src || 'osm' });
    }
  }
  // ends at one node: within 5 cm (each chain ends at the node's position)
  const cell = new Map(), key = (x, y) => `${Math.round(x / 0.1)},${Math.round(y / 0.1)}`;
  ends.forEach((e, i) => { const k = key(e.x, e.y); if (!cell.has(k)) cell.set(k, []); cell.get(k).push(i); });
  const group = new Array(ends.length).fill(-1), groups = [];
  ends.forEach((e, i) => {
    if (group[i] >= 0) return;
    const gi = groups.length, members = [i];
    group[i] = gi;
    for (let m = 0; m < members.length; m++) {
      const a = ends[members[m]], kx = Math.round(a.x / 0.1), ky = Math.round(a.y / 0.1);
      for (let ox = -1; ox <= 1; ox++) for (let oy = -1; oy <= 1; oy++)
        for (const j of cell.get(`${kx + ox},${ky + oy}`) || [])
          if (group[j] < 0 && Math.hypot(ends[j].x - a.x, ends[j].y - a.y) <= 0.05) { group[j] = gi; members.push(j); }
    }
    groups.push(members);
  });
  const deg = (u, v) => (Math.acos(Math.max(-1, Math.min(1, u.dx * v.dx + u.dy * v.dy))) * 180) / Math.PI;
  const bad = [], diverging = [], kinds = {};
  let n = 0;
  for (const ms of groups) {
    if (ms.length < 2) continue;
    const pairs = [];
    for (let a = 0; a < ms.length; a++) for (let b = a + 1; b < ms.length; b++) {
      const u = ends[ms[a]], v = ends[ms[b]];
      const brk = deg(u, { dx: -v.dx, dy: -v.dy });
      if (brk < 30) pairs.push([brk, ms[a], ms[b]]);
    }
    pairs.sort((p, q) => p[0] - q[0]);
    const used = new Set(), through = [];
    for (const [brk, a, b] of pairs) if (!used.has(a) && !used.has(b)) { used.add(a); used.add(b); through.push([brk, a, b]); }
    const kind = ms.length === 2 ? 'joint' : ms.length === 3 ? 'switch' : 'crossing';
    for (const [brk, a, b] of through) {
      n++;
      if (brk > 1) {
        kinds[kind] = (kinds[kind] || 0) + 1;
        bad.push({ kind, x: ends[a].x, y: ends[a].y, mag: brk, info: `${kind}: the through track breaks ${brk.toFixed(1)}° (${ends[a].src}/${ends[b].src})` });
      }
    }
    if (through.length)
      for (const d of ms.filter((m) => !used.has(m))) {
        const e = ends[d], ang = Math.min(...through.flatMap(([, a, b]) => [deg(e, ends[a]), deg(e, ends[b])]));
        diverging.push({ x: Math.round(e.x), y: Math.round(e.y), deg: Math.round(ang * 10) / 10, src: e.src });
      }
  }
  const c = check('track-joins', n, bad);
  c.kinds = kinds;
  const angles = diverging.map((d) => d.deg).sort((a, b) => a - b), q = (f) => angles[Math.min(angles.length - 1, Math.floor(f * angles.length))];
  c.diverging = { n: angles.length, p50: q(0.5), p90: q(0.9), max: angles[angles.length - 1], places: diverging.sort((a, b) => b.deg - a.deg).slice(0, TOP) };
  return c;
}

// Overhead line: every span (or bracket arm) carries the contact wire from above, at least 0.6 m over
// it (wire 5.6 m above the rails), and the two ends of a span are level (within 0.5 m).
// In a junction's web (#1234, tools/overhead_webs.py) a rope holds the wires between its ends alone and the track beside
// it hangs from other ropes: there each track past the rope's ends is held by a hold of its own within HELD m along it.
const HELD = 12.5; // m: half the 25 m the rule leaves between two spans of a straight (tools/catenary.py)
const IN_AIR = 2;  // a support's third value in data/city.placement.json: a rope's end at a knot or a wire (tools/city_placement.py)

// what holds the wires: `at` { edge: [m, ...] }, `air` the places of the ropes' ends in the air
export function wireHolds(supports) {
  const at = new Map(), air = new Set();
  for (const [x, y, wall, spans] of supports || []) {
    if (wall === IN_AIR) air.add(`${x},${y}`);
    for (const [e, m] of spans) { if (!at.has(e)) at.set(e, []); at.get(e).push(m); }
  }
  return { at, air };
}

// whether a hold lies within `reach` m of (x, y) along a track there, over the nodes a tram goes on by; null: no track there
export function heldAlong(graph, at, x, y, reach = HELD) {
  const todo = [];
  for (let e = 0; e < graph.edgeCount; e++) {
    const p = graph.points(e), c = graph.lengths(e);
    let best = 0.3, m = null; // (m: the page finds the tracks a span crosses within 0.15 m, src/catenary.js)
    for (let k = 0; k < p.length - 1; k++) {
      const [ax, ay] = p[k], ex = p[k + 1][0] - ax, ey = p[k + 1][1] - ay, l2 = ex * ex + ey * ey;
      if (Math.abs(ax - x) > Math.abs(ex) + 1 || Math.abs(ay - y) > Math.abs(ey) + 1) continue;
      const t = l2 > 0 ? Math.max(0, Math.min(1, ((x - ax) * ex + (y - ay) * ey) / l2)) : 0, d = Math.hypot(ax + ex * t - x, ay + ey * t - y);
      if (d < best) { best = d; m = c[k] + (c[k + 1] - c[k]) * t; }
    }
    if (m !== null) todo.push([e, m, 1, reach], [e, m, -1, reach]);
  }
  if (!todo.length) return null;
  const seen = new Map();
  while (todo.length) {
    const [e, m, way, left] = todo.pop(), key = e * 2 + (way > 0 ? 1 : 0);
    if (seen.has(key) && seen.get(key) >= left) continue;
    seen.set(key, left);
    if ((at.get(e) || []).some((h) => (h - m) * way >= -1e-6 && Math.abs(h - m) <= left)) return true;
    const rest = left - (way > 0 ? graph.length[e] - m : m);
    if (rest > 0) for (const k of graph.next(key)) todo.push([k >> 1, k & 1 ? graph.length[k >> 1] : 0, k & 1 ? -1 : 1, rest]);
  }
  return false;
}

export async function catenarySpans(g) {
  const bad = [], graph = g.data?.trackGraph;
  const holds = graph ? wireHolds((await (await fetch('/data/city.placement.json')).json()).supports) : null;
  const web = (c) => holds && [c.L, c.R].some((a) => a && holds.air.has(`${a.x},${a.y}`));
  // (the tracks past a rope's ends with no hold of their own)
  const bare = (c) => c.tracksLat.filter((lat) => {
    if (c.L && c.R && (lat - c.L.sl) * (lat - c.R.sl) <= 0) return false;
    const p = g.route.offset(c.s, lat);
    return heldAlong(graph, holds.at, p.x, p.y) === false;
  }).length;
  let n = 0;
  for (const c of g.route.catenary || []) {
    if (!c.attach?.length) continue;
    n++;
    const wire = c.z + CONTACT_WIRE, low = Math.min(...c.attach), tilt = Math.max(...c.attach) - low;
    if (low < wire + 0.6) bad.push({ s: Math.round(c.s), mag: wire + 0.6 - low, info: `span ${(low - wire).toFixed(2)} m over the contact wire${low < wire ? ' (holds it from below)' : ''}` });
    else if (tilt > 0.5) bad.push({ s: Math.round(c.s), mag: tilt, info: `span ends ${tilt.toFixed(2)} m apart in height` });
    else if (web(c)) { const k = bare(c); if (k) bad.push({ s: Math.round(c.s), mag: k, info: `${k} track${k > 1 ? 's' : ''} beside a web's rope with no hold within ${HELD} m` }); }
    // (a track's hanger with no span or arm over it, #1138: a centre pole's arm reached one side only)
    else if (c.loose) bad.push({ s: Math.round(c.s), mag: c.loose, info: `${c.loose} track${c.loose > 1 ? 's' : ''} with no span or arm over the wire` });
  }
  return check('catenary-from-above', n, bad);
}

// Track axes of a double-track line at least 2.9 m apart (OSM sometimes draws them 2.1 m apart): every
// 2 m where the opposite track runs alongside ours the other way, 40 m or more from a switch.
function trackSpacing(g) {
  const r = g.route, b = g.backRoute, sw = (g.data.switches || []).map((w) => w.s ?? w), bad = new Map();
  let n = 0;
  if (!b) return check('tracks-apart', 0, []);
  // (interlaced track, under 1.8 m apart, and 40 m around it: a gauntlet, not two tracks too close)
  const gaunt = [];
  for (let s = 0; s < r.length; s += 2) { const p = r.at(s), q = b.nearest(p.x, p.y); if (q && q.d < 1.8) gaunt.push([s - 40, s + 40]); }
  for (let s = 0; s < r.length; s += 2) {
    const p = r.at(s), q = b.nearest(p.x, p.y);
    if (!q || q.d > 6 || q.d < 1.8 || gaunt.some(([a, c]) => s > a && s < c)) continue;
    const h = b.at(q.s);
    if (p.hx * h.hx + p.hy * h.hy > -0.97 || sw.some((w) => Math.abs(w - s) < 40)) continue;
    n++;
    const k = Math.round(s / 20);
    if (q.d < 2.9 && !(bad.get(k)?.mag >= 2.9 - q.d)) bad.set(k, { s: Math.round(s), x: p.x, y: p.y, mag: 2.9 - q.d, info: `tracks ${q.d.toFixed(2)} m apart` });
  }
  return check('tracks-apart', n, [...bad.values()]);
}

// Our track (both directions, as the game drives them) against the building footprints (OSM, data.buildings):
// a centre nearer than half a T3's width puts the car into the wall. The game lifts a building the route passes
// under (src/buildings.js buildLod2), so the meshes hide it; main's OSM track came within 0.71 m of a wall at Karlovy lázně (#20).
// Footprints with a passage (building:min_level) are not in the data. Places per 20 m.
function trackInBuildings(g) {
  const HALF = 1.25, CELL = 20, cells = new Map();
  for (const b of g.data.buildings || []) {
    const p = b.p;
    if (!p || p.length < 3) continue;
    let x0 = Infinity, y0 = Infinity, x1 = -Infinity, y1 = -Infinity;
    for (const [x, y] of p) { x0 = Math.min(x0, x); y0 = Math.min(y0, y); x1 = Math.max(x1, x); y1 = Math.max(y1, y); }
    for (let x = Math.floor((x0 - HALF) / CELL); x <= Math.floor((x1 + HALF) / CELL); x++)
      for (let y = Math.floor((y0 - HALF) / CELL); y <= Math.floor((y1 + HALF) / CELL); y++) {
        const k = `${x},${y}`;
        if (!cells.has(k)) cells.set(k, []);
        cells.get(k).push(p);
      }
  }
  const clearance = (x, y) => {   // distance to the nearest footprint edge, negative inside one
    let best = Infinity;
    for (const p of cells.get(`${Math.floor(x / CELL)},${Math.floor(y / CELL)}`) || []) {
      let inside = false, d = Infinity;
      for (let i = 0, j = p.length - 1; i < p.length; j = i++) {
        const [ax, ay] = p[j], [bx, by] = p[i], dx = bx - ax, dy = by - ay, l2 = dx * dx + dy * dy || 1e-9;
        const t = Math.max(0, Math.min(1, ((x - ax) * dx + (y - ay) * dy) / l2));
        d = Math.min(d, Math.hypot(x - ax - t * dx, y - ay - t * dy));
        if ((ay > y) !== (by > y) && x < ax + ((y - ay) * dx) / (dy || 1e-9)) inside = !inside;
      }
      best = Math.min(best, inside ? -d : d);
    }
    return best;
  };
  const bad = new Map();
  let n = 0;
  for (const [name, r] of [['our', g.route], ['opposite', g.backRoute]]) {
    if (!r) continue;
    for (let s = 0; s < r.length; s += 2) {
      const p = r.at(s), d = clearance(p.x, p.y);
      n++;
      const k = `${name}${Math.round(s / 20)}`;
      if (d < HALF && !(bad.get(k)?.mag >= HALF - d))
        bad.set(k, { s: Math.round(s), x: p.x, y: p.y, mag: HALF - d, info: `${name} track ${d < 0 ? 'inside a building' : `${d.toFixed(2)} m from a building`}` });
    }
  }
  return check('track-clear-of-buildings', n, [...bad.values()]);
}

// Car lanes and footways against the survey (DTM lines), the tracks and the platforms. Every lane
// and every junction connector a car may take, every 2 m (ground level only):
//   off       the lane centre on a sidewalk, island, platform, lawn, steps (not carriageway, parking,
//             tram bed or paving at road level)
//   trambed   on a separate tram bed (survey class "tram" within 1.6 m of a track): cars drive on the
//             tracks only where the track lies in the carriageway
//   stop      through a tram platform (ours or the opposite one, game.platforms, or a surveyed one)
//   kink      the lane turns more than 12° within 4 m where its road runs straight (< 4°)
//   doubled   another road's lane the same way within 2.2 m alongside (two lanes where one is)
// and every footway (walker path) 2 m step: on the carriageway for more than 6 m in a row (crossing a
// street is fine), as "walkroad". Places per 30 m; counts per kind in samples.
function laneQuality(g) {
  const tr = window.traffic, dtm = g.route.ground?.dtm, r = g.route, bk = g.backRoute;
  if (!tr) return check('lanes-realistic', 0, []);
  const CARR = new Set(['road', 'parking', 'tram']), OK_WALK = new Set(['sidewalk', 'island', 'median', 'platform', 'paved', 'cycle', 'stairs', 'green']);
  const trackD = (x, y) => Math.min(r.distance(x, y), bk ? bk.distance(x, y) : Infinity);
  const plats = (g.platforms || []).map((p) => ({ p, rt: p.rt }));
  const onPlatform = (x, y) => plats.some(({ p, rt }) => {
    const n = rt.nearest(x, y);
    if (!n || n.s < p.s0 || n.s > p.s1) return false;
    const q = rt.at(n.s), lat = q.hx * (y - q.y) - q.hy * (x - q.x);
    return lat * p.side > p.inner - 0.2 && lat * p.side < p.outer;
  });
  const kinds = {}, bad = new Map();
  let n = 0;
  const flag = (kind, x, y, info) => {
    kinds[kind] = (kinds[kind] || 0) + 1;
    const q = r.nearest(x, y), k = `${kind}${Math.round(x / 30)},${Math.round(y / 30)}`;
    if (!bad.has(k)) bad.set(k, { s: q ? Math.round(q.s) : null, x, y, mag: 1, kind, info: `${kind}: ${info}` });
    else bad.get(k).mag++;
  };
  // lane points in a grid for the doubled test
  const grid = new Map();
  for (const L of tr.laneList) {
    if (L.road.b || L.road.t) continue;
    for (let s = 0; s <= L.path.length; s += 2) {
      const p = L.path.at(s), k = Math.floor(p.x / 4) * 100003 + Math.floor(p.y / 4);
      if (!grid.has(k)) grid.set(k, []);
      grid.get(k).push([p.x, p.y, p.hx, p.hy, L]);
    }
  }
  const paths = [];
  for (const L of tr.laneList) {
    if (L.road.b || L.road.t) continue;
    paths.push({ path: L.path, lane: L, road: L.road });
    for (const b of tr.nextLanes(L)) { const c = tr.connector(L, b); if (c && !b.road.b && !b.road.t) paths.push({ path: c.path, conn: true }); }
  }
  for (const { path, lane, road, conn } of paths) {
    for (let s = 0; s <= path.length; s += 2) {
      const p = path.at(s);
      n++;
      const c = dtm ? dtm.classAt(p.x, p.y) : 'road';
      if (c && !CARR.has(c) && !(c === 'paved' || c === 'cycle')) flag('off', p.x, p.y, `lane on ${c}`);
      if (c === 'tram' && trackD(p.x, p.y) < 1.6) flag('trambed', p.x, p.y, 'lane on a separate tram bed');
      if (onPlatform(p.x, p.y) || c === 'platform') flag('stop', p.x, p.y, 'lane through a tram platform');
      // kinks along a lane (not connectors) where the road itself runs straight
      if (!conn && s >= 4 && s <= path.length - 4) {
        const a = path.at(s - 2), b = path.at(s + 2);
        const turn = Math.abs(Math.atan2(a.hx * b.hy - a.hy * b.hx, a.hx * b.hx + a.hy * b.hy));
        if (turn > 0.21) {
          // the road's own turn at the same place (its centre line, nearest point)
          let best = 0, bd = Infinity;
          for (let u = 0; u <= road.path.length; u += 2) { const o = road.path.at(u), d = Math.hypot(o.x - p.x, o.y - p.y); if (d < bd) { bd = d; best = u; } }
          const ra = road.path.at(Math.max(0, best - 2)), rb = road.path.at(Math.min(road.path.length, best + 2));
          const rt = Math.abs(Math.atan2(ra.hx * rb.hy - ra.hy * rb.hx, ra.hx * rb.hx + ra.hy * rb.hy));
          if (rt < 0.07) flag('kink', p.x, p.y, `lane turns ${(turn * 57.3).toFixed(0)}° in 4 m on a straight road`);
        }
      }
      if (lane) {
        const k0x = Math.floor(p.x / 4), k0y = Math.floor(p.y / 4);
        let dbl = false;
        for (let i = k0x - 1; i <= k0x + 1 && !dbl; i++) for (let j = k0y - 1; j <= k0y + 1 && !dbl; j++) {
          for (const [x, y, hx, hy, L2] of grid.get(i * 100003 + j) || []) {
            if (L2.road === road || hx * p.hx + hy * p.hy < 0.9) continue;
            if (Math.hypot(x - p.x, y - p.y) < 2.2) { dbl = true; break; }
          }
        }
        if (dbl) flag('doubled', p.x, p.y, 'another road\'s lane alongside, the same way');
      }
    }
  }
  // walkers on the carriageway
  if (dtm) for (const w of tr.walks) {
    // (not a crossing: the network's walks across a street, #683, wider than 6 m on most of the tram's streets)
    if (w.deck || w.cross) continue;
    let run = 0;
    for (let s = 0; s <= w.path.length; s += 2) {
      const p = w.path.at(s), c = dtm.classAt(p.x + p.hy * w.off, p.y - p.hx * w.off);
      run = c && CARR.has(c) ? run + 2 : 0;
      if (run === 8) flag('walkroad', p.x, p.y, `footway on the ${c} for over 6 m`);
    }
  }
  const out = check('lanes-realistic', n, [...bad.values()]);
  out.count = Object.values(kinds).reduce((a, b) => a + b, 0);
  out.samples = kinds;
  // per 500 m of the route and kind (where to look first)
  out.byArea = {};
  for (const b of bad.values()) { const k = Math.round((b.s ?? -500) / 500) * 500; (out.byArea[k] ||= {})[b.kind] = ((out.byArea[k] ||= {})[b.kind] || 0) + b.mag; }
  return out;
}

// traffic counts swing 20-30 % whenever trajectories change: the traffic run is repeated with these
// seeds and the counts averaged (each run's counts kept in "runs")
const SEEDS = [22, 7, 1234];

// Bridge models (Mosty 3D) cutting through what drives on them: an up-facing model surface 0.15-2.5 m
// over the track (every 2 m of our route) or over a road on a bridge (every vertex of the bridge
// ways cars use): the slab or parapet clips the tram or the car (A2: Nádraží Modřany overpass, both
// ends of Čechův most, Trojský most, Štefánikův most). Places per 20 m.
function deckClip(g, world) {
  const r = g.route, G = r.ground, prof = G?.profile;
  if (!G?.model?.size || !prof) return check('bridge-model-clear-of-deck', 0, []);
  // (what is drawn: a ray down from 2.5 m over the surface to 0.15 m over it, against the building
  // meshes, Mosty 3D bridges among them, after the tram's envelope is cut out of them)
  const meshes = [];
  world.traverse((o) => { if (o.isMesh && o.userData.building) meshes.push(o); });
  const rays = new DownRays(meshes);
  const bad = new Map();
  let n = 0;
  const test = (x, y, z, s, what) => {
    n++;
    const hit = rays.cast(x, z + 2.5, -y, 2.35)[0];
    if (!hit) return;
    const mag = hit.point.y - z, k = `${what}${Math.round(x / 20)},${Math.round(y / 20)}`;
    if (!(bad.get(k)?.mag >= mag)) bad.set(k, { s: Math.round(s), x, y, mag, info: `${what}: model ${mag.toFixed(2)} m over it` });
  };
  for (let s = 0; s < r.length; s += 2) { const p = r.at(s); test(p.x, p.y, prof.height(s), s, 'track'); }
  for (const rd of g.data.roads) {
    if (!rd.b || !rd.c) continue;
    const hf = G.way(rd.way || rd.p, true);
    for (const [x, y] of rd.p) { const q = r.nearest(x, y); test(x, y, hf(x, y), q ? q.s : -1, 'road'); }
  }
  return check('bridge-model-clear-of-deck', n, [...bad.values()]);
}

// Tile parapets share the survey's wall class. The cap is two triangles (p,q,q' and p,q',p') sharing
// a diagonal, with a horizontal edge PARAPET_T wide at each end (tools/tile_decks.py parapet_tris).
// A surveyed wall may have one such edge too. Match the pair in world mm: a tile boundary can split it.
function parapetCaps(meshes) {
  const edges = new Map(), caps = new Map();
  for (const m of meshes) {
    if (m.userData.part !== 'decks') continue;
    const pos = m.geometry.attributes.position; // (unindexed, local metres, src/tileObjects.js)
    const point = (i) => new THREE.Vector3().fromBufferAttribute(pos, i).applyMatrix4(m.matrixWorld);
    const key = (v) => v.toArray().map((x) => Math.round(x * 1000)).join(',');
    const faces = new Set();
    caps.set(m, faces);
    for (const [lo, hi, kind] of m.userData.surfaceRanges || []) {
      if (kind !== 'wall') continue;
      for (let f = lo; f < hi; f++) {
        const a = point(3 * f), b = point(3 * f + 1), c = point(3 * f + 2);
        for (const first of [true, false]) {
          const end = first ? b : a;
          if (end.y !== c.y || Math.abs(end.distanceTo(c) - 0.3) > 0.001) continue;
          const k = key(a) + '/' + key(first ? c : b), other = edges.get(k);
          if (other && first !== other.first) { faces.add(f); other.faces.add(other.f); }
          else edges.set(k, { faces, f, first });
        }
      }
    }
  }
  return (h) => caps.get(h.object)?.has(h.faceIndex);
}

// Our bridges' decks as drawn (#549): every 2 m inside each span of our route, every metre across the deck (4 m past
// both tracks), cast down from over the rails. Two ways the deck is broken: the ground under it (the terrain, the
// level-0 survey, the OSM roads) above its underside (the bed less UNDER_DECK m) more than 8 m inside the span, and the
// deck's own survey (level 1+) more than OVER_RAILS m over the rail heads: line 37's Krejcárek viaduct, "terrain spikes
// above bridge deck", was the survey's tram areas along the deck's edge rising to the parapet's top. Counted per
// triangle; places per span and 10 m, the highest.
const UNDER_DECK = 1.0, OVER_RAILS = 0.3;
export function groundUnderDecks(g, world) {
  const r = g.route, pr = r.ground?.profile;
  if (!pr) return check('deck-surfaces', 0, []);
  const meshes = [];
  world.traverse((m) => { if (m.isMesh && ['ground', 'terrain', 'dtm', 'road'].includes(m.userData.surface)) meshes.push(m); });
  const rays = new DownRays(meshes), levelOf = (h) => (h.object.userData.surface === 'dtm' ? surveyOf(h)?.[1] ?? 0 : 0);
  // (DownRays has updated the meshes' world matrices. The line's own parapets have no survey area.)
  const cap = parapetCaps(meshes);
  const parapet = (h) => h.object.userData.surface === 'dtm' && (!surveyOf(h) || cap(h));
  const bad = new Map(), spans = [], tris = { ground: new Set(), deck: new Set() };
  let n = 0;
  for (const [a, b] of pr.bridges) {
    const span = { s0: Math.round(a), s1: Math.round(b), samples: 0, ground: { over: 0, tris: 0, max: 0 }, deck: { over: 0, tris: 0, max: 0 }, kinds: {} };
    const seen = new Set();
    const ends = [a, b, ...(pr.ramps || []).flat().filter((v) => v > a && v < b)];
    const inDeck = (s) => ends.every((e) => Math.abs(s - e) > 8);
    const count = (what, hit, mag, s, l, p, kind) => {
      const c = span[what], id = `${hit.object.uuid}:${hit.faceIndex}`;
      c.over++;
      if (!seen.has(id)) { seen.add(id); c.tris++; span.kinds[`${what}: ${kind}`] = (span.kinds[`${what}: ${kind}`] || 0) + 1; }
      tris[what].add(id);
      c.max = Math.max(c.max, Math.round(mag * 100) / 100);
      const key = `${span.s0}:${Math.round(s / 10)}`;
      if (!(bad.get(key)?.mag >= mag)) bad.set(key, { s: Math.round(s), x: p.x, y: p.y, mag, info: `${kind} ${mag.toFixed(2)} m ${what === 'deck' ? 'over the rail heads' : "over the deck's underside"}, ${l} m across` });
    };
    for (let s = Math.ceil(a / 2) * 2; s <= b; s += 2) {
      if (pr.onRamp?.(s)) continue; // (a walled ramp up to the bridge: the ground at the rails is right there, #549)
      const o = pr.backOff?.[Math.round(s / pr.step)], off = Math.abs(o) > 0.5 ? o : 0;
      for (let l = Math.min(0, off) - 4; l <= Math.max(0, off) + 4; l += 1) {
        const p = r.offset(s, l), zt = pr.heightAt(s, l), zu = zt - pr.lift(s) - UNDER_DECK;
        const hits = rays.cast(p.x, zt + 3, -p.y, 60);
        n++; span.samples++;
        const kind = (h) => (h.object.userData.surface === 'dtm' ? `survey ${surveyOf(h)?.[0] ?? '?'}` : h.object.userData.surface);
        const deck = hits.find((h) => !parapet(h) && levelOf(h) > 0), ground = hits.find((h) => !parapet(h) && levelOf(h) === 0);
        if (deck && deck.point.y - zt > OVER_RAILS) count('deck', deck, deck.point.y - zt, s, l, p, kind(deck));
        // (the ground meets the deck at the abutments: counted more than 8 m inside the deck, as Profile.overBridge; a ramp's
        // end on the span is an abutment too, the deck beginning there, #594: line 17 s 4136, 7372, 14730, line 37 s 3036)
        if (ground && ground.point.y > zu && inDeck(s)) count('ground', ground, ground.point.y - zu, s, l, p, kind(ground));
      }
    }
    // (the parapets flushDtm drew from the survey on a flat deck, metres per side: what of the deck's edge they cover)
    const dtm = r.ground?.dtm;
    span.flat = !!dtm?.flatDeck?.((a + b) / 2);
    span.parapet = { left: 0, right: 0 };
    for (const w of dtm?.parapets || []) {
      if (w.s < a || w.s > b) continue;
      const q = r.at(w.s), l = (w.p[1] - q.y) * q.hx - (w.p[0] - q.x) * q.hy;
      span.parapet[l > 0 ? 'left' : 'right'] += Math.round(Math.hypot(w.q[0] - w.p[0], w.q[1] - w.p[1]));
    }
    spans.push(span);
  }
  return { ...check('deck-surfaces', n, [...bad.values()]), triangles: { ground: tris.ground.size, deck: tris.deck.size }, spans };
}

// A bridge's outline in the survey (class deck) drawn over a street the bridge carries (#13): every 2 m inside each span
// of our route, every metre across to OUTLINE_ACROSS m both ways, cast down from over the rails. Where the first surface
// on the structure is the outline and a street of the structure (any other class of it) lies within OUTLINE_BELOW m
// under it, the street is covered: on Trojský most the outline stood 0.02-0.5 m over the carriageway and the sidewalks
// in patches (line 17, the maintainer's notes of 2026-11-27). Counted per sample; places per span and 10 m, the highest.
// A deck's underside and sides (`slab`, tools/tile_decks.py) are no street: under the concrete of a tram deck's top
// beside an open track's strip (class deck too) the deck's own underside lay 1.02 m down, 29 places on line 17 and 49
// on line 37 (#733)
const OUTLINE_ACROSS = 20, OUTLINE_BELOW = 3, NO_STREET = new Set(['deck', 'slab']);
export function outlineOverStreets(g, world) {
  const r = g.route, pr = r.ground?.profile;
  if (!pr) return check('deck-outline-under-streets', 0, []);
  const meshes = [];
  world.traverse((m) => { if (m.isMesh && m.userData.surface === 'dtm') meshes.push(m); });
  const rays = new DownRays(meshes), bad = new Map();
  let n = 0;
  for (const [a, b] of pr.bridges) {
    for (let s = Math.ceil(a / 2) * 2; s <= b; s += 2) {
      for (let l = -OUTLINE_ACROSS; l <= OUTLINE_ACROSS; l += 1) {
        const p = r.offset(s, l), zt = pr.heightAt(s, l);
        const hits = rays.cast(p.x, zt + 3, -p.y, 8).filter((h) => surveyOf(h)?.[1] > 0);
        if (!hits.length) continue;
        n++;
        if (surveyOf(hits[0])[0] !== 'deck') continue;
        const street = hits.find((h) => !NO_STREET.has(surveyOf(h)[0]) && hits[0].point.y - h.point.y < OUTLINE_BELOW);
        if (!street) continue;
        const mag = hits[0].point.y - street.point.y, key = `${Math.round(a)}:${Math.round(s / 10)}`;
        if (!(bad.get(key)?.mag >= mag)) bad.set(key, { s, x: p.x, y: p.y, mag, n: 0, info: `the outline ${mag.toFixed(2)} m over the ${surveyOf(street)[0]}, ${l} m across` });
        bad.get(key).n++;
      }
    }
  }
  const out = check('deck-outline-under-streets', n, [...bad.values()]);
  // (and what src/groundDraw.js drew and cut of the outlines, m2 in plan)
  return { ...out, samples: [...bad.values()].reduce((t, v) => t + v.n, 0), outline: r.ground.dtm?.outline ?? null };
}

// The contact wire under structures (#71, src/wire.js): the places where a structure stands lower over a drawn track than
// a collector reaches (the wire is left at its normal height there and the model cut for the collector): the model or
// the track's height is off. `drops`: the places where the wire comes down under a structure, with its height there.
// `lifts`: the places where a model's underside is lifted to the clearance (from, to over the rails; the clearance).
function wireUnderStructures(g) {
  const W = g.route.ground?.wire;
  if (!W) return check('wire-under-structures', 0, []);
  const bad = W.impossible.map((d) => ({ x: d.x, y: d.y, mag: d.under, info: `a structure ${d.under} m over the rails, lower than a collector reaches` }));
  return { ...check('wire-under-structures', W.drops.length + W.impossible.length, bad, (p) => -p.mag), drops: W.drops, lifts: W.lifts, undersides: W.undersides };
}

// Roads passing under our route (OSM maxheight, tools/clearances.py; the profile keeps them as floors):
// the track at least the clearance + 0.8 m over the road surface. Short by more than 0.1 m is listed.
function underpassClearance(g) {
  const prof = g.route.ground?.profile, cs = prof?.clearances || [];
  const bad = [];
  for (const c of cs) {
    const z = prof.height(c.s), short = c.need - z;
    if (short > 0.1) bad.push({ s: Math.round(c.s), x: c.x, y: c.y, mag: short, info: `${c.name || c.kind} ${c.mh} m (${c.src}): track ${(z - c.zr).toFixed(1)} m over the road, ${short.toFixed(1)} m short` });
  }
  return check('underpass-clearance', cs.length, bad);
}

// The maintainer's stop facts (data/truth.json `stops`) against the game's stop type: boarding across a car
// lane, a Vienna-type or street stop (`stop.vienna`, src/game.js _vienna), or at a kerb or island. A
// fact names a stop and a direction: towards a stop further on, from one behind, or "*" both; facts for
// other lines, unknown directions ("?", "centrum") and multi-platform stops are not counted. vienna-cycle
// (only the cycle strip raised, a classic kerb for cars) is listed but not counted: the detector's
// car-lane test does not decide it (#224).
function stopFacts(g, truth) {
  const facts = truth?.stops || [];
  const index = new Map(g.stops.map((st, i) => [st.name, i]));
  const ACROSS = new Set(['vienna', 'street']), KERB = new Set(['island', 'median', 'kerb']);
  const bad = [], listed = [];
  let of = 0;
  for (const f of facts) {
    const i = index.get(f.name);
    if (i === undefined) continue;
    const ahead = index.get(f.towards), behind = index.get(f.from);
    const ours = f.towards === '*' || (ahead !== undefined && ahead > i) || (behind !== undefined && behind < i);
    if (!ours) continue;
    const st = g.stops[i], p = g.route.at(st.target);
    const where = { stop: st.name, s: Math.round(st.target), x: p.x, y: p.y };
    if (f.type === 'vienna-cycle') { listed.push({ ...where, info: `vienna-cycle; game: ${st.vienna ? 'across a lane' : 'at a kerb'}` }); continue; }
    if (!ACROSS.has(f.type) && !KERB.has(f.type)) continue;
    of++;
    if (ACROSS.has(f.type) !== !!st.vienna) bad.push({ ...where, mag: 1, info: `fact ${f.type} (${f.source}); game: ${st.vienna ? 'across a lane' : 'at a kerb'}` });
  }
  return { ...check('stop-facts', of, bad), listed };
}

// data/truth.json, read once by the checks that score against its facts or take their limits from it (#224)
export async function loadTruth() {
  try { return await (await fetch('/data/truth.json', { cache: 'no-store' })).json(); } catch { return null; }
}
export function geometryFact(truth, id) {
  const f = truth?.trackGeometry?.facts?.find((x) => x.id === id);
  if (!f) throw new Error(`data/truth.json trackGeometry ${id} is missing`);
  return f.value;
}

export async function lint({ bot = false, traffic = false, save = true, seeds = SEEDS } = {}) {
  const g = window.game, world = window.world;
  if (!g || !world) throw new Error('start a shift first');
  // (the game frees the meshes' CPU copies after the GPU upload; the mesh checks need them: ?keepgeo)
  if (!/[?&](keepgeo|bot)\b/.test(location.search)) throw new Error('load the page with ?keepgeo (e.g. /?line=17&keepgeo)');
  const t0 = performance.now();
  const truth = await loadTruth();
  const trees = treesInBuildings(world);
  const checks = {
    consist: consistAtStops(g),
    stopFacts: stopFacts(g, truth),
    signalsInPlatforms: signalsInPlatforms(g),
    stopsAtSign: stopsAtSign(g),
    signalsBeforeSign: signalsBeforeSign(g),
    backPlatformCaps: backPlatformCaps(g),
    noOppositeStop: noOppositeStop(g),
    treeTrunks: trees.trunk,
    treeCrowns: trees.crown,
    treeOverWire: treesOverTram(world, g.route.ground),
    ...Object.fromEntries(Object.entries(treeDecisions(world)).map(([k, v]) => [`tree_${k}`, v])),
    bridges: bridgesWithoutDeck(g),
    tramEnvelope: mountedInEnvelope(g),
    gradeSeparated: crossingsOnBridges(g),
    bridgeLevels: levelsAtBridges(g),
    trackLevels: trackLevels(g),
    oncomingSteps: oncomingSteps(g),
    streetWaviness: streetWaviness(g),
    railSupport: railSupport(g, world),
    surveyOverTrack: surveyOverTrack(g),
    cantedRailVisibility: cantedRailVisibility(g, world),
    verticalCurves: verticalCurves(g, geometryFact(truth, 'vertical-radius-street')),
    steppedCurves: steppedCurves(g),
    catenary: await catenarySpans(g),
    trackSpacing: trackSpacing(g),
    trackRadius: trackRadius(g, geometryFact(truth, 'min-radius-network'), geometryFact(truth, 'min-radius-passenger')),
    trackJoins: trackJoins(g),
    trackCorners: trackCorners(g),
    trackInBuildings: trackInBuildings(g),
    lanes: laneQuality(g),
    deckClip: deckClip(g, world),
    groundUnderDecks: groundUnderDecks(g, world),
    outlineOverStreets: outlineOverStreets(g, world),
    wireUnderStructures: wireUnderStructures(g),
    underpassClearance: underpassClearance(g),
    groundDrawn: groundDrawn(g, world),
    groundHidden: groundHidden(g),
  };
  if (bot && g.route.ground?.dtm) {
    const r = await runStreetBot({ world, traffic: window.traffic, ground: g.route.ground, route: g.route });
    checks.streetBot = { rule: 'street-bot', count: r.findings.length, of: Math.round((r.stats.carKm + r.stats.walkKm) * 1000), samples: r.stats.samples, places: r.findings.slice(0, TOP).map((P) => ({ kind: P.kind, x: P.x, y: P.y, mag: P.mag, n: P.n, info: P.info })) };
  }
  let trafficStats;
  if (traffic) {
    // last: it starts a new shift from the first stop
    const runs = [];
    for (const seed of seeds) runs.push(await trafficRun({ seed }));
    for (const [k, c] of Object.entries(runs[0].checks)) {
      const counts = runs.map((r) => r.checks[k]?.count ?? 0);
      checks[k] = { ...c, count: Math.round(counts.reduce((x, y) => x + y, 0) / counts.length), runs: counts };
    }
    trafficStats = { ...runs[0].stats, seeds, finished: runs.every((r) => r.stats.finished) };
  }
  const report = { line: g.data.line, traffic: trafficStats, date: new Date().toISOString(), secs: Math.round((performance.now() - t0) / 100) / 10, checks };
  if (save) {
    try {
      const r = await fetch(`/report/line${g.data.line}.json`, { method: 'POST', body: JSON.stringify(report, null, 1) });
      report.saved = r.ok;
    } catch { report.saved = false; }
  }
  return report;
}
