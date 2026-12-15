// SPDX-License-Identifier: AGPL-3.0-or-later
// Dev check (not part of the game): drive a whole line headless with the autopilot and count the
// oncoming AI trams that pass their stop line on red. In the page (after loading):
//   const { run } = await import('/tools/bench/redruns.js'); await run(seed);   then read window._res
// A red run is "avoidable" when, during that same red period, the tram was once far enough away to
// stop with full service braking (v²/2.6 + v + 0.5 m); else it was in the dilemma zone when the
// light changed.
// Also counted: passes while the GO blinks (warn: allowed), our own signal penalties, controller holds.
// It stops when our tram is stuck (tools/bench/stuck.js, as u3).
import { stuckWatch, stuckScene } from './stuck.js';

export async function run(seed = 1, { trip = 40, chunk = 400 } = {}) {
  window.headless = true;
  // the run (src/run.js, #226) as u3's: its seeded stream, the first stop, the autopilot; nothing from the real weather:
  // the menu's default temperature is today's Prague forecast, which sets the autopilot's heaters and flap (#205)
  const run = await window.startRun({ seed: seed >>> 0, startStop: 0, trip, weather: 'dry', obstacles: 'normal', temp: 'autumn', autopilot: true });
  const { game, traffic, pilot } = run, camera = window.camera;
  const stuck = stuckWatch(game);
  game.paused = false;
  const R = window._res = { seed, done: false, t0: performance.now() };
  const watch = redrunsWatch(game, traffic);
  const h = 1 / 30;
  // (between chunks the tiles' network layers round the tram are settled, what the walkers walk and the lanes stand on:
  // a chunk's steps read the same tiles each run of a seed, src/networkFeed.js, #1304)
  const next = (f) => {
    const N = window.networkFeed;
    if (!N) { setTimeout(f, 0); return; }
    const q = game.route.at(game.tram.s);
    N.sync(q.x, q.y).then(() => setTimeout(f, 0), (e) => { console.warn('the network feed', e); setTimeout(f, 0); });
  };
  await new Promise((resolve) => {
    const tick = () => {
      for (let k = 0; k < chunk; k++) {
        if (game.finished || game.tram.s > game.route.length - 5) { R.done = true; break; }
        const before = watch.before();
        // (headless nothing moves the camera: keep it at the cab for the once-a-second draw; road cars spawn round the
        // tram's front whatever it shows, traffic.focus, #722)
        const q = game.route.at(game.tram.s);
        camera.position.set(q.x, game.profile.height(game.tram.s) + 2.6, -q.y);
        run.step(h, null, camera);
        watch.after(before);
      }
      R.tramS = Math.round(game.tram.s);
      if ((R.stuck = stuck()) !== null) { R.done = true; R.stuckScene = stuckScene(game, traffic, pilot); }
      if (!R.done) next(tick);
      else { R.minutes = Math.round(game.clock / 60); R.ms = Math.round(performance.now() - R.t0); resolve(); }
    };
    tick();
  });
  return watch.result(seed, R.stuck ?? null, R.stuckScene || null);
}

// What redruns counts, step by step, for any drive (#205: u3 drives the same trip and seed, and takes this
// along, so one drive serves both checks): before() ahead of a simulation step, after() behind it.
export function redrunsWatch(game, traffic) {
  const R = { steps: 0, red: [], warnPasses: 0, holds: 0 };
  const wasHeld = new Map();
  return {
    before: () => [new Map(traffic.oncoming.map((t) => [t, t.s])), new Map(traffic.ahead.map((t) => [t, t.s]))],
    after([prev, prevAhead]) {
      R.steps++;
      // the AI trams ahead of us, at our signals (their stop point is 3 m before the head)
      for (const t of traffic.ahead) {
        const p = prevAhead.get(t);
        t._hist ||= [];
        if (R.steps % 15 === 0) {
          const nx = game.signals.find((x) => x.s > t.s + 0.5);
          t._hist.push([Math.round(game.clock), +t.s.toFixed(1), +t.v.toFixed(2), +(t.dwell || 0).toFixed(1), nx ? `${Math.round(nx.s)}:${nx.state}` : '-', [...(t.redStops || [])].map((x) => Math.round(x.s)).join('+')]);
          if (t._hist.length > 40) t._hist.shift();
        }
        for (const sig of game.signals) {
          if (p === undefined || !(p < sig.s && t.s >= sig.s)) continue;
          if (sig.state === 'stop') (R.aheadRed ||= []).push({ sigS: Math.round(sig.s), v: +t.v.toFixed(1), sinceRed: +(game.clock - sig.stopSince).toFixed(1), stops: game.stops.filter((st) => Math.abs(st.target - sig.s) < 80).map((st) => Math.round(st.target)), hist: t._hist.slice(-24).map((q) => q.join(' ')).join(' | ') });
          else if (sig.state === 'warn') R.aheadWarnPasses = (R.aheadWarnPasses || 0) + 1;
        }
      }
      for (const sig of game.signals) { if (sig.backCommitted && !wasHeld.get(sig)) R.holds++; wasHeld.set(sig, sig.backCommitted); }
      for (const t of traffic.oncoming) {
        const p = prev.get(t);
        t._could ||= new Map(); // sig -> the red period (backStopSince) in which it could have stopped
        // (debug trail: every 0.5 s the last 20 s of s, v, dwell, the signals it stops for)
        t._hist ||= [];
        if (R.steps % 15 === 0) { t._hist.push([Math.round(game.clock), +t.s.toFixed(1), +t.v.toFixed(2), +(t.dwell || 0).toFixed(1), [...(t.redStops || [])].map((s) => Math.round(s.s)).join('+')]); if (t._hist.length > 40) t._hist.shift(); }
        for (const sig of game.signals) {
          if (sig.backCross === undefined) continue;
          const line = sig.backCross - 6, d = line - t.s;
          if (sig.backState === 'stop' && d > 0 && d > (t.v * t.v) / 2.6 + t.v + 0.5) t._could.set(sig, sig.backStopSince); // (full service braking: traffic.js stopDistance)
          if (p !== undefined && p < line && t.s >= line) {
            if (sig.backState === 'stop') R.red.push({ sigS: Math.round(sig.s), line: +line.toFixed(1), v: +t.v.toFixed(1), sinceRed: +(game.clock - sig.backStopSince).toFixed(1), avoidable: t._could.get(sig) === sig.backStopSince, tram: t.line, inSet: !!t.redStops?.has(sig), platforms: traffic.backStops.filter((b) => Math.abs(b - line) < 30).map((b) => +b.toFixed(1)), hist: t._hist.slice(-16).map((q) => q.join(' ')).join(' | ') });
            else if (sig.backState === 'warn') R.warnPasses++;
          }
        }
      }
    },
    result: (seed, stuck, stuckScene) => ({ seed, stuck, stuckScene, redRuns: R.red.length,
      avoidable: R.red.filter((r) => r.avoidable).length, warnPasses: R.warnPasses, holds: R.holds,
      aheadRedRuns: (R.aheadRed || []).length, aheadWarnPasses: R.aheadWarnPasses || 0,
      ourSignalPenalty: game.penalties.signal || 0, red: R.red, aheadRed: R.aheadRed || [] }),
  };
}
