// SPDX-License-Identifier: AGPL-3.0-or-later
// Weather as a state of the materials, not of the geometry: the world is built once in its dry
// colours, and the weather sets a few shared shader uniforms (wet, snow, autumn) and recolours the
// instanced trees. Changing it costs nothing and could happen during a shift, but for the snow coming or going:
// that compiles the weatherized materials anew (below).
//   wet:    surfaces darker (a factor per material, in linear colour), rails glossier
//   snow:   white on faces that point up, patchy (noise); streets slushy and thinner; water and
//           vertical faces bare
//   autumn: the terrain's grass and woods and the tree crowns in autumn colours; leaf litter
import * as THREE from 'three';
import { GFX } from './gfx.js';
import { LANDMARK_UNIFORMS, LANDMARK_STRETCH, HILL, HILL_DAY } from './landmarks.js';

// The snow's code is in a material's shader only while it snows (#705). In every weather its two octaves of noise
// ran for every fragment, with uSnow 0 scaling the result away: about half of the fill cost (DEVELOPING.md, "What
// the fragments cost"; ?gfx=snowall draws that way again, src/gfx.js). A material is compiled anew when the snow
// comes or goes (a shift's start), not branched on uSnow in the shader: a weak GPU may compute both sides of such a
// branch, and this GPU's compiler worked the noise's hash out differently inside one, which moved the snow's
// patches (line 22, s 6330: 7.2 % of a picture's pixels, 2026-11-27).
let snowNow = 0;
const snowMats = new Set(); // the weatherized materials, to compile anew when the snow comes or goes
const snowCode = () => GFX.snowAlways || snowNow > 0;

export const WEATHER_UNIFORMS = {
  uWet: { value: 0 },
  uSnow: {
    get value() { return snowNow; },
    set value(v) {
      const was = snowCode();
      snowNow = v;
      if (was !== snowCode()) for (const m of snowMats) m.needsUpdate = true;
    },
  },
  uAutumn: { value: 0 },
};

// the look of each weather (the sky and the light: Sky, below)
export const WEATHER_LOOK = {
  dry: { wet: 0, snow: 0, autumn: 0 },
  rain: { wet: 1, snow: 0, autumn: 0 },
  leaves: { wet: 1, snow: 0, autumn: 1 },
  snow: { wet: 0.5, snow: 1, autumn: 0 },
};

// GLSL: value noise for the patchy snow, and the snow colour
const NOISE = /* glsl */ `
  float wHash(vec2 p) { return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }
  float wNoise(vec2 p) {
    vec2 i = floor(p), f = fract(p);
    vec2 u = f * f * (3.0 - 2.0 * f);
    return mix(mix(wHash(i), wHash(i + vec2(1, 0)), u.x), mix(wHash(i + vec2(0, 1)), wHash(i + vec2(1, 1)), u.x), u.y);
  }`;

