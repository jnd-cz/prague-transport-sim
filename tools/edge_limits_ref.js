// SPDX-License-Identifier: AGPL-3.0-or-later
// The page's speed limit and sign rules as they were until #1056 (src/route.js speedLimits and _designSpeed,
// src/speedSigns.js planSigns and its inputs, on main 467a9777): tools/test_edge_limits.py's reference, which the
// build's (tools/edge_limits.py) are held to on the five lines. Not the game's: it reads the build's (src/edgeLimits.js).

// the curve and posted speed a metre, CURVE_AHEAD before and `past` after, and the stretches
export const LIMITS = {
  designSpeed(r, s, rad, cant, accel) {
    const { osm } = r._speedInfo(s), floor = r.curveFloor ?? 10;
    const v = rad < 25 ? floor : Math.max(floor, Math.floor(Math.sqrt(((accel ?? 0.8) + cant * 9.81 / 1.5) * rad) * 3.6));
    return Math.min(osm ? Math.min(osm, r.speedTop ?? osm) : 50, v);
  },
  limits(r, extra = [], past = 0, accel = r.curveAccel) {
    const metres = Math.ceil(r.length) + 1, curve = new Float32Array(metres), base = new Float32Array(metres);
    for (let m = 0; m < metres; m++) curve[m] = LIMITS.designSpeed(r, m, r._radius(m), r.cantAt(m), accel);
    for (let m = 0; m < metres; m++) {
      let v = 99;
      for (let j = Math.max(0, m - past); j <= Math.min(metres - 1, m + 5); j++) v = Math.min(v, curve[j]);
      base[m] = v;
    }
    const fine = new Float32Array(metres).fill(99);
    for (const e of extra) for (let m = Math.max(0, Math.floor(e.from)); m <= Math.min(metres - 1, Math.floor(e.to)); m++) fine[m] = Math.min(fine[m], e.v);
    const metre = (s) => Math.max(0, Math.min(metres - 1, Math.floor(s)));
    return { restriction: (s) => fine[metre(s)], at: (s) => { const m = metre(s); return Math.min(base[m], fine[m]); } };
  },
};

// ------------------------------------------------------------------ where the signs stand
const GENERAL = 50;              // km/h: `max-speed`
const MIN_STRETCH = 25;          // m: the game's old rule, a change shorter than this gets no sign (src/game.js _initSigns)
const NEAR_TRACKWORK = 15;       // m: a 15 km/h piece this near a switch or crossing is that rule's own: D 1/2 gives it no sign
const WARN_DROP = 30;            // km/h: § 49.15, the warning board stands where the speed falls by this or more
const SERVICE_BRAKE = 0.7;       // m/s²: the braking distance (D 1/2 § 2.8, the same rate as Game.nextLimitChange)
const NEAR_SIGN = 35;            // m: a sign that would stand this close after the last one gives way (src/game.js _initSigns)

// the braking distance from v km/h, whole 5 m
function brakingDistance(v) {
  const ms = v / 3.6;
  return Math.ceil(ms * ms / (2 * SERVICE_BRAKE) / 5) * 5;
}

// Runs of equal posted speed (0 = none: the general 50) as [{from, to, v}], step m apart.
function postedRuns(posted, step = 5) {
  const out = [];
  for (let i = 0, j; i < posted.length; i = j) {
    for (j = i; j < posted.length && posted[j] === posted[i];) j++;
    out.push({ from: i * step, to: j * step, v: posted[i] || GENERAL });
  }
  // a piece shorter than MIN_STRETCH takes the speed around it unless it is lower (a sign must be there to obey it)
  return out;
}

