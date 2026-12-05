// SPDX-License-Identifier: AGPL-3.0-or-later
// The city's landmarks and its silhouette (#715 stage D step 4): one file, data/tiles/landmarks.bin (tools/city_landmarks.py
// --build), loaded at Start and kept. Every landmark of #610's rule over the whole city's 3D buildings within the haze's
// end of a track, less those the review says are gone, with the structures it says are landmarks; and the terrain's
// mean every 96 m over the city, drawn in the fog's colour so that a hill hides what stands behind it. Both are drawn in
// the pass past the far plane (src/landmarks.js), in squares (CHUNK m, SIL_CHUNK cells): the camera's frustum leaves out
// those behind it and past the haze's end. A page on data before the file draws its line's landmarks as before
// (src/buildings.js buildLod2).
// The file: b"TGTL", u32 version, u32 the header's bytes, the header (JSON: each landmark's ID, origin `o`, corners `nv`,
// triangles `nt`, middle `c`, height `h`, `base`; `q` the corners' unit; `sil` the silhouette's grid), then every
// landmark's corners (int16 x3), every landmark's triangles (uint16 x3, its own corners), the silhouette's heights
// (uint16, rows from the north; tools/tile_file.py).
import * as THREE from 'three';
import { FACADE_COLORS, ROOF_COLORS } from './buildings.js';

const MAGIC = 'TGTL', VERSION = 1;
const CHUNK = 1000; // m: the squares the landmarks are drawn in
const SIL_CHUNK = 32; // the silhouette's cells a side of one mesh (3 km)
// (the copy past the far plane has no texture: a facade's colour at about its tile's mean, src/landmarks.js textureMean)
const WALL_MEAN = 0.8;
const ROOF_FLAT = new THREE.Color('#77736d');

// The file read: { head, v: the corners, t: the triangles, sil: the silhouette's heights }
export function readLandmarks(buffer) {
  const b = new Uint8Array(buffer), dv = new DataView(buffer);
  if (String.fromCharCode(...b.subarray(0, 4)) !== MAGIC) throw new Error('data/tiles/landmarks.bin: not a tile file');
  const version = dv.getUint32(4, true), hlen = dv.getUint32(8, true);
  if (version !== VERSION) throw new Error(`data/tiles/landmarks.bin: version ${version}, the page reads ${VERSION}`);
  const head = JSON.parse(new TextDecoder().decode(b.subarray(12, 12 + hlen)));
  const nv = head.nv.reduce((a, n) => a + n, 0), nt = head.nt.reduce((a, n) => a + n, 0), off = 12 + hlen;
  return { head, v: new Int16Array(buffer, off, nv * 3), t: new Uint16Array(buffer, off + 6 * nv, nt * 3),
    sil: new Uint16Array(buffer, off + 6 * nv + 6 * nt, head.sil.w * head.sil.h) };
}

// a landmark's colours by its ID: the same each load
function hash(s) {
  let h = 2166136261;
  for (let i = 0; i < s.length; i++) h = Math.imul(h ^ s.charCodeAt(i), 16777619);
  return h >>> 0;
}

