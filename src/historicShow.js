// SPDX-License-Identifier: AGPL-3.0-or-later
// The historic trams of src/historicTrams.js shown in the city (#1519), a prototype behind `?historic=1` on the city's
// page, loaded only then (src/cityMain.js): the motor car 349 stands at the stop Královský letohrádek towards the Castle,
// and 2272 with its trailer 1419, or 412 with 723, runs past it the other way, from Brusnice by the Castle, calling at each
// stop, over and over: a stretch of the nostalgic lines 41 and 42. No timetable, no traffic: other trams and cars do not see them, so
// `&trams=0` leaves the timetable's out. `historic=night` lights their saloons and signs (the city has no night).
//
//   ?line=city&from=U598Z2P&trams=0&historic=1        our tram at Pražský hrad, on 349's track 440 m behind it
//   ...&historicRun=412                                412 with 723 in place of 2272 with 1419
//   ...&historicAt=700                                 the pair held 700 m along its stretch, for a picture
import * as THREE from 'three';
import * as H from './historicTrams.js';
import { CONTACT_WIRE, RAIL_TOP } from './models.js';

export const STAND = { id: '349', stop: 'U20Z2P' };
export const PAIRS = { 2272: ['2272', '1419'], 412: ['412', '723'] };
export const RUN = { ids: PAIRS[2272], stops: ['U46Z3P', 'U598Z1P', 'U20Z1P'] };
// a gentle ride, as two-axle cars are driven: 25 km/h, a start of 0.4 and a stop of 0.6 m/s2 [estimated], 15 s at a stop
export const RIDE = { v: 25 / 3.6, up: 0.4, down: 0.6, dwell: 15 };

export class HistoricShow {
  // `tracks`: src/cityTracks.js's, whose zs are each edge's heights every `step` m; `wire(edge, off)`: the contact wire
  constructor({ scene, camera, renderer, graph, tracks, step, wire, stops, ids = RUN.ids, lit = false }) {
    Object.assign(this, { scene, camera, renderer, graph, step, wire, ids, lit });
    this.group = new THREE.Group(); this.group.name = 'historic';
    this.zs = new Map(tracks.filter((t) => t.zs).map((t) => [t.e, t.zs]));
    this.stop = new Map(stops.map((s) => [s.id, s]));
    this.cars = []; this.then = 0; this.stats = { ticks: 0, ms: 0 };
  }

  // the cars, one made a turn of the page's loop, then the group shown
  async make(turn = () => new Promise((r) => setTimeout(r))) {
    await H.prepare([STAND.id, ...this.ids]);
    const line = { line: '42', last: 'Dlabačov' };
    await turn(); this.standing = [H.makeCar(STAND.id, line)];
    this.running = [];
    for (const id of this.ids) { await turn(); this.running.push(H.makeCar(id, line)); }
    this.cars = [...this.standing, ...this.running];
    this.group.add(...this.cars);
    this.scene.add(this.group);
    const [edge, off] = this._stop(STAND.stop).point, dir = this._stop(STAND.stop).dir;
    this.at349 = this._track(edge, dir);
    this._place([STAND.id], this.standing, this.at349, this.at349.s(off));
    H.poseCar(this.standing[0], { head: 1, tail: -1, lit: this.lit });
    // the run: from its cars whole on the edge to the edge's end, by its stops
    const first = this._stop(RUN.stops[0]), T = this.track = this._track(first.point[0], first.dir);
    this.calls = RUN.stops.map((id) => this._stop(id)).filter((s) => s.point[0] === T.edge && s.dir === T.dir).map((s) => T.s(s.point[1])).sort((a, b) => a - b);
    this.from = H.TYPES[this.ids[0]].length + H.TYPES[this.ids[1]].length;
    this.reset();
    const before = this.scene.onBeforeRender;
    this.scene.onBeforeRender = (...a) => { before?.apply(this.scene, a); if (a[2] === this.camera) this.tick(performance.now()); };
    return this;
  }

