// SPDX-License-Identifier: AGPL-3.0-or-later
// A tile's `network` layer (tools/tile_network.py, #1189): the footway runs with their stations' heights and
// sidewalks, the road edges' heights and cross slope, the crossings (with the lanes they cross), doors, platforms'
// accesses and the lanes at Vienna-type stops (stopLanes: [stop, lane, cm from, cm to, cm right of the track's axis]; the lanes are
// data/city.lanes.json's, of build `header.lanes`). networkOf(buf, tile, index.layers.network)
// reads it from a tile's objects file (tools/tile_file.py) with no three.js, so a Worker's simulation can read it too;
// readNetwork(layer, tile, index.layers.network) takes src/tileObjects.js readObjects(buf).layer('network').
//
// runs: per run { edge, p0, points: [x, y, ...] m in the city frame, k0, z: [m, NaN none], sides: [left, right, ...]
// cm or null, on (the footway edge's `on`: 0 its own way, 1 a sidewalk tagged on the street, 2 the carriageway, 3 the
// survey's sidewalk along a street; null in a layer written before it), stand (its sides a stand-in, #1192) }; ways: per road edge's run { edge, k0, z, left, right } (m; the slopes as a rise a metre away from the
// line). A run's points are its edge's p0.. in the footway build `header.footways`; the stations its edge's k0.., every
// `step` m from its `a` (data/tiles.json layers.network).

export const NO_Z = -32768;
const MAGIC = 0x4c544754; // "TGTL"

function header(buf, from, bytes) {
  const v = new DataView(buf, from, bytes);
  if (v.getUint32(0, true) !== MAGIC || v.getUint32(4, true) !== 1) throw new Error('not a tile file of version 1');
  const n = v.getUint32(8, true);
  return { header: JSON.parse(new TextDecoder().decode(new Uint8Array(buf, from + 12, n))), at: from + 12 + n };
}

// The network layer of a tile's objects file, or null where it has none.
export function networkOf(buf, tile, network) {
  const f = header(buf, 0, buf.byteLength), s = f.header.sections.find(([name]) => name === 'network');
  return s ? readNetwork({ ...header(buf, f.at + s[1], s[2]), buf }, tile, network) : null;
}

// Tile slots are stable when unrelated lanes change numbering. Resolve before handing
// either sink any records. Older layers already name the city's lanes directly.
export function laneHeader(h, tile, network) {
  const map = tile?.network;
  if (h.laneKey === undefined && map?.laneKey === undefined) return h;
  if (tile?.name !== h.tile || !network?.lanes || map?.lanes !== network.lanes ||
      !h.laneKey || map.laneKey !== h.laneKey || network.roads !== h.roads || !Array.isArray(map.laneIds)) {
    throw new Error(`tile ${h.tile}: mismatched network lane table`);
  }
  const lane = (slot) => {
    const id = map.laneIds[slot];
    if (!Number.isSafeInteger(slot) || slot < 0 || !Number.isSafeInteger(id) || id < 0) {
      throw new Error(`tile ${h.tile}: invalid network lane slot ${slot}`);
    }
    return id;
  };
  const crossings = h.crossings.map((x) => [...x.slice(0, -1), x[x.length - 1].map(lane)]);
  const stopLanes = (h.stopLanes || []).map(([stop, i, ...rest]) => [stop, lane(i), ...rest]);
  return { ...h, lanes: map.lanes, crossings, stopLanes };
}

export function readNetwork(layer, tile, network) {
  const h = laneHeader(layer.header, tile, network), [nP, nZ, nS, nW] = h.counts;
  const xy = new Int32Array(layer.buf, layer.at, 2 * nP), a = new Int16Array(layer.buf, layer.at + 8 * nP, nZ + 2 * nS + 3 * nW);
  const [ox, oy, oz] = h.o;
  const z = (v) => (v === NO_Z ? NaN : v / 100 + oz);
  let ip = 0, iz = 0, is = nZ, iw = nZ + 2 * nS;
  const runs = h.runs.map(([edge, p0, np, k0, nk, side, on]) => {
    const points = new Float64Array(2 * np), zs = new Float64Array(nk);
    for (let i = 0; i < np; i++) { points[2 * i] = ox + xy[ip++] / 1000; points[2 * i + 1] = oy + xy[ip++] / 1000; }
    for (let i = 0; i < nk; i++) zs[i] = z(a[iz++]);
    let sides = null;
    if (side) { sides = a.subarray(is, is + 2 * nk); is += 2 * nk; }
    return { edge, p0, points, k0, z: zs, sides, on: on ?? null, stand: side === 2 };
  });
  const ways = h.ways.map(([edge, k0, nk]) => {
    const zs = new Float64Array(nk), left = new Float64Array(nk), right = new Float64Array(nk);
    for (let i = 0; i < nk; i++) { zs[i] = z(a[iw++]); left[i] = a[iw++] / 1000; right[i] = a[iw++] / 1000; }
    return { edge, k0, z: zs, left, right };
  });
  return { header: h, runs, ways, crossings: h.crossings, groups: h.groups, doors: h.doors, accesses: h.accesses,
    stopLanes: h.stopLanes || [] };
}
