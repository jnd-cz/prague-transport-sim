// SPDX-License-Identifier: AGPL-3.0-or-later
// A contributor's folder of street models checked (#726): what files it holds, whether its licence and its credit are there
// and say who and which, and each model by the asset viewer's rules (src/assetReport.js). For the viewer's page and for
// tools/check_package.py, which opens that page. What a folder may hold, how large and under which licences is
// src/packageRules.json's, one description with the vehicles' packages.
//
// The files are data here, never code: each is read as bytes or as text, a model by the game's own loader. No page or
// script of the folder is opened, no address in it asked for.
//
// A finding is { level, code, ...its facts }: 'stop' has to be put right before the models can be taken, 'look' is worth a
// look, 'note' is only said. Their words are in src/assetText.js, as the viewer's.
import { baseName, oddities } from './assetReport.js';
import { freeModel, readModel } from './assetFile.js';

const ext = (path) => /\.([^./]+)$/.exec(path)?.[1].toLowerCase() ?? '';
const last = (path) => path.slice(path.lastIndexOf('/') + 1);

// what is no file for the game: a program, a drawing program's own file, an archive, and what a system leaves in a folder
const PROGRAM = new Set('exe dll com bat cmd ps1 psm1 sh bash command js mjs cjs ts py pyc pyw rb pl php jar class vbs vbe wsf hta msi scr pif lnk url reg app apk dmg deb rpm so dylib html htm xhtml svg swf wasm'.split(' '));
const SOURCE = new Set('blend blend1 blend2 max ma mb fbx obj mtl dae 3ds stl ply skp c4d usd usdz 3dm dwg dxf psd xcf kra ai afphoto spp sbs'.split(' '));
const ARCHIVE = new Set('zip rar 7z tar gz tgz bz2 xz'.split(' '));
const SYSTEM = /(^|\/)(\.DS_Store|\._[^/]*|Thumbs\.db|desktop\.ini|(__MACOSX|\.git|\.Spotlight-V100|\.Trashes|\.fseventsd)(\/.*)?)$/i; // (by name: another hidden file is a file like any)
const HEAD = 4096; // bytes of a file that tell what it is

// what the first bytes say a file is, or null: a kind of src/packageRules.json by its extension, 'program' or 'archive'
export function kindOf(b) {
  const at = (i, s) => b.length >= i + s.length && [...s].every((c, k) => b[i + k] === c.charCodeAt(0)), v = new DataView(b.buffer, b.byteOffset, b.byteLength);
  if (at(0, '\x89PNG')) return 'png';
  if (b[0] === 0xff && b[1] === 0xd8 && b[2] === 0xff) return 'jpg';
  if (at(0, 'RIFF')) return at(8, 'WEBP') ? 'webp' : at(8, 'WAVE') ? 'wav' : null;
  if (at(0, 'glTF')) return 'glb';
  if (at(0, 'OggS')) return 'ogg';
  if (at(0, 'ID3')) return 'mp3';
  if (at(0, 'PK\x03\x04') || at(0, 'Rar!') || at(0, '7z\xbc\xaf')) return 'archive';
  if (at(0, '\x7fELF') || at(0, '#!') || at(0, '\xcf\xfa\xed\xfe') || at(0, '\xca\xfe\xba\xbe')) return 'program';
  if (at(0, 'MZ') && b.length > 64) { const pe = v.getUint32(60, true); if (pe + 4 > b.length || at(pe, 'PE\0\0')) return 'program'; }
  return null;
}
const SAME = { jpeg: 'jpg' };

// a text file's text, however an editor saved it: UTF-8, UTF-16 with its mark, else the Czech Windows' own code page
export function textOf(b) {
  if (b[0] === 0xff && b[1] === 0xfe) return { text: new TextDecoder('utf-16le').decode(b), old: true };
  if (b[0] === 0xfe && b[1] === 0xff) return { text: new TextDecoder('utf-16be').decode(b), old: true };
  if (b.includes(0)) return null;
  try { return { text: new TextDecoder('utf-8', { fatal: true }).decode(b), old: false }; } catch { return { text: new TextDecoder('windows-1250').decode(b), old: true }; }
}

