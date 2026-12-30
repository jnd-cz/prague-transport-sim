// SPDX-License-Identifier: AGPL-3.0-or-later
// The timetable pack in the page (#1210, docs/decisions/2026-12-10-timetable-pack.md): the host's network and month's
// timetable files (tools/timetable_pack.php) read into what the timetable worker gives for a GTFS zip
// (src/gtfsRunsWorker.js): a day's tram trips with their stops and times, and the day's runs as the host chained them
// (tools/vehicle_runs.py's rules, the run order borrowed there). tools/test_gtfs_runs_js.py holds it to
// tools/timetable_pack.py, the format's reference. Pure: no DOM, it runs in the worker.
import { crc32 } from './buildId.js';
import { shapeOut, lowFloor } from './gtfsRuns.js';

const MAGIC = 'TTPK', VERSION = 1;
export const NETWORK = 1, TIMETABLE = 2;
// every section's columns in their order (tools/timetable_pack.py COLUMNS): [name, encoding]
const COLUMNS = {
  [NETWORK]: {
    agencies: [['id', 's'], ['name', 's'], ['url', 's'], ['timezone', 's']],
    routes: [['id', 's'], ['agency', 'o'], ['short', 's'], ['long', 's'], ['mode', 'uv'], ['color', 'uv'], ['textColor', 'uv'],
      ['flags', 'uv'], ['url', 's']],
    stops: [['id', 's'], ['name', 's'], ['lat', 'd1'], ['lon', 'd1'], ['parent', 'o'], ['kind', 'uv'], ['platform', 's'],
      ['zone', 's'], ['aswNode', 'o'], ['aswStop', 'o']],
    segments: [['points', 'uv'], ['lat', 'd2'], ['lon', 'd2']],
    shapes: [['id', 's'], ['segments', 'uv'], ['segment', 'd1']],
  },
  [TIMETABLE]: {
    calendars: [['masks', 'bytes']],
    sequences: [['route', 'uv'], ['shape', 'o'], ['stops', 'uv'], ['stop', 'd1'], ['flags', 'uv'], ['headsign', 's'],
      ['icons', 's'], ['bikes', 'uv'], ['dist', 'd1']],
    profiles: [['sequence', 'uv'], ['run', 'sv'], ['dwell', 'sv']],
    trips: [['profile', 'd1'], ['start', 'd1'], ['calendar', 'uv'], ['headsign', 's'], ['block', 's'], ['flags', 'uv'],
      ['icons', 's'], ['idKind', 'uv'], ['idLine', 'uv'], ['idNumber', 'uv'], ['idDate', 'uv'], ['idText', 's']],
    runs: [['calendar', 'uv'], ['runs', 'uv'], ['mode', 'uv'], ['group', 's'], ['number', 'uv'], ['depot', 's'],
      ['digit', 'uv'], ['night', 'uv'], ['order', 's'], ['stitches', 'uv'], ['evidence', 's'], ['stretches', 'uv'],
      ['stretchTrips', 'uv'], ['stretchDepot', 's'], ['stretchDepotIn', 's'], ['stretchDigit', 'uv'], ['trip', 'd1']],
  },
};

async function inflate(bytes) {
  const s = new Blob([bytes]).stream().pipeThrough(new DecompressionStream('deflate-raw'));
  return new Uint8Array(await new Response(s).arrayBuffer());
}

// a varint reader over bytes (values as numbers: no 32-bit bit operations, so up to 2^53)
class Reader {
  constructor(u8, p = 0) { this.u = u8; this.p = p; }
  v() {
    let v = 0, m = 1, b;
    do { b = this.u[this.p++]; v += (b & 0x7f) * m; m *= 128; } while (b & 0x80);
    return v;
  }
}
const unzz = (v) => (v % 2 ? -(v + 1) / 2 : v / 2);

// { kind, meta, sections: Map(name -> Uint8Array) } of a pack, each section's crc checked
export async function readFile(buffer) {
  const u8 = new Uint8Array(buffer);
  if (String.fromCharCode(...u8.subarray(0, 4)) !== MAGIC) throw new Error('not a timetable pack');
  const dv = new DataView(buffer);
  const version = dv.getUint16(4, true), kind = dv.getUint16(6, true);
  if (version !== VERSION) throw new Error(`timetable pack version ${version}; this page reads ${VERSION}`);
  const r = new Reader(u8, 8), heads = [], dec = new TextDecoder();
  for (let n = r.v(), i = 0; i < n; i++) {
    const m = r.v(), name = dec.decode(u8.subarray(r.p, r.p + m));
    r.p += m;
    const comp = u8[r.p++], raw = r.v(), stored = r.v(), crc = dv.getUint32(r.p, true);
    r.p += 4;
    heads.push([name, comp, raw, stored, crc]);
  }
  const sections = new Map();
  let p = r.p;
  for (const [name, comp, raw, stored, crc] of heads) {
    const body = u8.subarray(p, p + stored);
    p += stored;
    const data = comp === 1 ? await inflate(body) : body;
    if (data.length !== raw || parseInt(crc32(data), 16) !== crc) throw new Error(`timetable pack: section ${name} broken`);
    sections.set(name, data);
  }
  return { kind, sections, meta: JSON.parse(dec.decode(sections.get('meta'))) };
}

