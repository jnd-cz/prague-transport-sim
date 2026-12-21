// SPDX-License-Identifier: AGPL-3.0-or-later
// The overlays over the cab view (the top bar, the assist chips, the messages, the info screen's text) and the minimap;
// the driver's panel under them (src/panel.js).
import { fmtTime, fmtDev, demandAt } from './game.js';
import { t } from './i18n.js';
import { Panel } from './panel.js';
import { rectOf } from './boxes.js';
import { is, KEYS, keyName, keyOf } from './keys.js';

const $ = (id) => document.getElementById(id);

// The top bar's direction and run beside the line (index.html #trip, shown where the screen has room): `dir` the
// destination (null hides the box), `run` as PID writes it (line group / run number, '12/1') or null
let tripShown = null;
export function showTrip(dir, run = null, sub = null) {
  const box = $('trip'), key = `${dir}|${run}|${sub}|${t('pick.run', { run: '' })}`;
  if (!box || key === tripShown) return;
  tripShown = key;
  box.classList.toggle('hidden', !dir);
  box.querySelector('.dir').textContent = dir ? `→ ${dir}` : '\u00a0';
  box.querySelector('.sub').textContent = run ? t('pick.run', { run }) : sub || '\u00a0'; // (`sub`: the city's free ride's way, #1261)
}

// A write into the page only when the value changed (#706): the HUD updates 30 times a second and most of its texts
// stand for seconds; an innerHTML or a textContent set to what it holds already still replaces the nodes, and the
// page lays them out again. The last value written, by node and property (nothing else writes these nodes).
const written = new WeakMap();
const STYLE = new Set(['width', 'background', 'display']);
function put(node, prop, v) {
  let w = written.get(node);
  if (!w) written.set(node, w = {});
  if (w[prop] === v) return;
  w[prop] = v;
  if (STYLE.has(prop)) node.style[prop] = v; else node[prop] = v;
}

const BEHIND = 200, AHEAD = 1200, STEP = 10;
const TRAIL = '#bc93ef', ROUTE = '#a3241d', GUIDE = '#5fb4ff', PICK = '#f2a900';

// Distances along the ride, including across trip boundaries. A later pass on the same street can be hours away.
function section(game, from, to) {
  const points = [];
  if (from >= to) return points;
  const add = (s) => {
    if (game.ride) points.push(game.ride.at(s));
    else { const p = game.route.at(s); points.push([p.x, p.y]); }
  };
  add(from);
  for (let s = (Math.floor(from / STEP) + 1) * STEP; s < to; s += STEP) add(s);
  add(to);
  return points;
}

// The timetable and free-ride guidance both use directed pieces [edge, direction, from, to] in graph metres.
function path(graph, pieces, start = 0, off = null, left = Infinity) {
  const points = [];
  for (let i = start; i < pieces.length && left > 0; i++) {
    const [e, d, a, b] = pieces[i], from = i === start ? off ?? a : a;
    const length = Math.min(left, Math.abs(b - from));
    for (let m = 0; m < length; m += STEP) points.push(graph.pointAlong(e, 0, from + d * m));
    points.push(graph.pointAlong(e, 0, from + d * length));
    left -= length;
  }
  return points;
}

// The last passenger stop stays current until the doors close. On a detour, keep the trip where we left it.
function mapTrip(game) {
  const line = game.ride?.line, trips = line?.rec.trips;
  if (game.ended || !trips?.length) return null;
  const next = game.stops[game.nextStop];
  if (game.onRun && next?.trip != null) return next.trip;
  const s = game.off?.rel ?? game.tram.s - line.s0;
  const i = trips.findIndex((tr) => s <= tr.s1);
  return i < 0 ? trips.length - 1 : i;
}

// Chaining can join the turn and the passenger trip into one edge. Clip both ends in graph metres.
function tripPath(ride, index) {
  const { rec, at } = ride.line;
  if (index === null) return path(ride.graph, rec.edges);
  const { s0, s1 } = rec.trips[index];
  const i = at.findLastIndex((s) => s <= s0);
  const [, dir, from] = rec.edges[i];
  return path(ride.graph, rec.edges, i, from + dir * (s0 - at[i]), s1 - s0);
}

