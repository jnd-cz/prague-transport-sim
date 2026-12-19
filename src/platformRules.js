// SPDX-License-Identifier: AGPL-3.0-or-later
// Where the tram platforms are and what kind each of our stops is (#419, #228, #1058): the rules' part of the
// platforms, as plain objects, read from the build's stop records (data/city.placement.json `stops`,
// tools/stop_platform.py: each stop's platform along its own track, for any route and direction; src/cityLists.js
// reads them along the line's route and its back route). The tiles draw them (src/tileObjects.js _platforms).
import { rng } from './random.js';

// the most people of one stop's crowd that stand there (src/gameView.js draws them; above it they are counted only)
export const CROWD_MAX = 55;
// m right of the track: the band at a stop with no record of the city's (tools/stop_platform.py BARE)
const BARE = [1.5, 3.9];
// m: the stretch a stop with no platform's ends takes along its track (two T3 cars)
const NO_ENDS = 30;

// The platforms of both directions: game.platforms ({ rt, back, s0, s1, side, inner, outer, name, id, kerb, surveyed }:
// src/traffic.js reads where the oncoming trams stop, tools/lint.js the lanes through them). Each stop the route or the
// back route passes its own way, by its platform's ends along it; always on the right, the doors' side. A stop with no
// platform's ends (a sign on a sidewalk with no platform: Staroměstská on Mánesův most; ends past the route's own end:
// Sídliště Modřany for line 17's trams back) is NO_ENDS m back from 1 m past its stop point, so that a tram's front
// stops at the sign (src/traffic.js: 1 m before the end); not one the route begins at. kerb: a Vienna-type stop's kerb, m right of the track.
export function platformsOf({ data, route, backRoute }) {
  const P = data.cityPlatforms, out = [];
  if (!P) return out; // (?lists=line: the line's own lists, no platforms)
  for (const [list, rt] of [[P.route, route], [P.back, backRoute]]) {
    if (!rt) continue;
    for (const c of list) {
      const ends = c.p0 != null && c.p1 != null, at = c.sign ?? c.s;
      // (a later pass of a stop met before; one the route begins at, its platform behind the route's first metre)
      if (c.pass || (!ends && at < NO_ENDS)) continue;
      out.push({ rt, back: rt !== route, s0: ends ? Math.min(c.p0, c.p1) : Math.max(0, at + 1 - NO_ENDS), s1: ends ? Math.max(c.p0, c.p1) : at + 1, side: -1, inner: c.inner ?? BARE[0], outer: c.outer ?? BARE[1],
        name: c.name, id: c.id, kerb: c.vienna ?? null, surveyed: !!c.surveyed });
    }
  }
  return out;
}

// One of our stops' kind, once from its record (src/cityLists.js gives a line's stop its city record, `city`):
// stop.vienna (boarding from the sidewalk: stop.kerb its offset); stop.band and stop.walk: where people stand there and
// how our passengers walk (#249, stopWalk). A stop with no record (a terminus the route's pieces stop short of,
// ?lists=line): the line file's stop type, the band BARE.
export function stopOf({ stop, data }) {
  const st = data.stops[stop.i];
  platformOf(stop, st.city ?? null, st.vienna ?? null);
}

// one stop's platform from the city's record of it (c: { vienna, band }, src/placementAlong.js stops; null: none, the stop's
// own kerb or none): a run's stops on the city's page take theirs so (src/rideGame.js, #1203)
export function platformOf(stop, c, kerb = null) {
  stop.kerb = c ? c.vienna ?? null : kerb;
  stop.vienna = stop.kerb !== null;
  stop.band = c?.band ? c.band : stop.vienna ? [stop.kerb, stop.kerb + 2] : BARE;
  stop.walk = stopWalk(stop);
}

