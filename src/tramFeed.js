// SPDX-License-Identifier: AGPL-3.0-or-later
// The trams' part of a GTFS zip, made in the page (#985): what tools/tram_feed.py makes for the pinned feed, for a zip
// the player loads, so the browser keeps a few MB of it instead of PID's 52 MB (src/timetables.js). The same rule and
// the same files, each kept row as the source wrote it, in its order (tools/test_gtfs_runs_js.py holds the two to the
// same text); the zip's deflate is the browser's own, so its bytes differ from the tool's.
import { zipEntries, eachRow } from './gtfsRuns.js';
import { crc32 } from './buildId.js';

const FILES = ['feed_info.txt', 'agency.txt', 'routes.txt', 'trips.txt', 'stop_times.txt', 'stops.txt', 'calendar.txt',
  'calendar_dates.txt', 'shapes.txt'];

// { files: Map(name -> text), start, end } (start, end: the feed's first and last day, YYYYMMDD, from feed_info.txt)
export async function tramCut(buffer) {
  const entries = zipEntries(buffer), files = new Map();
  const keep = async (name, test) => {
    if (!entries.has(name)) return;
    let head = null;
    const rows = [];
    await eachRow(entries, name, (r, c, raw) => { if (test(r, c)) rows.push(raw + '\n'); }, (h) => { head = h; });
    if (head) files.set(name, `${head.join(',')}\n${rows.join('')}`);
  };
  const routes = new Set(), agencies = new Set();
  await keep('routes.txt', (r, c) => {
    if (r[c.route_type] !== '0') return false;
    routes.add(r[c.route_id]);
    agencies.add(c.agency_id !== undefined ? r[c.agency_id] : '');
    return true;
  });
  await keep('agency.txt', (r, c) => agencies.has(c.agency_id !== undefined ? r[c.agency_id] : '') || (agencies.size === 1 && agencies.has('')));
  const trips = new Set(), services = new Set(), shapes = new Set();
  await keep('trips.txt', (r, c) => {
    if (!routes.has(r[c.route_id])) return false;
    trips.add(r[c.trip_id]);
    services.add(r[c.service_id]);
    shapes.add(c.shape_id !== undefined ? r[c.shape_id] : '');
    return true;
  });
  const stops = new Set();
  await keep('stop_times.txt', (r, c) => {
    if (!trips.has(r[c.trip_id])) return false;
    stops.add(r[c.stop_id]);
    return true;
  });
  const parents = new Set();
  if (entries.has('stops.txt')) {
    await eachRow(entries, 'stops.txt', (r, c) => {
      if (stops.has(r[c.stop_id]) && c.parent_station !== undefined && r[c.parent_station]) parents.add(r[c.parent_station]);
    });
  }
  await keep('stops.txt', (r, c) => stops.has(r[c.stop_id]) || parents.has(r[c.stop_id]));
  await keep('calendar.txt', (r, c) => services.has(r[c.service_id]));
  await keep('calendar_dates.txt', (r, c) => services.has(r[c.service_id]));
  await keep('shapes.txt', (r, c) => shapes.has(r[c.shape_id]));
  let start = null, end = null;
  await keep('feed_info.txt', (r, c) => { start = r[c.feed_start_date] || null; end = r[c.feed_end_date] || null; return true; });
  return { files, start, end };
}

async function deflate(bytes) {
  const s = new Blob([bytes]).stream().pipeThrough(new CompressionStream('deflate-raw'));
  return new Uint8Array(await new Response(s).arrayBuffer());
}

// a zip of the files (in FILES' order, as tools/tram_feed.py writes them: deflated, dated 2000-01-01)
export async function zipFiles(files) {
  const enc = new TextEncoder(), parts = [], central = [];
  let offset = 0;
  const DATE = ((2000 - 1980) << 9) | (1 << 5) | 1;
  for (const name of FILES) {
    if (!files.has(name)) continue;
    const data = enc.encode(files.get(name)), comp = await deflate(data), nm = enc.encode(name), crc = parseInt(crc32(data), 16); // (crc32 gives 8 hex digits)
    const head = (sig, extra) => {
      const h = new DataView(new ArrayBuffer(extra ? 46 : 30));
      let p = 0;
      const u32 = (v) => { h.setUint32(p, v, true); p += 4; }, u16 = (v) => { h.setUint16(p, v, true); p += 2; };
      u32(sig);
      if (extra) u16(20);          // (made by)
      u16(20); u16(0); u16(8); u16(0); u16(DATE); // version, flags, deflate, time, date
      u32(crc); u32(comp.length); u32(data.length); u16(nm.length); u16(0);
      if (extra) { u16(0); u16(0); u16(0); u32(0); u32(offset); } // comment, disk, attributes, its local header
      return new Uint8Array(h.buffer);
    };
    central.push(head(0x02014b50, true), nm);
    const local = head(0x04034b50, false);
    parts.push(local, nm, comp);
    offset += local.length + nm.length + comp.length;
  }
  const cdSize = central.reduce((n, a) => n + a.length, 0), count = central.length / 2;
  const end = new DataView(new ArrayBuffer(22));
  end.setUint32(0, 0x06054b50, true);
  end.setUint16(8, count, true); end.setUint16(10, count, true);
  end.setUint32(12, cdSize, true); end.setUint32(16, offset, true);
  return new Blob([...parts, ...central, new Uint8Array(end.buffer)], { type: 'application/zip' });
}
