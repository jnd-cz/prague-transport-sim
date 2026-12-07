// SPDX-License-Identifier: AGPL-3.0-or-later
// Mapy.com's street panorama at a place (pano.html, #1107), in a frame of review mode (src/review.js): the nearest
// panorama within RADIUS m of ?lat=&lon=, looking along ?yaw= (degrees from north). Mapy.com's JS Panorama
// (https://developer.mapy.com/js-panorama-2/) needs an API key: the reviewer's own, typed here once and kept in this
// browser's storage alone, never in the repository or on the host. Its script is loaded on the first view only, and
// nothing of it is stored (Mapy.com's API terms). The frame's parent moves it with a message { lat, lon, yaw }.
// (How a page opens it: after the street-profiles project's panorama, MIT, github.com/barasoukup/profily-ulic.)
const KEY = 'tram.mapyKey', RADIUS = 80, SCRIPT = 'https://api.mapy.cz/js/panorama/v1/panorama.js';
const $ = (id) => document.getElementById(id);
const num = (v) => (Number.isFinite(+v) && v !== null && v !== '' ? +v : null);

let lib = null, view = null, at = null;
const key = () => { try { return localStorage.getItem(KEY) || ''; } catch { return ''; } };
const load = () => (lib ??= new Promise((ok, fail) => {
  const s = Object.assign(document.createElement('script'), { src: SCRIPT, async: true });
  s.onload = () => (window.Panorama ? ok(window.Panorama) : fail(new Error('Mapy.com\'s panorama did not load')));
  s.onerror = () => { lib = null; fail(new Error('Mapy.com\'s panorama script could not be loaded')); };
  document.head.append(s);
}));

function askKey(why = '') {
  $('view').classList.add('hidden');
  $('key').classList.remove('hidden');
  $('note').textContent = why;
  $('keyIn').value = key();
  $('keyIn').focus();
}

async function show(place) {
  at = place;
  const { lat, lon, yaw } = place;
  $('out').href = `https://mapy.com/fnc/v1/showmap?mapset=basic&center=${lon.toFixed(6)},${lat.toFixed(6)}&zoom=19&marker=true`;
  if (!key()) { askKey(); return; }
  $('key').classList.add('hidden');
  $('view').classList.remove('hidden');
  $('note').textContent = 'loading…';
  try {
    const P = await load();
    view?.destroy?.();
    $('view').replaceChildren();
    view = await P.panoramaFromPosition({ parent: $('view'), lon, lat, apiKey: key(), radius: RADIUS, yaw: (((yaw % 360) + 360) % 360) * Math.PI / 180,
      pitch: 0, fov: 1.3, showNavigation: true, lang: 'en' });
    if (view?.errorCode && view.errorCode !== 'NONE') {
      $('note').textContent = view.errorCode === 'PANORAMA_NOT_FOUND' ? `no panorama within ${RADIUS} m of the place` : `the panorama cannot be shown: ${view.error || view.errorCode}`;
      return;
    }
    const d = view?.info?.date;
    $('note').textContent = d ? `taken ${+d.slice(8, 10)}. ${+d.slice(5, 7)}. ${d.slice(0, 4)}` : '';
  } catch (e) {
    $('note').textContent = e.message;
  }
}

$('key').addEventListener('submit', (e) => {
  e.preventDefault();
  const v = $('keyIn').value.trim();
  try { if (v) localStorage.setItem(KEY, v); else localStorage.removeItem(KEY); } catch { /* storage unavailable: the key lasts this page */ }
  if (at) show(at);
});
$('rekey').addEventListener('click', () => askKey('the key kept in this browser'));
// (the page that frames this one, of the same origin alone, moves it to another place)
addEventListener('message', (e) => {
  if (e.origin !== location.origin || !e.data || e.data.type !== 'pano') return;
  const lat = num(e.data.lat), lon = num(e.data.lon);
  if (lat !== null && lon !== null) show({ lat, lon, yaw: num(e.data.yaw) ?? 0 });
});
const q = new URLSearchParams(location.search), lat = num(q.get('lat')), lon = num(q.get('lon'));
if (lat !== null && lon !== null) show({ lat, lon, yaw: num(q.get('yaw')) ?? 0 });
else $('note').textContent = 'no place given (?lat=&lon=)';
window.pano = { state: () => ({ at, key: !!key(), asking: !$('key').classList.contains('hidden') }) }; // (the page test)
