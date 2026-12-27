// SPDX-License-Identifier: AGPL-3.0-or-later
// Deterministic masks, worker timetable and mounted faces for tools/test_pid_boards.py (#1572).
import { boardTime, drawBoard, WIDTH, HEIGHT } from '/src/pidDisplay.js';
import { nextDepartures } from '/src/pidDepartures.js';
import { packDay } from '/src/timetablePack.js';
import { readRuns } from '/src/runCards.js';

const check = (v, msg) => { if (!v) throw new Error(msg); };

export function layout() {
  const panel = { name: 'Biskupcova', code: 'A', ...boardTime('2026-12-25', 42900),
    rows: [[10, 'Sídliště Řepy', 5], [9, 'Sídliště Řepy', 6], [11, 'Spořilov', 7], [133, 'Sídliště Malešice', 13],
      [7, 'Kotlářka', 14], [9, 'Sídliště Řepy', 14]].map(([line, destination, n], i) =>
      ({ line, destination, seconds: n * 60, low: +(i < 5), arrow: i === 3 ? 'left' : 'up' })) };
  const mask = drawBoard(panel);
  const lit = (x, y, w = 1, h = 1) => {
    let n = 0;
    for (let j = y; j < y + h; j++) for (let i = x; i < x + w; i++) n += mask[j * WIDTH + i] / 255;
    return n;
  };
  check(mask.length === WIDTH * HEIGHT && lit(0, 0, WIDTH, HEIGHT) === 4333, 'lit LEDs on six-row reference');
  check(lit(0, 20, WIDTH) === WIDTH && lit(0, 114, WIDTH) === WIDTH, 'both full-width dividers');
  check(lit(29, 27, 10, 10) && !lit(29, 97, 10, 10), 'low-floor flag');
  check(lit(44, 4) && lit(44, 29) && lit(44, 43) && lit(98, 26) && !lit(99, 26), 'title, row origins and caron');
  check(lit(200, 73) && !lit(200, 31) && lit(205, 28), 'turn and straight arrows');
  check(panel.date === 'pátek 25.12.2026' && panel.time === '11:55', 'local service date');
  const next = boardTime('2026-12-31', 86461);
  check(next.date === 'pátek 01.01.2027' && next.time === '00:01', 'midnight into new year');
  check(boardTime('2026-01-01', -1).date === 'středa 31.12.2025', 'lead before midnight');
  const long = { ...panel.rows[0], destination: 'Ž'.repeat(100), seconds: 58 };
  drawBoard({ ...panel, rows: [long] }, mask);
  check(!lit(196, 25, 4, 12) && lit(222, 28, 12, 9) && !lit(0, 39, 256, 71), 'clip long headsign, <1, clear unused rows');
  drawBoard({ ...panel, rows: [] }, mask);
  check(!lit(0, 21, 256, 93), 'empty schedule');
  return 'six rows, 4,333 reference dots, clear and clip, calendar';
}

export function running() {
  const calls = [['us', 86000, '11', 'Spojovací', 1], ['late', 86398, '9', 'Řepy', 0], ['past', 86390, '7', 'Lehovec'],
    ['bus', 86410, '133', 'Malešice', 1, 'Olšanská'], ['gone', 86425, '1', 'Bílá Hora']];
  const me = { id: 's', trip: 0, sched: 86000, i: 0 };
  const n = { move: { trip: { id: 'late' } }, late: 30, tau: 86370 };
  const game = { stops: [me], nextStop: 0, clock: 86400, run: { trips: [{ id: 'us' }] }, trams: { near: new Map([[0, n]]) } };
  const read = () => nextDepartures(calls, 's', { arrows: { Olšanská: 'left' } }, game);
  const list = read();
  check(list.map((r) => r.trip).join() === 'us,bus,gone,late', 'late vehicle reorders calls');
  check(list[0].seconds === 0 && list[1].arrow === 'left' && list[3].seconds === 28, 'player, next-stop arrow, AI delay');
  check(JSON.stringify(list) === JSON.stringify(read()), 'pause is stable');
  me.departClock = game.clock;
  n.tau = 86398;
  game.clock += 30;
  check(!read().length, 'expired, departed and past calls disappear');
  return 'live delay, player departure, midnight, pause';
}

export function connectors() {
  const net = { routes: { mode: [0, 3], short: ['9', '133'] },
    stops: { id: ['a', 'b', 'c'], name: ['A', 'B', 'C'] } };
  const tt = {
    meta: { first: '20261225', days: 1, units: { '0': 1, '3': 60 } }, calendars: { masks: [[1], [0]] },
    sequences: { route: [0, 1], shape: [-1, -1], stops: [2, 3], stop: [0, 2, 0, 1, 2], flags: [0, 0, 0, 1, 0],
      headsign: ['', '', 'Direct', '', ''] },
    profiles: { sequence: [0, 1], run: [120, 1, 2], dwell: [0, 0, 1, 0, 0] },
    trips: { profile: [0, 1, 1], calendar: [0, 0, 1], start: [120, 2, 3], idKind: [0, 0, 0], idText: ['tram', 'bus', 'off'],
      flags: [0, 2, 0], headsign: ['C', 'C', 'C'] }, runs: { calendar: [] },
  };
  const day = packDay(net, tt, null, { boardStops: ['a', 'b', 'c'] });
  const a = day.boards.get('a');
  check(day.trips.length === 1 && a.length === 2, 'active bus and tram, only tram simulated');
  check(a[1].join() === 'bus,180,133,Direct,1,B', 'dwell, pack time units, call headsign and accessibility');
  check(!day.boards.get('b').length && !day.boards.get('c').length, 'no boarding at drop-off or terminus');
  return 'all-mode pack and shared-platform departures';
}

