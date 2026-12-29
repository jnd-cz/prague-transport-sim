// SPDX-License-Identifier: AGPL-3.0-or-later
// The light the street lamps and the driven tram's headlights throw after dark (#1089, #1557): no light source of the
// renderer's, whose cost grows with every lamp and every pixel, but one picture of the light on the ground round the
// camera, 512 x 512 for SPAN m, drawn from above with a soft disc a lamp. Every lit material reads it once a pixel at its
// own place (src/litMaterials.js): roads, trams, people, fronts and trees under a lamp are lit by it, and the cost is the
// same for one lamp or for three hundred. The headlights are a formula in the same code, for they move with every frame.
//
// The picture's red, green and blue are the light; its fourth value is the light's red times the ground's height under the
// lamp, so that a pixel knows how high it stands over the ground the light falls on: nothing above a lamp's head is lit by
// it, nor the river under a bridge.
import * as THREE from 'three';
import './litMaterials.js';

const SIZE = 512, SPAN = 384, FADE = 0.42;                    // texels, m; the share of the span the light fades out from
const BEAM = { length: 45, high: 90, near: 1.1, spread: 0.13, power: 1.5, colour: 0xfff0d0 }; // the headlights: dipped and full, m
const LIT = 0.28; // the share of the windows with a light on: an evening's guess, no source counts them
// uStreetOn: how far the lamps are up, 0 to 1 (at 0 a program with this code draws what one without it does);
// uStreetAt: the picture's middle x, z, 1 / SPAN and the height its fourth value counts from; uBeam: the headlights' x, z
// and way; uBeamAt: their ground's height, reach and power
const uniforms = { uStreetMap: { value: null }, uStreetAt: { value: new THREE.Vector4() }, uStreetOn: { value: 0 },
  uBeam: { value: new THREE.Vector4(0, 0, 1, 0) }, uBeamAt: { value: new THREE.Vector3(0, 1, 0) }, uBeamColour: { value: new THREE.Color(BEAM.colour) } };

const VERT = `attribute vec4 at; attribute vec4 light;
  uniform vec3 uAt; varying vec2 vQ; varying vec4 vL; varying float vG;
  void main() { // (a square of 3.2 of the lamp's heights each way)
    vQ = position.xy * 3.2; vL = light; vG = at.z - uAt.z;
    gl_Position = vec4((at.xy + vQ * at.w - uAt.xy) / ${(SPAN / 2).toFixed(1)}, 0.0, 1.0);
  }`;
const FRAG = `varying vec2 vQ; varying vec4 vL; varying float vG;
  void main() { // over level ground the cosine over the distance squared, 1 at the lamp's foot, to nothing at the edge
    float r = dot(vQ, vQ);
    vec3 c = vL.rgb * vL.a * pow(1.0 + r, -1.5) * smoothstep(3.2, 2.2, sqrt(r));
    gl_FragColor = vec4(c, c.r * vG);
  }`;

export const streetLight = (level) => { uniforms.uStreetOn.value = level; if (!level) uniforms.uBeamAt.value.z = 0; };

// the driven tram's headlights: where they are, their ground's height `g`, the way they point; `on`: 0 off, 1 dipped, 2
// full; `share`: how much of them the dusk leaves to be seen, 0 to 1
export function headlights(x, z, g, dx, dz, on = 1, share = 1) {
  const l = Math.hypot(dx, dz) || 1;
  uniforms.uBeam.value.set(x, z, dx / l, dz / l);
  uniforms.uBeamAt.value.set(g, on > 1 ? BEAM.high : BEAM.length, on ? BEAM.power * share : 0);
}

export class NightLight {
  constructor(most = 512) {
    this.target = new THREE.WebGLRenderTarget(SIZE, SIZE, { type: THREE.HalfFloatType, depthBuffer: false, generateMipmaps: false });
    uniforms.uStreetMap.value = this.target.texture;
    const g = this.geometry = new THREE.InstancedBufferGeometry();
    g.setAttribute('position', new THREE.BufferAttribute(new Float32Array([-1, -1, 0, 1, -1, 0, 1, 1, 0, -1, 1, 0]), 3));
    g.setIndex([0, 1, 2, 0, 2, 3]);
    for (const k of ['at', 'light']) g.setAttribute(k, new THREE.InstancedBufferAttribute(new Float32Array(most * 4), 4));
    this.uAt = { value: new THREE.Vector3() };
    const mesh = new THREE.Mesh(g, new THREE.ShaderMaterial({ vertexShader: VERT, fragmentShader: FRAG, uniforms: { uAt: this.uAt }, depthTest: false, depthWrite: false, side: THREE.DoubleSide,
      transparent: true, blending: THREE.CustomBlending, blendEquation: THREE.AddEquation, blendSrc: THREE.OneFactor, blendDst: THREE.OneFactor }));
    mesh.frustumCulled = false;
    this.scene = new THREE.Scene();
    this.scene.add(mesh);
    this.camera = new THREE.Camera();
    Object.assign(this, { most, stale: true, draws: 0 });
  }

