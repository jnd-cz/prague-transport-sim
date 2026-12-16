// SPDX-License-Identifier: AGPL-3.0-or-later
// Immutable PID service. Times are elapsed seconds from the first service day's GTFS origin.
// Stop and shape indices always refer to the network paired with this timetable.
import { readNetwork, readTimetable, packDay, packDays } from './timetablePack.js';
import { TrackGraph } from './trackGraph.js';
import { GraphRoute } from './graphRoute.js';
import { carsOf } from './cityRuns.js';
import { crc32 } from './buildId.js';

const zone = new Intl.DateTimeFormat('en-GB', { timeZone: 'Europe/Prague', hourCycle: 'h23', hour: '2-digit' });

// GTFS starts a service day twelve elapsed hours before local noon, also on the two clock changes.
export function origin(date) {
  const noon = Date.parse(date + 'T12:00:00Z');
  return noon / 1000 - Number(zone.format(noon)) * 3600;
}

const offsets = (sizes) => {
  let k = 0;
  return Uint32Array.from(sizes, (n) => { const i = k; k += n; return i; });
};

export async function loadService(read) {
  const bytes = await read('timetable'), tt = await readTimetable(bytes);
  const buffer = await read('network', tt.meta.network);
  const net = await readNetwork(buffer, { geometry: true, expected: tt.meta.network });
  const json = async (name) => JSON.parse(new TextDecoder().decode(await read(name)));
  const [graph, routes, junctions, placement, truth, lanes, heads, tiles] = await Promise.all(
    ['graph', 'routes', 'junctions', 'placement', 'truth', 'lanes', 'heads', 'tiles'].map(json));
  if ([routes, placement, junctions, heads].some((d) => d.graph !== graph.build) ||
      lanes.roads !== junctions.roads || heads.roads !== lanes.roads) throw Error('Mismatched city data');
  const road = { dir: lanes.lanes.dir, groups: lanes.groups, group: lanes.group, stops: lanes.stops, rails: lanes.rails };
  const poles = heads.heads.filter((h) => h.kind !== 'tram').map((h) => [h.id, h.ctl, h.group, h.kind, ...h.pole]);
  const version = [graph.build, tt.meta.network, crc32(new Uint8Array(bytes)),
    crc32(new TextEncoder().encode(JSON.stringify([routes, placement, junctions, truth.singleCars, road, poles, tiles.origin])))].join('/');
  return makeService(net, tt, { graph, routes, junctions, placement, single: truth.singleCars, version, road, poles, origin: tiles.origin });
}

