# SPDX-License-Identifier: AGPL-3.0-or-later
"""The free ride on the city's tiles (?line=city without review, src/cityDrive.js, src/freeRide.js; #715, #32):
python -P -E tools/test_free_ride.py
(tools/serve.py's handler on a free port; needs data/ with the city's tiles). The page opens with no line's file on
the tiles round the tram, the tram stands on the city's rails, drives on over a switch by the leg it lies in, and
takes the other leg once the switch is thrown. Round it the line game's cab (#1123): the cab's frame and the mirror
drawn, the desk's numbers the tram's, the game's keys in both control modes, the frogs' and the bell's sound."""
import faulthandler
import json
import os
import sys
import threading

from playwright.sync_api import sync_playwright

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gpu  # noqa: E402  (Chromium on the GPU where it has one, #463)
import serve  # noqa: E402

# (50.0768 N 14.4895 E: the junction by the Černokostelecká depot, 520 m from the nearest of the five lines' routes)
AT = (4673.84, -1830.48)
TOP = 65   # km/h: the T3's top speed (src/tram.js vMax), the highest limit


# (#1123) the pedals of the advanced controls, by the same keys: a tap of W is a step of the drive pedal
PEDALS = """async () => {
  const A = window.ride, eq = A.tram.eq;
  const key = (type, k, code) => window.dispatchEvent(new KeyboardEvent(type, { key: k, code, bubbles: true }));
  A.paused = true;
  const out = { mode: eq.mode, parked: eq.parked };
  if (eq.parked) { key('keydown', 'r', 'KeyR'); key('keyup', 'r', 'KeyR'); }
  out.released = !eq.parked;
  key('keydown', 'w', 'KeyW'); key('keyup', 'w', 'KeyW');
  out.drive = eq.pedal.drive;
  A.step(0.05, 100);
  out.v = A.tram.v; out.notch = A.tram.notch;
  key('keydown', 's', 'KeyS'); key('keyup', 's', 'KeyS');
  out.driveOff = eq.pedal.drive;
  key('keydown', 's', 'KeyS'); key('keyup', 's', 'KeyS');
  out.brake = eq.pedal.brake;
  await new Promise((ok) => requestAnimationFrame(() => requestAnimationFrame(ok)));
  out.pedals = [...document.querySelectorAll('#dash .pedalcv')].filter((c) => c.offsetParent).length;
  return out;
}"""


class Quiet(serve.NoCache):
    def log_message(self, *args):
        pass


