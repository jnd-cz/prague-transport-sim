// SPDX-License-Identifier: AGPL-3.0-or-later
// The strip over "Take a ride" (#1450): one line over the desk (the messages have the place under the top bar) while
// the autopilot drives the first screen's ride, naming the two things to try: change the view, take over. Each is a button that does it (a touch screen has no key),
// with the key beside it read from the keys' table as the strip is drawn (src/keys.js keyOf: a key changed there
// changes the strip; no letter stands in a text). The ride's line and end stop are the build's data, set as text.
// While the ride is only watched (the page's `body.watching`, src/cityDrive.js) the desk and the touch
// buttons are away and the strip stands at the bottom: nothing to drive with is shown until the takeover. The touch
// buttons' pause stays: a phone has no other way to the menu.
import { t, onLangChange } from './i18n.js';
import { KEYS } from './keys.js';
import { controlNames } from './controlName.js';

const CSS = `#rideStrip { position: fixed; bottom: calc(var(--dashH) + 76px); left: 50%; transform: translateX(-50%); z-index: 6; display: flex; align-items: center; gap: 10px;
  flex-wrap: wrap; justify-content: center; max-width: calc(100vw - 24px); font: 600 14px/1.2 system-ui, sans-serif; color: #e8efe9;
  background: rgba(15,20,17,.88); border: 1px solid #000; border-radius: 8px; padding: 8px 14px }
#rideStrip[hidden] { display: none }
body.watching #dash, body.watching #touch > :not(.pause) { display: none !important }
body.watching #rideStrip { bottom: 28px }
#rideStrip button { display: inline-flex; align-items: center; gap: 6px; cursor: pointer; font: inherit; padding: 5px 10px }
#rideStrip button.done { opacity: .6 }
#rideStrip kbd { font: 700 12px/1 system-ui, sans-serif; padding: 3px 6px; border: 1px solid #6b7a70; border-radius: 4px; background: #2c3631 }`;
const ITEMS = [['view', 'strip.view'], ['autopilot', 'strip.take']]; // [the action (src/keys.js), its text]

export class RideStrip {
  // `device()`: { touch, pad }, what the player drives with now (src/controlName.js)
  constructor(device = () => ({})) {
    this.device = device;
    document.head.append(Object.assign(document.createElement('style'), { textContent: CSS }));
    this.el = Object.assign(document.createElement('div'), { id: 'rideStrip', hidden: true });
    this.el.setAttribute('role', 'status');
    document.body.append(this.el);
    this.ride = null; // { line, to }: the ride shown, or null
    this.tried = new Set();
    onLangChange(() => this.draw());
  }

  // the strip for a ride of `line` to stop `to`, or null: taken away
  show(ride) {
    this.ride = ride;
    this.tried.clear();
    this.draw();
  }

  get shown() { return !!this.ride; }

  // an action tried (the view changed): its button dimmed
  done(action) {
    if (this.tried.has(action)) return;
    this.tried.add(action);
    this.draw();
  }

  draw() {
    const R = this.ride;
    this.el.hidden = !R;
    if (!R) { this.el.replaceChildren(); return; }
    const head = Object.assign(document.createElement('span'), { textContent: t('strip.ride', { line: R.line, to: R.to }) });
    const buttons = ITEMS.map(([action, text]) => {
      const b = Object.assign(document.createElement('button'), { type: 'button' });
      b.dataset.action = action;
      b.classList.toggle('done', this.tried.has(action));
      // (on a touch screen the button itself is the control: no key beside it)
      const dev = this.device();
      b.append(...(dev.touch ? [] : controlNames(action, dev)).map((name) => Object.assign(document.createElement('kbd'), { textContent: name })), t(text));
      // (as the touch buttons send theirs, src/touch.js: the action's own key, so it does what the key does)
      b.addEventListener('click', (e) => { e.currentTarget.blur(); window.dispatchEvent(new KeyboardEvent('keydown', { key: KEYS[action][0], bubbles: true })); });
      return b;
    });
    this.el.replaceChildren(head, ...buttons);
  }
}
