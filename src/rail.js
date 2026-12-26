// SPDX-License-Identifier: AGPL-3.0-or-later
// The rail of a run: what lies on it (dry, wet, leaves, snow), apart from the weather drawn (#1557; the maintainer,
// 2026-12-24). The look may change by the minute; the rail is the simulation's alone and changes only at moments
// written into the run's record, so a replay, a continued run and a seeded check meet the same rail.
// The record is one line of text: the rail at the run's start, then each change with the game's clock (s) it came at,
// `dry,43830.5:wet`. The menu's choice and the address's `&rail=` are read as a record too, so a whole run's rail can be
// asked for again.
export const RAILS = ['dry', 'wet', 'leaves', 'snow']; // (src/tram.js ADHESION, SPIN_LEFT)
// what each weather (src/weather.js WEATHER_LOOK) leaves on the rail, where none is picked for it
export const RAIL_OF = { dry: 'dry', rain: 'wet', leaves: 'leaves', snow: 'snow' };

// The rail a run is asked for: `asked` (the menu's or the address's) where it names one, else by the weather `look`
export const railFor = (asked, look) => (RAILS.includes(String(asked ?? '').split(',')[0]) ? String(asked) : RAIL_OF[look] ?? 'dry');

export class RailRecord {
  constructor(text = 'dry') {
    const [first, ...rest] = String(text).split(',');
    this.asked = String(text);
    this.first = this.now = RAILS.includes(first) ? first : 'dry';
    this.changes = []; // [clock, rail], those made
    this.ahead = rest.map((x) => x.split(':')).map(([c, rail]) => [c ? +c : NaN, rail]) // (those of the record still to come)
      .filter(([c, rail]) => Number.isFinite(c) && RAILS.includes(rail)).sort((a, b) => a[0] - b[0]);
  }

  // the rail another from the clock on, written down (its hundredths cut off: read again, it comes at the same step);
  // false where it is that one already
  change(rail, clock) {
    if (!RAILS.includes(rail) || rail === this.now) return false;
    this.changes.push([Math.floor(clock * 100) / 100, rail]);
    this.now = rail;
    return true;
  }

  // the record's changes due by the clock made; whether the rail is another for it
  tick(clock) {
    const was = this.now;
    while (this.ahead.length && this.ahead[0][0] <= clock) { const [c, rail] = this.ahead.shift(); this.change(rail, c); }
    return this.now !== was;
  }

  // the record of a run continued at the clock, `text` and `asked` as it was kept: its rail till then, and still ahead
  // what this one was asked for; asked for another rail than then, that one from here on, a change like any other
  resume(text, asked, clock) {
    const kept = new RailRecord(text), mine = new RailRecord(this.asked);
    kept.tick(clock); mine.tick(clock);
    Object.assign(this, { first: kept.first, now: kept.now, changes: kept.changes, ahead: mine.ahead });
    if (this.asked !== asked) this.change(mine.now, clock);
  }

  toString() { return [this.first, ...this.changes.map(([c, rail]) => `${c}:${rail}`)].join(','); }
}
