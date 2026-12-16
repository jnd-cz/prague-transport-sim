// SPDX-License-Identifier: AGPL-3.0-or-later
import { loadService } from './cityService.js';
import { createWorld, restoreWorld } from './cityWorld.js';
import { CityHost, pump } from './cityHost.js';

let host, clock, rate = 1;
const actor = 'local';
self.onmessage = async ({ data }) => {
  try {
    if (!host && data.type === 'init') {
      const service = await loadService(async (name, crc) => {
        if (name === 'timetable' && data.timetable) return data.timetable;
        if (name === 'network' && data.network) return data.network;
        const path = name === 'network' ? 'service/network-' + crc + '.ttp' :
          name === 'timetable' ? 'service/timetable.ttp' :
            'data/' + (name === 'truth' || name === 'tiles' ? name : 'city.' + name) + '.json';
        const r = await fetch('../' + path);
        if (!r.ok) throw Error(path + ' · ' + r.status);
        return r.arrayBuffer();
      });
      const world = data.point ? restoreWorld(data.point, service) : createWorld({ service, startTime: data.startTime });
      host = new CityHost(world);
      host.join(actor, (msg) => postMessage(msg));
      clock = { last: performance.now(), owed: 0 };
      setInterval(() => pump(host, performance.now(), clock, rate), 8);
    } else if (host && data.type === 'rate' && [0, 1, 4].includes(data.value)) rate = data.value;
    else if (host && data.type === 'save') postMessage({ type: 'save', point: host.world.checkpoint() });
    else host?.input(actor, data);
  } catch (e) { postMessage({ type: 'error', message: e.message }); }
};