DRIVE = """async () => {
  const A = window.ride, R = A.ride, T = A.tram;
  const G = window.groundTiles;
  const wait = async (f) => { for (let i = 0; i < 200 && !f(); i++) await new Promise((ok) => setTimeout(ok, 100)); return f(); };
  const p0 = R.at(R.s);
  await wait(() => G.lookups.has(G.keyAt(p0[0], p0[1])));
  // (what stands on the tiles, where the build has it, tools/tile_objects.py: with the tiles the ground draws)
  const O = window.tileObjects;
  const objects = () => ({ held: [...O.held.keys()].sort(), drawn: [...G.drawn.keys()].filter((k) => O.at.has(k)).sort(), fetched: { ...O.fetched },
    overhead: O.hasTracks && O.hasFeatures, wire: O.group.children.filter((m) => m.isLineSegments).reduce((n, m) => n + m.geometry.attributes.position.count / 2, 0),
    zebraTiles: [...O.held.keys()].filter((k) => O.at.get(k)?.zebras).length,
    meshes: O.group.children.length, parts: [...new Set(O.group.children.map((m) => m.userData.part))].sort() });
  if (O) await wait(() => O.settled);
  const objects0 = O ? objects() : null;
  A.paused = true; // (the test steps the simulation itself; the tiles follow the camera with the frames)
  const frames = async (n = 3) => { for (let i = 0; i < n; i++) await new Promise((ok) => requestAnimationFrame(ok)); await new Promise((ok) => setTimeout(ok, 80)); };
  const key = (type, k, code) => window.dispatchEvent(new KeyboardEvent(type, { key: k, code, bubbles: true }));
  const tap = (k, code) => { key('keydown', k, code); key('keyup', k, code); };
  const Q = (sel) => document.querySelector(sel);
  // the desk as it stands: the speed's figures, the ammeter's pointer back to amperes, the line voltage's lamp, the
  // info screen's limit, the top bar's stop
  const desk = () => {
    const amp = Q('#dash .band [data-m="amp"]'), px = /translateY\\((-?[\\d.]+)px\\)/.exec(amp.style.transform);
    return { spd: +Q('#dash .gm.desk .spd b').textContent, kmh: T.kmh, amps: px ? -px[1] / amp.dataset.r * 600 : null, current: Math.abs(T.current),
      volts: Q('#dash [data-c="napeti"]').classList.contains('lit'), voltage: T.voltage, info: Q('#info').textContent,
      limit: A.game.currentLimit, stop: Q('#nextstop .name').textContent, next: A.lists?.nextStop(R.s)?.name ?? null,
      needle: Q('#dash .band .ndl').getAttribute('transform') };
  };
  A.audio.start();
  A.audio.trace = [];
  const lookup = window.groundTiles.lookup;
  const here = () => { const p = R.at(R.s); return { s: R.s, edge: R.place.edge, x: p[0], y: p[1], z: p[2], ground: lookup.height(p[0], p[1]) }; };
  const out = { opened: A.opened, objects0, start: here(), car: A.model.userData.cars[0].position.y };
  // (the overhead line at the build's wire height, src/tileOverhead.js: a made-up tile of one track along x at z 200
  // whose points carry the wire, 4.2 m over the rails from x 20 on, and two spans at the heights the build gives their
  // anchors, tools/tile_features.py hangs: 206.74, none for the one under a structure)
  {
    const { pieces, buildOverhead, trackAt } = await import('/src/tileOverhead.js');
    const fields = ['x', 'y', 'z', 'tilt', 'lift', 'wire'], vals = [];
    for (let i = 0; i <= 20; i++) vals.push(i * 2, 0, 0, 0, 0, i < 10 ? 5.34 : 4.2);
    const header = { o: [0, 0, 200], pieces: [[7, 21, 0, 0]] };
    const P6 = pieces(header, Float32Array.from(vals), fields);
    const five = [];
    for (let i = 0; i <= 20; i++) five.push(i * 2, 0, 0, 0, 0);
    const P5 = pieces(header, Float32Array.from(five));
    const sup = [{ kind: 'catenary_pole', x: 6, y: 5, gz: 200, edge: 7, span: 6, side: 1, lat: 5, hz: 206.74 }, { kind: 'catenary_pole', x: 6, y: -5, gz: 200, edge: 7, span: 6, side: -1, lat: 5, hz: 206.74 },
      { kind: 'catenary_pole', x: 30, y: 5, gz: 200, edge: 7, span: 30, side: 1, lat: 5, hz: 206.74 }, { kind: 'catenary_pole', x: 30, y: -5, gz: 200, edge: 7, span: 30, side: -1, lat: 5, hz: 206.74 }];
    const roofedSup = sup.map((o) => (o.span === 30 ? { ...o, hz: null } : o)); // (the build: the span at 30 under a structure)
    const o6 = buildOverhead(P6, roofedSup), o5 = buildOverhead(P5, sup);
    const ys = (o) => { const a = o.meshes.find((m) => m.isLineSegments).geometry.attributes.position, v = []; for (let i = 0; i < a.count; i++) v.push([a.getX(i), a.getY(i), a.getZ(i)]); return v; };
    const byE = new Map([[7, P6]]);
    out.overheadWire = { at6: trackAt(byE, 7, 6).wire, at30: trackAt(byE, 7, 30).wire, spans6: o6.spans, under6: o6.under, spans5: o5.spans, under5: o5.under,
      low: Math.min(...ys(o6).filter((v) => Math.abs(v[2]) < 1e-6 && v[0] >= 22).map((v) => v[1])), high: Math.min(...ys(o5).filter((v) => Math.abs(v[2]) < 1e-6).map((v) => v[1])),
      poles6: o6.poles, poles5: o5.poles };
    // (a pole on a slope 10 m over the rails, #1174: the build hangs the span from it 1.5 m over its foot; the wire runs
    // from that height to the other pole's)
    const hill = buildOverhead(P5, [{ ...sup[0], gz: 210, hz: 211.5 }, sup[1]]);
    const end = (y) => Math.max(...ys(hill).filter((v) => v[0] === 6 && Math.abs(v[2] + y) < 1e-6).map((v) => v[1]));
    out.overheadWire.hill = [end(5), end(-5)];
    // (air nodes at 18 m between the poles at 6 and 30, #1174: a span between them, no pole, each held by the wire from
    // the pole before it to the one after it)
    const air = buildOverhead(P5, [...sup, { kind: 'catenary_node', x: 18, y: 3, gz: 200, edge: 7, span: 18, side: 1, lat: 3, hz: 206.74, ties: [[6, 5], [30, 5]] },
      { kind: 'catenary_node', x: 18, y: -3, gz: 200, edge: 7, span: 18, side: -1, lat: 3, hz: 206.74, ties: [[6, -5], [30, -5]] }]);
    const seg = ys(air), tie = (x0, y0, x1, y1) => seg.some((v, i) => i % 2 === 0 && v[0] === x0 && v[2] === -y0 && seg[i + 1][0] === x1 && seg[i + 1][2] === -y1);
    out.overheadWire.air = { spans: air.spans, poles: air.poles, ties: [tie(18, 3, 6, 5), tie(18, 3, 30, 5), tie(18, -3, 6, -5), tie(18, -3, 30, -5)] };
    // (one span over two tracks 5 cm apart in height, recorded for each, #1174: one rope between its anchors, down to 0.30 m
    // over each track's wire (#1234); it was a wire a track)
    const two = [];
    for (const [yy, zz] of [[0, 0], [-3, 0.05]]) for (let i = 0; i <= 20; i++) two.push(i * 2, yy, zz, 0, 0);
    const P2 = pieces({ o: [0, 0, 200], pieces: [[7, 21, 0, 0], [8, 21, 0, 0]] }, Float32Array.from(two));
    const both = buildOverhead(P2, [{ kind: 'catenary_pole', x: 10, y: 5, gz: 200, edge: 7, span: 10, side: 1, lat: 5, hz: 206.79, also: [[8, 10, 1, 8, 206.79]] },
      { kind: 'catenary_pole', x: 10, y: -8, gz: 200, edge: 7, span: 10, side: -1, lat: 8, hz: 206.79, also: [[8, 10, -1, 5, 206.79]] }]);
    const sb = ys(both);
    out.overheadWire.both = { spans: both.spans, rope: sb.flatMap((v, i) => (i % 2 === 0 && Math.abs(v[2] - sb[i + 1][2]) > 1 ? [[v, sb[i + 1]].map((p) => [Math.round(-p[2]), +p[1].toFixed(2)])] : [])) };
    // (a junction's web, #1234, tools/overhead_webs.py: a rope from a pole over the wire at 10 m to a knot, one from the
    // knot to a wall in another tile's stretch, whose wire's height the build gives)
    const web = buildOverhead(P5, [{ kind: 'catenary_pole', x: 10, y: 5, gz: 200, rope: 206.74 }], null, null, null, [
      { id: 'a', p: [10, 5, 206.74, 10, 0, 205.64, 10, -3, 206], hung: [[1, 7, 10, 205.34, 1, 0]], tied: ['pole', 'knot'] },
      { id: 'b', p: [10, -3, 206, 60, -3, 205.64, 90, -3, 206.74], hung: [[1, 9, 5, 205.34, 0, 1]], tied: ['knot', 'wall'] }]);
    const wb = ys(web), has = (a, b) => wb.some((v, i) => i % 2 === 0 && [...a, ...b].every((q, k) => Math.abs(q - [...v, ...wb[i + 1]][k]) < 0.01));
    out.overheadWire.web = { spans: web.spans, poles: web.poles, ropes: web.ropes.length, light: web.light,
      over: has([10, 206.74, -5], [10, 205.64, 0]), on: has([10, 205.64, 0], [10, 206, 3]),
      vee: has([10, 205.64, 0], [11.5, 205.34, 0]), far: has([60, 205.64, 3], [60, 205.34, 1.5]) };
    // (a bracket's pole by its style, #1234: the lighter pole, its arm a tube with a stay, the pole up to the stay; the
    // span's poles of data without styles the heavier)
    const br = buildOverhead(P5, [{ kind: 'catenary_pole', x: 10, y: 5, gz: 200, edge: 7, span: 10, side: 1, lat: 5, hz: 206.74, style: 'arm' }]);
    const brPole = br.meshes.find((m) => m.isInstancedMesh && m.count === 1);
    out.overheadWire.bracket = { arms: br.arms, tubes: br.tubes, light: br.light, poles: br.poles, heavy5: o5.light,
      top: brPole ? 200 + brPole.instanceMatrix.array[5] * 7.4 : null };
  }
  // (driven as a driver drives, #1257: on the drive lever up to the limit under the tram and the lower one ahead, braking
  // for it in time, so never over a curve's or a switch's derailment margin; `top` km/h at most)
  const keep = (top = 99) => {
    const G = A.game, nx = G.nextLimitChange(), lim = Math.min(top, G.currentLimit) / 3.6;
    const ok = nx ? Math.min(lim, Math.sqrt((nx.v / 3.6) ** 2 + 2 * 0.5 * nx.d)) : lim;
    T.eq.setLever(T.v > ok ? -5 : T.v < ok - 0.8 ? 5 : 0);
  };
  const drive = (n) => { for (let i = 0; i < n; i++) { keep(); A.step(0.05); } };
  // over the first switch faced, as it lies
  const past = (n, cap = 6000) => { for (let i = 0; i < cap && !(R.place.i > n.piece && R.s > n.s + 25); i++) { keep(); A.step(0.05); } };
  const n1 = R.nextSwitch(4000);
  out.first = n1 && { dist: n1.dist, legs: n1.legs.length, set: n1.set };
  // (the rails' lean under the tram: the edge's cant and cross level, as the tiles' rails are laid)
  let leanMost = 0, leanAt = 0;
  for (let q = R.s; q < R.route.length; q += 5) { const v = R.rollAt(q); if (Math.abs(v) > Math.abs(leanMost)) { leanMost = v; leanAt = q; } }
  out.lean = { most: leanMost, at: leanAt - R.s, here: R.at(leanAt)[3], limit: Math.atan2(0.1, 1.5) };
  // (what stands along the route: the city's stops and signals in the route's order, a post for each; the limit where
  // it stands, at a faced switch and over the whole route)
  const L = A.lists;
  if (L) {
    await new Promise((ok) => requestAnimationFrame(() => requestAnimationFrame(ok)));
    let lo = Infinity, hi = 0;
    for (const v of L.limit) { lo = Math.min(lo, v); hi = Math.max(hi, v); }
    out.lists = { stops: L.stops.length, names: L.stops.slice(0, 3).map((st) => st.name), signals: L.signals.filter((x) => !x.drop).length, heads: A.junctions ? A.heads.size : null, routeHeads: A.junctions ? L.signals.filter((x) => !x.drop && Math.abs(x.s - A.ride.s) < 450 && A.heads.has(x.key)).length : null, routeNear: L.signals.filter((x) => !x.drop && Math.abs(x.s - A.ride.s) < 450).length, posts: A.posts.children.length, signed: L.stops.filter((st) => !st.pass && window.tileObjects?.signs?.has(st.id)).length,
      tileSigns: !!window.tileObjects?.hasStopFurniture,
      ordered: L.stops.every((st, i) => !i || st.target >= L.stops[i - 1].target), start: L.limitAt(R.s), lo, hi,
      atSwitch: n1 ? L.limitAt(n1.s + 2) : null, facing: L.facts.facing, general: L.facts.general, floor: L.facts.smallRadius,
      next: L.nextStop(R.s)?.name ?? null, made: [L.made, R.made] };
  }
  if (!n1) return out;
  // (its overhead contact, where the build placed one, #1057: under it drawing current the switch goes to its diverging
  // leg, coasting to its straight one; the leg it lies in otherwise)
  const f1 = L ? L.switches.find((w) => Math.abs(w.s - n1.s) < 1) : null;
  out.first.contact = f1?.contact ?? null;
  let leg1 = n1.legs[n1.set];
  drive(400); // (20 s on drive, kept to the limits)
  out.after20 = { v: T.v, s: R.s - out.start.s };
  const w0 = A.worked ? A.worked.length : 0;
  // (#1123) the cab view, on drive: the frame's canvas drawn on, the mirror's picture made, the desk's numbers the tram's
  await frames(4);
  const cv = Q('#cabFrame'), px = cv.getContext('2d').getImageData(0, 0, cv.width, cv.height).data;
  let inked = 0;
  for (let i = 3; i < px.length; i += 4) if (px[i]) inked++;
  out.cab = { chase: A.view.chase, hiddenCar: !A.model.visible, frame: inked / (px.length / 4), shown: getComputedStyle(Q('#cab')).display !== 'none' && getComputedStyle(cv).display !== 'none',
    mirror: { ...A.mirror.stats }, mirrorBox: Q('#mirror').getBoundingClientRect().width, dash: Q('#dash').getBoundingClientRect().height,
    panels: ['dash', 'top', 'minimap', 'mirror'].filter((id) => getComputedStyle(Q('#' + id)).display === 'none') };
  out.desk = desk();
  out.motor = { ...A.audio.params };
  past(n1);
  const w1 = (A.worked || []).slice(w0).find((w) => Math.abs(w.s - n1.s) < 1);
  if (w1 && n1.legs.length === 2 && !!f1.routeDiverging !== w1.current) leg1 = n1.legs[1 - n1.set];
  out.took1 = { edge: R.route.pieces[n1.piece + 1].edge, leg: leg1 >> 1, at: here(), wrong: R.place.log.wrong, worked: w1 ?? null };
  // (the frogs: every axle over the first switch's, heard with the frame after it)
  await frames(2);
  out.frogs = { points: A.audio.trace.filter((x) => x.e === 'points').length, events: [...new Set(A.audio.trace.map((x) => x.e))].sort(), listed: A.audio.frogs.length };
  A.contacts = false; // (the next switch Tab's alone)
  // the next one thrown to its other leg
  const n2 = R.nextSwitch(4000);
  out.second = n2 && { dist: n2.dist, legs: n2.legs.length, set: n2.set };
  if (!n2) return out;
  // (its corner's next way out, src/freeRide.js: at a junction's corner every switch of it; its first switch's leg)
  const way2 = n2.paths[(Math.max(0, n2.at) + 1) % n2.paths.length], want = way2.steps[0][1];
  // (thrown by the ride's key where it is within the key's reach, else asked of the ride)
  const before = R.thrown;
  if (n2.dist < 400) { tap('Tab', 'Tab'); out.byKey = true; }
  out.thrown = R.thrown > before || R.throwNext(null, 4000);
  out.routed = way2.steps.every(([w, leg]) => R.route.pieces.find((p, j) => j >= n2.piece && p.facing === w)?.leg === leg);
  past(n2);
  out.took2 = { edge: R.route.pieces[n2.piece + 1].edge, leg: want >> 1, lies: n2.sw.set === want, at: here(), wrong: R.place.log.wrong, passed: R.place.log.passed };
  // braked to a stand
  T.eq.setLever(-5);
  A.step(0.05, 600);
  out.stopped = { v: T.v, at: here() };
  // (the frames bring the tiles round where it stands)
  const p1 = R.at(R.s);
  out.followed = await wait(() => G.lookups.has(G.keyAt(p1[0], p1[1])) && G.drawn.has(G.keyAt(p1[0], p1[1])));
  out.stopped.at = here();
  if (O) { await wait(() => O.settled); out.objects1 = objects(); }
  await new Promise((ok) => setTimeout(ok, 300));
  out.panel = document.getElementById('rideBox').textContent;
  // (#1123) the game's keys, the tram standing: the lever by W held and let go, a number key, the stop
  const eq = T.eq, K = out.keys = { mode: eq.mode };
  eq.setLever(0);
  key('keydown', 'w', 'KeyW'); K.w = eq.lever; key('keyup', 'w', 'KeyW'); K.wUp = eq.lever;
  tap('3', 'Digit3'); K.three = eq.lever;
  key('keydown', ' ', 'Space'); K.stop = eq.lever; key('keyup', ' ', 'Space'); K.stopUp = eq.lever;
  eq.setLever(-5);
  // the doors: open standing, no drive step with them open, shut again
  tap('d', 'KeyD'); K.opening = A.game.doorState;
  A.step(0.05, 50); K.open = A.game.doorState;
  await frames(2);
  K.doorsLamp = Q('#dash [data-l="D"]').getAttribute('class');
  tap('2', 'Digit2'); K.driveOpen = eq.lever; K.warned = A.game.messages.length;
  tap('d', 'KeyD'); K.closing = A.game.doorState;
  A.step(0.05, 70); K.closed = A.game.doorState;
  // the bell, the indicators, the view, the mirror, the pause
  const heard = A.audio.trace.length;
  tap('b', 'KeyB'); K.bell = A.audio.trace.slice(heard).map((x) => x.e);
  // the touch buttons switched on: shown in the ride, and their bell rings it
  A.touch.set(true, false);
  await frames(2);
  const tb = Q('#touchDesk [data-c="zvonek"]'), heard2 = A.audio.trace.length;
  K.touchShown = !!tb && getComputedStyle(Q('#touch')).display !== 'none';
  if (tb) { tb.dispatchEvent(new PointerEvent('pointerdown', { bubbles: true, pointerId: 7 })); tb.dispatchEvent(new PointerEvent('pointerup', { bubbles: true, pointerId: 7 })); }
  K.touchBell = A.audio.trace.slice(heard2).map((x) => x.e);
  A.touch.set(false, false);
  tap(',', 'Comma'); K.indicate = A.lamps.indicate; tap(',', 'Comma');
  tap('v', 'KeyV'); K.chase = [A.view.chase, document.body.classList.contains('chase')];
  await frames(2);
  K.carShown = A.model.visible;
  tap('v', 'KeyV');
  tap('z', 'KeyZ'); K.mirrorOff = !A.view.mirrorOn; tap('z', 'KeyZ');
  tap('p', 'KeyP'); await frames(2); K.paused = [A.game.paused, Q('#pausePanel').classList.contains('show')];
  tap('p', 'KeyP'); K.resumed = !A.game.paused;
  tap('o', 'KeyO'); K.pilot = [A.game.autopilot, A.game.messages.length]; // (no autopilot on the ride: its key does nothing)
  // the switch iron: no switch within its reach, or the driver's walk begun
  tap('x', 'KeyX'); K.iron = { action: !!A.game.action, waits: !!A.game.ironWait, msgs: A.game.messages.map((m) => m.text) };
  await frames(2);
  K.doorsShut = Q('#dash [data-l="D"]').getAttribute('class');
  out.deskStanding = desk();
  // the switch iron at a switch: driven up to it, standing within its reach; the front door opens for the driver, the
  // tram is held for the walk, the switch lies in its other leg and the door shuts
  const n3 = R.nextSwitch(4000);
  if (n3) {
    for (let i = 0; i < 12000; i++) {
      const d = R.nextSwitch(4000)?.dist ?? 0, v = T.v;
      if (v < 0.01 && d < 38) break;
      if (d > 22 + v * v / 1.6) keep(32); else eq.setLever(-5);
      A.step(0.05);
    }
    eq.setLever(-5);
    A.step(0.05, 20);
    const at = R.nextSwitch(4000), was = at.sw.set, thrown = R.thrown;
    const I = out.iron = { dist: at.dist, v: T.v, same: at.sw === n3.sw };
    tap('x', 'KeyX');
    I.door = [A.game.doorState, A.game.frontOnly];
    A.step(0.05, 50);
    I.out = { action: !!A.game.action, held: T.forcedStop, total: A.game.action?.total };
    // (the driver drawn out with the iron, #1313: beside the tram, between its front door and the points)
    A.step(0.05, Math.ceil((A.game.action?.walk ?? 0) / 0.05) + 10);
    const dr = window.world.getObjectByName('driver'), dp = dr && R.at(A.game.action.at);
    I.driver = dr ? Math.round(Math.hypot(dr.position.x - dp[0], -dr.position.z - dp[1]) * 10) / 10 : null;
    A.step(0.05, Math.ceil((A.game.action?.t ?? 0) / 0.05) + 2); // (what is left of the walk)
    I.done = { action: !!A.game.action, thrown: R.thrown - thrown, set: at.sw.set !== was, door: A.game.doorState };
    I.driverGone = !window.world.getObjectByName('driver');
    A.step(0.05, 70);
    I.shut = A.game.doorState;
    I.heard = A.audio.trace.some((x) => x.e === 'switch.iron');
  }
  return out;
}"""


