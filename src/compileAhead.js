// SPDX-License-Identifier: AGPL-3.0-or-later
// The scene's programs compiled before its first frame (#1315): three's compile, then a wait while the driver links them
// (KHR_parallel_shader_compile), at most `most` ms. Not renderer.compileAsync: it polls each material's program in a
// timer, and a material disposed meanwhile (a tile dropped as the window settles) has none there: its TypeError was
// thrown in the timer, past the caller's try, and the promise never settled, so the shift never started (line 23 in
// rain, seeds 1 and 2, the second pack's compare, #1188). A program not there is taken as done.
// `targets`: where the scene is drawn, null the canvas. A render target has programs of its own (three keys them by the
// output's colour space and tone mapping): the city's mirror (#908). All are asked for before the wait.
// `samples`: a group outside the scene, a mesh for each material still to come into it (the walkers' bodies, each made at
// its first walker; what a tile further on brings), compiled in the scene's light. The wait is over three's own list of
// programs, so one dropped meanwhile is not waited for.
export async function compileAhead(renderer, scene, camera, most = 5000, targets = [null], samples = null) {
  const before = renderer.getRenderTarget();
  try {
    for (const target of targets) {
      renderer.setRenderTarget(target);
      renderer.compile(scene, camera);
      if (samples) renderer.compile(samples, camera, scene);
    }
  } catch (e) { console.warn('the programs not compiled ahead', e); return; } finally { renderer.setRenderTarget(before); }
  const t0 = performance.now(), waits = (p) => { try { return !p.isReady(); } catch { return false; } };
  for (;;) {
    const left = renderer.info.programs.filter(waits).length;
    if (!left) return;
    if (performance.now() - t0 > most) { console.warn(`compiled ahead: ${left} programs not ready after ${most} ms`); return; }
    await new Promise((r) => setTimeout(r, 10));
  }
}
