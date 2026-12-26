// SPDX-License-Identifier: AGPL-3.0-or-later
// What the overlays opened over a drive share (#1469): the full route map (src/hud.js, F2) and the controls' help
// (src/controlsHelp.js, F1). Whether an open one stops the game is one option of the game, `opts.overlaysPause` (true
// unless a mode says false: a real-time ride or one with other players goes on under it), read here for both.
const $ = (id) => document.getElementById(id);

// Hold the game under an overlay: { held (whether it stands), release() (as it was before) }. set(on) pauses it: the
// city's page sends that to its simulation (`hud.setPause`, src/cityDrive.js; not where another ride has begun under the
// overlay since: `game`), the line game sets it here.
export function holdGame(game, set = (on) => { game.paused = on; }) {
  if (game.opts.overlaysPause === false) return { held: false, release() {} };
  const was = game.paused;
  set(true, game);
  return { held: true, release() { set(was, game); } };
}

// whether one may open: a ride is on, and no menu, result card, feedback form, inspect mode or other overlay is over it
export const overlayFree = (game) => !!game && !game.finished && $('menu').classList.contains('hidden') && $('results').classList.contains('hidden')
  && !$('rpBox')?.classList.contains('show') && !document.body.classList.contains('inspect') && !document.querySelector('dialog[open]');
