// SPDX-License-Identifier: AGPL-3.0-or-later
// The light over a ride of the city's page (#1557): the sun by the day the ride shows and the game's clock (src/sun.js), the
// sky, its two lights and the haze by the sun's height (src/weather.js Sky.shine), and from civil dusk to civil dawn the
// street lamps, the lit windows and our headlights (src/nightLight.js), with the Christmas lights in their season.
// Only drawn: nothing the simulation reads. Fetched with the first ride that asks for it (src/cityDrive.js), the lamps' part
// when a ride comes near the dark.
//
// What a ride shows is in `window.ride.daylight.facts()`: its date, the sun's height, how far the lamps are up.
import { addCode, addsCode, litMaterials } from './litMaterials.js';
import { CIVIL, DEEP, lampsAt, lightAt, sunAt } from './sun.js';
import { christmasSeason } from './season.js';
import { glassIn } from './shelters.js';

const STEP = 5;     // s of the game's clock between two looks at the sun
const SOON = -2;    // degrees: the lamps fetched and the programs made from here (16:13 on 24 December, 29 min ahead); they
                    // stand unlit then, and our headlights begin to show
const FLYING = 1;   // programs still with the driver when the next is sent: sent all at once, 108 held two frames for 0.3 s
const LINKED = 20;  // s to wait for the driver to link one
const LOW = 20;     // degrees: no lower does the light come from; a lower sun would leave the streets dark, whose shadows are not drawn
const RAD = Math.PI / 180;

const nextFrame = () => new Promise((r) => requestAnimationFrame(r));
const isLit = (m) => m && (m.isMeshLambertMaterial || m.isMeshPhongMaterial || m.isMeshStandardMaterial);

let lamps = null; // the lamps' light, made once a page: { N (src/nightLight.js), light (its NightLight) }

export class Daylight {
  // `mode`: 'auto' by the clock, 'night' always; `date`: the day the look follows (src/season.js
  // lookDay); `targets`: what the scene is drawn on (null the page, the mirror's picture: a program differs by it)
  constructor({ mode = 'auto', date, sky, objects = null, renderer, scene, camera, targets = [null] }) {
    Object.assign(this, { mode, date, sky, objects, renderer, scene, camera, targets });
    Object.assign(this, { at: null, sun: null, lit: 0, dusk: 0, field: null, coming: null, over: false, ahead: null });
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
    if (!this.field || !this.dusk) return;
    const e = car.matrixWorld.elements;
    lamps.N.headlights(e[12] + e[8] * front, e[14] + e[10] * front, e[13], e[8], e[10], on, this.dusk);
  }

  // the ride's end: the next one's weather sets the day's light again (src/weather.js Sky.apply)
  stop() {
    this.over = true;
    if (!this.scene.userData.nightCode) addCode(null); // (ended while they were taking it)
    this.dusk = 0;
    this.objects?.lamps?.stand(false);
    this._lit(0);
    glassIn(1);
  }

