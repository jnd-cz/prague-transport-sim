// SPDX-License-Identifier: AGPL-3.0-or-later
// The game's rules at a stop (#1184, #1147 step 3.2): where the tram may stand to serve it, and the points for
// coming to it, missing it and leaving it, one place for the line game (src/game.js) and a run on the city's page
// (src/rideGame.js). Pure: no DOM, sound or words (#227). Each rule returns what happened as
// { kind: 'bonus' | 'penalty', key, pts, msg, args } (msg an i18n key, `args.dev` a deviation in s for the caller to
// write, src/game.js fmtDev) or null, and the caller scores it and says it.

export const STOP_TOL_BEHIND = 20, STOP_TOL_AHEAD = 12; // m behind and past the stop sign, without the platform's ends

// Where the tram front may stand to serve a stop: [from, to] in route s. The stop point is the sign for every set
// (D 1/2 § 27.6; #694: the OSM platform is the boarding area; a longer set's rear stands wherever it can and its
// doors along the platform board). With the OSM platform known (`p0`, `p1`), the zone keeps the whole set alongside it
// where it fits (rear at most 3 m short of its start, front at most 4 m past its end), so on a long platform a second
// tram can stop behind the first one, and it always reaches 2.5 m before and 3 m past the sign (`target`). Otherwise
// 20 m behind to 12 m past the stop sign. `length`: the set's (m).
export function stopZone(st, length) {
  if (st.p0 !== undefined && st.p1 - st.p0 >= 15) {
    const hi = st.p1 + 4;
    const lo = Math.min(hi - 8, st.p1 - st.p0 + 3 >= length ? st.p0 + length - 3 : st.p1 - 8); // at least 8 m to aim at
    // (before #694 the stop point moved into this zone: 9.5 m on at Královka, whose path begins 5.2 m behind the
    // sign, for two cars; 0.5 m at Vozovna Kobylisy)
    return [Math.min(lo, st.target - 2.5), Math.max(hi, st.target + 3)];
  }
  return [st.target - STOP_TOL_BEHIND, st.target + STOP_TOL_AHEAD];
}

// Whether the stop must be served: every stop but a request stop where nobody waits and nobody is to alight. The
// stop's passengers are its `waiting` and `alightFrac` (src/game.js; a run on the city's page has none yet, #1183 piece
// 4: passengers there come in by these two)
export const needed = (st) => !st.request || st.waiting > 0 || st.alightFrac > 0;

// the tram come to a stand in the zone, its front `err` m past the stop point
export function arrived(err) {
  if (Math.abs(err) < 3) return { kind: 'bonus', key: 'precise', pts: 15, msg: 'msg.precise' };
  if (err > 4) return { kind: 'penalty', key: 'precision', pts: 20, msg: 'msg.overshot', args: { d: Math.round(err) } };
  return null;
}

// a stop passed unserved that was needed (not a request stop nobody asked for)
export const missed = (name) => ({ kind: 'penalty', key: 'missed', pts: 150, msg: 'msg.missed', args: { stop: name } });

// left a stop `dev` s after its timetabled departure (− early): the last stop of a trip is not scored
export function departed(dev) {
  if (dev < -5) return { kind: 'penalty', key: 'early', pts: 20 + Math.min(200, -dev * 1.5), msg: 'msg.early', args: { dev } };
  if (dev <= 60) return { kind: 'bonus', key: 'onTime', pts: 40, msg: 'msg.onTime', args: { dev } };
  if (dev <= 180) return { kind: 'bonus', key: 'departed', pts: 10, msg: 'msg.departed', args: { dev } };
  return { kind: 'penalty', key: 'late', pts: Math.min(80, (dev - 180) / 6), msg: 'msg.lateDep', args: { dev } };
}
