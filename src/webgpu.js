// SPDX-License-Identifier: AGPL-3.0-or-later
// Whether this browser could draw with WebGPU here (#1539, step 1), for the reports alone: the game draws with WebGL.
// Asked once a page, a moment after its load's end (src/perf.js pulse; not with gfx=nolog), and waited for by nothing:
// a report sent before the answer says that it was asked for. No device is made. Kept of the answer is what a renderer
// here would need, no identifier.
const FEATURES = ['timestamp-query',   // the GPU's own time per pass, as the reports have it for WebGL
  'indirect-first-instance'];          // draws the GPU decides itself, each with its own instances
const LIMITS = ['maxTextureDimension2D', // the card and sign atlases
  'maxBufferSize', 'maxStorageBufferBindingSize']; // a tile's geometry and its instances in one buffer

// state: 'later' (not asked yet), 'asked', 'none' (the browser has no WebGPU, or `secure` false: not on this
// address), 'no adapter' (it has it, not for this graphics chip), 'failed' (`why`) or 'yes'
let facts = { state: 'later' }, asked = null;
export const webgpuFacts = () => ({ ...facts });

export function askWebGPU() { return (asked ||= ask()); }

async function ask() {
  const gpu = navigator.gpu, t0 = performance.now(), ms = () => Math.round(performance.now() - t0);
  if (!gpu) { facts = { state: 'none', secure: isSecureContext }; return; }
  facts = { state: 'asked' };
  try {
    // (the full level first, then the one for older chips, which a browser without it answers as the first)
    let level = 'core', a = await gpu.requestAdapter();
    if (!a) { a = await gpu.requestAdapter({ featureLevel: 'compatibility' }); level = 'compatibility'; }
    if (!a) { facts = { state: 'no adapter', ms: ms() }; return; }
    const i = a.info || {}, limits = {};
    for (const k of LIMITS) limits[k] = a.limits?.[k] ?? null;
    facts = { state: 'yes', level, vendor: i.vendor || null, architecture: i.architecture || null,
      software: !!(i.isFallbackAdapter ?? a.isFallbackAdapter), features: FEATURES.filter((f) => a.features?.has(f)), limits, ms: ms() };
  } catch (e) { facts = { state: 'failed', why: String(e?.message || e).slice(0, 200), ms: ms() }; }
}
