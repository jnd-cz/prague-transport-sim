// SPDX-License-Identifier: AGPL-3.0-or-later
// A thing that stands where it was put: its matrices made once. Where the groups above it have no matrix of their own to
// make each frame (matrixAutoUpdate off: the city's scene, world and sign groups, #908), the scene's walk passes it with
// a look at a flag; under one that has, three.js multiplies its world matrix again every frame all the same.
// Its place set before this, in a parent at the world's origin.
export function settle(obj) {
  obj.updateMatrixWorld(true);
  obj.traverse((o) => { o.matrixAutoUpdate = false; });
  return obj;
}
// a group at the world's origin that never moves
export function still(group) { group.matrixAutoUpdate = false; return group; }
