// SPDX-License-Identifier: AGPL-3.0-or-later
// Warm the lighting programs without loading lamp or bridge geometry.
import * as THREE from 'three';
import { weatherize } from './weather.js';

export const GLOW = 0xffb060; // the light on the maintainer's night photos: warm, sodium's

// one material for all: a shining face keeps its own colour whatever the paint, and gives light by uLit (0 day, 1 night)
const uLit = { value: 0 };
export { uLit as lampLevel }; // The bridge trusses follow the same dusk transition.
let material = null;
export function lampMaterial() {
  if (material) return material;
  material = new THREE.MeshLambertMaterial({ vertexColors: true });
  material.onBeforeCompile = (s) => {
    s.uniforms.uLit = uLit;
    s.uniforms.uGlow = { value: new THREE.Color(GLOW) };
    s.vertexShader = s.vertexShader.replace('#include <common>', '#include <common>\nattribute float lit;\nvarying float vLit;')
      .replace('#include <color_vertex>', '#include <color_vertex>\nvLit = lit;\nif (lit > 0.1) vColor.rgb = color.rgb;');
    s.fragmentShader = s.fragmentShader.replace('#include <common>', '#include <common>\nuniform float uLit;\nuniform vec3 uGlow;\nvarying float vLit;')
      .replace('#include <emissivemap_fragment>', '#include <emissivemap_fragment>\ntotalEmissiveRadiance += uLit * (vLit > 0.9 ? uGlow * 1.6 : vLit > 0.5 ? vec3(1.25, 0.72, 0.09) : vLit > 0.1 ? vec3(0.9, 1.0, 1.25) : vec3(0.0));');
  };
  material.customProgramCacheKey = () => 'street-lamps';
  return material;
}

// One material for all tiles. The lamp field already tracks dusk. The fourth vertex byte here
// represents reflected light on each surface, so there is no renderer light per bay or roundel.
// City startup samples both render targets, even when the first tile has
// no bridge. The lamp body uses per-instance colours, the railings do not.
export function bridgeSamples(geometry, deck) {
  const lamp = new THREE.InstancedMesh(geometry, lampMaterial(), 1);
  lamp.setColorAt(0, new THREE.Color());
  return [lamp, new THREE.InstancedMesh(geometry, deck, 1), new THREE.Mesh(geometry, trussMaterial())];
}

let truss = null;
export function trussMaterial() {
  if (truss) return truss;
  const m = weatherize(new THREE.MeshLambertMaterial({ vertexColors: true, side: THREE.DoubleSide }),
    { wet: 0.81, snow: 0.48 });
  const base = m.onBeforeCompile.bind(m), key = m.customProgramCacheKey.bind(m);
  m.customProgramCacheKey = () => `${key()}-truss`;
  m.onBeforeCompile = (sh, renderer) => {
    base(sh, renderer);
    sh.uniforms.uTruss = uLit;
    sh.vertexShader = sh.vertexShader
      .replace('#include <common>', '#include <common>\nattribute float lit; varying float vWash;')
      .replace('#include <color_vertex>', '#include <color_vertex>\nvWash = lit;');
    sh.fragmentShader = sh.fragmentShader
      .replace('#include <common>', '#include <common>\nuniform float uTruss; varying float vWash;')
      .replace('#include <emissivemap_fragment>', `#include <emissivemap_fragment>
        totalEmissiveRadiance += uTruss * vWash * vec3(0.82, 0.97, 1.12) * (vec3(0.07) + 2.7 * diffuseColor.rgb);`);
  };
  return (truss = m);
}