// Patch a Lambert / Standard material for the weather.
//   wet:   colour factor when wet (linear; 1 = unchanged)
//   snow:  how much snow lies on its upward faces at full snow: 1 ground, ~0.55 streets (driven,
//          ploughed: slush), 0 none
//   slush: snow on it looks like grey slush (carriageways)
//   veg:   the terrain: per-vertex land class (attribute landCls: 0 ground, 1 grass, 2 wood, 3 water):
//          only the bare ground gets wet, grass and woods turn in autumn, water takes no snow
// `more`: further code of the material's own, { key, uniforms, declare, color }, after the weather's in the fragments'
// (src/crownCut.js); it may read vWPos, the fragment's place in the world
export function weatherize(material, { wet = 1, snow = 0, slush = false, veg = false, more = null } = {}) {
  const key = `w${wet.toFixed(2)}s${snow}${slush ? 'l' : ''}${veg ? 'v' : ''}${more?.key ?? ''}`;
  material.customProgramCacheKey = () => (snowCode() ? key : `${key}n`); // (n: without the snow's code)
  material.userData.weather = { wet, snow, slush, veg };
  if (!GFX.snowAlways) {
    snowMats.add(material);
    material.addEventListener('dispose', () => snowMats.delete(material));
  }
  material.onBeforeCompile = (sh) => {
    const snowy = snowCode();
    Object.assign(sh.uniforms, WEATHER_UNIFORMS, more?.uniforms);
    if (veg) {
      sh.uniforms.uAutumnGrass = { value: new THREE.Color('#7f8a4c') };
      sh.uniforms.uAutumnWood = { value: new THREE.Color('#8a6a34') };
    }
    sh.vertexShader = sh.vertexShader
      .replace('#include <common>', `#include <common>
        varying vec3 vWPos; varying vec3 vWNor;
        ${veg ? 'attribute float landCls; varying float vCls;' : ''}`)
      .replace('#include <project_vertex>', `#include <project_vertex>
        {
          mat4 wm = modelMatrix;
          #ifdef USE_INSTANCING
            wm = modelMatrix * instanceMatrix;
          #endif
          vWPos = (wm * vec4(transformed, 1.0)).xyz;
          vWNor = normalize(mat3(wm) * objectNormal);
          ${veg ? 'vCls = landCls;' : ''}
        }`);
    sh.fragmentShader = sh.fragmentShader
      .replace('#include <common>', `#include <common>
        uniform float uWet; uniform float uSnow; uniform float uAutumn;
        ${veg ? 'uniform vec3 uAutumnGrass; uniform vec3 uAutumnWood; varying float vCls;' : ''}
        varying vec3 vWPos; varying vec3 vWNor;
        ${snowy ? NOISE : ''}${more?.declare ?? ''}`)
      .replace('#include <color_fragment>', `#include <color_fragment>
        {
          float wetF = ${wet.toFixed(3)}, cover = ${snow.toFixed(3)};
          ${veg ? `
          // land class: bare ground wets, grass and woods turn, water takes no snow
          if (vCls > 0.5 && vCls < 1.5) diffuseColor.rgb = mix(diffuseColor.rgb, uAutumnGrass, uAutumn);
          if (vCls > 1.5 && vCls < 2.5) diffuseColor.rgb = mix(diffuseColor.rgb, uAutumnWood, uAutumn);
          if (vCls > 0.5) wetF = 1.0;
          if (vCls > 2.5) cover = 0.0;` : ''}
          diffuseColor.rgb *= mix(1.0, wetF, uWet);
          ${snowy ? `
          // snow: on faces pointing up, in patches (two octaves of noise), thinner on driven streets
          float up = smoothstep(0.45, 0.8, vWNor.y);
          float n = 0.6 * wNoise(vWPos.xz * 0.23) + 0.4 * wNoise(vWPos.xz * 1.9);
          float c = uSnow * up * smoothstep(0.75 - cover, 0.95 - cover, n);
          vec3 snowCol = ${slush ? 'mix(vec3(0.38, 0.39, 0.40), vec3(0.72, 0.74, 0.77), n)' : 'vec3(0.82, 0.85, 0.89)'};
          diffuseColor.rgb = mix(diffuseColor.rgb, snowCol, c);` : ''}
        }${more?.color ?? ''}`);
  };
  material.needsUpdate = true;
  return material;
}

// Tree crowns in autumn: a mix of what lines Prague's streets and parks, each tree at its own stage
// (the species and the stage from the tree's index, so the same tree looks the same every time).
// [share, colour of the turned leaves]
// (bright: the crowns are flat-shaded, their sides come out a good deal darker than these)
const SPECIES = [
  [0.32, ['#e6bd3a', '#efcb4a', '#d9ac2e']],            // small-leaved lime (Tilia): yellow
  [0.18, ['#f0a030', '#ebb33c', '#dc5a2a', '#c8442a']], // Norway maple: yellow, orange, some red
  [0.14, ['#bf7a32', '#b0692e', '#c98a3c']],            // horse chestnut: rusty brown, early
  [0.10, ['#cfa64c', '#bd9542']],                       // plane tree: yellow-brown, late
  [0.10, ['#a37838', '#b0843f']],                       // oak, hornbeam: brown
  [0.08, ['#e58c34', '#ec9e3a']],                       // birch, cherry: orange
  [0.08, ['#3f5a2e', '#465f34']],                       // conifers: stay green
];
const GREEN = new THREE.Color('#5d7a35');
const hash = (i, k) => { const x = Math.sin(i * 127.1 + k * 311.7) * 43758.5453; return x - Math.floor(x); };

