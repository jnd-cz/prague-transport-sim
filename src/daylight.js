// SPDX-License-Identifier: AGPL-3.0-or-later
// The light over a ride of the city's page (#1557): the sun by the timetable's day and the game's clock (src/sun.js), the
// sky, its two lights and the haze by the sun's height (src/weather.js Sky.shine), and from civil dusk to civil dawn the
// street lamps, the lit windows and our headlights (src/nightLight.js), with the Christmas lights in their season.
// Only drawn: nothing the simulation reads. Fetched with the first ride that asks for it (src/cityDrive.js), the lamps' part
// when a ride comes near the dark.
//
// What a ride shows is in `window.ride.daylight.facts()`: its date, the sun's height, how far the lamps are up.
import { addCode } from './litMaterials.js';
import { CIVIL, DEEP, lampsAt, lightAt, sunAt } from './sun.js';
import { christmasSeason } from './season.js';
import { glassIn } from './shelters.js';

const STEP = 5;     // s of the game's clock between two looks at the sun
const SOON = -2;    // degrees: the lamps fetched and the programs made from here (16:14 on 24 December, 28 min ahead)
const SLICE = 3;    // ms of a frame for making programs ahead
const LINKED = 20;  // s to wait for the driver to link them
const LOW = 20;     // degrees: no lower does the light come from; a lower sun would leave the streets dark, whose shadows are not drawn
const RAD = Math.PI / 180;