function readStrings(u8) {
  const r = new Reader(u8), out = [], dec = new TextDecoder();
  for (let n = r.v(), i = 0; i < n; i++) { const m = r.v(); out.push(dec.decode(u8.subarray(r.p, r.p + m))); r.p += m; }
  return out;
}

// a section's columns: { name: values }; numbers as Float64Arrays ('o': -1 for none), strings as arrays, bytes as views
function columns(u8, spec, strings) {
  const r = new Reader(u8), out = {};
  for (const [name, enc] of spec) {
    const n = r.v();
    if (enc === 'bytes') {
      const a = [];
      for (let i = 0; i < n; i++) { const m = r.v(); a.push(u8.subarray(r.p, r.p + m)); r.p += m; }
      out[name] = a;
      continue;
    }
    if (enc === 's') {
      const a = new Array(n);
      for (let i = 0; i < n; i++) a[i] = strings[r.v()];
      out[name] = a;
      continue;
    }
    const a = new Float64Array(n);
    let prev = 0, dprev = 0;
    for (let i = 0; i < n; i++) {
      const v = r.v();
      if (enc === 'uv') a[i] = v;
      else if (enc === 'o') a[i] = v - 1;
      else if (enc === 'sv') a[i] = unzz(v);
      else if (enc === 'd1') a[i] = prev += unzz(v);
      else { dprev += unzz(v); a[i] = prev += dprev; } // (d2)
    }
    out[name] = a;
  }
  return out;
}

// the network: its routes and stops (what a day needs); the shapes' geometry, their segments, with `geometry` (#1017)
export async function readNetwork(buffer, { geometry = false } = {}) {
  const { kind, sections, meta } = await readFile(buffer);
  if (kind !== NETWORK) throw new Error('not a network pack');
  const strings = readStrings(sections.get('strings')), spec = COLUMNS[NETWORK];
  return { meta, routes: columns(sections.get('routes'), spec.routes, strings), stops: columns(sections.get('stops'), spec.stops, strings),
    shapes: columns(sections.get('shapes'), spec.shapes, strings),
    segments: geometry ? columns(sections.get('segments'), spec.segments, strings) : null };
}

export async function readTimetable(buffer) {
  const { kind, sections, meta } = await readFile(buffer);
  if (kind !== TIMETABLE) throw new Error('not a timetable pack');
  const strings = readStrings(sections.get('strings')), spec = COLUMNS[TIMETABLE], out = { meta };
  for (const name of Object.keys(spec)) out[name] = columns(sections.get(name), spec[name], strings);
  return out;
}

const iso = (ymd) => `${ymd.slice(0, 4)}-${ymd.slice(4, 6)}-${ymd.slice(6, 8)}`;

// the day's shapes as src/gtfsRuns.js dayShapes gives them: each its segments' points one after another (a segment
// holds both its ends: the joints twice), in degrees from the pack's lattice; the stops of the trams' sequences
function packShapes(net, q, seqAt, byShape) {
  const L = net.meta.lattice || 100000, G = net.segments, H = net.shapes, S = net.stops, R = net.routes;
  if (!G) throw new Error('the network was read without its geometry');
  const segAt = new Float64Array(G.points.length + 1), refAt = new Float64Array(H.segments.length + 1);
  for (let i = 0; i < G.points.length; i++) segAt[i + 1] = segAt[i] + G.points[i];
  for (let i = 0; i < H.segments.length; i++) refAt[i + 1] = refAt[i] + H.segments[i];
  const shapes = [];
  for (const [h, s] of byShape) {
    const pts = [];
    for (let r = refAt[h]; r < refAt[h + 1]; r++) {
      const g = H.segment[r];
      for (let p = segAt[g]; p < segAt[g + 1]; p++) pts.push([pts.length, G.lat[p] / L, G.lon[p] / L]);
    }
    shapes.push(shapeOut({ ...s, pts }));
  }
  const places = {}, stopNames = {};
  for (let si = 0; si < q.route.length; si++) {
    if (R.mode[q.route[si]] !== 0) continue;
    for (let i = 0; i < q.stops[si]; i++) {
      const st = q.stop[seqAt[si] + i], id = S.id[st];
      if (!(id in places)) { places[id] = [S.lat[st] / L, S.lon[st] / L]; stopNames[id] = S.name[st]; }
    }
  }
  return { shapes, places, stopNames };
}
const dayIndex = (first, date) => Math.round((Date.parse(`${date}T12:00:00Z`) - Date.parse(`${iso(first)}T12:00:00Z`)) / 86400000);