// the crown colour of tree i: `summer` its own green (kept for the dry and wet weather)
export function crownColor(i, weather, summer, out = new THREE.Color()) {
  if (weather === 'snow') {
    // bare deciduous crowns read as a dark grey-brown haze of twigs; conifers stay dark green
    // (setHSL is in linear colour: l 0.08-0.13 shows as a mid-dark grey-brown)
    const conifer = hash(i, 1) > 1 - SPECIES[6][0];
    return conifer ? out.set('#3b5230') : out.setHSL(0.07 + hash(i, 2) * 0.03, 0.15 + hash(i, 3) * 0.1, 0.08 + hash(i, 4) * 0.05);
  }
  if (weather !== 'leaves') return out.copy(summer);
  let u = hash(i, 1), sp = SPECIES[SPECIES.length - 1];
  for (const s of SPECIES) { if (u < s[0]) { sp = s; break; } u -= s[0]; }
  const turned = new THREE.Color(sp[1][Math.floor(hash(i, 2) * sp[1].length)]);
  if (sp === SPECIES[6]) return out.copy(turned);
  // how far it has turned: most trees well on, some still green, a few nearly done
  const stage = Math.min(1, 0.35 + hash(i, 3) * 0.8);
  out.copy(GREEN).lerp(turned, stage);
  const hsl = {};
  out.getHSL(hsl);
  return out.setHSL(hsl.h, hsl.s, Math.min(0.9, hsl.l * (0.92 + hash(i, 4) * 0.25)));
}

// The share of the crown left on a tree in autumn (crowns thin as leaves fall): a scale factor
export function crownThinning(i, weather) {
  if (weather === 'snow') return 0.8;
  return weather === 'leaves' ? 0.86 + hash(i, 5) * 0.14 : 1;
}

// Fallen leaves: a texture of many small leaves (alpha cut out). crushed: the dark wet mash on the
// rails and in the tram's path.
const leafTex = {};
export function leafTexture(crushed = false) {
  const key = crushed ? 'crushed' : 'fresh';
  if (leafTex[key]) return leafTex[key];
  const S = 256, cv = document.createElement('canvas');
  cv.width = cv.height = S;
  const c = cv.getContext('2d');
  let seed = crushed ? 7 : 3;
  const r = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
  const fresh = ['#c9a227', '#d98a1c', '#b8901f', '#c0441e', '#9a5a26', '#a8692e', '#d6b335', '#86552c'];
  const mush = ['#4a3418', '#5a3e1c', '#3e2c16', '#6b4a22', '#523a1e'];
  const pal = crushed ? mush : fresh;
  const n = crushed ? 260 : 420;
  for (let i = 0; i < n; i++) {
    // denser towards the middle, so a patch fades out at its edge
    const a = r() * Math.PI * 2, d = Math.sqrt(r()) * S * 0.46 * (0.4 + 0.6 * r());
    const x = S / 2 + Math.cos(a) * d, y = S / 2 + Math.sin(a) * d;
    const len = (crushed ? 9 : 11) + r() * 9, w = len * (0.45 + r() * 0.25);
    c.save();
    c.translate(x, y);
    c.rotate(r() * Math.PI * 2);
    c.fillStyle = pal[Math.floor(r() * pal.length)];
    c.globalAlpha = crushed ? 0.75 : 1;
    c.beginPath();
    if (crushed) c.ellipse(0, 0, len * 0.6, w * 0.6, 0, 0, Math.PI * 2); // shapeless
    else { c.moveTo(-len / 2, 0); c.quadraticCurveTo(0, -w, len / 2, 0); c.quadraticCurveTo(0, w, -len / 2, 0); } // a leaf
    c.fill();
    if (!crushed && r() < 0.6) { // the midrib
      c.strokeStyle = 'rgba(80,50,20,0.5)'; c.lineWidth = 0.8;
      c.beginPath(); c.moveTo(-len / 2, 0); c.lineTo(len / 2, 0); c.stroke();
    }
    c.restore();
  }
  const t = new THREE.CanvasTexture(cv);
  t.colorSpace = THREE.SRGBColorSpace;
  t.anisotropy = 4;
  t.userData.shared = true; // (the world's leaves and the game's crushed ones: models.js disposeModel)
  leafTex[key] = t;
  return t;
}

