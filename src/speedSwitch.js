// SPDX-License-Identifier: AGPL-3.0-or-later
// A speed switch's registration and signals (D 1/2 § 30, 46; docs/decisions/2026-11-07-speed-switch-signals.md, #380),
// the line game's (src/game.js) and the city's (src/rideGame.js) alike:
// - the driver sets the radio's selector (left / straight / right) before the number plate, where the receiver lies, or
//   the onboard computer does (the menu's automatic switches); as the front passes the receiver the switch is thrown that
//   way and locked (a contact in the wire throws it no more), and the call signal lights that way's strip CALL_TIME s;
// - with no way set there it is not registered: the call stays dark, the number does not come, the switch is a lockable
//   one (15 km/h, § 30.4) thrown as any other;
// - the switch signal is dark until the front is in the track circuits (the entry sleeper signal, ENTRY_BACK m before
//   the fork) and after the rear has left them (the frog); in them it shows the way set, blinking while locked, and the
//   number (the way's speed, `speed-switches`) blinking with it where the switch was registered that way. A way at the
//   lockable switch's speed or under (R09's diverging, 15) shows none: with no number the switch is passed as a
//   lockable one (D 1/2 § 30.6, § 46.4); the Simple controls show it, as a help (the maintainer, 2026-12-14);
// - the limit over its stretch (src/edgeLimits.js `speedSwitches`) is the number while the switch lies in the way
//   registered and the route takes it, else the facing switch's.
// Not yet (#380, with traffic): the entry signal's horizontal bar for another tram in the circuits, the timetable's trams
// using the number, faults (dark signals, a stuck bar, crosses), and trailing a speed switch set the wrong way.

export const PLATE_BACK = 190;   // m before the fork: the number plate and the receiver where none is built (R01's, the website)
export const CALL_BACK = 160;    // m: the call signal
export const ENTRY_BACK = 27;    // m: the entry sleeper signal, where the track circuits begin
export const CALL_TIME = 5;      // s the call signal shows the way registered (the website: "about 5 s")
export const SELECT_REACH = 80;  // m before the receiver the selector is set for it (the radio switches' reach, src/game.js irc)
export const LOCKABLE = 15;      // km/h over a lockable switch: the speed with no number shown (D 1/2 § 30.4, 30.6)

// the number the switch signal shows for a way's speed v (null: none); `simple`: the Simple controls, which show it too
export function shownNumber(v, simple = false) {
  return v === null || v === undefined ? null : v > LOCKABLE || simple ? v : null;
}

// the leg ('straight' | 'diverging') a way ('left' | 'straight' | 'right') takes at a switch whose other leg lies to
// `divSide`, or null where it has none that way
export function legOf(dir, divSide) {
  if (dir === 'straight') return 'straight';
  return dir && dir === divSide ? 'diverging' : null;
}

// what the switch signal shows: { dir ('off': dark), off (the blink's dark half), number (null: dark) }. `inCircuit` the
// front past the entry signal and the rear not past the frog; `dir` the way it lies; `v` the number, null unregistered
export function switchSignal(inCircuit, dir, locked, blinkOff, v) {
  if (!inCircuit) return { dir: 'off', off: false, number: null };
  const off = locked && blinkOff;
  return { dir, off, number: v === null || off ? null : v };
}
