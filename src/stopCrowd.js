// SPDX-License-Identifier: AGPL-3.0-or-later
// A stop's crowd for the tram coming (#1203): how many wait, the share of those aboard who get off, how many come while it
// stands, and those waiting for other lines. One rule for the line game (src/game.js _initStops) and a run on the city's
// page (src/rideGame.js), the draws in the line game's order from the caller's stream, so the line game's drives stay as
// they were (#249). The busy middle of a trip (its stops from a quarter to 70 % along) brings more; the time of day's
// demand (DEMAND) scales them. A trip's last stop: everybody off, nobody on. Walkers do not come to it yet: the drawn
// `waiting` and `come` stand in for them until the city's walkers join (#1322, #1193).

// Passenger demand by time of day (weekday): morning and afternoon peaks, quiet nights.
const DEMAND = [[0, 0.3], [5, 0.35], [6, 1.0], [7, 2.2], [8.5, 2.3], [9.5, 1.3], [11, 1.0], [14, 1.3],
  [15.5, 2.0], [17.5, 2.0], [19, 1.1], [21, 0.7], [23, 0.4], [24, 0.3]];
export function demandAt(sec) {
  const h = ((sec / 3600) % 24 + 24) % 24;
  for (let i = 1; i < DEMAND.length; i++) {
    const [h1, v1] = DEMAND[i], [h0, v0] = DEMAND[i - 1];
    if (h <= h1) return v0 + ((v1 - v0) * (h - h0)) / (h1 - h0);
  }
  return 0.3;
}

// stop i of a trip's n (r: the stream; request: a request stop; sched: its time in the timetable; others: how many other
// lines stop there, null where unknown: two): { waiting, alightFrac, come (those coming while the tram stands, on the mean
// at demand 1: _comeTo), ambient (waiting for other lines, drawn only) }
export function crowdAt(r, i, n, { request = false, sched, others = null } = {}) {
  const central = i > n * 0.25 && i < n * 0.7 ? 1 : 0;
  const demand = demandAt(sched); // peak hours bring crowds
  let waiting = Math.floor(r() * (8 + central * 14) * demand);
  if (request && r() < 0.55) waiting = 0;
  let alightFrac = 0.08 + r() * 0.25 + central * 0.05;
  // (the late runners' draws, kept so that the stream after them stays: they are drawn no more, those walking in who see the
  // tram and can still catch it run, src/game.js _updateRunners; #249)
  if (r() < 0.35) r();
  r();
  if (request && r() < 0.5) alightFrac = 0;
  // (#249: how many wait for us here on the mean at demand 1, the draw's above: those coming while we stand)
  const come = i === n - 1 ? 0 : (4 + central * 7) * (request ? 0.45 : 1);
  // those waiting for other lines (drawn only: src/gameView.js), who stay when we leave: only where other lines stop, more with
  // more lines and at busier times; without the lines, two others (one draw either way: the stream after it stays)
  const o = others ?? 2, u = r();
  const ambient = o === 0 ? 0 : request ? Math.floor(u * 2) : Math.floor(u * o * (3 + central * 3) * demand);
  if (i === n - 1) { waiting = 0; alightFrac = 1; }
  return { waiting, alightFrac, come, ambient };
}
