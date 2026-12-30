# SPDX-License-Identifier: AGPL-3.0-or-later
"""Test drives of the autopilot on the T3 (#351, src/autopilot.js, src/tr37.js), on made-up straight lines without the game:
python -P -E tools/test_drives.py [--report FILE] [-k NAME]
(its own server on a free port; a blank page imports the modules through sync_playwright; --report saves each drive's time series).
The real Autopilot and Tram, with a small stand-in for the game: a stop or signal is a place on the line, a tram ahead a script.
What must hold, from the maintainer (#351: smooth braking towards a stop sign, no jump back to drive unless following a
tram in front) and the ČKD manuals (T3SU-03 p. 4-6): one approach to a stop with no drive pedal after the first brake,
no shoes at speed, the stop within ±2.4 m of the point, and a pedal that does not hunt."""
import faulthandler
import functools
import http.server
import json
import os
import sys
import threading

from playwright.sync_api import sync_playwright

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # (python -P leaves tools/ out)
import gpu  # noqa: E402  (Chromium on the GPU where it has one, #463)
import serve  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

RUN = """async (only) => {
  const { Tram } = await import('/src/tram.js');
  const { Autopilot } = await import('/src/autopilot.js');
  const { lowerAhead } = await import('/src/edgeLimits.js');
  const h = 1 / 30;
  // a line: stops [s], limit (km/h) or limits [[s, km/h]], grade(s), signals [{ s, states: [[t, state]] }], ahead { s, length, moves: [[t, v]] }, crossing { s, from, to } (a car crossing the track there, from t to t), contact (s of an overhead contact for a turn; under: 'straight' for one to coast under), radius (the curve's, m), wrong (s of a switch its contact threw against the run's route), mild (the time in hand, 0-1), mu (the rail's adhesion, 0.15 on autumn's wet leaves), patches [[s, s]] (leaf patches, 0.06), sand (what is left in the box, 0-1)
  const drive = (o) => {
    const tr = new Tram(o.cars ?? 2);
    tr.eq.mode = 'advanced';
    tr.passengers = o.pax ?? 0;
    tr.s = o.from ?? 0;
    if (o.supply) tr.supply = o.supply;
    if (o.sand !== undefined) tr.sand = o.sand;
    const muAt = (s) => (o.patches || []).some(([a, b]) => s > a && s < b) ? o.patchMu ?? 0.06 : o.mu ?? 0.3;
    const limitAt = (s) => { if (!o.limits) return o.limit ?? 50; let k = o.limits[0][1]; for (const [a, v] of o.limits) if (s >= a) k = v; return k; };
    const R = { name: o.name, series: [], changes: 0, flips: [], stands: [], shoes: 0, maxDecel: 0, maxJerk: 0, overrun: 0, slipSecs: 0, slideSecs: 0, emergencies: 0, overLimit: -99, lineJ: 0, mechJ: 0, brakeJ: 0, irons: [] };
    const stops = (o.stops || []).map((s, i) => ({ name: 'S' + i, target: s, served: false, waiting: 0, alight: 0, alightFrac: 0, request: false, sched: 0, zone: [s - 2.5, s + 3] }));
    const ahead = o.ahead ? { ...o.ahead, v: 0 } : null;
    const g = {
      tram: tr, onRun: !!o.onRun, clock: 0, stops, nextStop: 0, doorState: 'closed', muBase: o.mu ?? 0.3, muAt, obstacles: [], carsOnTrack: [], carsCrossing: [], switches: [], opts: { autoIrc: true },
      climate: { tout: 15, tin: 20, tcab: 20, saloon: 0, cab: 0, flap: false },
      profile: { grade: (s) => (o.grade ? o.grade(s) : 0), ...(o.radius ? { radiusAt: () => o.radius } : {}) },
      signals: (o.signals || []).map((x) => ({ s: x.s, cross: x.s + 15, state: 'go', states: x.states })),
      toggleDoors() {
        const st = stops[this.nextStop];
        if (this.doorState === 'closed') { this.doorState = 'open'; st.served = true; st.sched = this.clock + 5; R.stands.push({ stop: st.name, err: +(st.target - tr.s).toFixed(2), T: +this.clock.toFixed(1) }); }
        else { this.doorState = 'closed'; this.nextStop++; }
      },
      _atStop(st) { return tr.s >= st.zone[0] && tr.s <= st.zone[1]; },
      get currentLimit() { return limitAt(tr.s); },
      limitsAhead() { return lowerAhead(limitAt, limitAt(tr.s), tr.s); },
      tramAheadGap() { return ahead ? ahead.s - ahead.length - tr.s : null; },
      keepClear() { return null; }, ringBell() {}, irc() {}, heatingDraws() { return false; },
      putRight: o.wrong ?? null, crowbar() { R.irons.push({ d: +(o.wrong - tr.s).toFixed(1), T: +this.clock.toFixed(1) }); this.putRight = null; },
      nextContact() { return o.contact && !R.contact ? { contact: o.contact, required: o.under ?? 'diverging' } : null; },
    };
    const pilot = new Autopilot();
    // (o.mild: the time in hand as src/autopilot.js _mild has it, 0 to 1; the stand-in has no timetable)
    if (o.mild != null) pilot._mild = () => ((pilot.inHand = 10 + 30 * o.mild), o.mild);
    let last = tr.notch, braked = false, lastA = 0, jf = 0, T = 0, step = 0;
    const end = o.secs ?? 240, lastS = o.until ?? Infinity;
    while (T < end) {
      T += h; g.clock = T; step++;
      for (const x of g.signals) for (const [t, state] of x.states) if (T >= t) x.state = state;
      if (ahead) {
        for (const [t, v] of ahead.moves) if (T >= t) ahead.v = v;
        ahead.s += ahead.v * h;
        R.minGap = Math.min(R.minGap ?? Infinity, ahead.s - ahead.length - tr.s);
      }
      if (o.crossing) g.carsCrossing = T >= (o.crossing.from ?? 0) && T <= (o.crossing.to ?? Infinity) ? [o.crossing] : [];
      if (o.crossing?.near != null && g.carsCrossing.length) R.clearance = o.crossing.near - tr.s;
      const plan = pilot.step(g, h) || {};
      tr.update(h, { grade: g.profile.grade(tr.s), radius: o.radius ?? Infinity, doorsOpen: g.doorState !== 'closed', mu: muAt, rail: o.rail ?? (o.leaves ? 'leaves' : 'dry'), sandKey: !!pilot.input.sand });
      if (tr.slip) R.slipSecs += h;
      if (tr.electric > 0) { R.lineJ += tr.electric * h; R.mechJ += Math.max(0, tr.drive * tr.v) * h; } else R.brakeJ -= tr.electric * h;
      if (tr.slide) R.slideSecs += h;
      if (tr.notch === -6 && last !== -6) R.emergencies++;
      if (o.contact && !R.contact && tr.panto >= o.contact) R.contact = { under: o.under ?? 'diverging', kmh: +tr.kmh.toFixed(1), step: tr.notch, p: +tr.eq.p.toFixed(1), drawn: tr.drawing || (!!pilot.input.switchBtn && tr.eq.buttonLive) };
      const n = tr.notch, st = stops[g.nextStop], d = st ? st.target - tr.s : null;
      if (n !== last) { R.changes++; last = n; }
      // an approach: from the first brake pedal with the stop or the next stopping signal within reach
      const target = g.signals.filter((x) => x.s > tr.s && x.state !== 'go').map((x) => x.s - 3)[0] ?? (st && !st.served ? st.target : null);
      if (n < 0 && target !== null && target - tr.s < (tr.v * tr.v) / 1.3 + 10) braked = true;
      if (n < 0 && braked && tr.eq.shoe === 2 && tr.v > 8 / 3.6) R.shoes++;
      if (n > 0 && braked) { R.flips.push({ T: +T.toFixed(1), s: +tr.s.toFixed(1), kmh: +tr.kmh.toFixed(1), step: n, gap: g.tramAheadGap() === null ? null : +g.tramAheadGap().toFixed(1), car: !!o.crossing && T >= (o.crossing.from ?? 0) && T <= (o.crossing.to ?? Infinity) + 2 }); braked = false; }
      if (tr.v < 0.02) braked = false;
      R.maxDecel = Math.max(R.maxDecel, -tr.a);
      R.overLimit = Math.max(R.overLimit, tr.kmh - limitAt(tr.s));
      jf += ((tr.a - lastA) * 30 - jf) * 0.17;
      lastA = tr.a;
      if (tr.v > 0.2) R.maxJerk = Math.max(R.maxJerk, Math.abs(jf));
      for (const x of g.signals) if (x.state === 'stop' && x.s < tr.s && x.s > tr.s - 1 && tr.v > 0) R.overrun++; // (on red: a blinking GO may be passed, D 1/2 § 42.8)
      if (step % 8 === 0) R.series.push([+T.toFixed(2), +tr.s.toFixed(1), +tr.kmh.toFixed(1), n, +tr.eq.p.toFixed(1), Math.round(tr.current), Math.round(tr.voltage), Math.round(tr.eq.mg.rpm), tr.eq.shoe, +tr.a.toFixed(2), d === null ? null : +d.toFixed(1), g.tramAheadGap() === null ? null : +g.tramAheadGap().toFixed(1), tr.slip ? 1 : 0, tr.sanding ? 1 : 0, tr.slide ? 1 : 0, +(plan.vt ?? -1).toFixed(2), +(plan.vtDrive ?? -1).toFixed(2)]);
      if (tr.s >= lastS || (g.nextStop >= stops.length && o.endAtLastStop !== false)) break;
    }
    R.secs = +T.toFixed(1); R.lastKmh = +tr.kmh.toFixed(1); R.lastS = +tr.s.toFixed(1); R.maxDecel = +R.maxDecel.toFixed(2); R.maxJerk = +R.maxJerk.toFixed(2);
    R.minU = Math.min(...R.series.map((x) => x[6]));
    R.overLimit = +R.overLimit.toFixed(1);
    // (Wh a drive: from the wire, of it not the motors' work (the starting resistors above all), burnt braking)
    R.lineWh = Math.round(R.lineJ / 3600); R.wasteWh = Math.round((R.lineJ - R.mechJ) / 3600); R.brakeWh = Math.round(R.brakeJ / 3600);
    R.sandLeft = +tr.sand.toFixed(2); R.slipSecs = +R.slipSecs.toFixed(1); R.slideSecs = +R.slideSecs.toFixed(1); R.finished = g.nextStop >= stops.length;
    return R;
  };
  const uphill = (g) => () => g;
  const S = [
    { name: 'level, empty', stops: [20, 700], limit: 50 },
    { name: 'level, full', stops: [20, 700], limit: 50, pax: 220 },
    { name: 'level, crush load', stops: [20, 700], limit: 50, pax: 320 },
    { name: 'one car', stops: [20, 700], limit: 50, cars: 1 },
    { name: 'up 40 per mille', stops: [20, 700], limit: 50, grade: uphill(0.04), pax: 100 },
    { name: 'up 80 per mille', stops: [20, 500], limit: 30, grade: uphill(0.08), pax: 100 },
    { name: 'down 40 per mille', stops: [20, 700], limit: 50, grade: uphill(-0.04), pax: 100 },
    { name: 'down 70 per mille', stops: [20, 600], limit: 30, grade: uphill(-0.07), pax: 100 },
    { name: 'crest into the stop', stops: [20, 600], limit: 50, grade: (s) => (s < 450 ? 0.04 : -0.05), pax: 100 },
    { name: 'stops 120 m apart', stops: [20, 140, 260, 380], limit: 50, pax: 60, secs: 200 },
    { name: 'stops 60 m apart', stops: [20, 80, 140], limit: 50, pax: 60, secs: 120 },
    { name: 'slow street', stops: [20, 400], limit: 15, pax: 60 },
    { name: 'limit, then the stop', stops: [20, 800], limits: [[0, 50], [400, 20], [500, 50]], pax: 60 },
    { name: 'limit just before the stop', stops: [20, 600], limits: [[0, 50], [480, 15]], pax: 60 },
    // (a slow stretch that ends 90 m before a stop: coast on into it, as the real rides did, not drive up between two brakings)
    { name: 'limit ends 90 m before the stop', stops: [20, 700], limits: [[0, 50], [300, 20], [610, 50]], pax: 60 },
    // (a slower limit past a lower one hides it no more: 45-50 km/h with a 10 km/h switch 100-120 m on, it came in up to 8 km/h too fast, #733)
    ...[[45, 100], [48, 100], [48, 120], [50, 120]].map(([v, d]) => ({ name: `limit 65 to ${v}, 10 after ${d} m`, stops: [20, 900], limits: [[0, 65], [500, v], [500 + d, 10], [530 + d, 45]], pax: 60 })),
    { name: 'weak wire', stops: [20, 900], limit: 60, pax: 100, supply: { u0: 650, r: 0.25, floor: 400 } },
    { name: 'stiff wire', stops: [20, 900], limit: 60, pax: 100, supply: { u0: 650, r: 0.03 } },
    { name: 'red at a signal, in good time', stops: [20, 900], limit: 50, pax: 60, signals: [{ s: 500, states: [[0, 'stop'], [75, 'go']] }] },
    { name: 'red turns green on the way in', stops: [20, 900], limit: 50, pax: 60, signals: [{ s: 500, states: [[0, 'stop'], [32, 'go']] }] },
    { name: 'green turns red close by', stops: [20, 900], limit: 50, pax: 60, signals: [{ s: 500, states: [[0, 'go'], [36, 'warn'], [39, 'stop'], [80, 'go']] }] },
    // (the blinking GO held for a tram the controller counts as committed, 3 s and 10 s more, then red: decided to stop, it went on at
    // the edge of service braking and crossed on red, line 9 seed 1 on #22's data, #408; at 30 km/h towards a junction)
    ...[60, 61, 62, 63, 64, 65, 66, 67].map((t) => ({ name: `green blinks held 13 s, at ${t} s`, stops: [20, 900], limits: [[0, 50], [420, 30]], pax: 60, signals: [{ s: 500, states: [[0, 'go'], [t, 'warn'], [t + 13, 'stop'], [t + 60, 'go']] }] })),
    { name: 'tram ahead stands at the stop, then leaves', stops: [20, 700], limit: 50, pax: 60, ahead: { s: 700, length: 30.24, moves: [[0, 0], [62, 6]] } },
    // (down to Pod Karlovem, 45 to 67 ‰, behind a tram standing at the stop: step 5 makes 0.5-0.6 m/s² there, and planned at 0.65,
    // or without the time the brake takes to come in, the autopilot ran into it, #1017)
    ...[[1, 25], [1, 90], [2, 60], [2, 220]].map(([cars, pax]) => ({ name: `tram ahead stands at the stop, down 67 per mille, ${cars} car, ${pax} aboard`, cars, pax, stops: [20, 500], limit: 50,
      grade: (s) => (s < 150 ? 0 : s < 380 ? -0.056 : s < 420 ? -0.046 : -0.067), ahead: { s: 500, length: 30.24, moves: [[0, 0], [110, 6]] } })),
    // (a full car: step 5 holds it at 4 km/h there and the full shoes never come in, so the last half metre takes the track brakes)
    { name: 'down 64 per mille, full car', cars: 1, pax: 110, stops: [20, 500], limit: 50, grade: (s) => (s < 150 ? 0 : -0.064) },
    { name: 'tram ahead creeps on', stops: [20, 900], limit: 50, pax: 60, ahead: { s: 400, length: 30.24, moves: [[0, 2]] } },
    // (the bell rings for it, and the stop does not change: it took the last-metres rule away and stood 3.6 m short, line 17 seed 5, Nádraží Modřany)
    { name: 'car crossing past the stop', stops: [20, 600], limit: 50, pax: 60, crossing: { s: 640 } },
    { name: 'car crossing past the stop, downhill', stops: [20, 600], limit: 50, pax: 60, grade: uphill(-0.022), crossing: { s: 640 } },
    // (its point, 6 m short of it, comes before the stop for a moment: the plan forgot the stop and drove, line 22 seed 5 at Radošovická, line 37 seed 4 at U Elektry)
    ...[62, 64, 66, 68, 70, 72].map((t) => ({ name: `car crossing just past the stop, uphill, at ${t} s`, stops: [20, 600], limit: 50, pax: 60, grade: uphill(0.02), crossing: { s: 603, from: t, to: t + 2 } })),
    // (the car gone, the brake it took comes off soon enough to reach the point: it rolled out 5 m short up 40 per mille, line 17 at Palackého náměstí)
    ...[58, 60, 62, 64, 66].map((t) => ({ name: `car crossing just past the stop, up 40 per mille, at ${t} s`, stops: [20, 600], limit: 50, pax: 60, grade: uphill(0.04), crossing: { s: 603, from: t, to: t + 1.5 } })),
    // (on either page, hold the live switch button until the pantograph is past the contact even if
    // the drive pedal is requested again: at 19.7 km/h it was still braking on step 3 there, #1203)
    { name: 'city turn at a falling limit', onRun: true, stops: [20, 272], limits: [[0, 50], [195, 20]], grade: uphill(0.01), pax: 10, contact: 180 },
    { name: 'line turn at a falling limit', onRun: false, stops: [20, 272], limits: [[0, 50], [195, 20]], grade: uphill(0.01), pax: 10, contact: 180 },
    // (a turn: current through the pantograph under the contact, without the drive pedal once braking for the stop)
    ...[[600, 25], [600, 40], [600, 55], [600, 150], [600, 400]].map(([s, d]) => ({ name: `turn under a contact ${d} m before the stop`, stops: [20, s], limit: 50, pax: 60, contact: s - d })),
    // (still at speed there, already braking: nothing but the drive pedal can draw the current)
    ...[[600, 70], [600, 100]].map(([s, d]) => ({ name: `turn under a contact ${d} m before the stop, at speed`, stops: [20, s], limit: 50, pax: 60, contact: s - d })),
    { name: 'turn under a contact 70 m before the stop, downhill', stops: [20, 600], limit: 50, pax: 60, grade: uphill(-0.03), contact: 530 },
    // (a contact to coast under up a climb, the collector standing so far before it: it coasted from 1.3 v + 1.5 m whatever the climb,
    // stalled, and the drive that came back passed it, Vozovna Kobylisy, #1623)
    ...[[0.068, 2.5], [0.068, 3], [0.068, 4], [0.068, 6], [0.04, 2.5], [0.04, 4], [0, 2], [0, 4]].map(([g, d]) => ({ name: `straight under a contact, from a stand ${d} m before it${g ? `, up ${g * 1000} per mille` : ''}`, from: 304.5 - d, stops: [400], limit: 30, pax: 60, grade: uphill(g), contact: 300, under: 'straight' })),
    // (behind a tram whose tail stands it that far before the contact: it stands further back, where it can gather the speed)
    ...[0.3, 1, 2, 3].map((d) => ({ name: `straight under a contact, a tram ahead ${d} m short of it, up 68 per mille`, stops: [20, 400], limit: 30, pax: 60, grade: uphill(0.068), contact: 300, under: 'straight',
      ahead: { s: 304.5 - d + 2 + 30.24, length: 30.24, moves: [[0, 0], [90, 8]] } })),
    // (or that far past it, where it would come to the contact on the crawl)
    ...[0.5, 1, 2, 3, 5].map((d) => ({ name: `straight under a contact, a tram ahead ${d} m past it, up 68 per mille`, stops: [20, 400], limit: 30, pax: 60, grade: uphill(0.068), contact: 300, under: 'straight',
      ahead: { s: 304.5 + d + 2 + 30.24, length: 30.24, moves: [[0, 0], [90, 8]] } })),
    // (in a tight curve, which holds it down a slight descent too)
    ...[[20, 0.004, 1.5], [20, 0.007, 0.6], [25, 0.01, 1], [20, 0.013, 1]].map(([radius, g, d]) => ({ name: `straight under a contact, from a stand ${d} m before it, down ${g * 1000} per mille in a curve of ${radius} m`, from: 304.5 - d, stops: [400], limit: 30, pax: 60, grade: uphill(-g), radius, contact: 300, under: 'straight' })),
    // (a switch thrown the wrong way: the driver goes to it with the switch iron from close before it, or from the stop before it, not
    // from behind a tram or a red signal further back)
    { name: 'switch iron, a stop 13 m before the switch', from: 40, stops: [87, 200], limit: 30, pax: 60, wrong: 100 },
    { name: 'switch iron', from: 60, stops: [200], limit: 30, pax: 60, wrong: 100 },
    { name: 'switch iron, a tram ahead stands 12 m before the switch', from: 60, stops: [200], limit: 30, pax: 60, wrong: 100, ahead: { s: 88 + 30.24, length: 30.24, moves: [[0, 0], [60, 8]] } },
    { name: 'switch iron, a red signal 10 m before the switch', from: 60, stops: [200], limit: 30, pax: 60, wrong: 100, signals: [{ s: 90, states: [[0, 'stop'], [60, 'go']] }] },
    // (down 36 per mille into a stop with a turn's contact 29 m before it: coasting it came to the contact at 23 km/h, the button dead,
    // turned on the drive pedal and braked at once, LO dropped and the shoes stood it 9 m short; line 22 seed 2 at Malostranská, #620)
    ...[[30, 20], [30, 29], [30, 40], [50, 29], [50, 40]].flatMap(([v, d]) => [0, 1].map((mild) => ({ name: `turn under a contact ${d} m before the stop, down 36 per mille, ${v} km/h${mild ? ', time in hand' : ''}`, stops: [20, 600], limit: v, pax: 60, grade: (s) => (s < 570 ? -0.036 : -0.02), contact: 600 - d, mild }))),
    // (down 23 per mille under a 20 km/h street's limit it coasts through on the button at 18.5 km/h: a brake step for it 3 m before the
    // contact lifted the accelerator from 29 to 32, the button died and the drive pedal turned at 19 km/h, 8 m short on the shoes; line 9
    // seeds 1 and 2 at Anděl, #620)
    // (23 m before the stop down the 20 km/h street, and 30 m with time in hand: coasting it gathered to 19.9 km/h, the braking for the stop
    // began at the contact, step 1 lifted the accelerator to 33 and the drive pedal made the turn, #627)
    ...[[23, 20, 0, 0], [23, 20, 0, 1], [23, 20, -0.023, 0], [23, 20, -0.023, 1], [23, 15, -0.023, 0], [23, 15, -0.023, 1], [30, 20, -0.023, 0], [30, 20, -0.023, 1], [40, 20, -0.023, 0], [40, 20, -0.023, 1]].map(([d, v, g, mild]) => ({ name: `turn under a contact ${d} m before the stop, a ${v} km/h street${g ? ', down 23 per mille' : ''}${mild ? ', time in hand' : ''}`, stops: [20, 600], limits: [[0, 50], [400, v]], pax: 60, grade: g ? (s) => (s > 380 ? g : 0) : undefined, contact: 600 - d, mild })),
    // autumn: wet leaves on the rail (0.15) and patches of them crushed (0.06). The sand box held 90 s of a whole shift then, and the autopilot ran it dry
    // on every slip; with it empty a patch on 50 per mille can never be left (three runs stuck for good on lines 9 and 17)
    { name: 'leaves, level', stops: [20, 700], limit: 50, pax: 60, mu: 0.15, leaves: true },
    // snow: the rail at 0.12, packed snow and ice at the pedestrian crossings 0.08 (src/game.js; #265)
    // Pohořelec, line 22: a car commits at the far end while we pull away. Wait clear until it has crossed.
    { name: 'snow, car crossing towards us', stops: [20, 200], mu: 0.12, rail: 'snow', leaves: true, crossing: { s: 56, near: 40, to: 40 } },
    { name: 'snow, level', stops: [20, 700], limit: 50, pax: 60, mu: 0.12, rail: 'snow', patches: [[300, 308], [690, 698]], patchMu: 0.08, leaves: true },
    { name: 'snow, down 40 per mille', stops: [20, 700], limit: 50, pax: 60, mu: 0.12, rail: 'snow', grade: uphill(-0.04), patches: [[690, 698]], patchMu: 0.08, leaves: true },
    { name: 'snow, up 40 per mille', stops: [20, 500], limit: 30, pax: 100, mu: 0.12, rail: 'snow', grade: uphill(0.04), leaves: true },
    { name: 'leaves, up 50 per mille', stops: [20, 500], limit: 30, pax: 60, mu: 0.15, grade: uphill(0.05), leaves: true },
    // Krymská, autumn seeds 2 and 5: on a descent the shoes locked the wheels on
    // unsanded rail at 3 km/h. The patch can end before the sign while the rear car is still on it.
    ...[[38, 350, 403], [46, 333, 391]].map(([pax, a, b]) => ({ name: `leaves, down 50 per mille, patch to ${b} m`,
      stops: [20, 400], grade: (s) => s < 290 ? 0 : s < 330 ? -0.067 : -0.05, limit: 50, pax, mu: 0.15, patches: [[a, b]], leaves: true })),
    { name: 'leaves, a patch before the stop', stops: [20, 600], limit: 50, pax: 60, mu: 0.15, patches: [[520, 590]], leaves: true },
    { name: 'leaves, a patch at a red signal', stops: [20, 900], limit: 50, pax: 60, mu: 0.15, patches: [[440, 500]], signals: [{ s: 500, states: [[0, 'stop'], [100, 'go']] }], leaves: true },
    { name: 'leaves, standing on a patch up 50 per mille', stops: [20, 60, 500], limit: 30, pax: 60, mu: 0.15, grade: uphill(0.05), patches: [[40, 90]], leaves: true },
    // (with the box empty, this last one could not be left at all: slipping wheels give 0.41 m/s², and 50 per mille takes 0.49: physics, not driving)
    { name: 'leaves, a patch at a red signal, no sand', stops: [20, 900], limit: 50, pax: 60, mu: 0.15, patches: [[440, 500]], signals: [{ s: 500, states: [[0, 'stop'], [100, 'go']] }], sand: 0, leaves: true },
    // (slipping, the wheels pull with 0.7 of 0.15, enough for 50 ‰; a step less after the slip, step 1, is not)
    { name: 'leaves, pulling away up 50 per mille, no sand', stops: [20, 500], limit: 30, pax: 60, mu: 0.15, grade: uphill(0.05), sand: 0, leaves: true },
  ].filter((x) => !only || x.name.includes(only));
  return S.map((o) => ({ ...drive(o), leaves: !!o.leaves }));
}"""


