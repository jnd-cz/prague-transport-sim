// SPDX-License-Identifier: AGPL-3.0-or-later
// The line's tracks from the city (#715 stage D, step 8's first half; `?tracks=city`): each edge of the city's track
// graph that enters a tile the line's own tracks lie in, as a track record of the line file's shape ({ p, src, styles,
// bed, zs }), so the page draws rails and bed (src/world.js) on the heights the city's ground tiles were built with
// (data/city.heights.json, data/city.beds.json, data/city.styles.json: per edge, every `step` m from its first node).
// A line's own track records come from the line's build; a city tile's bed is the city's per-edge bed, up to 5 cm off
// the line's, and the line's rails lay under it (buriedRails 28 -> 98 on line 9, #715 2026-12-06).
const TILE = 500, ORIGIN = [-742806.0, -1043024.0]; // (tools/geo.py TILE, ORIGIN)

const tileOf = (x, y) => `${Math.floor((x + ORIGIN[0]) / TILE)},${Math.floor((y + ORIGIN[1]) / TILE)}`;

// an edge's points: mm, the first absolute and each next a step from the last (tools/track_graph.py)
function points(xy) {
  const out = [];
  let x = 0, y = 0;
  for (let i = 0; i < xy.length; i += 2) { x += xy[i]; y += xy[i + 1]; out.push([x / 1000, y / 1000]); }
  return out;
}

// graph: data/city.graph.json; heights, beds, styles: the city's per-edge files; lineTracks: the line file's tracks
// (which tiles the line's world covers); crossLevel, cant: data/city.crosslevel.json and data/city.cant.json, the
// rails' lean per edge (+ = the left rail lower as the edge is drawn). Returns the track records, each with its edge's
// index (`e`), its own `lift` and lean as a city tile's bed takes them (tools/city_tile.py track): src/world.js lays
// such a track by them, not by the drawn route's profile.
// `box` [x0, y0, x1, y1] in place of `lineTracks`: the edges with a point in it (review mode on the city's tiles,
// src/cityMain.js).
export function cityTracks(graph, heights, beds, styles, lineTracks, crossLevel, cant, box = null) {
  for (const [name, f] of [['heights', heights], ['beds', beds], ['styles', styles], ['crosslevel', crossLevel], ['cant', cant]]) {
    if (f.graph !== graph.build) throw new Error(`data/city.${name}.json: graph build ${f.graph}, the graph's ${graph.build}: python -P -E tools/rebuild.py`);
  }
  const tiles = new Set();
  for (const t of lineTracks || []) for (const [x, y] of t.p) tiles.add(tileOf(x, y));
  const within = box ? ([x, y]) => x >= box[0] && y >= box[1] && x <= box[2] && y <= box[3] : ([x, y]) => tiles.has(tileOf(x, y));
  const E = graph.edges, out = [];
  for (let e = 0; e < E.xy.length; e++) {
    const p = points(E.xy[e]);
    if (!p.some(within)) continue;
    const z = heights.z[e], t = { p, src: E.src[e], e };
    if (z?.length) t.zs = z.map((v) => v / 1000);
    if (styles.styles[e]?.length) t.styles = styles.styles[e];
    if (beds.bed[e]) t.bed = beds.bed[e];
    const L = styles.lift;
    if (L?.v[e]?.length) t.lift = { step: L.step, unit: L.unit, v: L.v[e] };
    t.lean = [[crossLevel, 'crossLevel'], [cant, 'cant']].filter(([f, k]) => f[k][e]).map(([f, k]) => ({ kind: k, step: f.step, unit: f.unit, v: f[k][e] }));
    out.push(t);
  }
  return out;
}
