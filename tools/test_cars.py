# SPDX-License-Identifier: AGPL-3.0-or-later
"""The street vehicles as drawn (#250, #723): python -P -E tools/test_cars.py [--line 17] [--synthetic] [--bake]
--bake regenerates the pack offline. For page tests use the heavy queue (own server on a free port). Part 1, without world data: the ten types' models (src/cars.js, assets/cars/) load;
on synthetic box cars (src/models.js makeCar, sized by fitCar) the main and mirror cameras select the level by
projected width, with hysteresis and 64 plate cells. One draw per nonempty batch. A
queue of 40 ahead all near, 6 behind the camera far; turned around the other way, and back with the same plate cells,
no plate drawn again; with the right mirror's camera looking back, the 6 behind near too; the box cars are on the hidden
layer; each car's paint is its box car's colour, near and far; its lamps by its state (the indicator it shows, the brake
lamps while it slows or stands, none on a parked car); its front wheels steered to the curve it drives (atan of the
wheelbase by the curvature, to its left in a left turn), the rear ones not, the wheels on the ground and rolled by the
distance; its fade one value on all its parts; a plate cell of its own while near. Part 2, in the game (needs
data/lineN.json; skipped without): after a short autopilot drive the traffic's cars are drawn as models and their boxes
hidden, and ?boxcars leaves the box cars."""
import argparse
import hashlib
import faulthandler
import functools
import http.server
import json
import math
import os
import re
import sys
import threading
from pathlib import Path

from playwright.sync_api import sync_playwright

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # (python -P leaves tools/ out)
import gpu  # noqa: E402  (Chromium on the GPU where it has one, #463)
import serve  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

