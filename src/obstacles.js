// SPDX-License-Identifier: AGPL-3.0-or-later
// The obstacles on the track, the menu's option (#1311): a car parked on it, its driver away, and people stepping onto
// it. One copy of their rules for both games: the line game's (src/game.js) along its route, and the city's page's
// (src/cityObstacles.js) on the city's lanes and footways. What is drawn, how each one goes on in a step, what counts as
// driven into, the bell and the points are here; where one stands, and what is seen of it, is each game's own.
//
// An obstacle: { type: 'parked' | 'pedestrian', model (its look, one of eight), s (the route's), lat (m left of the
// track), turn (its heading against the track's), state: 'idle' | 'waiting' | 'leaving' | 'walking' | 'gone', timer,
// rung (the bell heard), speed (a walker's, m/s) }, a parked car its type, half length and half width besides. The
// city's have more, each with the line game's value where it is not said (newObstacle).
import { carTypeOf } from './carTypes.js';

// the menu's Obstacles: how likely one is between two stops (0: none)
const RATES = { off: 0, normal: 0.28, many: 0.6 };
export const obstacleRate = (name) => RATES[name] ?? RATES.normal;
export const AT_CROSSING = 0.15;  // of that rate: a jaywalker at a pedestrian crossing
export const POINTS = { parked: 300, pedestrian: 500 }; // for one driven into
export const AFTER_STOP = 40, BEFORE_STOP = 60; // m past a stop and before the next where one between them may be
const CLEAR_SWITCH = 30, CLEAR_SIGNAL = 40; // m from a switch, from a signal's crossing
// How far the bell is heard (m ahead of the front) and how long a parked car's driver takes: `back` s after the tram stands
// behind it, `heard` s after the bell, each [at least, at most]; `early`: a driver who hears the bell sets out though the
// tram still comes. The line game's; the city's are its own (src/cityObstacles.js CITY)
export const LINE = { bell: 120, back: [10, 24], heard: [4, 4], early: false };
export const SIDE = 6;            // m from the track's centre a walker sets off
const PAST = 7, OFF = 4.5;        // m: where a walker is past it on the other side, how far right a car driving off steers
export const PARKED_LAT = -1.5;          // m: a parked car's middle, right of the track's
export const PACE = 1.3, HURRY = 3.2; // m/s: a walker's over the track, and at the bell
export const STOPS_FOR = 2.5;     // m from the track's centre one is in the way: the autopilot stands for it (src/autopilot.js)
export const SEEN = 70;           // m: a tram standing this near behind a parked car: its driver comes back

// (every field from the start, in one order: they are read in every step, #1481)
// lead: s a walker sets off sooner than one SIDE m from the track, to be at it as soon (negative: stands that long
// first); past: m from the track where it is over
export const newObstacle = (type, model, s, lat, n = 0) => {
  const car = type === 'parked' ? carTypeOf(0x50000000 + n) : null; // (its type, #250: numbered past the traffic's ids and the signal scenes')
  return { type, model, s, lat, turn: 0, state: 'idle', timer: 0, rung: false, rungHandled: false, speed: PACE,
    carType: car, half: car ? car.length / 2 : undefined, halfW: car ? car.width / 2 : undefined,
    dir: 0, v: 0, driven: 0, lead: 0, pause: 0, past: PAST };
};

// The one between two stops, on the route from a to b: how it is drawn, or null. `near(s)`: whether a switch or a signal
// is too near that place (clearOf); n: the gap's number
export function betweenStops(rand, rate, a, b, near, n) {
  if (b - a < 80 || rand() > rate) return null;
  const s = a + rand() * (b - a);
  if (near(s)) return null;
  const type = rand() < 0.5 ? 'parked' : 'pedestrian';
  return newObstacle(type, Math.floor(rand() * 8), s, type === 'parked' ? PARKED_LAT : -SIDE, n);
}
export const clearOf = (s, switches, signals) => switches.some((w) => Math.abs(w.s - s) < CLEAR_SWITCH) || signals.some((g) => Math.abs(g.cross - s) < CLEAR_SIGNAL);

