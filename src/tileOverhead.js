// SPDX-License-Identifier: AGPL-3.0-or-later
// The overhead line on a tile (#31; the wire as a layer of the network is #1060): the contact wire over each piece of
// track, and the supports the build stood (the feature layer's catenary_pole and wall_rosette, tools/catenary.py): each
// span's two anchors with the span wire between them and a delta down to the contact wire, a bracket arm where a span
// has one anchor, as a line's world draws them (src/catenary.js), from the tile's own files alone:
// - the track's pieces (tools/tile_tracks.py): [edge, points, sides, m] with x, y, z per point;
// - the supports' records (tools/tile_features.py): `edge`, `span` (m along the edge), `side` (+1 left as the edge is
//   drawn), `lat` (m off the track), `also` [[edge, span, side, lat], ...] for the further spans a support carries, `gz`;
//   a catenary_node is an air node between a bridge's poles (#1174): no pole, the span from it, and its `ties`, the two
//   points the wire that holds it runs to.
// The wire hangs at the build's height where the tile's track points carry it (their `wire` value, tools/edge_wire.py,
// #1059: lower under a structure and near one), at its normal height on data without it. Where a structure stands in
// a span's or a pole's way over the track (the pieces' stretches under one, tools/tile_tracks.py: the build's test of
// src/catenary.js) the wire hangs from it, and no span or pole is drawn there; on data without them, where the wire
// runs LOW m or more under normal (which took every span on the wire's way back to normal too: 262 m round Slánská's
// bridge, #1145). Not here: the zig-zag.
// A span whose track point lies in another tile is drawn there; one with an anchor in another tile shows its one
// anchor's pole here and no arm.
import * as THREE from 'three';
import { CONTACT_WIRE } from './models.js';

const SPAN_OVER = 6.74;   // m over the rails a span hangs from (src/catenary.js)
const DELTA_RISE = 0.45, DELTA_HALF = 1.0;
const ARM_MAX = 9;        // m: a single anchor farther than this from its track carries no arm
const POLE_H = 7.4;       // m: the pole's mesh
const LOW = 0.3;          // m under its normal height: the wire there hangs from a structure
const RISE = 1.5;         // m: a pole on ground over its span's height carries the span this far over its foot (#1174)

let shared = null;
function materials() {
  return (shared ||= {
    wire: new THREE.LineBasicMaterial({ color: 0x222222 }),
    pole: new THREE.MeshLambertMaterial({ color: 0x4b5a4f }), poleGeo: new THREE.CylinderGeometry(0.12, 0.17, POLE_H, 6),
    rose: new THREE.MeshLambertMaterial({ color: 0x3a3a3a }), roseGeo: new THREE.CylinderGeometry(0.16, 0.16, 0.12, 8).rotateX(Math.PI / 2),
  });
}

// the tile's pieces as lines: [{ edge, m: [metres along the edge], p: [[x, y, z]], w: [the wire's height over the rail],
// under: [[from, to] m along the edge under a structure], null on data without them }]; `fields`: a point's values in their
// order (data/tiles.json layers.tracks.fields), `roofs` whether the pieces carry the stretches (layers.tracks.roofs)
export function pieces(header, A, fields = ['x', 'y', 'z', 'tilt', 'lift'], roofs = false) {
  const [ox, oy, oz] = header.o, out = [], n5 = fields.length, iw = fields.indexOf('wire');
  let v = 0;
  for (const [edge, n, , m0, under] of header.pieces) {
    const p = [], m = [], w = [];
    for (let i = 0; i < n; i++, v += n5) {
      p.push([ox + A[v], oy + A[v + 1], oz + A[v + 2]]);
      m.push(i ? m[i - 1] + Math.hypot(p[i][0] - p[i - 1][0], p[i][1] - p[i - 1][1]) : m0);
      w.push(iw < 0 ? CONTACT_WIRE : A[v + iw]);
    }
    out.push({ edge, m, p, w, under: roofs ? under || [] : null });
  }
  return out;
}

