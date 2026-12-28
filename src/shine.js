// SPDX-License-Identifier: AGPL-3.0-or-later
// Faces that give light of their own after dark, in models built in code (#1557): the lamps' luminaires and light ropes
// (src/lampModels.js), a shelter's strips under its ribs, a stop's sign and clock and their letters (src/stopModels.js).
// A vertex says how it shines in `lit`, the colour's fourth byte, which src/solids.js leaves free; how far all of them are
// up is one number for the page, `uLit`, 0 by day to 1, set with the street lamps (src/lampModels.js LampField.shine).
// It is light to look at; what falls on the street is src/nightLight.js's. Fetched with the first model that shines.
import * as THREE from 'three';
import { Solid } from './solids.js';

export const uLit = { value: 0 };

export class ShineSolid extends Solid {
  constructor() { super(); this.lit = []; this.shines = 0; }

  vertex(p, n) { this.lit.push(this.shines); return super.vertex(p, n); }

  // the faces `draw` adds shine as `how` says (1 to 255, the material's to read)
  shine(how, draw) { this.shines = how; draw(); this.shines = 0; return this; }

  geometry(name) {
    const g = super.geometry(name), C = g.attributes.color.data;
    for (let i = 0; i < this.lit.length; i++) C.array[i * 4 + 3] = this.lit[i];
    g.setAttribute('lit', new THREE.InterleavedBufferAttribute(C, 1, 3, true));
    return g;
  }
}

// a lit material whose faces give `glow` besides, a vec3 in the program's words: `vLit` the vertex's `lit` (0 to 1), `uLit`
// the page's, `diffuseColor.rgb` the face's own colour
export function shining(material, name, glow) {
  material.onBeforeCompile = (s) => {
    s.uniforms.uLit = uLit;
    s.vertexShader = s.vertexShader.replace('#include <common>', '#include <common>\nattribute float lit;\nvarying float vLit;')
      .replace('#include <color_vertex>', '#include <color_vertex>\nvLit = lit;');
    s.fragmentShader = s.fragmentShader.replace('#include <common>', '#include <common>\nuniform float uLit;\nvarying float vLit;')
      .replace('#include <emissivemap_fragment>', `#include <emissivemap_fragment>\ntotalEmissiveRadiance += ${glow};`);
  };
  material.customProgramCacheKey = () => name;
  return material;
}