# src/edgeLimits.js lowerAhead on made-up limits: every metre ahead with a limit under the one here is held by an entry no farther and
# no faster (or the same limit's first metre), and bindsFirst picks what the metre by metre search picked until #733
AHEAD = """async () => {
  const { lowerAhead, bindsFirst } = await import('/src/edgeLimits.js');
  const fails = [];
  let x = 7;
  const r = () => ((x = (x * 48271) % 2147483647) / 2147483647);
  for (let n = 0; n < 400; n++) {
    const at = [], V = [10, 15, 20, 30, 45, 48, 50, 65];
    while (at.length < 420) { const v = V[Math.floor(r() * V.length)], k = 1 + Math.floor(r() * 90); for (let i = 0; i < k; i++) at.push(v); }
    const s = r() * 40, cur = at[Math.floor(s)], lim = (m) => at[Math.floor(m)], points = r() < 0.3 ? [{ s: s + r() * 200, v: 20 }] : [];
    const list = lowerAhead(lim, cur, s, points);
    let best = null, need = Infinity;
    const take = (v, d) => { const q = Math.sqrt((v / 3.6) ** 2 + 1.4 * d); if (q < need) { need = q; best = { v, d }; } };
    for (let d = 1; d < 300; d++) {
      const v = lim(s + d);
      if (v >= cur) continue;
      take(v, d);
      if (!list.some((l) => l.v === v && l.d <= d)) fails.push(`${n}: ${v} km/h ${d} m ahead not listed`);
    }
    for (const p of points) if (p.v < cur) take(p.v, p.s - s);
    const got = bindsFirst(list);
    if ((got && `${got.v} ${got.d}`) !== (best && `${best.v} ${best.d}`)) fails.push(`${n}: binds first ${JSON.stringify(got)}, not ${JSON.stringify(best)}`);
  }
  return fails.slice(0, 5);
}"""


