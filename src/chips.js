// SPDX-License-Identifier: AGPL-3.0-or-later
// The assist chips under the top bar (src/hud.js draws them; #1469): what each says, in their order of importance, and
// how many the screen has room for.
//
// What needs the driver to do something comes first, what only informs gives way: a signal not at go, a switch lying
// wrong, the contact that sets it, a tram close ahead, a limit ahead below the speed, a stop asked for, the doors; then
// the limits and trams further on, a signal at go, a switch and a contact as they should be, a request stop to pass, the
// autopilot, the gradient. There is no number of chips: they fill one row, on a narrow screen two (ROWS), and one that
// does not fit is left out. A signal at stop or ending and a wrong switch are shown whatever the room.
//
// A text is short: a sign for a word where the screen already uses it (✋ a request stop's in the top bar, the arrows of
// the switch's lamps), and what the top bar or a lamp says is not said again. A key is named from the table
// (src/keys.js), none on a touch screen, whose own button shows then (src/touch.js).
import { t } from './i18n.js';
import { keyOf } from './keys.js';

const NARROW = 600, ROWS = [2, 1]; // rows of chips where the room is under NARROW px, and else
const GAP = { touch: 4, desk: 8 }, SIDES = { touch: 18, desk: 28 }; // px between chips, and a chip's padding and borders (index.html, src/panel.css)
const hhmm = (s) => `${Math.floor(s / 3600) % 24}:${String(Math.floor(s / 60) % 60).padStart(2, '0')}`;
const arrow = (side) => t(`dir.${side}`).split(' ')[0];

// The chips for this moment, the most important first: { id, text, kind ('ok', 'bad' or ''), must }.
// near: { st the next stop, sw the next switch, ct the next contact, ahead the limit ahead { v, d } or null, ready
// whether the doors may close, touch whether the touch controls are on }
export function chipsOf(game, assist, { st, sw, ct, ahead, ready, touch }) {
  const { tram } = game, act = [], info = [];
  const by = (action) => (touch ? '' : ` (${keyOf(action, t('kbd.space'))})`);
  const add = (list, id, text, kind = '', must = false) => list.push({ id, text, kind, must });
  if (assist) {
    const sig = game.signals.find((g) => g.s > tram.s - 1);
    if (sig && sig.s - tram.s < 220) {
      const d = Math.round(sig.s - tram.s), go = sig.state === 'go', dir = sig.show?.goDir;
      const way = sig.state !== 'stop' && ['left', 'straight', 'right'].includes(dir) ? ` ${arrow(dir)}` : '';
      const text = sig.gauntlet ? t('chip.gauntlet', { d, state: t(go ? 'gaunt.go' : 'gaunt.wait') })
        : t('chip.signal', { d, state: t(`sig.${sig.state}`) }) + way;
      add(go ? info : act, 'signal', text, go ? 'ok' : 'bad', !go);
    }
    if (sw && sw.s - tram.s < 260) {
      // (a free ride's junction corner names both: it may lie left and need right, src/rideGame.js)
      const need = sw.needSide ?? (sw.required === 'straight' ? 'straight' : sw.divSide);
      const cur = sw.curSide ?? (sw.pos === 'straight' ? 'straight' : sw.divSide);
      const ok = need === cur;
      // who sets it: the radio by itself, the way picked on its selector, or the key that picks one (the city's, src/rideGame.js)
      const radio = sw.sel ? ` · IRC ${arrow(sw.sel)}` : !sw.auto ? '' : game.opts.autoIrc ? ' · IRC' : game.throwSwitch && !touch ? ` · IRC: ${keyOf('panel')}` : '';
      const iron = ok || sw.auto || !sw.passedContact ? '' : t('chip.crowbar') + by('crowbar');
      const vars = { d: Math.round(sw.s - tram.s), need: arrow(need), cur: arrow(cur) };
      add(ok ? info : act, 'switch', t(ok ? 'chip.switch' : 'chip.switchWrong', vars) + radio + iron, ok ? 'ok' : 'bad', !ok);
    }
    if (ct && ct.contact - tram.panto < 120) {
      const how = t(ct.required !== 'straight' ? 'chip.power' : game.heatingDraws() ? 'chip.coastCut' : 'chip.coast', { key: touch ? t('tb.cutout') : keyOf('cutout') });
      const ok = game.contactCurrent() === (ct.required !== 'straight');
      add(ok ? info : act, 'contact', t('chip.contactNext', { d: Math.max(0, Math.round(ct.contact - tram.panto)), how }), ok ? 'ok' : 'bad');
    }
    const gap = game.tramAheadGap();
    // (at a terminus, whom we wait behind and when that one leaves: no fault of ours, so not in the warning colour)
    const wait = gap !== null ? game.waitsBehind?.(gap) : null;
    if (wait) add(gap < 25 ? act : info, 'tram', t(wait.late > 60 ? 'chip.tramWaitsLate' : 'chip.tramWaits', { run: wait.run, time: hhmm(wait.dep), d: Math.max(0, Math.round(gap)) }), '');
    else if (gap !== null && gap < 150) add(gap < 25 ? act : info, 'tram', t('chip.tramAhead', { d: Math.max(0, Math.round(gap)) }), gap < 25 ? 'bad' : '');
    if (ahead) add(tram.v * 3.6 > ahead.v ? act : info, 'limit', t('chip.limit', { v: ahead.v, d: Math.round(ahead.d) }));
    if (st && st.request && st.target - tram.s < 300 && st.target - tram.s > 0) {
      const need = st.waiting > 0 || st.alightFrac > 0;
      add(need ? act : info, 'request', t(need ? 'chip.requestNeed' : 'chip.requestNone'), need ? 'bad' : 'ok');
    }
    if (ready && game.doorState === 'open') add(act, 'doors', t('chip.allAboard') + by('doors'), 'ok');
    else if (st && !st.served && game.atPlatform && Math.abs(tram.v) < 0.1 && game.doorState === 'closed') add(act, 'doors', t('chip.atPlatform') + by('doors'), 'ok');
  }
  if (game.autopilot) add(info, 'autopilot', t('chip.autopilot') + by('autopilot'), 'ok');
  if (assist && Math.abs(tram.grade) > 0.035) add(info, 'grade', t(tram.grade > 0 ? 'chip.uphill' : 'chip.downhill', { g: Math.abs(Math.round(tram.grade * 1000)) }));
  // (what may not be left out before the rest that needs an action; the information as tested above, the limit and the
  // tram ahead before what is as it should be)
  const RANK = ['tram', 'limit', 'signal', 'switch', 'contact', 'request', 'autopilot', 'grade'];
  return [...act.filter((c) => c.must), ...act.filter((c) => !c.must), ...info.sort((a, b) => RANK.indexOf(a.id) - RANK.indexOf(b.id))];
}

