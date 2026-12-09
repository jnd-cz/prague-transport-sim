// SPDX-License-Identifier: AGPL-3.0-or-later
// The overhead line: the contact wire over every track and its poles.
import * as THREE from 'three';
import { CONTACT_WIRE } from './models.js';
import { FootprintIndex, SegmentIndex } from './worldMesh.js';

// Overhead line: contact wire 5.34 m over top of rail of every track, lower under a structure and near one (ground.wire,
// src/wire.js, #71), hung from Prague-style cross-span wires.
// Each span is anchored on both sides of the street: on a pole at the kerb (between the
// carriageway and the sidewalk), or on a wall rosette where a building stands close to the
// track. Where one side has no place for an anchor (a square, a junction) a single pole with
// a bracket arm carries the wires. Poles are closer together on curves.
const DELTA_RISE = 0.45, DELTA_HALF = 1.0; // m: a delta's top over the contact wire, and its legs' ends fore and aft of it
// `supports`: the city's spans along the route ([{ s, side, wall, lat, x, y }], src/placementAlong.js supports, #1145) in
// place of the line's feature layer's; `draw` false: the city's tiles draw the overhead line (src/tileOverhead.js), and
// here only the spans the game hangs its signs from (route.catenary) and the kerb finder are made
export function buildCatenary(group, data, route, ground, trackDist, { supports = null, draw = true } = {}) {
  const wire = [], W = ground.wire;
  const wireAt = (x, y, zr) => (W ? W.over(x, y, zr) : CONTACT_WIRE);
  for (const t of draw ? data.tracks : []) {
    const line = t.smooth, z = t.z;
    // (a piece every second vertex, 3 m; every vertex where the wire is lower than normal, so that it follows the rails
    // closely under a structure)
    for (let i = 0; i < line.length - 1; ) {
      const hi = wireAt(line[i][0], line[i][1], z[i]);
      let j = Math.min(line.length - 1, i + 2), hj = wireAt(line[j][0], line[j][1], z[j]);
      if (j > i + 1 && (hi < CONTACT_WIRE - 0.01 || hj < CONTACT_WIRE - 0.01)) { j = i + 1; hj = wireAt(line[j][0], line[j][1], z[j]); }
      wire.push(new THREE.Vector3(line[i][0], z[i] + hi, -line[i][1]), new THREE.Vector3(line[j][0], z[j] + hj, -line[j][1]));
      i = j;
    }
  }
  // vehicle carriageways (poles stand outside them) and building footprints (rosettes)
  const roads = new SegmentIndex(12);
  for (const r of data.roads) if (!r.f && !r.b) roads.addLine(r.p, r.w - 0.6);
  const houses = new FootprintIndex(data.buildings.map((b) => b.p));
  // retaining walls (Geoportál's lines)
  const walls = new SegmentIndex(10);
  for (const w of data.geo?.walls || []) walls.addLine(w.p, 0.8);

  // find the anchor on one side (+1 left, -1 right) of route position s
  const pole = (s, side, lat) => { const p = route.offset(s, side * lat); return { wall: false, lat, sl: side * lat, x: p.x, y: p.y }; };
  const anchor = (s, side) => {
    if (ground.profile.onBridge(s)) return pole(s, side, 8.4); // on the bridge parapet
    for (let lat = 2.4; lat <= 22; lat += 0.4) {
      const o = route.offset(s, side * lat);
      if (houses.inside(o.x, o.y)) return lat <= 16 ? { wall: true, lat: lat - 0.1, sl: side * (lat - 0.1), x: o.x, y: o.y } : null;
      // a retaining wall: the pole stands at its foot
      if (walls.dist(o.x, o.y) < 0) return trackDist(o.x, o.y) > 2.2 ? pole(s, side, lat - 0.5) : null;
      if (trackDist(o.x, o.y) < 2.3 || roads.dist(o.x, o.y) < 0) continue;
      // first free spot beyond the tracks and the carriageway: the kerb
      // a facade just behind the sidewalk carries the span wire on a rosette instead
      for (let k = lat + 0.8; k <= Math.min(lat + 5.5, 16); k += 0.4) {
        const w = route.offset(s, side * k);
        if (houses.inside(w.x, w.y)) return { wall: true, lat: k - 0.1, sl: side * (k - 0.1), x: w.x, y: w.y };
      }
      const p = route.offset(s, side * (lat + 0.45));
      return { wall: false, lat: lat + 0.45, sl: side * (lat + 0.45), x: p.x, y: p.y };
    }
    return null;
  };
  // the supports the build stood by this rule (the feature layer's catenary_pole and wall_rosette, tools/catenary.py,
  // #14): each span's anchors by its route position, the bracket arms already chosen. The rule runs here only for a
  // line whose layer has none, and for kerbAt below (the signals and signs still mount at run time)
  const built = new Map();
  for (const o of supports || []) {
    if (!built.has(o.s)) built.set(o.s, { L: null, R: null });
    built.get(o.s)[o.side > 0 ? 'L' : 'R'] = { wall: o.wall, lat: o.lat, sl: Math.sign(o.side) * o.lat, x: o.x, y: o.y };
  }
  for (const kind of supports ? [] : ['catenary_pole', 'wall_rosette']) {
    for (const o of data.features?.of(kind) || []) {
      // (a support carrying further spans lists them in `also`, [[span, side, lat], ...]: one support at one place)
      for (const [span, side, lat] of [[o.span, o.side, o.lat], ...(o.also || [])]) {
        if (!built.has(span)) built.set(span, { L: null, R: null });
        built.get(span)[side > 0 ? 'L' : 'R'] = { wall: kind === 'wall_rosette', lat, sl: side * lat, x: o.x, y: o.y };
      }
    }
  }
  const stations = [];
  if (built.size) stations.push(...[...built.keys()].sort((a, b) => a - b));
  else {
    for (let s = 8; s <= route.length; ) {
      const R = route.radiusAt(s);
      stations.push(s);
      s += R < 50 ? 12 : R < 100 ? 18 : 25; // (tools/catenary.py stations: 25 on the straight since #277)
    }
  }
  const poles = [], rosettes = [];
  const m = new THREE.Matrix4();
  // for the game: span positions (signals and signs hang from them or sit on their poles) and a
  // kerb finder for anything else that must stand off the carriageway
  route.catenary = [];
  route.kerbAt = (s, side) => anchor(s, side);
  let under = 0;
  for (const s of stations) {
    const z = ground.profile.height(s);
    // (under a structure that the span, 6.74 m over the rails, or a pole's top would stand in, the wire hangs from the
    // structure: no span and no poles are drawn, and what hangs from the span there hangs under the structure, `under`
    // m over the rails, src/gameView.js, #71)
    const here = route.at(s), roof = W ? W.ceilings.lowest(here.x, here.y, z + 3.6, z + 7.2, 3) : null;
    if (roof !== null) under++;
    // tracks this span crosses: ours and any parallel one within 6 m (the opposite direction)
    const tracksLat = [0];
    for (let lat = -6; lat <= 6; lat += 0.25) {
      if (Math.abs(lat) < 2) continue;
      const o = route.offset(s, lat);
      if (trackDist(o.x, o.y) < 0.15 && !tracksLat.some((l) => Math.abs(l - lat) < 1.5)) tracksLat.push(lat);
    }
    let L = built.size ? built.get(s).L : anchor(s, 1), Rt = built.size ? built.get(s).R : anchor(s, -1);
    if (!L && !Rt) continue;
    // a far anchor across a wide street or square, with a close one on the other side: Prague
    // uses a bracket arm from the close pole instead of a long span
    const outer = (side) => (side > 0 ? Math.max(...tracksLat) : -Math.min(...tracksLat));
    if (L && Rt && !built.size) {
      const fl = L.lat - outer(1), fr = Rt.lat - outer(-1);
      if (fl > 9 && fr < 5 && !Rt.wall) L = null;
      else if (fr > 9 && fl < 5 && !L.wall) Rt = null;
    }
    // The span always hangs 6.74 m over the rails (0.4 under the pole top: 1.4 m over the contact wire), so
    // both ends are level and it carries the wire from above; a pole reaches from its foot up to
    // there however low it stands (164 of 692 spans on line 17 hung from poles on a lower street and
    // held the wire from below, up to 6 m). (deck = true: on a bridge the pole stands on the deck.)
    const top = () => z + 6.74;
    const span = [];
    if (L && Rt) span.push([L, Rt]);
    else {
      // bracket arm from the one anchor to just past the farthest track
      const a = L || Rt, side = L ? 1 : -1;
      if (a.lat > 9) continue; // too far for an arm
      const far = side > 0 ? Math.min(...tracksLat) - 0.8 : Math.max(...tracksLat) + 0.8;
      const e = route.offset(s, far);
      span.push([a, { wall: true, sl: far, x: e.x, y: e.y, end: true }]);
    }
    // (a centre pole, between the tracks: an arm outwards too, to as far past the farthest track on its outer side. The
    // span or the one arm ran inwards only, and the outer track's hanger hung from nothing: Trojský most's poles 147 05
    // to 07, alone, and line 17's 11 centre poles with a support across our track, #1138)
    for (const [a, side] of [[L, 1], [Rt, -1]]) {
      const back = side > 0 ? Math.max(...tracksLat) : Math.min(...tracksLat);
      if (!a || a.wall || (back - a.sl) * side <= 0) continue;
      const eb = route.offset(s, back + side * 0.8);
      span.push([a, { wall: true, sl: back + side * 0.8, x: eb.x, y: eb.y, end: true }]);
    }
    // (loose: the tracks no span or arm passes over, whose hangers would hang from nothing; the lint counts them)
    const over = (lat) => span.some(([a, b]) => (lat - a.sl) * (lat - b.sl) <= 0);
    const cat = { s, z, L, R: Rt, span: !!(L && Rt) || tracksLat.length > 0, tracksLat, attach: [], loose: tracksLat.filter((lat) => !over(lat)).length, under: roof === null ? null : roof - z };
    route.catenary.push(cat);
    if (roof !== null) continue;
    for (const a of [L, Rt]) {
      if (!a) continue;
      if (a.wall) rosettes.push([a.x, z + 6.74, a.y]);
      else {
        const zg = ground.at(a.x, a.y, true), h = Math.max(3, z + 7.14 - zg); // (the mesh is 7.4 m)
        m.makeScale(1, h / 7.4, 1).setPosition(a.x, zg + h / 2, -a.y);
        poles.push(m.clone());
      }
    }
    for (const [a, b] of span) {
      const za = top(a), zb = b.end ? za - 0.25 : top(b);
      cat.attach.push(za - 0.4, zb - 0.4); // (read by the lints: where the span hangs)
      wire.push(new THREE.Vector3(a.x, za - 0.4, -a.y), new THREE.Vector3(b.x, zb - 0.4, -b.y));
      // each contact wire under the span hangs on a delta: a hanger down from the span to the delta's top, DELTA_RISE m
      // over the wire, and two legs from there to the wire DELTA_HALF m fore and aft. (It was one dropper straight down
      // to 5.6 m over our rails: 0.26 m short of the wire, and more or less over a track standing at another height;
      // the maintainer, #71: "The top holding wire ends short of the power wire", and a delta in its place.)
      for (const lat of tracksLat) {
        if (span.length > 1 && (lat - a.sl) * (lat - b.sl) > 0) continue; // (the pole's outward arm carries it)
        const c = route.offset(s, lat);
        const t = (lat - a.sl) / (b.sl - a.sl || 1);
        const zs = za - 0.4 + (zb - za) * Math.max(0, Math.min(1, t));
        const on = (x, y) => { const zt = ground.trackAt ? ground.trackAt(x, y) : z; return zt + wireAt(x, y, zt); };
        const zw = on(c.x, c.y), tz = Math.min(zw + DELTA_RISE, (zs + zw) / 2);
        const apex = new THREE.Vector3(c.x, tz, -c.y);
        wire.push(new THREE.Vector3(c.x, zs, -c.y), apex);
        for (const k of [-1, 1]) {
          const ex = c.x + k * DELTA_HALF * here.hx, ey = c.y + k * DELTA_HALF * here.hy;
          wire.push(apex, new THREE.Vector3(ex, on(ex, ey), -ey));
        }
      }
    }
  }
  if (!draw) {
    console.log(`catenary: ${route.catenary.length} spans along the route from the city's supports, drawn by the tiles`);
    return;
  }
  const poleMesh = new THREE.InstancedMesh(new THREE.CylinderGeometry(0.12, 0.17, 7.4, 6), new THREE.MeshLambertMaterial({ color: 0x4b5a4f }), Math.max(1, poles.length));
  poles.forEach((pm, i) => poleMesh.setMatrixAt(i, pm));
  poleMesh.count = poles.length;
  const roseMesh = new THREE.InstancedMesh(new THREE.CylinderGeometry(0.16, 0.16, 0.12, 8).rotateX(Math.PI / 2), new THREE.MeshLambertMaterial({ color: 0x3a3a3a }), Math.max(1, rosettes.length));
  rosettes.forEach(([x, h, y], i) => { m.makeTranslation(x, h - 0.4, -y); roseMesh.setMatrixAt(i, m); });
  roseMesh.count = rosettes.length;
  const wg = new THREE.BufferGeometry().setFromPoints(wire);
  group.add(new THREE.LineSegments(wg, new THREE.LineBasicMaterial({ color: 0x222222 })), poleMesh, roseMesh);
  console.log(`catenary: ${poles.length} poles, ${rosettes.length} wall rosettes` + (under ? `, ${under} spans left out under a structure` : ''));
}