// the track's point at `m` m along an edge, in one of the tile's pieces: { x, y, z, hx, hy, wire, roof (whether a
// structure stands over it; undefined on data without the stretches) }, or null
export function trackAt(byEdge, edge, m) {
  for (const pc of byEdge.get(edge) || []) {
    const n = pc.m.length;
    if (m < pc.m[0] - 0.5 || m > pc.m[n - 1] + 0.5) continue;
    let i = 0;
    while (i < n - 2 && pc.m[i + 1] < m) i++;
    const a = pc.p[i], b = pc.p[i + 1], u = Math.max(0, Math.min(1, (m - pc.m[i]) / ((pc.m[i + 1] - pc.m[i]) || 1)));
    const l = Math.hypot(b[0] - a[0], b[1] - a[1]) || 1;
    const wire = pc.w ? pc.w[i] + (pc.w[i + 1] - pc.w[i]) * u : CONTACT_WIRE;
    const roof = pc.under ? pc.under.some(([f, t]) => m >= f && m <= t) : undefined;
    return { x: a[0] + (b[0] - a[0]) * u, y: a[1] + (b[1] - a[1]) * u, z: a[2] + (b[2] - a[2]) * u, hx: (b[0] - a[0]) / l, hy: (b[1] - a[1]) / l, wire, roof };
  }
  return null;
}

// The spans of the tile's supports: Map "edge:span" -> { edge, span, L, R } with an anchor { x, y, gz, wall, lat }
export function spans(supports) {
  const out = new Map();
  for (const o of supports) {
    for (const [edge, span, side, lat] of [[o.edge, o.span, o.side, o.lat], ...(o.also || [])]) {
      if (edge === undefined || span === undefined) continue;
      const key = `${edge}:${span}`;
      if (!out.has(key)) out.set(key, { edge, span, L: null, R: null });
      out.get(key)[side > 0 ? 'L' : 'R'] = { x: o.x, y: o.y, gz: o.gz ?? null, wall: o.kind === 'wall_rosette', lat,
        ...(o.kind === 'catenary_node' ? { air: true, ties: o.ties || [] } : {}) };
    }
  }
  return out;
}

// The height a span hangs from at a pole standing at `zg`: the span's own `top`, and on ground over it (a pole on a slope
// or a wall's top above its track, #1174: the build keeps the surveyed pole where it stands) RISE over the pole's foot,
// so that the span does not start inside the hill
export const anchorZ = (top, zg) => Math.max(top, zg + RISE);

