// SPDX-License-Identifier: AGPL-3.0-or-later
// Vehicle runs from a GTFS zip off the page's thread (src/gtfsRuns.js, #985): a 52 MB feed takes a few seconds to read.
//
// In: { id, buffer: the zip's ArrayBuffer (transferred), date: 'YYYY-MM-DD' or null (the feed's first day), orFirstDay
// (a date the feed does not cover falls back to its first day), facts: data/truth.json vehicleRuns }.
// Out: { id, date, runs, trips: [[trip id, line, first stop's name, departure s], ...] (the active ones), ms } or
// { id, error }.
import { readFeed, vehicleRuns } from './gtfsRuns.js';

self.onmessage = async ({ data }) => {
  const t0 = performance.now();
  try {
    const feed = await readFeed(data.buffer, data.date || null, { orFirstDay: !!data.orFirstDay });
    const runs = vehicleRuns(feed, data.facts);
    const trips = feed.trips.filter((t) => t.active).map((t) => [t.id, t.line, feed.stops.get(t.first)?.name ?? '', t.dep]);
    self.postMessage({ id: data.id, date: feed.date, runs, trips, ms: Math.round(performance.now() - t0) });
  } catch (e) {
    self.postMessage({ id: data.id, error: String(e?.message || e) });
  }
};
