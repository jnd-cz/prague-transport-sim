// SPDX-License-Identifier: AGPL-3.0-or-later
// Dev checks (not part of the game): a day of the timetable as the city's page reads it (src/timetables.js dayTimetable):
// the host's pack or cut where the page is given an archive (`--timetables`, tools/timetable_archive.py, #1471), else the
// pinned feed's. For tools/bench/city_run.js openTrip and tools/bench/city_shift.js.
import { readRuns } from '../../src/runCards.js';
import { archiveIndex, dayTimetable, timetableBuffer } from '../../src/timetables.js';
import { feedDays } from '../../src/gtfsRuns.js';

const json = async (u) => { const r = await fetch(u); if (!r.ok) throw new Error(`${u}: ${r.status}`); return r.json(); };

// { day: src/runCards.js readRuns' answer for `date` (YYYY-MM-DD), archive: whether it is an archive's }; a day no
// timetable here covers is refused (the page would take the pinned feed's first)
export async function readDay(date) {
  const [depots, truth, zip, { versions, pack }] = await Promise.all([json('/data/city.depots.json'), json('/data/truth.json'),
    fetch('/data/tram.gtfs.zip').then((r) => r.arrayBuffer()), archiveIndex()]);
  const game = { ...(await feedDays(zip)), buffer: zip, size: zip.byteLength };
  const { pick, date: on } = dayTimetable([], game, date, versions, pack);
  if (on !== date) {
    throw new Error(pack || versions.length ? `neither the archive given nor the pinned feed has the day ${date}`
      : `the pinned feed has no day ${date} (its first: ${on}; a host's archive has the later ones: --timetables)`);
  }
  const day = await readRuns(await timetableBuffer(pick, game), { ...truth.vehicleRuns, track: depots.stops }, date, { calls: true, ids: true });
  return { day, archive: pick !== game };
}
