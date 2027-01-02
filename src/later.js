// SPDX-License-Identifier: AGPL-3.0-or-later
// The parts of three.js the game fetches after its start, with a limit (#1590): a script that never came left the start
// waiting for good. A page cannot ask for a script again under the same address, the browser keeps the one on its way, so
// past `patience.code` s the wait ends with an error and the loss is noted (src/patient.js). What needed the script goes on
// without it, as when it is refused, and either way the player is told what is missing (src/missing.js).
import { patience, note } from './patient.js';
import { missing, came } from './missing.js';

export function within(promise, file) {
  let clock = null;
  const limit = new Promise((_, lose) => { clock = setTimeout(() => { const why = `no answer for ${patience.code} s`; note(file, why, 1); lose(new Error(`${file}: ${why}`)); }, 1000 * patience.code); });
  return Promise.race([promise, limit]).catch((e) => { missing(file); throw e; }).finally(() => clearTimeout(clock));
}

// A pack of the game's code that is asked for after the start (the host's page only, tools/pack_code.py writes the calls,
// #1682): with the same limit, said to be missing when it does not come, and no more once it is there after all
export function packIn(promise, file) {
  promise.then(() => came(file), () => {});
  return within(promise, file);
}

export const gltfLoader = async () => (await within(import('three/addons/loaders/GLTFLoader.js'), 'GLTFLoader.js')).GLTFLoader;
export const geometryUtils = () => within(import('three/addons/utils/BufferGeometryUtils.js'), 'BufferGeometryUtils.js');
export const skeletonUtils = () => within(import('three/addons/utils/SkeletonUtils.js'), 'SkeletonUtils.js');
