// SPDX-License-Identifier: AGPL-3.0-or-later
// The timetable's routes over the city's track graph on the page (#32 step 3; docs/decisions/2026-11-29-city-data-model.md
// §2): data/city.routes.json (tools/graph_routes.py), each GTFS shape's route as the graph's edges [[edge, dir, from,
// to], ...] in metres along each edge from its first node, with its `status` ('covered' where the graph has the whole
// way). A tram's route is a shape's, or a run's shapes one after another (line 9 continuing as line 10).
//
// The world is drawn along one route of each line (the line file's `route`, made by tools/build_line.py from the same
// shapes), and what lies at `s` (signals, stops, heights, the drawing) is placed along that drawing until the city's
// world is drawn along any route (#31, #715). So a route from this file is driven where it runs along the drawn one: it
// takes the drawn route's `s` for its edges (`along`), and where it leaves the drawn route the reason is returned.
//
//   const rf = new RouteFile(json, graph);
//   const shapes = rf.shapesOf(data.route.path, data.line);   // the shapes the drawn route was made from
//   const r = rf.along(rf.edgesOf(shapes), data.route.path);  // { pieces } or { error }
//   new GraphRoute(graph, r.pieces);

// m: a route-file piece's ends and the drawn route's may differ by the files' rounding (0.01 m and 0.001 m)
const ROUND = 0.02;
// how many of the drawn route's edges a run's next shape may start after the last one's end (a join over the graph;
// none on the five lines: each next shape starts on the edge the last one ends on)
const MAX_GAP = 12;

export class RouteFile {
  // `json`: data/city.routes.json as read; `graph`: src/trackGraph.js TrackGraph it was matched over
  constructor(json, graph) {
    if (json.format !== 1) throw new Error(`data/city.routes.json is of format ${json.format}, the page reads 1`);
    if (json.graph !== graph.build) throw new Error(`data/city.routes.json is of graph build ${json.graph}, data/city.graph.json is ${graph.build}: tools/rebuild.py's city phase`);
    this.graph = graph;
    this.file = json; // (as read: the page's matcher reads its frame, signs, depots and loops, src/dayRoutes.js, #1017)
    this.routes = json.routes;
    this.byShape = new Map(json.routes.map((r) => [r.shape, r]));
  }

  // the route of a GTFS shape, or null
  route(shape) { return this.byShape.get(shape) ?? null; }

  // A run's shapes as one list of edges, each next one continuing on the edge the last one ends on (tools/graph_routes.py
  // joined, its first case); `{ edges }`, or `{ error }` where a shape is not covered or the next does not continue.
  edgesOf(shapes) {
    let out = null;
    for (const id of shapes) {
      const r = this.route(id);
      if (!r) return { error: `no route of shape ${id} in data/city.routes.json` };
      if (r.status !== 'covered') return { error: `the route of shape ${id}: ${r.status}` };
      if (!out) { out = r.edges.map((p) => p.slice()); continue; }
      const [e, d, , t] = out[out.length - 1], [f, fd, u] = r.edges[0];
      if (!(f === e && fd === d && (u - t) * d >= -1.0)) return { error: `shape ${id} does not start where the run's last shape ends (edge ${e}, ${t} m): a join over the graph` };
      out[out.length - 1][3] = r.edges[0][3];
      out.push(...r.edges.slice(1).map((p) => p.slice()));
    }
    return out ? { edges: out } : { error: 'no shapes' };
  }

  // The shapes the drawn route (the line file's `route.path` or `.pathBack`) was made from: the first one starts it, each
  // next continues it on the edge the last ends on (or up to MAX_GAP edges on). Of the line's own routes (route `line`)
  // first, then any (a run goes on as another line). [] where they do not cover it.
  shapesOf(drawn, line) {
    const d = drawn.map((p) => key(p)), seqs = this.routes.map((r) => r.edges.map(key));
    const order = this.routes.map((r, i) => i).sort((a, b) => (this.routes[b].route === line) - (this.routes[a].route === line));
    const out = [];
    let i = 0;
    while (i < d.length) {
      let best = null;
      for (let j = out.length ? Math.max(i - 1, 0) : 0; j < Math.min(i + MAX_GAP, d.length) && !best; j++) {
        if (!out.length && j > 0) break;
        for (const k of order) {
          const s = seqs[k];
          if (!s.length || s[0] !== d[j] || j + s.length > d.length) continue;
          let n = 1;
          while (n < s.length && s[n] === d[j + n]) n++;
          if (n === s.length && (!best || s.length > best.n)) best = { k, j, n };
        }
      }
      if (!best) return [];
      out.push(this.routes[best.k].shape);
      i = best.j + best.n;
    }
    return out;
  }