// ------------------------------------------------------------------ the licence and the credit
const VERSION = '[ -]?v?(?:ersion )?([1-4]\\.0)';
// (what the licences' own texts say of another licence: Creative Commons put their texts themselves under CC0)
const ASIDE = /The\s+text\s+of\s+the\s+Creative\s+Commons\s+public\s+licenses\s+is\s+dedicated\s+to\s+the\s+public\s+domain\s+under\s+the\s+CC0/gi;
// the licences a text names, as SPDX has them: a Creative Commons one by its letters, its long name or its address
export function licencesIn(whole) {
  const text = whole.replace(ASIDE, '');
  const out = new Set(), cc = (parts, version) => {
    const has = (short, long) => new RegExp(`${short}|${long}`, 'i').test(parts);
    out.add(`CC-BY${has('NC', 'NonCommercial') ? '-NC' : ''}${has('SA', 'ShareAlike') ? '-SA' : ''}${has('ND', 'NoDeriv') ? '-ND' : ''}${version ? `-${version}` : ''}`);
  };
  for (const m of text.matchAll(/SPDX-License-Identifier:\s*([\w.+-]+)/g)) out.add(m[1]);
  for (const m of text.matchAll(/creativecommons\.org\/licenses\/by((?:-(?:nc|sa|nd))*)\/([1-4]\.0)/gi)) cc(m[1], m[2]);
  for (const m of text.matchAll(new RegExp(`\\bCC[ -]BY((?:[ -](?:NC|SA|ND))*)\\b(?:${VERSION})?`, 'gi'))) cc(m[1], m[2]);
  for (const m of text.matchAll(new RegExp(`\\bAttribution((?:[ -]{1,3}(?:NonCommercial|Non-Commercial|ShareAlike|Share Alike|NoDerivatives|NoDerivs))*)${VERSION}`, 'gi'))) cc(m[1].replace(/Non-C/i, 'NonC').replace(/Share A/i, 'ShareA'), m[2]);
  if (/\bCC0\b|creativecommons\.org\/publicdomain\/zero/i.test(text)) out.add('CC0-1.0');
  if (/\bMIT Licen[cs]e\b|Permission is hereby granted, free of charge, to any person/i.test(text)) out.add('MIT');
  // (the two GNU texts speak of each other: the one in capitals, over its version, is the text's own)
  const gpl = /GNU GENERAL PUBLIC LICENSE\s+Version 3/.test(text), affero = /GNU AFFERO GENERAL PUBLIC LICENSE\s+Version 3|\bAGPL/.test(text) || (!gpl && /GNU Affero General Public Licen[cs]e/i.test(text));
  if (affero) out.add('AGPL-3.0-or-later');
  if (gpl || (!affero && /GNU General Public Licen[cs]e,? v(?:ersion )?3|\bGPL[ -]?v?3/i.test(text))) out.add('GPL-3.0');
  // (named with its version and without: the one with)
  for (const id of [...out]) if (!/\d/.test(id) && [...out].some((o) => o.startsWith(`${id}-`) && /^\d/.test(o.slice(id.length + 1)))) out.delete(id);
  return [...out];
}

const BLANK = /\[(?:year|yyyy|full ?name|name of (?:the )?(?:copyright owner|author)|author|your name)\]|<(?:year|name of (?:the )?author|author|your name)>|\byour name here\b/i;
const WHO = /^[\W_]*(?:authors?|credits?|attribution|autor(?:ka|ky|ři|i)?)(?:[ \t*_]*:|[ \t]+[–—-])[ \t*_]+(\S.*)$/gimu;
const BY = /^[\W_]*(?:created by|made by|modell?ed by|models? by|vytvořil[ai]?|modeloval[ai]?)[ \t*_]*[:–—-]?[ \t*_]+(\S.*)$/gimu;
const OWNS = /(?:copyright|©|\(c\))[ \t]*(?:©|\(c\))?[ \t]*(?:\d{4}(?:[ \t]*[-–,][ \t]*\d{4})*)[ \t,]*(?:by[ \t]+)?(\p{L}.*)$/gimu;
const LAWYERS = /free software foundation|creative commons|licensor|copyright (?:notice|holder|and|law)/i; // (a licence's own text)
// who made it, as a text says: a line of its own for the author, or a copyright with a year and a name; null
export function creditIn(text) {
  const own = [WHO, BY, OWNS].flatMap((r) => [...text.matchAll(r)].map((m) => m[1])).find((s) => /^\P{Ll}/u.test(s) && !LAWYERS.test(s)); // (a name does not begin with a small letter)
  return own?.replace(/[\s*_|]+$/, '').trim() || null;
}

const LICENCE = /^(licen[cs]es?|copying|licen[cč]n[ií].*)([-_. ].*)?$/iu, CREDIT = /^(credits?|authors?|attribution|autor(ka|ky|ři|i)?|podekovani|poděkování)([-_. ].*)?$/iu;

