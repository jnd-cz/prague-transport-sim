// SPDX-License-Identifier: AGPL-3.0-or-later
// The button that skips a wait on a run (#1261 step 6), under the top bar; when it is offered, how fast it goes and where
// it ends are src/skipRules.js's, given from here too.
export * from './skipRules.js';

const mmss = (s) => `${Math.floor(Math.max(0, s) / 60)}:${String(Math.floor(Math.max(0, s) % 60)).padStart(2, '0')}`;
export { mmss };

// the button under the top bar: offered, or the skip running (its pace and the time to the departure)
export class SkipButton {
  constructor(onClick) {
    const css = document.createElement('style');
    css.textContent = `#skipWait { position: fixed; top: 122px; left: 50%; transform: translateX(-50%); z-index: 6; font: 600 14px/1.2 system-ui, sans-serif;
  color: #e8efe9; background: rgba(15,20,17,.86); border: 1px solid #000; border-radius: 6px; padding: 6px 14px; cursor: pointer }
#skipWait.on { background: rgba(160,110,20,.9) }
body.touch #skipWait { top: 92px }`;
    document.head.appendChild(css);
    this.el = document.createElement('button');
    this.el.id = 'skipWait';
    this.el.hidden = true;
    this.el.onclick = (e) => { e.currentTarget.blur(); onClick(); };
    document.body.appendChild(this.el);
    this.text = null;
  }

  // `text` null: hidden
  show(text, on = false) {
    if (text === this.text && on === this.el.classList.contains('on')) return;
    this.text = text;
    this.el.hidden = text === null;
    this.el.textContent = text ?? '';
    this.el.classList.toggle('on', on);
  }
}
