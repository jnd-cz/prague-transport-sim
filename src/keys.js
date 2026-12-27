// SPDX-License-Identifier: AGPL-3.0-or-later
// The keyboard's actions, one table (#896): src/input.js's key handler reads which action a key is (actionOf), and
// the menu's Controls tab lists them from the same table (ROWS), so a key changed here changes the game and the
// list together; a remapping later only writes this table. Keys are KeyboardEvent.key, lower-cased. The number
// keys (a step, with Shift a brake step) and the indicators go by the key's place (e.code), the same on Czech and
// English keyboards, so they are shown here but read in src/input.js by their code.
export const KEYS = {
  drive: ['w', 'arrowup'], brake: ['s', 'arrowdown'], emergency: [' '], neutral: ['n'], park: ['r'], sand: ['a'],
  lookLeft: ['q', 'arrowleft'], lookRight: ['e', 'arrowright'], zoom: ['g'], mirror: ['z'], panel: ['tab'],
  heatSaloon: ['h'], heatCab: ['k'], heatFlap: ['f'], cutout: ['c'], switchBtn: ['y'],
  doors: ['d'], frontDoor: ['u'], bell: ['b'], crowbar: ['x'], lights: ['l'],
  mainOff: ['end'], mainRun: ['insert'], mainStart: ['home'], rescue: ['backspace'], exterior: ['j'],
  forward: ['pageup'], directionZero: ['delete'], reverse: ['pagedown'],
  view: ['v'], autopilot: ['o'], skipWait: ['t'], routeMap: ['f2'], help: ['f1'], mute: ['m'], pause: ['p', 'escape'], report: ['f9'],
  indicateLeft: [','], indicateRight: ['.'], hazard: ['/'], // (read by e.code in src/input.js: named here for the pad)
  debug: ['f8'], inspect: ['i'], // (dev tools, not in the list)
};

// the Controls tab's rows: [its text (src/i18n.js), the actions it shows]; one action shows all its keys, several
// show the first key of each ("Q / E"); `show` stands for keys read by their place
export const ROWS = [
  ['k.drive', ['drive']], ['k.brake', ['brake']], ['k.emerg', ['emergency']], ['k.rescue', ['rescue']], ['k.neutral', ['neutral']],
  ['k.digits', [], '1–5'], ['k.park', ['park']], ['k.sand', ['sand']], ['k.look', ['lookLeft', 'lookRight']],
  ['k.main', ['mainOff', 'mainRun', 'mainStart']], ['k.direction', ['forward', 'directionZero', 'reverse']], ['k.exterior', ['exterior']],
  ['k.zoom', ['zoom']], ['k.mirror', ['mirror']], ['k.panel', ['panel']], ['k.heat', ['heatSaloon', 'heatCab', 'heatFlap']],
  ['k.cutout', ['cutout']], ['k.switchBtn', ['switchBtn']], ['k.doors', ['doors']], ['k.frontDoor', ['frontDoor']],
  ['k.bell', ['bell']], ['k.crowbar', ['crowbar']], ['k.lights', ['lights']], ['k.indicators', [], ', . /'],
  ['k.view', ['view']], ['k.autopilot', ['autopilot']], ['k.skipWait', ['skipWait']], ['k.map', ['routeMap']], ['k.help', ['help']], ['k.mute', ['mute']], ['k.pause', ['pause']], ['k.report', ['report']],
];

// the rows the Controls tab shows first (#1450): what a first drive needs; the others are folded under them
export const BASIC = ['k.drive', 'k.brake', 'k.neutral', 'k.emerg', 'k.doors', 'k.bell', 'k.look', 'k.view', 'k.autopilot', 'k.map', 'k.pause'];

// the action of a key (KeyboardEvent.key), or null
export function actionOf(key) {
  const k = String(key).toLowerCase();
  for (const [a, ks] of Object.entries(KEYS)) if (ks.includes(k)) return a;
  return null;
}
export const is = (key, action) => KEYS[action].includes(String(key).toLowerCase());

const NAMES = { backspace: 'Backspace', end: 'End', insert: 'Ins', home: 'Home', pageup: 'PgUp', delete: 'Del', pagedown: 'PgDn', arrowup: '↑', arrowdown: '↓', arrowleft: '←', arrowright: '→', escape: 'Esc', tab: 'Tab' };
// a key as the list shows it; space: the word for it in the player's language
export const keyName = (k, space = 'Space') => (k === ' ' ? space : NAMES[k] ?? k.toUpperCase());
// an action's key as a message or a prompt shows it (its first): read as the text is drawn, so a key changed in the
// table changes the text (#1450: a text names the action, never a letter)
export const keyOf = (action, space = 'Space') => keyName(KEYS[action][0], space);

// a row's keys as shown: "W / ↑", "Q / E", "1–5"
export function rowKeys([, actions, show], space) {
  if (show) return show;
  const ks = actions.length === 1 ? KEYS[actions[0]] : actions.map((a) => KEYS[a][0]);
  return ks.map((k) => keyName(k, space)).join(' / ');
}
