// SPDX-License-Identifier: AGPL-3.0-or-later
// The routes a day's timetable runs on (#1017): each shape of its trips as a route over the city's track graph.
//
// data/city.routes.json holds the routes of the pinned timetable's shapes (tools/graph_routes.py). Another timetable
// (a newer feed, the host's pack, one the player loads) may give a shape's ID to another way: PID's L10V11 was a
// pull-out ending at Nákladové nádraží Žižkov in the pinned feed of October and runs Řepy → Ďáblice in December's
// (#1183, 2026-12-18). A route of the file is the day's only where its stops are the day's trips' own: each of PID's
// shapes has one stop pattern (574 of 574 shapes in the pinned feed, 2026-12-18), so a shape whose trips stop
// elsewhere runs another way. Such a shape gets a stand-in route with the reason as its `status` (not "covered"): its
// trips are not driven, and the menu and the console say why (src/cityRun.js runRoute, src/runPicker.js whereDriven).
// That is the guard; `matchDay` gives such shapes, and those the file has not, the routes the page's matcher makes of
// their points (src/routeMatch.js), so that any timetable's trips are driven on their own way.
//
//   const own = dayRoutes(day, file.routes);  // `day`: the worker's answer with calls and ids (stopIds, callStops)
//   own.byShape.get(shape);                   // the shape's route, a stand-in, or undefined (no route of that ID)
//   own.routes;                               // the file's routes with the stand-ins in their places
//   own.report;                               // { same, other, none, trips: { same, other, none } }
//   const all = await matchDay(day, file, graph, speeds.dir);  // the same, matched (the day read with `shapes`)

// The shape's stop IDs as the day's trips call at them: the most common pattern of its trips, [] where the day gives
// no stop IDs
function patterns(day) {
  const out = new Map(), ids = day.stopIds, cs = day.callStops;
  if (!ids || !cs) return out;
  day.trips.forEach((t, i) => {
    if (!t[7] || !cs[i]) return;
    const key = Array.from(cs[i], (k) => ids[k]).join('|');
    let m = out.get(t[7]);
    if (!m) out.set(t[7], (m = new Map()));
    m.set(key, (m.get(key) || 0) + 1);
  });
  return new Map([...out].map(([shape, m]) => {
    const [key, n] = [...m].sort((a, b) => b[1] - a[1])[0];
    return [shape, { stops: key ? key.split('|') : [], trips: [...m.values()].reduce((a, b) => a + b, 0), n }];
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

export function dayRoutes(day, routes) {
  const pat = patterns(day), out = [], byShape = new Map();
  const report = { same: 0, other: 0, none: 0, trips: { same: 0, other: 0, none: 0 } };
  for (const r of routes) {
    const p = pat.get(r.shape), why = p && r.status === 'covered' ? stopsDiffer(r, p.stops) : null;
    const x = why ? { route: r.route, route_id: r.route_id, direction: r.direction, shape: r.shape, trips: p.trips, edges: [], off: [],
      length: 0, stops: [], status: why } : r;
    out.push(x);
    byShape.set(r.shape, x);
    if (p) { report[why ? 'other' : 'same']++; report.trips[why ? 'other' : 'same'] += p.trips; }
  }
  for (const [shape, p] of pat) if (!byShape.has(shape)) { report.none++; report.trips.none += p.trips; }
  return { routes: out, byShape, report };
}

// ---------------------------------------------------------------------------------------------------- matched (#1017)
// The day's routes with its shapes matched over the graph in the page (src/routeMatch.js in src/routeMatchWorker.js):
// a shape whose trips call at its file route's stops and whose points run that route's way keeps the file's route; any
// other (an ID given to another way, a shape the file has not) gets the route the matcher makes of its points, as
// tools/graph_routes.py makes the pinned feed's (tools/test_route_match.py: 574 of 574 the same). `day`: the worker's
// answer with calls, ids and shapes (src/runCards.js readRuns); `file`: data/city.routes.json with its `frame`; `graph`:
// src/trackGraph.js TrackGraph; `dir`: data/city.speeds.json `dir`. Without the day's shapes or the file's frame, the
// guard alone (dayRoutes). { routes, byShape, report: { ...dayRoutes', kept, matched, covered, trips: { kept, matched,
// covered }, ms }, matched (whether it matched) }.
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
  const guard = dayRoutes(day, file.routes);
  if (!day.shapes || !file.frame) return { ...guard, matched: false };
  const t0 = performance.now(), pat = patterns(day), own = new Map(file.routes.map((r) => [r.shape, r])), shapes = [], same = {};
  for (const s of day.shapes) {
    const p = pat.get(s.shape);
    if (!p) continue;
    const r = own.get(s.shape);
    shapes.push({ ...s, stops: p.stops });
    if (r && r.status === 'covered' && !stopsDiffer(r, p.stops)) same[s.shape] = true;
  }
  const m = matcherFor(graph, dir, file);
  await m.ready;
  const got = await m.ask({ shapes, same, partners: [], places: day.places || {}, names: day.stopNames || {} });
  const recs = new Map(got.recs.map((r) => [r.shape, r])), routes = [], byShape = new Map();
  for (const r of guard.routes) {
    const x = recs.get(r.shape) ?? r;
    routes.push(x);
    byShape.set(r.shape, x);
  }
  for (const r of got.recs) if (!byShape.has(r.shape)) { routes.push(r); byShape.set(r.shape, r); }
  const report = { ...guard.report, kept: got.same.length, matched: got.recs.length, covered: got.recs.filter((r) => r.status === 'covered').length,
    trips: { ...guard.report.trips, kept: 0, matched: 0, covered: 0 }, ms: Math.round(performance.now() - t0), worker: got.ms };
  const kept = new Set(got.same);
  for (const [shape, p] of pat) {
    if (kept.has(shape)) report.trips.kept += p.trips;
    const r = recs.get(shape);
    if (r) { report.trips.matched += p.trips; if (r.status === 'covered') report.trips.covered += p.trips; }
  }
  return { routes, byShape, report, matched: true };
}