function stroke(g, tx, ty, points, colour, width) {
  if (!points.length) return;
  g.strokeStyle = colour;
  g.lineWidth = width;
  g.beginPath();
  for (const p of points) g.lineTo(tx(p[0]), ty(p[1]));
  g.stroke();
}

function arrow(g, x, y, h) {
  g.save();
  g.translate(x, y);
  g.rotate(Math.atan2(h.hx, h.hy));
  g.fillStyle = GUIDE;
  g.beginPath();
  g.moveTo(0, -14); g.lineTo(9, 10); g.lineTo(-9, 10); g.closePath();
  g.fill();
  g.restore();
}

// Cache only the rails. The two highlights move with the tram inside the same 700 m radius.
const MAP_W = 440, MAP_R = 700, LAYER_W = 2 * MAP_W, LAYER_REACH = 0.9 * MAP_R;
// The stops' names (the user, 2026-12-10): one label per stop name, the stops of one name within GROUP_M m of each other
// (a stop's platforms on both sides, the run's stop met again on its way back) sharing it; each label placed beside its
// dots, inside the map, where it covers no other label, no other stop's dot and not the tram, the next stop's first,
// then the nearest to the tram's; one with no free place, or whose stop is off the map, is left out.
const GROUP_M = 300, LABEL_H = 20, LABEL_PAD = 2;

export class Hud {
  constructor() {
    this.panel = new Panel();
    this.mini = $('minimap').getContext('2d');
    this.lastMsgKey = '';
    const ns = $('nextstop'), clock = $('clock'), score = $('score'), pax = $('pax');
    this.el = {
      nsName: ns.querySelector('.name'), nsSub: ns.querySelector('.sub'), clockText: clock.firstChild, dev: clock.querySelector('.dev'),
      scoreText: score.firstChild, scoreSub: score.querySelector('.sub'), pax, paxN: pax.querySelector('.n'), paxBar: pax.querySelector('.bar i'),
      paxSub: pax.querySelector('.sub'), info: $('info'), assist: $('assist'), msgs: $('msgs'), action: $('action'),
    };
    this.layer = null; // the minimap's tracks: { canvas, data, cx, cy }
    this.boxes = new WeakMap(); // a line's tracks -> their boxes (x0, y0, x1, y1 each)
    this.places = new WeakMap(); // a signal, a switch or a stop -> where it stands on the current route
    this.widths = new Map(); // a stop's name -> its label's width (px)
    this.mini.canvas.addEventListener('click', () => this.openMap());
    window.addEventListener('keydown', (e) => {
      const toggle = is(e.key, 'routeMap');
      if (this.map?.open) {
        e.stopImmediatePropagation(); // leave keyup alone so held controls release
        if (toggle || e.key === 'Escape') {
          e.preventDefault();
          if (!e.repeat) this.closeMap();
        }
      } else if (toggle && !e.repeat && !e.ctrlKey && !e.altKey && !e.metaKey) {
        if (this.openMap()) e.preventDefault();
      }
    }, true);
  }

  openMap() {
    const game = this.game;
    if (!game || game.finished || this.mini.canvas.classList.contains('hidden') || !$('menu').classList.contains('hidden')
        || !$('results').classList.contains('hidden') || $('rpBox')?.classList.contains('show')) return false;
    const map = this.map = document.createElement('dialog');
    map.id = 'routeMap';
    const title = document.createElement('strong'), close = document.createElement('button'), canvas = document.createElement('canvas');
    title.textContent = t('k.map');
    map.setAttribute('aria-label', title.textContent);
    const stop = game.stops[game.nextStop], index = mapTrip(game);
    if (index !== null || stop) {
      const detail = document.createElement('span');
      if (index !== null) {
        const trips = game.ride.line.rec.trips, trip = trips[index];
        detail.textContent = `${trip.line} · ${t('pick.nth', { nth: index + 1, of: trips.length })} · ${trip.from} → ${trip.to}`;
        if (game.onRun && stop) detail.textContent += ' · ' + stop.name;
      } else detail.textContent = stop.name;
      title.append(detail);
    }
    close.textContent = t('help.close') + ' · ' + keyName(KEYS.routeMap[0]);
    close.onclick = () => this.closeMap();
    map.oncancel = (e) => { e.preventDefault(); this.closeMap(); };
    map.append(title, close, canvas);
    document.body.append(map);
    this.wasPaused = game.paused;
    game.paused = true;
    map.showModal();
    this.mapSize = new ResizeObserver(() => this.drawOverview(game, canvas, index));
    this.mapSize.observe(canvas);
    return true;
  }

