// SPDX-License-Identifier: AGPL-3.0-or-later
// The routes a day's timetable runs on (#1017): each shape of its trips as a route over the city's track graph.
//
// data/city.routes.json holds the routes of the pinned timetable's shapes (tools/graph_routes.py). PID numbers the shapes
// anew in nearly every timetable it releases: L10V11 was a pull-out ending at Nákladové nádraží Žižkov in the pinned feed
// of October and runs Řepy → Ďáblice in the feed of 17 December (#1183), where the feed of 19 December calls it L10V2. A
// shape's stops name its way, its ID does not: no two of the pinned feed's 574 shapes have the same stops, and each of
// the alpha host's 619 shapes of 2 December - 1 January with a pinned shape's stops runs that shape's line within 0.7 m
// (2026-12-19). So a shape's route is the file's route of its line that calls at its trips' stops, under whatever ID. A
// shape without one whose ID the file gives to other stops gets a stand-in route with the reason as its `status` (not
// "covered"): its trips are not driven, and the menu and the console say why (src/cityRun.js runRoute, src/runPicker.js
// whereDriven). That is the lookup; `matchDay` gives those shapes, and the others the file has not, the routes the page's
// matcher makes of their points (src/routeMatch.js), so that any timetable's trips are driven on their own way.
//
//   const own = dayRoutes(day, file.routes);  // `day`: the worker's answer with calls and ids (stopIds, callStops)
//   own.byShape.get(shape);                   // the shape's route, a stand-in, or undefined (no route of its)
//   own.routes;                               // the day's shapes' routes and stand-ins, and the file's other routes
//   own.report;                               // { same, renamed, other, none, trips: { the same } }: the file's route of
//                                             // the shape's ID, of another ID; a stand-in; no route
//   const all = await matchDay(day, file, graph, speeds.dir);  // the same, matched (the day read with `shapes`)

// A trip the timetable gives no shape gets an ID of its own for its line and stops (`10 by stops 1`), and the day's shapes
// one of no points by it, so that its route is found, or made, by its stops as the others' are (none of PID's trips is
// without one, 2026-12-19; a feed a player loads may have some)
const named = new WeakSet();
function nameShapeless(day) {
  if (named.has(day) || !day.stopIds || !day.callStops) return;
  named.add(day);
  const ids = new Map();
  day.trips.forEach((t, i) => {
    if (t[7] || !day.callStops[i]?.length) return;
    const key = wayKey(t[1], Array.from(day.callStops[i], (k) => day.stopIds[k]));
    let s = ids.get(key);
    if (!s) {
      ids.set(key, (s = { shape: `${t[1]} by stops ${ids.size + 1}`, route: t[1], route_id: '', direction: 0, trips: 0, pullIn: 0, pullOut: 0, ll: new Float64Array(0) }));
      day.shapes?.push(s);
    }
    s.trips++;
    t[7] = s.shape;
  });
}

// Each shape's line and its stop IDs as the day's trips call at them: the most common pattern of its trips, none where
// the day gives no stop IDs
function patterns(day) {
  const out = new Map(), lines = new Map(), ids = day.stopIds, cs = day.callStops;
  if (!ids || !cs) return out;
  day.trips.forEach((t, i) => {
    if (!t[7] || !cs[i]) return;
    const key = Array.from(cs[i], (k) => ids[k]).join('|');
    let m = out.get(t[7]);
    if (!m) { out.set(t[7], (m = new Map())); lines.set(t[7], t[1]); }
    m.set(key, (m.get(key) || 0) + 1);
  });
  return new Map([...out].map(([shape, m]) => {
    const [key, n] = [...m].sort((a, b) => b[1] - a[1])[0];
    return [shape, { line: lines.get(shape), stops: key ? key.split('|') : [], trips: [...m.values()].reduce((a, b) => a + b, 0), n }];
  }));
}

// Why route `r`'s stops are not the trips' `stops` (IDs), or null where they are
export function stopsDiffer(r, stops) {
  const own = r.stops.map((s) => s[0]);
  if (own.length === stops.length && own.every((id, k) => id === stops[k])) return null;
  let k = 0;
  while (k < own.length && k < stops.length && own[k] === stops[k]) k++;
  return `another way in this timetable: its trips call at ${stops.length} stops, data/city.routes.json's route of shape ${r.shape} at ` +
    `${own.length}, from the ${k + 1}. on (${stops[k] ?? 'none'} where the file has ${own[k] ?? 'none'}); no route over the graph yet`;
}

// The file's route of each of the day's shapes (`pat`: patterns()): Map(shape -> the route as the file has it)
const wayKey = (line, stops) => `${line}|${stops.join('|')}`;
function fileRoutes(pat, routes) {
  const own = new Map(routes.map((r) => [r.shape, r])), byWay = new Map(), out = new Map();
  for (const r of routes) if (r.status === 'covered') byWay.set(wayKey(r.route, r.stops.map((s) => s[0])), r);
  for (const [shape, p] of pat) {
    const r = own.get(shape), x = r && (r.status !== 'covered' || !stopsDiffer(r, p.stops)) ? r : byWay.get(wayKey(p.line, p.stops));
    if (x) out.set(shape, x);
  }
  return out;
}

