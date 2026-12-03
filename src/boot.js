// SPDX-License-Identifier: AGPL-3.0-or-later
// Before the game's modules: a module that does not arrive stops the page before any of its code runs, the translations
// included (#371), so this classic script says so on the loading screen. A file and a listener, not an inline script and an
// onerror attribute: the page's Content-Security-Policy runs no inline code (#713).
function noCode() {
  const cs = (navigator.language || '').toLowerCase().startsWith('cs');
  document.getElementById('loadPct').textContent = cs ? 'Nelze spustit' : 'Cannot start';
  document.getElementById('loadStep').textContent = cs ? 'Kód hry se nenačetl: zkontrolujte připojení a načtěte stránku znovu.' : "The game's code did not load: check the connection and reload the page.";
}
// (a script's error does not bubble: caught on the way down, for the game's own module, src/main.js, or one it imports)
document.addEventListener('error', (e) => {
  if (e.target instanceof HTMLScriptElement && e.target.src.endsWith('/src/main.js')) noCode();
}, true);
