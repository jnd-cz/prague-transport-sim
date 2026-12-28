// SPDX-License-Identifier: AGPL-3.0-or-later
// What the game had to start without (#1590): never a silent gap (the maintainer, 2026-12-28). A file that was lost at the
// start is asked for again and put in during the ride (src/loading.js Loader.early); while it is missing after that, the
// menu, the pause panel and the end screen name it with a Reload button, and a ride under way says it once.
import { t } from './i18n.js';
import { playerLine } from './deployState.js';

const gone = new Set(); // what is missing: 'far' (data/tiles/far.bin), 'landmarks' (data/tiles/landmarks.bin): `miss.*` in src/i18n.js
if (typeof window !== 'undefined') window.missingParts = gone; // (for the tests)
let show = null;

const text = () => t('miss.line', { what: [...gone].map((k) => t(`miss.${k}`)).join(', ') });

export function missing(what) {
  if (gone.has(what)) return;
  gone.add(what);
  show ??= playerLine('missNote', (el) => {
    el.hidden = !gone.size;
    if (!gone.size) return;
    el.children[0].textContent = text();
    el.children[1].textContent = t('srv.reload');
  });
  show();
  (window.game ?? window.ride?.game)?.msg?.(text(), 'warn', 12);
}

export function came(what) { if (gone.delete(what)) show(); }
