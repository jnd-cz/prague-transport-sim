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
//
//   const own = dayRoutes(day, file.routes);  // `day`: the worker's answer with calls and ids (stopIds, callStops)
//   own.byShape.get(shape);                   // the shape's route, a stand-in, or undefined (no route of that ID)
//   own.routes;                               // the file's routes with the stand-ins in their places
//   own.report;                               // { same, other, none, trips: { same, other, none } }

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
