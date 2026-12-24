// SPDX-License-Identifier: AGPL-3.0-or-later
// The scene's programs compiled before its first frame (#1315): three's compile, then a wait while the driver links them
// (KHR_parallel_shader_compile), at most `most` ms. Not renderer.compileAsync: it polls each material's program in a
// timer, and a material disposed meanwhile (a tile dropped as the window settles) has none there: its TypeError was
// thrown in the timer, past the caller's try, and the promise never settled, so the shift never started (line 23 in
// rain, seeds 1 and 2, the second pack's compare, #1188). A program not there is taken as done.
// `targets`: where the scene is drawn, null the canvas. A render target has programs of its own (three keys them by the
// output's colour space and tone mapping): the city's mirror (#908). All are asked for before the wait.
export async function compileAhead(renderer, scene, camera, most = 5000, targets = [null]) {
  const progs = new Set(), before = renderer.getRenderTarget();
  try {
    for (const target of targets) {
      renderer.setRenderTarget(target);
      const mats = renderer.compile(scene, camera);
      if (mats instanceof Set) for (const m of mats) { const p = renderer.properties.get(m).currentProgram; if (p) progs.add(p); }
    }
  } catch (e) { console.warn('the programs not compiled ahead', e); return; } finally { renderer.setRenderTarget(before); }
  const t0 = performance.now();
  for (;;) {
    for (const p of progs) try { if (p.isReady()) progs.delete(p); } catch { progs.delete(p); }
    if (!progs.size) return;
    if (performance.now() - t0 > most) { console.warn(`compiled ahead: ${progs.size} programs not ready after ${most} ms`); return; }
    await new Promise((r) => setTimeout(r, 10));
  }
}