  facts() {
    return { mode: this.mode, date: this.date, height: +this.sun.height.toFixed(2), azimuth: Math.round(this.sun.azimuth), lamps: +this.lit.toFixed(3), beam: this.field ? +this.dusk.toFixed(3) : 0, figures: christmasSeason(this.date), ahead: this.ahead };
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
    this.dusk = Math.max(0, Math.min(1, (SOON - height) / (SOON - CIVIL)));
    if (this.field) this.objects?.lamps?.stand(this.dusk > 0);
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

  // The lamps' models and the program code that lights the street, before they go on. `beside`: in an open page, one
  // program after another, and once all are there one material a frame takes its own; at once they held a frame for 0.4
  // to 0.7 s (#1089). Until the lamps go on, a program with the code draws what the one
  // without it did, so that nothing shows which materials have it.
  async _lamps(beside) {
    const t0 = performance.now();
    const [N] = await Promise.all([import('./nightLight.js'), this.objects?.standLamps(christmasSeason(this.date))]);
    lamps ??= { N, light: new N.NightLight() };
    const code = N.NIGHT_CODE, field = this.objects?.lamps, light = lamps.light;
    let programs = 0;
    if (!this.scene.userData.nightCode) {
      const lit = [];
      if (beside) {
        this._eachLit((m, o) => { for (const t of this.targets) lit.push([o, t]); });
        programs = await this._programs(lit, code);
      }
      if (this.over) return;
      if (beside) {
        const have = new Set();
        addCode(code, have);
        // (again for those made meanwhile, a tile's come in with the ride)
        for (let next; (next = litMaterials().filter((m) => !have.has(m))).length;) {
          for (const m of next) { have.add(m); m.needsUpdate = true; await nextFrame(); if (this.over) return; }
        }
      }
      addCode(code);
      if (!beside) for (const m of litMaterials()) m.needsUpdate = true;
      this.scene.userData.nightCode = true;
      if (beside) {
        if (field) programs += await this._programs(field.parts().flatMap((o) => this.targets.map((t) => [o, t])), code);
        programs += await this._programs([[light.scene.children[0], light.target, light.scene, light.camera]], code);
        if (this.over) return;
        light.rehearse(this.renderer, this.camera);
      }
    }
    if (this.over) return;
    this.field = field ?? true;
    this.ahead = { beside, programs, ms: Math.round(performance.now() - t0) };
    if (beside) this._shine();
  }

  // every lit material of the world, once for each way it is drawn (three.js makes a program for each), with an object of it
  _eachLit(each) {
    const seen = new Set();
    const visit = (o) => {
      if (!o.material) return;
      const how = `${!!o.isInstancedMesh}${!!o.instanceColor}${!!o.isBatchedMesh}${!!o.isSkinnedMesh}${!!o.morphTargetInfluences}`;
      for (const m of Array.isArray(o.material) ? o.material : [o.material]) {
        if (!isLit(m) || seen.has(`${m.id}${how}`)) continue;
        seen.add(`${m.id}${how}`);
        each(m, o);
      }
    };
    this.scene.traverse(visit);
    // A tile first seen after dusk also needs the night program (#1572).
    this.samples?.traverse(visit);
  }

  // the programs of `todo` with `code`, an object and what it is drawn on each, with its scene and camera where not the
  // world's: one after another, no more than FLYING with the driver at a time, and each looked up when it is linked, as
  // three.js does at its first draw
  async _programs(todo, code) {
    const R = this.renderer, had = addsCode(), flying = [];
    // (three's compile looks for lights and materials in all it is given: a scene of the lights alone, one object at a time)
    const lights = Object.assign(new this.scene.constructor(), { fog: this.scene.fog, environment: this.scene.environment, children: this.scene.children.filter((o) => o.isLight) });
    const land = async (most) => {
      for (const until = performance.now() + LINKED * 1000; flying.length > most && !this.over;) {
        await nextFrame();
        const i = flying.findIndex((p) => p.isReady());
        if (i >= 0) flying.splice(i, 1)[0].getUniforms();
        else if (performance.now() > until) { console.warn(`the night's programs: ${flying.length} not linked after ${LINKED} s`); flying.length = 0; }
      }
    };
    let n = 0;
    for (const [o, target, scene = lights, camera = this.camera] of todo) {
      if (this.over) break;
      const was = R.getRenderTarget(), there = new Set(R.info.programs), one = { traverse: (f) => f(o), traverseVisible: () => {} };
      addCode(code);
      R.setRenderTarget(target);
      try { R.compile(one, camera, scene); } finally { addCode(had); R.setRenderTarget(was); }
      if (had !== code) for (const m of [o.material].flat()) m.needsUpdate = true; // (its own program again, until all are there)
      for (const p of R.info.programs) if (!there.has(p)) { flying.push(p); n++; }
      await land(FLYING);
    }
    await land(0);
    return n;
  }
}