  _stop(id) { const s = this.stop.get(id); if (!s) throw new Error(`historic trams: no stop ${id} in data/city.placement.json`); return s; }

  // an edge driven one way as a route: s from its end, at(s) -> [x, y, rail, 0]
  _track(edge, dir) {
    const L = this.graph.lengths(edge).at(-1), off = (s) => Math.max(0, Math.min(L, dir > 0 ? s : L - s)), z = this.zs.get(edge);
    const height = (o) => { const f = Math.min(z.length - 1, o / this.step), i = Math.min(z.length - 2, Math.floor(f)); return z[i] + (z[i + 1] - z[i]) * (f - i); };
    return { edge, dir, length: L, off, s: (o) => (dir > 0 ? o : L - o), at: (s) => { const o = off(s), p = this.graph.pointAlong(edge, 0, o); return [p[0], p[1], height(o), 0]; } };
  }

  _place(ids, cars, track, front) {
    const poses = H.hangUnits(ids, front, track.at, cars);
    cars.forEach((car, k) => {
      // (the collector stands at its car's middle)
      if (H.CARS[ids[k]].kind === 'motor') H.poseCar(car, { wire: (this.wire?.(track.edge, track.off(poses[k].front - H.TYPES[ids[k]].length / 2)) ?? CONTACT_WIRE) - RAIL_TOP });
    });
    return poses;
  }

  reset() { this.s = this.from; this.v = 0; this.wait = 0; this.next = this.calls.findIndex((s) => s > this.s + 1); }

  // the pair dt s on: to each stop, a wait there, to the edge's end and round again
  step1(dt) {
    if (this.wait > 0) { this.wait -= dt; return; }
    const to = this.next >= 0 && this.next < this.calls.length ? this.calls[this.next] : this.track.length - 1, d = to - this.s;
    this.braking = this.v > Math.sqrt(Math.max(0, 2 * RIDE.down * d)) - 0.05;
    this.v = Math.max(0.2, Math.min(RIDE.v, this.v + RIDE.up * dt, Math.sqrt(Math.max(0, 2 * RIDE.down * d))));
    this.s += Math.min(d, this.v * dt);
    if (d > 0.05) return;
    this.v = 0;
    if (this.next < 0 || this.next >= this.calls.length) this.reset(); else { this.wait = RIDE.dwell; this.next++; }
  }

  tick(now) {
    const t0 = performance.now(), dt = Math.min(0.1, Math.max(0, (now - this.then) / 1000));
    this.then = now;
    if (!this.paused) this.step1(dt);
    this._place(this.ids, this.running, this.track, this.s);
    H.poseCar(this.running[0], { head: 1, tail: 0, lit: this.lit }); H.poseCar(this.running[1], { head: 0, tail: -1, lit: this.lit });
    const h = this.renderer.domElement.height / this.renderer.getPixelRatio() / (2 * Math.tan(this.camera.fov * Math.PI / 360));
    for (const car of this.cars) H.detailCar(car, this.camera.isPerspectiveCamera ? h / Math.max(1, car.position.distanceTo(this.camera.position)) : 100);
    this.group.updateMatrixWorld(true); // (the page has updated the scene's matrices by now)
    this.stats.ticks++; this.stats.ms += performance.now() - t0;
  }
}

// called by the city's page (src/cityMain.js) with what it has read
export async function startHistoric({ load, params, scene, camera, renderer, graph, tracks, step, objects }) {
  const r = await load.get('data/city.placement.json');
  if (!r.ok) throw new Error(`data/city.placement.json: ${r.status}`);
  const show = await new HistoricShow({ scene, camera, renderer, graph, tracks, step, stops: (await r.json()).stops, ids: PAIRS[params.get('historicRun')], lit: params.get('historic') === 'night',
    wire: objects?.wireAt ? (e, off) => objects.wireAt(e, off) : null }).make();
  const held = parseFloat(params.get('historicAt'));
  if (held >= show.from && held <= show.track.length) { show.s = held; show.paused = true; }
  return show;
}
