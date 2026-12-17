// SPDX-License-Identifier: AGPL-3.0-or-later
// Skipping a wait on a run (#1261 step 6; the user, 2026-12-13: try ×20 under the autopilot). Standing before a stop of
// the run whose departure is more than SKIP_TO + SKIP_MIN s off, within SKIP_NEAR m of it (at it, or queued behind a
// tram at a terminus), the player may run the clock FAST times its pace (the T key, or the button under the top bar):
// the autopilot drives meanwhile (src/autopilot.js: it pulls up as the trams ahead leave and stands at the stop with the
// doors open), and everything that runs on the clock steps with it (src/cityDrive.js stepOnce: the timetable's trams,
// the junctions' programs). The simulation steps several times a frame, no longer than BUDGET ms of it; the drawing does
// not. SKIP_TO s before the departure, or any control (a key, the desk, the touch buttons, a gamepad), gives the tram
// back at ×1, to the autopilot only where it drove before.
// On a terminus's resting track (#1247: the run's vehicle's plan stands it there, src/rideGame.js restHold) it is offered
// however far the track lies from the next trip's first stop, the autopilot pulling up on the track as the trams ahead
// leave. The plan moves the tram on to the stop data/city.rests.json `approach` (60) s before the departure, SKIP_TO
// itself: the skip ends there with the tram on the track, and the player pulls up to the stop ('skip.pullUp').
export const FAST = 20;       // times the clock's own pace while a wait is skipped
export const SKIP_TO = 60;    // s before the departure the skip ends at
export const SKIP_MIN = 30;   // s: a wait shorter than this past SKIP_TO is not offered
export const SKIP_NEAR = 300; // m from the tram's front to the stop's stopping point
// With city cars and walkers, 10 ms left a skipped wait at 3× on the test run (#1193).
export const BUDGET = 35;     // ms of a frame the steps beyond its own may take

// The run's stop a wait may be skipped for, or null: its next stop, with a departure, the tram standing
export function waitFor(game, ride) {
  if (!game.onRun || game.ended || game.derailed || game.paused) return null;
  const st = game.stops[game.nextStop];
  if (!st || st.sched == null || st.done || Math.abs(game.tram.v) > 0.3) return null;
  if (st.sched - game.clock <= SKIP_TO + SKIP_MIN) return null;
  return st.target - ride.s <= SKIP_NEAR || resting(game) ? st : null;
}

// standing on a terminus's resting track, held there by the run's plan (src/rideGame.js restHold), or false
export function resting(game) {
  const h = game.restHold?.();
  return !!h && h.kind === 'rest' && game.clock < h.until && h.s - game.tram.s < SKIP_NEAR && h.s - game.tram.s > -1;
}

// a skip goes on: the same stop of the run ahead still (by its index in the route's stops), its departure more than
// SKIP_TO s off
export function goesOn(game, n) {
  const st = game.stops[game.nextStop];
  return game.onRun && !game.ended && !game.derailed && !!st && st.n === n && !st.done && st.sched - game.clock > SKIP_TO;
}

const mmss = (s) => `${Math.floor(Math.max(0, s) / 60)}:${String(Math.floor(Math.max(0, s) % 60)).padStart(2, '0')}`;
export { mmss };

// the button under the top bar: offered, or the skip running (its pace and the time to the departure)
export class SkipButton {
  constructor(onClick) {
    const css = document.createElement('style');
    css.textContent = `#skipWait { position: fixed; top: 122px; left: 50%; transform: translateX(-50%); z-index: 6; font: 600 14px/1.2 system-ui, sans-serif;
  color: #e8efe9; background: rgba(15,20,17,.86); border: 1px solid #000; border-radius: 6px; padding: 6px 14px; cursor: pointer }
#skipWait.on { background: rgba(160,110,20,.9) }
body.touch #skipWait { top: 92px }`;
    document.head.appendChild(css);
    this.el = document.createElement('button');
    this.el.id = 'skipWait';
    this.el.hidden = true;
    this.el.onclick = (e) => { e.currentTarget.blur(); onClick(); };
    document.body.appendChild(this.el);
    this.text = null;
  }

  // `text` null: hidden
  show(text, on = false) {
    if (text === this.text && on === this.el.classList.contains('on')) return;
    this.text = text;
    this.el.hidden = text === null;
    this.el.textContent = text ?? '';
    this.el.classList.toggle('on', on);
  }
}
