// SPDX-License-Identifier: AGPL-3.0-or-later
// The automatic traffic level (#705; the maintainer, 2026-12-20): a machine that cannot carry Medium drives at Low.
//
// The city's steps run in the drawing thread, so a slow processor pays for the cars and walkers in every frame: the
// tester's GTX 980 machine drew 14.5 frames a second at Medium and 20 at Low, its steps 45 % of the time (2026-12-19,
// #705). The menu's "Traffic" is "automatic" unless the player picks a level, and a ride on the city's page judges it:
//   - A ride at automatic starts at Medium, or at Low where this device holds a verdict (STORE).
//   - While it drives at Medium, its frames are judged in windows of WINDOW ms: a window is overloaded when its mean
//     frame is longer than SLOW ms (under 30 frames a second) and the steps took more than SHARE of its time. RUNS
//     such windows in a row are the verdict: the ride goes on at Low (no more cars and walkers come in than Low's
//     count; those on the street drive and walk on until they leave) and the device keeps the verdict.
//   - The first SKIP ms of driving, and after every interval over GAP ms (a pause, a hidden tab, a stall while the
//     ground loads), are left out. A slow GPU alone is no verdict (the steps' share stays low), nor is a costly
//     simulation on a machine that still draws 30 frames a second.
//   - The city's reference test measures Medium on a fixed departure (src/perfTest.js): its sample is judged by the
//     same two numbers, and a sample that is not overloaded takes a kept verdict back.
//   - It never steps up by itself. A verdict lasts until the player resets the settings, a test takes it back, or
//     EPOCH is raised here: raise it when the traffic's cost falls much (#1438), so every device is judged anew.
// Never judged: a seeded or headless ride (a check's or a replay's: always Medium, its conditions held), a
// performance test's ride, the line game (automatic is Medium there) and a level the player or the address chose.
// The thresholds are cautious first values: the device retests of #705 settle them.
export const AUTO = 'auto';
export const STORE = 'tram.trafficAuto';
export const EPOCH = 1;
export const SLOW = 1000 / 30, SHARE = 0.25;
const SKIP = 10000, WINDOW = 5000, GAP = 1000; // ms
const RUNS = 2;   // overloaded windows in a row
const FEW = 10;   // frames: a window with fewer says nothing

const round = (v, n) => Math.round(v * n) / n;
// frames a second and the steps' share of the time: overloaded?
export const overloaded = (fps, share) => fps > 0 && 1000 / fps > SLOW && share > SHARE;

export class TrafficAuto {
  constructor() {
    this.verdict = null;  // { level: 'low', fps, share } once reached
    this.seen = null;     // the last whole window: { fps, share, overloaded }
    this.runs = 0;
    this.last = -Infinity; this._begin(-Infinity);
  }

  _begin(now) { this.t0 = now; this.n = 0; this.sum = 0; this.sim = 0; }

  // one driven frame at Medium (now in ms, simMs its steps' time): the verdict when it is reached, else null
  frame(now, simMs) {
    const dt = now - this.last;
    this.last = now;
    if (this.verdict) return null;
    if (!(dt > 0 && dt < GAP)) { this._begin(now); this.runs = 0; return null; } // (a pause or a stall: anew)
    if (now - this.t0 < SKIP) return null;
    this.n++; this.sum += dt; this.sim += simMs;
    if (now - this.t0 < SKIP + WINDOW) return null;
    const n = this.n, fps = 1000 * n / this.sum, share = this.sim / this.sum;
    this._begin(now - SKIP); // (the next window follows at once)
    if (n < FEW) return null;
    const over = overloaded(fps, share);
    this.seen = { fps: round(fps, 10), share: round(share, 100), overloaded: over };
    this.runs = over ? this.runs + 1 : 0;
    if (this.runs < RUNS) return null;
    this.verdict = { level: 'low', fps: this.seen.fps, share: this.seen.share };
    return this.verdict;
  }
}

// ------------------------------------------------------------------ the device's verdict
// { epoch, level: 'low', fps, share, at (ISO date), by: 'ride' | 'test' }, or null: none, or one of another epoch
export function verdict() {
  try {
    const v = JSON.parse(localStorage.getItem(STORE) || 'null');
    return v && v.epoch === EPOCH && v.level === 'low' ? v : null;
  } catch { return null; }
}
export function keepVerdict({ fps, share }, by = 'ride') {
  const v = { epoch: EPOCH, level: 'low', fps, share, at: new Date().toISOString().slice(0, 10), by };
  try { localStorage.setItem(STORE, JSON.stringify(v)); } catch { /* storage unavailable */ }
  return v;
}
export function forgetVerdict() { try { localStorage.removeItem(STORE); } catch { /* storage unavailable */ } }

// What "automatic" starts a ride at: { level, why }. city: the city's page (the line game's automatic is Medium);
// bench: a seeded or headless ride, never changed by the machine's speed.
export function autoLevel({ city = true, bench = false } = {}) {
  if (!city) return { level: 'medium', why: 'line game' };
  if (bench) return { level: 'medium', why: 'seeded' };
  const v = verdict();
  return v ? { level: 'low', why: 'verdict', verdict: v } : { level: 'medium', why: 'no verdict' };
}
// the level a setting means ('auto' resolved as above; any other as it is)
export const levelFor = (setting, how) => (setting === AUTO ? autoLevel(how).level : setting);

// The reference test's sample at Medium ({ level, fps, simMs: the steps' ms a frame }): kept as the verdict when
// overloaded, a kept verdict taken back when not. Returns the verdict kept, null otherwise.
export function judgeSample(sample) {
  if (sample?.level !== 'medium' || !(sample.fps > 0) || !(sample.simMs >= 0)) return null;
  const share = sample.simMs * sample.fps / 1000;
  if (overloaded(sample.fps, share)) return keepVerdict({ fps: round(sample.fps, 10), share: round(share, 100) }, 'test');
  forgetVerdict();
  return null;
}