  closeMap() {
    if (!this.map?.open) return;
    this.mapSize.disconnect();
    this.map.close();
    this.map.remove();
    this.map = null;
    this.game.paused = this.wasPaused;
  }

  // Only on ride replacement or completion. A pause keeps the odometer origin.
  releaseRide() {
    this.show(false);
    this.panel.shift = null;
    this.placedRoute = null; // its coordinate lookups close over the game
    this.places = new WeakMap();
  }

  show(on) {
    for (const id of ['dash', 'top', 'minimap', 'help']) $(id).classList.toggle('hidden', !on);
    if (!on) { this.closeMap(); this.game = null; this.touch?.release(); this.panel.openSheet(false); }
  }

  update(game, opts) {
    if (this.game !== game) { this.closeMap(); this.game = game; }
    put(this.mini.canvas, 'title', t('k.map') + ' · ' + keyName(KEYS.routeMap[0]));
    const tram = game.tram, e = this.el;
    // Both aids follow the same restriction, including when a later turn needs braking sooner.
    const lim = game.currentLimit, nl = game.nextLimitChange();
    const ahead = opts.assist && nl && nl.v < lim && nl.d > 0 && nl.d < 150
      ? { v: nl.v, d: nl.d, opacity: Math.min(1, (150 - nl.d) / 90) } : null;
    this.panel.update(game, opts, opts.assist ? lim : null, ahead);
    const st = game.stops[game.nextStop];
    const sw = game.nextSwitch();
    const ct = opts.assist || this.touch?.on ? game.nextContact() : null;
    this.touch?.update(game, sw, ct);
    const ready = st && game.doorwayClear(st) && game.clock >= st.sched - 5;

    // top bar
    if (st) {
      const d = Math.max(0, st.target - tram.s);
      put(e.nsName, 'textContent', st.name + (st.request ? ' ✋' : ''));
      const at = game.atPlatform && Math.abs(tram.v) < 0.1;
      const compact = this.touch?.on;
      const subline = [];
      if (!at) subline.push(d > 999 ? (d / 1000).toFixed(2) + ' km' : Math.round(d) + ' m');
      else if (!compact || st.sched == null) subline.push(t('hud.atPlatform'));
      if (st.sched != null) subline.push(`${t('hud.dep')} ${fmtTime(st.sched).slice(0, 5)}`); // (a ride with no timetable has none, src/rideGame.js)
      if (st.served) subline.push(st.waiting + st.alight === 0 ? t('hud.boarded')
        : compact ? `${st.waiting}↑ ${st.alight}↓` : t('hud.boarding', { up: st.waiting, down: st.alight }));
      const sub = subline.join(' · ');
      put(e.nsSub, 'textContent', sub);
    } else if (!game.stops.length || game.nextStop >= game.stops.length) { // (no stop ahead: a free ride past its route's last)
      put(e.nsName, 'textContent', '–');
      put(e.nsSub, 'textContent', '–');
    }
    put(e.clockText, 'textContent', fmtTime(game.clock));
    const last = [...game.log].reverse().find((l) => l.dev !== undefined);
    // (a stop with no departure, a ride with no timetable or a call the timetable gives no time: no wait and no
    // lateness to show; before, the clock itself was shown as the lateness, "late +600:03" at 10:00:03, #1450)
    if (st && st.arrived && !st.departClock && st.sched != null) {
      const left = st.sched - game.clock;
      put(e.dev, 'textContent', left > 0 ? t('hud.departIn', { t: fmtDev(left).slice(1) }) : t('hud.late', { t: fmtDev(-left) }));
      put(e.dev, 'className', `dev ${left > 0 ? '' : left > -60 ? 'ontime' : 'late'}`);
    } else if (last) {
      put(e.dev, 'textContent', t('hud.lastDep', { t: fmtDev(last.dev) }));
      put(e.dev, 'className', `dev ${last.dev < -5 ? 'early' : last.dev <= 60 ? 'ontime' : 'late'}`);
    } else put(e.dev, 'textContent', ' ');
    put(e.scoreText, 'textContent', String(Math.round(game.score)));
    put(e.scoreSub, 'textContent', t('hud.points'));
    // passengers on board: bar to crush load, tick at the normal capacity
    const pax = tram.passengers;
    put(e.paxN, 'textContent', `${pax} / ${tram.capacity}`);
    put(e.paxBar, 'width', `${Math.min(100, (pax / tram.crushCapacity) * 100)}%`);
    put(e.paxBar, 'background', pax > tram.capacity ? 'var(--red)' : pax > tram.capacity * 0.75 ? 'var(--amber)' : 'var(--green)');
    put(e.pax, 'className', pax > tram.capacity ? 'full' : pax > tram.capacity * 0.75 ? 'busy' : '');
    const peak = demandAt(game.clock) >= 1.7;
    put(e.paxSub, 'textContent', pax > tram.capacity ? t('hud.crowded') : t('hud.pax') + (peak ? ` · ${t('hud.peak')}` : ''));

    // info screen
    const K = (k) => `<span class="k">${t(k)}</span>`;
    put(e.info, 'innerHTML', [
      game.line && game.stops.length ? `${K('info.line')} <span class="big">${game.line}</span> <span class="k">→</span> ${game.stops[game.stops.length - 1].name}` : null,
      `${K('info.pax')} <span class="big">${tram.passengers}</span>/${tram.capacity}`,
      `${K('info.climate')} ${t('info.temps', { o: Math.round(game.climate.tout), i: Math.round(game.climate.tin), c: Math.round(game.climate.tcab) })}`,
      `${K('info.heating')} ${t('info.heatState', { s: game.climate.saloon, c: game.climate.cab, f: t(game.climate.flap ? 'flap.open' : 'flap.closed') })}`,
      `${K('info.doors')} ${t(`doors.${game.doorState}`)}`,
      `${K('info.speed')} max ${lim} km/h${nl ? ` · ${t('info.limitAhead', { v: nl.v, d: Math.round(nl.d) })}` : ''}`,
      `${K('info.power')} ${Math.round(tram.voltage)} V${tram.supply.ref ? ` (${tram.supply.ref} ${tram.supply.km.toFixed(1)} km)` : ''} · ${tram.eq.aux.U.toFixed(1)} V · ${Math.round(tram.eq.mg.rpm)} ${t('info.rpm')}`,
      `${K('info.accel')} ${tram.a.toFixed(2)} · ${t('info.lateral')} ${(game.latAcc || 0).toFixed(1)} m/s²`,
      `${K('info.grade')} ${(tram.grade * 1000 >= 0 ? '+' : '') + Math.round(tram.grade * 1000)} ‰ · ${Math.round(game.profile.height(tram.s))} ${t('info.altitude')}`,
      `${K('info.adhesion')} ${t(`adh.${game.weather}`)} μ ${tram.mu.toFixed(2)} · ${K('info.sand')} ${Math.round(tram.sand * 100)} %`,
      `${K('info.switch')} ${sw && sw.s - tram.s < 300 ? `${Math.round(sw.s - tram.s)} m · ${t(`dirShort.${sw.pos === 'straight' ? 'straight' : sw.divSide}`)}` : '—'}`,
    ].filter(Boolean).join('<br>'));

    // assist chips
    // (`prompted`: what a prompt over the desk says now, the lesson's or the ride's strip, src/cityDrive.js, #1450: the
    // chip that would say the same is left out)
    const chips = [], said = game.prompted;
    if (game.autopilot && !said?.has('autopilot')) chips.push(`<div class="chip ok">${t('chip.autopilot', { take: keyOf('autopilot'), view: keyOf('view') })}</div>`);
    if (opts.assist) {
      if (sw && sw.s - tram.s < 260 && !said?.has('switch')) {
        // (a free ride's junction corner names both: it may lie left and need right, src/rideGame.js)
        const need = sw.needSide ?? (sw.required === 'straight' ? 'straight' : sw.divSide);
        const cur = sw.curSide ?? (sw.pos === 'straight' ? 'straight' : sw.divSide);
        const ok = need === cur;
        const auto = sw.sel ? t('chip.ircSel', { dir: t(`dirShort.${sw.sel}`) }) : sw.auto ? t(game.opts.autoIrc ? 'chip.ircAuto' : 'chip.ircKeys') : '';
        const fix = sw.auto || !sw.passedContact ? '' : t('chip.crowbar');
        chips.push(`<div class="chip ${ok ? 'ok' : 'bad'}">${t('chip.switch', { d: Math.round(sw.s - tram.s), need: t(`dir.${need}`), cur: t(`dir.${cur}`) })}${auto}${ok ? '' : fix}</div>`);
      }
      if (ct && ct.contact - tram.panto < 120 && !said?.has('switch')) {
        const how = t(ct.required !== 'straight' ? 'chip.power' : game.heatingDraws() ? 'chip.coastCut' : 'chip.coast');
        const ok = game.contactCurrent() === (ct.required !== 'straight');
        chips.push(`<div class="chip ${ok ? 'ok' : 'bad'}">${t('chip.contactNext', { d: Math.max(0, Math.round(ct.contact - tram.panto)), how })}</div>`);
      }
      const sig = game.signals.find((g) => g.s > tram.s - 1);
      if (sig && sig.s - tram.s < 220 && !said?.has('signal')) {
        const d = Math.round(sig.s - tram.s);
        const dir = sig.show?.goDir;
        const way = sig.state !== 'stop' && ['left', 'straight', 'right'].includes(dir) ? ' · ' + t(`dirShort.${dir}`) : '';
        const text = sig.gauntlet
          ? t('chip.gauntlet', { d, state: t(sig.state === 'go' ? 'gaunt.go' : 'gaunt.wait') })
          : t('chip.signal', { d, state: t(`sig.${sig.state}`) }) + way;
        chips.push(`<div class="chip ${sig.state === 'go' ? 'ok' : 'bad'}">${text}</div>`);
      }
      if (ahead) chips.push(`<div class="chip">${t('chip.limit', { v: ahead.v, d: Math.round(ahead.d) })}</div>`);
      const gap = game.tramAheadGap();
      if (gap !== null && gap < 150) chips.push(`<div class="chip ${gap < 25 ? 'bad' : ''}">${t('chip.tramAhead', { d: Math.max(0, Math.round(gap)) })}</div>`);
      if (st && st.request && st.target - tram.s < 300 && st.target - tram.s > 0) {
        const need = st.waiting > 0 || st.alightFrac > 0;
        chips.push(`<div class="chip ${need ? 'bad' : 'ok'}">${t(need ? 'chip.requestNeed' : 'chip.requestNone')}</div>`);
      }
      if (ready && game.doorState === 'open' && !said?.has('doors')) chips.push(`<div class="chip ok">${t('chip.allAboard', { key: keyOf('doors') })}</div>`);
      if (st && !st.served && game.atPlatform && Math.abs(tram.v) < 0.1 && game.doorState === 'closed' && !said?.has('doors')) chips.push(`<div class="chip ok">${t('chip.atPlatform', { key: keyOf('doors') })}</div>`);
      if (Math.abs(tram.grade) > 0.035) chips.push(`<div class="chip">${t(tram.grade > 0 ? 'chip.uphill' : 'chip.downhill', { g: Math.abs(Math.round(tram.grade * 1000)) })}</div>`);
    }
    put(e.assist, 'innerHTML', chips.join(''));

    // messages
    const key = game.messages.map((m) => m.text).join('|');
    if (key !== this.lastMsgKey) {
      this.lastMsgKey = key;
      e.msgs.innerHTML = game.messages.map((m) => `<div class="${m.kind}">${m.text}</div>`).join('');
    }
    if (game.action) {
      put(e.action, 'display', 'block');
      put(e.action, 'textContent', `${game.action.label} ${Math.ceil(game.action.t)} s`);
    } else if (game.paused) {
      put(e.action, 'display', 'block');
      put(e.action, 'textContent', t('hud.paused'));
    } else put(e.action, 'display', 'none');

    this.drawMinimap(game);
  }

