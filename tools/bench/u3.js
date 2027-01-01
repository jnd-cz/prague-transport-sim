// SPDX-License-Identifier: AGPL-3.0-or-later
// Dev check (not part of the game): cars turning across our track in front of the tram (PLAN U3).
// Drives a whole line headless with the autopilot; in the page (after loading):
//   const { run } = await import('/tools/bench/u3.js'); await run(seed)
// Counts (distinct cars): yielded = waited at the track for our tram (within 150 m of it);
// crossedAhead = crossed in front of the moving tram within 100 m; closeCuts = on the track inside the
// tram's stopping distance (v²/2 + 10 m at 1 m/s2) while it moved faster than 2 m/s (of them bold);
// bells = the autopilot's bell; hits = collisions with crossing cars.
import { stuckWatch, stuckScene } from './stuck.js';
import { boxesApart as sep, tramBoxes } from '../../src/traffic.js';
import { T3 } from '../../src/tram.js';

// #602: a car's body (its type's half length and half width over the tyres, src/carTypes.js) against both tracks. FOUL: a
// tram's half width (1.25 m) with its swing in a tight curve's overhang (about 0.45 m) and 0.3 m; a body corner nearer a
// track's centre fouls the tram passing there
const FOUL = 2.0;
// #602: a tram's bodies on route rt with its front at sF, one box per car, placed by the running gear as the traffic's rules
// place them (src/traffic.js tramBoxes; the body's half length and width, 7.0 and 1.25 m)
function bodies(rt, sF, cars = 1) {
  if (sF - T3.length < -1 || sF > rt.length + 1) return [];
  return tramBoxes(sF, cars, (q) => { const p = rt.at(q); return [p.x, p.y, 0, 0]; }).map((b) => ({ x: b.x, y: b.y, hx: b.hx, hy: b.hy, l: 7.0, w: 1.25 }));
}
// a car's box, its type's size; and how far it is from a T3 body on route rt with the body's middle at route position sm and
// 3.5 and 7 m either side (the swept body there: < 0 inside it)
const carBoxOf = (p, c) => ({ x: p.x, y: p.y, hx: p.hx, hy: p.hy, l: c.half, w: c.halfW ?? 0.9 });
function swept(rt, sm, box) {
  let least = Infinity;
  for (const dc of [-7, -3.5, 0, 3.5, 7]) for (const b of bodies(rt, sm + dc + T3.length / 2, 1)) least = Math.min(least, sep(box, b));
  return least;
}
// the car's corners' least distance to a route's centre line, and the route position there: { d, s } or null
function bodyTo(route, p, c) {
  let best = null;
  const nx = -p.hy, ny = p.hx, hl = c.half, hw = c.halfW;
  for (const [a, b] of [[hl, hw], [hl, -hw], [-hl, hw], [-hl, -hw]]) {
    const n = route.nearest(p.x + p.hx * a + nx * b, p.y + p.hy * a + ny * b);
    if (n && (!best || n.d < best.d)) best = { d: n.d, s: n.s };
  }
  return best;
}

// two lanes in a row with one stop line: the same group of the city's lights (src/traffic.js _cityLights, #1035) and the
// line at one place, within ONE_LINE m, as each lane has it before its end; `gap`: m from the first's end to the second
const ONE_LINE = 3;
const oneLine = (p, q, gap) => !!p.light?.group && p.light.group === q?.light?.group && Math.abs(p.light.back + gap + q.path.length - q.light.back) < ONE_LINE;
const between = (p, q) => { const a = p.path.at(p.path.length), b = q.path.at(0); return Math.hypot(b.x - a.x, b.y - a.y); };

