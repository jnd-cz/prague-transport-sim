// SPDX-License-Identifier: AGPL-3.0-or-later
// Exterior destination boards (#1572). Coordinates count physical dots from the upper left.
// A 28-column route field is shared by the long boards. Standalone number boxes centre it.
import * as glyphs from './tramGlyphs.js';

function readFace(source) {
  const face = {};
  for (const block of source.split('\n\n')) {
    const [keys, ...rows] = block.split('\n').map(s => s.split(/ +/));
    keys.forEach((key, i) => { face[key] = rows.map(r => r[i]); });
  }
  return face;
}

const numbers = readFace(glyphs.numbers);
// 15T door-open number. The small 11 has two broad flags, with no foot.
// Complete the less frequent digits to the same ten-row height.
const boarding = readFace(`0      1    2      3      4       5      6      7      8      9
.####. ..## .####. #####. ...##.. ###### .####. ###### .####. .####.
##..## .### ##..## ....## ..###.. ##.... ##..## ....## ##..## ##..##
##..## #### ....## ....## .####.. ##.... ##.... ...##. ##..## ##..##
##..## ..## ...##. ...##. ##.##.. #####. #####. ...##. ##..## ##..##
##..## ..## ..##.. ..###. ##.##.. ....## ##..## ..##.. .####. .#####
##..## ..## .##... ....## ####### ....## ##..## ..##.. ##..## ....##
##..## ..## ##.... ....## ...##.. ....## ##..## .##... ##..## ....##
##..## ..## ##.... ....## ...##.. ....## ##..## .##... ##..## ....##
##..## ..## ##.... ....## ...##.. ##..## ##..## .##... ##..## ##..##
.####. ..## ###### #####. ...##.. .####. .####. .##... .####. .####.`);
const heavy = readFace(glyphs.heavy);
const slim = { ...numbers, ...readFace(glyphs.slim) };
const regular = readFace(glyphs.regular);
const narrow = readFace(glyphs.narrow);
const thin = readFace(glyphs.thin);
const small = readFace(glyphs.small);
const compact = { ...small, ...readFace(glyphs.compact) };
const bold = { ...small, ...readFace(glyphs.bold) };
const headings = [[bold, 2], [bold, 1], [small, 1], [compact, 1]];
const lower = [[small, 1], [compact, 1]];

// Compose marks in dot space. The tall faces leave one blank row below their accents.
// In mixed case the marks occupy the two rows above the x-height. ď and ť use a side tick.
function letter(face, ch) {
  const [base, mark] = ch.normalize('NFD');
  let body = face[base] || small[base] || small['?'];
  if (!mark) return body;
  if (ch === 'ď' || ch === 'ť') return body.map((r, i) => r + (i < 2 ? '.#' : '..'));
  if (base === 'i') body = small.l;
  const tall = body.length > 7;
  const wide = tall && face !== thin;
  const accent = mark === '\u030a' ? ['.#.', '#.#', '.#.'] :
    mark === '\u030c' ? (wide ? ['##.##', '.###.'] : ['#.#', '.#.']) :
      (wide ? ['.##', '##.'] : ['.#', '#.']);
  const offset = tall ? -3 : /^[a-z]$/.test(base) ? (mark === '\u030c' ? -1 : 0) : -2;
  const width = Math.max(body[0].length, accent[0].length);
  const rows = Array.from({ length: body.length - offset }, () => '.'.repeat(width));
  function overlay(parts, y) {
    const x = Math.ceil((width - parts[0].length) / 2);
    parts.forEach((part, i) => {
      rows[y + i] = rows[y + i].slice(0, x) + part + rows[y + i].slice(x + part.length);
    });
  }
  if (base === 'I' || base === 'i') {
    // Acute overhangs a plain narrow stem on the right, with its own side bearing.
    body = body.map(row => row.padEnd(width, '.'));
  }
  overlay(body, -offset);
  if (mark === '\u030a' && !tall) {
    // The seven-row face shares the bottom dot of the ring with the first line of the U.
    const middle = Math.floor(width / 2);
    rows[2] = rows[2].slice(0, middle) + '#' + rows[2].slice(middle + 1);
    overlay(accent.slice(0, 2), 0);
  } else {
    overlay(accent, 0);
  }
  return rows;
}

// Pen positions and ink are kept together so the same advances are used when fitting and drawing.
function typeset(text, face, gap) {
  const pieces = [];
  let x = 0;
  for (const ch of text) {
    if (ch === ' ') {
      x += face === compact ? 2 : face === thin ? 3 : 4;
      continue;
    }
    const rows = letter(face, ch);
    pieces.push({ x, rows });
    // Í uses the unused top of the gap. Bold V keeps the same eight-dot advance as A.
    const overhang = (gap === 1 && ch === 'Í' && (face === narrow || face === thin))
      || (face === bold && gap === 2 && ch === 'V');
    x += rows[0].length + gap - Number(overhang);
  }
  const last = pieces.at(-1);
  return { pieces, width: last ? last.x + last.rows[0].length : 0, height: face.A?.length || 19 };
}

