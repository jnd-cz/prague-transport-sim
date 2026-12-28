// SPDX-License-Identifier: AGPL-3.0-or-later
// The folder check's report as plain text (#726), one language or both, to be saved, printed or sent (src/packageCheck.js;
// tools/check_package.py). A model is told of in the words of the viewer's own summary (src/assetText.js toFix, the `r.*` and
// `s.*` words). Every word from a contributor's file goes through src/assetText.js clean().
import { clean, metres, number, say, sentence, size, toFix } from './assetText.js';

export const verdict = (r, lang) => say(r.stops ? 'pack.stop' : r.looks ? 'pack.look' : 'pack.ready', { stops: number(r.stops, 0, lang), looks: number(r.looks, 0, lang) }, lang);
// a model's numbers, [what, how much], in the order of the viewer's table
export const numbersOf = (n, lang) => [['file', size(n.bytes, lang)], ...['triangles', 'vertices', 'calls', 'materials', 'textures'].map((k) => [k, number(n[k], 0, lang)]),
  ...(n.size ? [['size', `${n.size.map((v) => metres(v, lang)).join(' × ')} m`]] : [])].map(([k, v]) => `${say(`r.${k}`, {}, lang)}: ${v}`);
export const licenceOf = (r, lang) => (r.licence?.ids.length ? say('pack.in', { what: r.licence.ids.map((s) => clean(s)).join(', '), file: r.licence.files.map((s) => clean(s)).join(', ') }, lang) : say('pack.none', {}, lang));
export const creditOf = (r, lang) => (r.credit ? say('pack.in', { what: clean(r.credit.who), file: clean(r.credit.file) }, lang) : say('pack.none', {}, lang));
// the findings under their headings, [[heading, findings]]: of the folder what is to fix and what is worth a look apart; of a
// model both together, as in the viewer
export const parted = (findings, model, lang) => [[say('s.fix', {}, lang), findings.filter((f) => f.level === 'stop' || (model && f.level === 'look'))],
  [say('level.look', {}, lang), findings.filter((f) => !model && f.level === 'look')], [say('level.note', {}, lang), findings.filter((f) => f.level === 'note')]].filter(([, f]) => f.length);

export function reportText(r, name, lang) {
  const w = (key, facts) => say(key, facts, lang), under = (s) => [s, '-'.repeat(s.length)], title = w('pack.head', { name: clean(name) });
  const out = [title, '='.repeat(title.length), '', verdict(r, lang), '', `${w('pack.licence')}: ${licenceOf(r, lang)}`, `${w('pack.credit')}: ${creditOf(r, lang)}`];
  for (const [head, found] of parted(r.findings, false, lang)) out.push('', head, ...found.map((f) => `- ${sentence(f, lang)}`));
  for (const m of r.models) {
    const notes = m.findings.filter((f) => f.level === 'note');
    out.push('', ...under(clean(m.path)), ...toFix(m.findings.filter((f) => f.level !== 'note'), lang), ...(notes.length ? [w('level.note'), ...notes.map((f) => `- ${sentence(f, lang)}`)] : []));
    if (m.numbers) out.push(numbersOf(m.numbers, lang).join('; '));
    if (m.says) out.push(w('pack.says', { who: clean(m.says) }));
  }
  out.push('', ...under(w('pack.sum', { n: number(r.files.length, 0, lang), bytes: size(r.bytes, lang) })), ...r.files.map((f) => `- ${clean(f.path)}: ${w(`kind.${f.kind ?? 'none'}`)}, ${size(f.bytes, lang)}`), '', w('s.expects'), '', w('pack.foot'), '');
  return out.join('\n');
}
// (Czech first, as the guides)
export const bothTexts = (r, name) => ['cs', 'en'].map((lang) => reportText(r, name, lang)).join('\n\n');