// The cars round our tram on a drive, counted as u3 counts them (#602, #560), every step a watcher on whatever page
// drives: before() ahead of the step (the lights the cars come to, each car's lane as it was), after() past it;
// result(), u3's car counts. G: the drive's route (at, nearest), the track's height along it, our tram, the cars
// crossing our track ahead (the game's carsCrossing), the clock; rel(s): a place as the drive reports it (the line
// game's route s; on the city's page m from the run's start, tools/bench/city_run.js). Each count:
// - carsIntoJunctions: cars entering a junction from a lane with a light: on red / red-amber without having committed
//   on amber = a red run; on amber = a pass. Judged where the car's front crossed its stop line (lane.light.back
//   before the lane end, up to 40 m), else at the junction's entry;
// - bodyHits: cars inside our tram's body, every step, once per car (its deepest moment), not on another level;
// - fouls, stance, inPath (ours) and inPathBack (the opposite track, where the drive has one): every 0.5 s the standing
//   cars across a track whose body fouls it with a tram there or coming;
// - yielded, bumperToTrackCentre; crossedAhead, closeCuts (cuts: their places); waits (the traffic's own counts).
export function carsWatch(traffic, G, rel = (s) => Math.round(s)) {
  const R = { cuts: [] }, W = { steps: 0 }, yielded = new Set(), crossed = new Set(), cut = new Set();
  let lit = null;
  return {
    before() {
      for (const c of traffic.cars) if (c._atLine && c._atLine.id !== c.id) c._atLine = null; // (another car in its slot)
      lit = new Map(traffic.cars.filter((c) => c.active && !c.conn && c.lane?.light).map((c) => [c, { id: c.id, lane: c.lane, a: traffic.lightAspect(c.lane.light), go: c.lightGo === c.lane, v: c.vNow, age: c._age = (c._lane === c.lane ? (c._age || 0) + 1 : 0), spawnedOn: c._spawnLane === c.lane, front: c.toEnd - c.lane.light.back - 3.2 }]));
      for (const c of traffic.cars) { if (c.active && c._lane !== c.lane) { if (c._lane === undefined || c.id !== c._id) { c._spawnLane = c.lane; c._spawnS = c.s; } c._lane = c.lane; c._id = c.id; } }
    },
    after() {
      W.steps++;
      const tr = G.tram;
      // #602: cars inside our tram's body, every step, whichever moved into the other (a car passing it standing, the
      // tram into a car the rules let stand there): once per car, its deepest moment. Not on another level (a bridge)
      {
        const F = G.route.at(tr.s), L = tr.length ?? T3.length, tb = bodies(G.route, tr.s, tr.cars || 1);
        const zT = G.height(Math.max(0, tr.s - L / 2));
        for (const c of traffic.cars) {
          if (!c.active || (c.alpha ?? 1) < 0.5 || !c.path) continue;
          if (c.z !== undefined && Math.abs(c.z - zT) > 2.5) continue;
          const p = traffic.carPoint ? traffic.carPoint(c) : c.path.at(c.s); // (its place across its strip, #1191)
          if (Math.abs(p.x - F.x) > L + 8 || Math.abs(p.y - F.y) > L + 8) continue;
          const box = carBoxOf(p, c);
          let d = Infinity;
          for (const b of tb) d = Math.min(d, sep(box, b));
          if (d >= -0.05) continue;
          const was = (R.body ||= new Map()).get(c.id);
          if (!was || was.depth < -d) {
            R.body.set(c.id, { id: c.id, s: rel(tr.s), depth: +(-d).toFixed(2), tramKmh: +(tr.v * 3.6).toFixed(0), carV: +(c.vNow ?? 0).toFixed(1),
              on: c.conn ? `conn ${c.conn.from?.id}>${c.conn.to?.id}` : `lane ${c.lane?.id}`, why: c.why ?? null, yielding: !!c.yielding });
          }
        }
      }
      for (const [c, b] of lit) {
        if (!c.conn && c.lane === b.lane && b.front > -0.5 && c.toEnd - b.lane.light.back - 3.2 <= -0.5) c._atLine = { id: c.id, lane: b.lane, a: traffic.lightAspect(b.lane.light), go: c.lightGo === b.lane };
        // (a lane whose line is at its start: the car crossed it coming onto the lane, judged by the aspect then; one that
        // stood on it, past its line, for the next lane's red was counted on its own red when it went on, #566)
        else if (c._atLine?.lane !== b.lane && b.age === 0 && b.front <= -0.5) c._atLine = { id: c.id, lane: b.lane, a: b.a, go: b.go };
      }
      for (const [c, b0] of lit) {
        if (!c.conn && c.lane === b0.lane) continue;
        // (it left the lane, by a path or straight onto one that touches it: what it crossed the line on ends here)
        const at = c._atLine?.lane === b0.lane ? c._atLine : null, path = c.conn && c.lane === b0.lane ? c.conn : null;
        c._atLine = null;
        if (b0.id !== undefined && c.id !== b0.id) continue; // (a new car has its id from its first step on)
        // (a lane in the junction's mouth past the line of the lane before it, both with its light: the car crossed that one
        // line, so it is counted here and not again where it leaves the next. Judged again there, one that crossed on amber
        // was a red run, line 17 seed 1; counted only there, none was where that lane touches the one after it, by line 37, #1607)
        const to = path ? path.to : c.lane, one = oneLine(b0.lane, to, path ? path.path.length : between(b0.lane, to));
        if (one) c._atLine = { id: c.id, lane: to, counted: true };
        if (at?.counted || !(path || one)) continue;
        const b = at ? { ...b0, a: at.a, go: at.go } : b0;
        if ((b.a === 'red' || b.a === 'redamber') && !b.go) { R.carRed = (R.carRed || 0) + 1; (R.carRedWhy ||= []).push({ v: +(b.v ?? 0).toFixed(1), stepsOnLane: b.age, spawnedOnThisLane: b.spawnedOn, aspect: b.a, bold: !!c.bold, yielding: !!c.yielding, lane: b.lane.id, src: b.lane.light.src, back: +b.lane.light.back.toFixed(1), len: Math.round(b.lane.path.length), spawnS: c._spawnS != null ? +c._spawnS.toFixed(1) : null, sig: b.lane.light.sig ? Math.round(b.lane.light.sig.cross) : b.lane.light.group, kind: b.lane.light.kind }); }
        else if (b.a === 'amber') R.carAmber = (R.carAmber || 0) + 1;
        else R.carGreen = (R.carGreen || 0) + 1;
      }
      // #602: every 0.5 s, the standing cars across a track (not along it, as a car in a lane on the rails) whose body
      // fouls it with a tram there or coming (its front within 40 m before, or its body over the place); and where each
      // yielding car stands against both tracks (its body's nearest corner)
      if (W.steps % 15 === 0) {
        const tracks = [[G.route, [tr, ...traffic.ahead], 'ours'], [traffic.back, traffic.oncoming, 'back']];
        for (const c of traffic.cars) {
          if (!c.active || (c.vNow ?? 1) > 0.3 || (c.alpha ?? 1) < 0.5 || !c.path) continue;
          const p = traffic.carPoint ? traffic.carPoint(c) : c.path.at(c.s); // (its place across its strip, #1191)
          // (not a car on another level: a road over the tracks, as Balabenka's flyover 7.5 m above line 37 s 4675-4687)
          const lv = c.z !== undefined && G.route.nearest(p.x, p.y);
          if (lv && Math.abs(c.z - G.height(lv.s)) > 2.5) continue;
          for (const [route, trams, k] of tracks) {
            if (!route) continue;
            const b = bodyTo(route, p, c);
            if (!b || b.d > 8) continue;
            const h = route.at(b.s);
            if (Math.abs(p.hx * h.hx + p.hy * h.hy) > 0.7) continue;
            if (c.yielding && !(R.stance ||= new Map()).has(`${k}${c.id}`)) R.stance.set(`${k}${c.id}`, +b.d.toFixed(2));
            const tram = trams.find((t) => t && b.s - t.s < 40 && b.s > t.s - (t.length ?? 0) - 1);
            if (b.d < FOUL && tram && !(R.foul ||= new Map()).has(`${k}${c.id}`)) {
              R.foul.set(`${k}${c.id}`, { track: k, s: rel(b.s), d: +b.d.toFixed(2), tram: tram === tr ? 'ours' : 'ai', ahead: Math.round(b.s - tram.s), yielding: !!c.yielding, why: c.why ?? null, conn: !!c.conn });
            }
            // (in the tram's way there, by its body: the swept body at the car's nearest route position; standing so at two
            // samples running, 0.5 s, once per car and track)
            const key = `${k}${c.id}`, n = route.nearest(p.x, p.y);
            const t2 = n && trams.find((t) => t && n.s - t.s < 40 && n.s > t.s - (t.length ?? 0) - 1);
            const least = t2 && b.d < 3 ? swept(route, n.s, carBoxOf(p, c)) : Infinity;
            if (least < 0) {
              const seen = (R.pathSeen ||= new Map()).get(key);
              if (seen === W.steps - 15 && !(R.inPath ||= new Map()).has(key)) {
                R.inPath.set(key, { id: c.id, track: k, s: rel(n.s), depth: +(-least).toFixed(2), tram: t2 === tr ? 'ours' : 'ai', ahead: Math.round(n.s - t2.s), tramKmh: +(t2.v * 3.6).toFixed(0),
                  on: c.conn ? `conn ${c.conn.from?.id}>${c.conn.to?.id}` : `lane ${c.lane?.id}`, yielding: !!c.yielding, keepClear: !!c.keepClear, why: c.why ?? null });
              }
              R.pathSeen.set(key, W.steps);
            }
          }
        }
      }
      for (const c of traffic.cars) if (c.active && c.yielding && c.xing && Math.abs(c.xing.sx - tr.s) < 150) {
        yielded.add(c.id);
        // where a yielding car stands: its front bumper's (half its length ahead of its middle) distance from the track centre line
        if ((c.vNow ?? 1) < 0.05 && !(R.bumper ||= new Map()).has(c.id)) {
          const seq = traffic._seq(c); let fp = null;
          for (const [path, off] of seq) { const s = c.half - off; if (s <= path.length) { fp = path.at(s); break; } }
          const n = fp && G.route.nearest(fp.x, fp.y);
          if (n) R.bumper.set(c.id, n.d);
        }
      }
      for (const xc of G.crossing() || []) {
        const d = xc.s - tr.s;
        if (d > 0 && d < 100 && tr.v > 0.5) crossed.add(xc.car.id);
        if (xc.onTrack && d > 0 && tr.v > 2 && d < (tr.v * tr.v) / 2 + 10 && !cut.has(xc.car.id)) {
          cut.add(xc.car.id);
          R.cuts.push({ s: rel(tr.s), d: Math.round(d), v: +(tr.v * 3.6).toFixed(0), bold: !!xc.car.bold,
            // (#560: seconds since a circle of cars let it go, if within a minute)
            letGo: G.clock() - (xc.car.letGoAt ?? -Infinity) < 60 ? Math.round(G.clock() - xc.car.letGoAt) : null });
        }
      }
    },
    result() {
      const bump = [...(R.bumper || new Map()).values()].sort((a, b) => a - b);
      const q = (p) => (bump.length ? +bump[Math.min(bump.length - 1, Math.floor(p * bump.length))].toFixed(1) : null);
      return {
        // (#560: the heads of chains standing a minute or more, by kind; the circles let go by class; those through a tram
        // broken; cars given up)
        waits: { chainHeads: traffic.longChainCount || {}, circlesLetGo: traffic.circlesLetGo || {}, cyclesBroken: traffic.cyclesBroken || 0, givenUp: traffic.givenUp || 0 },
        carsIntoJunctions: { green: R.carGreen || 0, amber: R.carAmber || 0, red: R.carRed || 0 }, carRedWhy: R.carRedWhy || [], bumperToTrackCentre: { n: bump.length, min: q(0), median: q(0.5), max: q(0.999) },
        // #602: yielding cars' nearest body corner to each track (stood within FOUL of it: on it); the fouls by track and tram
        stance: (() => { const out = {}; for (const k of ['ours', 'back']) { const v = [...(R.stance || new Map())].filter(([key]) => key.startsWith(k)).map(([, d]) => d).sort((a, b) => a - b); out[k] = { n: v.length, min: v[0] ?? null, median: v[Math.floor(v.length / 2)] ?? null, within: v.filter((d) => d < FOUL).length }; } return out; })(),
        fouls: { ours: [...(R.foul || new Map()).values()].filter((f) => f.track === 'ours').length, back: [...(R.foul || new Map()).values()].filter((f) => f.track === 'back').length,
          places: [...(R.foul || new Map()).values()].slice(0, 30) },
        // #602: cars inside our tram's body (bodyHits, once per car, its deepest moment); cars standing 0.5 s and more across a
        // track in the swept body of a tram there or coming within 40 m: on ours (inPath) and the opposite one (inPathBack)
        bodyHits: (R.body || new Map()).size, bodyAt: [...(R.body || new Map()).values()].sort((a, b) => b.depth - a.depth).slice(0, 20),
        inPath: [...(R.inPath || new Map()).values()].filter((f) => f.track === 'ours').length, inPathBack: [...(R.inPath || new Map()).values()].filter((f) => f.track === 'back').length,
        inPathAt: [...(R.inPath || new Map()).values()].slice(0, 30),
        yielded: yielded.size, crossedAhead: crossed.size, closeCuts: R.cuts.length, closeCutsBold: R.cuts.filter((c) => c.bold).length, cuts: R.cuts,
      };
    },
  };
}

