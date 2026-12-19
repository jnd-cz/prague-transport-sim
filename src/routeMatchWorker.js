// SPDX-License-Identifier: AGPL-3.0-or-later
// A day's shapes as routes over the city's track graph, off the page's thread (#1017; src/routeMatch.js matches them,
// src/dayRoutes.js asks).
//
// In, once: { id, init: { xy: the graph's edges' points as data/city.graph.json holds them (mm), passes: [[endKey,
// [endKey, ...]], ...], dir: data/city.speeds.json `dir`, file: data/city.routes.json's frame, signs, depots, loops and
// routes } }. Then for a day: { id, shapes: [{ shape, route, route_id, direction, trips, pullIn, pullOut, stops: [IDs],
// ll: Float64Array [lat, lon, ...] }], same: { shape: the file's shape whose route calls at its stops }, places:
// { stop ID: [lat, lon] }, names: { stop ID: name } }.
// Out: { id, recs (the matched routes, their ends' turns made with the day's others), same (the shapes that run their
// file route's way), ms } or { id, error }.
import { MatchNet, matchContext, wayOf, routeEnds, routeOrder, frameXY, sameWay } from './routeMatch.js';

const MM = 1000;
let net = null, file = null, byShape = null;
const made = new Map(); // (a shape's key -> its route before its ends: the menu's day and the ride's are the same)

const keyOf = (sh) => {
  let h = 0;
  for (let i = 0; i < sh.ll.length; i++) h = (h * 31 + Math.round(sh.ll[i] * 1e7)) % 2147483647;
  return `${sh.shape}|${sh.route}|${sh.direction}|${sh.stops.join(',')}|${sh.ll.length}|${h}`;
};

self.onmessage = ({ data }) => {
  const t0 = performance.now();
  try {
    if (data.init) {
      const { xy, passes, dir } = data.init;
      const pts = new Array(xy.length);
      const graph = { edgeCount: xy.length, passes: new Map(passes), points(i) {
        if (pts[i]) return pts[i];
        const f = xy[i], p = [];
        let x = f[0], y = f[1];
        p.push([x / MM, y / MM]);
        for (let k = 2; k < f.length; k += 2) { x += f[k]; y += f[k + 1]; p.push([x / MM, y / MM]); }
        return (pts[i] = p);
      } };
      net = new MatchNet(graph, dir);
      file = data.init.file;
      byShape = new Map(file.routes.map((r) => [r.shape, r]));
      made.clear();
      self.postMessage({ id: data.id, ms: Math.round(performance.now() - t0) });
      return;
    }
    const f = file.frame, xyOf = (ll) => { const out = []; for (let i = 0; i < ll.length; i += 2) out.push(frameXY(f, ll[i], ll[i + 1])); return out; };
    const stops = new Map(Object.entries(data.places).map(([k, q]) => [k, frameXY(f, q[0], q[1])]));
    const ctx = matchContext(net, file, stops, new Map(Object.entries(data.names)));
    const recs = [], same = [], keep = [];
    for (const sh of data.shapes) {
      const xy = xyOf(sh.ll), mine = byShape.get(data.same[sh.shape]) ?? null;
      const key = keyOf(sh);
      let r = mine && sameWay(net, mine, xy) ? mine : made.get(key);
      if (!r) made.set(key, (r = wayOf(ctx, { ...sh, xy }, mine)));
      if (r === mine) { same.push(sh.shape); keep.push({ ...structuredClone(mine), shape: sh.shape, trips: sh.trips }); } else recs.push(structuredClone(r));
    }
    // (the ends' turns with the day's other routes, as the tool makes them with the feed's: theirs as the file has them)
    routeEnds(ctx, [...keep, ...recs].sort(routeOrder));
    self.postMessage({ id: data.id, recs, same, ms: Math.round(performance.now() - t0) });
  } catch (e) {
    self.postMessage({ id: data.id, error: String(e?.stack || e?.message || e) });
  }
};
