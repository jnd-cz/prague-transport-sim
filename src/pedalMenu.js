// SPDX-License-Identifier: AGPL-3.0-or-later
import { t, onLangChange } from './i18n.js';
import { capturePedal, getPedalCalibration, pedalDevice, pedalTravel, setPedalCalibration } from './pedals.js';

export function initPedalMenu(keep) {
  const select = document.getElementById('pedalDevice');
  const capture = document.getElementById('pedalCapture');
  const clear = document.getElementById('pedalClear');
  const status = document.getElementById('pedalStatus');
  const steps = ['rest', 'drive', 'brake', 'both', 'release'];
  let draft = {}, step = 0, selected = '', message = '';

  const devices = () => {
    try { return Array.from(navigator.getGamepads()).filter((g) => g?.connected && g.axes.length >= 2); }
    catch { return []; }
  };
  const keyOf = (g) => JSON.stringify([g.index, pedalDevice(g)]);
  const restart = () => { draft = {}; step = 0; message = ''; };
  const paint = () => {
    const saved = getPedalCalibration();
    const available = !!select.value;
    capture.disabled = !available;
    clear.disabled = !saved;
    status.textContent = [
      saved && t('pedals.saved', { name: saved.name, drive: saved.drive.axis, brake: saved.brake.axis }),
      message && t(`pedals.${message}`),
      t(available ? `pedals.${steps[step]}` : 'pedals.noDevice'),
    ].filter(Boolean).join(' ');
  };
  function refresh() {
    const pads = devices();
    select.replaceChildren(...pads.map((g) => new Option(g.id, keyOf(g))));
    if (pads.some((g) => keyOf(g) === selected)) select.value = selected;
    if (select.value !== selected) restart();
    selected = select.value;
    paint();
  }
  select.addEventListener('change', () => { selected = select.value; restart(); paint(); });
  capture.addEventListener('click', () => {
    const g = devices().find((device) => keyOf(device) === selected);
    if (!g) { restart(); refresh(); return; }
    message = '';
    if (step === 0) draft.rest = Array.from(g.axes);
    else if (step === 1 || step === 2) {
      const field = steps[step];
      const axis = capturePedal(draft.rest, Array.from(g.axes));
      if (!axis || axis.axis === draft.drive?.axis) {
        restart();
        message = 'separate';
        paint();
        return;
      }
      draft[field] = axis;
    } else {
      const drive = pedalTravel(g.axes, draft.drive), brake = pedalTravel(g.axes, draft.brake);
      if (step === 3 && !(drive >= 0.75 && brake >= 0.75)) { message = 'tryBoth'; paint(); return; }
      if (step === 4) {
        const nearRest = [draft.drive, draft.brake].every(({ axis, rest, full }) =>
          Math.abs(g.axes[axis] - rest) <= 0.02 * Math.abs(full - rest));
        if (drive !== 0 || brake !== 0 || !nearRest) { message = 'tryRelease'; paint(); return; }
        setPedalCalibration({ device: pedalDevice(g), name: g.id, drive: draft.drive, brake: draft.brake }, keep());
        restart();
        paint();
        return;
      }
    }
    step++;
    paint();
  });
  clear.addEventListener('click', () => { setPedalCalibration(null, keep()); restart(); paint(); });
  document.getElementById('tabControls').addEventListener('open', refresh);
  window.addEventListener('gamepadconnected', refresh);
  window.addEventListener('gamepaddisconnected', refresh);
  onLangChange(paint);
}