# the time a drive may take, s (this branch's run + about 2 %): smooth driving must not cost the timetable. Main on the same free runs
# took as long; 4 % slower took line 22's late penalty from 17 to 509 (tools/bench/stops.js counts it on the real lines)
# (coasting 8 s into a stop, as the real rides did, costs 2 s a stop where they are 60–120 m apart; the lines' stops are 300–600 m apart)
TIMES = {"level, full": 98, "level, crush load": 100, "up 40 per mille": 91, "down 40 per mille": 102, "stops 120 m apart": 112, "stops 60 m apart": 70, "slow street": 138, "limit, then the stop": 123}


def checks(r):
    fails = []
    name = r["name"]

    def want(ok, msg):
        if not ok:
            fails.append(f"{name}: {msg}")

    # (a tram ahead, or a signal that went back to GO, is what may bring the drive pedal back)
    # (nor may a car that had it slow well under the curve: uphill it would not reach the point rolling)
    free = [f for f in r["flips"] if (f["gap"] is None or f["gap"] > 60) and not f["car"]]
    if "turns green" not in name and "red at a signal" not in name and "green turns red" not in name and "stops 60" not in name and "at speed" not in name:
        want(not free, f"drive pedal after the brake with nothing ahead: {free[:3]}")
    want(r["shoes"] == 0 or "green turns red" in name, f"shoes fully in at speed {r['shoes']} steps")
    want(r.get("minGap", 9) >= 0.5, f"{r.get('minGap', 9):.1f} m left to the tram ahead")
    want(r["overrun"] == 0, f"over a signal at stop {r['overrun']} times")
    # (the game's penalty starts 3 km/h over, src/game.js; the plan may lean on the limit, not past that. Into a lower limit it counts from the point itself, and the whole tram's length does not apply here: 1 km/h more)
    want(r["overLimit"] <= (2.5 if "limit" not in name else 3.5), f"{r['overLimit']} km/h over the limit")
    for st in r["stands"]:
        want(abs(st["err"]) <= 2.5, f"stood {st['err']} m from the point at {st['stop']}")
    if r["leaves"]:
        # (on leaves the wheels may go, as they do; it still has to get there, and stop there)
        want(r["finished"], f"did not get through: at {r['lastS']} m after {r['secs']} s, slip {r['slipSecs']} s, sand left {r['sandLeft']}")
        # (a start on a leaf patch up a grade: at a stand the sander covers the first axle only, the set's grip averages ≈0.07 against
        # the 0.05 the grade takes, and each start spins until the tram creeps over its own sand, #265: 17.6 s)
        want(r["slipSecs"] <= (20 if "standing on a patch" in name else 12), f"wheels slipping {r['slipSecs']} s")
        want(r["emergencies"] <= (1 if "no sand" in name else 0), f"{r['emergencies']} uses of the emergency brake")
    elif "stands at the stop" not in name:
        # (a car that comes into the way close by is a hard stop, as it should be)
        # (the comfort penalty starts at 1.5 m/s², src/game.js; up 80 ‰ the climb alone slows the tram at 0.78, and the shoes coming in
        # at 4 km/h for a stop 20 m from the start blip it to 1.56 for a quarter of a second; closing up behind a tram up 68 ‰ the shoes and
        # the climb make 1.96, as before #1623)
        want(r["maxDecel"] <= (2.6 if "green turns red" in name or "down 67" in name or "full car" in name else 2.0 if "a tram ahead" in name or name.startswith("switch iron") else 1.8 if "just past" in name else 1.6 if "up 80" in name else 1.5), f"decelerated at {r['maxDecel']} m/s²")
    if name == "snow, car crossing towards us":
        want(r["clearance"] > 3, f"entered the crossing before the car had cleared it: {r['clearance']:.2f} m left")
    if "contact" in r and r["contact"]["under"] == "straight":
        want(not r["contact"]["drawn"], f"current under a contact to coast under: {r['contact']}")
        want(r["finished"], f"did not get on past the contact: at {r['lastS']} m after {r['secs']} s")
    elif "contact" in r:
        want(r["contact"]["drawn"], f"no current under the contact: {r['contact']}")
    if name.startswith("switch iron"):
        want(len(r["irons"]) == 1 and r["irons"][0]["d"] < (16 if "a stop" in name else 5) and (r["irons"][0]["T"] > 60 or "ahead" not in name and "red" not in name), f"the switch iron from {r['irons']}")
        want(r["finished"], f"did not go on after the switch iron: at {r['lastS']} m")
    if name in TIMES:
        want(r["secs"] <= TIMES[name], f"took {r['secs']} s, more than {TIMES[name]}")
    km = r["lastS"] / 1000
    # (following a slower tram is a pulse every few seconds, as a driver's)
    # (closing up behind one up 68 ‰ in pulses, 91-101 changes before #1623 and 93-95 since; up to a switch for the iron 40-62)
    # (and a spin's own: off and back on a step lower, two changes for each 0.5 s of it, #265)
    want(r["changes"] <= (30 if "down 67" in name else 55 if name.startswith("switch iron") else 45 if "a tram ahead" in name else 25) * max(1, len(r["stands"])) + 60 * km + (r["secs"] / 3 if r["flips"] or "creeps" in name else 0) + 4 * r["slipSecs"], f"{r['changes']} pedal changes in {km:.2f} km and {len(r['stands'])} stops")
    return fails


