// SPDX-License-Identifier: AGPL-3.0-or-later
// Help in the menu (#330): the player's guide from README.md (Czech) or README.en.md (English), one source for
// the repository and the game. Shown is what stands between the two markers; the renderer knows only the
// Markdown those files use: headings, paragraphs, lists with one nested level, tables, bold, italics, code, links.
// The same panel shows what's new in each alpha (#931): CHANGELOG.md (Czech) or CHANGELOG.en.md.
import { t, getLang, onLangChange } from './i18n.js';

export const FILES = { help: { cs: 'README.md', en: 'README.en.md' }, news: { cs: 'CHANGELOG.md', en: 'CHANGELOG.en.md' } };
const OPEN = '<!-- help -->', CLOSE = '<!-- /help -->';

const esc = (s) => s.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');

export function helpPart(md) {
  const a = md.indexOf(OPEN), b = md.indexOf(CLOSE);
  return a < 0 || b < a ? '' : md.slice(a + OPEN.length, b).trim();
}

function inline(s) {
  // code first: nothing inside it is read as Markdown (\u0000 keeps its place through the rest)
  const code = [];
  let h = esc(s).replace(/`([^`]+)`/g, (_, c) => { code.push(c); return `\u0000${code.length - 1}\u0000`; });
  h = h.replace(/\*\*(.+?)\*\*/g, '<b>$1</b>').replace(/(^|[\s(])\*([^*\s][^*]*)\*/g, '$1<i>$2</i>')
    .replace(/\[([^\]]+)\]\((https?:[^)\s]+)\)/g, '<a href="$2" target="_blank" rel="noopener">$1</a>')
    .replace(/\[([^\]]+)\]\([^)]*\)/g, '$1'); // (a link within the repository leads nowhere on the site)
  return h.replace(/\u0000(\d+)\u0000/g, (_, i) => `<kbd>${code[+i]}</kbd>`);
}

const cells = (l) => l.trim().replace(/^\||\|$/g, '').split('|').map((c) => inline(c.trim()));

export function renderMarkdown(md) {
  const lines = md.split(/\r?\n/), out = [];
  let i = 0;
  while (i < lines.length) {
    const l = lines[i];
    let m;
    if (!l.trim()) { i++; continue; }
    if ((m = l.match(/^(#{2,4}) (.+)/))) { out.push(`<h${m[1].length}>${inline(m[2])}</h${m[1].length}>`); i++; continue; }
    if (l.startsWith('|')) {
      const head = cells(l);
      i += 2; // (the row of dashes)
      const rows = [];
      while (i < lines.length && lines[i].startsWith('|')) rows.push(cells(lines[i++]));
      out.push(`<table><thead><tr>${head.map((c) => `<th>${c}</th>`).join('')}</tr></thead><tbody>${rows.map((r) => `<tr>${r.map((c) => `<td>${c}</td>`).join('')}</tr>`).join('')}</tbody></table>`);
      continue;
    }
    if (/^- /.test(l)) {
      const items = [];
      while (i < lines.length && (/^- /.test(lines[i]) || /^\s+\S/.test(lines[i]))) {
        const last = items[items.length - 1], text = lines[i].trim();
        if (/^- /.test(lines[i])) items.push({ text: text.slice(2), subs: [] });
        else if (text.startsWith('- ')) last.subs.push(text.slice(2));
        else if (last.subs.length && /^\s{4}/.test(lines[i])) last.subs[last.subs.length - 1] += ' ' + text;
        else last.text += ' ' + text;
        i++;
      }
      const li = (x) => `<li>${inline(x.text)}${x.subs.length ? `<ul>${x.subs.map((s) => `<li>${inline(s)}</li>`).join('')}</ul>` : ''}</li>`;
      out.push(`<ul>${items.map(li).join('')}</ul>`);
      continue;
    }
    const para = [];
    while (i < lines.length && lines[i].trim() && !/^(#{2,4} |\||- )/.test(lines[i])) para.push(lines[i++].trim());
    out.push(`<p>${inline(para.join(' '))}</p>`);
  }
  return out.join('\n');
}

const seen = {}; // file -> its page, fetched once

async function page(file) {
  if (!seen[file]) {
    seen[file] = fetch(file).then((r) => { if (!r.ok) throw new Error(r.status); return r.text(); })
      .then((md) => renderMarkdown(helpPart(md)));
    seen[file].catch(() => { delete seen[file]; }); // (a failed load may be tried again)
  }
  return seen[file];
}

export function initHelp() {
  const panel = document.getElementById('helpPanel'), body = document.getElementById('helpBody');
  let kind = 'help'; // (which page the panel shows: help or news)
  const show = async () => {
    const lang = getLang(), was = kind;
    try {
      const html = await page(FILES[was][lang]);
      if (lang === getLang() && was === kind) body.innerHTML = html;
    } catch { body.textContent = t(`${was}.failed`); }
  };
  const close = () => panel.classList.add('hidden');
  const open = (k) => (e) => {
    e.preventDefault();
    kind = k;
    body.textContent = '';
    panel.classList.remove('hidden');
    panel.firstElementChild.scrollTop = 0;
    show();
  };
  document.getElementById('btnHelp').addEventListener('click', open('help'));
  document.getElementById('btnNews').addEventListener('click', open('news'));
  document.getElementById('btnHelpClose').addEventListener('click', close);
  panel.addEventListener('click', (e) => { if (e.target === panel) close(); });
  window.addEventListener('keydown', (e) => { if (e.key === 'Escape' && !panel.classList.contains('hidden')) close(); });
  onLangChange(() => { if (!panel.classList.contains('hidden')) show(); });
}