export async function fullZip() {
  const { zipFiles } = await import('/src/tramFeed.js');
  const { readFeed } = await import('/src/gtfsRuns.js');
  const zip = await zipFiles(new Map([
    ['feed_info.txt', 'feed_start_date,feed_end_date\n20261225,20261225\n'],
    ['calendar_dates.txt', 'service_id,date,exception_type\non,20261225,1\n'],
    ['routes.txt', 'route_id,route_type,route_short_name\nb,3,133\nt,0,9\n'],
    ['trips.txt', 'route_id,service_id,trip_id,trip_headsign,wheelchair_accessible\nb,on,bus,C,1\nb,off,off,X,0\nt,on,tram,T,2\n'],
    ['stops.txt', 'stop_id,stop_name,stop_lat,stop_lon\na,A,50,14\nb,B,50,14\nc,C,50,14\nd,A,50,14\n'],
    ['stop_times.txt', 'trip_id,stop_id,stop_sequence,departure_time,arrival_time,pickup_type,stop_headsign\n' +
      'bus,a,1,24:01:00,24:01:00,0,Direct\nbus,b,2,24:03:00,24:03:00,1,\nbus,c,3,24:05:00,24:05:00,0,\n' +
      'off,a,1,11:11:00,11:11:00,0,\noff,b,2,11:12:00,11:12:00,0,\n' +
      'tram,c,2,01:00:00,01:00:00,0,\ntram,a,1,00:40:00,00:40:00,0,T2\n'],
  ]));
  const feed = await readFeed(await zip.arrayBuffer(), null, { boardStops: ['a', 'b', 'c', 'd'] });
  const a = feed.boards.get('a');
  check(feed.trips.length === 1 && feed.stops.size === 2 && a.length === 2, 'zip leaves tram trips and stops alone');
  check(a[0].join() === 'tram,2400,9,T2,0,C' && a[1].join() === 'bus,86460,133,Direct,1,B', 'full zip board calls');
  for (const id of ['b', 'c', 'd']) check(!feed.boards.get(id).length, 'drop-only, terminal and same-name neighbour');
  return 'all-mode zip, terminal and drop-only filters, exact platform';
}

export async function mounted() {
  const { boardThings } = await import('/src/pidBoards.js');
  const get = async (path) => (await fetch('/data/' + path)).json();
  const [{ pidBoards: sites, vehicleRuns }, stops, zip] = await Promise.all([
    get('truth.json'), get('city.stops.json'), fetch('/data/tram.gtfs.zip').then((r) => r.arrayBuffer()),
  ]);
  const ids = Object.keys(sites);
  const andel = 'U1040Z4P', next = 'Na Knížecí';
  const hints = nextDepartures([
    ['short', 100, '12', next, 1, next],
    ['through', 120, '12', 'Sídliště Barrandov', 1, next],
    ['night', 140, '907', 'Baně', 1, next],
    ['diverted', 160, '12', next, 1, 'Křížová'],
  ], andel, sites[andel], { clock: 90 });
  check(hints.length === 4 && hints[0].arrow === 'right' && hints.slice(1).every((r) => !r.arrow),
    'Anděl D arrow requires the observed next stop and destination');
  const day = await readRuns(zip, vehicleRuns, null, { calls: true, ids: true, boardStops: ids });
  const game = { clock: 31680, stops: [] };
  const signs = stops.stops.filter((s) => sites[s.id]).map((s) => ({ ...s, x: s.q[0], y: s.q[1], h: 0, z: 0 }));
  check(signs.length === ids.length && ids.length > 0, 'all installations have a platform');
  const things = boardThings(signs, { sites, day, game }, null);
  let faces = 0, rows = 0, freed = 0;
  for (const board of things.filter((o) => o.isLOD)) {
    board.traverse((node) => check(!node.matrixAutoUpdate, 'fixed platform sign transforms'));
    const [a, b] = board.levels[0].object.children, fire = () => a.onBeforeRender(null, { userData: { lamps: 1 } });
    for (const mesh of [a, b]) mesh.material.map.addEventListener('dispose', () => freed++);
    game.clock = 31680;
    fire();
    const m = a.material.map, v = m.version;
    check(m.image.data.some(Boolean) && m.image.data.every((x, i) => x === b.material.map.image.data[i]), 'both faces');
    check(board.userData.rows.length <= 6, 'bounded timetable');
    rows += board.userData.rows.length;
    fire();
    check(m.version === v, 'pause does not upload');
    game.clock += 60;
    fire();
    check(m.version > v, 'simulated minute repainted');
    board.dispose();
    faces += 2;
  }
  check(rows && faces === 2 * ids.length && freed === faces, 'faces made, populated and released');
  return ids.length + ' installations, ' + rows + ' rows, ' + freed + ' textures released';
}