// The landmarks' meshes: a geometry a square, its triangles' corners (x, z, -y as the world's), flat normals and colours
// (a roof's or the facade's, as src/buildings.js colours them)
function landmarkGeometries(f) {
  const { head, v, t } = f, q = head.q, squares = new Map();
  let vo = 0, to = 0;
  for (let i = 0; i < head.ids.length; i++) {
    const key = `${Math.floor(head.c[2 * i] / CHUNK)},${Math.floor(head.c[2 * i + 1] / CHUNK)}`;
    if (!squares.has(key)) squares.set(key, { pos: [], nor: [], col: [] });
    const S = squares.get(key), ox = head.o[3 * i], oy = head.o[3 * i + 1], oz = head.o[3 * i + 2], r = hash(head.ids[i]);
    const facade = FACADE_COLORS[r % FACADE_COLORS.length], roofTile = ROOF_COLORS[(r >>> 8) % 3];
    const P = (k) => { const j = 3 * (vo + k); return [ox + v[j] * q, oy + v[j + 1] * q, oz + v[j + 2] * q]; };
    for (let k = 0; k < head.nt[i]; k++) {
      const j = 3 * (to + k), a = P(t[j]), b = P(t[j + 1]), c = P(t[j + 2]);
      let nx = (b[1] - a[1]) * (c[2] - a[2]) - (b[2] - a[2]) * (c[1] - a[1]);
      let ny = (b[2] - a[2]) * (c[0] - a[0]) - (b[0] - a[0]) * (c[2] - a[2]);
      let nz = (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0]);
      const l = Math.hypot(nx, ny, nz);
      if (l < 1e-9) continue;
      nx /= l; ny /= l; nz /= l;
      const roof = Math.abs(nz) > 0.3, col = roof ? (Math.abs(nz) > 0.97 ? ROOF_FLAT : roofTile) : facade, m = roof ? 1 : WALL_MEAN;
      for (const p of [a, b, c]) { S.pos.push(p[0], p[2], -p[1]); S.nor.push(nx, nz, -ny); S.col.push(col.r * m, col.g * m, col.b * m); }
    }
    vo += head.nv[i];
    to += head.nt[i];
  }
  return [...squares.values()].map((S) => {
    const g = new THREE.BufferGeometry();
    g.setAttribute('position', new THREE.Float32BufferAttribute(S.pos, 3));
    g.setAttribute('normal', new THREE.Float32BufferAttribute(S.nor, 3));
    g.setAttribute('color', new THREE.Float32BufferAttribute(S.col, 3));
    return g;
  });
}

// The silhouette's meshes: SIL_CHUNK x SIL_CHUNK cells each, a corner at each cell's middle, a cell of no terrain
// leaving out the triangles at it
function silhouetteGeometries(f) {
  const s = f.head.sil, z = f.sil, out = [];
  const at = (r, c) => (r < s.h && c < s.w ? z[r * s.w + c] : s.none);
  for (let r0 = 0; r0 < s.h - 1; r0 += SIL_CHUNK) {
    for (let c0 = 0; c0 < s.w - 1; c0 += SIL_CHUNK) {
      const nr = Math.min(SIL_CHUNK, s.h - 1 - r0) + 1, nc = Math.min(SIL_CHUNK, s.w - 1 - c0) + 1;
      const pos = new Float32Array(nr * nc * 3), idx = [];
      for (let i = 0; i < nr; i++) {
        for (let j = 0; j < nc; j++) {
          const h = at(r0 + i, c0 + j), k = 3 * (i * nc + j);
          pos[k] = s.x0 + (c0 + j + 0.5) * s.step;
          pos[k + 1] = h === s.none ? 0 : s.z0 + h * s.unit;
          pos[k + 2] = -(s.y0 - (r0 + i + 0.5) * s.step);
        }
      }
      for (let i = 0; i < nr - 1; i++) {
        for (let j = 0; j < nc - 1; j++) {
          const a = i * nc + j, b = a + 1, c = a + nc, d = c + 1;
          if ([a, b, c, d].some((k) => at(r0 + Math.floor(k / nc), c0 + (k % nc)) === s.none)) continue;
          idx.push(a, c, b, b, c, d);
        }
      }
      if (!idx.length) continue;
      const g = new THREE.BufferGeometry();
      g.setAttribute('position', new THREE.BufferAttribute(pos, 3));
      g.setIndex(idx);
      out.push(g);
    }
  }
  return out;
}

// The file as the pass past the far plane takes it: { geoms: the landmarks', occluders: the silhouette's, list: [x, y,
// height, base] a landmark, base: the ground the rule's "high" stands over, ids }, or null where the data has no file
export async function fetchLandmarks(load) {
  const r = await load.get('data/tiles/landmarks.bin');
  if (!r.ok) return null;
  const f = readLandmarks(await r.arrayBuffer()), h = f.head;
  return { geoms: landmarkGeometries(f), occluders: silhouetteGeometries(f), base: h.ground, ids: h.ids,
    list: h.ids.map((_, i) => [Math.round(h.c[2 * i]), Math.round(h.c[2 * i + 1]), Math.round(h.h[i]), Math.round(h.base[i])]) };
}
