// SPDX-License-Identifier: AGPL-3.0-or-later
// A thin client for both hosts. All gameplay changes go through the command boundary.
const $ = (id) => document.getElementById(id);
const canvas = document.querySelector('canvas'), ctx = canvas.getContext('2d');
const local = new URLSearchParams(location.search).has('local');
const colour = (mode) => ({ 0: '#bb3339', 1: '#22745a', 3: '#16578c', 11: '#16578c' })[mode] || '#39414d';
const clockFormat = new Intl.DateTimeFormat('en-GB', { timeZone: 'Europe/Prague', timeStyle: 'medium' });
const dayFormat = new Intl.DateTimeFormat('en-GB', { timeZone: 'Europe/Prague', dateStyle: 'medium' });
const clock = (s) => clockFormat.format((hello.epoch + s) * 1000);
let send, worker, seq = 0, hello, state, selected, rate = 1, saved, lastList = 0, notice = 0;
let lon = 1442000, lat = 5008000, radius = 1100, drag, icons = [], frame = 0;
const vehicles = new Map(), names = new Map(), bySerial = new Map(), signals = new Map();
let viewer, pack;
// IndexedDB preserves the Maps, typed arrays and PRNG states in the structured checkpoint.
function storage(write, point) {
  return new Promise((resolve, reject) => {
    const request = indexedDB.open('prague-city', 1);
    request.onupgradeneeded = () => request.result.createObjectStore('saves');
    request.onerror = () => reject(request.error);
    request.onsuccess = () => {
      const db = request.result;
      const tx = db.transaction('saves', write ? 'readwrite' : 'readonly');
      const saves = tx.objectStore('saves');
      const result = write ? saves.put(point, point.version) : saves.get(point.version);
      tx.oncomplete = () => { db.close(); resolve(result.result); };
      tx.onabort = () => { db.close(); reject(tx.error); };
    };
  });
}
function toggleView() {
  if (viewer) {
    viewer.remove(); viewer = null;
    $('view').textContent = '3D';
    return;
  }
  viewer = document.createElement('iframe');
  viewer.title = 'City view';
  viewer.src = './city-view.html';
  $('map').append(viewer);
  $('view').textContent = 'Map';
}
$('view').onclick = toggleView;
const label = (i) => hello.stops[i] ? hello.stops[i][0] + (hello.stops[i][3] ? ' · ' + hello.stops[i][3] : '') : '—';
const key = (i) => label(i) + ' [' + i + ']';
const stopAt = (id) => names.get($(id).value);
const command = (kind, args = {}) => send({ type: 'command', kind, seq: ++seq, ...args });
const subscribe = () => send({ type: 'view', lon, lat, radius, vehicle: selected });
const message = (s) => { $('notice').textContent = s; notice = performance.now() + 4000; };
const choose = (id) => { selected = id; subscribe(); lastList = 0; };
const focus = () => state?.player?.drive || state?.player?.ride || selected;

function receive(msg) {
  if (msg.type === 'hello') {
    if (msg.protocol !== 1) return message('Incompatible server');
    hello = msg;
    if (local) {
      $('files').open = false;
      storage(false, msg).then((point) => {
        if (hello !== msg || !point || saved) return;
        saved = point;
        $('resume').disabled = false;
      }).catch(() => message('Browser storage unavailable. Saves last for this tab.'));
    }
    names.clear();
    hello.stops.forEach((s, i) => names.set(key(i), i));
    $('status').textContent = local ? 'Single player' : 'Shared city';
    subscribe();
    command('heartbeat');
  } else if (msg.type === 'state') {
    if (!hello) return;
    if (state?.player?.ride && !msg.player?.ride && msg.player?.stop != null) choose(null);
    if (msg.full) signals.clear();
    for (const [id, aspect] of msg.aspects) {
      if (aspect === null) signals.delete(id);
      else signals.set(id, aspect);
    }
    msg.aspects = signals;
    state = msg;
    seq = Math.max(seq, state.player?.seq || 0);
    if (msg.full) { vehicles.clear(); bySerial.clear(); }
    for (const id of msg.remove) {
      bySerial.delete(vehicles.get(id)?.serial);
      vehicles.delete(id);
    }
    if (selected && msg.remove.includes(selected)) selected = null;
    for (const [serial, ...row] of msg.changed) {
      const v = Object.fromEntries(hello.fields.map((name, i) => [name, row[i]]));
      v.serial = serial;
      bySerial.set(serial, v);
      v.old = [v.lon, v.lat];
      v.at = performance.now();
      vehicles.set(v.id, v);
    }
    for (const [serial, bits, ...values] of msg.delta) {
      const v = bySerial.get(serial);
      v.old = [v.lon, v.lat];
      v.at = performance.now();
      for (let i = 1, k = 0; i < hello.fields.length; i++) if (bits & (1 << i)) v[hello.fields[i]] = values[k++];
    }
    update();
  } else if (msg.type === 'plan') {
    $('plan').textContent = msg.legs ? msg.legs.map((l) => (l.trip ? clock(l.at) + ' · ' + l.line : 'Walk') +
      '   ' + label(l.from) + ' → ' + label(l.to) + '   ' + clock(l.end)).join('\n') : 'No connection in the next four hours.';
  } else if (msg.type === 'save') {
    saved = msg.point;
    $('resume').disabled = false;
    storage(true, saved).then(() => message('Saved on this device.'),
      () => message('Browser storage unavailable. Saved for this tab.'));
  } else if (msg.type === 'error') {
    $('status').textContent = 'Could not load service';
    $('files').open = local;
    message(msg.message);
  } else if (msg.type === 'ack' && !msg.ok) message('Action unavailable. Check the vehicle and stop.');
}

