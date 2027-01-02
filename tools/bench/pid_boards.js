// SPDX-License-Identifier: AGPL-3.0-or-later
// Deterministic masks, worker timetable and mounted faces for tools/test_pid_boards.py (#1572).
import { boardTime, drawBoard, WIDTH, HEIGHT } from '/src/pidDisplay.js';
import { nextDepartures, rideLegs } from '/src/pidDepartures.js';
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

// The player's ride with no trip of the day (#1665): its row among the timetable's
export function ride() {
  const day = { stopIds: ['a', 'b', 'c', 'd'], callStops: [[0, 1, 2], [0, 1], [0, 1, 2], [3, 0]].map((x) => Int32Array.from(x)),
    calls: [[0, 100, 190, 200, 0, 380], [0, 100, 0, 220], [0, 0, 0, 90, 0, 300], [0, 0, 0, 50]].map((x) => Int32Array.from(x)) };
  const legs = rideLegs(['a', 'b', 'c', 'd'], day);
  check(legs.join() === '100,210,' && legs[2] === null, 'legs: the median trip from stop to stop, none where no tram runs: ' + legs);
  const stop = (n, id, target, more) => ({ n, i: n, id, name: id.toUpperCase(), target, trip: 0, sched: null, ...more });
  const stops = [stop(0, 'a', 0), stop(1, 'b', 400), stop(2, 'c', 1000), stop(3, 'd', 1500, { last: true })];
  const game = { clock: 36000, stops, nextStop: 0, onRun: true, tram: { s: 0 },
    run: { legs, trips: [{ id: 'ride', line: '22', head: 'Pohořelec' }] } };
  const calls = [60, 200, 400, 500, 600, 700, 800].map((t, i) => ['t' + i, 36000 + t, '1', 'Kobylisy', 1, 'C']);
  const at = (id, list = calls) => nextDepartures(list, id, { arrows: { C: 'left' } }, game), mine = (id) => at(id, []).map((r) => r.seconds)[0];
  stops[0].arrived = true;
  check(mine('a') === 0 && mine('b') === 100 && mine('c') === 310 && mine('d') === undefined, 'due at each stop ahead by the legs, none at its last');
  const rows = at('b');
  check(rows.map((r) => r.seconds).join() === '60,100,200,400,500,600' && rows[1].source === 'ride' && rows[1].line === '22' &&
    rows[1].destination === 'Pohořelec' && rows[1].arrow === 'left', 'in the order of time, the last row alone pushed off');
  Object.assign(stops[0], { departClock: 36010, done: true });
  Object.assign(game, { nextStop: 1, tram: { s: 300 } });
  check(mine('a') === undefined && mine('b') === 25 && mine('c') === 235, 'gone where it left, the rest of the way ahead');
  stops[1].arrived = true;
  check(mine('b') === 0 && mine('c') === 210, 'due while it stands');
  delete game.run.legs;
  check(mine('c') === 120, 'without a timetable, by the distance');
  game.onRun = false;
  check(!at('c', []).length, 'off its route, or carrying nobody: not on the boards');
  Object.assign(game, { onRun: true, run: null });
  check(!at('c', []).length, 'no run: not on the boards');
  return 'a ride without a trip: legs, order, departure, off its route';
}

