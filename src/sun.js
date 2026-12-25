// SPDX-License-Identifier: AGPL-3.0-or-later
// The light of the day by the game's clock (#1557): the sun's place over Prague from the timetable's date and the clock,
// and what light its height gives. Nothing here draws or is read by the simulation (src/weather.js Sky.shine draws it).
//
// The sun's place is the Astronomical Almanac's low-precision formula (0.01 degree until 2050). Tried against
// Open-Meteo's own times for 24 December 2026 (docs/research/night-light.md): sunrise 7:59, sunset 16:03, to the minute.
const LAT = 50.08, LON = 14.42, RAD = Math.PI / 180;
export const HORIZON = -0.833; // degrees: the sun's upper edge on the horizon, by the air's bending of its light
export const CIVIL = -6;       // civil dusk and dawn: the street lamps go on and off (16:42 on 24 December)
export const DAY = 10;         // from this height on the light is the full day's: at noon on every day of the year (16.5 at the least)
export const DEEP = -40;       // the menu's "night"

const sunday = (year, month) => 31 - new Date(Date.UTC(year, month, 31)).getUTCDay(); // (a month's last, of 31 days)
// Prague's hours ahead of UTC on a day: 2 from March's last Sunday to October's
function zone(year, month, day) {
  const d = month * 100 + day;
  return d >= 200 + sunday(year, 2) && d < 900 + sunday(year, 9) ? 2 : 1;
}

// `date`: the timetable's day ('YYYY-MM-DD' or 'YYYYMMDD'); `clock`: its seconds from midnight, past 24 h too. The sun's
// { height, azimuth } in degrees, the azimuth from north by east
export function sunAt(date, clock) {
  const [, y, m, d] = /^(\d{4})-?(\d{2})-?(\d{2})/.exec(String(date)).map(Number);
  const n = (Date.UTC(y, m - 1, d) / 1000 + clock - zone(y, m - 1, d) * 3600 - 946728000) / 86400; // (days from J2000)
  const g = (357.528 + 0.9856003 * n) * RAD, l = (280.46 + 0.9856474 * n + 1.915 * Math.sin(g) + 0.02 * Math.sin(2 * g)) * RAD;
  const e = (23.439 - 4e-7 * n) * RAD, dec = Math.asin(Math.sin(e) * Math.sin(l)), ra = Math.atan2(Math.cos(e) * Math.sin(l), Math.cos(l));
  const h = (((18.697374558 + 24.06570982441908 * n) * 15 + LON) * RAD - ra), lat = LAT * RAD;
  const up = Math.asin(Math.sin(lat) * Math.sin(dec) + Math.cos(lat) * Math.cos(dec) * Math.cos(h));
  const az = Math.atan2(-Math.sin(h), Math.tan(dec) * Math.cos(lat) - Math.sin(lat) * Math.cos(h));
  return { height: up / RAD, azimuth: ((az / RAD) % 360 + 360) % 360 };
}

// What a height of the sun gives, dry weather's colours; between two rows a straight line. `sky`: the sky's and the haze's
// colour; `sun`, `hemi`: the shares of the day's sun and of its light from the sky, each with its colour. By eye, from the
// maintainer's photos of December evenings: a pale low sun, a blue hour, then a brown-grey sky over the lit city
const ROWS = [
  [DAY, '#b9cfe0', 1, '#fff1dc', 1, '#dfe9f5'],
  [5, '#b4c3d4', 0.85, '#ffe6c6', 0.92, '#dbe4f3'],
  [1, '#aaa9b8', 0.5, '#ffc991', 0.74, '#cfd6ec'],
  [-1, '#9192aa', 0.14, '#ffb27a', 0.65, '#c3cbe8'],
  [-4, '#626d92', 0, '#ffb27a', 0.56, '#b4c0e6'],
  [CIVIL, '#434e72', 0.02, '#c9d4ff', 0.47, '#acb8e0'],
  [-9, '#262b42', 0.05, '#e6e0e0', 0.32, '#c2c7d8'],
  [-12, '#171823', 0.0625, '#fff1dc', 0.25, '#dfe9f5'],
];
const rgb = (hex) => [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16) / 255);
const TABLE = ROWS.map(([h, sky, sun, sunC, hemi, hemiC]) => [h, ...rgb(sky), sun, ...rgb(sunC), hemi, ...rgb(hemiC)]);

// { sky, sun, sunColour, hemi, hemiColour, dark (0 the day's sky to 1 the night's) }, the colours as sRGB shares; null from DAY on
export function lightAt(height) {
  if (height >= DAY) return null;
  const k = TABLE.findIndex((r) => r[0] <= height), b = TABLE[k < 0 ? TABLE.length - 1 : k], a = k < 0 ? b : TABLE[k - 1];
  const f = a === b ? 0 : (a[0] - height) / (a[0] - b[0]), v = a.map((x, i) => x + (b[i] - x) * f);
  return { sky: v.slice(1, 4), sun: v[4], sunColour: v.slice(5, 8), hemi: v[8], hemiColour: v.slice(9, 12),
    dark: Math.min(1, Math.max(0, (1 - height) / 13)) };
}

// how far the street lamps are up, 0 to 1: they go on at civil dusk and take two minutes of a December evening to warm
export const lampsAt = (height) => Math.min(1, Math.max(0, (CIVIL - height) / 0.3));
