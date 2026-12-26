// SPDX-License-Identifier: AGPL-3.0-or-later
// The lesson's prompt over the desk (#1450, src/lesson.js): one line, the step's number, what to do, the controls of
// its actions read from their tables as it is drawn (src/controlName.js: the key, a pad's button before it, or on a
// touch screen the touch button's label; a mapping changed there changes the prompt; no letter stands in a text),
// and Skip. On a touch screen it stands under the top bar and the mirror, clear of the pedals. A stop's name is the build's data,
// set as text.
import { t, onLangChange } from './i18n.js';
import { controlNames } from './controlName.js';

const CSS = `#lessonPrompt { position: fixed; bottom: calc(var(--dashH) + 76px); left: 50%; transform: translateX(-50%); z-index: 6; display: flex;
  align-items: center; gap: 12px; max-width: min(760px, calc(100vw - 24px)); font: 600 16px/1.35 system-ui, sans-serif; color: #f2f6f0;
  background: rgba(15,20,17,.92); border: 1px solid #000; border-left: 5px solid #d43; border-radius: 8px; padding: 10px 14px }
#lessonPrompt[hidden] { display: none }
#lessonPrompt .n { color: var(--dim); font-size: 13px; white-space: nowrap }
#lessonPrompt .what { flex: 1 1 auto }
#lessonPrompt kbd { font: 700 13px/1 system-ui, sans-serif; padding: 3px 7px; margin-left: 6px; border: 1px solid #6b7a70; border-radius: 4px; background: #2c3631; white-space: nowrap }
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
    this.covered = false;
    onLangChange(() => this.draw());
  }

  // the prompt (src/lesson.js `prompt`), or null: taken away
  show(prompt) { this.prompt = prompt; this.draw(); }

  // the menu or an end screen over the ride: not shown meanwhile
  cover(on) { if (on !== this.covered) { this.covered = on; this.el.hidden = on || !this.prompt; } }

  draw() {
    const P = this.prompt;
    this.el.hidden = this.covered || !P;
    if (!P) { this.el.replaceChildren(); return; }
    this.el.dataset.step = P.id;
    const n = Object.assign(document.createElement('span'), { className: 'n', textContent: `${P.n} / ${P.of}` });
    const what = Object.assign(document.createElement('span'), { className: 'what', textContent: t(P.text, P.vars) });
    const dev = this.device();
    for (const a of P.keys) for (const name of controlNames(a, dev)) what.append(Object.assign(document.createElement('kbd'), { textContent: name }));
    const skip = Object.assign(document.createElement('button'), { type: 'button', id: 'lessonSkip', textContent: t('lesson.skip') });
    skip.addEventListener('click', (e) => { e.currentTarget.blur(); this.onSkip(); });
    this.el.replaceChildren(n, what, skip);
  }
}
