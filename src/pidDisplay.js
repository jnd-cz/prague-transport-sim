// SPDX-License-Identifier: AGPL-3.0-or-later
// The current six-row PID face (#1572). Coordinates count LED centres from the top left.
// Even where the older housing showed fewer rows, use the same layout. No browser fonts.
import { TITLE, ROW, THIN } from './pidFont.js';

export const WIDTH = 256, HEIGHT = 128;
const DAYS = ['neděle', 'pondělí', 'úterý', 'středa', 'čtvrtek', 'pátek', 'sobota'];
const two = (n) => String(n).padStart(2, '0');

// The service clock is local wall time in seconds. Use UTC arithmetic for the calendar alone,
// so a time like 24:10 on a run past midnight also advances the weekday and date.
export function boardTime(date, seconds) {
  const d = new Date(Date.parse(date + 'T00:00:00Z') + Math.floor(seconds) * 1000);
  return {
    date: DAYS[d.getUTCDay()] + ' ' + two(d.getUTCDate()) + '.' + two(d.getUTCMonth() + 1) + '.' + d.getUTCFullYear(),
    time: two(d.getUTCHours()) + ':' + two(d.getUTCMinutes()),
  };
}

function letters(font) {
  const glyphs = new Map(), n = font === TITLE ? 4 : 3;
  for (const [k, hex] of Object.entries(font)) {
    const cols = [];
    for (let i = 0; i < hex.length; i += n) cols.push(parseInt(hex.slice(i, i + n), 16) << 3);
    glyphs.set(k, cols);
  }
  // Three extra rows above the capital. Lowercase accents fit beside the ascenders.
  for (const ch of 'ÁČĎÉĚÍŇÓŘŠŤÚŮÝŽáčďéěíňóřšťúůýž') {
    const [base, mark] = ch.normalize('NFD'), original = glyphs.get(base);
    if (!original) continue;
    const cols = original.slice(), upper = base === base.toUpperCase(), big = font === TITLE;
    const start = upper ? (big ? 0 : 1) : (big ? 3 : 2), mid = Math.floor(cols.length / 2);
    if (base === 'i') for (let j = 0; j < cols.length; j++) cols[j] &= big ? ~24 : ~8;
    if (base === 'd' || base === 't') cols.push(0, 3 << start);
    else {
      const pattern = mark === '\u030c' ? (big ? [1, 3, 2, 3, 1] : [1, 2, 1])
        : mark === '\u030a' ? [2, 5, 2] : (big ? [2, 3, 1] : [2, 1]);
      const left = mid + (big && cols.length >= 6 && mark === '\u0301' ? 1 : 0) - Math.floor((pattern.length - 1) / 2);
      pattern.forEach((v, j) => { cols[left + j] |= v << start; });
    }
    glyphs.set(ch, cols);
  }
  glyphs.set(' ', new Array(font === TITLE ? 3 : 2).fill(0));
  return glyphs;
}
const large = letters(TITLE), bold = letters(ROW), thin = letters(THIN);

function put(frame, cols, x, y, value = 255) {
  for (const column of cols) {
    if (x >= 0 && x < WIDTH) {
      for (let bits = column, row = y - 3; bits; bits >>= 1, row++) {
        if ((bits & 1) && row >= 0 && row < HEIGHT) frame[row * WIDTH + x] = value;
      }
    }
    x++;
  }
}

// Numbers in columns use the full width even for 1. Clip long destinations at the last
// complete letter, leaving room even for an arrow and a three-character countdown.
function write(frame, font, text, x, y, end, digits = 0, value = 255) {
  for (const ch of String(text).normalize('NFC')) {
    if (x >= end) break;
    const cols = font.get(ch) ?? bold.get(ch) ?? bold.get('-');
    const w = /\d/.test(ch) && digits ? digits : cols.length;
    if (x + w > end) break;
    put(frame, cols, x + Math.floor((w - cols.length) / 2), y, value);
    x += w + 1;
  }
}

export function drawBoard({ name, code, date, time, rows }, frame = new Uint8Array(WIDTH * HEIGHT)) {
  frame.fill(0);
  for (const y of [20, 114]) frame.fill(255, y * WIDTH, (y + 1) * WIDTH);
  if (code) {
    const radius = [3, 5, 6, 7, 8, 8, 9, 9, 9];
    for (let i = 0; i < 18; i++) {
      const r = radius[Math.min(i, 17 - i)], centre = (1 + i) * WIDTH + 15;
      frame.fill(255, centre - r, centre + r);
    }
    const w = large.get(code)?.length ?? 6;
    write(frame, large, code, 15 - Math.floor(w / 2), 4, 24, 0, 0);
  }
  write(frame, large, name, 44, 4, 255);
  for (const [i, row] of rows.slice(0, 6).entries()) {
    const y = 28 + 14 * i, line = String(row.line);
    write(frame, bold, line, 25 - line.length * 7, y, 24, 6);
    if (row.low === 1) put(frame, bold.get('wc'), 29, y - 1);
    const arrow = bold.get(row.arrow);
    if (arrow) put(frame, arrow, row.arrow === 'left' ? 200 : 202, y);
    const minutes = row.seconds < 60 ? '<1' : String(Math.floor(row.seconds / 60));
    const at = 235 - minutes.length * 7;
    write(frame, bold, row.destination, 44, y, arrow ? 196 : at - 5);
    write(frame, bold, minutes, at, y, 234, 6);
    write(frame, thin, 'min', 238, y, 255);
  }
  write(frame, thin, date, 1, 117, 226, 5);
  write(frame, thin, time, 230, 117, 255, 5);
  return frame;
}