// The pack's first and last day (YYYYMMDD) from its meta.
export function packDays(tt) {
  const d = new Date(`${iso(tt.meta.first)}T12:00:00Z`);
  d.setUTCDate(d.getUTCDate() + tt.meta.days - 1);
  return { start: tt.meta.first, end: d.toISOString().slice(0, 10).replaceAll('-', '') };
}

// A day of the pack as the timetable worker gives one from a GTFS zip: { date, runs, trips, layout } and, with `calls`,
// names and calls; with `ids`, stopIds and callStops; with `shapes`, the day's tram shapes, the trams' stops' places
// and names (src/gtfsRuns.js dayShapes; the network read with its geometry) (src/gtfsRunsWorker.js). `date`
// (YYYY-MM-DD) outside the pack: its first day. The trams only (mode 0), as the GTFS reading.
export function packDay(net, tt, date, { calls = false, ids = false, shapes = false, boardStops = [] } = {}) {
  const { meta } = tt;
  let di = date ? dayIndex(meta.first, date) : 0;
  if (!(di >= 0 && di < meta.days)) di = 0;
  const day = iso(new Date(Date.parse(`${iso(meta.first)}T12:00:00Z`) + di * 86400000).toISOString().slice(0, 10).replaceAll('-', ''));
  const on = (mask) => (mask[di >> 3] >> (di & 7)) & 1;
  const masks = tt.calendars.masks, R = net.routes, S = net.stops, q = tt.sequences, pr = tt.profiles, tr = tt.trips;
  const units = meta.units;
  // the sequences' and profiles' offsets into their columns
  const seqAt = new Float64Array(q.route.length);
  for (let i = 0, p = 0; i < q.route.length; i++) { seqAt[i] = p; p += q.stops[i]; }
  const profAt = new Float64Array(2 * pr.sequence.length);
  for (let i = 0, rp = 0, dp = 0; i < pr.sequence.length; i++) {
    const n = q.stops[pr.sequence[i]];
    profAt[2 * i] = rp; profAt[2 * i + 1] = dp;
    rp += n - 1; dp += n;
  }
  const idOf = (k) => (tr.idKind[k] === 1 ? `${tr.idLine[k]}_${tr.idNumber[k]}_${tr.idDate[k]}` : tr.idText[k]);
  // The host pack includes all modes. Keep the tram simulation unchanged. Only decode other
  // trips that actually call at a platform with a board (#1572), in this same worker pass.
  const signIcons = new Map(), headIcons = new Map();
  const boards = new Map(boardStops.map((id) => [id, []])), atBoard = new Set();
  if (boards.size) {
    for (let si = 0; si < q.route.length; si++) {
      for (let j = seqAt[si]; j < seqAt[si] + q.stops[si] - 1; j++) {
        if ((q.flags[j] & 3) !== 1 && boards.has(S.id[q.stop[j]])) {
          atBoard.add(si);
          break;
        }
      }
    }
  }
  const trips = [], tripCalls = [], lineOf = new Map(), byShape = new Map();
  for (let k = 0; k < tr.profile.length; k++) {
    if (!on(masks[tr.calendar[k]])) continue;
    const pi = tr.profile[k], si = pr.sequence[pi], route = q.route[si];
    const tram = R.mode[route] === 0, board = atBoard.has(si);
    if (!tram && !board) continue;
    const u = units[String(R.mode[route])], n = q.stops[si], s0 = seqAt[si], rp = profAt[2 * pi], dp = profAt[2 * pi + 1];
    let t = tr.start[k] * u;
    const cs = [], id = idOf(k), line = R.short[route], low = lowFloor(tr.flags[k] >> 1 & 3);
    if (boards.size && tram && tr.icons?.[k]) headIcons.set(id, tr.icons[k]);
    let dep0 = 0, arrN = 0;
    for (let i = 0; i < n; i++) {
      if (i) t += pr.run[rp + i - 1] * u;
      const arr = t;
      t += pr.dwell[dp + i] * u;
      if (i === 0) dep0 = t;
      if (i === n - 1) arrN = arr;
      if (tram) cs.push(q.stop[s0 + i], t);
      if (boards.size && tram && q.icons?.[s0 + i]) signIcons.set(S.id[q.stop[s0 + i]], q.icons[s0 + i]);
      if (board && i < n - 1 && (q.flags[s0 + i] & 3) !== 1) {
        const calls = boards.get(S.id[q.stop[s0 + i]]);
        if (calls) calls.push([id, t, line, q.headsign[s0 + i] || tr.headsign[k] || S.name[q.stop[s0 + n - 1]], low, S.name[q.stop[s0 + i + 1]]]);
      }
    }
    if (!tram) continue;
    lineOf.set(id, line);
    trips.push([id, line, S.name[cs[0]], dep0, S.name[cs[cs.length - 2]], arrN, tr.headsign[k],
      q.shape[si] >= 0 ? net.shapes.id[q.shape[si]] : '', low]);
    tripCalls.push(cs);
    if (shapes && q.shape[si] >= 0) { // (its shape: its line, direction and pull-in or pull-out by the calls' operation types)
      let s = byShape.get(q.shape[si]);
      if (!s) byShape.set(q.shape[si], (s = { shape: net.shapes.id[q.shape[si]], route: line, route_id: R.id[route], direction: tr.flags[k] & 1, trips: 0, pullIn: 0, pullOut: 0 }));
      s.trips++;
      if (q.flags[s0 + n - 1] >> 4 === 8) s.pullIn++;
      if (q.flags[s0] >> 4 === 7) s.pullOut++;
    }
  }
  // the runs of the chaining that holds the day
  const ru = tt.runs, runs = [];
  let layout = null;
  for (let c = 0, ri = 0, si = 0, ti = 0; c < ru.calendar.length; c++) {
    const take = on(masks[ru.calendar[c]]), seq = new Map();
    for (let j = 0; j < ru.runs[c]; j++, ri++) {
      const vehicles = [];
      let all = [];
      for (let x = 0; x < ru.stretches[ri]; x++, si++) {
        const m = ru.stretchTrips[si], ids = [];
        for (let y = 0; y < m; y++, ti++) ids.push(idOf(ru.trip[ti]));
        if (take) vehicles.push({ trips: ids, depot: ru.stretchDepot[si] || null, depotIn: ru.stretchDepotIn[si] || null, digit: ru.stretchDigit[si] || null });
        all = all.concat(ids);
      }
      if (!take) continue;
      const group = ru.group[ri];
      seq.set(group, (seq.get(group) || 0) + 1);
      if (ru.order[ri]) layout = ru.order[ri];
      runs.push({ group, order: seq.get(group), number: ru.number[ri], numberBy: 'pack', night: !!ru.night[ri],
        depot: ru.depot[ri] || null, digit: ru.digit[ri] || null, how: ru.evidence[ri], stitches: ru.stitches[ri],
        trips: all, vehicles, lines: [...new Set(all.map((id) => lineOf.get(id)).filter(Boolean))] });
    }
  }
  // (the feed the day came from: the newest of the sources whose days hold it, by its release day, YYYYMMDD)
  const ymd = day.replaceAll('-', '');
  const src = (meta.sources || []).filter((x) => !x.layout && x.first <= ymd && ymd <= x.last).sort((a, b) => b.first.localeCompare(a.first))[0];
  const out = { date: day, runs, trips, layout, pack: true, source: src ? src.released || src.first : null };
  if (boards.size) out.boards = boards;
  if (shapes) Object.assign(out, packShapes(net, q, seqAt, byShape));
  if (calls) {
    const index = new Map(), names = [];
    const ix = (s) => { const nm = S.name[s]; if (!index.has(nm)) { index.set(nm, names.length); names.push(nm); } return index.get(nm); };
    out.names = names;
    out.calls = tripCalls.map((cs) => Int32Array.from(cs, (v, i) => (i % 2 ? v : ix(v))));
    if (ids) {
      const at = new Map(), stopIds = [];
      const iy = (s) => { if (!at.has(s)) { at.set(s, stopIds.length); stopIds.push(S.id[s]); } return at.get(s); };
      out.stopIds = stopIds;
      if (boards.size) { out.signIcons = signIcons; out.headIcons = headIcons; }
      out.callStops = tripCalls.map((cs) => Int32Array.from({ length: cs.length / 2 }, (_, i) => iy(cs[2 * i])));
    }
  }
  return out;
}