# The overlay switched on while one tile's ground alone is held, then the others' back (in one turn of the page, no frame
# between): the markers on the ground with everything held, with that one tile, and after the overlay's next update.
SEAM = """() => {
  const o = window.ride.overlay, t = window.groundTiles, held = new Map(t.lookups);
  const sum = () => { const c = o.counts; return c.lane + c.connector + c.join + c.strip + c.carStop + c.carHead; };
  const whole = sum(), one = [...t.drawn.keys()].find((k) => held.has(k));
  let cut;
  try {
    o.toggle();
    for (const k of held.keys()) if (k !== one) t.lookups.delete(k);
    o.toggle();
    cut = sum();
  } finally { for (const [k, l] of held) t.lookups.set(k, l); }
  o.update();
  return { whole, cut, back: sum() };
}"""


def main():
    faulthandler.dump_traceback_later(300, exit=True)
    if not os.path.exists(os.path.join(serve.ROOT, "data", "tiles.json")):
        print("no data/tiles.json: python -I tools/snapshot.py data-fetch (skipped)")
        return 0
    server = serve.Server(('127.0.0.1', 0), lambda *a, **k: Quiet(*a, directory=serve.ROOT, **k))
    server.identity, server.rate, server.lan = None, 0, False
    threading.Thread(target=server.serve_forever, daemon=True).start()
    fails = []
    try:
        with sync_playwright() as p:
            browser = gpu.launch(p)[0]
            page = browser.new_context(viewport={"width": 1100, "height": 800}).new_page()
            errors, asked = [], []
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.on("request", lambda q: asked.append(q.url))
            page.goto(f"http://127.0.0.1:{server.server_port}/?line=city&radio=0&at={AT[0]},{AT[1]}&trams=0", timeout=120000)  # (the ride alone: tools/test_city_trams.py has the trams)
            page.wait_for_function("() => window.ride", timeout=120000)
            r = page.evaluate(DRIVE)
            page.goto(f"http://127.0.0.1:{server.server_port}/?line=city&radio=0&at={AT[0]},{AT[1]}&controls=advanced", timeout=120000)
            page.wait_for_function("() => window.ride", timeout=120000)
            r["pedals"] = page.evaluate(PEDALS)
            # the dev overlay (#1166): on from the start with `debug`, then F8 off and on again
            page.goto(f"http://127.0.0.1:{server.server_port}/?line=city&radio=0&at={AT[0]},{AT[1]}&trams=0&debug", timeout=120000)
            page.wait_for_function("() => window.ride", timeout=120000)
            page.evaluate("async () => { await window.ride.overlay.ready; }")
            # (nothing on its way and every tile's markers whole: a fixed 500 ms here read 14345 lanes under load, 14339 without, #735)
            page.wait_for_function("""() => { const t = window.groundTiles;
              return !t.busy.size && !t.ready.length && window.tileObjects?.settled !== false && window.ride.overlay.settled; }""", timeout=60000)
            r["overlay"] = page.evaluate("() => window.ride.overlay.counts")
            page.keyboard.press("F8")
            r["overlayOff"] = page.evaluate("() => window.ride.overlay.on")
            page.keyboard.press("F8")
            r["overlayAgain"] = page.evaluate("() => window.ride.overlay.counts")
            r["overlaySeam"] = page.evaluate(SEAM)
            browser.close()
        line_files = [u for u in asked if "/data/line" in u and "lines.json" not in u]

        def check(ok, what):
            if not ok:
                fails.append(what)

        def on_rail(h, what):
            check(150 < h["z"] < 400, f"{what}: the rail at {h['z']} m")
            check(h["ground"] is None or abs(h["z"] - h["ground"]) < 0.6, f"{what}: the rail at {h['z']:.2f} m, the ground {h['ground']}")
        check(not line_files, f"a line's file read: {line_files[:3]}")
        o = r["overlay"]
        check(all(o.get(k, 0) > 0 for k in ("track", "height", "signal", "conflict", "stop", "carHead", "carStop", "placeholder")),
              f"the dev overlay (?debug) lacks a layer round the start: {o}")
        # (the division's strips, #556: where the build's file is there)
        if os.path.exists(os.path.join(serve.ROOT, "data", "city.carriageway.json")):
            check(o.get("strip", 0) > 0, f"the dev overlay draws no strip of the carriageway's division: {o}")
        # (the city's lanes and their connectors, #1188: where the build's file is there)
        if os.path.exists(os.path.join(serve.ROOT, "data", "city.lanes.json")):
            check(o.get("lane", 0) > 0 and o.get("connector", 0) > 0, f"the dev overlay draws no lane or no connector of the city's: {o}")
        # (what carries the signal heads, #1035: where the build's file says it)
        with open(os.path.join(serve.ROOT, "data", "city.heads.json"), encoding="utf-8") as f:
            carried = any("carrier" in h for h in json.load(f)["heads"])
        check(o.get("carrier", 0) > 0 if carried else not o.get("carrier"), f"the dev overlay draws no head's carrier: {o}")
        # (the supplied heights the build left out, #1510: where the build's file lists them)
        with open(os.path.join(serve.ROOT, "data", "city.heights.json"), encoding="utf-8") as f:
            left_out = len(json.load(f).get("rejected", []))
        check(o.get("rejected", 0) == left_out, f"the dev overlay marks {o.get('rejected', 0)} of the {left_out} heights left out")
        check(not r["overlayOff"] and r["overlayAgain"] == o, f"F8 off and on: {r['overlayOff']}, then {r['overlayAgain']} (first {o})")
        # (ground come after a tile's markers were made: they are made again, so the counts keep no trace of the order)
        seam = r["overlaySeam"]
        check(seam["cut"] < seam["whole"], f"the overlay's markers do not stand on the ground's lookups, the check below proves nothing: {seam}")
        check(seam["back"] == seam["whole"], f"the overlay's markers once the neighbours' ground is held: {seam}")
        check(1 <= r["opened"]["tiles"] <= 4, f"the page opened on {r['opened']['tiles']} tiles (the tram's, four at most)")
        check(abs(r["start"]["x"] - AT[0]) < 80 and abs(r["start"]["y"] - AT[1]) < 80, f"the tram starts at {r['start']}")
        on_rail(r["start"], "the start")
        check(abs(r["car"] - r["start"]["z"]) < 2.5, f"the car's body at {r['car']:.2f} m over a rail at {r['start']['z']:.2f} m")
        check(r.get("first"), "no switch faced within 4 km of the start")
        if r.get("took1"):
            check(3 < r["after20"]["v"] < 20 and r["after20"]["s"] > 40, f"20 s on drive: {r['after20']}")
            check(r["took1"]["edge"] == r["took1"]["leg"] and r["took1"]["wrong"] == 0, f"the first switch as it lay, or as its contact set it: {r['took1']}")
            check(r["first"].get("contact") is None or r["took1"]["worked"], f"the first switch's contact at {r['first'].get('contact')} not passed: {r['took1']}")
            on_rail(r["took1"]["at"], "past the first switch")
        check(r.get("second"), "no second switch faced within 4 km")
        if r.get("took2"):
            check(r["thrown"] and r["routed"], f"the switch thrown: {r['thrown']}, the route by its new leg: {r['routed']}")
            t = r["took2"]
            check(t["edge"] == t["leg"] and t["lies"] and t["wrong"] == 0 and t["passed"] >= 2, f"the thrown switch's leg taken: {t}")
            on_rail(t["at"], "past the thrown switch")
            check(r["followed"] and r["stopped"]["at"]["ground"] is not None, f"the tiles did not follow the tram to {r['stopped']['at']}")
            on_rail(r["stopped"]["at"], "where it stands")
            check(r["start"]["ground"] is not None, "no ground under the start")
            check(abs(r["stopped"]["v"]) < 0.05, f"braked for 30 s: {r['stopped']['v']} m/s")
            check("edge" in r["panel"], f"the ride's line: {r['panel']!r}")
        if r.get("objects0"):
            check(r["objects0"]["fetched"]["tiles"] <= 12, f"the objects of {r['objects0']['fetched']['tiles']} tiles fetched before the ride began (the window round the tram alone)")
        for name in ("objects0", "objects1"):
            o = r.get(name)
            if o:
                check(o["held"] == o["drawn"], f"{name}: the tiles with objects held {o['held']}, drawn {o['drawn']}")
                check(not o["held"] or (o["meshes"] > 0 and set(o["parts"]) <= {"buildings", "trees", "rail", "furniture", "catenary", "zebras", "tunnels", "decks", "platforms"}), f"{name}: {o['meshes']} meshes of {o['parts']}")
        o0 = r.get("objects0")
        if o0 and o0["overhead"]:
            # (the overhead line over the tiles' tracks: the contact wire, the spans of the supports the build stood, their poles)
            check(o0["wire"] > 100 and o0["fetched"]["spans"] > 10 and o0["fetched"]["poles"] > 10 and "catenary" in o0["parts"],
                  f"the overhead line at the start: {o0['wire']} pieces of wire, {o0['fetched']['spans']} spans, {o0['fetched']['poles']} poles")
        w = r["overheadWire"]
        # (the wire at the height the track's points carry: 4.2 m over the rails where the build lowered it, 5.34 m on
        # data without it; the span where it is low left out with its poles, the other drawn)
        check(abs(w["at6"] - 5.34) < 1e-5 and abs(w["at30"] - 4.2) < 1e-5 and abs(w["low"] - 204.2) < 1e-4 and abs(w["high"] - 205.34) < 1e-4,
              f"the tiles' wire by its points' height: {w}")
        check((w["spans6"], w["under6"], w["poles6"]) == (1, 1, 2) and (w["spans5"], w["under5"], w["poles5"]) == (2, 0, 4),
              f"a span the build gives no height (under a structure) left out with its poles: {w}")
        check(all(abs(a - b) < 1e-4 for a, b in zip(w["hill"], (211.5, 206.74))), f"a span from a pole on a slope hangs at the build's height there: {w['hill']}")
        check(w["air"] == {"spans": 3, "poles": 4, "ties": [True] * 4}, f"a span between air nodes, no pole, each node held by its wire (#1174): {w['air']}")
        check(w["both"] == {"spans": 2, "rope": [[[5, 206.79], [0, 205.64]], [[0, 205.64], [-3, 205.69]], [[-3, 205.69], [-8, 206.79]]]},
              f"one rope for a span over two tracks, down to each wire's V (#1174, #1234): {w['both']}")
        check(w["web"] == {"spans": 2, "poles": 1, "ropes": 2, "light": 0, "over": True, "on": True, "vee": True, "far": True},
              f"a junction's web: its ropes through their points, a V to each wire, the pole at their height (#1234): {w['web']}")
        b = w["bracket"]
        check((b["arms"], b["tubes"], b["light"], b["poles"], b["heavy5"]) == (1, 2, 1, 1, 0) and abs(b["top"] - (205.34 + 0.55 + 1.1 + 0.2)) < 1e-3,
              f"a bracket's pole by its style: the lighter pole, an arm and its stay, up to the stay's top (#1234): {b}")
        if r.get("objects0") and r["objects0"].get("zebraTiles"):
            # (the crossings' paint, where the tiles have it: a mesh for each held tile with bars, tools/tile_zebras.py)
            check(r["objects0"]["fetched"].get("zebras", 0) > 0 and "zebras" in r["objects0"]["parts"],
                  f"the zebras of {r['objects0']['zebraTiles']} held tiles: {r['objects0']['fetched']}, parts {r['objects0']['parts']}")
        if r.get("objects1"):
            check(r["objects1"]["fetched"]["tiles"] > r["objects0"]["fetched"]["tiles"], f"no tile's objects fetched on the way: {r['objects1']['fetched']}")
        else:
            print("(no buildings in data/tiles.json: the tiles' objects not checked)")
        le = r.get("lean")
        if le:
            check(0.002 < abs(le["most"]) <= le["limit"] + 1e-9 and le["here"] == le["most"], f"the rails' lean along the route: {le}")
        li = r.get("lists")
        if li:
            check(li["stops"] >= 1 and li["ordered"] and li["next"], f"the stops along the route: {li['stops']}, in order {li['ordered']}, the next {li['next']}")
            # (with the junctions read the heads are theirs, every track's within sight, #1195; the stops' signs are the
            # tiles', of every track: the route's stops in the held tiles have theirs, #1058)
            if li["heads"] is None:
                check(li["posts"] == li["signals"], f"{li['posts']} posts for {li['signals']} signals")
            else:
                check(li["posts"] == 0, f"{li['posts']} posts with the junctions' heads read")
            if li["tileSigns"]:
                check(li["signed"] >= 1, f"no sign of the route's {li['stops']} stops in the held tiles")
                check(li["routeHeads"] == li["routeNear"] and li["heads"] >= li["routeHeads"], f"{li['routeHeads']} of the route's {li['routeNear']} heads near stand, {li['heads']} heads in all")
            # (the build's limits, #1056: a posted speed may lie over the general one, up to the car's 65 km/h)
            check(li["floor"] <= li["lo"] and li["hi"] <= TOP and li["floor"] <= li["start"] <= TOP, f"the limits {li['lo']}-{li['hi']} km/h, {li['start']} at the start (the rules: {li['floor']}-{TOP})")
            check(li["atSwitch"] is None or li["atSwitch"] <= li["facing"], f"{li['atSwitch']} km/h at a faced switch, the rule {li['facing']}")
            check(li["made"][0] == li["made"][1], f"the lists of route {li['made'][0]}, the ride's {li['made'][1]}")
            for d in (r.get("desk"), r.get("deskStanding")):
                if d:
                    check(d["stop"] == d["next"], f"the top bar's stop {d['stop']!r}, the route's next {d['next']!r}")
                    check(f"max {d['limit']:g} km/h" in d["info"], f"the info screen without the limit {d['limit']}: {d['info']!r}")
        else:
            fails.append("the ride has no lists: data/city.placement.json or data/truth.json not read")
        # (#1123) the game's cab round the ride
        c = r.get("cab")
        if c:
            check(not c["chase"] and c["hiddenCar"] and c["shown"] and 0.01 < c["frame"] < 0.6, f"the cab view's frame: {c}")
            check(c["mirror"]["updates"] >= 1 and c["mirror"]["presents"] >= 1 and c["mirrorBox"] > 50, f"the mirror: {c['mirror']}, {c['mirrorBox']} px wide")
            check(not c["panels"] and c["dash"] > 60, f"panels not shown: {c['panels']}; the desk {c['dash']} px high")
        else:
            fails.append("the cab was not read (no switch faced: the ride did not drive)")
        for name in ("desk", "deskStanding"):
            d = r.get(name)
            if d:
                check(abs(d["spd"] - d["kmh"]) <= 0.51, f"{name}: the speed shown {d['spd']}, the tram's {d['kmh']:.2f} km/h")
                check(d["amps"] is not None and abs(d["amps"] - min(618, d["current"])) < 4, f"{name}: the ammeter at {d['amps']} A, the tram's {d['current']:.1f} A")
                check(d["volts"] == (d["voltage"] > 200), f"{name}: the line voltage's lamp {d['volts']} at {d['voltage']:.0f} V")
        if r.get("desk"):
            check(r["desk"]["kmh"] > 10 and r["desk"]["needle"] != r["deskStanding"]["needle"], f"the dial's needle on drive {r['desk']['needle']}, standing {r['deskStanding']['needle']}")
            check(abs(r["motor"].get("speed", 0) - r["desk"]["kmh"] / 3.6) < 0.5, f"the motors' sound at {r['motor']} for {r['desk']['kmh']:.1f} km/h")
        f = r.get("frogs")
        if f:
            check(f["listed"] >= 1 and f["points"] >= 4, f"the frogs' sound over the first switch: {f}")
        k = r.get("keys")
        if k:
            check(k["mode"] == "arcade" and k["w"] == 1 and k["wUp"] == 0 and k["three"] == 3 and k["stop"] == -6 and k["stopUp"] == 0, f"the lever by the keys: {k}")
            check(k["opening"] == "opening" and k["open"] == "open" and k["closing"] == "closing" and k["closed"] == "closed", f"the doors by D: {k}")
            check(k["doorsLamp"] == "off" and k["doorsShut"].startswith("on") and k["driveOpen"] <= 0 and k["warned"] >= 1, f"the doors open: their lamp {k['doorsLamp']!r} (shut {k['doorsShut']!r}), the lever {k['driveOpen']}")
            check("bell" in k["bell"], f"the bell: {k['bell']}")
            check(k["touchShown"] and "bell" in k["touchBell"], f"the touch buttons: shown {k['touchShown']}, the bell's {k['touchBell']}")
            check(k["indicate"] == "left" and k["chase"] == [True, True] and k["carShown"] and k["mirrorOff"], f"the indicators, the view, the mirror: {k}")
            check(k["paused"] == [True, True] and k["resumed"], f"the pause: {k['paused']}, resumed {k['resumed']}")
            check(k["pilot"][0] is False, f"the autopilot's key: {k['pilot']}")
            check(k["iron"]["action"] or k["iron"]["waits"] or k["iron"]["msgs"], f"the switch iron did nothing: {k['iron']}")
        elif r.get("took2"):
            fails.append("the keys were not tried")
        i = r.get("iron")
        if i:
            check(0 < i["dist"] < 40 and abs(i["v"]) < 0.05, f"the tram not standing by the next switch: {i}")
            check(i["door"] == ["opening", True] and i["out"]["action"] and i["out"]["held"] and i["out"]["total"] >= 9, f"the switch iron's walk: {i}")
            check(i["driver"] is not None and i["driver"] < 1.5 and i["driverGone"], f"the driver out with the iron: {i}")
            check(i["done"] == {"action": False, "thrown": 1, "set": True, "door": "closing"} and i["shut"] == "closed" and i["heard"], f"the switch iron's throw: {i}")
        else:
            print("(no third switch within 4 km: the switch iron not tried at one)")
        p = r["pedals"]
        check(p["mode"] == "advanced" and p["released"] and p["drive"] > 0 and p["v"] > 0.5 and p["notch"] >= 1, f"the advanced controls' drive pedal: {p}")
        check(p["driveOff"] == 0 and p["brake"] > 0 and p["pedals"] >= 1, f"the advanced controls' brake pedal and the pedal bar: {p}")
        check(not errors, f"page errors: {errors[:3]}")
        print(json.dumps(r))
    finally:
        server.shutdown()
    for f in fails:
        print("FAIL", f)
    print("free ride on the city's tiles:", "OK" if not fails else f"{len(fails)} failed")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
