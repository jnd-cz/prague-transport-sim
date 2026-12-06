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
// (which tiles the line's world covers). Returns the track records, each with its edge's index (`e`).
export function cityTracks(graph, heights, beds, styles, lineTracks) {
  for (const [name, f] of [['heights', heights], ['beds', beds], ['styles', styles]]) {
    if (f.graph !== graph.build) throw new Error(`data/city.${name}.json: graph build ${f.graph}, the graph's ${graph.build}: python -P -E tools/rebuild.py`);
  }
  const tiles = new Set();
  for (const t of lineTracks) for (const [x, y] of t.p) tiles.add(tileOf(x, y));
  const E = graph.edges, out = [];
  for (let e = 0; e < E.xy.length; e++) {
    const p = points(E.xy[e]);
    if (!p.some(([x, y]) => tiles.has(tileOf(x, y)))) continue;
    const z = heights.z[e], t = { p, src: E.src[e], e };
    if (z?.length) t.zs = z.map((v) => v / 1000);
    if (styles.styles[e]?.length) t.styles = styles.styles[e];
    if (beds.bed[e]) t.bed = beds.bed[e];
    out.push(t);
  }
  return out;
}