function fit(text, widths, room) {
  for (const [face, gap] of widths) {
    const run = typeset(text, face, gap);
    if (run.width <= room) return run;
  }
  return null;
}

// Observed PID abbreviations first. Additional generic stop words are shortened only if the
// narrowest face still overflows. Do not lose the part distinguishing one depot or estate from another.
function shortName(text) {
  return text.replace(/\bNáměstí/gi, 'Nám.').replace(/\bSídliště/gi, 'Sídl.')
    .replace(/\bNádraží/gi, 'Nádr.').replace(/\bNemocnice/gi, 'Nem.')
    .replace(/\bOlšanské/gi, 'Olšan.').replace(/\bAutobusové/gi, 'Aut.');
}

function oneRow(text, widths, room) {
  const full = fit(text, widths, room);
  if (full) return full;

  const caps = text === text.toUpperCase();
  const shorter = shortName(text).replace(/Obchodní centrum/gi, 'OC')
    .replace(/Poliklinika/gi, 'Polikl.').replace(/Krematorium/gi, 'Krem.').replace(/Divadlo/gi, 'Div.')
    .replace(/Vozovna/gi, 'Voz.').replace(/Nákladové/gi, 'Nákl.').replace(/Nábřeží/gi, 'Nábř.')
    .replace(/Zahradní/gi, 'Zahr.').replace(/Hřbitovy/gi, 'hřb.').replace(/ - /g, '-');
  const words = (caps ? shorter.toUpperCase() : shorter).split(' ');
  const [face, gap] = widths[widths.length - 1];
  let run = typeset(words.join(' '), face, gap);

  // Abbreviate longer words first, the last word only when necessary. Keep metro symbols intact.
  const last = words.length - (/^[▼Ⓢ]/.test(words.at(-1)) ? 2 : 1);
  while (run.width > room) {
    let at = -1;
    for (let i = 0; i <= last; i++) {
      if (words[i].length > 3 && (at < 0 || (i < last && words[i].length > words[at].length))) at = i;
    }
    if (at < 0) break;
    const keep = Math.max(2, words[at].length - 1 - Math.ceil((run.width - room) / 4));
    words[at] = words[at].slice(0, keep) + '.';
    run = typeset(words.join(' '), face, gap);
  }
  if (run.width <= room) return run;
  // Exceptional imported captions with many short words: end on a whole glyph plus a point.
  const end = run.pieces.findLast(p => p.x + 1 <= room);
  if (!end) return typeset('', face, gap);
  end.rows = small['.'];
  run.pieces.length = run.pieces.indexOf(end) + 1;
  run.width = end.x + 1;
  return run;
}

function clean(s) {
  return String(s ?? '').normalize('NFC').replace(/[–—]/g, '-').replace(/\s+/g, ' ').trim();
}

function splitHeading(text) {
  const words = text.split(' ');
  let best = null, cost = Infinity;
  for (let i = 1; i < words.length; i++) {
    const a = words.slice(0, i).join(' '), b = words.slice(i).join(' ');
    const width = Math.max(typeset(a, bold, 2).width, typeset(b, bold, 2).width);
    if (width < cost) {
      best = [a, b];
      cost = width;
    }
  }
  return best;
}

// PID connections. The XC replacement's two-row Hlavní nádraží carries the circular
// S before the metro arrow. Keep this order even when the data has the tags reversed.
function connections(text, large = false) {
  const title = text.replace(/ ?\[(?:[ABCM]+|R)\]/g, '');
  const rail = text.includes('[R]') ? 'Ⓢ' : '';
  const metro = text.match(/\[([ABCM]+)\]/)?.[1];
  const arrow = !metro ? '' : large ? 'M' : metro === 'M' ? '▼' : '▼' + metro;
  return { title, icons: rail + arrow };
}

const services = { training: 'CVIČNÁ JÍZDA', test: 'ZKUŠEBNÍ JÍZDA', transfer: 'MANIPULAČNÍ JÍZDA' };

