// SPDX-License-Identifier: AGPL-3.0-or-later
// An action's control as a prompt names it (#1450: "on a pad or a touch screen it names that control"): on a touch
// screen the desk's control by the label printed on it (src/panel.js deskLabel: "DVEŘE II"), else the touch button's
// own label (src/touch.js MAIN and SIDE: "J1–5"), no keyboard key; with a gamepad
// connected the pad's button (src/gamepad.js BUTTONS; the triggers for drive and brake) before the keyboard's key;
// else the key (src/keys.js). Read from those tables as a prompt is drawn, so a mapping changed there changes the
// prompt. An action the device has no control for names none (coasting on a touch screen is a finger lifted).
import { t } from './i18n.js';
import { KEYS, keyOf, actionOf } from './keys.js';
import { deskLabel } from './panel.js';
import { BUTTONS, PAD_NAME, LT, RT } from './gamepad.js';
import { MAIN, SIDE } from './touch.js';

// `device`: { touch (the touch controls shown), pad (a gamepad connected) }. The names to show, in order: [] for none.
export function controlNames(action, { touch = false, pad = false } = {}) {
  if (touch) {
    const desk = deskLabel(KEYS[action][0]);
    if (desk) return [desk];
    const b = [...MAIN, ...SIDE].find(([key]) => actionOf(key) === action);
    return b ? [b[1].startsWith('tb.') ? t(b[1]) : b[1]] : [];
  }
  const out = [];
  if (pad) {
    const i = action === 'drive' ? RT : action === 'brake' ? LT : Object.keys(BUTTONS).find((k) => actionOf(BUTTONS[k][0]) === action);
    if (i !== undefined && PAD_NAME[i]) out.push(PAD_NAME[i]);
  }
  out.push(keyOf(action, t('kbd.space')));
  return out;
}