export function connectors() {
  const net = { routes: { mode: [0, 3], short: ['9', '133'] },
    stops: { id: ['a', 'b', 'c'], name: ['A', 'B', 'C'] } };
  const tt = {
    meta: { first: '20261225', days: 1, units: { '0': 1, '3': 60 } }, calendars: { masks: [[1], [0]] },
    sequences: { icons: ['Mb', '', '', '', ''], route: [0, 1], shape: [-1, -1], stops: [2, 3], stop: [0, 2, 0, 1, 2], flags: [0, 0, 0, 1, 0],
      headsign: ['', '', 'Direct', '', ''] },
    profiles: { sequence: [0, 1], run: [120, 1, 2], dwell: [0, 0, 1, 0, 0] },
    trips: { icons: ['Ra', '', ''], profile: [0, 1, 1], calendar: [0, 0, 1], start: [120, 2, 3], idKind: [0, 0, 0], idText: ['tram', 'bus', 'off'],
      flags: [0, 2, 0], headsign: ['C', 'C', 'C'] }, runs: { calendar: [] },
  };
  const day = packDay(net, tt, null, { calls: true, ids: true, boardStops: ['a', 'b', 'c'] });
  check(day.signIcons.get('a') === 'Mb' && day.headIcons.get('tram') === 'Ra', 'pack supplies transfer icons');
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
    ['trips.txt', 'route_id,service_id,trip_id,trip_headsign,wheelchair_accessible,headsign_icons\nb,on,bus,C,1,\nb,off,off,X,0,\nt,on,tram,T,2,Ra\n'],
    ['stops.txt', 'stop_id,stop_name,stop_lat,stop_lon\na,A,50,14\nb,B,50,14\nc,C,50,14\nd,A,50,14\n'],
    ['stop_times.txt', 'trip_id,stop_id,stop_sequence,departure_time,arrival_time,pickup_type,stop_headsign,stop_icons\n' +
      'bus,a,1,24:01:00,24:01:00,0,Direct\nbus,b,2,24:03:00,24:03:00,1,\nbus,c,3,24:05:00,24:05:00,0,\n' +
      'off,a,1,11:11:00,11:11:00,0,\noff,b,2,11:12:00,11:12:00,0,\n' +
      'tram,c,2,01:00:00,01:00:00,0,\ntram,a,1,00:40:00,00:40:00,0,T2,Mb\n'],
  ]));
  const feed = await readFeed(await zip.arrayBuffer(), null, { boardStops: ['a', 'b', 'c', 'd'] });
  const a = feed.boards.get('a');
  check(feed.trips.length === 1 && feed.stops.size === 2 && a.length === 2, 'zip leaves tram trips and stops alone');
  check(a[0].join() === 'tram,2400,9,T2,0,C' && a[1].join() === 'bus,86460,133,Direct,1,B', 'full zip board calls');
  for (const id of ['b', 'c', 'd']) check(!feed.boards.get(id).length, 'drop-only, terminal and same-name neighbour');
  const { withTransfer } = await import('/src/cityRun.js');
  const { loadSignFont } = await import('/src/passengerSigns.js');
  const worker = await readRuns(await zip.arrayBuffer(), { depots: [] }, null, { calls: true, ids: true, boardStops: ['a'] });
  const title = withTransfer('C', worker.headIcons.get('tram')), next = withTransfer('A', worker.signIcons.get('a'));
  check(title === 'C [R]' && next === 'A [B]', 'worker returns both transfer columns');
  await loadSignFont();
  const { tramMatrix } = await import('/src/passengerSigns.js');
  const panel = (dest) => tramMatrix({ family: 'bustec', role: 'front', width: 144, height: 19, line: '9', dest });
  for (const name of [title, next]) {
    const plain = panel(name[0]);
    check(panel(name).some((dot, i) => dot !== plain[i]), 'transfer changes the rendered face');
  }
  return 'all-mode zip, terminal and drop-only filters, exact platform';
}

