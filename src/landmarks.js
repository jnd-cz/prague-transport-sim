// SPDX-License-Identifier: AGPL-3.0-or-later
// Landmarks past the fog (#610): the small things far away are hidden, the largest buildings on higher ground kept, so
// that they are seen as landmarks, as in the real city (maintainer, #610).
// The camera draws to the fog's end (src/weather.js Sky.apply); a landmark is drawn beyond it, in a lighter haze that
// ends LANDMARK_STRETCH times farther. Its own meshes in the world (src/buildings.js buildLod2) take that haze near the
// camera, and a copy of its triangles is drawn first, in a pass of its own from just inside the far plane to the
// haze's end; the world is then drawn over it. A hill in front of a landmark past the fog's end is drawn in the sky's
// colour, as all the ground there, and covers the landmark's foot.
import * as THREE from 'three';

// which buildings (src/buildings.js buildLod2): LANDMARK_TALL m and higher (line 17: 45 buildings of 2080 over 12 m,
// 37: 15 of 1276, 9: 40 of 4784; 2026-11-15), or LANDMARK_HIGH m and higher standing LANDMARK_RISE m or more over
// the line's typical ground, the median of the ground along its route (17: +12 at Barrandov, 9: +61, Řepy's panel
// blocks at 355 m; 37: none)
export const LANDMARK_TALL = 40, LANDMARK_HIGH = 30, LANDMARK_RISE = 60;
// the landmarks' haze ends this many times farther than the fog: 7.6 km in dry weather. At 5 (4.75 km) St Vitus, 3.8 km
// down Seifertova from Lipanská, stood 90 % in the haze; the maintainer's photo from there shows it clearly, about half
// (#715, 2026-12-06: "I would make the haze less strong"); at 8 it stands 49 % in it
export const LANDMARK_STRETCH = 8;
export const LANDMARK_UNIFORMS = { uLandmarkFar: { value: 950 * LANDMARK_STRETCH } };
// The city's hills past the far plane (src/cityLandmarks.js silhouette; the maintainer, #715, 2026-12-06: drawn "so it
// looks more natural, not like floating in the air"): the fog's colour at the far plane, as the world's ground there,
// then HILL's tone faded in over HILL_IN of the far plane's distance, as much as the landmarks' haze lets it (HILL_K at
// most), so that a landmark stands on a hill as hazy as itself.
export const HILL_DAY = '#5d6a5b';
export const HILL = new THREE.Color(HILL_DAY); // (by day; src/weather.js Sky.shine darkens it with the sky)
const HILL_K = 0.55, HILL_IN = 0.6;

// a material's fog made the landmarks' haze: from the fog's start to LANDMARK_UNIFORMS' end
export function landmarkHaze(material) {
  // (the key asked each time: a weatherized material's changes when the snow comes or goes, src/weather.js)
  const prev = material.onBeforeCompile, key = material.customProgramCacheKey.bind(material);
  material.onBeforeCompile = (sh, r) => {
    prev.call(material, sh, r);
    Object.assign(sh.uniforms, LANDMARK_UNIFORMS);
    sh.fragmentShader = sh.fragmentShader
      .replace('#include <common>', '#include <common>\nuniform float uLandmarkFar;')
      .replace('#include <fog_fragment>', `#ifdef USE_FOG
        gl_FragColor.rgb = mix(gl_FragColor.rgb, fogColor, smoothstep(fogNear, uLandmarkFar, vFogDepth));
      #endif`);
  };
  material.customProgramCacheKey = () => `${key()}|landmark`;
  return material;
}

// the mean linear colour of a canvas texture (a facade tile): the copy past the far plane has no texture
const means = new Map();
export function textureMean(tex) {
  if (!tex?.image?.getContext) return 1;
  if (means.has(tex)) return means.get(tex);
  const { width: w, height: h } = tex.image, d = tex.image.getContext('2d').getImageData(0, 0, w, h).data;
  let sum = 0;
  const lin = Array.from({ length: 256 }, (_, v) => { const c = v / 255; return c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4; });
  for (let i = 0; i < d.length; i += 4) for (let k = 0; k < 3; k++) sum += lin[d[i + k]];
  const m = sum / (w * h * 3);
  means.set(tex, m);
  return m;
}

