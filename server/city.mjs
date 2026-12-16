// SPDX-License-Identifier: AGPL-3.0-or-later
// node server/city.mjs <timetable.ttp> [state directory] [port]. Only binds loopback.
import { createServer } from 'node:http';
import { readFile } from 'node:fs/promises';
import { readFileSync, writeFileSync, existsSync, mkdirSync, renameSync, appendFileSync } from 'node:fs';
import { resolve, dirname, basename } from 'node:path';
import { fileURLToPath } from 'node:url';
import { serialize, deserialize } from 'node:v8';
import { randomUUID } from 'node:crypto';
import { loadService } from '../src/cityService.js';
import { createWorld, restoreWorld, HZ } from '../src/cityWorld.js';
import { pump, CityHost } from '../src/cityHost.js';
import { upgrade } from './socket.mjs';

const root = fileURLToPath(new URL('../', import.meta.url));
const cityFiles = new Set(['graph', 'routes', 'junctions', 'placement', 'truth', 'lanes', 'tiles', 'heads']);
const dataPath = (name) => resolve(root, 'data', (name === 'truth' || name === 'tiles' ? name : 'city.' + name) + '.json');

export async function readService(timetable) {
  const read = (file) => {
    const b = readFileSync(file);
    return b.buffer.slice(b.byteOffset, b.byteOffset + b.byteLength);
  };
  return loadService((name, crc) => {
    if (name === 'timetable') return read(timetable);
    if (name === 'network' && /^[a-f0-9]{8}$/.test(crc)) return read(resolve(dirname(timetable), 'network-' + crc + '.ttp'));
    if (cityFiles.has(name)) return read(dataPath(name));
    throw Error('Unknown file ' + name);
  });
}

export function persistentHost(service, dir, startTime) {
  mkdirSync(dir, { recursive: true });
  const point = resolve(dir, 'world.bin'), log = resolve(dir, 'journal.jsonl');
  const world = existsSync(point) ? restoreWorld(deserialize(readFileSync(point)), service) : createWorld({ service, startTime });
  if (existsSync(log)) {
    const lines = readFileSync(log, 'utf8').split('\n');
    lines.pop();
    const base = world.tick;
    for (const line of lines) {
      const [tick, command] = JSON.parse(line);
      if (tick <= base) continue;
      while (world.tick < tick - 1) world.step();
      if (command) world.enqueue(command);
      else if (world.tick < tick) world.step();
    }
    if (world.queue.length) world.step();
  }
  function save() {
    writeFileSync(point + '.new', serialize(world.checkpoint()), { flush: true });
    renameSync(point + '.new', point);
    writeFileSync(log, '');
  }
  const journal = (tick, c) => appendFileSync(log, JSON.stringify([tick, c]) + '\n');
  save();
  const host = new CityHost(world, journal);
  return { host, save, record() {
    if (world.tick % (HZ * 60) === 0) save();
    else if (world.tick % HZ === 0) journal(world.tick, null);
  } };
}

export async function serve(timetable, dir, port = 8743) {
  const service = await readService(timetable);
  const { host, save, record } = persistentHost(service, dir);
  const server = createServer(async (req, res) => {
    const path = req.url.split('?')[0];
    let file, mime = 'application/octet-stream';
    if (path === '/' || path === '/authority.html') {
      file = resolve(root, 'authority.html');
      mime = 'text/html; charset=utf-8';
    } else if (path === '/city-view.html') {
      file = resolve(root, 'city-view.html'); mime = 'text/html; charset=utf-8';
    } else if (path === '/version.json') {
      res.writeHead(200, { 'Content-Type': 'application/json' });
      res.end(JSON.stringify({ data: service.version }));
      return;
    } else if (path === '/assets/furniture/ipr-street.glb' ||
               /^\/data\/(tiles|(city\.[a-zA-Z]+))\.(json|bin)$/.test(path) ||
               /^\/data\/tiles\/(far|landmarks|e-?\d+_n-?\d+\.(ground|objects))\.bin$/.test(path)) {
      file = resolve(root, path.slice(1));
    } else if (/^\/src\/(passengers\/)?[A-Za-z0-9_-]+\.js$/.test(path)) {
      file = resolve(root, path.slice(1)); mime = 'text/javascript; charset=utf-8';
    } else if (path === '/service/timetable.ttp') file = timetable;
    else if (path === '/service/network-' + service.version.split('/')[1] + '.ttp') file = resolve(dirname(timetable), basename(path));
    else for (const name of cityFiles) if (path === '/data/' + basename(dataPath(name))) file = dataPath(name);
    let data;
    try { if (file) data = await readFile(file); } catch { /* Missing tile or asset. */ }
    if (!data) { res.writeHead(404); res.end(); return; }
    res.writeHead(200, { 'Content-Type': mime, 'Cache-Control': 'no-store', 'Cross-Origin-Resource-Policy': 'same-origin' });
    res.end(data);
  });
  const peers = new Set();
  server.on('upgrade', (req, socket, head) => {
    if (peers.size >= 128) return socket.destroy();
    const actor = randomUUID();
    const send = upgrade(req, socket, head, (msg) => host.input(actor, msg), () => {
      peers.delete(socket); host.leave(actor);
    });
    if (send) { peers.add(socket); host.join(actor, send); }
  });
  const clock = { last: performance.now(), owed: 0 };
  const timer = setInterval(() => pump({ step() { host.step(); record(); } }, performance.now(), clock), 5);
  server.listen(port, '127.0.0.1', () => console.log('Prague · http://127.0.0.1:' + server.address().port + '/'));
  return { host, server, close() {
    clearInterval(timer);
    for (const socket of peers) socket.destroy();
    server.close();
    save();
  } };
}

if (process.argv[1] && resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  if (!process.argv[2]) throw Error('Pass the timetable .ttp path. Its matching network must be beside it.');
  const app = await serve(resolve(process.argv[2]), resolve(process.argv[3] || 'reports/city-state'), Number(process.argv[4] ?? 8743));
  process.once('SIGINT', app.close);
  process.once('SIGTERM', app.close);
}
