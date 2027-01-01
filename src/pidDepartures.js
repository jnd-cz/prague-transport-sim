// SPDX-License-Identifier: AGPL-3.0-or-later
// Next six departures at one GTFS platform (#1572). The worker gives only board calls,
// including non-trams at that same stop ID in an all-mode timetable. A call stays on its service
// day's timeline through 24:xx. Do not invent tomorrow's trips by wrapping today's at 00:00.
const LIMIT = 60 * 60;
const PACE = 5; // m/s between two stops no tram of the day runs between, its stands counted (trams' mean, 18 km/h)

// The seconds a tram of `day` takes from each of a ride's `stops` (platforms' ids, in order) to the next, departure to
// departure: the median of the day's trips calling at both one after the other, null where there is none.
export function rideLegs(stops, day) {
  const pairs = new Map(stops.slice(1).map((id, k) => [stops[k] + '>' + id, []]));
  day?.callStops?.forEach((calls, i) => {
    for (let c = 1; c < calls.length; c++) {
      pairs.get(day.stopIds[calls[c - 1]] + '>' + day.stopIds[calls[c]])?.push(day.calls[i][2 * c + 1] - day.calls[i][2 * c - 1]);
    }
  });
  return stops.slice(1).map((id, k) => {
    const t = pairs.get(stops[k] + '>' + id).sort((a, b) => a - b);
    return t.length ? t[t.length >> 1] : null;
  });
}

// The player's ride with no trip of the day (src/platformRide.js) as a row of platform `id`, or null (#1665; the
// maintainer, 2026-12-31: the board shows a trip that takes passengers and whose route is known). It takes them on a run
// it still follows (game.onRun), at each stop but its last, until it leaves there. Its time is an expected one: what is
// left of the way to the next stop at the timetable's pace (run.legs, rideLegs), then the legs on to this one.
function rideRow(id, game) {
  const { stops, run } = game;
  if (!run || !game.onRun || !stops?.length) return null;
  const leg = (a, b) => run.legs?.[a.n] ?? (b.target - a.target) / PACE;
  let seconds = 0;
  for (let i = game.nextStop; i < stops.length; i++) {
    const st = stops[i], before = stops[i - 1];
    if (i > game.nextStop) seconds += leg(before, st);
    else if (!st.arrived) {
      const left = Math.max(0, st.target - game.tram.s);
      seconds = before ? Math.min(1, left / (st.target - before.target)) * leg(before, st) : left / PACE;
    }
    if (st.id !== id || st.sched !== null || st.last || st.done || st.departClock != null) continue;
    const trip = run.trips[st.trip];
    return { trip: trip.id, line: trip.line, destination: trip.head, low: 2, seconds, toward: stops[i + 1].name, source: 'ride' };
  }
  return null;
}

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
  // A turn seen on a short working need not apply to services continuing through the same next stop.
  const arrowTo = (toward, destination) => {
    const hint = site.arrows?.[toward];
    return typeof hint === 'string' ? hint : hint && hint.destination === destination ? hint.arrow : undefined;
  };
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
    rows.push({ trip, line, destination, low, seconds, arrow: arrowTo(toward, destination), source: ours ? 'player' : ai ? 'simulated' : 'timetable' });
  }
  // (in the order of time among the timetable's, which all stay: only a seventh row is off the board)
  const ride = rideRow(id, game);
  if (ride && ride.seconds < LIMIT) {
    const { toward, ...row } = ride;
    rows.push({ ...row, arrow: arrowTo(toward, row.destination) });
  }
  rows.sort((a, b) => a.seconds - b.seconds);
  return rows.slice(0, 6);
}
