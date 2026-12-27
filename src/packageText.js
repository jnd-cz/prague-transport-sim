// SPDX-License-Identifier: AGPL-3.0-or-later
// The folder check's report as plain text (#726), one language or both, to be saved, printed or sent (src/packageCheck.js;
// tools/check_package.py). Every word from a contributor's file goes through src/assetText.js clean().
import { clean, metres, number, say, sentence, size } from './assetText.js';

export const verdict = (r, lang) => say(r.stops ? 'pack.stop' : r.looks ? 'pack.look' : 'pack.ready', { stops: number(r.stops, 0, lang), looks: number(r.looks, 0, lang) }, lang);
export const sizeOf = (s, lang) => say('pack.size', { size: s.map((v) => metres(v, lang)).join(' × ') }, lang);
export const numbersOf = (n, lang) => say('pack.numbers', { ...Object.fromEntries(['triangles', 'calls', 'materials', 'textures'].map((k) => [k, number(n[k], 0, lang)])), bytes: size(n.bytes, lang) }, lang);
export const licenceOf = (r, lang) => (r.licence?.ids.length ? say('pack.in', { what: r.licence.ids.map((s) => clean(s)).join(', '), file: r.licence.files.map((s) => clean(s)).join(', ') }, lang) : say('pack.none', {}, lang));
export const creditOf = (r, lang) => (r.credit ? say('pack.in', { what: clean(r.credit.who), file: clean(r.credit.file) }, lang) : say('pack.none', {}, lang));

export function reportText(r, name, lang) {
  const w = (key, facts) => say(key, facts, lang), title = w('pack.head', { name: clean(name) }), out = [title, '='.repeat(title.length), '', verdict(r, lang), '', `${w('pack.licence')}: ${licenceOf(r, lang)}`, `${w('pack.credit')}: ${creditOf(r, lang)}`];
  const list = (findings, pad = '') => { for (const level of ['stop', 'look', 'note']) { const f = findings.filter((x) => x.level === level); if (f.length) out.push('', `${pad}${w(`level.${level}`)}:`, ...f.map((x) => `${pad}- ${sentence(x, lang)}`)); } };
  list(r.findings);
  if (r.models.length) out.push('', w('pack.models'), '-'.repeat(w('pack.models').length));
  for (const m of r.models) {
    out.push('', clean(m.path));
    if (m.numbers) out.push(`  ${m.numbers.size ? `${sizeOf(m.numbers.size, lang)}; ` : ''}${numbersOf(m.numbers, lang)}`);
    if (m.says) out.push(`  ${w('pack.says', { who: clean(m.says) })}`);
    if (m.findings.length) list(m.findings, '  '); else out.push(`  ${w('pack.fine')}`);
  }
  const sum = w('pack.sum', { n: number(r.files.length, 0, lang), bytes: size(r.bytes, lang) });
  out.push('', sum, '-'.repeat(sum.length), ...r.files.map((f) => `- ${clean(f.path)}: ${w(`kind.${f.kind ?? 'none'}`)}, ${size(f.bytes, lang)}`), '', w('pack.foot'), '');
  return out.join('\n');
}
// (Czech first, as the guides)
export const bothTexts = (r, name) => ['cs', 'en'].map((lang) => reportText(r, name, lang)).join('\n\n');