export function makeService(net, tt, data) {
  const graph = new TrackGraph(data.graph);
  const byShape = new Map(data.routes.routes.filter((r) => r.status === 'covered').map((r) => [r.shape, r]));
  const q = tt.sequences, S = net.stops, H = net.shapes;
  const shapes = new Map(), paths = new Map();
  const shapeAt = offsets(H.segments), segmentAt = net.segments && offsets(net.segments.points);
  const iso = (d) => d.slice(0, 4) + '-' + d.slice(4, 6) + '-' + d.slice(6);
  const start = iso(packDays(tt).start), end = iso(packDays(tt).end);
  const days = Array.from({ length: tt.meta.days }, (_, i) =>
    new Date(Date.parse(start) + i * 86400000).toISOString().slice(0, 10));
  const bases = days.map((d) => origin(d) - origin(start));
  const links = new Map(), minimum = new Map();
  const connect = (a, b, seconds) => {
    if (a == null || b == null || a === b) return;
    if (!links.has(a)) links.set(a, new Map());
    links.get(a).set(b, seconds);
  };
  const ids = new Map(S.id.map((id, i) => [id, i]));
  const stations = new Map();
  S.id.forEach((id, i) => {
    const key = S.parent[i] >= 0 ? 'p' + S.parent[i] : S.aswNode[i] > 0 ? 'n' + S.aswNode[i] : null;
    if (!key) return;
    if (!stations.has(key)) stations.set(key, []);
    stations.get(key).push(i);
  });
  for (const members of stations.values()) for (const a of members) for (const b of members) connect(a, b, 120);
  for (const [a, b, seconds] of tt.transfers?.walk || []) {
    if (a === b && ids.has(a)) minimum.set(ids.get(a), seconds);
    else connect(ids.get(a), ids.get(b), seconds);
  }
  const timed = new Map();
  for (const [a, b, from, to, wait] of tt.transfers?.timed || []) {
    if (!ids.has(a) || !ids.has(b)) continue;
    if (!timed.has(from)) timed.set(from, []);
    const x = ids.get(a), y = ids.get(b);
    if (x !== y && !links.get(x)?.has(y)) connect(x, y, 120);
    timed.get(from).push({ a: x, b: y, to, wait });
  }

  function path(t) {
    if (paths.has(t.sequence)) return paths.get(t.sequence);
    const rec = t.mode === 0 && byShape.get(H.id[t.shape]);
    let route = null, km = q.dist.subarray(t.start, t.start + t.n);
    if (rec) {
      let j = 0;
      const along = [];
      for (let i = 0; i < t.n; i++) {
        const id = S.id[q.stop[t.start + i]];
        while (j < rec.stops.length && rec.stops[j][0] !== id) j++;
        if (j === rec.stops.length) break;
        along.push(rec.stops[j++][1]);
      }
      if (along.length === t.n) {
        if (!shapes.has(rec.shape)) shapes.set(rec.shape, new GraphRoute(graph, rec.edges));
        route = shapes.get(rec.shape);
        km = Float64Array.from(along);
      }
    }
    const p = { route, metres: km, stops: q.stop.subarray(t.start, t.start + t.n),
      flags: q.flags.subarray(t.start, t.start + t.n) };
    paths.set(t.sequence, p);
    return p;
  }

  function day(index) {
    const date = days[index], base = bases[index];
    if (!date) throw Error('Outside timetable');
    const trips = new Map(), blocks = new Map(), duties = [];
    const { runs } = packDay(net, tt, date, { service(t) {
      for (let i = 0; i < t.times.length; i++) t.times[i] += base;
      Object.assign(t, { routeIndex: t.route, shapeId: H.id[t.shape] }, path(t),
        { date, key: date + '/' + t.id, first: t.times[0], last: t.times.at(-1) });
      trips.set(t.id, t);
      if (t.block && t.mode !== 0) {
        const b = t.mode + '/' + t.block;
        if (!blocks.has(b)) blocks.set(b, []);
        blocks.get(b).push(t);
      }
    } });
    function assign(list, number = null, night = false) {
      if (!list.length) return;
      const t = list[0];
      const duty = { id: t.key, number, cars: t.mode === 0 ? carsOf(data.single, t.line, night) : 1, trips: list,
        first: t.first, last: list.at(-1).last };
      duties.push(duty);
      list.forEach((x, i) => { x.duty = duty; x.order = i; });
    }
    for (const r of runs) for (const v of r.vehicles) assign(v.trips.map((id) => trips.get(id)).filter(Boolean), r.number, r.night);
    for (const list of blocks.values()) {
      list.sort((a, b) => a.first - b.first);
      if (list.every((t, i) => !i || (list[i - 1].last <= t.first && list[i - 1].stops.at(-1) === t.stops[0]))) assign(list);
    }
    for (const t of trips.values()) if (!t.duty) assign([t]);
    // Trip IDs may recur tomorrow. Only match the active service day's calls, once at compilation.
    for (const [id, rules] of timed) {
      const source = trips.get(id);
      if (!source) continue;
      for (const { a, b, to, wait } of rules) {
        const target = trips.get(to);
        if (!target || source.duty === target.duty || wait <= 0) continue;
        const i = source.stops.indexOf(a), j = target.stops.indexOf(b);
        if (i < 0 || j < 0 || j + 1 === target.n) continue;
        const dep = target.times[2 * j + 1], arr = source.times[2 * i];
        if (arr > dep + wait || dep - arr > 3600) continue;
        const rule = { source, i, j, until: dep + wait, walk: a === b ? minimum.get(a) || 0 : links.get(a).get(b) };
        (target.holds ??= []).push(rule);
        (source.connections ??= new Set()).add(i);
      }
    }
    duties.sort((a, b) => a.first - b.first || compare(a.id, b.id));
    return { date, index, trips, duties };
  }

  // The display follows the packed polyline between two stops. Only the track graph determines tram conflicts.
  function position(t, i, fraction) {
    const a = t.stops[i], b = t.stops[i + 1] ?? a;
    const g = net.segments;
    if (g && t.shape >= 0 && H.segments[t.shape] === t.n - 1 && i + 1 < t.n) {
      const k = H.segment[shapeAt[t.shape] + i], n = g.points[k];
      if (n >= 2) {
        const p = fraction * (n - 1), j = Math.min(n - 2, Math.floor(p)), u = segmentAt[k] + j;
        return [g.lon[u] + (p - j) * (g.lon[u + 1] - g.lon[u]), g.lat[u] + (p - j) * (g.lat[u + 1] - g.lat[u])];
      }
    }
    return [S.lon[a] + fraction * (S.lon[b] - S.lon[a]), S.lat[a] + fraction * (S.lat[b] - S.lat[a])];
  }
  return { ...data, graph, days, bases, start, end, day, stops: S, position, links, minimum, timed };
}

export const compare = (a, b) => a < b ? -1 : a > b ? 1 : 0;
