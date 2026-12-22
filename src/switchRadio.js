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
//
// A switch's own receiver (`placeReceivers`, `receiverOf`; #1254, the maintainer, 2026-12-21: a driver going straight
// "shouldn't continue with signal showing other direction"). Where a tram stands before a switch within the distances
// practice gives the receiver (RECEIVER to RECEIVER_MAX m before the tip: at a stop's stop point, or STAND m before a
// signal's stop line), the receiver lies BEFORE_STAND m before the place its front stands at: the tram standing there
// has sent its way, and the switch lies in it before the tram moves off. Nobody has seen where these receivers lie:
// it is this file's reading, kept on the switch with the place it was read from (`sw.receiverBy`) for the page to
// show (F8's switch line, `game.nextSwitch().receiver`). 15 of the graph's 1075 switches have such a place (2026-12-21,
// graph dc3f5662: 11 by a stop, 4 by a head; 10 of them move it less than 5 m; Palackého náměstí from Výtoň is one,
// its platform's head 30.9 m and stop point 32.9 m before the tip, its receiver 34.9 m), the others keep RECEIVER.
import { FROG } from './speedRules.js';

export const RECEIVER = 20;   // m before a facing switch's tip its receiver lies
export const RECEIVER_MAX = 35; // m before the tip the furthest receiver lies (data/truth.json `radio-switch-distances`: 25-35 m)
const STAND = 3;              // m before a signal's stop line a tram stands (src/autopilot.js, src/cityTrams.js STOP_SHORT)
const BEFORE_STAND = 2;       // m before the place a tram's front stands at its receiver lies (the autopilot stands 0.8 m short)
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

// m before switch `sw`'s tip its receiver lies
export const receiverOf = (sw) => sw.receiver ?? RECEIVER;
// m before a switch's tip a tram that must wait for it stands: before its receiver, and at the place a placed
// receiver was read from (the stop point, the stand before the head), BEFORE_STAND m past it: waiting before that
// receiver kept a tram 2 m off its own stop point, and the autopilot served the stop 3.5-3.9 m short from there
// (Bílá labuť's loop switch, city23 seeds 2, 11 and 15 of 13, PR #1470)
export const standOf = (sw) => (sw.receiverBy ? sw.receiver - BEFORE_STAND : receiverOf(sw));

// The receivers placed where a tram stands before a switch (above): `placement`: data/city.placement.json (its
// `signals`' stop lines `at` and its `stops`' stop points `point`, each [edge, m from the edge's first node] with
// `dir`). Back from each switch's tip along its trunk, through the nodes with one way in, as far as RECEIVER_MAX m and
// no further than the switch before it. Returns the switches moved: [{ trunk, receiver, by: { kind, id, m } }].
export function placeReceivers(graph, placement) {
  const on = new Map(); // an edge's end a tram leaves it by -> [[m before that end, 'signal' | 'stop', id]]
  const put = (edge, off, dir, kind, id) => {
    const end = dir > 0 ? 1 : 0, k = edge * 2 + end, l = on.get(k);
    const x = [end ? graph.length[edge] - off : off, kind, id];
    if (l) l.push(x); else on.set(k, [x]);
  };
  for (const d of placement.signals || []) if (!d.drop) put(d.at[0], d.at[1], d.dir, 'signal', d.id);
  for (const d of placement.stops || []) put(d.point[0], d.point[1], d.dir, 'stop', d.id);
  const out = [];
  for (const sw of graph.switches.values()) {
    const found = [];
    let k = sw.trunk, gone = 0;
    for (let n = 0; n < 40 && gone <= RECEIVER_MAX; n++) {
      for (const [m, kind, id] of on.get(k) || []) found.push({ kind, id, m: gone + m });
      gone += graph.length[k >> 1];
      const back = graph.next(k ^ 1);
      if (back.length !== 1 || graph.next(back[0]).length > 1) break; // (tracks join there, or a switch is faced)
      k = back[0];
    }
    // (where its front stands: at the stop point, a stop within STAND m before a head serving for the head's too)
    const stops = found.filter((x) => x.kind === 'stop');
    let best = null;
    for (const x of found) {
      const at = x.kind === 'stop' ? x.m : stops.find((st) => st.m > x.m && st.m <= x.m + STAND)?.m ?? x.m + STAND;
      if (at + BEFORE_STAND > RECEIVER && at + BEFORE_STAND <= RECEIVER_MAX && (!best || at > best.at)) best = { at, x };
    }
    if (!best) { delete sw.receiver; delete sw.receiverBy; continue; }
    sw.receiver = best.at + BEFORE_STAND;
    sw.receiverBy = { kind: best.x.kind, id: best.x.id, m: best.x.m };
    out.push({ trunk: sw.trunk, receiver: sw.receiver, by: sw.receiverBy });
  }
  return out;
}