  // the tracks round (cx, cy), for the minimap to copy from
  tracksLayer(game, cx, cy) {
    const L = this.layer ??= { canvas: Object.assign(document.createElement('canvas'), { width: LAYER_W, height: LAYER_W }) };
    Object.assign(L, { data: game.data, cx, cy });
    const g = L.canvas.getContext('2d'), k = MAP_W / 2 / MAP_R, reach = LAYER_W / 2 / k;
    const tx = (x) => LAYER_W / 2 + (x - cx) * k, ty = (y) => LAYER_W / 2 - (y - cy) * k;
    let boxes = this.boxes.get(game.data.tracks);
    if (!boxes) {
      boxes = new Float32Array(4 * game.data.tracks.length);
      game.data.tracks.forEach((tr, i) => {
        let x0 = Infinity, y0 = Infinity, x1 = -Infinity, y1 = -Infinity;
        for (const p of tr.p) { if (p[0] < x0) x0 = p[0]; if (p[0] > x1) x1 = p[0]; if (p[1] < y0) y0 = p[1]; if (p[1] > y1) y1 = p[1]; }
        boxes.set([x0, y0, x1, y1], 4 * i);
      });
      this.boxes.set(game.data.tracks, boxes);
    }
    g.clearRect(0, 0, LAYER_W, LAYER_W);
    g.lineCap = g.lineJoin = 'round';
    game.data.tracks.forEach((tr, i) => {
      if (boxes[4 * i] > cx + reach || boxes[4 * i + 2] < cx - reach || boxes[4 * i + 1] > cy + reach || boxes[4 * i + 3] < cy - reach) return;
      stroke(g, tx, ty, tr.p, '#46524a', 3);
    });
    return L;
  }

