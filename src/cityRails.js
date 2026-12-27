// SPDX-License-Identifier: AGPL-3.0-or-later
// The rails of the city's track edges (#715, #31), as a line's world lays a track's (src/world.js, "track bed +
// rails"): two rails 0.72 m either side of the edge's line on its top of rail, leaning by the edge's cross level and
// cant, each a grooved rail's strip where it lies in its bed and a plain head with its sides where the bed lies well
// under it (src/railStrip.js). The beds themselves are the tiles' ground (tools/city_tile.py), built on the same
// heights, lifts and lean (src/cityTracks.js).
import * as THREE from 'three';
import { RAIL_HEAD, BED_BELOW } from './heights.js';
import { ChunkedGeometry } from './worldMesh.js';
import { addRail, railStripMaterial } from './railStrip.js';

const HALF = 0.72;       // m: a rail's centre from the track's line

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
  const cg = new ChunkedGeometry(railStripMaterial(), { uv: true });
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
    for (const side of [1, -1]) {
      addRail(cg, t.p, side, HALF, z.map((v, i) => v + side * tilt[i] + RAIL_HEAD), lift,
        (i, face) => z[i] - lift[i] - BED_BELOW + tilt[i] * (side + face / HALF));
    }
    edges++;
  }
  cg.build(group, 'rail');
  group.userData.edges = edges;
  return group;
}
