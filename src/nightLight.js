// SPDX-License-Identifier: AGPL-3.0-or-later
// The light the street lamps throw at night (#1089), a trial behind ?gfx=night: no light source of the renderer's, whose
// cost grows with every lamp and every pixel, but one picture of the light on the ground round the camera, 512 x 512 for
// SPAN m, drawn from above with a soft disc a lamp and a long one for the driven tram's headlights. Every lit material
// reads it once a pixel at its own place: roads, trams, people, fronts and trees under a lamp are lit by it, and the cost
// is the same for one lamp or for three hundred.
//
// The picture's red, green and blue are the light; its fourth value is the light's red times the ground's height under the
// lamp, so that a pixel knows how high it stands over the ground the light falls on: nothing above a lamp's head is lit by
// it, nor the river under a bridge.
import * as THREE from 'three';

const SIZE = 512, SPAN = 384, FADE = 0.42;                    // texels, m; the share of the span the light fades out from
export const NIGHT = { sky: 0x171823, hemi: 0.42, sun: 0.10 }; // the sky over a lit city, and what light it leaves
const BEAM = { length: 45, near: 1.1, spread: 0.13, power: 1.5, colour: 0xfff0d0 }; // the headlights: dipped, m
const LIT = 0.28; // the share of the windows with a light on: an evening's guess, no source counts them
const uniforms = { uStreetMap: { value: null }, uStreetAt: { value: new THREE.Vector4() } };

const VERT = `attribute vec4 at; attribute vec4 light; attribute vec4 way;
  uniform vec3 uAt; varying vec2 vQ; varying vec4 vL; varying float vH; varying float vG;
  void main() {
    // (a lamp: a square of 3.2 of its heights each way; the beam: a strip ahead of its lamps)
    vec2 side = vec2(-way.y, way.x), q = way.z > 0.0 ? way.xy * (position.y * 0.5 + 0.5) * way.z + side * position.x * way.w : position.xy * at.w * 3.2;
    vQ = way.z > 0.0 ? vec2((position.y * 0.5 + 0.5) * way.z, position.x * way.w) : position.xy * 3.2;
    vL = light; vH = way.z; vG = at.z - uAt.z;
    gl_Position = vec4((at.xy + q - uAt.xy) / ${(SPAN / 2).toFixed(1)}, 0.0, 1.0);
  }`;
const FRAG = `varying vec2 vQ; varying vec4 vL; varying float vH; varying float vG;
  void main() {
    float e;
    if (vH > 0.0) { // the beam: brightest some metres ahead, wider and weaker outwards
      float w = ${BEAM.near} + vQ.x * ${BEAM.spread};
      e = exp(-vQ.y * vQ.y / (w * w)) * smoothstep(0.0, 5.0, vQ.x) * pow(1.0 - vQ.x / vH, 1.5);
    } else { // a lamp over level ground: the cosine over the distance squared, 1 at its foot, to nothing at the edge
      float r = dot(vQ, vQ);
      e = pow(1.0 + r, -1.5) * smoothstep(3.2, 2.2, sqrt(r));
    }
    vec3 c = vL.rgb * vL.a * e;
    gl_FragColor = vec4(c, c.r * vG);
  }`;

// no light on the street any more: a field drawn by day after one by night
export const dark = () => { uniforms.uStreetMap.value = null; return null; };