// The pass past the far plane: every landmark's triangles (position, normal, colour), its own lights following the
// world's. The line's landmarks are one mesh (pos, nor, col); the city's (src/cityLandmarks.js) come as `geoms`, a
// geometry a square, so the frustum leaves out what lies behind the camera or past the haze's end. `occluders`, the
// city's silhouette, are its hills (HILL): a hill hides the landmark behind it.
export class Landmarks {
  constructor(pos, nor, col, lights, list = [], geoms = null, occluders = []) {
    this.list = list; // [x, y, height, base] of each landmark building
    this.scene = new THREE.Scene();
    this.camera = new THREE.PerspectiveCamera();
    this.lights = lights.map((l) => { const c = l.clone(); this.scene.add(c); return [l, c]; });
    if (!geoms) {
      const g = new THREE.BufferGeometry();
      g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3));
      g.setAttribute('normal', new THREE.Float32BufferAttribute(nor, 3));
      g.setAttribute('color', new THREE.Float32BufferAttribute(col, 3));
      geoms = [g];
    }
    const mat = new THREE.MeshLambertMaterial({ vertexColors: true, side: THREE.DoubleSide });
    mat.customProgramCacheKey = () => 'landmark-far';
    landmarkHaze(mat);
    this.triangles = 0;
    for (const g of geoms) {
      g.computeBoundingSphere();
      const m = new THREE.Mesh(g, mat);
      m.matrixAutoUpdate = false;
      this.scene.add(m);
      this.triangles += (g.index ? g.index.count : g.attributes.position.count) / 3;
    }
    this.meshes = geoms.length;
    this.hill = { uWorldFar: { value: 1000 }, uHill: { value: HILL } };
    this.hide = new THREE.MeshBasicMaterial({ side: THREE.DoubleSide });
    this.hide.onBeforeCompile = (sh) => {
      Object.assign(sh.uniforms, LANDMARK_UNIFORMS, this.hill);
      sh.fragmentShader = sh.fragmentShader
        .replace('#include <common>', '#include <common>\nuniform float uLandmarkFar;\nuniform float uWorldFar;\nuniform vec3 uHill;')
        .replace('#include <fog_fragment>', `#ifdef USE_FOG
          float lift = smoothstep(uWorldFar, uWorldFar * ${(1 + HILL_IN).toFixed(2)}, vFogDepth)
            * (1.0 - smoothstep(fogNear, uLandmarkFar, vFogDepth));
          gl_FragColor.rgb = mix(fogColor, uHill, ${HILL_K.toFixed(2)} * lift);
        #endif`);
    };
    this.hide.customProgramCacheKey = () => 'landmark-hill';
    for (const g of occluders) {
      g.computeBoundingSphere();
      const m = new THREE.Mesh(g, this.hide);
      m.matrixAutoUpdate = false;
      this.scene.add(m);
    }
    this.occluders = occluders.length;
  }

  // the sky and the landmarks past camera.far; the caller then draws the world without clearing the colour
  render(renderer, scene, camera) {
    for (const [l, c] of this.lights) { c.color.copy(l.color); c.intensity = l.intensity; c.position.copy(l.position); if (l.groundColor) c.groundColor.copy(l.groundColor); }
    const cam = this.camera;
    cam.fov = camera.fov; cam.aspect = camera.aspect; cam.zoom = camera.zoom;
    cam.near = camera.far * 0.97; cam.far = LANDMARK_UNIFORMS.uLandmarkFar.value;
    cam.updateProjectionMatrix();
    camera.updateMatrixWorld(); // (drawn before the world's own render updates it)
    camera.matrixWorld.decompose(cam.position, cam.quaternion, cam.scale);
    this.scene.background = scene.background;
    this.scene.fog = scene.fog;
    this.hill.uWorldFar.value = camera.far;
    renderer.render(this.scene, cam);
  }
}