  // A run keeps its stops across changes to the route (#1261).
  place(route, o, s) {
    if (route !== this.placedRoute) {
      this.placedRoute = route;
      this.places = new WeakMap();
    }
    let p = this.places.get(o);
    if (!p || p.s !== s) {
      const q = route.at(s);
      this.places.set(o, p = { x: q.x, y: q.y, s });
    }
    return p;
  }

  // the stops' labels, one per group of `groups` ({ name, xs, ys (its dots, px), next }), none over another, a dot of
  // another group (`dots`) or the tram (GROUP_M above)
  _labels(g, groups, dots, W, height, cx, cy) {
    const taken = [{ x0: cx - 14, y0: cy - 14, x1: cx + 14, y1: cy + 14 }]; // (the tram's arrow)
    const hit = (r, a) => r.x0 < a.x1 && a.x0 < r.x1 && r.y0 < a.y1 && a.y0 < r.y1;
    for (const G of groups) {
      G.x0 = Math.min(...G.xs) - 7; G.x1 = Math.max(...G.xs) + 7; G.y0 = Math.min(...G.ys) - 7; G.y1 = Math.max(...G.ys) + 7;
      G.d = Math.hypot((G.x0 + G.x1) / 2 - cx, (G.y0 + G.y1) / 2 - cy);
    }
    groups.sort((a, b) => b.next - a.next || a.d - b.d);
    g.textBaseline = 'top';
    const labels = []; // (the labels drawn: { name, x0, y0, x1, y1 }, for the page's test)
    for (const G of groups) {
      let w = this.widths.get(G.name);
      if (w === undefined) this.widths.set(G.name, w = g.measureText(G.name).width);
      const mx = (G.x0 + G.x1) / 2, H = LABEL_H, P = LABEL_PAD;
      // (beside its dots: right above, right below, left above, left below, above, below)
      const at = [[G.x1 + 3, G.y0 - H + 6], [G.x1 + 3, G.y1 - 6], [G.x0 - 3 - w, G.y0 - H + 6], [G.x0 - 3 - w, G.y1 - 6], [mx - w / 2, G.y0 - H], [mx - w / 2, G.y1]];
      const own = (d) => d.g === G;
      const free = (x, y) => {
        const r = { x0: x - P, y0: y - P, x1: x + w + P, y1: y + H + P };
        return !taken.some((a) => hit(r, a)) && !dots.some((d) => !own(d) && hit(r, d)) ? r : null;
      };
      const inMap = ([x, y]) => x >= 0 && y >= 0 && x + w <= W && y + H <= height;
      let best = null;
      if (!G.xs.some((x, i) => x >= 0 && x <= W && G.ys[i] >= 0 && G.ys[i] <= height)) continue; // (a stop off the map: its dot only)
      for (const c of at.filter(inMap)) { const r = free(c[0], c[1]); if (r) { best = { c, r }; break; } }
      if (!best) continue;
      taken.push(best.r);
      labels.push({ name: G.name, ...best.r });
      g.fillStyle = G.next ? 'rgba(255,210,74,.95)' : 'rgba(255,255,255,.85)';
      g.strokeStyle = '#15201be6';
      g.lineWidth = 3;
      g.strokeText(G.name, best.c[0], best.c[1]);
      g.fillText(G.name, best.c[0], best.c[1]);
    }
    g.textBaseline = 'alphabetic';
    return labels;
  }