export class NightLight {
  constructor(most = 512) {
    this.target = new THREE.WebGLRenderTarget(SIZE, SIZE, { type: THREE.HalfFloatType, depthBuffer: false, generateMipmaps: false });
    uniforms.uStreetMap.value = this.target.texture;
    const g = this.geometry = new THREE.InstancedBufferGeometry();
    g.setAttribute('position', new THREE.BufferAttribute(new Float32Array([-1, -1, 0, 1, -1, 0, 1, 1, 0, -1, 1, 0]), 3));
    g.setIndex([0, 1, 2, 0, 2, 3]);
    for (const k of ['at', 'light', 'way']) g.setAttribute(k, new THREE.InstancedBufferAttribute(new Float32Array(most * 4), 4));
    this.uAt = { value: new THREE.Vector3() };
    const mesh = new THREE.Mesh(g, new THREE.ShaderMaterial({ vertexShader: VERT, fragmentShader: FRAG, uniforms: { uAt: this.uAt }, depthTest: false, depthWrite: false, side: THREE.DoubleSide,
      transparent: true, blending: THREE.CustomBlending, blendEquation: THREE.AddEquation, blendSrc: THREE.OneFactor, blendDst: THREE.OneFactor }));
    mesh.frustumCulled = false;
    this.scene = new THREE.Scene();
    this.scene.add(mesh);
    this.camera = new THREE.Camera();
    Object.assign(this, { most, n: 0, beam: null, stale: true, seen: 0, patched: 0, draws: 0 });
  }

  // the lamps round the camera: [x, z, the ground's height, the lamp's height over it, colour, power] each
  set(lamps) {
    const { at, light } = this.geometry.attributes, way = this.geometry.attributes.way, c = new THREE.Color();
    this.n = Math.min(lamps.length, this.most - 1);
    for (let i = 0; i < this.n; i++) {
      const [x, z, g, h, colour, power] = lamps[i];
      at.setXYZW(i, x, z, g, h); c.set(colour); light.setXYZW(i, c.r, c.g, c.b, power); way.setXYZW(i, 0, 0, 0, 0);
    }
    at.needsUpdate = light.needsUpdate = way.needsUpdate = true;
    this.stale = true;
  }

  // the driven tram's headlights: where they are (their height's ground `g`) and the way they point; null without a tram
  headlights(x, z, g, dx, dz) {
    const l = Math.hypot(dx, dz) || 1;
    this.beam = [x, z, g, dx / l, dz / l];
  }

  // before a frame's draw: the picture anew when the camera has moved 8 m or a tram's beam moves with it
  update(renderer, scene, camera, dusk = true) {
    if (dusk) this._sky(scene);
    if (this.seen++ % 30 === 0) this._patch(scene);
    const { x, y, z } = camera.position, A = uniforms.uStreetAt.value, step = SPAN / SIZE;
    if (!this.stale && !this.beam && Math.hypot(x - A.x, z - A.y) < 8) return;
    this.stale = false;
    A.set(Math.round(x / step) * step, Math.round(z / step) * step, 1 / SPAN, y);
    this.uAt.value.set(A.x, A.y, A.w);
    let n = this.n;
    if (this.beam) {
      const { at, light, way } = this.geometry.attributes, [bx, bz, g, dx, dz] = this.beam, c = new THREE.Color(BEAM.colour);
      at.setXYZW(n, bx, bz, g, 1); light.setXYZW(n, c.r, c.g, c.b, BEAM.power); way.setXYZW(n, dx, dz, BEAM.length, BEAM.length * BEAM.spread * 2.2 + BEAM.near);
      for (const a of [at, light, way]) { a.clearUpdateRanges(); a.addUpdateRange(n * 4, 4); a.needsUpdate = true; }
      n++;
    }
    this.geometry.instanceCount = n;
    const was = renderer.getRenderTarget(), clear = renderer.getClearColor(new THREE.Color()), alpha = renderer.getClearAlpha(), auto = renderer.autoClear;
    renderer.setRenderTarget(this.target);
    renderer.setClearColor(0, 0);
    renderer.autoClear = true;
    renderer.render(this.scene, this.camera);
    renderer.setRenderTarget(was);
    renderer.setClearColor(clear, alpha);
    renderer.autoClear = auto;
    this.draws++;
  }

  _sky(scene) {
    if (scene.background?.isColor) scene.background.set(NIGHT.sky);
    scene.fog?.color.set(NIGHT.sky);
    for (const o of scene.children) { if (o.isHemisphereLight) o.intensity = NIGHT.hemi; else if (o.isDirectionalLight) o.intensity = NIGHT.sun; }
  }

