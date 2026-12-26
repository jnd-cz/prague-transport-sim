// SPDX-License-Identifier: AGPL-3.0-or-later
// A ride named by its platforms (#1450): from one platform to another over the city's graph, by the platforms named
// between them, driven as a run with no timetable. The first screen's rides are such (src/welcome.js): they depend on
// no service day being in the timetable pack, only on the build's platforms (data/city.placement.json) and the graph.
// The way from each platform named to the next is the shortest a one-ended tram may drive (src/ridePlan.js PlayerWays,
// the free ride's guide's): a ride names as many platforms as fix its way (from Národní divadlo the shortest way to
// Malostranská is the embankment's, not line 22's over the bridge). Its stops are the platforms named, and between
// them the platforms on the way that the line named calls at (data/city.stops.json `lines`), one a stop's name.
// The record has the form of a run's (src/cityRun.js runRoute), so src/freeRide.js follows it, src/rideGame.js serves
// its stops by the stop rules and src/autopilot.js drives it; its stops have no departure (`null`), so nothing waits
// for a time and no lateness is counted.
// Pure: no DOM.

// `ways`: PlayerWays; `platforms`: src/ridePlan.js cityPlatforms; `from`: a platform's id; `via`: platforms' ids passed
// in their order; `to`: a platform's id or a stop's name (the platform of it reached soonest); `line`: the line on the
// tram's boards; `dep`: the clock (s) the tram leaves the first stop by, for the day's time alone.
// { rec, run: null, vehicle: null, trips, why, endAt: null } as runRoute's, or { error }
export function platformRide(ways, platforms, { from, via = [], to, line, dep = null }) {
  const named = [];
  for (const id of [from, ...via]) {
    const p = platforms.byId.get(id);
    if (!p) return { error: `no platform ${id} in data/city.placement.json` };
    named.push(p);
  }
  const ends = platforms.byId.has(to) ? [platforms.byId.get(to)] : platforms.byName.get(to);
  if (!ends?.length) return { error: `no platform or stop ${to} in data/city.placement.json` };
  const on = new Map(); // an edge's platforms
  for (const q of platforms.list) { if (!on.has(q.edge)) on.set(q.edge, []); on.get(q.edge).push(q); }
  const edges = [], stops = [[named[0].id, 0, null, null, 0, null]], called = new Set([named[0].name]);
  let s = 0, last = null;
  for (const [k, p] of named.entries()) {
    const goals = k + 1 < named.length ? [named[k + 1]] : ends;
    const w = ways.to({ edge: p.edge, dir: p.dir, off: p.off }, goals);
    if (w.why) return { error: `no way from ${p.name} to ${goals[0].name}: ${w.why}` };
    for (const q of [...named.slice(k + 1), w.goal]) called.add(q.name); // (a stop named is its own platform alone)
    for (const [e, d, a, b] of w.pieces) {
      const here = [];
      for (const q of on.get(e) || []) {
        const m = (q.off - a) * d;
        if (called.has(q.name) || q.dir !== d || m < -1e-6 || m > Math.abs(b - a) + 1e-6) continue;
        if (q.lines.some((l) => String(l) === String(line))) here.push([q, s + Math.max(0, m)]);
      }
      for (const [q, at] of here.sort((x, y) => x[1] - y[1])) {
        if (called.has(q.name)) continue;
        called.add(q.name);
        stops.push([q.id, at, null, null, 0, null]);
      }
      s += Math.abs(b - a);
      // (a piece going on where the last one ends, on its edge and way: one piece, as src/cityRun.js joins them)
      const z = edges[edges.length - 1];
      if (z && z[0] === e && z[1] === d && Math.abs(z[3] - a) < 1) z[3] = b; else edges.push([e, d, a, b]);
    }
    stops.push([w.goal.id, s, null, null, 0, null]);
    last = w.goal;
  }
  const first = named[0], shape = `ride ${first.id} > ${last.id}`;
  const trips = [{ id: shape, line: String(line), from: first.name, dep, to: last.name, arr: null, head: last.name, shape, s0: 0, s1: s, byStops: null }];
  const rec = { shape, route: String(line), direction: 0, status: 'covered', length: s, edges, stops, trips, turns: [], pullIn: null, pullOut: null };
  return { rec, run: null, vehicle: null, trips, why: 'the ride\'s last stop', endAt: null };
}