// The signs a line's route takes. `posted`: km/h per step (data.speed.osm); `top`: the car's highest speed; `trackwork`:
// route positions of its switches and crossings; `smallRadius`: [{from, to}] curves under 25 m; `zones`: [{from, to, v, hours}].
// A rule of a stretch, with its places; the kinds with no list of places yet (slow, point, switchV) are not planned.
function planSigns({ posted, step = 5, top = 65, trackwork = [], smallRadius = [], zones = [], gradients = [] }) {
  const out = [];
  const onTrackwork = (r) => trackwork.some((s) => s > r.from - NEAR_TRACKWORK && s < r.to + NEAR_TRACKWORK);
  // signed stretches: under 50 outside the switches' and crossings' own pieces, over 50 always
  const runs = [];
  for (const r of postedRuns(posted, step)) {
    const v = Math.min(r.v, top);
    const own = v === 15 && onTrackwork(r);
    const short = r.to - r.from < MIN_STRETCH && v !== GENERAL;
    const speed = own || short ? null : v;
    const last = runs[runs.length - 1];
    if (last && (speed === null || speed === last.v)) { last.to = r.to; continue; }
    runs.push({ from: r.from, to: r.to, v: speed ?? GENERAL });
  }
  for (let i = 1; i < runs.length; i++) {
    const a = runs[i - 1], b = runs[i];
    if (b.v === a.v) continue;
    if (b.v > GENERAL) out.push({ kind: 'higher', v: b.v, s: b.from });
    else if (b.v < GENERAL) {
      out.push({ kind: 'restriction', v: b.v, s: b.from });
      if (a.v - b.v >= WARN_DROP && b.from > brakingDistance(a.v)) out.push({ kind: 'warning', digit: Math.floor(b.v / 10), s: b.from - brakingDistance(a.v) });
    } else out.push({ kind: a.v > GENERAL ? 'higherEnd' : 'end', s: b.from });
  }
  for (const c of smallRadius) {
    if (trackwork.some((s) => s > c.from - NEAR_TRACKWORK && s < c.to + NEAR_TRACKWORK)) continue;
    out.push({ kind: 'smallRadius', s: c.from, curve: c.side || 'right', v: 15 });
  }
  for (const z of zones) {
    out.push({ kind: 'zone', v: z.v, hours: z.hours || '22 - 6 h', s: z.from });
    out.push({ kind: 'zoneEnd', v: z.v, hours: z.hours || '22 - 6 h', s: z.to });
  }
  for (const d of gradients) {
    out.push({ kind: d.up ? 'climb' : 'descent', permille: d.permille, s: d.from });
    out.push({ kind: d.up ? 'climbEnd' : 'descentEnd', permille: d.permille, s: d.to });
  }
  out.sort((a, b) => a.s - b.s);
  // a board crowding the one before it gives way, unless it is the restriction itself (it is the rule)
  const kept = [];
  for (const g of out) {
    const prev = kept[kept.length - 1];
    if (prev && g.s - prev.s < NEAR_SIGN && (g.kind === 'warning' || prev.kind === 'warning')) { if (g.kind !== 'warning') { kept.pop(); kept.push(g); } continue; }
    kept.push(g);
  }
  return kept;
}

// The listed gradients on this route as [{from, to, permille, up}] (route metres), for planSigns. A list entry names the
// stops either side and which way it falls; the route may pass them either way. The board stands where the listed length
// falls or rises the most between the two stops, read off `heightAt(s)` in 10 m steps.
function locateGradients(gradients, stops, heightAt) {
  const out = [];
  for (const gr of gradients) {
    const a = stops.find((q) => q.name === gr.from), b = stops.find((q) => q.name === gr.to);
    if (!a || !b) continue;
    const s0 = Math.min(a.s, b.s), s1 = Math.max(a.s, b.s), len = Math.min(gr.length || s1 - s0, s1 - s0);
    // the route descends where it meets `from` first and the list says it falls from there
    const up = (a.s < b.s) !== gr.descending;
    let best = s0, most = -Infinity;
    for (let s = s0; s + len <= s1 + 0.1; s += 10) {
      const d = (heightAt(s + len) - heightAt(s)) * (up ? 1 : -1);
      if (d > most) { most = d; best = s; }
    }
    out.push({ from: Math.round(best), to: Math.round(best + len), permille: gr.permille, up });
  }
  return out;
}

// Curves under 25 m radius (D 1/2 § 49.19), [{from, to, side}] in route metres: `radiusAt(s)` and `turnAt(s)` (the
// heading's change, + left) read every `step` m. A run shorter than `min` m is the radius estimate's noise.
const SMALL_RADIUS = 25;
function smallRadiusCurves(length, radiusAt, turnAt, step = 2, min = 6) {
  const out = [];
  let run = null;
  for (let s = 0; s <= length; s += step) {
    if (radiusAt(s) < SMALL_RADIUS) {
      if (!run) run = { from: s, to: s, turn: 0 };
      run.to = s; run.turn += turnAt(s);
    } else if (run) {
      if (run.to - run.from >= min) out.push({ from: run.from, to: run.to, side: run.turn > 0 ? 'left' : 'right' });
      run = null;
    }
  }
  if (run && run.to - run.from >= min) out.push({ from: run.from, to: run.to, side: run.turn > 0 ? 'left' : 'right' });
  return out;
}

// A sign standing within `reach` m past a facing switch the route leaves by its diverging branch holds for that branch:
// it carries the branch's arrow (D 1/2 § 49.13, photo: "10" with an arrow over a fork).
function withArrows(signs, switches, reach = 15) {
  return signs.map((g) => {
    if (!['restriction', 'point', 'switchV', 'slow'].includes(g.kind)) return g;   // the "r" sign draws its own curve's arrow
    const w = switches.find((x) => x.routeDiverging && g.s >= x.s - 2 && g.s <= x.s + reach);
    return w ? { ...g, arrow: w.routeSide === 'right' ? 'right' : 'left' } : g;
  });
}

export const SIGNS = { planSigns, smallRadiusCurves, locateGradients, withArrows, brakingDistance, postedRuns };
