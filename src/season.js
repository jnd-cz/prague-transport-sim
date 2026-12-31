// SPDX-License-Identifier: AGPL-3.0-or-later
// The days Prague's decorated trams run (#1547): from the first Sunday of Advent to 6 January. The operator's two
// last seasons fit the rule: 30 November 2025 to 6 January 2026, and 29 November 2026 to 6 January 2027 (its
// announcements as reported on fdrive.cz, read 2026-12-24). The maintainer confirmed 6 January
// on 24 December 2026 (#1547), and the operator's page names it since: its lists of runs end on it, and that evening at
// about 18:30 some of the decorated trams meet at Sídliště Řepy to say goodbye (dpp.cz/vanoce, read 2026-12-31). Kept apart from the drawing
// (src/christmasTram.js), which loads only on such a day. And the day a ride's look follows.
import { pragueToday } from './runCards.js';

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

// The day a ride's look follows, 'YYYY-MM-DD': its light by the clock and its season, not its trams' times (#1547, #1557,
// the maintainer on 25 December 2026). `asked`: the day asked for (the address's `day`, which the menu writes for a run
// picked there): it stays. But the game ships one timetable, weeks old, and where no timetable covers today the picker
// offers that one's first day instead (`standIn`, else null): then, and where no day is asked for, it is today. A seeded,
// headless or performance ride (`fixed`) keeps the day read, `day`: nothing of such a ride may depend on the calendar.
export function lookDay({ asked = null, day = null, standIn = null, fixed = false, today = pragueToday() }) {
  if (fixed && day) return day;
  return parts(asked) && (fixed || asked !== standIn) ? asked : today;
}
