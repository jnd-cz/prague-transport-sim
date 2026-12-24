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
// (a script's error does not bubble: caught on the way down, for the game's own module, src/main.js, or one it imports)
document.addEventListener('error', (e) => {
  if (e.target instanceof HTMLScriptElement && e.target.src.endsWith('/src/main.js')) noCode();
}, true);