SYNTHETIC = """async () => {
  const THREE = await import('three');
  const { Cars, CAR_FILES, loadCars, NEAR_MAX } = await import('/src/cars.js');
  const { CAR_TYPES, pickCarType, carTypeOf } = await import('/src/carTypes.js');
  const { makeCar, fitCar } = await import('/src/models.js');
  const scene = new THREE.Scene();
  const cars = new Cars(scene, await loadCars(await Promise.all(CAR_FILES.map((f) => fetch('/' + f)))));
  const view = { cars: new Map() }, game = { clock: 0, obstacles: [], signals: [] };
  const gview = { game, obstacles: new Map(), crossCars: new Map() }; // (as src/gameView.js: the game's cars' box cars)
  const group = new THREE.Group(); scene.add(group);
  const made = [];
  const box = (i, type, x, z, yaw = 0) => { const m = makeCar(i); fitCar(m, type); m.rotation.order = 'YXZ'; m.position.set(x, 0, z); m.rotation.y = yaw; group.add(m); return m; };
  const add = (i, type, x, z, yaw) => { const m = box(i, type, x, z, yaw); view.cars.set({ id: i + 1 }, m); made.push(m); return m; };
  const cam = new THREE.PerspectiveCamera(50, 16 / 9, 0.1, 1000);
  const look = (x, z) => { cam.position.set(x, 1.6, z); cam.updateMatrixWorld(); };
  const sync = (n = 1, fn) => { for (let i = 0; i < n; i++) { game.clock += 1 / 30; fn?.(i); cars.sync(cam, view, gview); } };
  const out = { nearMax: NEAR_MAX, carFiles: CAR_FILES, callsByLevel: {} };
  // The mix, both the weighted distribution and actual deterministic car IDs. The register
  // is passenger cars only (TSK 2025 §2.4 p.18), so leave out vans including the mixed MPV class.
  const passenger = new Set(['small', 'compact', 'sedan', 'estate', 'suv']);
  const median = (a) => a.sort((a, b) => a - b)[Math.floor(a.length / 2)];
  const sample = (draw) => {
    const all = Array.from({ length: 20000 }, (_, i) => draw(i));
    const cars = all.filter(t => passenger.has(t.id));
    return ['length', 'width', 'height'].map(k => median(cars.map(t => t[k])));
  };
  out.medians = [sample(i => pickCarType((i + 0.5) / 20000)), sample(carTypeOf)];
  // One of each type in two rows of five, facing +Z. Twenty more from z = -100 on.
  CAR_TYPES.forEach((t, i) => add(i, t, (i % 5 - 2) * 3.4, -10 * Math.floor(i / 5)));
  for (let k = 0; k < 20; k++) add(10 + k, CAR_TYPES[k % CAR_TYPES.length], (k % 10 - 5) * 4, -100 - Math.floor(k / 10) * 9);
  look(0, 10); sync();
  out.at0 = { ...cars.stats, hidden: made[0].layers.mask, hiddenPart: made[0].children[3].layers.mask };
  const r = new THREE.WebGLRenderer(); r.setSize(320, 180);
  r.info.reset(); r.render(scene, cam); out.calls = r.info.render.calls;
  const occupied = () => cars.group.children.filter(m => m.visible && m.count).length;
  out.occupied = occupied();
  out.contacts = cars.contact.count;
  out.highStops = [...cars.types.values()].filter(k => k.lamps.geometry.attributes.lamp.array.includes(4)).map(k => k.t.id);
  out.typeTris = Object.fromEntries([...cars.types].map(([t, k]) => [t.id, [k.body, k.street, k.lamps, k.plates, k.far].map((m) => m.geometry.index.count / 3)]));
  out.wheelTris = cars.rims.get('six').close.geometry.index.count / 3;
  // the paint: each type's one near car and its far ones in their box cars' colours
  const hex = (m, i) => { const c = new THREE.Color(); m.getColorAt(i, c); return c.getHexString(); };
  out.paint = [...cars.types].map(([t, k], i) => [hex(k.body.count ? k.body : k.street, 0) === made[i].children[0].material.color.getHexString(),
    hex(k.far, 0) === made[CAR_TYPES.length + i].children[0].material.color.getHexString()]);
  out.farPaintVertices = [...cars.types.values()].map((k) => k.far.geometry.attributes.paint.array.reduce((s, v) => s + v, 0));
  out.cells = [cars.cell.size, new Set(cars.cell.values()).size];
  // At 940 px and 50 degrees, leave street at 72 m and return at 64.4 m (the hatchback at x -6.8, z 0)
  const near = () => cars.near.has('t1');
  look(0, 10); sync(); const a = near();
  look(0, 69); sync(); const b = near();
  look(0, 74); sync(); const c = near();
  look(0, 67); sync(); const d = near();
  look(0, 64); sync(); const e = near();
  out.hysteresis = [a, b, c, d, e];
  // At fixed distance, render height changes the level. Preserve the same ID and signal in all three.
  const only = { cars: new Map([[{ id: 1 }, made[0]]]) };
  made[0].userData.blink('right', true);
  look(0, 15);
  out.steps = [1080, 780, 720, 790, 890, 200, 235, 400].map(height => {
    cars.sync(cam, only, gview, null, height, 0, 1);
    const k = cars.types.get(CAR_TYPES[0]), l = k.far.count ? k.far : k.lamps;
    const level = k.body.count ? 'near' : k.street.count ? 'street' : 'far';
    if (!(level in out.callsByLevel)) {
      r.render(scene, cam);
      out.callsByLevel[level] = r.info.render.calls;
    }
    const attr = l.geometry.attributes.instanceLamps;
    return [k.body.count, k.street.count, k.far.count, attr.getX(0), attr.getW(0)];
  });
  out.farSignals = [...cars.types.values()].every(k => {
    const codes = new Set(k.far.geometry.attributes.lamp.array);
    return [0,1,2,3].every(c => codes.has(c));
  });
  // lamps: the hatchback indicating left; the sedan braking to a stop, then driving on at 5 m/s; a parked car
  const parked = box(40, CAR_TYPES[0], 8, 4);
  const ob = { type: 'parked', state: 'idle' };
  game.obstacles.push(ob); gview.obstacles.set(ob, parked);
  look(0, 12);
  made[0].userData.blink('left', true);
  let v = 6;
  sync(30, () => { v = Math.max(0, v - 0.3); made[1].position.z += v / 30; });
  const lampsOf = (t) => { const k = cars.types.get(CAR_TYPES[t]); return Array.from(k.lamps.geometry.attributes.instanceLamps.array.slice(0, 4 * k.lamps.count)); };
  out.lampsIndicating = lampsOf(0);  // the hatchback's and the parked hatchback's, in their order of distance
  out.lampsBraking = lampsOf(1);
  sync(30, () => { made[1].position.z += 5 / 30; });
  out.lampsDriving = lampsOf(1);
  // steering: the hatchback (the nearest: wheels 0-3, FL FR RL RR) on a left arc, 0.012 rad a 0.2 m step, for 9 m
  game.obstacles.length = 0; gview.obstacles.clear(); parked.visible = false;
  const h = made[0];
  sync(45, () => { h.rotation.y += 0.012; h.position.x += Math.sin(h.rotation.y) * 0.2; h.position.z += Math.cos(h.rotation.y) * 0.2;
    cam.position.set(h.position.x + 3, 1.6, h.position.z + 3); cam.updateMatrixWorld(); });
  const m = new THREE.Matrix4(), p = new THREE.Vector3(), q = new THREE.Quaternion(), s = new THREE.Vector3();
  const yaw = h.rotation.y, fwd = new THREE.Vector3(Math.sin(yaw), 0, Math.cos(yaw)), left = new THREE.Vector3(Math.cos(yaw), 0, -Math.sin(yaw));
  out.wheels = [0, 1, 2, 3].map((i) => {
    cars.rims.get('six').close.getMatrixAt(i, m); m.decompose(p, q, s);
    const x = new THREE.Vector3(1, 0, 0).applyQuaternion(q); // (the wheel's +X: where it rolls; the roll turns it about its axle)
    const axle = new THREE.Vector3(0, 0, 1).applyQuaternion(q); // (its axle: the car's right, turned by the steering)
    // (the axle's turn from the car's right towards its front: a left steer turns the right-hand axle forwards)
    const ang = Math.atan2(axle.dot(fwd), -axle.dot(left));
    return { y: +p.y.toFixed(4), steer: +ang.toFixed(4), sx: +s.x.toFixed(4) };
  });
  out.steer = cars.track.get('t1').steer;
  out.dist = cars.track.get('t1').dist;
  // the fade: the sedan at 0.4 on its body, lamps, plates and wheels; at 0 not drawn
  made[1].userData.alpha = 0.4; look(0, 12); sync();
  const sedan = cars.types.get(CAR_TYPES[1]);
  out.fade = [sedan.body, sedan.lamps, sedan.plates].map((k) => +k.geometry.attributes.instanceFade.getX(0).toFixed(3));
  out.wheelFades = [...cars.rims.values()].flatMap(pair => Object.values(pair)).flatMap(mesh =>
    Array.from(mesh.geometry.attributes.instanceFade.array.slice(0, mesh.count))).filter(f => Math.abs(f - 0.4) < 1e-6).length;
  const before = cars.stats.cars;
  made[1].userData.alpha = 0; sync(); out.gone = [sedan.body.count, before - cars.stats.cars];
  // Two SUV lengths share the same batch. Check the actual hub positions and round tyres,
  // then remove every car, including the last wheels.
  const variants = new Map();
  for (let i = 0; i < 500; i++) {
    const t = carTypeOf(i);
    if (t.id === 'suv') variants.set(t.length, t);
  }
  const sizes = [...variants.values()].sort((a, b) => a.length - b.length);
  const pair = { cars: new Map() };
  look(0, 10);
  const chosen = [sizes[0], sizes.at(-1)];
  chosen.forEach((t, i) => pair.cars.set({ id: 700 + i }, box(i, t, i * 4, 0)));
  cars.sync(cam, pair, gview);
  const batch = cars.types.get(chosen[0].base);
  out.sizes = chosen.map((t, i) => {
    batch.body.getMatrixAt(i, m); m.decompose(p, q, s);
    const length = s.x * t.base.length;
    batch.rims.close.getMatrixAt(i * 4, m); m.decompose(p, q, s);
    return Math.abs(length - t.length) < 1e-5 && Math.abs(p.z - t.wheelbase / 2) < 1e-5
      && Math.abs(s.x - s.y) < 1e-5 && Math.abs(p.y - t.wheelRadius) < 1e-5;
  });
  out.variants = variants.size;
  out.ranges = batch.body.instanceMatrix.updateRanges.map(u => [u.start, u.count]);
  out.visible = cars.group.children.filter(m => m.visible).length;
  out.patches = chosen.map((t, i) => {
    cars.contact.getMatrixAt(i, m); m.decompose(p, q, s);
    return Math.abs(s.x - t.length) < 1e-5 && Math.abs(s.z - t.width) < 1e-5 && Math.abs(p.x - 4*i) < 1e-5;
  });
  pair.cars.clear(); cars.sync(cam, pair, gview);
  out.empty = cars.group.children.every(m => !m.visible);
  // a queue (another traffic: the cars above gone, their cells freed): 40 in four lanes 10 to 61.3 m ahead of the camera,
  // 6 behind it 8 and 14 m away
  const view2 = { cars: new Map() };
  const put = (i, x, z) => view2.cars.set({ id: 1000 + i }, box(100 + i, CAR_TYPES[i % CAR_TYPES.length], x, z));
  for (let k = 0; k < 40; k++) put(k, (k % 4 - 1.5) * 3.5, -10 - 5.7 * Math.floor(k / 4));
  for (let k = 0; k < 6; k++) put(40 + k, (k % 3 - 1) * 3.5, 8 + 6 * Math.floor(k / 3));
  const key = (i) => `t${1000 + i}`, ids = (a, b) => Array.from({ length: b - a }, (_, i) => a + i);
  let plates = 0;
  const draw = cars._plate.bind(cars);
  cars._plate = (c, t) => { plates++; draw(c, t); };
  const turn = (y) => { cam.position.set(0, 1.6, 0); cam.rotation.set(0, y, 0); cam.updateMatrixWorld(); game.clock += 1 / 30; cars.sync(cam, view2, gview); };
  turn(0);
  out.queue = { ...cars.stats, cells: cars.cell.size, behindNear: ids(40, 46).filter((i) => cars.near.has(key(i))).length, plates };
  const cellsOf = () => ids(0, 40).map((i) => cars.cell.get(key(i)));
  const kept = cellsOf();
  let had = plates;
  turn(Math.PI);
  out.turned = { ...cars.stats, behindNear: ids(40, 46).filter((i) => cars.near.has(key(i))).length, plates: plates - had };
  had = plates;
  turn(0);
  out.back = { ...cars.stats, plates: plates - had, sameCells: cellsOf().every((c, i) => c === kept[i]) };
  // the right mirror (src/mirror.js's camera: 30 deg, 150:190) looking back from the camera's place: the 6 behind near
  // too, with their cells (no plate drawn again), the queue ahead as before
  const mirror = new THREE.PerspectiveCamera(30, 150 / 190, 0.3, 300);
  mirror.position.set(0, 2.1, 0); mirror.rotation.set(0, Math.PI, 0);
  had = plates; game.clock += 1 / 30; cars.sync(cam, view2, gview, mirror);
  out.mirror = { ...cars.stats, behindNear: ids(40, 46).filter((i) => cars.near.has(key(i))).length, plates: plates - had };
  // the bound: 30 more in two outer lanes 14 to 62 m ahead, 70 in view: the nearest 64 near, a cell each (the cells of
  // the 6 behind taken back), calls bounded by occupied batches
  for (let k = 0; k < 30; k++) put(46 + k, (k % 2 ? 1 : -1) * 8.75, -14 - 3.4 * Math.floor(k / 2));
  turn(0);
  out.bound = { ...cars.stats, types: new Set([...view2.cars.values()].map(m => m.userData.type.id)).size, cells: cars.cell.size, distinct: new Set([...cars.near].map((k) => cars.cell.get(k))).size };
  r.info.reset(); r.render(scene, cam); out.bound.calls = r.info.render.calls; out.bound.occupied = occupied(); out.bound.triangles = r.info.render.triangles;
  // Put every class at every level in one pass. This measures the ceiling
  // independently of the queue layout and of the separate mirror pass.
  const every = { cars: new Map() };
  for (const z of [-12, -45, -130]) for (const [i, t] of CAR_TYPES.entries()) {
    every.cars.set({ id: 2000 + every.cars.size }, box(i, t, i - 4.5, z));
  }
  cars.sync(cam, every, gview);
  r.render(scene, cam);
  out.allLevels = [cars.stats.close, cars.stats.street, cars.stats.far, occupied(), r.info.render.calls];
  // Test actual coverage, including the distant shader. A 64 px crop at
  // native resolution from the centre of a 720p, 62 degree driver's view.
  const cab = new THREE.PerspectiveCamera(62, 16 / 9, .1, 150);
  cab.setViewOffset(1280, 720, 608, 328, 64, 64);
  r.setSize(64, 64);
  scene.add(new THREE.HemisphereLight(0xfffcf9, 0xc0c6d1, 2));
  const gl = r.getContext();
  out.signalPixels = {};
  for (const [i, t] of CAR_TYPES.entries()) {
    const m = box(i, t, 0, 0), single = { cars: new Map([[{ id: 3000 + i }, m]]) };
    const pixels = (lit) => {
      m.userData.blink('left', lit);
      game.clock += lit ? .2 : 2;
      cars.sync(cab, single, gview, null, 64);
      r.render(scene, cab);
      const data = new Uint8Array(64 * 64 * 4);
      gl.readPixels(0, 0, 64, 64, gl.RGBA, gl.UNSIGNED_BYTE, data);
      return data;
    };
    const counts = [];
    for (const [x, z] of [[0, 80], [80, 0], [0, -80]]) {
      cab.position.set(x, 2.39, z); cab.lookAt(0, 1, 0);
      const off = pixels(false), on = pixels(true);
      let amber = 0, red = 0;
      for (let j = 0; j < on.length; j += 4) {
        if (on[j] < 210 || on[j] - off[j] < 55 || on[j + 2] > 80) continue;
        if (on[j + 1] > 115) amber++;
        if (on[j + 1] < 85) red++;
      }
      counts.push(amber);
      if (z < 0) counts.push(red);
    }
    out.signalPixels[t.id] = counts;
  }
  // A scripted cross street (#864). The same truck approaches from either
  // side, starts again briefly on green and must stop clear of a passing T3.
  const { Game } = await import('/src/game.js');
  const { Tram } = await import('/src/tram.js');
  const { Autopilot } = await import('/src/autopilot.js');
  const { Traffic } = await import('/src/traffic.js');
  const truck = CAR_TYPES.reduce((a, b) => a.length > b.length ? a : b);
  const half = truck.length / 2, dt = 1 / 30;
  out.cross = [-1, 1].map(dir => {
    const car = { dir, half, type: truck, s: 50 - dir * 20, v: 9 };
    const sig = { s: 90, cross: 100, xroad: { sX: 50, length: 100 }, cars: [car], t: 0, cycle: { cross: 10, C: 60 } };
    const tram = new Tram(1);
    let hits = 0;
    const run = n => { for (let i = 0; i < n; i++) Game.prototype._crossTraffic.call({ tram, _collision: () => hits++ }, sig, dt); };
    const nose = () => dir * (50 - car.s) - half;
    run(120);
    const first = nose();
    sig.t = 20;
    run(24);
    tram.s = 100; tram.v = 4;
    run(120);
    const last = nose(), stopped = car.v === 0;
    // The tram has passed the signal. Wait for the tail, even when the centre
    // is over four metres away. Release once the tail is clear.
    tram.s = 91;
    // A very late change must not let one braking step carry the nose over
    // the boundary. Holding there must not deadlock the tram.
    car.s = 50 - dir * (half + 1.31); car.v = 1;
    run(60);
    const late = nose();
    const holds = d => {
      car.s = 50 + dir * d; car.v = 2;
      const pilot = new Autopilot();
      pilot.step({ tram, signals: [sig], stops: [], obstacles: [], switches: [], carsCrossing: [],
        currentLimit: 50, limitsAhead: () => [], nextContact: () => null, tramAheadGap: () => null,
        profile: { grade: () => 0 }, opts: { autoIrc: true }, muBase: .3, muAt: () => .3,
        climate: { tout: 15, tin: 20, tcab: 20, saloon: 0, cab: 0, flap: false }, doorState: 'closed',
        heatingDraws: () => false, ringBell() {}, irc() {} }, dt);
      return pilot.stopWhy === 'junction';
    };
    return { first, last, late, stopped, hits, holds: [-5.55, -5.5, 5.5, 5.55].map(holds) };
  });
  // A large van beside a straight track. The body clears at both offsets,
  // the mirror clears the 0.1 m margin only at the second.
  const van = CAR_TYPES.find(t => t.id === 'largeVan');
  const traffic = Object.create(Traffic.prototype);
  const rt = { at: x => ({ x, y: 0, hx: 1, hy: 0 }), nearest: (s, d) => ({ s, d }), nearestOnHeading: (s, d) => ({ s, d }) };
  Object.assign(traffic, { game: {}, route: rt, slots: [], carPoint: (c, p) => Object.assign(p, c.path) });
  out.mirrors = [2.4, 2.6].map(y => {
    traffic.cars = [{ active: true, alpha: 1, path: { x: 15, y, hx: 1, hy: 0 }, type: van, half: van.length/2, halfW: van.width/2 }];
    traffic._carsOnTracks();
    return [traffic.game.carsOnTrack.length, !!traffic.inWay(rt, 0, 40)];
  });
  // A standing timetable tram 10 m away leaves 3 m to its end. Only a
  // short car fits. Rejected proposals must not consume the next id.
  Object.assign(traffic, { ground: {}, _wayCrossings: () => [], _othersNow: [{ v: 0, boxes: [rt.at(10)] }] });
  out.entry = ['truck', 'small'].map(id => {
    let n = 1;
    while (n < 10000 && carTypeOf(n).id !== id) n++;
    traffic.nextCarId = n - 1;
    const lane = { path: { length: 80, at: rt.at } };
    const blocked = traffic._spawnXing(lane, 0);
    const candidate = {};
    traffic._identify(candidate);
    return [blocked, candidate.type.id];
  });
  return out;
}"""

