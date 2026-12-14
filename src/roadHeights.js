// SPDX-License-Identifier: AGPL-3.0-or-later
// The road edges' heights and cross slope from the tiles' `network` layer (tools/tile_network.py roads, #1189; the
// decision record docs/decisions/2026-12-10-city-traffic.md §4): per road edge open to cars or buses (data/city.roads.json,
// the build the layer names), its line's height every `step` m from its `a` and at its `b`, and the rise a metre away
// from the line to its left and its right. A car on a lane stands on its edge's surface moved across: the line's height
// where the car's point comes nearest it, and the slope on its side times the distance (#1190). The tiles' objects
// (src/tileObjects.js) hand each tile's layer in as it is read and take it out as the tile is dropped. A point with no
// station of a held tile, one on a bridge or in a tunnel (the layer has no height there, NO_Z), one past the edge's ends
// or farther than ACROSS_MAX from its line answers NaN: the traffic reads the ground there (its lookups).

// m from a road's line within which its cross slope stands for the surface (the widest street's lanes and a car's half
// track; a point farther out, as on a path through a junction, reads the ground)
const ACROSS_MAX = 15;

export class RoadHeights {
  // `layer`: data/tiles.json's layers.network (its `step` and the roads' build its edges are of)
  constructor(layer) {
    this.step = layer.step;
    this.roads = layer.roads;
    this.edges = new Map(); // edge -> Map tile key -> [[k0, z, left, right], ...] (each run's first station, its arrays: an
    // edge that leaves a tile and comes back has two runs in it)
    this.byTile = new Map(); // tile key -> its edges
    this.reads = { layer: 0, ground: 0 }; // (what the points asked read: tools/test_road_heights.py)
    // the lanes at stops with no platform (the layer's stopLanes, tools/tile_network.py stop_lanes, #1260): lane (data/
    // city.lanes.json's index, of build `stopLanesOf`) -> [[stop, lane, cm from, cm to, cm right of the track's axis]];
    // the traffic holds the cars of a lane beside the tram behind a tram entering the stop (#1191)
    this.stopLane = new Map();
    this.stopsBy = new Map(); // tile key -> its records
    this.stopLanesOf = null;
  }

  // a tile's stop records (or a probe's, under a key of its own), replacing what that key held
  setStops(key, recs, lanes = this.stopLanesOf) {
    for (const r of this.stopsBy.get(key) || []) {
      const list = this.stopLane.get(r[1]).filter((x) => x !== r);
      if (list.length) this.stopLane.set(r[1], list); else this.stopLane.delete(r[1]);
    }
    this.stopsBy.delete(key);
    if (!recs || !recs.length) return;
    if (this.stopLanesOf !== null && lanes !== this.stopLanesOf) { console.warn(`tile ${key}: its stop lanes are of lanes ${lanes}, the others' ${this.stopLanesOf}`); return; }
    this.stopLanesOf = lanes;
    this.stopsBy.set(key, recs);
    for (const r of recs) { if (!this.stopLane.has(r[1])) this.stopLane.set(r[1], []); this.stopLane.get(r[1]).push(r); }
  }

  // a tile's layer (src/tileNetwork.js readNetwork), or null: the tile was dropped
  set(key, net) {
    for (const e of this.byTile.get(key) || []) {
      const runs = this.edges.get(e);
      runs.delete(key);
      if (!runs.size) this.edges.delete(e);
    }
    this.byTile.delete(key);
    this.setStops(key, net ? net.header.stopLanes : null, net ? net.header.lanes ?? null : undefined);
    if (!net) return;
    if (net.header.roads !== this.roads) { console.warn(`tile ${key}: its network layer is of roads ${net.header.roads}, the index's ${this.roads}`); return; }
    const list = new Set();
    for (const w of net.ways) {
      if (!this.edges.has(w.edge)) this.edges.set(w.edge, new Map());
      const runs = this.edges.get(w.edge);
      if (!runs.has(key)) runs.set(key, []);
      runs.get(key).push([w.k0, w.z, w.left, w.right]);
      list.add(w.edge);
    }
    this.byTile.set(key, list);
  }

  // edge e's station k from a held tile: [z, left, right] into `out` (false: none held)
  _station(runs, k, out) {
    for (const list of runs.values()) {
      for (const [k0, z, left, right] of list) {
        if (k < k0 || k >= k0 + z.length) continue;
        out[0] = z[k - k0]; out[1] = left[k - k0]; out[2] = right[k - k0];
        return true;
      }
    }
    return false;
  }

  // The surface of edge e (its line `path`: src/traffic.js Path, a to b) at (x, y): NaN where the layer has none
  height(e, path, x, y) {
    const runs = this.edges.get(e);
    if (!runs || nearOn(path, x, y, Q) || Math.abs(Q.d) > ACROSS_MAX) return NaN;
    // (the stations: every `step` m from a, and b where it lies more than half a metre past the last: tile_network.stations)
    const st = this.step, L = path.length, n = Math.floor(L / st) + 1, last = L > (n - 1) * st + 0.5 ? n : n - 1;
    const k = Math.max(0, Math.min(last, Math.floor(Q.u / st))), k1 = Math.min(k + 1, last);
    if (!this._station(runs, k, A) || !this._station(runs, k1, B)) return NaN;
    const u0 = Math.min(k * st, L), u1 = Math.min(k1 * st, L), t = u1 > u0 ? Math.max(0, Math.min(1, (Q.u - u0) / (u1 - u0))) : 0;
    const z = A[0] + (B[0] - A[0]) * t;
    if (z !== z) return NaN;
    const slope = Q.d > 0 ? A[1] + (B[1] - A[1]) * t : A[2] + (B[2] - A[2]) * t;
    return z + slope * Math.abs(Q.d);
  }
}

const Q = { u: 0, d: 0 }, A = [0, 0, 0], B = [0, 0, 0];

// The point of the polyline `path` nearest (x, y): out.u its metres from the start, out.d the distance square to the
// segment there (left of the line's direction positive). True where (x, y) lies past either end.
function nearOn(path, x, y, out) {
  const P = path.p, S = path.s, m = P.length - 1;
  let best = Infinity, past = false;
  for (let i = 0; i < m; i++) {
    const ax = P[i][0], ay = P[i][1], dx = P[i + 1][0] - ax, dy = P[i + 1][1] - ay, l = Math.hypot(dx, dy);
    if (l < 1e-9) continue;
    const along = ((x - ax) * dx + (y - ay) * dy) / l, t = Math.max(0, Math.min(l, along));
    const px = ax + (dx / l) * t, py = ay + (dy / l) * t, q = (x - px) ** 2 + (y - py) ** 2;
    if (q >= best) continue;
    best = q;
    out.u = S[i] + t;
    out.d = (dx * (y - ay) - dy * (x - ax)) / l;
    past = (i === 0 && along < 0) || (i === m - 1 && along > l);
  }
  return best === Infinity || past;
}