function init(point) {
  if (viewer) toggleView();
  hello = null;
  state = null;
  selected = null;
  vehicles.clear();
  $('nearby').replaceChildren();
  $('plan').textContent = '';
  $('actions').hidden = true;
  $('time').textContent = '--:--:--';
  $('status').textContent = 'Loading service…';
  if (local) {
    worker?.terminate();
    worker = new Worker('./src/cityWorker.js', { type: 'module' });
    send = (msg) => worker.postMessage(msg);
    worker.onmessage = (e) => receive(e.data);
    worker.onerror = () => message('Worker failed. Check the console.');
    send({ type: 'init', point, ...pack });
    changeRate(1);
  } else {
    const socket = new WebSocket('ws://' + location.host + '/city');
    socket.binaryType = 'arraybuffer';
    send = (msg) => { if (socket.readyState === 1) socket.send(JSON.stringify(msg)); };
    socket.onmessage = (e) => receive(JSON.parse(new TextDecoder().decode(e.data)));
    socket.onclose = () => { hello = null; $('status').textContent = 'Disconnected · Reload to reconnect'; };
  }
}
function changeRate(value) {
  rate = value;
  send({ type: 'rate', value });
  $('pause').textContent = rate ? 'Pause' : 'Resume';
  $('fast').textContent = rate === 4 ? '1×' : '4×';
}
$('local').hidden = !local;
$('pack').onchange = async () => {
  const files = [...$('pack').files];
  const net = files.find((f) => f.name.startsWith('network-'));
  const tt = files.find((f) => f.name.startsWith('timetable-'));
  if (!net || !tt || files.length !== 2) return message('Choose a network and timetable together.');
  pack = { network: await net.arrayBuffer(), timetable: await tt.arrayBuffer() };
  saved = null;
  $('resume').disabled = true;
  init();
};
$('resume').disabled = true;
$('resume').onclick = () => init(saved);
$('save').onclick = () => send({ type: 'save' });
$('pause').onclick = () => changeRate(rate ? 0 : 1);
$('fast').onclick = () => changeRate(rate === 4 ? 1 : 4);
$('mode').textContent = local ? 'Shared city' : 'Single player';
$('mode').href = local ? './authority.html' : '?local';
$('claim').onclick = () => state.player?.drive ? command('release') : command('claim', { vehicle: selected });
$('depart').onclick = () => { $('lever').value = 0; command('depart'); };
$('lever').oninput = () => command('lever', { value: +$('lever').value });
$('coast').onclick = () => { $('lever').value = 0; $('lever').oninput(); };
$('brake').onclick = () => { $('lever').value = -5; $('lever').oninput(); };
$('unfollow').onclick = () => choose(null);
$('board').onclick = () => state.player?.ride ? command('alight', { vehicle: focus() }) :
  command('board', { vehicle: selected, to: +$('calls').value });