// phase is an integer two-second tick. Use e.g. 'Kobylisy [C]' for a metro connection
// or '[M]' if the metro line is unknown and '[R]' for rail. inverse negates only the route field.
export function tramMatrix({ width, height, family, role, line, dest, next, via = [], phase = 0, inverse, special }) {
  const pixels = new Uint8Array(width * height);
  const standalone = role === 'number' || width <= 32;
  const routeWidth = standalone ? width : 28;
  const green = family === 'buse';
  const base = Math.floor((height - 19) / 2);
  const service = Object.hasOwn(services, special) && services[special];
  const number = special === 'training' ? 'L' : service && !/^X\d/.test(line) ? '!' : clean(line).toUpperCase();
  const invertLine = service ? number === '!' || number === 'L' : !!inverse;
  const heading = clean(service || (special && special !== 'depot' ? special : dest));
  const bilingual = /^NENASTUPUJTE$/i.test(heading);
  const start = bilingual || role === 'boarding' || role === 'stacked' ? 0 : routeWidth;
  const space = width - start;

  function paint(run, left, room, baseline, dark = false, roundUp = false) {
    const x0 = left + Math.floor((room - run.width + Number(roundUp)) / 2);
    for (const { x, rows } of run.pieces) {
      rows.forEach((row, i) => {
        const y = baseline - rows.length + 1 + i;
        if (y < 0 || y >= height) return;
        for (let j = 0; j < row.length; j++) {
          const col = x0 + x + j;
          if (col >= left && col < left + room && row[j] === '#') pixels[y * width + col] = dark ? 0 : 255;
        }
      });
    }
  }

  if (role === 'upper') {
    // Older split display with the number in a second case. The upper case
    // starts with an arrow, then two left-aligned lines in the 5 x 7 face.
    const { title } = connections(shortName(heading).toUpperCase());
    const arrow = ['.#.', '.##', '###', '.##', '.#.'];
    paint({ width: 3, pieces: [{ x: 0, rows: arrow }] }, 0, 3, base + 7);
    function left(text, x, y) {
      const row = oneRow(text, lower, width - x);
      paint(row, x, row.width, y);
    }
    left(title, 4, base + 8);
    left(connections(clean(next)).title, 2, base + 18);
    return pixels;
  }
  if (role === 'boarding') {
    // When the sliding leaf hides the normal route field, centre the number
    // above the destination. It remains stationary as the lower line moves.
    const { title } = connections(heading.toUpperCase());
    const route = /^\d+$/.test(number) ? typeset(number, boarding, 1) : oneRow(number, headings, width);
    paint(route, 0, width, base + 9);
    paint(oneRow(title, headings, width), 0, width, height - 1);
    return pixels;
  }
  if (role === 'stacked' && !bilingual) {
    const { title } = connections(shortName(heading).toUpperCase());
    twoRows(number, title, false);
    return pixels;
  }
  if (!bilingual || standalone) {
    for (let y = 0; y < height; y++) {
      if (invertLine) pixels.fill(255, y * width, y * width + routeWidth);
      if (service) pixels.fill(255, y * width + routeWidth, (y + 1) * width);
    }
    const routes = [[heavy, 2], [regular, 1], [thin, 1], ...lower];
    if (/^[0-9!L]+$/.test(number)) routes.unshift([numbers, 2], [slim, 1]);
    if (/^X\d+$/.test(number)) routes.unshift([slim, number.length === 2 ? 3 : 1]);
    const run = oneRow(number, routes, routeWidth);
    paint(run, 0, routeWidth, base + (run.height === 19 ? 18 : Math.floor((18 + run.height) / 2)), invertLine);
  }
  if (standalone || !heading) return pixels;

  function twoRows(a, b, mixed, room = space) {
    const top = oneRow(a, headings, room);
    const { title, icons } = connections(b);
    const bottom = oneRow(icons ? title + ' ' + icons : title, mixed ? lower : headings, room);
    paint(top, start, room, base + 8);
    const raised = mixed && /[ÁČĎÉĚÍŇÓŘŠŤÚŮÝŽ]/.test(b);
    paint(bottom, start, room, height - (raised ? 2 : 1), false, raised);
  }

  if (bilingual) {
    twoRows('NENASTUPUJTE', 'DO NOT BOARD', false);
  } else if (role === 'side' && !service && (!special || special === 'depot')) {
    const stops = (via || []).map(clean).filter(Boolean);
    const pages = [clean(next), ...(stops.length ? [green ? 'Přes zastávky' : 'přes / via', ...stops] : [])]
      .filter(Boolean);
    const detail = pages.length ? pages[Math.abs(phase) % pages.length] : '';
    const { title, icons } = connections(shortName(heading).toUpperCase());
    const caption = title + ' ' + icons;
    twoRows(icons && fit(caption, headings, space) ? caption : title, detail, true);
  } else {
    const { title, icons } = connections(heading.toUpperCase(), true);
    const badges = typeset(icons, numbers, 2);
    const room = space - (icons ? badges.width + 2 : 0);
    const fronts = [];
    if (!icons && !title.includes('.')) fronts.push([heavy, width >= 144 ? 3 : green ? 1 : 2]);
    if (title.includes('.')) fronts.push([narrow, 2]);
    fronts.push([regular, 2], [regular, 1], [narrow, 2]);
    const run = service ? oneRow(title, [[narrow, 2], [narrow, 1], [thin, 1]], room) : fit(title, fronts, room);
    const pair = !run && splitHeading(title);
    if (pair) {
      twoRows(pair[0], pair[1], false, room);
    } else {
      const row = run || oneRow(title, [[narrow, 1], [thin, 1], ...lower], room);
      const baseline = row.height === 7 ? 12 : row.height + 2;
      paint(row, start, room, base + baseline, !!service);
    }
    if (icons) paint(badges, width - badges.width, badges.width, base + 18);
  }
  return pixels;
}
