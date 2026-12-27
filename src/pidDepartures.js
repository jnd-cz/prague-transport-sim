// SPDX-License-Identifier: AGPL-3.0-or-later
// Next six departures at one GTFS platform (#1572). The worker gives only board calls,
// including non-trams at that same stop ID in an all-mode timetable. A call stays on its service
// day's timeline through 24:xx. Do not invent tomorrow's trips by wrapping today's at 00:00.
const LIMIT = 60 * 60;

export function nextDepartures(calls, id, site, game, lineTrip = null) {
  const now = game.clock, live = new Map(), rows = [];
  for (const n of game.trams?.near.values() ?? []) {
    if (n.move.trip) live.set(n.move.trip.id, n);
  }
  // The player's tram is driven off its own stop list. Keep a late call until the tram leaves
  // (and take an early departure off immediately), even if the schedule has passed it.
  const mine = new Map(), next = game.stops?.[game.nextStop];
  for (const st of game.stops ?? []) {
    const trip = game.run?.trips[st.trip]?.id ?? lineTrip;
    if (trip && st.sched != null && (st.id === id || (lineTrip && !st.id))) mine.set(trip + '/' + st.sched, st);
  }
  for (const [trip, dep, line, destination, low, toward] of calls) {
    const ours = mine.get(trip + '/' + dep), ai = live.get(trip);
    let at = dep;
    if (ours) {
      if (ours.done || ours.departClock != null || ours.i < game.nextStop) continue;
      if (next?.sched != null) at += Math.max(0, now - next.sched);
    } else if (ai) {
      if (ai.tau >= dep) continue;
      at += ai.late;
    }
    const seconds = at - now;
    if (seconds < 0 || seconds >= LIMIT) continue;
    rows.push({ trip, line, destination, low, seconds, arrow: site.arrows?.[toward], source: ours ? 'player' : ai ? 'simulated' : 'timetable' });
  }
  rows.sort((a, b) => a.seconds - b.seconds);
  return rows.slice(0, 6);
}