  // Fit the current trip from terminus to terminus, keeping the tram visible even off route.
  drawOverview(game, canvas, index = mapTrip(game)) {
    const ride = game.ride, line = game.ended ? null : ride?.line, route = game.route, c = route.at(game.tram.s);
    const way = line ? tripPath(ride, index) : game.guide?.coarse ?? section(game, 0, route.length);
    let x0 = c.x, y0 = c.y, x1 = c.x, y1 = c.y;
    for (const [x, y] of way) {
      x0 = Math.min(x0, x); x1 = Math.max(x1, x);
      y0 = Math.min(y0, y); y1 = Math.max(y1, y);
    }
    const scale = 0.75, W = canvas.clientWidth / scale, H = canvas.clientHeight / scale;
    if (!W || !H) return;
    const px = scale * Math.min(2, devicePixelRatio);
    canvas.width = Math.round(W * px);
    canvas.height = Math.round(H * px);
    const g = canvas.getContext('2d');
    g.scale(px, px);
    g.lineCap = g.lineJoin = 'round';
    const k = Math.min((W - 84) / Math.max(1, x1 - x0), (H - 84) / Math.max(1, y1 - y0));
    const tx = (x) => W / 2 + (x - (x0 + x1) / 2) * k, ty = (y) => H / 2 - (y - (y0 + y1) / 2) * k;
    for (const track of game.data.tracks) stroke(g, tx, ty, track.p, '#394840', 2);
    stroke(g, tx, ty, way, game.guide?.coarse && !line ? GUIDE : '#ee6253', 5);

    const next = game.stops[game.nextStop], stops = [];
    if (line) {
      const shown = new Set();
      for (const st of line.stops) {
        if (index !== null && st.trip !== index) continue;
        const active = game.onRun && st.n === next?.n;
        if (!active && shown.has(st.id)) continue;
        shown.add(st.id);
        const p = ride.recPlace(st.s - line.s0);
        const [x, y] = p ? ride.graph.pointAlong(p.edge, 0, p.off) : way.at(-1);
        stops.push({ name: st.name, x, y, next: active });
      }
    } else {
      for (const st of game.stops) stops.push({ ...this.place(route, st, st.target), name: st.name, next: st === next });
    }
    this.drawStops(g, stops, tx, ty, W, H, tx(c.x), ty(c.y), 4);
    arrow(g, tx(c.x), ty(c.y), route.heading(game.tram.s));
  }

