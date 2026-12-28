// SPDX-License-Identifier: AGPL-3.0-or-later
// Vehicle runs from a PID GTFS zip, in the page (#985): the trams' trips chained into each vehicle's day, its run
// number and depot, from any day's feed (the pinned package served with the game, or a zip the player loads). The
// same rule as tools/vehicle_runs.py, which documents it and its measurements; tools/test_gtfs_runs_js.py holds the
// two to the same runs. Pure: no DOM, so it runs in a worker (src/gtfsRunsWorker.js) as well as on the page.
//
//   const feed = await readFeed(arrayBuffer, '2026-12-02');   // the date: the feed's first day if left out
//   const runs = vehicleRuns(feed, facts);                     // facts: data/truth.json vehicleRuns
//
// Distances (a depot's gate, a terminus's platforms) are measured on a plane tangent at Prague's latitude: within a
// few centimetres of the city frame over the 400-750 m they are compared with (the tool uses tools/geo.py).

export const GATE = 750;        // m: a stop this near a depot's stop is where a vehicle leaves or enters the depot
export const RADIUS = 400;      // m: a terminus's arrival and departure platforms
export const GAP = 3600;        // s: the longest layover a stitch bridges; a longer gap cuts the vehicle
export const USUAL = 2700;      // s: the longest layover a stitch takes first (99 % of the street's, #1299)
export const MIN_LAYOVER = 180; // s: the shortest a tram turns at a terminus

export const HELD = [4, 5];     // an order is borrowed from this share of the day's trips on (#1299)

const R = 6371008.8, LAT0 = 50.08 * Math.PI / 180, KX = R * Math.cos(LAT0) * Math.PI / 180, KY = R * Math.PI / 180;
const WEEKDAYS = ['sunday', 'monday', 'tuesday', 'wednesday', 'thursday', 'friday', 'saturday'];

