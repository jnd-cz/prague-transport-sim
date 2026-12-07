// SPDX-License-Identifier: AGPL-3.0-or-later
// The rails of the city's track edges (#715, #31), as a line's world lays a track's (src/world.js, "track bed +
// rails"): two rail heads 0.72 m either side of the edge's line on its top of rail, leaning by the edge's cross level
// and cant, with their sides where the bed lies well under them (open ballast). The beds themselves are the tiles'
// ground (tools/city_tile.py), built on the same heights, lifts and lean (src/cityTracks.js).
import * as THREE from 'three';
import { RAIL_HEAD, BED_BELOW } from './heights.js';
import { ChunkedGeometry, addRibbon, addSide } from './worldMesh.js';

const HALF = 0.72;       // m: a rail's centre from the track's line
const SIDES_FROM = 0.03; // m: rails this far over their bed get their sides

// a per-edge list { step, unit, v } at s m along the edge
function along(L, s) {
  const n = L ? L.v.length : 0;
  if (!n) return 0;
  const f = Math.max(0, Math.min(n - 1.001, s / L.step)), i = Math.floor(f), u = f - i;
  return n < 2 ? L.v[0] * L.unit : (L.v[i] * (1 - u) + L.v[i + 1] * u) * L.unit;
}

// `tracks`: src/cityTracks.js records with their heights (`zs` every `step` m along `p`); a group named cityRails
export function buildCityRails(tracks, step) {
  const group = new THREE.Group();
  group.name = 'cityRails';
  // (rails: glossy when wet, roughness set by the weather; src/world.js railMat)
  const cg = new ChunkedGeometry(new THREE.MeshStandardMaterial({ color: 0xc4c7cc, metalness: 0.6, roughness: 0.4 }));
  let edges = 0;
  for (const t of tracks) {
    if (!t.zs || t.p.length < 2) continue;
    const n = t.zs.length, z = [], tilt = [], lift = [];
    let acc = 0;
    for (let i = 0; i < t.p.length; i++) {
      if (i) acc += Math.hypot(t.p[i][0] - t.p[i - 1][0], t.p[i][1] - t.p[i - 1][1]);
      const f = Math.min(n - 1, acc / step), i0 = Math.min(Math.floor(f), n - 1), a = t.zs[i0], b = t.zs[Math.min(i0 + 1, n - 1)];
      z.push(a + (b - a) * (f - i0));
      let c = 0;
      for (const L of t.lean || []) c += along(L, acc);
      tilt.push(-HALF * Math.max(-0.1, Math.min(0.1, c)) / 1.5);
      lift.push(along(t.lift, acc));
    }
    const sides = lift.some((v) => v > SIDES_FROM);
    for (const side of [1, -1]) {
      const zr = z.map((v, i) => v + side * tilt[i]);
      addRibbon(cg, t.p, 0.1, zr, RAIL_HEAD, null, side * HALF);
      if (sides) {
        for (const face of [-0.05, 0.05]) {
          addSide(cg, t.p, side * HALF + face, zr.map((v) => v + RAIL_HEAD), z.map((v, i) => v - lift[i] - BED_BELOW + tilt[i] * (side + face / HALF)));
        }
      }
    }
    edges++;
  }
  cg.build(group, 'rail');
  group.userData.edges = edges;
  return group;
}