export async function run(seed = 1, opts = {}) {
  // (opts.stopAt: end where our tram reaches this route s, opts.stopT: once the run's clock has gone this many s, a
  // replay of the moment, ?replay=CHECK&seed=N&at=S or &t=T, src/main.js replayTo; opts.progress: a line per chunk)
  const { trip = 40, chunk = 400, weather = 'dry', stopAt = Infinity, stopT = Infinity, progress = () => {} } = opts;
  window.headless = true;
  // the run (src/run.js, #226): its seeded stream, the first stop, the autopilot driving; nothing from the real weather:
  // the menu's default temperature is today's Prague forecast, which sets the autopilot's heaters and flap (#205)
  const run = await window.startRun({ seed: seed >>> 0, startStop: 0, trip, weather, obstacles: 'normal', temp: 'autumn', autopilot: true });
  const { game, traffic, pilot } = run, camera = window.camera;
  game.pilot = pilot; // (for the watchers: what it stops for, tools/bench/stops.js)
  const stuck = stuckWatch(game);
  // (other checks' watchers along on the same drive, opts.also: [(game, traffic, { view }) => watcher], #205; view: the
  // traffic as drawn, src/trafficView.js)
  const also = (opts.also || []).map((make) => make(game, traffic, { view: run.trafficView }));
  game.paused = false;
  const R = window._u3 = { seed, steps: 0, done: false, bells: 0, hits: [] };
  const t0 = R.t0 = game.clock; // (the run's clock at its start: a replay's t counts from it)
  const carCounts = carsWatch(traffic, { route: game.route, height: (s) => game.profile.height(s), tram: game.tram, crossing: () => game.carsCrossing, clock: () => game.clock });
  const ring = game.ringBell.bind(game);
  game.ringBell = () => { R.bells++; ring(); };
  // our own signal penalties, with the signal's state (what led to it)
  const pen = game.penalty.bind(game);
  game.penalty = (kind, pts, msg) => {
    if (kind === 'signal') {
      const sig = game.signals.filter((x) => Math.abs(x.s - game.tram.s) < 5)[0];
      (R.sig ||= []).push({ s: Math.round(game.tram.s), v: +game.tram.v.toFixed(1), sigS: sig && Math.round(sig.s), t: sig?.t !== undefined ? +sig.t.toFixed(1) : null, ext: sig?.ext !== undefined ? +sig.ext.toFixed(1) : null, cycle: sig && sig.cycle, goDir: sig?.goDir,
        sinceStop: sig && +(game.clock - sig.stopSince).toFixed(1), trail: (R.trail || []).slice(-12).join(' | ') });
    }
    pen(kind, pts, msg);
  };
  const coll = game._collision.bind(game);
  game._collision = (what, pts) => {
    // (the scene: the crossing cars at the tram's front)
    const tr = game.tram;
    const cars = (game.carsCrossing || []).filter((x) => Math.abs(x.s - tr.s) < 6).map((x) => ({ d: +(x.s - tr.s).toFixed(1), onTrack: x.onTrack, v: +(x.car.vNow ?? 0).toFixed(1), front: x.car.xing && +(x.car.xing.dC - x.car.half).toFixed(1), bold: !!x.car.bold, light: x.car.lane?.light ? traffic.lightAspect(x.car.lane.light) : null, conn: !!x.car.conn, lightGo: !!x.car.lightGo }));
    R.hits.push({ what, s: Math.round(tr.s), v: +(tr.v * 3.6).toFixed(0), notch: tr.notch, cars, trail: (R.ctrail || []).slice(-10).join(' | ') });
    coll(what, pts);
  };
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
        if (game.finished || game.tram.s > game.route.length - 5 || game.tram.s >= stopAt || game.clock - t0 >= stopT) { R.done = true; break; }
        const alsoBefore = also.map((w) => w.before());
        // (headless nothing moves the camera: keep it at the cab for the once-a-second draw; the cars spawn round the
        // tram's front whatever it shows, traffic.focus, #722)
        const tr = game.tram, q = game.route.at(tr.s);
        camera.position.set(q.x, game.profile.height(tr.s) + 2.6, -q.y);
        carCounts.before();
        run.step(h, null, camera); R.steps++;
        also.forEach((w, i) => w.after(alsoBefore[i]));
        carCounts.after();
        // (optional watch: every step, the cars within 40 m of route position opts.watch while the tram is
        // within 150 m before it: their lane, plan, crossings seen, decision)
        if (opts.watch && tr.s > opts.watch - 150 && tr.s < opts.watch + 5) {
          const W = game.route.at(opts.watch);
          for (const c of traffic.cars) {
            if (!c.active) continue;
            const p = traffic.carPoint ? traffic.carPoint(c) : c.path.at(c.s); // (its place across its strip, #1191)
            if (Math.hypot(p.x - W.x, p.y - W.y) > 40) continue;
            (R.watch ||= []).push(`${(game.clock % 1000).toFixed(1)} tram${Math.round(opts.watch - tr.s)} #${c.id} ${c.conn ? 'conn' : 'lane' + c.lane.id} toEnd${(c.toEnd ?? 0).toFixed(1)} next${c.next ? c.next.id : '-'} v${(c.vNow ?? 0).toFixed(1)} xing${c.xing ? `${Math.round(c.xing.sx)}@${(c.xing.dC - c.half).toFixed(1)}` : '-'}${c.yielding ? ' Y' : ''} why${c.why ?? '-'}${c.jBlock != null ? ' jb' + c.jBlock : ''} lead${c.lead?.id ?? '-'}`);
          }
        }
        // (a trail of crossing cars ahead of the tram, every 0.5 s: for the collision scene)
        if (R.steps % 15 === 0) {
          const cc = traffic.cars.filter((c) => c.active && c.xing && c.xing.sx > tr.s - 2 && c.xing.sx - tr.s < 40)
            .map((c) => `#${c.id} x${Math.round(c.xing.sx - tr.s)}m front${(c.xing.dC - c.half).toFixed(1)} v${(c.vNow ?? 0).toFixed(1)}${c.yielding ? ' YIELD' : ''}${c.bold ? ' bold' : ''}${c.conn ? ' conn' : ''}`);
          (R.ctrail ||= []).push(`${Math.round(game.clock)} tram ${(tr.v * 3.6).toFixed(0)}km/h n${tr.notch} [${cc.join(', ')}]`);
          if (R.ctrail.length > 30) R.ctrail.shift();
        }
        // (a trail of our tram near signals: s, v, the next signal's state, t, ext; every 0.5 s)
        if (R.steps % 15 === 0) {
          const nx = game.signals.find((x) => x.s > tr.s - 1);
          if (nx && nx.s - tr.s < 120) { (R.trail ||= []).push(`${Math.round(game.clock)} s${Math.round(tr.s)} v${tr.v.toFixed(1)} ${Math.round(nx.s)}:${nx.state} t${nx.t?.toFixed(1) ?? (nx.gauntlet ? "gauntlet" : "-")} x${nx.ext?.toFixed(1) ?? "-"}${nx.backCommitted ? ' B' : ''} P${game.pilot?.goThrough === nx ? 'go' : game.pilot?.stopFor === nx ? 'stop' : '-'}:${game.pilot?.stopWhy ?? '-'}@${game.pilot?.stopAtS == null ? '-' : Math.round(game.pilot.stopAtS)} n${tr.notch} a${tr.a.toFixed(2)}${nx.aheadCommitted ? ' A' : ''}`); if (R.trail.length > 40) R.trail.shift(); }
        }
      }
      R.tramS = Math.round(game.tram.s);
      progress(`drive: ${Math.round(game.clock)} s, s ${R.tramS}, stop ${game.nextStop}`);
      if ((R.stuck = stuck()) !== null) { R.done = true; R.stuckScene = stuckScene(game, traffic, pilot); }
      if (!R.done) next(tick);
      else resolve();
    };
    tick();
  });
  return { seed, watch: R.watch || [], stuck: R.stuck ?? null,
    // (#560: the heads of chains standing a minute or more, by kind; the circles let go by class; those through a tram
    // broken; cars given up)
    ...carCounts.result(), stuckScene: R.stuckScene || null,
    bells: R.bells, hits: R.hits.length, collisions: R.hits, signalPenalty: game.penalties.signal || 0, signalEvents: R.sig || [], collisionPenalty: Math.round(game.penalties.collision || 0),
    // #32: the facing switches driven over on the graph, ours and the AI trams': each in the leg its route request asked
    // for (onRoute), or against it (wrong: the tram stood at its tip); null on a line without a route over the graph
    switches: game.tram.place ? { ours: { ...game.tram.place.log }, theirs: { ...game.aiSwitchLog } } : null,
    also: also.map((w) => w.result(seed, R.stuck ?? null, R.stuckScene || null)) };
}