GAME = """async () => {
  window.headless = true;
  const { Autopilot } = await import('/src/autopilot.js');
  const g = window.game, traffic = window.traffic, view = window.run.trafficView, ap = new Autopilot(), dt = 1 / 30;
  g.audio.setMuted?.(true);
  for (let t = 0; t < 90; t += dt) { ap.step(g, dt); g.update(dt, ap.input); traffic.update(dt); view.sync(window.camera); }
  window.cars.sync(window.camera, view, window.run.gameView);
  const shown = [...view.cars].filter(([c, m]) => c.type && (m.userData.alpha ?? 1) > 0 && m.visible);
  const hidden = shown.filter(([, m]) => m.layers.mask === 2 && m.children.every((o) => o.layers.mask === 2)).length;
  const fit = shown.every(([c, m]) => c.half === c.type.length / 2 && c.halfW === c.type.width / 2 && m.userData.type === c.type);
  const types = new Set(shown.map(([c]) => c.type.id)).size;
  return { ...window.cars.stats, shown: shown.length, hidden, types, fit };
}"""


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def importmap():
    html = open(os.path.join(ROOT, "index.html"), encoding="utf-8").read()
    return re.search(r'<script type="importmap">.*?</script>', html, re.S).group(0)


def bake():
    """Offline mesh generation. No page, network, model download or graphics context required."""
    from car_models import pack
    from test_cartypes import PACK, car_types
    path = Path(PACK)
    licence = path.with_name("LICENSE.txt")
    data = pack(car_types())
    path.write_bytes(data)
    row = f"{path.name} {len(data):,} B  sha256 {hashlib.sha256(data).hexdigest()}"
    header = """Prague road traffic (#864), ten classes at three levels of detail.
Original surfaces and materials generated by tools/car_models.py from the dimensions in src/carTypes.js.
Licence: GNU AGPL v3 or later, like the code. No third-party meshes or textures.
The optional reference study in tools/rtr is separately licensed and excluded from distribution.
The pack has one root per class and level, named <class>--near, <class>--street or <class>--far.
Regenerate with python -P -E tools/test_cars.py --bake. These are class centres before SUV scaling."""
    licence.write_text(header + "\n\n" + row + "\n", encoding="utf-8", newline="\n")
    print(f"Wrote {path.name}. Check it with python -I tools/test_cartypes.py")


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--line", default="17")
    ap.add_argument("--synthetic", action="store_true", help="part 1 only (no world data needed)")
    ap.add_argument("--bake", action="store_true", help="regenerate the car pack and its hash, then exit")
    args = ap.parse_args()
    if args.bake:
        return bake()
    faulthandler.dump_traceback_later(900, exit=True)  # the whole test: page.evaluate has no time limit
    server = serve.Server(("127.0.0.1", 0), functools.partial(Quiet, directory=ROOT))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{server.server_port}"
    data = os.path.exists(os.path.join(ROOT, "data", f"line{args.line}.json"))
    fails, r = [], {}
    try:
        with sync_playwright() as p:
            browser = gpu.launch(p)[0]
            page = browser.new_page(viewport={"width": 960, "height": 540})
            errors = []
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.on("console", lambda m: errors.append(m.text) if "Shader Error" in m.text else None)
            page.route(base + "/__cars.html", lambda route: route.fulfill(
                content_type="text/html", body=f"<!doctype html><html><head>{importmap()}</head><body></body></html>"))
            page.goto(base + "/__cars.html")
            r["synthetic"] = s = page.evaluate(SYNTHETIC)
            steer = math.atan(2.64 * 0.012 / 0.2)
            w = s["wheels"]
            want = {
                "10 near, 20 far": (s["at0"]["near"], s["at0"]["far"]) == (10, 20),
                "median passenger footprint within 5 cm of Prague's registry": all(
                    abs(length - 4.541) <= 0.05 and abs(width - 1.810) <= 0.05 for length, width, _ in s["medians"]),
                "five SUV sizes, round wheels and correct axle positions": s["variants"] == 5 and all(s["sizes"]),
                "only occupied slots uploaded": s["ranges"] == [[0, 32]],
                "only occupied batches visible": s["visible"] == 5 and s["empty"],
                "one contact patch per animated car with the same footprint": s["contacts"] == 10 and all(s["patches"]),
                "one draw per occupied batch": s["calls"] == s["occupied"] and s["calls"] <= 46,
                "one pack for the whole fleet": s["carFiles"] == ["assets/cars/traffic.glb"],
                "one car including its contact shadow": s["callsByLevel"] == {"near": 5, "street": 5, "far": 1},
                "three levels and night lights, hysteresis at fixed distance": s["steps"] == [
                    [int(q == 0), int(q == 1), int(q == 2), 1, 1] for q in (0, 0, 1, 1, 0, 2, 2, 1)],
                "all distant meshes keep the four signals": s["farSignals"],
                "80 m cab view: front, side and rear amber plus braking red": all(
                    min(front, side, rear) >= 2 and brake >= 3 for front, side, rear, brake in s["signalPixels"].values()),
                "eight high-mounted stop lamps": set(s["highStops"]) == {"small", "compact", "sedan", "estate", "suv", "mpv", "van", "largeVan"},
                "the box cars hidden (layer 1)": (s["at0"]["hidden"], s["at0"]["hiddenPart"]) == (2, 2),
                "the paint: the box cars' colours, near and far": all(a and b for a, b in s["paint"]),
                "the far models' paint found": all(n > 100 for n in s["farPaintVertices"]),
                "a plate cell each": s["cells"] == [10, 10],
                "a queue of 40 in view near, the 6 behind the camera far, a plate each": (s["queue"]["near"], s["queue"]["far"],
                    s["queue"]["behindNear"], s["queue"]["cells"], s["queue"]["plates"]) == (40, 6, 0, 40, 40),
                "turned around: the 6 near, the queue far": (s["turned"]["near"], s["turned"]["far"], s["turned"]["behindNear"],
                    s["turned"]["plates"]) == (6, 40, 6, 6),
                "turned back: the queue near with its plates' cells, none drawn again": (s["back"]["near"], s["back"]["plates"],
                    s["back"]["sameCells"]) == (40, 0, True),
                "the mirror looking back: the 6 behind near too, in their cells": (s["mirror"]["near"], s["mirror"]["mirror"],
                    s["mirror"]["behindNear"], s["mirror"]["plates"]) == (46, 6, 6, 0),
                f"70 in view: the nearest {s['nearMax']} near, a cell each, calls bounded by batches": s["nearMax"] == 64 and s["bound"]["types"] == 10
                and (s["bound"]["near"], s["bound"]["far"], s["bound"]["cells"], s["bound"]["distinct"], s["bound"]["calls"])
                == (64, 12, 64, 64, s["bound"]["occupied"]) and s["bound"]["calls"] <= 57,
                "every class at all three levels in one view": s["allLevels"] == [10, 10, 10, 57, 57],
                "longest vehicle stops and restarts clear in both directions": all(
                    x["first"] > x["last"] >= 1.3 and abs(x["late"] - 1.3) < 1e-8 and x["stopped"] and not x["hits"] for x in s["cross"]),
                "autopilot waits from nose to tail": all(x["holds"] == [False, True, True, False] for x in s["cross"]),
                "player and timetable trams allow for mirrors": s["mirrors"] == [[1, True], [0, False]],
                "spawn checks the next type without advancing its id": s["entry"] == [[True, "truck"], [False, "small"]],
                "street at 69 m, far at 74 m, animated again at 64 m": s["hysteresis"] == [True, True, False, False, True],
                # (the hatchback's lamps, then the parked one's: [head, brake, left, right])
                "indicating left, daytime headlamps; a parked car unlit": sorted(round(x, 3) for x in s["lampsIndicating"])
                == sorted([0.45, 1, 1, 0, 0, 0, 0, 0]) and [0, 0, 0, 0] in (s["lampsIndicating"][:4], s["lampsIndicating"][4:])
                and any(q[2:] == [1, 0] and abs(q[0] - 0.45) < 1e-6 for q in (s["lampsIndicating"][:4], s["lampsIndicating"][4:])),
                "brake lamps while braking, off driving on": s["lampsBraking"][1] == 1 and s["lampsDriving"][1] == 0,
                f"steering {steer:.3f} rad to the left": abs(s["steer"] - steer) < 0.01,
                "the front wheels steered left by it, the rear not": abs(w[0]["steer"] - s["steer"]) < 1e-3 and abs(w[1]["steer"] - s["steer"]) < 1e-3
                and abs(w[2]["steer"]) < 1e-3 and abs(w[3]["steer"]) < 1e-3,
                "the wheels on the ground, at the type's radius": all(abs(x["y"] - 0.315) < 1e-3 and abs(x["sx"] - 0.315) < 1e-3 for x in w),
                "rolled 9 m": abs(s["dist"] - 9.0) < 0.05,
                "a fade of 0.4 on all its parts": s["fade"] == [0.4, 0.4, 0.4] and s["wheelFades"] == 4,
                "faded out: not drawn": s["gone"] == [0, 1],
            }
            fails += [f"synthetic: {k}" for k, ok in want.items() if not ok]
            if data and not args.synthetic:
                for mode in ("", "&boxcars"):
                    page.goto(f"{base}/?line={args.line}{mode}", timeout=300000)
                    page.wait_for_function("() => !document.getElementById('menu').classList.contains('hidden')", timeout=300000)
                    if mode:
                        r["boxcars"] = b = page.evaluate("({ cars: window.cars })")
                        if b["cars"] is not None:
                            fails.append("?boxcars: the models loaded anyway")
                        continue
                    page.evaluate("document.getElementById('optAuto').checked = false")
                    page.click("#btnStart")
                    page.wait_for_function("() => window.game && window.traffic && window.camera", timeout=60000)
                    r["game"] = gm = page.evaluate(GAME)
                    if gm["shown"] == 0 or gm["cars"] < gm["shown"]:
                        fails.append(f"game: {gm['shown']} cars in view, {gm['cars']} drawn as models")
                    if gm["hidden"] != gm["shown"]:
                        fails.append(f"game: {gm['shown'] - gm['hidden']} box cars not on the hidden layer")
                    if not gm["fit"]:
                        fails.append("game: the drawn cars and the traffic rules disagree on sizes")
                    if gm["near"] > 64:
                        fails.append(f"game: {gm['near']} near cars")
            elif not args.synthetic:
                print(f"(part 2 skipped: no data/line{args.line}.json; python -I tools/snapshot.py data-fetch)")
            if errors:
                fails.append(f"page errors: {errors[:3]}")
            browser.close()
    finally:
        server.shutdown()
        faulthandler.cancel_dump_traceback_later()
    print(json.dumps(r))
    if fails:
        sys.exit("; ".join(fails))
    print("street vehicles: ten types, close, street and far, batched by occupied role, paint, "
          "lamps, steering, roll, fade, plates kept, box cars hidden: pass")


if __name__ == "__main__":
    main()
