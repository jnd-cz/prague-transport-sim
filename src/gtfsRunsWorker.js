// SPDX-License-Identifier: AGPL-3.0-or-later
// Vehicle runs from a GTFS zip off the page's thread (src/gtfsRuns.js, #985): a 52 MB feed takes a few seconds to read.
//
// In: { id, buffer: the zip's ArrayBuffer (transferred), date: 'YYYY-MM-DD' or null (the feed's first day), orFirstDay
// (a date the feed does not cover falls back to its first day), facts: data/truth.json vehicleRuns, layouts: run orders the
// day may borrow, [{ name, pieces }] (tools/timetable.php's order files; #1201) }. Out also: layout, the borrowed one's name or null.
// Out: { id, date, runs, trips: [[trip id, line, first stop's name, departure s, last stop's name, arrival s,
// headsign, shape id, 1 where the feed names it low-floor, 0 where not, undefined where it does not say (#1520)], ...] (the active ones), and with `calls` asked: names (the stops' names) and calls[i], trip i's
// [name index, departure s, ...]; with `ids` too: stopIds (the stops' GTFS IDs) and callStops[i], trip i's stops as
// indices into them (src/cityRuns.js matches them to a route's stops), ms } or { id, error }. With `pack` ({ network,
// timetable }: the host's timetable pack, src/timetablePack.js) in place of `buffer`: the same, for its day. With
// `shapes` asked: the day's tram shapes, the trams' stops' places and names (src/gtfsRuns.js dayShapes, #1017).
import { readFeed, vehicleRuns, chooseLayout, dayShapes } from './gtfsRuns.js';
import { readNetwork, readTimetable, packDay } from './timetablePack.js';

self.onmessage = async ({ data }) => {
  const t0 = performance.now();
  try {
    if (data.pack) { // (the host's timetable pack, #1210: its day as packed, the runs chained on the host)
      const [net, tt] = await Promise.all([readNetwork(data.pack.network, { geometry: !!data.shapes }), readTimetable(data.pack.timetable)]);
      const out = { id: data.id, ...packDay(net, tt, data.date || null, { calls: !!data.calls, ids: !!data.ids, shapes: !!data.shapes, boardStops: data.boardStops }) };
      out.ms = Math.round(performance.now() - t0);
      self.postMessage(out);
      return;
    }
    const feed = await readFeed(data.buffer, data.date || null, { orFirstDay: !!data.orFirstDay, stopTimes: !!data.calls, boardStops: data.boardStops });
    const lay = chooseLayout(feed.trips, data.layouts);
    const runs = vehicleRuns(feed, data.facts, lay ? { layout: lay.pieces } : {});
    const active = feed.trips.filter((t) => t.active), name = (id) => feed.stops.get(id)?.name ?? '';
    const trips = active.map((t) => [t.id, t.line, name(t.first), t.dep, name(t.last), t.arr, t.head ?? '', t.shape ?? '', t.low]);
    const out = { id: data.id, date: feed.date, runs, trips, layout: lay ? lay.name : null };
    if (feed.boards) out.boards = feed.boards;
    if (data.calls) {
      const index = new Map(), names = [];
      const ix = (id) => { const n = name(id); if (!index.has(n)) { index.set(n, names.length); names.push(n); } return index.get(n); };
      out.names = names;
      out.calls = active.map((t) => Int32Array.from(t.calls, (v, i) => (i % 2 ? v : ix(v))));
      if (data.ids) {
        const at = new Map(), ids = [];
        const iy = (id) => { if (!at.has(id)) { at.set(id, ids.length); ids.push(id); } return at.get(id); };
        out.stopIds = ids;
        if (feed.boards) { out.signIcons = feed.signIcons; out.headIcons = feed.headIcons; }
        out.callStops = active.map((t) => Int32Array.from({ length: t.calls.length / 2 }, (_, i) => iy(t.calls[2 * i])));
      }
    }
    if (data.shapes) Object.assign(out, await dayShapes(data.buffer, feed)); // (the day's shapes, #1017)
    out.ms = Math.round(performance.now() - t0);
    self.postMessage(out);
  } catch (e) {
    self.postMessage({ id: data.id, error: String(e?.message || e) });
  }
};