// sRGB colour ratio (dry → wet, as the old weather colours were written) as a linear factor
export const wetFactor = (dryHex, wetHex) => new THREE.Color(wetHex).r / new THREE.Color(dryHex).r;

// ------------------------------------------------------------------ the sky, the light and the precipitation
// (src/main.js's until #421.) The world is built once (in the loading step 'world'); the weather only sets the sky, the
// light, the precipitation and the materials' state (above): instant, so it could change during a shift.
const SKY = {
  dry: { sky: '#b9cfe0', fog: [180, 950], sun: 1.6, hemi: 1.6 },
  rain: { sky: '#8e99a3', fog: [90, 520], sun: 0.55, hemi: 1.25 },
  leaves: { sky: '#a9b2b5', fog: [120, 700], sun: 0.9, hemi: 1.35 },
  snow: { sky: '#c3c9cf', fog: [70, 480], sun: 0.6, hemi: 1.45 },
};
export const FAR_MARGIN = 1.02; // (the far plane a little past the fog's end: a face crossing it is wholly fogged there)

// The page's sky (scene.background, the fog's colour), its two lights and the rain and the snow round the camera
export class Sky {
  constructor({ scene, camera, sky, sun, hemi }) {
    Object.assign(this, { scene, camera, sky, sun, hemi });
    this.rain = makeRain();
    this.snow = makeSnow();
    scene.add(this.rain, this.snow);
    this.day = { sun: sun.color.clone(), hemi: hemi.color.clone(), from: sun.position.clone(), rain: this.rain.material.color.clone(), snow: this.snow.material.color.clone() };
  }

  // w: the weather (SKY's keys); world: the built world, whose materials take it (src/world.js setWeather)
  apply(w, world) {
    const cfg = SKY[w], { scene, camera } = this;
    this.now = w; // (a note's and the log's: what is drawn; what lies on the rail is the run's own, src/rail.js)
    [scene.fog.near, scene.fog.far] = cfg.fog;
    // nothing past the fog's end is seen: the far plane there (1600 m before, half the triangles looking along the
    // track at Spojovací lay past 950 m, #610)
    camera.far = cfg.fog[1] * FAR_MARGIN;
    camera.updateProjectionMatrix();
    LANDMARK_UNIFORMS.uLandmarkFar.value = cfg.fog[1] * LANDMARK_STRETCH; // (the landmarks' lighter haze, src/landmarks.js)
    this.shine(null);
    this.rain.visible = w === 'rain';
    this.snow.visible = w === 'snow';
    world.userData.setWeather(w);
  }

  // The light of an hour over the weather's own (#1557): `light` as src/sun.js lightAt gives it, null the full day's, each
  // part a share of the weather's; `from`: the way the sun shines from (its length does not matter), else the day's
  shine(light, from = null) {
    const cfg = SKY[this.now ?? 'dry'], day = this.day, at = (c, v) => c.setRGB(...v, THREE.SRGBColorSpace);
    this.sky.set(cfg.sky);
    HILL.set(HILL_DAY);
    if (light) {
      const dry = new THREE.Color(SKY.dry.sky).getRGB({}, THREE.SRGBColorSpace), share = [light.sky[0] / dry.r, light.sky[1] / dry.g, light.sky[2] / dry.b];
      for (const c of [this.sky, HILL]) { const o = c.getRGB({}, THREE.SRGBColorSpace); at(c, [o.r * share[0], o.g * share[1], o.b * share[2]]); }
    }
    this.scene.fog.color.copy(this.sky);
    this.sun.intensity = cfg.sun * (light?.sun ?? 1);
    this.hemi.intensity = cfg.hemi * (light?.hemi ?? 1);
    if (light) { at(this.sun.color, light.sunColour); at(this.hemi.color, light.hemiColour); } else { this.sun.color.copy(day.sun); this.hemi.color.copy(day.hemi); }
    this.sun.position.copy(from ?? day.from);
    // (the drops and the flakes shine by the sky's light, no less than the lamps' of a street)
    for (const k of ['rain', 'snow']) this[k].material.color.copy(day[k]).multiplyScalar(Math.max(0.3, light?.hemi ?? 1));
  }

