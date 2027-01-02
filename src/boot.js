// SPDX-License-Identifier: AGPL-3.0-or-later
// Before the game's modules: a module that does not arrive stops the page before any of its code runs, the translations
// included (#371), so this classic script says so on the loading screen. A file and a listener, not an inline script and an
// onerror attribute: the page's Content-Security-Policy runs no inline code (#713).
function noCode() {
  const cs = (navigator.language || '').toLowerCase().startsWith('cs');
  document.getElementById('loadPct').textContent = cs ? 'Nelze spustit' : 'Cannot start';
  const step = document.getElementById('loadStep');
  step.textContent = cs ? 'Kód hry se nenačetl: zkontrolujte připojení a načtěte stránku znovu.' : "The game's code did not load: check the connection and reload the page.";
  // (a host in the middle of an update, tools/deploy.py's mark in version.json: said in place of the connection, #1459;
  // src/deployState.js does it for the game's own failures)
  if (['localhost', '127.0.0.1'].includes(location.hostname)) return;
  fetch('version.json', { cache: 'no-store' }).then((r) => (r.ok ? r.json() : null)).then((v) => {
    if (!v || !v.updating) return;
    console.error('the game\'s code did not load while the host is updating (#1459)');
    step.textContent = cs ? 'Hra se na serveru právě aktualizuje a její soubory se mění. Načtěte stránku znovu za pár minut.'
      : 'The game is being updated on the server and its files are changing. Reload the page in a few minutes.';
  }).catch(() => {});
}
// A script that is never answered raises no error, and the page stood at 0 % for good (#1590). The browser cannot be told to
// ask for it again, so the player is told: past STILL s in which nothing new arrived and none of the game's code ran
// (src/loading.js sets window.loadingBegan). Scripts that come after all start the game, over these words
// On the host the code is one large file (tools/pack_code.py, #1682), which counts as new only when it is whole: data-code,
// its kB, gives a connection of 10 kB/s the time for it
const STILL = window.patience?.boot ?? 30 + (document.currentScript?.dataset.code ?? 0) / 10; // s
let arrived = -1, still = 0;
const bootClock = setInterval(() => {
  if (window.loadingBegan) { clearInterval(bootClock); return; }
  const n = performance.getEntriesByType('resource').length;
  if (n !== arrived) { arrived = n; still = 0; return; }
  if (++still < STILL) return;
  clearInterval(bootClock);
  noCode();
}, 1000);
// (a script's error does not bubble: caught on the way down, for the game's own module, src/main.js or the pack that starts
// it on the host, or one it imports)
document.addEventListener('error', (e) => {
  if (e.target instanceof HTMLScriptElement && /\/src\/(main|pack-start\.\w+)\.js$/.test(e.target.src)) noCode();
}, true);