// A jaywalker at the pedestrian crossing at s, from either side, or null. `barred`: none here (the crossing is on the
// road under a bridge), asked once it is drawn
export function atCrossing(rand, rate, s, barred, share = AT_CROSSING) {
  if (rand() > rate * share || barred) return null;
  const model = Math.floor(rand() * 8);
  return newObstacle('pedestrian', model, s, rand() < 0.5 ? -SIDE : SIDE);
}

const between = ([a, b], rand) => (b > a ? a + rand() * (b - a) : a); // (no draw where there is nothing to draw)

// One step of `ob`, the tram's front at s going v m/s. A parked car's driver comes back, by `rules`, after the tram stands
// within SEEN m behind it (`held`: or where the game says one waits for it), sooner after hearing the bell, and drives off
// forwards, steering out of the track to the right. A walker sets off across the track as the tram comes near, hurrying
// at the bell. Returns 'heard' as the driver hears the bell, else null.
export function stepObstacle(ob, s, v, dt, rand, held = false, rules = LINE) {
  const d = ob.s - s;
  if (ob.type === 'parked') {
    let said = null;
    if (ob.state === 'idle' && (held || (d > 0 && d < SEEN && v < 0.1) || (rules.early && ob.rung))) { ob.state = 'waiting'; ob.timer = rules.back[0] + rand() * (rules.back[1] - rules.back[0]); }
    if (ob.state === 'waiting') {
      if (ob.rung && !ob.rungHandled) { ob.rungHandled = true; ob.timer = Math.min(ob.timer, between(rules.heard, rand)); said = 'heard'; }
      ob.timer -= dt;
      if (ob.timer <= 0) ob.state = 'leaving';
    }
    if (ob.state === 'leaving') {
      ob.v = Math.min(8, ob.v + 2 * dt);
      const ds = ob.v * dt, dl = Math.min(ds * 0.2, ob.lat + OFF);
      ob.s += ds;
      ob.lat -= dl;
      ob.driven += ds;
      ob.turn = ds > 0 ? -Math.atan2(dl, ds) : 0;
      if (ob.driven > 45) ob.state = 'gone';
    }
    return said;
  }
  if (ob.state === 'idle' && setsOff(ob, d, v)) {
    ob.state = 'walking';
    ob.dir = ob.lat < 0 ? 1 : -1;
    ob.pause = Math.max(0, -ob.lead);
  }
  if (ob.state === 'walking') {
    ob.turn = ob.dir > 0 ? Math.PI / 2 : -Math.PI / 2;
    if (ob.pause > 0) { ob.pause -= dt; return null; } // (on the footway's edge still)
    ob.lat += ob.dir * (ob.rung ? HURRY : ob.speed) * dt;
    if (ob.lat * ob.dir > ob.past) ob.state = 'gone';
  }
  return null;
}
// whether a walker sets off, the tram d m before it at v m/s
export const setsOff = (ob, d, v) => d > 0 && d < 55 + v * 2 + v * Math.max(0, ob.lead);

// Whether the tram's body, its front at s, meets `ob` (a parked car: from its rear to its front, its middle within 0.65 m
// and its half width of the track's centre, 1.55 m for the 1.8 m box car; a walker: where it is). Before #250 only a
// car's middle counted: the tram ran 2.2 m into it without a collision
export function meets(ob, s, length, v) {
  if (ob.state === 'gone') return false;
  const hl = ob.half ?? 0, hw = ob.halfW !== undefined ? 0.65 + ob.halfW : 1.55;
  return Math.abs(ob.lat) < hw && ob.s - hl <= s + 0.2 && ob.s + hl >= s - length && (v > 0.15 || ob.type === 'pedestrian');
}

// the bell rung with the front at s: heard by those within `reach` m ahead
export function ring(list, s, reach = LINE.bell) {
  for (const ob of list) {
    const d = ob.s - s;
    if (d > 0 && d < reach) ob.rung = true;
  }
}
