// SPDX-License-Identifier: AGPL-3.0-or-later
// The radio-worked switches' figures in one place (#1254), read by the switch (src/trackGraph.js), the trams' places
// (src/trackPlace.js), the city's trams (src/cityTrams.js), the ride (src/freeRide.js, src/rideGame.js) and the lamps
// (src/cityLamps.js).
//
// A tram's front passing the radio receiver RECEIVER m before a facing switch's tip sends its way: the switch moves
// there (MOVE s, none where it already lies so) and is locked until the tram's rear has left its frog (`frogOf`). A
// tram does not pass the receiver while another tram holds the switch or stands over it (D 1/2 § 29.14–16, data/truth.json
// `operation` `radio-circuit-entry`): it stands before it, serving its stop there where its whole length is on the
// platform. A tram at a stop past the receiver holds the switch while it stands there.
//
// RECEIVER: the maintainer on #1254 (2026-12-14): "place the receiver around 20-25 meters in front of switch tip, so it
// doesn't take too much stop space when waiting", 20 m taken (#1254's comment of that day: at 20 m 75 of the 715
// facing switches have their stop's stop point between receiver and tip, 84 at 25 m). Practice puts it 25-35 m before
// (data/truth.json `radio-switch-distances`, prazsketramvaje.cz 2006041278).
// MOVE: the maintainer on #1252 (2026-12-12): half a second, the lamp showing the middle dot meanwhile.
import { FROG } from './speedRules.js';

export const RECEIVER = 20;   // m before a facing switch's tip its receiver lies
export const MOVE = 0.5;      // s a switch takes to move to another leg
export const GAUGE = 1.435;   // m: where the legs lie a gauge apart is the frog (src/graphRoute.js frogAt)
const FROG_MAX = 25;          // m past the tip looked along a leg for it

// m past switch `sw`'s tip to its frog: along each leg, where the others' edges lie a gauge off (the furthest of its
// legs), FROG where none does within FROG_MAX m; kept on the switch
export function frogOf(graph, sw) {
  if (sw.frog !== undefined) return sw.frog;
  let best = null;
  for (const leg of sw.legs) {
    const others = sw.legs.filter((z) => z !== leg);
    for (let k = 1; k <= FROG_MAX * 2; k++) {
      const d = k * 0.5, [x, y] = graph.pointAlong(leg >> 1, leg & 1, d);
      if (others.every((z) => graph.distanceTo(z >> 1, x, y) >= GAUGE)) { if (best === null || d > best) best = d; break; }
    }
  }
  return (sw.frog = best ?? FROG);
}