const nextFrame = () => new Promise((r) => requestAnimationFrame(r));
const isLit = (m) => m && (m.isMeshLambertMaterial || m.isMeshPhongMaterial || m.isMeshStandardMaterial);
const today = () => { const d = new Date(); return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`; };

let lamps = null; // the lamps' light, made once a page: { N (src/nightLight.js), light (its NightLight) }

export class Daylight {
  // `mode`: 'auto' by the clock, 'night' always; `date`: the timetable's day (the address's where none is read), else
  // today's; `targets`: what the scene is drawn on (null the page, the mirror's picture: a program differs by it)
  constructor({ mode = 'auto', date = null, sky, objects = null, renderer, scene, camera, targets = [null] }) {
    Object.assign(this, { mode, date: date ?? today(), dated: date ? 'ride' : 'today', sky, objects, renderer, scene, camera, targets });
    Object.assign(this, { at: null, sun: null, lit: 0, field: null, coming: null, over: false, ahead: null });
  }

  // behind the loading screen: the light the ride begins in; in the dark with its lamps
  async start(clock) {
    this._look(clock);
    if (this.sun.height < SOON) await this._come(false);
    this._shine();
  }

  // a frame of the ride, `clock` the game's (s)
  update(clock) {
    if (Math.abs(clock - this.at) < STEP) return;
    this._look(clock);
    if (this.sun.height < SOON) this._come(true);
    this._shine();
  }

  // the driven tram's headlights on the street: its leading car, its front, m ahead of the car's middle, and how they burn
  beam(car, front, on) {
    if (!this.lit) return;
    const e = car.matrixWorld.elements;
    lamps.N.headlights(e[12] + e[8] * front, e[14] + e[10] * front, e[13], e[8], e[10], on);
  }

  // the ride's end: the next one's weather sets the day's light again (src/weather.js Sky.apply)
  stop() {
    this.over = true;
    this._lit(0);
    glassIn(1);
  }

  facts() {
    return { mode: this.mode, date: this.date, dated: this.dated, height: +this.sun.height.toFixed(2), azimuth: Math.round(this.sun.azimuth), lamps: +this.lit.toFixed(3), figures: christmasSeason(this.date), ahead: this.ahead };
  }

  // (once a ride: without them, their files not read, it goes on in the dark with a warning)
  _come(beside) { return this.coming ??= this._lamps(beside).catch((e) => console.warn('the street lamps not lit', e)); }

  _look(clock) {
    this.at = clock;
    this.sun = sunAt(this.date, clock);
    if (this.mode === 'night') this.sun.height = DEEP;
  }

  _shine() {
    const { height, azimuth } = this.sun, light = lightAt(height), day = this.sky.day.from;
    let from = null;
    // (from the day's fixed direction to the sun's own as it sinks; under the horizon the sky's glow has none again)
    if (light && height > CIVIL + 2) {
      const h = Math.max(LOW, height) * RAD, a = azimuth * RAD, k = Math.min(1, (10 - height) / 5);
      from = day.clone().normalize().multiplyScalar(1 - k);
      from.x += k * Math.sin(a) * Math.cos(h); from.y += k * Math.sin(h); from.z -= k * Math.cos(a) * Math.cos(h);
    }
    this.sky.shine(light, from);
    glassIn(light?.hemi ?? 1);
    this._lit(this.field ? lampsAt(height) : 0);
  }

  _lit(level) {
    this.lit = level;
    // (for what shines by itself and is drawn elsewhere: src/christmasTram.js goes by the sky's light, which sinks with it)
    this.scene.userData.lamps = level;
    if (!lamps) return;
    lamps.N.streetLight(level);
    this.objects?.lamps?.shine(level, lamps.light);
  }

  // The lamps' models and the program code that lights the street, before they go on. `beside`: in an open page, a few
  // programs a frame, linked by the driver meanwhile and taken once all are there; made at once they held a frame for
  // 0.4 to 0.7 s (#1089). Until the lamps go on, a program with the code draws what the one without it did.
  async _lamps(beside) {
    const t0 = performance.now();
    const [N] = await Promise.all([import('./nightLight.js'), this.objects?.standLamps(christmasSeason(this.date))]);
    lamps ??= { N, light: new N.NightLight() };
    const had = this.scene.userData.nightCode;
    let programs = 0;
    if (!had) {
      if (beside) programs = await this._programs(N.NIGHT_CODE);
      if (this.over) return;
      addCode(N.NIGHT_CODE);
      this.scene.userData.nightCode = true;
      this._eachLit((m) => { m.needsUpdate = true; });
    }
    if (this.over) return;
    this.field = this.objects?.lamps ?? true;
    this.ahead = { beside, programs, ms: Math.round(performance.now() - t0) };
    if (beside) this._shine();
  }

  // every lit material of the world, once for each way it is drawn (three.js makes a program for each), with an object of it
  _eachLit(each) {
    const seen = new Set();
    this.scene.traverse((o) => {
      if (!o.material) return;
      const how = `${!!o.isInstancedMesh}${!!o.instanceColor}${!!o.isBatchedMesh}${!!o.isSkinnedMesh}${!!o.morphTargetInfluences}`;
      for (const m of Array.isArray(o.material) ? o.material : [o.material]) {
        if (!isLit(m) || seen.has(`${m.id}${how}`)) continue;
        seen.add(`${m.id}${how}`);
        each(m, o);
      }
    });
  }

  async _programs(code) {
    const R = this.renderer, todo = [], made = new Set();
    this._eachLit((m, o) => todo.push([m, o]));
    // (three's compile looks for lights and materials in all it is given: a scene of the lights alone, one object at a time)
    const lights = Object.assign(new this.scene.constructor(), { fog: this.scene.fog, environment: this.scene.environment, children: this.scene.children.filter((o) => o.isLight) });
    for (let i = 0; i < todo.length;) {
      const t0 = performance.now(), was = R.getRenderTarget();
      addCode(code);
      try {
        do {
          const [m, o] = todo[i++], one = { traverse: (f) => f(o), traverseVisible: () => {} };
          for (const target of this.targets) {
            R.setRenderTarget(target);
            R.compile(one, this.camera, lights);
            const p = R.properties.get(m).currentProgram;
            if (p) made.add(p);
          }
          for (const x of Array.isArray(o.material) ? o.material : [o.material]) x.needsUpdate = true; // (its own program again, until all are there)
        } while (i < todo.length && performance.now() - t0 < SLICE);
      } finally { addCode(null); R.setRenderTarget(was); }
      await nextFrame();
      if (this.over) return made.size;
    }
    const n = made.size, until = performance.now() + LINKED * 1000;
    while (made.size && performance.now() < until && !this.over) {
      for (const p of made) { try { if (p.isReady()) made.delete(p); } catch { made.delete(p); } }
      await nextFrame();
    }
    if (made.size) console.warn(`the night's programs: ${made.size} of ${n} not linked after ${LINKED} s`);
    return n;
  }
}
