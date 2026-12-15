// SPDX-License-Identifier: AGPL-3.0-or-later
// The scene's programs compiled before its first frame (#1315): three's compile, then a wait while the driver links them
// (KHR_parallel_shader_compile), at most `most` ms. Not renderer.compileAsync: it polls each material's program in a
// timer, and a material disposed meanwhile (a tile dropped as the window settles) has none there: its TypeError was
// thrown in the timer, past the caller's try, and the promise never settled, so the shift never started (line 23 in
// rain, seeds 1 and 2, the second pack's compare, #1188). A program not there is taken as done.
export async function compileAhead(renderer, scene, camera, most = 5000) {
  let mats;
  try { mats = renderer.compile(scene, camera); } catch (e) { console.warn('the shift\'s programs not compiled ahead', e); return; }
  if (!(mats instanceof Set)) return;
  const t0 = performance.now();
  for (;;) {
    for (const m of mats) {
      const prog = renderer.properties.get(m).currentProgram;
      try { if (!prog || prog.isReady()) mats.delete(m); } catch { mats.delete(m); }
    }
    if (!mats.size) return;
    if (performance.now() - t0 > most) { console.warn(`the shift's programs: ${mats.size} not ready after ${most} ms`); return; }
    await new Promise((r) => setTimeout(r, 10));
  }
}