export function dayRoutes(day, routes) {
  nameShapeless(day);
  const pat = patterns(day), found = fileRoutes(pat, routes), out = [], byShape = new Map();
  const report = { same: 0, renamed: 0, other: 0, none: 0, trips: { same: 0, renamed: 0, other: 0, none: 0 } };
  const put = (r) => { out.push(r); byShape.set(r.shape, r); };
  const own = new Map(routes.map((r) => [r.shape, r]));
  for (const r of routes) if (!pat.has(r.shape)) put(r);
  for (const [shape, p] of pat) {
    const f = found.get(shape), r = own.get(shape), kind = f ? (f === r ? 'same' : 'renamed') : r ? 'other' : 'none';
    report[kind]++;
    report.trips[kind] += p.trips;
    if (f) put(f === r ? r : { ...f, shape, trips: p.trips });
    else if (r) put({ route: r.route, route_id: r.route_id, direction: r.direction, shape, trips: p.trips, edges: [], off: [], length: 0, stops: [],
      status: stopsDiffer(r, p.stops) });
  }
  return { routes: out, byShape, report };
}

// ---------------------------------------------------------------------------------------------------- matched (#1017)
// The day's routes with its shapes matched over the graph in the page (src/routeMatch.js in src/routeMatchWorker.js):
// a shape with a file route (dayRoutes) whose points run that route's way keeps it; any other gets the route the matcher
// makes of its points, as tools/graph_routes.py makes the pinned feed's (tools/test_route_match.py: 574 of 574 the
// same); where its points give none (no shape drawn, no track or connection under it, its stops far off it), its file
// route, else the shortest way its stops make in their order (routeMatch.js stopsRoute). `day`: the worker's
// answer with calls, ids and shapes (src/runCards.js readRuns); `file`: data/city.routes.json with its `frame`; `graph`:
// src/trackGraph.js TrackGraph; `dir`: data/city.speeds.json `dir`. Without the day's shapes or the file's frame, the
// lookup alone (dayRoutes). { routes, byShape, report: { ...dayRoutes', kept, matched, covered, trips: { kept, matched,
// covered, byStops }, ms, byStops (the covered made of their stops) }, matched (whether it matched) }.
let matcher = null;
function matcherFor(graph, dir, file) {
  if (matcher && matcher.build === graph.build) return matcher;
  matcher?.worker.terminate();
  const worker = new Worker(new URL('./routeMatchWorker.js', import.meta.url), { type: 'module' });
  const m = { worker, build: graph.build, next: 1, waiting: new Map() };
  worker.onmessage = ({ data }) => {
    const w = m.waiting.get(data.id);
    if (!w) return;
    m.waiting.delete(data.id);
    if (data.error) w.reject(new Error(data.error)); else w.resolve(data);
  };
  worker.onerror = (e) => { for (const w of m.waiting.values()) w.reject(new Error(e.message || 'the route matcher failed')); m.waiting.clear(); };
  m.ask = (msg) => new Promise((resolve, reject) => { const id = m.next++; m.waiting.set(id, { resolve, reject }); worker.postMessage({ id, ...msg }); });
  // (the graph as its file holds it: TrackGraph keeps the edges' points as read, and its passes)
  m.ready = m.ask({ init: { xy: graph._xy, passes: [...graph.passes], dir, file: { frame: file.frame, signs: file.signs, depots: file.depots,
    loops: file.loops, routes: file.routes } } });
  return (matcher = m);
}

const matchedDays = new WeakMap();
export function matchDay(day, file, graph, dir) {
  if (!matchedDays.has(day)) matchedDays.set(day, matchIt(day, file, graph, dir));
  return matchedDays.get(day);
}

async function matchIt(day, file, graph, dir) {
  const look = dayRoutes(day, file.routes);
  if (!day.shapes || !file.frame) return { ...look, matched: false };
  const t0 = performance.now(), pat = patterns(day), found = fileRoutes(pat, file.routes), shapes = [], same = {};
  for (const s of day.shapes) {
    const p = pat.get(s.shape);
    if (!p) continue;
    const r = found.get(s.shape);
    shapes.push({ ...s, stops: p.stops });
    if (r && r.status === 'covered') same[s.shape] = r.shape;
  }
  const m = matcherFor(graph, dir, file);
  await m.ready;
  const got = await m.ask({ shapes, same, places: day.places || {}, names: day.stopNames || {} });
  const recs = new Map(got.recs.map((r) => [r.shape, r])), routes = [], byShape = new Map();
  for (const r of look.routes) {
    const x = recs.get(r.shape) ?? r;
    routes.push(x);
    byShape.set(r.shape, x);
  }
  for (const r of got.recs) if (!byShape.has(r.shape)) { routes.push(r); byShape.set(r.shape, r); }
  const report = { ...look.report, kept: got.same.length, matched: got.recs.length, covered: got.recs.filter((r) => r.status === 'covered').length,
    byStops: got.recs.filter((r) => r.by === 'stops' && r.status === 'covered').length,
    trips: { ...look.report.trips, kept: 0, matched: 0, covered: 0, byStops: 0 }, ms: Math.round(performance.now() - t0), worker: got.ms };
  const kept = new Set(got.same);
  for (const [shape, p] of pat) {
    if (kept.has(shape)) report.trips.kept += p.trips;
    const r = recs.get(shape);
    if (!r) continue;
    report.trips.matched += p.trips;
    if (r.status !== 'covered') continue;
    report.trips.covered += p.trips;
    if (r.by === 'stops') report.trips.byStops += p.trips;
  }
  return { routes, byShape, report, matched: true };
}
