// SPDX-License-Identifier: AGPL-3.0-or-later
// The screen kept on while a ride runs (#1605): a ride watched on the autopilot has no touch and no key, so a phone or a
// tablet went to sleep in the middle of it. Both pages say each frame whether a ride runs (`keepAwake`): not in the
// menu, on a pause or at the end. The browser lets the lock go by itself when the page is hidden and never gives it
// back, so it is asked for again as the page shows. WebKit grants it only within 5 s of a tap or a key, or where it has
// done so on this page before, and a ride's first frame may come later than that: so the first tap on the page, in the
// menu, asks for it and lets it go, and one refused in a ride is asked for again at the next tap or key. A browser without
// the Screen Wake Lock API, or one that refuses (a battery saver, a page not over https), keeps the system's own screen
// timeout: README.md says so.
const PAGE = typeof document !== 'undefined';

// can: the browser has the API; wanted: a ride runs; held: the screen is kept on now; taken: how many times so far;
// refused: why the last asking was refused, or null (window.awake: the tests and the console)
export const awake = { can: PAGE && 'wakeLock' in navigator, wanted: false, held: false, taken: 0, refused: null };
if (PAGE) window.awake = awake;

let lock = null, asking = false, again = false;

export function keepAwake(on) {
  if (on === awake.wanted) return;
  awake.wanted = on;
  if (on) void take(); else letGo();
}

function letGo() {
  const l = lock;
  lock = null;
  awake.held = false;
  l?.release().catch(() => {});
}

// (first: at a tap with no ride running, only to have been granted it once)
async function take(first = false) {
  if (!awake.can || !(awake.wanted || first) || lock || document.hidden) return;
  if (asking) { again = true; return; } // (shown again before the last asking was answered)
  asking = true;
  try {
    const l = lock = await navigator.wakeLock.request('screen');
    Object.assign(awake, { held: true, taken: awake.taken + 1, refused: null });
    l.addEventListener('release', () => { if (lock === l) { lock = null; awake.held = false; } });
    if (l.released) { lock = null; awake.held = false; } // (hidden while it was asked for)
  } catch (e) { awake.refused = e?.name || String(e); }
  asking = false;
  if (!awake.wanted) letGo(); // (paused meanwhile, or a first tap)
  else if (again) { again = false; void take(); }
}

if (PAGE) {
  document.addEventListener('visibilitychange', () => { if (!document.hidden) void take(); });
  // (a finger's tap counts from its end, not from its pointerdown; capture: the touch controls keep theirs to themselves)
  for (const e of ['pointerup', 'touchend', 'keydown']) addEventListener(e, () => { if (awake.wanted ? !lock : !awake.taken) void take(true); }, { capture: true, passive: true });
}