function papers(texts, rules, out) {
  const say = (level, code, facts = {}) => out.push({ level, code, ...facts });
  const named = texts.map((t) => ({ ...t, licences: licencesIn(t.text), licenceFile: LICENCE.test(last(t.path)), creditFile: CREDIT.test(last(t.path)) }));
  const files = named.filter((t) => t.licenceFile), from = files.length ? files : named.filter((t) => t.licences.length);
  const ids = [...new Set(from.flatMap((t) => t.licences))], licence = { ids, files: from.map((t) => t.path) };
  if (!from.length) say('stop', 'noLicence');
  else if (!ids.length) say('stop', /all rights reserved|všechna práva vyhrazena/i.test(from.map((t) => t.text).join('\n')) ? 'reserved' : 'licenceUnread', { files: licence.files, known: rules.licences });
  for (const id of ids) {
    if (rules.licences.includes(id)) { if (/-NC/.test(id)) say('note', 'nonCommercial', { id }); } else if (/-ND/.test(id)) say('stop', 'noDerivatives', { id });
    else if (/^CC-BY[A-Z-]*$/.test(id)) say('look', 'licenceVersion', { id, known: `${id}-4.0` });
    else say('stop', 'licenceOther', { id, known: rules.licences });
  }
  if (ids.length > 1) say('look', 'licences', { ids });
  const blank = named.filter((t) => (t.licenceFile || t.creditFile) && BLANK.test(t.text)).map((t) => t.path);
  if (blank.length) say('stop', 'blank', { files: blank });
  // (the credit: its own file, then the licence's, then any note; a credit file without a key says it in its first line)
  const order = [...named].sort((a, b) => (b.creditFile - a.creditFile) || (b.licenceFile - a.licenceFile));
  let credit = null;
  for (const t of order) {
    const who = creditIn(t.text) ?? (t.creditFile ? t.text.split('\n').map((l) => l.replace(/^[\s#*=-]+|[\s*=-]+$/g, '')).find((l) => l && !CREDIT.test(l)) : null);
    if (who && !BLANK.test(who)) { credit = { who, file: t.path }; break; }
  }
  if (!credit && !blank.length) say('stop', 'noCredit');
  return { licence, credit };
}

// ------------------------------------------------------------------ the folder
const MODEL_STOPS = new Set(['packed', 'missing', 'notGltf', 'old', 'cut', 'broken', 'empty', 'pictureMissing', 'pictureBroken', 'unknown']);
const order = { stop: 0, look: 1, note: 2 };

// `given`: [{ path, file }], the paths from the folder down, `file` a File or a Blob; `rules`: src/packageRules.json.
// { findings, licence, credit, files: [{ path, bytes, kind }], models: [{ path, findings, numbers, says }], stops, looks }
export async function checkFolder(given, rules, progress = () => {}) {
  const out = [], say = (level, code, facts = {}) => out.push({ level, code, ...facts }), many = (level, code, files, facts = {}) => { if (files.length) say(level, code, { files: files.map((f) => f.path), ...facts }); };
  const all = [...given].sort((a, b) => a.path.localeCompare(b.path, 'en')), system = all.filter((g) => SYSTEM.test(g.path)), kept = all.filter((g) => !system.includes(g));
  // (a paper without an ending, a plain LICENSE, is a text)
  const typeOf = (g) => rules.types[ext(g.path)] ?? (!ext(g.path) && (LICENCE.test(last(g.path)) || CREDIT.test(last(g.path)) || /^readme$/i.test(last(g.path))) ? 'text' : null);
  const total = kept.reduce((n, g) => n + g.file.size, 0), files = kept.map((g) => ({ path: g.path, bytes: g.file.size, kind: typeOf(g) })), done = (more = {}) => {
    const findings = [...out].sort((a, b) => order[a.level] - order[b.level]), models = more.models ?? [], every = [...findings, ...models.flatMap((m) => m.findings)];
    return { findings, licence: null, credit: null, files, bytes: total, models, ...more, stops: every.filter((f) => f.level === 'stop').length, looks: every.filter((f) => f.level === 'look').length };
  };
  many('note', 'system', system);
  if (!kept.length) { say('stop', 'noFiles'); return done(); }
  // (held to the caps before anything is read)
  if (kept.length > rules.caps.entries) { say('stop', 'tooMany', { n: kept.length, most: rules.caps.entries }); return done(); }
  if (total > rules.caps.package) { say('stop', 'folderBig', { bytes: total, most: rules.caps.package }); return done(); }

  const is = (set) => kept.filter((g) => set.has(ext(g.path))), big = kept.filter((g) => rules.caps[typeOf(g)] < g.file.size);
  many('stop', 'program', is(PROGRAM)); many('stop', 'archive', is(ARCHIVE)); many('look', 'source', is(SOURCE));
  many('stop', 'otherKind', kept.filter((g) => !typeOf(g) && ![PROGRAM, SOURCE, ARCHIVE].some((s) => s.has(ext(g.path)))), { known: Object.keys(rules.types).filter((k) => rules.types[k] !== 'sound') });
  many('stop', 'nothingIn', kept.filter((g) => !g.file.size));
  for (const g of big) say('stop', 'tooBig', { files: [g.path], bytes: g.file.size, most: rules.caps[typeOf(g)] });
  const plain = new RegExp(rules.path), seen = new Map();
  many('look', 'oddName', kept.filter((g) => typeOf(g) && !plain.test(g.path))); // (of what stays)
  for (const g of kept) { const k = g.path.toLowerCase(); seen.set(k, [...(seen.get(k) ?? []), g]); }
  for (const same of seen.values()) if (same.length > 1) many('look', 'sameName', same);

  // what each file really is, by its first bytes; the texts read
  const texts = [], wrong = new Set(), sound = [];
  for (const g of kept) {
    const kind = ext(g.path), of = typeOf(g);
    if (!of || !g.file.size || big.includes(g)) continue;
    const found = kindOf(new Uint8Array(await g.file.slice(0, HEAD).arrayBuffer())), want = SAME[kind] ?? kind;
    if (of === 'sound') sound.push(g);
    if (found === 'program' || found === 'archive' || (of === 'image' && found !== want) || (kind === 'glb' && found !== 'glb') || (found && ['text', 'data'].includes(of))) { wrong.add(g); say('stop', found === 'program' ? 'hiddenProgram' : 'notWhat', { files: [g.path], kind: kind ? `.${kind}` : '' }); continue; }
    if (of !== 'text') continue;
    const t = textOf(new Uint8Array(await g.file.arrayBuffer()));
    if (!t) { wrong.add(g); say('stop', 'notWhat', { files: [g.path], kind: `.${kind}` }); continue; }
    if (t.old) say('look', 'oldText', { files: [g.path] });
    texts.push({ path: g.path, text: t.text });
  }
  many('note', 'sounds', sound);
  const paper = papers(texts, rules, out);

  const models = [], used = new Set(), mains = kept.filter((g) => ['glb', 'gltf'].includes(ext(g.path)));
  if (!mains.length) say('stop', 'noModel');
  for (const [i, g] of mains.entries()) {
    progress(g.path, i, mains.length);
    if (wrong.has(g) || big.includes(g) || !g.file.size) continue; // (said above: no model to speak of)
    const m = { path: g.path, findings: [], numbers: null, says: null }, put = (level, f) => m.findings.push({ level, ...f });
    models.push(m);
    try {
      const got = await readModel(g, kept), r = got.report;
      for (const p of got.used) used.add(p);
      for (const f of [...got.notes, ...oddities(r)]) put(MODEL_STOPS.has(f.code) ? 'stop' : f.code === 'packedCopy' ? 'note' : 'look', f);
      const large = r.textures.filter((t) => Math.max(t.width ?? 0, t.height ?? 0) > rules.image.maxSide);
      if (large.length) put('look', { code: 'bigPicture', files: large.map((t) => `${t.name} (${t.width} × ${t.height})`), most: rules.image.maxSide });
      m.numbers = { bytes: got.bytes, triangles: r.triangles, vertices: r.vertices, calls: r.calls, materials: r.materials.length, textures: r.textures.length, size: r.empty ? null : r.size };
      m.says = got.says.copyright;
      freeModel(got);
    } catch (e) {
      const f = e.finding ?? { code: 'broken', why: e.message };
      put('stop', f);
      if (f.code === 'missing') { const names = new Set(f.files.map(baseName)); for (const k of kept) if (names.has(last(k.path)) && k !== g) { put('look', { code: 'elsewhere', files: [k.path] }); used.add(k.path); } }
    }
    m.findings.sort((a, b) => order[a.level] - order[b.level]);
  }
  many('note', 'unused', kept.filter((g) => !used.has(g.path) && !wrong.has(g) && (typeOf(g) === 'image' || ext(g.path) === 'bin')));
  return done({ ...paper, models });
}