export async function mounted(records) {
  const { TrackGraph } = await import('/src/trackGraph.js');
  const { PerspectiveCamera } = await import('three');
  const { boardThings } = await import('/src/pidBoards.js');
  const get = async (path) => (await fetch('/data/' + path)).json();
  const [{ pidBoards: sites, vehicleRuns }, stops, placement, graph, zip] = await Promise.all([
    get('truth.json'), get('city.stops.json'), get('city.placement.json'), get('city.graph.json'),
    fetch('/data/tram.gtfs.zip').then((r) => r.arrayBuffer()),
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
  const signs = stops.stops.filter((s) => sites[s.id]).map((s) => ({ ...s, z: 200 }));
  check(signs.length === ids.length && ids.length === 103, 'all 103 installations have a platform');
  const legacy = { sites, graph: new TrackGraph(graph), placement: async () => placement };
  const old = await boardThings(signs, legacy, null);
  const scene = { userData: { lamps: 1 } }, camera = new PerspectiveCamera();
  for (const board of old.filter((o) => o.isLOD)) {
    const { stop, placement: mast } = board.userData;
    const g = records.find((rec) => rec.id === stop);
    const [inner, outer] = placement.stops.find((st) => st.id === stop).band, { at } = sites[stop];
    const slack = at ? { x: 0.011, y: 0.011, h: 0.00011, z: 0, back: 0.11, across: 0.011 } : {}; // a read place is projected on the track: its last digit
    for (const k of ['x', 'y', 'h', 'z', 'back', 'across']) {
      check(mast.legacy && Math.abs(g[k] - mast[k]) <= (slack[k] ?? 0), `old tile matches build at ${stop}: ${k} ${mast[k]}, built ${g[k]}`);
    }
    if (at) check(g.read && Math.hypot(g.x - at[0], g.y - at[1]) < 0.05 && g.across - 1.32 > 1.25, 'mast where it was read at ' + stop);
    else {
      check(g.across - 1.32 > inner && g.across + 0.15 < outer, 'panel and foot within platform at ' + stop);
    }
    const [a] = board.levels[0].object.children;
    a.onBeforeRender(null, scene);
    check(a.material.map.image.data.some(Boolean) && !board.userData.rows.length, 'review shows the title without departures');
    board.dispose();
  }
  check(!legacy.placements.size, 'old tile placement cleanup');
  // The lower street under Lihovar D is another sidewalk. Interpolate the sloping deck
  // in the old tile's own frame and ignore the roof, slab and an upper pedestrian level.
  const lihovar = records.find((r) => r.id === 'U337Z12P');
  const deck = (z) => [-2, -2, z, 6, -2, z + 0.8, -2, 2, z];
  const buf = new Float32Array([...deck(0), ...deck(-0.4), ...deck(9), ...deck(-0.1)]).buffer;
  const header = { o: [lihovar.x, lihovar.y, 200], classes: ['slab', 'sidewalk', 'roof'], runs: [[3], [6], [3]] };
  const raised = await boardThings(signs.filter((s) => s.id === lihovar.id), legacy, null, { height: () => 191 },
    { header, buf, at: 0, end: buf.byteLength });
  check(legacy.placements.get(lihovar.id).z === 199.8, 'Lihovar D stands on its deck');
  for (const o of raised) o.dispose?.();
  const state = { sites, day, game };
  const things = await boardThings(records, state, null);
  check(state.placements.get(andel).reason === 'read on the orthophoto' && state.placements.get('U20Z1P').reason === 'clear of surveyed shelter' && state.placements.get('U474Z8P').across > 5,
    'a mast read at Anděl, shelter clearance at Královský letohrádek and the Vienna-type kerb at Vysočany');
  let faces = 0, rows = 0, freed = 0, materials = 0, planes = 0;
  for (const board of things.filter((o) => o.isLOD)) {
    board.traverse((node) => check(!node.matrixAutoUpdate, 'fixed platform sign transforms'));
    const { placement: p } = board.userData;
    check(p.source && p.estimated === !sites[board.userData.stop].at && p.glyphs && !p.legacy, 'placement provenance');
    const [a, b] = board.levels[0].object.children;
    const fire = (mesh, distance) => {
      camera.position.copy(board.position);
      camera.position.z += distance;
      camera.updateMatrixWorld();
      board.update(camera);
      check(board.levels[0].object.visible, 'no dark replacement at ' + distance);
      mesh.onBeforeRender(null, scene, camera);
    };
    check(a.material === b.material && a.geometry === b.geometry, 'one material and plane per board');
    check(a.position.z > 0 && b.position.z === -a.position.z && a.rotation.y === 0 && b.rotation.y === Math.PI,
      'opposing normal and text orientation');
    const m = a.material.map;
    m.addEventListener('dispose', () => freed++);
    a.material.addEventListener('dispose', () => materials++);
    a.geometry.addEventListener('dispose', () => planes++);
    game.clock = 31680;
    const initial = m.version;
    fire(a, 55);
    const v = m.version;
    check(v === initial + 1 && m.image.data.some(Boolean), 'one upload for both faces');
    check(board.userData.rows.length <= 6, 'bounded timetable');
    rows += board.userData.rows.length;
    fire(b, -55);
    check(m.version === v, 'pause does not upload');
    game.clock += 60;
    fire(b, -64);
    check(m.version === v, 'distant face keeps the last lit frame');
    fire(b, -55);
    fire(a, 55);
    check(m.version === v + 1, 'one repaint on approach after a simulated minute');
    board.dispose();
    faces += 2;
  }
  check(rows && faces === 2 * ids.length && !state.placements.size, 'faces made, populated and released');
  check([freed, materials, planes].every((n) => n === ids.length), 'each shared resource disposed once');
  return ids.length + ' installations, ' + rows + ' rows, ' + freed + ' textures released';
}
