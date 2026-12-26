// SPDX-License-Identifier: AGPL-3.0-or-later
// One place where every lit material's program takes more code (#1557): the street lamps' light (src/nightLight.js), which
// roads, trams, people, fronts and trees read alike. Some sixty places make a lit material and fifteen of them write
// code of their own into it (src/weather.js, src/people.js ...); each keeps doing so as three.js has it, by
// `onBeforeCompile` and `customProgramCacheKey`, and what is added here comes after it, where a program is made while it
// is asked for. By day nothing is added and the programs are the same as without this file.
// Loaded by src/main.js before all that makes a material: one made before it with code of its own would miss it.
import * as THREE from 'three';

// `only`: the materials that take the code so far, null for all. Asked of each, for three.js looks a material's program up
// anew whenever what it draws on changes from the page to the mirror and back: with the code on for all at once, all in
// sight took their new programs in one frame of each, 0.28 s twice (#1557).
let more = null, only = null; // { key(material), patch(shader, material) }; a Set
export const addsCode = () => more;
export function addCode(code, some = null) { more = code; only = some; }
const its = (m) => (more && (!only || only.has(m)) ? more : null);

// every lit material with a program so far, those out of the scene just now among them (a stop's passengers, a tile's
// objects), so that they can take the code too
const met = new WeakSet(), refs = [];
export const litMaterials = () => refs.map((r) => r.deref()).filter(Boolean);
function meet(m) { if (!met.has(m)) { met.add(m); refs.push(new WeakRef(m)); } }

const suffix = (m) => { const code = its(m); return code ? `|${code.key(m)}` : ''; };
function plain(shader) { meet(this); its(this)?.patch(shader, this); }
function plainKey() { return String(this._code?.own ?? '') + suffix(this); }
for (const C of [THREE.MeshLambertMaterial, THREE.MeshPhongMaterial, THREE.MeshStandardMaterial]) {
  Object.defineProperties(C.prototype, {
    onBeforeCompile: { configurable: true, get() { return this._code ?? plain; }, set(own) {
      this._code = function (shader, renderer) { meet(this); own.call(this, shader, renderer); its(this)?.patch(shader, this); };
      this._code.own = own; // (its text is the program's key where the material names none, as three.js does)
    } },
    customProgramCacheKey: { configurable: true, get() { return this._codeKey ?? plainKey; }, set(own) { this._codeKey = function () { return own.call(this) + suffix(this); }; } },
  });
}
