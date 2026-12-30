// SPDX-License-Identifier: AGPL-3.0-or-later
// The fonts the game brings itself (#1600; docs/decisions/2026-12-28-text-fonts.md): the condensed face of the panel's
// labels and the vehicles' boards, and the speed signs' figures. Everything else is drawn in the system's fonts
// (docs/text-fonts.md). The files are upstream's, unchanged; assets/fonts/fonts.json has their sources and hashes, and
// tools/font_files.py checks that they hold every letter the game writes with them.
//
// loadFonts() asks for them as the page opens and holds nothing up. A canvas takes the next family of its list, without
// a word, while a face is still on its way, and a texture is drawn once: so whoever draws one awaits fontsReady() first.
// Its wait counts from there, not from the page's opening, or a slow connection would spend it on the city's files. A
// face that does not come in that time leaves the text to the list's next family, and the game starts. The page's own
// text (the panel) takes the face whenever it comes.

// what each of a face's two files is asked for, upstream's ranges: Czech needs both (ř, ě, ů and the rest are in the second)
const LATIN = 'U+0000-00FF,U+0131,U+0152-0153,U+02BB-02BC,U+02C6,U+02DA,U+02DC,U+0304,U+0308,U+0329,U+2000-206F,U+20AC,U+2122,U+2191,U+2193,U+2212,U+2215,U+FEFF,U+FFFD';
const LATIN_EXT = 'U+0100-02BA,U+02BD-02C5,U+02C7-02CC,U+02CE-02D7,U+02DD-02FF,U+0304,U+0308,U+0329,U+1D00-1DBF,U+1E00-1E9F,U+1EF2-1EFF,U+2020,U+20A0-20AB,U+20AD-20C0,U+2113,U+2C60-2C7F,U+A720-A7FF';
const at = (file) => new URL(`../${file}`, import.meta.url).href;
export const FACES = [
  { family: 'Barlow Condensed', weight: '600', files: [['assets/fonts/barlow-condensed-latin-600-normal.woff2', LATIN], ['assets/fonts/barlow-condensed-latin-ext-600-normal.woff2', LATIN_EXT]] },
  { family: 'Barlow Condensed', weight: '700', files: [['assets/fonts/barlow-condensed-latin-700-normal.woff2', LATIN], ['assets/fonts/barlow-condensed-latin-ext-700-normal.woff2', LATIN_EXT]] },
  { family: 'D-DIN Condensed', weight: '700', files: [['assets/fonts/D-DINCondensed-Bold.woff2']] },
];
// the vehicles' boards and number plates on a canvas; the panel's list is --f-label (src/panel.css)
export const LABEL = '"Barlow Condensed", "Arial Narrow", Arial, sans-serif';

const states = new Map(); // a face's name -> 'loading' | 'loaded' | 'failed'
let all = null;
export function loadFonts() {
  if (all || typeof FontFace === 'undefined' || typeof document === 'undefined' || !document.fonts) return all ?? Promise.resolve();
  all = Promise.all(FACES.map(async ({ family, weight, files }) => {
    const name = `${family} ${weight}`;
    states.set(name, 'loading');
    try {
      await Promise.all(files.map(([file, range]) => {
        const face = new FontFace(family, `url("${at(file)}") format("woff2")`, { weight, ...(range ? { unicodeRange: range } : {}) });
        document.fonts.add(face);
        return face.load();
      }));
      states.set(name, 'loaded');
    } catch (e) { states.set(name, 'failed'); console.warn(`font ${name} not loaded: the system's draws in its place`, e); }
  }));
  return all;
}
// the faces not there now, by name (game.fonts; [] when every text has the font it asks for first)
export const fontsMissing = () => [...states].filter(([, s]) => s !== 'loaded').map(([n]) => n);
// resolves once each face is there or has failed, at the latest after `wait` ms: with the faces missing then
export async function fontsReady(wait = 4000) {
  let timer;
  await Promise.race([loadFonts(), new Promise((done) => { timer = setTimeout(done, wait); })]);
  clearTimeout(timer);
  return fontsMissing();
}

// `text` with its capitals' middle at `y` in any font (`max`: the widest it may be). A canvas's own 'middle' is the
// middle of the font's box, which every font sets for itself: capitals stood 0.05 of the size over it in Arial, and
// under it in Barlow Condensed.
export function fillMiddle(g, text, x, y, max) {
  const was = g.textBaseline;
  g.textBaseline = 'alphabetic';
  const m = g.measureText('H'), base = y + (m.actualBoundingBoxAscent - m.actualBoundingBoxDescent) / 2;
  if (max === undefined) g.fillText(text, x, base); else g.fillText(text, x, base, max);
  g.textBaseline = was;
}
