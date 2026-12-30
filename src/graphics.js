// SPDX-License-Identifier: AGPL-3.0-or-later
// The page's hold on the graphics card (#1605): its renderer made, or why not in a player's words; the renderer released
// as the page is left; the graphics context lost under a ride. Both pages and the city's review mode make theirs here.
//
// Out of graphics memory, after a reset of the card or in a long time in the background the browser takes the WebGL
// context away. The world cannot be drawn again on this page even when the browser gives the context back: its geometry
// is no longer kept in JS once uploaded (src/world.js uploadWorld, src/groundDraw.js), and three.js, which asks for the
// context back by itself, failed on every upload then, four times a second behind the card. So a loss ends the page's
// drawing and the ride's clock for good (`graphics.lost`, read first in every frame), and the card over the page offers
// a reload that keeps the ride's place, as the page gives it (`onLost`).
import * as THREE from 'three';
import { t } from './i18n.js';
import { noteError, failNote } from './report.js';

// lost, restored: when the context was lost and given back (ms on the page's clock), or null (window.graphics: the tests)
export const graphics = { lost: null, restored: null };
window.graphics = graphics;

// The page's part in a loss: stop what the frames do not (the ride paused, its sound), and what the reload brings back:
// { say (a sentence for the card, or null), url (the address to load, or null: this one) }
let page = () => null;
export function onLost(f) { page = f; }

export function makeRenderer(canvas, options) {
  let renderer;
  try { renderer = new THREE.WebGLRenderer({ canvas, ...options }); } catch (e) {
    // (no WebGL 2 at all: what to try; anything else three.js stops at keeps its own message)
    if (canvas.getContext('webgl2')) throw e;
    throw Object.assign(new Error(e.message, { cause: e }), { player: { say: t('gl.none'), tries: [t('gl.tryAccel'), t('gl.tryUpdate'), t('gl.tryOther')] } });
  }
  // Leaving the page (another line from the menu, a reload, a link): the graphics memory goes back at once instead of
  // whenever the browser collects the old page, and a page the browser kept for Back (its back/forward cache) loads
  // afresh rather than resuming without it (#350). Not on a hidden tab: that is visibilitychange, and the world stays.
  let leaving = false;
  addEventListener('pagehide', () => {
    leaving = true;
    try { renderer.dispose(); renderer.forceContextLoss(); } catch { /* (already lost) */ }
  });
  addEventListener('pageshow', (e) => { if (e.persisted) location.reload(); });
  canvas.addEventListener('webglcontextlost', (e) => {
    e.preventDefault();
    if (leaving || graphics.lost !== null) return; // (our own release above, not the browser's)
    graphics.lost = performance.now();
    let way = null;
    try { way = page(); } catch (err) { console.warn('the lost ride not kept', err); }
    noteError('contextlost', 'WebGL context lost');
    card(way);
  });
  canvas.addEventListener('webglcontextrestored', () => { graphics.restored = performance.now(); });
  return renderer;
}

// over everything of the page: a loading screen, the menu or a run's end may stand there or come after it
function card(way) {
  const over = document.createElement('div'), box = document.createElement('div');
  over.id = 'glLost';
  over.className = 'overlay';
  over.style.zIndex = 90;
  box.className = 'card';
  const add = (tag, text) => { const el = document.createElement(tag); el.textContent = text; box.append(el); return el; };
  add('h1', t('gl.lost'));
  add('p', t('gl.lostWhy'));
  if (way?.say) add('p', way.say).id = 'glKept';
  add('p', t('gl.lostAgain')).className = 'dim';
  const b = add('button', t('gl.reload'));
  b.id = 'glReload';
  b.className = 'primary';
  b.style.marginRight = '10px';
  b.onclick = () => { if (way?.url) location.href = way.url; else location.reload(); };
  failNote('contextlost', box);
  over.append(box);
  document.body.append(over);
  b.focus();
}