$('start').onclick = () => {
  if (state?.player?.stop != null) {
    choose(null);
    command('watch');
    return;
  }
  const stop = stopAt('from');
  if (stop == null) return message('Select a departure stop.');
  choose(null);
  command('start', { stop });
};
$('route').onclick = () => {
  const from = stopAt('from'), to = stopAt('to');
  if (from == null || to == null) return message('Select both stops from the suggestions.');
  send({ type: 'plan', from, to });
};
for (const id of ['from', 'to']) $(id).oninput = () => {
  const list = $('stops');
  list.replaceChildren();
  const search = $(id).value.toLowerCase();
  for (const name of names.keys()) if (name.toLowerCase().includes(search)) {
    list.append(new Option(name));
    if (list.children.length >= 30) break;
  }
};
function update() {
  const now = performance.now(), p = state.player || {}, v = vehicles.get(focus());
  if (now > notice) $('notice').textContent = '';
  $('time').textContent = clock(state.time);
  $('time').title = dayFormat.format((hello.epoch + state.time) * 1000);
  $('count').textContent = state.total.toLocaleString() + ' vehicles';
  const station = hello.stops[p.stop];
  $('view').hidden = !v?.drivable;
  if (viewer && !v?.drivable) toggleView();
  if (viewer) viewer.contentWindow?.showCity?.(v.id, vehicles, state, hello);
  if (v) { lon = v.lon; lat = v.lat; }
  else if (station) { lon = station[1]; lat = station[2]; }
  $('actions').hidden = !v;
  $('info').textContent = v ? v.line + '   ' + v.head + (v.number ? '   ·   Run ' + v.number : '') +
    '\n' + (v.doors ? 'At ' + label(v.stop) + ' · ' + Math.ceil(v.wait) + ' s' : 'Next  ' + label(v.next)) +
    '\n' + (v.speed * 3.6).toFixed(1) + ' km/h    ·    +' + v.delay + ' s    ·    ' + v.load + '/' + v.capacity +
    (v.signal ? '\nSignal  ' + v.signal.aspect.toUpperCase() + '   ' + Math.round(v.signal.distance) + ' m' : '') +
    (p.drive && v.relay ? '\nTraction relay tripped. Coast before applying power.' : '') +
    (p.drive && !v.driver ? '\nHandover at next stop' : '') : 'Select a service on the map or in the list below.';
  $('info').dataset.vehicle = v?.id || '';
  $('info').dataset.stop = v ? key(v.stop) : '';
  $('info').dataset.next = v?.next != null ? key(v.next) : '';
  $('claim').hidden = !v?.drivable || !!p.ride;
  $('claim').disabled = !p.drive && (v?.reserved || v?.driver || v?.next == null || !!p.walk);
  $('claim').textContent = p.drive ? 'Hand back to AI' : v?.driver || v?.reserved ? 'Already claimed' :
    v?.doors ? 'Take over' : 'Drive at next stop';
  $('cab').hidden = !p.drive || !v?.driver;
  $('depart').disabled = !v?.doors || v.wait > 0;
  $('lever').disabled = !!v?.doors;
  $('rider').hidden = !p.ride && !(v?.doors && v.stop === p.stop && state.calls.length);
  $('calls').hidden = !!p.ride;
  $('board').textContent = p.ride ? 'Alight here' : 'Board';
  $('board').disabled = !v?.doors || !!p.walk || p.ready > state.time;
  $('journey').textContent = p.ride ? 'On board · Leave at ' + label(p.to) : p.walk ? 'Walking to ' + label(p.walk.stop) :
    station ? 'Waiting at ' + label(p.stop) : '';
  $('start').textContent = station ? 'Leave journey' : 'Start here';
  $('start').disabled = !!(p.ride || p.drive || p.walk);
  if ($('calls').dataset.key !== v?.trip + '/' + v?.index) {
    $('calls').dataset.key = v?.trip + '/' + v?.index;
    $('calls').replaceChildren(...state.calls.map((i) => new Option(label(i), i)));
  }
  if (now - lastList < 750) return;
  lastList = now;
  $('walks').replaceChildren();
  for (const [stop, s] of state.walks) {
    const b = document.createElement('button');
    b.textContent = 'Walk · ' + label(stop) + ' (' + s + ' s)';
    b.onclick = () => command('walk', { stop });
    $('walks').append(b);
  }
  const q = $('filter').value.toLowerCase();
  const rows = [...vehicles.values()].filter((r) => !q || r.line === q || r.head.toLowerCase().includes(q));
  rows.sort((a, b) => Number(b.stop === p.stop && b.doors) - Number(a.stop === p.stop && a.doors) ||
    Number(b.doors) - Number(a.doors) || Number(b.drivable) - Number(a.drivable) || a.line.localeCompare(b.line));
  $('live').textContent = rows.length + ' services';
  $('nearby').replaceChildren(...rows.map((r) => {
    const b = document.createElement('button'), l = document.createElement('b');
    b.dataset.vehicle = r.id;
    l.textContent = r.line; l.style.color = colour(r.mode);
    b.append(l, r.head + (r.doors ? ' · Stopped' : ''));
    b.onclick = () => choose(r.id);
    return b;
  }));
}