  // every lit material of the scene that does not read the picture yet does from now on (a trial's way: the game would
  // do it where it makes its materials)
  _patch(scene) {
    scene.traverse((o) => { if (o.material) for (const m of Array.isArray(o.material) ? o.material : [o.material]) if (!m.userData.night && (m.isMeshLambertMaterial || m.isMeshStandardMaterial || m.isMeshPhongMaterial)) { nightLit(m); this.patched++; } });
  }
}

// a front's windows: some of them lit, warm or paler, each the same every time (by its place in the texture's repeats and
// the house's own colour), the dark glass of the texture alone, its frames stay; from afar, where a window is under a pixel, their mean
const windows = ([x0, y0, x1, y1]) => `
        { vec2 cell = floor(vMapUv), q = vMapUv - cell, w = fwidth(vMapUv);
          vec3 house = floor(vColor.rgb * 61.0);
          float n = fract(sin(dot(cell, vec2(12.99, 78.23)) + dot(house, vec3(3.1, 7.7, 5.3))) * 43758.5453);
          float glass = step(${x0.toFixed(2)}, q.x) * step(q.x, ${x1.toFixed(2)}) * step(${y0.toFixed(2)}, q.y) * step(q.y, ${y1.toFixed(2)}) * step(n, ${LIT}) * (1.0 - smoothstep(0.25, 0.45, sampledDiffuseColor.g));
          glass = mix(glass, ${(LIT * (x1 - x0) * (y1 - y0)).toFixed(3)}, smoothstep(0.35, 0.9, max(w.x, w.y)));
          totalEmissiveRadiance += glass * mix(vec3(0.90, 0.52, 0.20), vec3(0.72, 0.62, 0.42), fract(n * 91.7)) * (0.35 + 0.55 * fract(n * 37.3)); }`;

export function nightLit(m) {
  m.userData.night = true;
  const lit = m.map && m.vertexColors && m.userData.window ? windows(m.userData.window) : '';
  const was = m.onBeforeCompile, own = Object.hasOwn(m, 'customProgramCacheKey') ? m.customProgramCacheKey : null;
  m.onBeforeCompile = function (sh, r) {
    was.call(this, sh, r);
    Object.assign(sh.uniforms, uniforms);
    sh.vertexShader = sh.vertexShader.replace('#include <common>', '#include <common>\nvarying vec3 vNightP;')
      .replace('#include <project_vertex>', `#include <project_vertex>
        { vec4 nightP = vec4(transformed, 1.0);
          #ifdef USE_BATCHING
            nightP = batchingMatrix * nightP;
          #endif
          #ifdef USE_INSTANCING
            nightP = instanceMatrix * nightP;
          #endif
          vNightP = (modelMatrix * nightP).xyz; }`);
    sh.fragmentShader = sh.fragmentShader.replace('#include <common>', '#include <common>\nuniform sampler2D uStreetMap; uniform vec4 uStreetAt; varying vec3 vNightP;')
      .replace('#include <emissivemap_fragment>', `#include <emissivemap_fragment>
        { vec2 nq = (vNightP.xz - uStreetAt.xy) * uStreetAt.z;
          float edge = 1.0 - smoothstep(${FADE.toFixed(2)}, 0.5, max(abs(nq.x), abs(nq.y)));
          vec4 nl = texture2D(uStreetMap, nq + 0.5);
          if (edge > 0.0 && nl.r > 0.0005) {
            float h = vNightP.y - (nl.a / nl.r + uStreetAt.w), up = inverseTransformDirection(normal, viewMatrix).y;
            totalEmissiveRadiance += diffuseColor.rgb * nl.rgb * (edge * smoothstep(-6.0, -2.5, h) * (1.0 - smoothstep(7.0, 14.0, h)) * (0.5 + 0.5 * up));
          } }${lit}`);
  };
  m.customProgramCacheKey = () => `night:${lit}:${own ? own.call(m) : was.toString()}`;
  m.needsUpdate = true;
  return m;
}
