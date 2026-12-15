// SPDX-License-Identifier: AGPL-3.0-or-later
// Dev helper (not part of the game): a shift started from the menu, as the player starts it. src/main.js start()
// is async (it awaits the classic model and the figure font before it makes the game, since #383), so a bench
// waits for the new game: one read straight after the click is the previous game, or none (#400).
export async function startShift({ timeout = 30 } = {}) {
  const before = window.game;
  document.getElementById('btnStart').click();
  const t0 = performance.now();
  // (and shown: the menu hidden, as the shift's start ends. The game is made before it, then the shift's programs are
  // compiled and its first frame drawn under the loading screen, #1315; a key sent before then was not heard: the
  // controls hear none while the menu shows, tools/test_frame_rate.py's chase view)
  while (window.game === before || !window.game || !document.getElementById('menu').classList.contains('hidden')) {
    if (performance.now() - t0 > timeout * 1000) throw new Error(`the shift did not start within ${timeout} s`);
    await new Promise((r) => setTimeout(r, 20));
  }
  return window.game;
}
