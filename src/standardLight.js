// SPDX-License-Identifier: AGPL-3.0-or-later
// The game's light on the standard materials (people, shelters, benches, the detailed T3, rails) as three.js r160 drew
// it (#1006). Since then three.js reflects the sky's light (HemisphereLight) on them as a shine (r188), adds the light
// scattered many times in a rough surface (r181) and takes the reflected part off the diffuse one (r186). The game's
// colours were chosen on the older light, and it has no environment map, so the shaders' pieces are put back before the
// first program compiles: a sun's highlight and the diffuse light, nothing else. It is also the cheaper shader.
// A piece not found is an error on the console, and tools/test_standard_light.py fails: read the new version's
// lights_physical_pars_fragment then. A bridge, not for good: the colours are to be tuned for three.js's own light, then
// this file goes (the maintainer, 2026-12-22; #734).
import * as THREE from 'three';

export const PIECES = [
  // the direct light: no energy added for the rough surfaces, no part taken off the diffuse light
  ['lights_physical_pars_fragment', 'irradiance * specularBRDF * material.multiScatteringCompensation;', 'irradiance * specularBRDF;'],
  ['lights_physical_pars_fragment', 'irradiance * diffuseBRDF * ( 1.0 - F );', 'irradiance * diffuseBRDF;'],
  // the sky's light: diffuse alone, all of it
  ['lights_physical_pars_fragment', 'irradiance * BRDF_Lambert( material.diffuseContribution ) * ( 1.0 - singleScattering - multiScattering );',
    'irradiance * BRDF_Lambert( material.diffuseContribution );'],
  // and no shine of it (what an environment map gives stays)
  ['lights_fragment_begin', 'vec3 radiance = getIndirectLightRadiance( reflect( - geometryViewDir, radianceNormal ), radianceNormal, material.roughness );',
    'vec3 radiance = vec3( 0.0 );'],
  ['lights_fragment_end', '#if defined( RE_IndirectSpecular )', '#if defined( RE_IndirectSpecular ) && defined( USE_ENVMAP )'],
];

// the pieces put into `chunks` (three.js's ShaderChunk); those not found are returned
export function olderLight(chunks) {
  const lost = [];
  for (const [chunk, from, to] of PIECES) {
    if (chunks[chunk]?.split(from).length === 2) chunks[chunk] = chunks[chunk].replace(from, () => to);
    else lost.push(`${chunk}: ${from}`);
  }
  return lost;
}

export const lost = olderLight(THREE.ShaderChunk);
if (lost.length) console.error('three.js\'s standard light has changed (src/standardLight.js)', lost);
