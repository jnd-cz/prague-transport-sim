// SPDX-License-Identifier: AGPL-3.0-or-later
// The days Prague's decorated trams run (#1547): from the first Sunday of Advent to 6 January. The operator's two
// last seasons fit the rule: 30 November 2025 to 6 January 2026, and 29 November 2026 to 6 January 2027 (its
// announcements as reported on fdrive.cz, read 2026-12-24). The operator's page of the 2026/27 season names no last
// day: the maintainer confirmed 6 January on 24 December 2026 (#1547). Kept apart from the drawing
// (src/christmasTram.js), which loads only on such a day.

const DAY = 86400000;

// `date`: the timetable day, 'YYYY-MM-DD' or 'YYYYMMDD' -> [year, month, day] or null
function parts(date) {
  const m = /^(\d{4})-?(\d{2})-?(\d{2})$/.exec(String(date ?? ''));
  return m ? [+m[1], +m[2], +m[3]] : null;
}

// the first Sunday of Advent of `year`: the fourth Sunday before 25 December (27 November to 3 December), UTC ms
export function firstAdvent(year) {
  const eve = Date.UTC(year, 11, 24), back = new Date(eve).getUTCDay(); // (the Sunday on or before the 24th is the fourth)
  return eve - back * DAY - 21 * DAY;
}

// is `date` a day the decorated trams run?
export function christmasSeason(date) {
  const p = parts(date);
  if (!p) return false;
  const [y, m, d] = p;
  if (m === 1) return d <= 6;
  return Date.UTC(y, m - 1, d) >= firstAdvent(y);
}

// today's date in Prague, 'YYYY-MM-DD'
export function pragueToday(now = new Date()) {
  const p = new Intl.DateTimeFormat('en-GB', { timeZone: 'Europe/Prague', year: 'numeric', month: '2-digit', day: '2-digit' }).formatToParts(now);
  const of = (type) => p.find((x) => x.type === type).value;
  return `${of('year')}-${of('month')}-${of('day')}`;
}

// The day a ride's look follows (the season here; the light by the clock reads the same, #1557): the timetable's day,
// but today's where the timetable read is the game's own and does not cover today. The game ships one timetable, so
// an ordinary ride in December would otherwise show the October day it was made for (the maintainer, 25 December 2026).
// A timetable the player keeps or the host's archive holds is of its own day, and a seeded, headless or performance
// ride (`fixed`) keeps the timetable's day: nothing of such a ride may depend on the calendar.
// `day`: the timetable's day read; `feed`: { own, start, end }, whether that timetable is the game's own and the days
// the game's covers (YYYYMMDD, or null)
export function lookDay(day, feed, fixed = false, today = pragueToday()) {
  if (fixed || !feed?.own) return day;
  const t = today.replaceAll('-', '');
  return feed.start && feed.end && feed.start <= t && t <= feed.end ? day : today;
}
