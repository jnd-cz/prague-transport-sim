// SPDX-License-Identifier: AGPL-3.0-or-later
// Passenger information (#1572). One byte per physical dot, rows from the top.
// Keep the optics identical on individual signs and the city fleet's batched surfaces.
import * as THREE from 'three';

export const OPTICS = /* glsl */ `
  // Pitch is measured in drawing-buffer pixels: render scale, mirrors, FOV and
  // foreshortening all matter. Crossfade to the disc's integrated area before aliasing.
  vec3 diode(vec2 cell, float footprint, float bitValue, float coverage, float kind, float night) {
    bool green = kind == 1.0, white = kind == 3.0;
    vec3 lamp = green ? vec3(0.57, 0.81, 0.075) : white ? vec3(1., 0.985, 0.82)
      : kind == 2.0 ? vec3(1., 0.47, 0.036) : vec3(1., 0.375, 0.012);
    float radius = green ? 0.444 : white ? 0.356 : 0.369;
    float area = 3.141593 * radius * radius;
    float detail = 1.0 - smoothstep(0.32, 0.76, footprint);
    float d = length(fract(cell) - 0.5);
    float aa = clamp(0.53 * footprint, 0.012, 0.39);
    float lens = 1.0 - smoothstep(radius - aa, radius + aa, d);
    float onLight = mix(area * coverage, bitValue * lens, detail);
    float housing = mix(area, lens, detail);
    vec3 back = mix(vec3(0.008, 0.010, 0.012), vec3(0.001), night);
    vec3 unlit = green ? vec3(0.028, 0.039, 0.014) : vec3(0.024, 0.022, 0.019);
    vec3 face = back + unlit * housing * (1.0 - 0.92 * night);
    // Yellow-green discs reflect daylight. The amber and white units have bright
    // cores and weaker spill inside the glass, with no lights in the scene graph.
    float drive = green ? mix(1.12, 0.67, night) : mix(1.72, 1.04, night);
    float spill = green ? 0.0 : 0.044 * coverage;
    return face + lamp * (drive * onLight + spill);
  }
`;

export function matrixTexture(tex) {
  tex.format = THREE.RedFormat;
  tex.unpackAlignment = 1;
  tex.magFilter = THREE.LinearFilter;
  tex.minFilter = THREE.LinearMipmapLinearFilter;
  tex.generateMipmaps = true;
  tex.needsUpdate = true;
  return tex;
}

// Existing T3 card geometry and the platform board both use conventional UVs.
// The map stays on the material for the game's normal disposal and opacity handling.
export function matrixMaterial({ width, height, family, rim = 0, rounding = 0 }) {
  const data = new Uint8Array(width * height);
  const map = matrixTexture(new THREE.DataTexture(data, width, height));
  const m = new THREE.MeshBasicMaterial({ map, polygonOffset: true, polygonOffsetFactor: -1 });
  const night = { value: 0 };
  const kind = { bustec: 0, buse: 1, em: 2, pid: 3 }[family];
  if (kind === undefined) throw new RangeError('matrix family ' + family);
  m.customProgramCacheKey = () => 'matrix-surface-v2';
  m.onBeforeCompile = (sh) => {
    sh.uniforms.dotNight = night;
    sh.uniforms.dotStyle = { value: new THREE.Vector4(kind, rim, rounding, 0) };
    // Fade to the final mip's integrated light over the last 12 m before
    // the stop furniture changes level. Measure in view space, mirrors too.
    sh.vertexShader = sh.vertexShader
      .replace('#include <common>', '#include <common>\nvarying float dotFar;')
      .replace('#include <begin_vertex>', '#include <begin_vertex>\ndotFar = smoothstep(48., 60., length(modelViewMatrix[3].xyz));');
    sh.fragmentShader = sh.fragmentShader
      .replace('#include <common>', '#include <common>\n' + OPTICS + '\nuniform vec4 dotStyle; uniform float dotNight; varying float dotFar;')
      .replace('#include <map_fragment>', /* glsl */ `
        vec2 dims = vec2(textureSize(map, 0));
        vec2 uvDot = vec2(vMapUv.x, 1.0-vMapUv.y);
        vec2 qDot = abs(uvDot - 0.5) - 0.5 + dotStyle.z;
        float edgeDot = length(max(qDot, 0.)) + min(max(qDot.x,qDot.y),0.) - dotStyle.z;
        vec2 coord = (uvDot - dotStyle.y) * dims / (1.0 - 2.0 * dotStyle.y);
        float fp = max(length(dFdx(coord)), length(dFdy(coord)));
        float meanDot = texture2D(map, coord/dims).r;
        if (dotStyle.x == 3. && dotFar > 0.) {
          meanDot = mix(meanDot, textureLod(map, vec2(0.5), 8.).r, dotFar);
          fp = max(fp, dotFar);
        }
        float dotValue = texelFetch(map, ivec2(clamp(floor(coord), vec2(0.), dims-1.)), 0).r;
        vec3 emitted = diode(coord, fp, dotValue, meanDot, dotStyle.x, dotNight);
        if (edgeDot > 0.) discard;
        diffuseColor.rgb = edgeDot > -dotStyle.y ? vec3(0.012) : emitted;
      `);
  };
  m.userData.setMatrix = (mask) => {
    if (mask.length !== data.length) throw new RangeError('matrix dimensions');
    let i = 0;
    while (i < data.length && mask[i] === data[i]) i++;
    if (i === data.length) return false;
    data.set(mask); map.needsUpdate = true;
    return true;
  };
  m.userData.setNight = (n) => { night.value = n; };
  return m;
}

export function matrixSurface(opts) {
  const m = matrixMaterial(opts);
  const mesh = new THREE.Mesh(new THREE.PlaneGeometry(opts.w, opts.h), m);
  mesh.name = 'passenger display ' + opts.family;
  Object.assign(mesh.userData, m.userData, {
    releaseMatrix() { mesh.geometry.dispose(); m.map.dispose(); m.dispose(); },
  });
  return mesh;
}