  // A route's edges driven along the drawn route, the whole of it or a part (a run's first trip, a short turn): each
  // piece with the drawn route's `s` where both run over the same edges, the route's own metres along each edge; where it
  // starts or ends inside a drawn piece, its s there in proportion. `{ pieces: [[edge, dir, from, to, s0, s1], ...] }`,
  // or `{ error, at }` where the route leaves the drawn one (at: the drawn route's s there, or null).
  along(edges, drawn) {
    if (!edges.length) return { error: 'no edges', at: null };
    const [e0, d0, f0] = edges[0];
    const i0 = drawn.findIndex((p) => key(p) === key(edges[0]) && within(f0, p));
    if (i0 < 0) return { error: `its first edge ${e0} (${d0}) at ${f0} m is not on the drawn route`, at: null };
    const pieces = [], last = edges.length - 1;
    for (let k = 0; k <= last; k++) {
      const [e, d, from, to] = edges[k], p = drawn[i0 + k];
      if (!p) return { error: `it runs on past the drawn route's end, onto edge ${e} (${d})`, at: drawn[drawn.length - 1][5] };
      if (e !== p[0] || d !== p[1]) return { error: `it leaves the drawn route at its edge ${k}: ${e} (${d}), the drawn route's ${p[0]} (${p[1]})`, at: p[4] };
      // (inner pieces run edge end to edge end in both; the first and last may start and end inside the drawn piece)
      if ((k > 0 && Math.abs(from - p[2]) > ROUND) || (k < last && Math.abs(to - p[3]) > ROUND) || !within(to, p)) {
        return { error: `its edge ${e} runs ${from}-${to} m, the drawn route's ${p[2]}-${p[3]} m`, at: p[4] };
      }
      pieces.push([e, d, from, to, k === 0 ? sAt(p, from) : p[4], k === last ? sAt(p, to) : p[5]]);
    }
    return { pieces };
  }
}

const key = (p) => p[0] * 2 + (p[1] > 0 ? 1 : 0);
// x m along the edge within the drawn piece p's metres (to the files' rounding)
const within = (x, p) => x >= Math.min(p[2], p[3]) - ROUND && x <= Math.max(p[2], p[3]) + ROUND;
// the drawn route's s at x m along piece p's edge (its end's s exactly where x is its end, to the rounding)
function sAt(p, x) {
  if (Math.abs(x - p[2]) <= ROUND) return p[4];
  if (Math.abs(x - p[3]) <= ROUND) return p[5];
  return p[4] + (x - p[2]) * (p[5] - p[4]) / (p[3] - p[2]);
}

// The line's two routes from the route file (`path`, `pathBack`): { shapes, pieces, from: 'routes' }, or where the
// route file does not give the drawn route, the line file's own pieces with the reason (from: 'line', why), as the
// page logs a stand-in (window.game.track.routes, the F8 overlay's notes).
export function lineRoutes(rf, data) {
  const out = {};
  for (const k of ['path', 'pathBack']) {
    const drawn = data.route[k];
    if (!drawn?.length) continue;
    const shapes = rf.shapesOf(drawn, data.line);
    const e = shapes.length ? rf.edgesOf(shapes) : { error: 'no shapes of data/city.routes.json run along it' };
    const r = e.error ? e : rf.along(e.edges, drawn);
    out[k] = r.error ? { shapes, pieces: drawn, from: 'line', why: r.error } : { shapes, pieces: r.pieces, from: 'routes' };
  }
  return out;
}
