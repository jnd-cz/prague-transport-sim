// SPDX-License-Identifier: AGPL-3.0-or-later
// What the game goes on without (#1590): never a silent gap (the maintainer, 2026-12-28). A file that was lost for good, all
// its tries over (src/patient.js), is named in the menu, the pause panel and the end screen with a Reload button, and once
// in a ride under way, for as long as it is missing. src/loading.js says so of each of its files; the far ground and the
// landmarks it asks for again until they come (early), any other file the next time it is needed. A file the start cannot do
// without stops the page with its own words, over these.
import { t } from './i18n.js';
import { playerLine } from './deployState.js';

const gone = new Set(); // the addresses of the files that are missing (`sounds:` and a pack's id for a sound pack's; a script's name, src/later.js)
if (typeof window !== 'undefined') window.missingParts = gone; // (for the tests)
let show = null;

// what the player would miss of a file, `miss.*` in src/i18n.js; a file in no row by its name
const PARTS = [[/tiles\/far\.bin/, 'far'], [/tiles\/landmarks\.bin/, 'landmarks'], [/assets\/t3/, 'tram'], [/assets\/(people|passengers)\//, 'people'],
  [/assets\/cars\//, 'cars'], [/assets\/furniture\//, 'furniture'], [/^(GLTFLoader|BufferGeometryUtils|SkeletonUtils)\.js/, 'models'], [/^sounds:/, 'sounds'], [/^pack-\w+\.js/, 'code']];
const nameOf = (url) => { const p = PARTS.find(([re]) => re.test(url)); return p ? t(`miss.${p[1]}`) : t('miss.file', { file: url.split('?')[0].split('/').pop() }); };
const text = () => t('miss.line', { what: [...new Set([...gone].map(nameOf))].join(', ') });

export function missing(url) {
  if (gone.has(url)) return;
  gone.add(url);
  show ??= playerLine('missNote', (el) => {
    el.hidden = !gone.size;
    if (!gone.size) return;
    el.children[0].textContent = text();
    el.children[1].textContent = t('srv.reload');
  });
  show();
  (window.game ?? window.ride?.game)?.msg?.(text(), 'warn', 12);
}

export function came(url) { if (gone.delete(url)) show(); }
