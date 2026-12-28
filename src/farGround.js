// SPDX-License-Identifier: AGPL-3.0-or-later
// The city's far ground (#30 step 2, #715 stage D step 3): one file, data/tiles/far.bin (tools/city_ground.py
// far_file), loaded at Start and kept, with every tile's 20 m grid. The page makes a tile's far mesh from it
// (src/farMesh.js) for the tiles within the fog's reach, those of the city past the line's own ground too, and decodes
// no tile for it (src/groundFile.js GroundTiles). The file: b"TGTL", u32 version, u32 the header's bytes, the header
// (JSON: step, n, unit, none, the tiles' names, the styles' (class, draw name) pairs), then each tile's base height
// (float32), each tile's n*n heights in `unit` over its base (uint16, `none` off the ground), each tile's n*n styles
// (uint16), its grid row by row from the tile's south-west corner (tools/tile_file.py).
import { farMesh } from './farMesh.js';

const MAGIC = 'TGTL', VERSION = 1;

// A tile's name (e-1474_n-2096) as GroundTiles keys it ('-1474,-2096')
export function tileKey(name) {
  const m = /^e(-?\d+)_n(-?\d+)$/.exec(name);
  return m ? `${Number(m[1])},${Number(m[2])}` : null;
}

// The file read: { step, n, none, unit, styles, at: Map(key -> the tile's index), base, z, st }, or null where the build
// has none (a page on data before it: the worker makes the far ground from each tile, as before)
export function readFar(buffer) {
  const b = new Uint8Array(buffer), dv = new DataView(buffer);
  if (String.fromCharCode(...b.subarray(0, 4)) !== MAGIC) throw new Error('data/tiles/far.bin: not a tile file');
  const version = dv.getUint32(4, true), hlen = dv.getUint32(8, true);
  if (version !== VERSION) throw new Error(`data/tiles/far.bin: version ${version}, the page reads ${VERSION}`);
  const head = JSON.parse(new TextDecoder().decode(b.subarray(12, 12 + hlen)));
  const k = head.tiles.length, n2 = head.n * head.n, off = 12 + hlen;
  return {
    step: head.step, n: head.n, none: head.none, unit: head.unit, styles: head.styles, graph: head.graph,
    at: new Map(head.tiles.map((name, i) => [tileKey(name), i])),
    base: new Float32Array(buffer, off, k),
    z: new Uint16Array(buffer, off + 4 * k, k * n2),
    st: new Uint16Array(buffer, off + 4 * k + 2 * k * n2, k * n2),
  };
}

// `later(far)`: the file when it comes after the start (src/loading.js early); null till then
export async function fetchFar(load, later) {
  const read = async (r) => readFar(await r.arrayBuffer()), r = await load.early('data/tiles/far.bin', 'far', async (b) => later(await read(b)));
  return r && read(r);
}

// A tile's far mesh from the file: its grid's heights, its styles' colours and land classes (`styles`: the ground's,
// src/groundDraw.js groundStyles: [group, r, g, b, land class?] by class and draw name), or null where the file has no
// such tile
export function farTile(far, key, styles) {
  const i = far.at.get(key);
  if (i === undefined) return null;
  const n = far.n, n2 = n * n, z = new Float64Array(n2), C = new Float32Array(3 * n2), L = new Uint8Array(n2);
  const look = far.styles.map(([cls, d]) => styles[cls]?.[d] ?? styles[cls]?.[''] ?? null);
  for (let p = 0; p < n2; p++) {
    const zc = far.z[i * n2 + p];
    if (zc === far.none) { z[p] = NaN; continue; }
    z[p] = far.base[i] + zc * far.unit;
    const s = look[far.st[i * n2 + p]];
    C[3 * p] = s ? s[1] : 0.5; C[3 * p + 1] = s ? s[2] : 0.5; C[3 * p + 2] = s ? s[3] : 0.5;
    L[p] = (s && s[4]) || 0;
  }
  return farMesh(z, C, L, n, far.step);
}