  drawStops(g, stops, tx, ty, W, H, cx, cy, r) {
    g.font = '600 20px system-ui';
    const groups = [], dots = [];
    // The next stop stays on top even when the return platform is only a pixel away.
    stops.sort((a, b) => a.next - b.next);
    for (const p of stops) {
      const x = tx(p.x), y = ty(p.y);
      if (x < -50 || x > W + 50 || y < -50 || y > H + 50) continue;
      g.fillStyle = p.next ? '#ffd24a' : '#fff';
      g.beginPath();
      g.arc(x, y, r, 0, Math.PI * 2);
      g.fill();
      let G = groups.find((q) => q.name === p.name && Math.hypot(q.mx - p.x, q.my - p.y) < GROUP_M);
      if (!G) groups.push(G = { name: p.name, mx: p.x, my: p.y, xs: [], ys: [], next: false });
      G.xs.push(x); G.ys.push(y); G.next ||= p.next;
      dots.push({ g: G, x0: x - r, y0: y - r, x1: x + r, y1: y + r });
    }
    return this._labels(g, groups, dots, W, H, cx, cy);
  }

  drawMinimap(game) {
    if (!rectOf(this.mini.canvas).width) return; // (not shown: a small touch screen's layout has none, index.html)
    const g = this.mini, W = MAP_W, R = MAP_R; // metres shown from centre to edge
    const tram = game.tram, route = game.route;
    const c = route.at(tram.s);
    const k = W / 2 / R;
    const tx = (x) => W / 2 + (x - c.x) * k, ty = (y) => W / 2 - (y - c.y) * k;
    const seen = (x, y, m) => x > -m && x < W + m && y > -m && y < W + m;
    let L = this.layer;
    if (!L || L.data !== game.data || Math.abs(c.x - L.cx) > LAYER_REACH || Math.abs(c.y - L.cy) > LAYER_REACH) L = this.tracksLayer(game, c.x, c.y);
    g.clearRect(0, 0, W, W);
    // (whole pixels: a copy between pixels would blur the tracks)
    g.drawImage(L.canvas, Math.round(LAYER_W / 2 + (c.x - L.cx) * k - W / 2), Math.round(LAYER_W / 2 - (c.y - L.cy) * k - W / 2), W, W, 0, 0, W, W);
    g.lineCap = g.lineJoin = 'round';
    const s = tram.s, line = game.onRun || game.ride?.following ? game.ride.line : null;
    const lo = Math.max(0, line?.s0 ?? 0, s - BEHIND), hi = Math.min(route.length, line?.s1 ?? Infinity, s + AHEAD);
    stroke(g, tx, ty, section(game, lo, Math.min(s, hi)), TRAIL, 5);
    stroke(g, tx, ty, section(game, Math.max(s, lo), hi), ROUTE, 6);
    const guide = game.guide;
    L.way = guide?.coarse ?? null;
    if (guide?.way && !guide.arrived) {
      stroke(g, tx, ty, path(game.ride.graph, guide.way.pieces, guide.k, guide.here().off, AHEAD), GUIDE, 3);
    }
    // The radio's selected exit is a separate, short preview (#1254).
    L.pick = game.preview?.coarse ?? null;
    if (L.pick) stroke(g, tx, ty, L.pick, PICK, 4);
    for (const sig of game.signals) {
      if (sig.s < lo || sig.s > hi) continue;
      const p = this.place(route, sig, sig.s), x = tx(p.x), y = ty(p.y);
      if (!seen(x, y, 5)) continue;
      g.fillStyle = sig.state === 'go' ? '#6fe07a' : sig.state === 'warn' ? '#ffb43a' : '#ff4b3e';
      g.fillRect(x - 5, y - 5, 10, 10);
    }
    for (const sw of game.switches) {
      if (sw.s < lo || sw.s > hi) continue;
      const p = this.place(route, sw, sw.s), x = tx(p.x), y = ty(p.y);
      if (!seen(x, y, 10)) continue;
      g.strokeStyle = sw.pos === sw.required ? '#6fe07a' : '#ffb43a';
      g.lineWidth = 3;
      g.beginPath();
      g.arc(x, y, 7, 0, Math.PI * 2);
      g.stroke();
    }
    const stops = [];
    for (const st of game.stops) {
      if (st.target < lo || st.target > hi) continue;
      const p = this.place(route, st, st.target);
      stops.push({ x: p.x, y: p.y, name: st.name, next: st === game.stops[game.nextStop] });
    }
    this.labels = this.drawStops(g, stops, tx, ty, W, W, W / 2, W / 2, 7);
    arrow(g, W / 2, W / 2, route.heading(s));
  }
}