// How our passengers walk at a stop (#249; the maintainer, 2026-11-29: those getting off "should keep walking within the platform
// or sidewalk area, cross the road only when getting off at vienna/street level type of stop"), m right of the track:
// - lane: where those off walk along to the platform's end (src/passengerView.js): on the platform 1.4-2.2 m in from its inner
//   edge and 0.55 m short of the outer one; at a Vienna-type stop on the sidewalk, 0.9 m past the kerb (across the car lane);
// - wait: the deepest row of those waiting beside the doors (src/passengers/consist.js waitDepth): 0.35 m short of the outer edge
//   and 0.45 m short of the lane, so that those off pass behind them; at a Vienna-type stop on the road by the tram, 0.5 m short
//   of the kerb (the cars wait behind the tram).
export function stopWalk(stop) {
  const [inner, outer] = stop.band;
  if (stop.vienna) return { lane: stop.kerb + 0.9, wait: stop.kerb - 0.5, vienna: true };
  const lane = inner + Math.max(1.4, Math.min(2.2, outer - inner - 0.55));
  return { lane, wait: Math.min(outer - 0.35, lane - 0.45), vienna: false };
}

// When a stop's crowd sets off for the doors (#945): as the tram rolls in, at most v m/s, near m or less before its stop point.
// At a stop on the roadway (stop.vienna) the places beside the doors are in the car lane: people wait behind the kerb and step
// out only as the tram comes to a stand (the maintainer, 2026-12-19). One that comes in faster, or stands short of there, has
// them set off on its arrival (src/rideGame.js, src/game.js). The tram's front at s, `to` the end of the stop's zone.
const COME = { v: 4.0, near: 60 }, COME_STREET = { v: 1.0, near: 3 };
export function crowdComes(st, s, v, to) {
  const c = st.vienna ? COME_STREET : COME;
  return Math.abs(v) <= c.v && s >= st.target - c.near && s <= to;
}

// Walking away from a door (#249, #1203): 1.3 m/s, a little either side of the stop's lane, towards it at
// most this share of a step (nearly straight across the car lane at a street stop). A walker joining the
// street turns to the access 4 m before it. The city steps these walks even when no frames are drawn.
const OFF_V = 1.3, OFF_SPREAD = 0.08, OFF_SIDE = 0.8, OFF_CROSS = 0.95, ACCESS_TURN = 4;
export function walkOff(st, s, lat, n, dir, end, access = null) {
  const w = st.walk;
  return { s, lat, dir, end, access, lane: -(w.lane + ((n % 5) - 2) * OFF_SPREAD), side: w.vienna ? OFF_CROSS : OFF_SIDE };
}

export function walkOffStep(a, dt) {
  if (a.access && Math.abs(a.end - a.s) < ACCESS_TURN) a.lane = a.access.lat;
  const step = OFF_V * dt;
  a.across = Math.max(-step * a.side, Math.min(step * a.side, a.lat - a.lane));
  a.ds = a.dir * Math.sqrt(step * step - a.across * a.across);
  a.lat -= a.across; a.s += a.ds;
  if (a.access) a.walked = (a.walked || 0) + step;
  return step;
}

// A crowd instance can change slots when the previous platform falls out of view. Identify the
// person by their place as drawn (the instance matrix holds single-precision coordinates).
export function crowdPerson(x, z) {
  const gx = Math.round(Math.fround(x) * 10), gz = Math.round(Math.fround(z) * 10);
  return { key: `s${gx},${gz}`, n: (Math.imul(gx, 73856093) ^ Math.imul(gz, 19349663)) >>> 0 };
}

// The people waiting at one of our stops, each where they stand: the first `count` of the stop's own stream (they stand where
// they stood), 2-26 m behind the stop point, across its band (#249: 0.9 m in from a platform's inner edge, 0.4 m past a
// Vienna-type stop's kerb, 1.6 m deep at most and 0.3 m short of the outer edge; it was 2.4-4 m right of the track at every
// stop, on the road at a Vienna-type one). src/gameView.js draws them; src/game.js sends those boarding to the doors nearest
// them. Each { along, lat (m, negative: right of the track), height (the box figure's scale), turn (0-1: which way they
// face, src/gameView.js) }
export function crowdPlaces(stop, count) {
  const r = rng(stop.i * 977), [b0, b1] = stop.band || [1.5, 4.3];
  const near = b0 + (stop.vienna ? 0.4 : 0.9), deep = Math.max(0.3, Math.min(1.6, b1 - 0.3 - near)), out = [];
  for (let k = 0; k < count; k++) out.push({ along: stop.target - 2 - r() * 24, lat: -near - r() * deep, height: 0.85 + r() * 0.3, turn: r() });
  return out;
}
