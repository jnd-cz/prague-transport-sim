// SPDX-License-Identifier: AGPL-3.0-or-later
// Dev check (not part of the game): the line game's lints that read only the track (tools/lint.js), on a run of the
// city's page (#1308), over the city's track graph where the run's route goes. In a page with a run begun
// (tools/bench/city_run.js open):
//   const { lint } = await import('/tools/bench/city_lint.js'); await lint()
// Seedless: the city's tracks and the run's route, not a drive. The checks, as the line game's (their rules in
// tools/lint.js):
//   trackRadius, trackCorners, trackJoins  the city's track records (src/rideGame.js `data.tracks`, src/cityTracks.js) of
//                                          the edges the run's route passes, their own points (not a resample: a circle
//                                          through points interpolated between them reads a curve tighter)
//   steppedCurves                          the run's route, its points every 0.5 m (`s` from the run's start)
//   verticalCurves                         the run's route's grade (the ride's heights, src/freeRide.js)
// Not here: the lints of a line game's own build, which the city's page has none of (its stops' and signals' facts, the
// opposite track, the bridges and decks, the catenary, the buildings' footprints, the lanes' quality), and those of
// the drawn world (trees, the ground drawn and hidden, the rails' visibility), which on the city's page depend on the
// tiles loaded round the camera.
// `covered`: what the lints read: the route's km (the ride's route reaches 4 km ahead of the tram, src/freeRide.js
// AHEAD: a run longer than that is read only so far), its edges and their track records.
import { trackRadius, trackCorners, trackJoins, steppedCurves, verticalCurves, loadTruth, geometryFact } from '../lint.js';

const STEP = 0.5; // m between the route's points

export async function lint() {
  const A = window.ride, G = A?.game, ride = A?.ride, L = ride?.line;
  if (!G || !ride) throw new Error('no ride on this page: open a run first (tools/bench/city_run.js open)');
  const t0 = performance.now(), truth = await loadTruth();
  const s0 = L ? L.s0 : ride.s, s1 = Math.min(ride.route.length, L ? L.s1 : ride.route.length);
  const edges = new Set(ride.route.pieces.filter((p) => p.s1 > s0 && p.s0 < s1).map((p) => p.edge));
  const tracks = (G.data.tracks || []).filter((t) => edges.has(t.e));
  const path = [];
  for (let s = s0; s <= s1; s += STEP) { const q = ride.at(s); path.push([q[0], q[1]]); }
  // (the lints' view of a line game: the route's own points for the curves drawn in steps; the track records alone for
  // the radius and the corners, as the build drew them)
  const route = { length: s1 - s0, ground: { profile: { grade: (s) => ride.grade(s0 + s) } } };
  const steps = { data: { line: 'city', path, pathBack: null }, route };
  const drawn = { data: { line: 'city', path: null, pathBack: null, tracks }, route };
  const checks = {
    steppedCurves: steppedCurves(steps),
    verticalCurves: verticalCurves(steps, geometryFact(truth, 'vertical-radius-street')),
    trackRadius: trackRadius(drawn, geometryFact(truth, 'min-radius-network'), geometryFact(truth, 'min-radius-passenger')),
    trackCorners: trackCorners(drawn),
    trackJoins: trackJoins(drawn),
  };
  return { line: 'city', covered: { km: +((s1 - s0) / 1000).toFixed(2), whole: !L || s1 >= L.s1, edges: edges.size, tracks: tracks.length },
    secs: Math.round((performance.now() - t0) / 100) / 10, checks };
}