// The tile's overhead line as meshes: `tracks` pieces(), `supports` the catenary_pole, wall_rosette and catenary_node
// records
export function buildOverhead(tracks, supports) {
  const M = materials(), wire = [], poles = new Map(), roses = [];
  const V = (x, z, y) => new THREE.Vector3(x, z, -y);
  for (const pc of tracks) {
    // (a piece every second point, about 4 m; every point where the wire is lower than normal, so that it follows the
    // rails closely under a structure: src/catenary.js)
    const w = pc.w || pc.p.map(() => CONTACT_WIRE);
    for (let i = 0; i < pc.p.length - 1;) {
      let j = Math.min(pc.p.length - 1, i + 2);
      if (j > i + 1 && (w[i] < CONTACT_WIRE - 0.01 || w[j] < CONTACT_WIRE - 0.01)) j = i + 1;
      const a = pc.p[i], b = pc.p[j];
      wire.push(V(a[0], a[2] + w[i], a[1]), V(b[0], b[2] + w[j], b[1]));
      i = j;
    }
  }
  const byEdge = new Map();
  for (const pc of tracks) { if (!byEdge.has(pc.edge)) byEdge.set(pc.edge, []); byEdge.get(pc.edge).push(pc); }
  let drawn = 0, arms = 0, elsewhere = 0, under = 0;
  // (a span over several tracks is recorded once a track, tools/catenary.py cross: one wire between its two anchors,
  // at the highest of its tracks' span heights, each track's delta hung from it; it was a wire a track, a few cm apart,
  // #1174)
  const live = [], pairTop = new Map(), strung = new Set(), tied = new Set(), rosed = new Set();
  for (const sp of spans(supports).values()) {
    const t = trackAt(byEdge, sp.edge, sp.span);
    if (!t) { elsewhere++; continue; }
    if (t.roof ?? t.wire < CONTACT_WIRE - LOW) { under++; continue; } // (under a structure: the wire hangs from it)
    const k = sp.L && sp.R ? [`${sp.L.x},${sp.L.y}`, `${sp.R.x},${sp.R.y}`].sort().join('|') : null, top = t.z + SPAN_OVER;
    if (k) pairTop.set(k, Math.max(pairTop.get(k) ?? -Infinity, top));
    live.push([sp, t, top, k]);
  }
  for (const [sp, t, own, pair] of live) {
    const top = pair ? pairTop.get(pair) : own, zw = t.z + t.wire;
    const hung = new Map(); // (each anchor's height: a pole's by anchorZ, a rosette's and an air node's the span's)
    for (const a of [sp.L, sp.R]) {
      if (!a) continue;
      if (a.wall) {
        const k = `${a.x},${a.y},${top}`;
        if (!rosed.has(k)) { rosed.add(k); roses.push([a.x, top, a.y]); }
        hung.set(a, top);
        continue;
      }
      if (a.air) {
        // (an air node: the wire that holds it, from the pole or node before it to the one after it, at the span's
        // height; once a node, however many spans it carries)
        hung.set(a, top);
        const k = `${a.x},${a.y}`;
        if (!tied.has(k)) { tied.add(k); for (const [x, y] of a.ties) wire.push(V(a.x, top, a.y), V(x, top, y)); }
        continue;
      }
      // (a pole from its foot to 0.4 m over the span, however low it stands; one pole a place, the tallest asked of it)
      const k = `${a.x},${a.y}`, zg = a.gz ?? t.z, z = anchorZ(top, zg);
      hung.set(a, z);
      poles.set(k, { x: a.x, y: a.y, zg, top: Math.max(poles.get(k)?.top ?? -Infinity, z + 0.4) });
    }
    let a = sp.L, b = sp.R;
    if (!a || !b) {
      // a bracket arm from the one anchor to 0.8 m past the track, on the anchor's level
      const one = a || b, side = a ? 1 : -1;
      if (one.lat > ARM_MAX) continue;
      const far = -side * 0.8;
      a = one;
      b = { x: t.x - t.hy * far, y: t.y + t.hx * far, end: true };
      arms++;
    }
    const za = hung.get(a) ?? top, zb = b.end ? za - 0.25 : hung.get(b) ?? top;
    if (!pair || !strung.has(pair)) { wire.push(V(a.x, za, a.y), V(b.x, zb, b.y)); if (pair) strung.add(pair); }
    // the delta under the span over this track: a hanger down to DELTA_RISE over the wire, two legs fore and aft
    const la = Math.hypot(t.x - a.x, t.y - a.y), lb = Math.hypot(t.x - b.x, t.y - b.y), u = la / ((la + lb) || 1);
    const zs = za + (zb - za) * u, tz = Math.min(zw + DELTA_RISE, (zs + zw) / 2), apex = V(t.x, tz, t.y);
    wire.push(V(t.x, zs, t.y), apex);
    for (const k of [-1, 1]) wire.push(apex, V(t.x + k * DELTA_HALF * t.hx, zw, t.y + k * DELTA_HALF * t.hy));
    drawn++;
  }
  const out = [];
  if (wire.length) {
    const lines = new THREE.LineSegments(new THREE.BufferGeometry().setFromPoints(wire), M.wire);
    lines.userData.own = true;
    out.push(lines);
  }
  const m = new THREE.Matrix4();
  if (poles.size) {
    const mesh = new THREE.InstancedMesh(M.poleGeo, M.pole, poles.size);
    [...poles.values()].forEach((p, i) => { const h = Math.max(3, p.top - p.zg); m.makeScale(1, h / POLE_H, 1).setPosition(p.x, p.zg + h / 2, -p.y); mesh.setMatrixAt(i, m); });
    out.push(mesh);
  }
  if (roses.length) {
    const mesh = new THREE.InstancedMesh(M.roseGeo, M.rose, roses.length);
    roses.forEach(([x, h, y], i) => { m.makeTranslation(x, h, -y); mesh.setMatrixAt(i, m); });
    out.push(mesh);
  }
  // (each mesh's sphere over what it draws, so that a tile's overhead behind the camera is not drawn)
  for (const o of out) { o.userData.part = 'catenary'; if (o.isInstancedMesh) o.computeBoundingSphere(); else o.geometry.computeBoundingSphere(); }
  return { meshes: out, spans: drawn, arms, poles: poles.size, rosettes: roses.length, elsewhere, under };
}
