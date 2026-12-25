// SPDX-License-Identifier: AGPL-3.0-or-later
// One place where every lit material's program takes more code (#1557): the street lamps' light (src/nightLight.js), which
// roads, trams, people, fronts and trees read alike. Some sixty places make a lit material and fifteen of them write
// code of their own into it (src/weather.js, src/people.js ...); each keeps doing so as three.js has it, by
// `onBeforeCompile` and `customProgramCacheKey`, and what is added here comes after it, where a program is made while it
// is asked for. By day nothing is added and the programs are the same as without this file.
// Loaded first of all by src/main.js: a material made before it with code of its own would miss it.
import * as THREE from 'three';

let more = null; // { key(material), patch(shader, material) }
export const addsCode = () => more;
export function addCode(code) { more = code; }

const suffix = (m) => (more ? `|${more.key(m)}` : '');
function plain(shader) { more?.patch(shader, this); }
function plainKey() { return String(this._code?.own ?? '') + suffix(this); }
for (const C of [THREE.MeshLambertMaterial, THREE.MeshPhongMaterial, THREE.MeshStandardMaterial]) {
  Object.defineProperties(C.prototype, {
    onBeforeCompile: { configurable: true, get() { return this._code ?? plain; }, set(own) {
      this._code = function (shader, renderer) { own.call(this, shader, renderer); more?.patch(shader, this); };
      this._code.own = own; // (its text is the program's key where the material names none, as three.js does)
    } },
    customProgramCacheKey: { configurable: true, get() { return this._codeKey ?? plainKey; }, set(own) { this._codeKey = function () { return own.call(this) + suffix(this); }; } },
  });
}