// ------------------------------------------------------------------ the zip and its CSV files
export function zipEntries(buffer) {
  const dv = new DataView(buffer), u8 = new Uint8Array(buffer);
  let eocd = buffer.byteLength - 22;
  while (eocd >= 0 && dv.getUint32(eocd, true) !== 0x06054b50) eocd--;
  if (eocd < 0) throw new Error('not a zip file');
  const n = dv.getUint16(eocd + 10, true);
  let p = dv.getUint32(eocd + 16, true);
  const dec = new TextDecoder(), out = new Map();
  for (let i = 0; i < n; i++) {
    if (dv.getUint32(p, true) !== 0x02014b50) throw new Error('a broken zip directory');
    const method = dv.getUint16(p + 10, true), size = dv.getUint32(p + 20, true);
    const nlen = dv.getUint16(p + 28, true), xlen = dv.getUint16(p + 30, true), clen = dv.getUint16(p + 32, true);
    const local = dv.getUint32(p + 42, true);
    const name = dec.decode(u8.subarray(p + 46, p + 46 + nlen));
    const start = local + 30 + dv.getUint16(local + 26, true) + dv.getUint16(local + 28, true);
    out.set(name.replace(/^.*\//, ''), { method, bytes: u8.subarray(start, start + size) });
    p += 46 + nlen + xlen + clen;
  }
  return out;
}

// a CSV line's fields (quotes only where a field has them; no line breaks inside a field, as in PID's feed)
function fields(line) {
  if (line.indexOf('"') < 0) return line.split(',');
  const out = [];
  let cur = '', q = false;
  for (let i = 0; i < line.length; i++) {
    const c = line[i];
    if (q) {
      if (c === '"') { if (line[i + 1] === '"') { cur += '"'; i++; } else q = false; } else cur += c;
    } else if (c === '"') q = true;
    else if (c === ',') { out.push(cur); cur = ''; } else cur += c;
  }
  out.push(cur);
  return out;
}

// each row of a CSV entry: fn(fields, columns by name, the line as written, \r kept); streamed, so stop_times.txt is
// never held whole. onHeader(fields) gets the header. (Exported for src/tramFeed.js.)
export async function eachRow(entries, name, fn, onHeader = null) {
  const e = entries.get(name);
  if (!e) return false;
  let stream = new Blob([e.bytes]).stream();
  if (e.method === 8) stream = stream.pipeThrough(new DecompressionStream('deflate-raw'));
  else if (e.method !== 0) throw new Error(`${name}: compression ${e.method}`);
  const reader = stream.pipeThrough(new TextDecoderStream()).getReader();
  let rest = '', cols = null;
  for (;;) {
    const { value, done } = await reader.read();
    const text = done ? rest : rest + value;
    const lines = text.split('\n');
    rest = done ? '' : lines.pop();
    for (const raw of lines) {
      const line = raw.endsWith('\r') ? raw.slice(0, -1) : raw;
      if (!line.trim()) continue;
      if (!cols) {
        const head = fields(line.replace(/^\uFEFF/, ''));
        cols = Object.fromEntries(head.map((h, i) => [h, i]));
        onHeader?.(head);
        continue;
      }
      fn(fields(line), cols, raw);
    }
    if (done) return true;
  }
}

async function rowsOf(entries, name) {
  const out = [];
  await eachRow(entries, name, (r, c) => out.push(Object.fromEntries(Object.entries(c).map(([k, i]) => [k, r[i] ?? '']))));
  return out;
}

// the days a feed covers, from its feed_info.txt: { start, end } as YYYYMMDD, or nulls
export async function feedDays(buffer) {
  const info = (await rowsOf(zipEntries(buffer), 'feed_info.txt'))[0];
  return { start: info?.feed_start_date || null, end: info?.feed_end_date || null };
}

export function seconds(hms) {
  const [h, m, s] = hms.split(':');
  return +h * 3600 + +m * 60 + +s;
}

// ------------------------------------------------------------------ the feed's trams on a date
async function services(entries, date) {
  const ymd = date.replaceAll('-', '');
  const wd = WEEKDAYS[new Date(`${date}T12:00:00Z`).getUTCDay()];
  const active = new Set();
  await eachRow(entries, 'calendar.txt', (r, c) => {
    if (r[c.start_date] <= ymd && ymd <= r[c.end_date] && r[c[wd]] === '1') active.add(r[c.service_id]);
  });
  await eachRow(entries, 'calendar_dates.txt', (r, c) => {
    if (r[c.date] === ymd) (r[c.exception_type] === '1' ? active.add(r[c.service_id]) : active.delete(r[c.service_id]));
  });
  return active;
}

// a trip's low-floor flag (trips.txt wheelchair_accessible, #1520): 1 named low-floor, 0 named not, undefined where the feed
// does not say. GTFS has 1 and 2 for the two, and 0, a blank or no column for no information; the host's pack keeps all
// three of those as 0 (tools/timetable_pack.py), so both readings (src/timetablePack.js) take them as unknown
export const lowFloor = (v) => (+v === 1 ? 1 : +v === 2 ? 0 : undefined);

// { date, trips: [{ id, line, service, block, night, active, dep, arr, first, last, op0, op1, rows }] in the file's
//   order (inactive ones kept: they cut pieces), stops: Map(stop id -> { name, lat, lon, x, y }) of the trams' stops }
// `orFirstDay`: a date outside the feed's days (feed_info.txt; an older zip than today) is the feed's first day.
// `stopTimes`: each active trip also keeps `calls`, [stop id, departure s, ...] in its order (the run picker's stops).
export async function readFeed(buffer, date = null, { orFirstDay = false, stopTimes = false, boardStops = [] } = {}) {
  const signIcons = new Map(), headIcons = new Map();
  const boards = new Map(boardStops.map((id) => [id, []]));
  const lines = new Map(), connectors = new Map();
  const entries = zipEntries(buffer);
  const info = (await rowsOf(entries, 'feed_info.txt'))[0];
  const iso = (d) => `${d.slice(0, 4)}-${d.slice(4, 6)}-${d.slice(6, 8)}`;
  if (!date || (orFirstDay && info && !(info.feed_start_date <= date.replaceAll('-', '') && date.replaceAll('-', '') <= info.feed_end_date))) {
    if (!info) throw new Error('the feed has no feed_info.txt: give the date');
    date = iso(info.feed_start_date);
  }
  const active = await services(entries, date);
  // (the services of the feed's first day, its release day, which its file lays out run by run: #985, #1201)
  const released = info?.feed_start_date ? await services(entries, iso(info.feed_start_date)) : new Set();
  const tram = new Map(), night = new Set();
  await eachRow(entries, 'routes.txt', (r, c) => {
    if (r[c.route_type] !== '0') {
      if (boards.size) lines.set(r[c.route_id], r[c.route_short_name]);
      return;
    }
    tram.set(r[c.route_id], r[c.route_short_name]);
    if (c.is_night !== undefined && r[c.is_night] === '1') night.add(r[c.route_id]);
  });
  const trips = [], byId = new Map();
  await eachRow(entries, 'trips.txt', (r, c) => {
    const route = r[c.route_id];
    if (!tram.has(route)) {
      // A full PID zip may include other modes. Keep one record per active trip, never
      // their entire stop lists. These services must stay out of the tram run builder.
      if (lines.has(route) && active.has(r[c.service_id])) connectors.set(r[c.trip_id],
        { line: lines.get(route), head: r[c.trip_headsign], low: lowFloor(r[c.wheelchair_accessible]), hi: -1 });
      return;
    }
    const t = { id: r[c.trip_id], line: tram.get(route), route, dir: c.direction_id !== undefined ? +r[c.direction_id] || 0 : 0, service: r[c.service_id], block: c.block_id !== undefined ? r[c.block_id] ?? '' : '',
      head: c.trip_headsign !== undefined ? r[c.trip_headsign] : '', shape: c.shape_id !== undefined ? r[c.shape_id] : '', night: night.has(route), low: lowFloor(r[c.wheelchair_accessible]), active: active.has(r[c.service_id]), release: released.has(r[c.service_id]), dep: null, arr: null, first: null, last: null, op0: 1, op1: 1, rows: 0, lo: 0, hi: 0 };
    trips.push(t);
    byId.set(t.id, t);
    if (boards.size && t.active && r[c.headsign_icons]) headIcons.set(t.id, r[c.headsign_icons]);
  });
  const tramStops = new Set();
  await eachRow(entries, 'stop_times.txt', (r, c) => {
    const t = byId.get(r[c.trip_id]);
    const stop = r[c.stop_id];
    if (!t) {
      if (!connectors.size) return;
      const bus = connectors.get(r[c.trip_id]);
      if (!bus) return;
      const q = +r[c.stop_sequence];
      if (q > bus.hi) { bus.hi = q; bus.last = stop; }
      // PID lists calls in sequence; keep the next stop for a direction arrow.
      if (bus.pending && q > bus.pending.q) { bus.pending.next = stop; bus.pending = null; }
      if (boards.has(stop) && +r[c.pickup_type] !== 1) {
        bus.pending = { stop, q, dep: seconds(r[c.departure_time]), head: r[c.stop_headsign] };
        (bus.calls ??= []).push(bus.pending);
      }
      return;
    }
    tramStops.add(stop);
    if (!t.active) return;
    if (boards.size && r[c.stop_icons]) signIcons.set(stop, r[c.stop_icons]);
    const q = +r[c.stop_sequence];
    const op = c.trip_operation_type !== undefined ? +(r[c.trip_operation_type] || 1) : 1;
    if (boards.has(stop) && +r[c.pickup_type] !== 1) (t.boardHeads ??= new Map()).set(q, r[c.stop_headsign]);
    if (stopTimes || boards.size) (t.calls ??= []).push([q, stop, seconds(r[c.departure_time])]);
    if (!t.rows || q < t.lo) { t.lo = q; t.dep = seconds(r[c.departure_time]); t.first = stop; t.op0 = op; }
    if (!t.rows || q > t.hi) { t.hi = q; t.arr = seconds(r[c.arrival_time]); t.last = stop; t.op1 = op; }
    t.rows++;
  });
  for (const t of trips) {
    if (t.active && !t.rows) t.active = false; // (an active trip without stop times cannot be placed)
    if (t.calls) {
      t.calls.sort((a, b) => a[0] - b[0]);
      if (t.boardHeads) {
        for (let i = 0; i + 1 < t.calls.length; i++) {
          const [q, id, dep] = t.calls[i];
          if (t.boardHeads.has(q)) (t.boardCalls ??= []).push([id, dep, t.boardHeads.get(q), t.calls[i + 1][1]]);
        }
        delete t.boardHeads;
      }
      t.calls = t.calls.flatMap(([, s, d]) => [s, d]);
    }
    delete t.lo; delete t.hi;
  }
  const stops = new Map(), otherNames = new Map();
  for (const bus of connectors.values()) {
    if (!bus.calls) continue;
    otherNames.set(bus.last, '');
    for (const call of bus.calls) if (call.next) otherNames.set(call.next, '');
  }
  await eachRow(entries, 'stops.txt', (r, c) => {
    const id = r[c.stop_id];
    if (otherNames.has(id)) otherNames.set(id, r[c.stop_name]);
    if (!tramStops.has(id) || !r[c.stop_lat]) return;
    const lat = +r[c.stop_lat], lon = +r[c.stop_lon];
    stops.set(id, { name: r[c.stop_name], lat, lon, x: (lon - 14.42) * KX, y: (lat - 50.08) * KY });
  });
  if (boards.size) {
    for (const t of trips) {
      if (!t.boardCalls) continue;
      for (const [stop, dep, head, next] of t.boardCalls) {
        boards.get(stop).push([t.id, dep, t.line, head || t.head || stops.get(t.last)?.name, t.low, stops.get(next)?.name]);
      }
      delete t.boardCalls;
    }
    for (const [id, bus] of connectors) {
      if (!bus.calls) continue;
      for (const { stop, q, dep, head, next } of bus.calls) {
        if (q < bus.hi) boards.get(stop).push([id, dep, bus.line, head || bus.head || otherNames.get(bus.last), bus.low, otherNames.get(next)]);
      }
    }
    return { date, trips, stops, boards, signIcons, headIcons };
  }
  return { date, trips, stops };
}

// The day's tram shapes, for their routes over the city's track graph (#1017, src/dayRoutes.js): { shapes: [{ shape,
// route (the line), route_id, direction, trips (the day's on it), pullIn, pullOut (their shares ending in a pull-in,
// starting in a pull-out: tools/graph_routes.py's), ll: Float64Array [lat, lon, ...] }] of the active trips' shapes,
// places: { stop ID: [lat, lon] } and stopNames: { stop ID: name } of the trams' stops }
export async function dayShapes(buffer, feed) {
  const by = new Map();
  for (const t of feed.trips) {
    if (!t.active || !t.shape) continue;
    let s = by.get(t.shape);
    if (!s) by.set(t.shape, (s = { shape: t.shape, route: t.line, route_id: t.route, direction: t.dir, trips: 0, pullIn: 0, pullOut: 0, pts: [] }));
    s.trips++;
    if (t.op1 === 8) s.pullIn++;
    if (t.op0 === 7) s.pullOut++;
  }
  await eachRow(zipEntries(buffer), 'shapes.txt', (r, c) => {
    const s = by.get(r[c.shape_id]);
    if (s) s.pts.push([+r[c.shape_pt_sequence], +r[c.shape_pt_lat], +r[c.shape_pt_lon]]);
  });
  return { shapes: [...by.values()].map(shapeOut), ...stopPlaces(feed.stops) };
}

// (a shape of the day as dayShapes gives it, its points in their order)
export function shapeOut(s) {
  s.pts.sort((a, b) => a[0] - b[0]);
  const ll = new Float64Array(2 * s.pts.length);
  s.pts.forEach((p, k) => { ll[2 * k] = p[1]; ll[2 * k + 1] = p[2]; });
  const share = (n) => Number((n / s.trips).toFixed(2)); // (as Python rounds them: the exact binary value)
  return { shape: s.shape, route: s.route, route_id: s.route_id, direction: s.direction, trips: s.trips, pullIn: share(s.pullIn),
    pullOut: share(s.pullOut), ll };
}
const stopPlaces = (stops) => {
  const places = {}, stopNames = {};
  for (const [id, s] of stops) { places[id] = [s.lat, s.lon]; stopNames[id] = s.name; }
  return { places, stopNames };
};

// ------------------------------------------------------------------ the rule (tools/vehicle_runs.py, rules 1-4)
function makeDepots(facts, stops) {
  const place = new Map(), digit = new Map();
  for (const d of facts.depots) {
    let sx = 0, sy = 0, n = 0;
    for (const s of stops.values()) if (s.name === d.stop) { sx += s.x; sy += s.y; n++; }
    if (n) { place.set(d.name, [sx / n, sy / n]); digit.set(d.name, d.digit); }
  }
  const memo = new Map();
  const gate = (stop) => {
    if (memo.has(stop)) return memo.get(stop);
    const s = stops.get(stop);
    let best = null, bd = Infinity;
    if (s) {
      for (const [name, p] of place) {
        const d = Math.hypot(s.x - p[0], s.y - p[1]);
        if (d < bd || (d === bd && name < best)) { bd = d; best = name; }
      }
    }
    const out = bd <= GATE ? best : null;
    memo.set(stop, out);
    return out;
  };
  // the depot nearest by track to a platform (data/city.depots.json, tools/stop_depots.py; `way`: 'out' a pull-out to
  // it, 'in' a pull-in from it) of those serving all of `lines` (a depot with `lines` in the facts serves only them)
  const only = new Map(facts.depots.filter((d) => d.lines?.length).map((d) => [d.name, new Set(d.lines)]));
  const track = facts.track || {};
  const byTrack = (stop, way, lines) => {
    for (const [name] of track[stop]?.[way] ?? []) {
      if (place.has(name) && (!only.has(name) || [...lines].every((l) => only.get(name).has(l)))) return name;
    }
    return null;
  };
  return { gate, digit, byTrack };
}

// rule 1: the active trips cut where time goes back or an inactive trip lies between
export function pieces(trips) {
  const out = [];
  let cur = [], broken = false;
  for (const t of trips) {
    if (!t.active) { broken = true; continue; }
    if (cur.length && (broken || t.dep < cur[cur.length - 1].arr)) { out.push(cur); cur = []; }
    broken = false;
    cur.push(t);
  }
  if (cur.length) out.push(cur);
  return out;
}

// The order a day borrows (#1201): of `layouts` [{ name, pieces: [[trip id, ...], ...] }] (tools/timetable.php's
// <name>.order.json: rule 1's pieces of a feed's release day), the one holding the most of the day's active trips, if it
// holds more of them than the feed's own release day runs (whose order the file gives) and at least HELD of the day
// (one holding a part of a holiday misleads its joins, #1299); else null. As tools/vehicle_runs.py choose_layout.
export function chooseLayout(trips, layouts) {
  const act = new Set(trips.filter((t) => t.active).map((t) => t.id));
  let best = null, bn = trips.filter((t) => t.active && t.release).length;
  for (const l of layouts || []) {
    let n = 0;
    for (const p of l.pieces) for (const id of p) if (act.has(id)) n++;
    if (n > bn) { best = l; bn = n; }
  }
  return bn * HELD[1] >= act.size * HELD[0] ? best : null;
}

// rule 1 with a borrowed order (#1201): the order's pieces with the day's active trips in them, cut where time goes
// back; then the day's other active trips as rule 1 cuts them in the feed's file order. { pieces, borrowed }
export function borrowedPieces(trips, order) {
  const byId = new Map(trips.filter((t) => t.active).map((t) => [t.id, t]));
  const out = [], used = new Set();
  for (const ids of order) {
    let cur = [];
    for (const id of ids) {
      const t = byId.get(id);
      if (!t || used.has(id)) continue;
      if (cur.length && t.dep < cur[cur.length - 1].arr) { out.push(cur); cur = []; }
      cur.push(t);
      used.add(id);
    }
    if (cur.length) out.push(cur);
  }
  let cur = [], broken = false;
  for (const t of trips) {
    if (!t.active || used.has(t.id)) { broken = true; continue; }
    if (cur.length && (broken || t.dep < cur[cur.length - 1].arr)) { out.push(cur); cur = []; }
    broken = false;
    cur.push(t);
  }
  if (cur.length) out.push(cur);
  return { pieces: out, borrowed: used.size };
}

function before(a, b) {
  for (let i = 0; i < a.length; i++) if (a[i] !== b[i]) return a[i] < b[i];
  return false;
}

// rule 2b (#1299): the open pieces that fit a hole inside another piece, put there (a wait of over GAP with no depot
// trip at its sides; the same line, from its terminus MIN_LAYOVER to GAP after the arrival, back as long before the next
// departure; holes by their arrival, each taking the piece that leaves first). { pieces, joins: Map(id of the trip before
// a join -> id of the trip after it) }. As tools/vehicle_runs.py fill_holes, whose text has the evidence.
export function fillHoles(pcs, stops) {
  const near = (a, b) => {
    const p = stops.get(a), q = stops.get(b);
    return !!p && !!q && Math.hypot(p.x - q.x, p.y - q.y) <= RADIUS;
  };
  const byKey = (a, b) => a[0] - b[0] || a[1] - b[1] || a[2] - b[2];
  const free = new Map(), holes = [];
  pcs.forEach((p, i) => {
    if (p[0].op0 !== 7 && p[p.length - 1].op1 !== 8) {
      if (!free.has(p[0].line)) free.set(p[0].line, []);
      free.get(p[0].line).push([p[0].dep, i, 0]);
    }
    for (let k = 0; k + 1 < p.length; k++) {
      if (p[k + 1].dep - p[k].arr > GAP && p[k].op1 !== 8 && p[k + 1].op0 !== 7) holes.push([p[k].arr, i, k]);
    }
  });
  for (const v of free.values()) v.sort(byKey);
  const put = pcs.map(() => null), gone = new Set(), joins = new Map(), fits = (w) => w >= MIN_LAYOVER && w <= GAP;
  for (const [arr, i, k] of holes.sort(byKey)) {
    const a = pcs[i][k], b = pcs[i][k + 1], open = free.get(a.line) ?? [];
    const n = open.findIndex(([dep, j]) => {
      const e = pcs[j][pcs[j].length - 1];
      return fits(dep - arr) && fits(b.dep - e.arr) && near(a.last, pcs[j][0].first) && near(e.last, b.first);
    });
    if (n < 0) continue;
    const j = open.splice(n, 1)[0][1];
    (put[i] ??= new Map()).set(k, j);
    gone.add(j);
    joins.set(a.id, pcs[j][0].id);
    joins.set(pcs[j][pcs[j].length - 1].id, b.id);
  }
  const whole = (i) => (put[i] ? pcs[i].flatMap((t, k) => (put[i].has(k) ? [t, ...whole(put[i].get(k))] : [t])) : pcs[i]);
  return { pieces: pcs.map((_, i) => i).filter((i) => !gone.has(i)).map(whole), joins };
}

// rule 2: open piece ends joined to open piece starts at the same terminus, waits up to USUAL first, then what is left
// up to `gap` (#1299); Map(end piece -> start piece)
export function stitch(pcs, stops, { radius = RADIUS, gap = GAP, minLayover = MIN_LAYOVER } = {}) {
  const nxt = new Map();
  for (const longest of [Math.min(USUAL, gap), gap]) stitchUpTo(pcs, stops, radius, longest, minLayover, nxt);
  return nxt;
}
function stitchUpTo(pcs, stops, radius, gap, minLayover, nxt) {
  const byTime = (a, b) => a[0] - b[0] || a[1] - b[1], followed = new Set(nxt.values());
  const arrivals = pcs.map((p, i) => [p[p.length - 1].arr, i]).filter(([, i]) => pcs[i][pcs[i].length - 1].op1 !== 8 && !nxt.has(i)).sort(byTime);
  const departures = pcs.map((p, j) => [p[0].dep, j]).filter(([, j]) => pcs[j][0].op0 !== 7 && !followed.has(j)).sort(byTime);
  const waiting = [];
  let k = 0;
  for (const [dep, j] of departures) {
    while (k < arrivals.length && arrivals[k][0] <= dep) waiting.push(arrivals[k++][1]);
    const s = pcs[j][0], sp = stops.get(s.first);
    let best = -1, bk = null;
    for (const i of waiting) {
      if (i === j) continue;
      const p = pcs[i][pcs[i].length - 1], ep = stops.get(p.last);
      const block = !!s.block && p.block === s.block;
      const d = sp && ep ? Math.hypot(ep.x - sp.x, ep.y - sp.y) : Infinity;
      if (!((block || (minLayover <= dep - p.arr && dep - p.arr <= gap)) && d <= radius)) continue;
      // (the same block first, then the same line, then the first to arrive)
      const key = [(p.block !== s.block || !s.block) ? 1 : 0, p.line !== s.line ? 1 : 0, p.arr, i];
      if (!bk || before(key, bk)) { best = i; bk = key; }
    }
    if (best >= 0) { waiting.splice(waiting.indexOf(best), 1); nxt.set(best, j); }
  }
}

// rule 4: a run's trips cut at its depot breaks (a pull-in, a pull-out, or trips more than `gap` apart)
export function vehicles(ts, gap = GAP) {
  const out = [];
  let cur = [ts[0]];
  for (let i = 1; i < ts.length; i++) {
    const a = ts[i - 1], b = ts[i];
    if (a.op1 === 8 || b.op0 === 7 || b.dep - a.arr > gap) { out.push(cur); cur = []; }
    cur.push(b);
  }
  out.push(cur);
  return out;
}

function groupOf(line, facts) {
  for (const g of facts.groups || []) if (g.lines.includes(line)) return g.lines[0];
  return line;
}

// rules 1-4: the day's runs in file order, each { group, order, number, numberBy, night, depot, depotIn, digit, how,
// trips: [trip ids], vehicles: [{ trips, depot, depotIn, digit }], stitched: [[end trip, start trip]], pieces }
// (opts.layout: the pieces of an order to borrow, chooseLayout's; #1201)
export function vehicleRuns(feed, facts, opts = {}) {
  const gap = opts.gap ?? GAP;
  const { gate, digit, byTrack } = makeDepots(facts, feed.stops);
  const { pieces: pcs, joins } = fillHoles(opts.layout ? borrowedPieces(feed.trips, opts.layout).pieces : pieces(feed.trips), feed.stops);
  const nxt = stitch(pcs, feed.stops, opts);
  const followed = new Set(nxt.values());
  const out = [];
  for (let s = 0; s < pcs.length; s++) {
    if (followed.has(s)) continue;
    const c = [s];
    while (nxt.has(c[c.length - 1])) c.push(nxt.get(c[c.length - 1]));
    const ts = c.flatMap((i) => pcs[i]), joined = new Set(c.slice(0, -1).map((i) => pcs[i][pcs[i].length - 1].id));
    const count = new Map();
    for (const t of ts) { const g = groupOf(t.line, facts); count.set(g, (count.get(g) || 0) + 1); }
    const top = Math.max(...count.values());
    const group = groupOf(ts.find((t) => count.get(groupOf(t.line, facts)) === top).line, facts);
    let place = c[0];
    for (const i of c) if (pcs[i].length > pcs[place].length || (pcs[i].length === pcs[place].length && i < place)) place = i;
    const first = ts[0], last = ts[ts.length - 1];
    const outD = gate(first.first), inD = gate(last.last);
    let how = [outD ? `out:${first.op0 === 7 ? 'op7' : 'gate'}` : '', inD ? `in:${last.op1 === 8 ? 'op8' : 'gate'}` : ''].filter(Boolean).join(' ') || 'none';
    const lines = new Set(ts.map((t) => t.line));
    let outT = null, inT = null;
    if (!outD && !inD) { // (no depot in the feed at either end: the nearest by track, #985 step 5)
      outT = byTrack(first.first, 'out', lines);
      inT = byTrack(last.last, 'in', lines);
      how = [outT ? 'out:track' : '', inT ? 'in:track' : ''].filter(Boolean).join(' ') || 'none';
    }
    const depot = outD || inD || outT || inT;
    const vs = vehicles(ts, gap).map((v) => {
      const vo = gate(v[0].first), vi = gate(v[v.length - 1].last);
      const vd = vo || vi || depot || byTrack(v[0].first, 'out', lines) || byTrack(v[v.length - 1].last, 'in', lines);
      return { trips: v.map((t) => t.id), depot: vd, depotIn: vi || vo };
    });
    out.push({ group, place, pieces: c.length, trips: ts.map((t) => t.id), vehicles: vs, depot, depotIn: inD || outD || inT || outT, how,
      night: ts.some((t) => t.night) && !ts.every((t) => t.night),
      stitched: ts.slice(1).map((b, k) => [ts[k].id, b.id]).filter(([a]) => joined.has(a) || joins.has(a)),
      start: first.dep, end: last.arr, first: first.first, last: last.last, lines: [...new Set(ts.map((t) => t.line))] });
  }
  out.sort((a, b) => a.place - b.place);
  const seq = new Map();
  for (const r of out) { seq.set(r.group, (seq.get(r.group) || 0) + 1); r.order = seq.get(r.group); }
  // (a group may have one observed list per timetable, a weekday's and a weekend's: the one of the feed's count, #1200)
  const observed = new Map();
  for (const o of facts.observed || []) {
    const nums = Object.keys(o.runs).map(Number).sort((a, b) => a - b);
    if (nums.length === seq.get(o.group)) observed.set(o.group, nums);
  }
  for (const r of out) {
    const nums = observed.get(r.group);
    const by = !!nums;
    r.number = by ? nums[r.order - 1] : r.order;
    r.numberBy = by ? 'observed' : 'order';
    r.digit = digit.get(r.depot) ?? null;
    for (const v of r.vehicles) v.digit = digit.get(v.depot) ?? null;
  }
  return out;
}