def main():
    faulthandler.dump_traceback_later(300, exit=True)
    server = serve.Server(("127.0.0.1", 0), functools.partial(Quiet, directory=ROOT))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    only = sys.argv[sys.argv.index("-k") + 1] if "-k" in sys.argv else None
    try:
        with sync_playwright() as p:
            browser = gpu.launch(p)[0]
            page = browser.new_page()
            errors = []
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.goto(f"http://127.0.0.1:{server.server_port}/README.md")
            ahead = page.evaluate(AHEAD)
            drives = page.evaluate(RUN, only)
            browser.close()
    finally:
        server.shutdown()
        faulthandler.cancel_dump_traceback_later()
    sys.stdout.reconfigure(encoding="utf-8")
    for r in drives:
        err = ", ".join(str(s["err"]) for s in r["stands"])
        print(f"{r['name']:44} {r['secs']:6.1f} s, stops off by {err or '-':16} decel {r['maxDecel']:.2f}, jerk {r['maxJerk']:.1f}, pedal {r['changes']:3}, flips {len(r['flips'])}, shoes {r['shoes']}, U min {r['minU']}" + f", wire {r['lineWh']} Wh, waste {r['wasteWh']}" + (f", contact {r['contact']}" if "contact" in r else "") + (f", slip {r['slipSecs']} s, slide {r['slideSecs']} s, sand left {r['sandLeft']}, emergencies {r['emergencies']}" if r["leaves"] else ""))
    if "--report" in sys.argv:
        with open(sys.argv[sys.argv.index("--report") + 1], "w", encoding="utf-8") as fh:
            json.dump(drives, fh, ensure_ascii=False)
    fails = [f"the limits ahead: {f}" for f in ahead] + [f for r in drives for f in checks(r)]
    if errors:
        fails.append(f"page errors: {errors[:3]}")
    if fails:
        sys.exit("\n".join(fails))
    print("test drives: pass")


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


if __name__ == "__main__":
    main()