  // the lamps round the camera: [x, z, the ground's height, the lamp's height over it, colour, power] each
  set(lamps) {
    const { at, light } = this.geometry.attributes, c = new THREE.Color(), n = Math.min(lamps.length, this.most);
    for (let i = 0; i < n; i++) {
      const [x, z, g, h, colour, power] = lamps[i];
      at.setXYZW(i, x, z, g, h); c.set(colour); light.setXYZW(i, c.r, c.g, c.b, power);
    }
    at.needsUpdate = light.needsUpdate = true;
    this.geometry.instanceCount = n;
    this.stale = true;
  }

  // drawn once with no lamp in it, ahead of the first that burns: its program is there then
  rehearse(renderer, camera) { this.set([[camera.position.x, camera.position.z, 0, 1, 0, 0]]); this.update(renderer, camera); }

  // before a frame's draw: the picture anew when the lamps have changed or the camera has moved 8 m
  update(renderer, camera) {
    const { x, y, z } = camera.position, A = uniforms.uStreetAt.value, step = SPAN / SIZE;
    if (!this.stale && Math.hypot(x - A.x, z - A.y) < 8) return;
    this.stale = false;
    A.set(Math.round(x / step) * step, Math.round(z / step) * step, 1 / SPAN, y);
    this.uAt.value.set(A.x, A.y, A.w);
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
}

// a front's windows: some of them lit, warm or paler, each the same every time (by its place in the texture's repeats and
// the house's own colour), the dark glass of the texture alone, its frames stay; from afar, where a window is under a pixel, their mean
const windows = ([x0, y0, x1, y1]) => `
          { vec2 cell = floor(vMapUv), q = vMapUv - cell, w = fwidth(vMapUv);
            vec3 house = floor(vColor.rgb * 61.0);
            float n = fract(sin(dot(cell, vec2(12.99, 78.23)) + dot(house, vec3(3.1, 7.7, 5.3))) * 43758.5453);
            float glass = step(${x0.toFixed(2)}, q.x) * step(q.x, ${x1.toFixed(2)}) * step(${y0.toFixed(2)}, q.y) * step(q.y, ${y1.toFixed(2)}) * step(n, ${LIT}) * (1.0 - smoothstep(0.25, 0.45, sampledDiffuseColor.g));
            glass = mix(glass, ${(LIT * (x1 - x0) * (y1 - y0)).toFixed(3)}, smoothstep(0.35, 0.9, max(w.x, w.y)));
            totalEmissiveRadiance += uStreetOn * glass * mix(vec3(0.90, 0.52, 0.20), vec3(0.72, 0.62, 0.42), fract(n * 91.7)) * (0.35 + 0.55 * fract(n * 37.3)); }`;
const windowOf = (m) => (m.map && m.vertexColors && m.userData.window ? m.userData.window : null);

// what src/litMaterials.js adds to a lit material's program for a ride that comes into the dark
export const NIGHT_CODE = {
  key: (m) => `night${windowOf(m) ?? ''}`,
  patch(sh, m) {
    if (sh.uniforms.uStreetMap) return; // (a material whose own code calls an earlier one's: src/landmarks.js landmarkHaze)
    Object.assign(sh.uniforms, uniforms);
    const at = windowOf(m);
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
    sh.fragmentShader = sh.fragmentShader.replace('#include <common>', `#include <common>
        uniform sampler2D uStreetMap; uniform vec4 uStreetAt; uniform float uStreetOn; uniform vec4 uBeam; uniform vec3 uBeamAt; uniform vec3 uBeamColour;
        varying vec3 vNightP;
        float nightHigh(float h) { return smoothstep(-6.0, -2.5, h) * (1.0 - smoothstep(7.0, 14.0, h)); }`)
      .replace('#include <emissivemap_fragment>', `#include <emissivemap_fragment>
        if (uStreetOn > 0.0 || uBeamAt.z > 0.0) {
          vec3 street = vec3(0.0), nn = inverseTransformDirection(normal, viewMatrix);
          vec2 nq = (vNightP.xz - uStreetAt.xy) * uStreetAt.z;
          float edge = 1.0 - smoothstep(${FADE.toFixed(2)}, 0.5, max(abs(nq.x), abs(nq.y)));
          if (edge > 0.0) {
            vec4 nl = texture2D(uStreetMap, nq + 0.5);
            if (nl.r > 0.0005) street = nl.rgb * (uStreetOn * edge * nightHigh(vNightP.y - (nl.a / nl.r + uStreetAt.w)) * (0.5 + 0.5 * nn.y));
          }
          // the headlights: brightest some metres ahead, wider and weaker outwards, on the road and on what faces them
          vec2 nb = vNightP.xz - uBeam.xy;
          float along = dot(nb, uBeam.zw);
          if (uBeamAt.z > 0.0 && along > 0.0 && along < uBeamAt.y) {
            float across = dot(nb, vec2(-uBeam.w, uBeam.z)), w = ${BEAM.near.toFixed(2)} + along * ${BEAM.spread.toFixed(2)};
            street += uBeamColour * (uBeamAt.z * exp(-across * across / (w * w)) * smoothstep(0.0, 5.0, along) * pow(1.0 - along / uBeamAt.y, 1.5)
              * nightHigh((vNightP.y - uBeamAt.x) * 2.0) * max(nn.y, clamp(-dot(nn.xz, uBeam.zw), 0.0, 1.0)));
          }
          totalEmissiveRadiance += diffuseColor.rgb * street;${at ? windows(at) : ''}
        }`);
  },
};
