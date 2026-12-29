# SPDX-License-Identifier: AGPL-3.0-or-later
"""Exterior sign masks (#1572). Run in an exclusive page turn with python -P -E tools/test_tram_matrix.py."""

import faulthandler
from pathlib import Path
import sys

from playwright.sync_api import sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parent))
import gpu  # noqa: E402
from headless import serve, stop_server  # noqa: E402

CHECKS = r"""async () => {
  const { tramMatrix } = await import('/src/tramMatrix.js');
  const data = await import('/src/tramGlyphs.js');

  function check(condition, message) {
    if (!condition) throw new Error(message);
  }

  for (const [name, sheet] of Object.entries(data)) {
    const seen = new Set();
    for (const block of sheet.split('\n\n')) {
      const [keys, ...rows] = block.split('\n').map(s => s.split(/ +/));
      check(rows.every(row => row.length === keys.length), name + ' missing glyph');
      keys.forEach((key, i) => {
        check(!seen.has(key), name + ' duplicated ' + key);
        seen.add(key);
        check(rows.every(row => row[i].length === rows[0][i].length && /^[.#]+$/.test(row[i])),
              name + ' malformed ' + key);
        check(rows.some(row => row[i].includes('#')), name + ' empty ' + key);
      });
    }
  }

  function board(args = {}) {
    const request = { family: 'bustec', role: 'front', width: 120, height: 19, ...args };
    const { width, height } = request;
    const mask = tramMatrix(request);
    check(mask instanceof Uint8Array && mask.length === width * height, 'matrix size');
    check(mask.every(p => p === 0 || p === 255), 'nonbinary LED state');
    return Array.from({ length: height }, (_, i) =>
      Array.from(mask.subarray(i * width, (i + 1) * width), b => b ? '#' : '.').join(''));
  }

  // Reference coordinates are diode centres counted on Prague exterior boards, not screenshots
  // of the rendering. A first and a last lit column also catch constant offsets of whole letters.
  const extent = row => [row.indexOf('#'), row.lastIndexOf('#')].join('-');
  const any = rows => rows.some(row => row.includes('#'));
  const line12 = board({ width: 144, line: '12', dest: 'Lehovec' });
  check(line12[0].slice(0, 28) === '........###......####.......', '12 cap');
  check(line12[18].slice(0, 28) === '........###..############...', '12 foot');
  check(!any(line12.slice(0, 3).map(row => row.slice(28))), 'headroom');
  check(extent(line12[4].slice(28)) === '22-93', 'LEHOVEC bearings');
  const triangle = board({ role: 'number', width: 32, special: 'transfer' });
  check(triangle[6] === '##########...##..##...##########', 'warning strokes');
  check(triangle[15] === '##............................##', 'warning base');
  const training = board({ role: 'side', special: 'training' });
  check(training[0].slice(53, 59) === '#..#..', 'Č caron');
  check(training[0].slice(69, 75) === '###..#', 'Á accent');
  check(training[15].slice(10, 18) === '........', 'training L foot');
  check(training[8].slice(32, 38) === '..####', 'C stem');
  const depot = board({ role: 'side', line: 18, dest: 'Vozovna Pankrác', next: 'Vozovna Žižkov' });
  check(depot[2].slice(30, 47) === '#...#..###..#####', 'VOZ');
  check(depot[9].slice(81, 86) === '.#.#.', 'Ž caron on the second row');
  check(!any([depot[18].slice(28)]), 'raised second baseline');
  const blank = board({ role: 'side', line: 9, dest: 'Spojovací' });
  check(!any(blank.slice(9).map(row => row.slice(28))), 'no invented via');
  check(!any(board()), 'empty board');

  // A pair of wide words gets two lines on the front, independently of calls on the side.
  const long = { line: 12, dest: 'Sídliště Barrandov', next: 'Geologická' };
  const pair = board(long).map(row => row.slice(28));
  check(any(pair.slice(0, 9)) && any(pair.slice(12)) && !any(pair.slice(9, 12)), 'front wraps at a word');
  check(String(board(long)) === String(board({ ...long, next: 'K Barrandovu', phase: 1 })), 'unstable front');
  const metro = board({ line: 3, dest: 'Kobylisy [C]' });
  check(metro[18].slice(-10) === '.########.', 'metro badge');
  check(String(metro) === String(board({ line: 3, dest: 'Kobylisy [M]' })), 'generic metro badge');

  const rail = board({ family: 'buse', width: 112, line: 'XC', dest: 'Hlavní nádraží [C] [R]' });
  check(rail[9].endsWith('######...######..#..####..#'), 'rail S before metro arrow');
  check(String(rail) === String(board({ family: 'buse', width: 112, line: 'XC', dest: 'Hlavní nádraží [R] [C]' })),
        'stable interchange order');
  const trainStop = { role: 'side', line: 12, dest: 'Lehovec' };
  const without = board({ ...trainStop, next: 'Vysočany' });
  const withRail = board({ ...trainStop, next: 'Vysočany [R]' });
  check(String(withRail.slice(9)) !== String(without.slice(9)), 'rail connection at next stop');
  check(String(board({ role: 'front', width: 28, line: 23, dest: 'Bílá labuť' })) ===
        String(board({ role: 'number', width: 28, line: 23 })), 'standalone front on T3M');
  const replacement = board({ width: 28, role: 'number', line: 'X10' });
  check(any([replacement[0]]) && any([replacement[18]]), 'narrow route numerals');

  for (const [family, height, width, end] of [['bustec', 19, 120, 32], ['buse', 19, 112, 28], ['em', 20, 120, 32]]) {
    const request = { family, width, height, role: 'side', line: 9, dest: 'Spojovací', next: 'Ohrada' };
    const normal = board(request);
    const inverse = board({ ...request, inverse: true });
    const cycle = [0, 1, 2, 3, 4].map(phase => board({ ...request, via: ['Flora', 'Muzeum [AC]'], phase }));
    check(new Set(cycle.map(String)).size === 4 && String(cycle[4]) === String(normal), family + ' via cycle');
    normal.forEach((row, i) => {
      const fixed = i < 9 ? width : 28;
      check(cycle.every(page => page[i].slice(0, fixed) === row.slice(0, fixed)), family + ' static field');
      check([...row].every((v, j) => (v === inverse[i][j]) === (j >= 28)), family + ' inverse only route');
    });
    const routes = new Set();
    for (let line = 0; line < 100; line++) {
      const mask = board({ family, height, role: 'number', width: end, line });
      check(any(mask) && !routes.has(String(mask)), family + ' duplicate or missing number ' + line);
      routes.add(String(mask));
    }
  }

  for (const ch of 'ÁČĎÉĚÍŇÓŘŠŤÚŮÝŽáčďéěíňóřšťúůýž') {
    const show = next => String(board({ role: 'side', line: 1, dest: 'Petřiny', next }));
    const plain = ch.normalize('NFD')[0];
    check(show(ch) === show(ch.normalize('NFD')), ch + ' combining form');
    check(show(ch) !== show(plain) && show(ch) !== show('?'), ch + ' mark missing');
  }
}"""


def main():
    faulthandler.dump_traceback_later(60, exit=True)
    child, url = serve(0)
    try:
        with sync_playwright() as pw:
            browser, _ = gpu.launch(pw)
            try:
                page = browser.new_page()
                page.goto(url + "/README.md")
                page.evaluate(CHECKS)
            finally:
                browser.close()
    finally:
        stop_server(child)
        faulthandler.cancel_dump_traceback_later()
    print("Exterior tram matrices passed")


if __name__ == "__main__":
    main()