// Map projection is only for the timetable display. The sim works in graph metres.
let scale = 1;
function draw(now) {
  requestAnimationFrame(draw);
  if (viewer || !hello || !state || now - frame < 30) return;
  frame = now;
  const w = canvas.clientWidth, h = canvas.clientHeight, dpr = devicePixelRatio;
  if (canvas.width !== Math.round(w * dpr) || canvas.height !== Math.round(h * dpr)) {
    canvas.width = Math.round(w * dpr);
    canvas.height = Math.round(h * dpr);
  }
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  ctx.clearRect(0, 0, w, h);
  scale = Math.hypot(w, h) / (radius * 2);
  const x = (n) => (n - lon) * 0.72 * scale + w / 2;
  const y = (n) => (lat - n) * 1.11 * scale + h / 2;
  for (const mode of [1, 0]) {
    ctx.strokeStyle = mode ? '#a7c7bc' : '#cdbbb3';
    ctx.lineWidth = mode ? 5 : 2;
    ctx.beginPath();
    for (const [a, b, m] of hello.lines) if (m === mode) {
      const p = hello.stops[a], q = hello.stops[b];
      ctx.moveTo(x(p[1]), y(p[2])); ctx.lineTo(x(q[1]), y(q[2]));
    }
    ctx.stroke();
  }
  if (radius < 750) for (const [key, a, b, kind] of hello.poles) {
    const aspect = signals.get(key);
    if (!aspect) continue;
    ctx.fillStyle = aspect === 'go' || aspect === 'green' ? '#157857' :
      aspect === 'stop' || aspect === 'red' ? '#b53030' : '#db8e10';
    ctx.beginPath(); ctx.arc(x(a), y(b), kind === 'tram' ? 4 : 2, 0, 7); ctx.fill();
  }
  const labels = new Set(), drawn = [];
  ctx.font = '12px system-ui'; ctx.textAlign = 'left';
  for (const [name, a, b] of hello.stops) {
    const u = x(a), v = y(b);
    if (u < -20 || u > w || v < 0 || v > h) continue;
    ctx.fillStyle = '#fff'; ctx.beginPath(); ctx.arc(u, v, 3, 0, 7); ctx.fill();
    if (labels.has(name) || drawn.some(([p, q]) => Math.abs(u - p) < 130 && Math.abs(v - q) < 26)) continue;
    labels.add(name); drawn.push([u, v]);
    ctx.fillStyle = '#4d6869'; ctx.fillText(name, u + 6, v - 4);
  }
  icons = [];
  const all = [...vehicles.values()].sort((a, b) => Number(a.id === focus()) - Number(b.id === focus()));
  for (const v of all) {
    const t = Math.min(1, (now - v.at) / 100);
    const u = x(v.old[0] + (v.lon - v.old[0]) * t), z = y(v.old[1] + (v.lat - v.old[1]) * t);
    if (u < -20 || u > w + 20 || z < -20 || z > h + 20) continue;
    const picked = focus() === v.id, r = Math.max(12, 4 + v.line.length * 3.8);
    ctx.fillStyle = colour(v.mode); ctx.strokeStyle = picked ? '#ffca28' : '#fff'; ctx.lineWidth = picked ? 5 : 1.5;
    ctx.beginPath(); ctx.roundRect(u - r, z - 10, 2 * r, 20, 6); ctx.fill(); ctx.stroke();
    ctx.fillStyle = '#fff'; ctx.font = 'bold 12px system-ui'; ctx.textAlign = 'center'; ctx.fillText(v.line, u, z + 4);
    icons.push([u, z, v.id]);
  }
}
function zoom(by) { radius = Math.max(200, Math.min(2500, radius * by)); subscribe(); }
$('plus').onclick = () => zoom(0.7);
$('minus').onclick = () => zoom(1.4);
$('home').onclick = () => { lon = 1442000; lat = 5008000; radius = 1100; choose(null); };
canvas.onwheel = (e) => { e.preventDefault(); zoom(e.deltaY > 0 ? 1.15 : 0.85); };
canvas.onpointerdown = (e) => { drag = { x: e.offsetX, y: e.offsetY, lon, lat }; canvas.setPointerCapture(e.pointerId); };
canvas.onpointermove = (e) => {
  if (!drag || focus() || state?.player?.stop != null) return;
  lon = drag.lon - (e.offsetX - drag.x) / scale / 0.72;
  lat = drag.lat + (e.offsetY - drag.y) / scale / 1.11;
};
canvas.onpointerup = (e) => {
  if (!drag) return;
  if (Math.hypot(e.offsetX - drag.x, e.offsetY - drag.y) < 6) {
    const hit = icons.findLast(([x, y]) => Math.abs(e.offsetX - x) <= 16 && Math.abs(e.offsetY - y) <= 12);
    if (hit) choose(hit[2]);
  } else subscribe();
  drag = null;
};
setInterval(() => { if (hello && (!local || rate)) command('heartbeat'); }, 1500);
init();
requestAnimationFrame(draw);