// Those that fit into `room` px, laid out as the page wraps them; `width(text)`: a chip's px
export function fitChips(chips, room, gap, width) {
  const rows = room < NARROW ? ROWS[0] : ROWS[1], out = [];
  let row = 1, x = 0;
  for (const c of chips) {
    const w = Math.min(room, width(c.text)), next = x > 0 && x + gap + w > room;
    if (next && row === rows && !c.must) continue;
    if (next) { row++; x = 0; }
    x += (x > 0 ? gap : 0) + w;
    out.push(c);
  }
  return out;
}

// A chip's width by its text, every number counted as three figures, so a chip does not come and go as its metres run down
const widths = new Map();
let pen = null;
const widthOf = (touch) => (text) => {
  const key = `${touch ? 12 : 13}|${text.replace(/\d+/g, '000')}`;
  let w = widths.get(key);
  if (w === undefined) {
    pen ??= document.createElement('canvas').getContext('2d');
    pen.font = `${touch ? 12 : 13}px system-ui, -apple-system, "Segoe UI", Roboto, sans-serif`;
    widths.set(key, w = Math.ceil(pen.measureText(key.slice(3)).width) + SIDES[touch ? 'touch' : 'desk']);
  }
  return w;
};

// The chips to draw now. The room: beside the pause button and the mirror on a touch screen (src/touch.js --head), else
// half the window: #assist stands at left: 50 % (index.html), so its row wraps there, and on 1280 px the minimap begins
// 17 px past it. Counted at 80 % before, a second row lay under the button to skip a wait (#1608)
export function chipsShown(game, assist, near) {
  const room = near.touch ? parseFloat(document.body.style.getPropertyValue('--head')) || innerWidth * 0.8 : innerWidth * 0.5;
  const said = game.prompted; // (what a prompt over the desk says now, the lesson's or the ride's strip: not said twice, #1450)
  const chips = chipsOf(game, assist, near).filter((c) => !said?.has(c.id === 'contact' ? 'switch' : c.id));
  return fitChips(chips, room, GAP[near.touch ? 'touch' : 'desk'], widthOf(near.touch));
}
