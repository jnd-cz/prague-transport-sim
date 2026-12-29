// SPDX-License-Identifier: AGPL-3.0-or-later
// The lesson's prompt over the desk (#1450, src/lesson.js): one line, the step's number, what to do, the controls of
// its actions read from their tables as it is drawn, each where the text names its action (`{doors}`: "Close the
// doors [D] and drive on [W]", the maintainer, 2026-12-26), else after the text (src/controlName.js: the key, a pad's button before it, or on a
// touch screen the touch button's label; a mapping changed there changes the prompt; no letter stands in a text),
// and Skip. The lesson's end is said in the same box for a few seconds, with no step's number and no Skip (`say`:
// the message at the top was small and under the minimap, the maintainer's yes of 2026-12-26). On a touch screen it stands under the top bar and the mirror, clear of the pedals. A stop's name is the build's data,
// set as text.
import { t, onLangChange } from './i18n.js';
import { controlNames } from './controlName.js';

const CSS = `#lessonPrompt { position: fixed; bottom: calc(var(--dashH) + 76px); left: 50%; transform: translateX(-50%); z-index: 6; display: flex;
  align-items: center; gap: 12px; max-width: min(760px, calc(100vw - 24px)); font: 600 16px/1.35 system-ui, sans-serif; color: #f2f6f0;
  background: rgba(15,20,17,.92); border: 1px solid #000; border-left: 5px solid #d43; border-radius: 8px; padding: 10px 14px }
#lessonPrompt[hidden] { display: none }
#lessonPrompt .n { color: var(--dim); font-size: 13px; white-space: nowrap }
#lessonPrompt .what { flex: 1 1 auto }
#lessonPrompt kbd { font: 700 13px/1 system-ui, sans-serif; padding: 3px 7px; margin: 0 3px; border: 1px solid #6b7a70; border-radius: 4px; background: #2c3631; white-space: nowrap }
#lessonPrompt button { cursor: pointer; font: inherit; font-size: 13px; padding: 5px 10px; white-space: nowrap }
body.touch #lessonPrompt { bottom: auto; top: calc(var(--mirror, 98px) * 1.27 + 34px); font-size: 14px; padding: 8px 10px; gap: 8px }`;

export class LessonPrompt {
  // `onSkip()`: the Skip button; `device()`: { touch, pad }, what the player drives with now
  constructor(onSkip, device = () => ({})) {
    this.device = device;
    document.head.append(Object.assign(document.createElement('style'), { textContent: CSS }));
    this.el = Object.assign(document.createElement('div'), { id: 'lessonPrompt', hidden: true });
    this.el.setAttribute('role', 'status');
    this.el.setAttribute('aria-live', 'polite');
    document.body.append(this.el);
    this.onSkip = onSkip;
    this.prompt = null;
    this.note = null; // (the lesson's end said: { text, vars })
    this.timer = 0;
    this.covered = false;
    onLangChange(() => this.draw());
  }

  // the prompt (src/lesson.js `prompt`), or null: taken away
  show(prompt) { this.prompt = prompt; this.note = null; clearTimeout(this.timer); this.draw(); }

  // a last word in the prompt's place for `seconds` (the i18n key and its values; a stop's name set as text)
  say(text, vars, seconds) {
    this.prompt = null;
    this.note = { text, vars };
    clearTimeout(this.timer);
    this.timer = setTimeout(() => { this.note = null; this.draw(); }, seconds * 1000);
    this.draw();
  }

  // the menu or an end screen over the ride: not shown meanwhile
  cover(on) { if (on !== this.covered) { this.covered = on; this.el.hidden = on || !(this.prompt || this.note); } }

  draw() {
    const P = this.prompt, N = this.note;
    this.el.hidden = this.covered || !(P || N);
    if (!P) {
      delete this.el.dataset.step;
      this.el.replaceChildren(...(N ? [Object.assign(document.createElement('span'), { className: 'what', textContent: t(N.text, N.vars) })] : []));
      return;
    }
    this.el.dataset.step = P.id;
    const n = Object.assign(document.createElement('span'), { className: 'n', textContent: `${P.n} / ${P.of}` });
    const what = Object.assign(document.createElement('span'), { className: 'what' });
    const dev = this.device(), placed = new Set();
    const names = (a) => controlNames(a, dev).map((name) => Object.assign(document.createElement('kbd'), { textContent: name }));
    // (the text's `{action}` marks stand where their controls go; a stop's name is in it by now, as text)
    t(P.text, P.vars).split(/\{(\w+)\}/).forEach((part, i) => {
      if (i % 2 === 0) { if (part) what.append(part); return; }
      if (!P.keys.includes(part)) { what.append(`{${part}}`); return; }
      placed.add(part);
      what.append(...names(part));
    });
    for (const a of P.keys) if (!placed.has(a)) what.append(...names(a));
    const skip = Object.assign(document.createElement('button'), { type: 'button', id: 'lessonSkip', textContent: t('lesson.skip') });
    skip.addEventListener('click', (e) => { e.currentTarget.blur(); this.onSkip(); });
    this.el.replaceChildren(n, what, skip);
  }
}
