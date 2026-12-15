// SPDX-License-Identifier: AGPL-3.0-or-later
// Opt-in local traffic study. The studio server exposes this module at /src/cars.js.
import * as T from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { Cars as StockCars, CAR_FILES as original, loadCars as loadOriginal } from '/src/cars.js?original';
import { prototypes } from '/src/carTypes.js';

export const CAR_FILES = [...original, ...prototypes.map(t => 'tools/rtr/models/' + t.id + '.glb')];

export async function loadCars(responses) {
  const loader = new GLTFLoader();
  const stock = await loadOriginal(responses.slice(0, original.length));
  const models = await Promise.all(prototypes.map(async (t, i) => {
    const r = responses[i + original.length];
    if (!r?.ok) throw new Error(t.id + ' missing');
    return (await loader.parseAsync(await r.arrayBuffer(), '')).scene;
  }));
  return { stock, models };
}

// One batch per visible surface, regardless of the number of copies. These are rigid
// models with baked wheels and lamps. The stock fleet keeps its original animation and LOD.
function surface(m) {
  const g = m.geometry.clone(), source = m.material;
  const mat = new T.MeshLambertMaterial({ map: source.map, alphaTest: source.alphaTest, side: source.side });
  const fade = new T.InstancedBufferAttribute(new Float32Array(128), 1);
  g.setAttribute('instanceFade', fade);
  mat.onBeforeCompile = shader => {
    shader.vertexShader = 'attribute float instanceFade; varying float opacityRTR;\n' + shader.vertexShader
      .replace('#include <begin_vertex>', '#include <begin_vertex>\nopacityRTR = instanceFade;');
    shader.fragmentShader = 'varying float opacityRTR;\n' + shader.fragmentShader
      .replace('#include <clipping_planes_fragment>', '#include <clipping_planes_fragment>\n'
        + 'if (fract(dot(floor(gl_FragCoord.xy),vec2(.75487766,.56984029))) >= opacityRTR) discard;');
  };
  const b = new T.InstancedMesh(g, mat, fade.count);
  b.visible = b.frustumCulled = false;
  b.count = 0;
  if (source.name === 'paint') b.setColorAt(0, new T.Color());
  return b;
}

export class Cars extends StockCars {
  constructor(scene, assets) {
    super(scene, assets.stock);
    this.rtr = new Map();
    prototypes.forEach((type, i) => {
      const meshes = [];
      assets.models[i].traverse(m => {
        if (m.isMesh) {
          const b = surface(m);
          this.group.add(b);
          meshes.push(b);
        }
      });
      this.rtr.set(type.id, meshes);
    });
  }

  _box(m, key, n, parked) {
    const count = this.recs.length;
    super._box(m, key, n, parked);
    if (this.recs.length === count || !m.userData.type.textured) return;
    // Use the stock +X transform, interpolated pose, colour and visibility. Consume this
    // record before the normal renderer assigns animated parts or a Czech plate.
    const r = this.recs.pop();
    for (const b of this.rtr.get(r.type.id)) {
      if (b.count === b.instanceMatrix.count) continue;
      b.setMatrixAt(b.count, r.m);
      if (b.instanceColor && r.paint) b.setColorAt(b.count, r.paint);
      b.geometry.attributes.instanceFade.setX(b.count++, r.alpha);
    }
  }

  sync(...args) {
    for (const parts of this.rtr.values()) for (const b of parts) b.count = 0;
    super.sync(...args);
    let count = 0;
    for (const parts of this.rtr.values()) {
      count += parts[0].count;
      for (const b of parts) {
        b.visible = b.count > 0;
        if (!b.visible) continue;
        for (const a of [b.instanceMatrix, b.instanceColor, b.geometry.attributes.instanceFade]) {
          if (!a) continue;
          a.clearUpdateRanges();
          a.addUpdateRange(0, b.count * a.itemSize);
          a.needsUpdate = true;
        }
      }
    }
    this.stats.textured = count;
    this.stats.cars += count;
  }
}