  // each frame: the rain, then the snow (dt: s; t: the page's time, s)
  update(dt, t) {
    updateRain(this.rain, this.camera, dt);
    updateSnow(this.snow, this.camera, dt, t);
  }
}

// snowflakes: points drifting down (~1 m/s) and sideways around the camera
function makeSnow() {
  const n = 4000, pos = new Float32Array(n * 3);
  for (let i = 0; i < n; i++) pos.set([(Math.random() - 0.5) * 60, Math.random() * 25, (Math.random() - 0.5) * 60], i * 3);
  const g = new THREE.BufferGeometry();
  g.setAttribute('position', new THREE.BufferAttribute(pos, 3));
  const m = new THREE.Points(g, new THREE.PointsMaterial({ color: 0xf4f6f8, size: 0.07, transparent: true, opacity: 0.9 }));
  m.frustumCulled = false;
  m.visible = false;
  return m;
}

function updateSnow(snow, camera, dt, t) {
  if (!snow.visible) return;
  const pos = snow.geometry.attributes.position.array;
  for (let i = 0; i < pos.length; i += 3) {
    pos[i + 1] -= (0.8 + (i % 7) * 0.08) * dt;
    pos[i] += Math.sin(t * 0.7 + i) * 0.3 * dt;
    if (pos[i + 1] < -3) pos[i + 1] += 25;
  }
  snow.geometry.attributes.position.needsUpdate = true;
  snow.position.set(camera.position.x, camera.position.y - 10, camera.position.z);
}

function makeRain() {
  const n = 2500;
  const pos = new Float32Array(n * 6);
  for (let i = 0; i < n; i++) {
    const x = (Math.random() - 0.5) * 70, y = Math.random() * 30, z = (Math.random() - 0.5) * 70;
    pos.set([x, y, z, x + 0.05, y + 0.6, z], i * 6);
  }
  const g = new THREE.BufferGeometry();
  g.setAttribute('position', new THREE.BufferAttribute(pos, 3));
  const m = new THREE.LineSegments(g, new THREE.LineBasicMaterial({ color: 0xc8d2dc, transparent: true, opacity: 0.45 }));
  m.frustumCulled = false;
  m.visible = false;
  return m;
}

function updateRain(rain, camera, dt) {
  if (!rain.visible) return;
  const pos = rain.geometry.attributes.position.array;
  for (let i = 0; i < pos.length; i += 6) {
    pos[i + 1] -= 14 * dt;
    pos[i + 4] -= 14 * dt;
    if (pos[i + 1] < -3) { pos[i + 1] += 30; pos[i + 4] += 30; }
  }
  rain.geometry.attributes.position.needsUpdate = true;
  rain.position.set(camera.position.x, camera.position.y - 12, camera.position.z);
}

// ------------------------------------------------------------------ outdoor temperature
// Real hourly temperature in Prague for today (Open-Meteo, no key, sampled once per hour and
// interpolated by the timetable clock), or a fixed season. Fetched once in the background (fetchForecast: the page,
// once it has loaded).
let pragueHourly = null;
export function fetchForecast() {
  fetch('https://api.open-meteo.com/v1/forecast?latitude=50.08&longitude=14.42&hourly=temperature_2m&forecast_days=2&timezone=Europe%2FPrague')
    .then((r) => r.json()).then((j) => { pragueHourly = j.hourly?.temperature_2m || null; }).catch(() => { /* offline: seasonal fallback */ });
}
export function outdoorTemperature(mode) {
  const fixed = { winter: -6, autumn: 8, summer: 29 }[mode];
  if (fixed !== undefined) return (clock) => fixed + 2 * Math.sin(((clock / 3600 - 9) / 24) * 2 * Math.PI);
  return (clock) => {
    const h = clock / 3600;
    if (pragueHourly) {
      const i = Math.max(0, Math.min(pragueHourly.length - 2, Math.floor(h)));
      return pragueHourly[i] + (pragueHourly[i + 1] - pragueHourly[i]) * Math.min(1, Math.max(0, h - i));
    }
    // no network: a plausible day for the season, coolest at 5 h, warmest at 15 h
    const month = new Date().getMonth(), mean = [0, 1, 5, 10, 15, 18, 20, 20, 15, 10, 5, 1][month];
    return mean + 4 * Math.sin(((h - 9) / 24) * 2 * Math.PI);
  };
}
