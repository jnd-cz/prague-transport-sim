// SPDX-License-Identifier: AGPL-3.0-or-later
// Loopback development transport. One short masked JSON text frame per command. No extensions or fragments.
import { createHash } from 'node:crypto';

export function upgrade(req, socket, head, receive, close) {
  const key = req.headers['sec-websocket-key'];
  if (req.url !== '/city' || req.headers.upgrade?.toLowerCase() !== 'websocket' ||
      req.headers['sec-websocket-version'] !== '13' || !/^[a-zA-Z0-9+/]{22}==$/.test(key) ||
      req.headers.origin !== 'http://' + req.headers.host ||
      !['127.0.0.1:' + socket.localPort, 'localhost:' + socket.localPort].includes(req.headers.host)) {
    socket.destroy();
    return null;
  }
  const accept = createHash('sha1').update(key + '258EAFA5-E914-47DA-95CA-C5AB0DC85B11').digest('base64');
  socket.write('HTTP/1.1 101 Switching Protocols\r\nConnection: Upgrade\r\nUpgrade: websocket\r\nSec-WebSocket-Accept: ' + accept + '\r\n\r\n');
  socket.on('error', () => socket.destroy());
  socket.once('close', close);
  const send = (payload, op = 2) => {
    if (socket.destroyed || socket.writableLength > 1024 * 1024) return false;
    const n = payload.length;
    const h = Buffer.alloc(n < 126 ? 2 : n < 65536 ? 4 : 10);
    h[0] = 128 + op;
    if (n < 126) h[1] = n;
    else if (n < 65536) { h[1] = 126; h.writeUInt16BE(n, 2); }
    else { h[1] = 127; h.writeBigUInt64BE(BigInt(n), 2); }
    socket.write(Buffer.concat([h, payload]));
    return true;
  };
  let input = head, since = performance.now(), count = 0;
  const parse = (data) => {
    input = Buffer.concat([input, data]);
    while (input.length >= 2) {
      const op = input[0] & 15, len = input[1] & 127;
      if ((input[0] & 240) !== 128 || !(input[1] & 128) || len === 127 || (op >= 8 && len > 125)) return socket.destroy();
      if (len === 126 && input.length < 4) return;
      const n = len === 126 ? input.readUInt16BE(2) : len, start = len === 126 ? 8 : 6;
      if (n > 2048) return socket.destroy();
      if (input.length < start + n) return;
      if (performance.now() - since >= 1000) { count = 0; since = performance.now(); }
      if (++count > 120) return socket.destroy();
      const p = input.subarray(start, start + n);
      for (let i = 0; i < n; i++) p[i] ^= input[start - 4 + i % 4];
      input = input.subarray(start + n);
      if (op === 8) { send(p, 8); return socket.end(); }
      if (op === 9) { send(p, 10); continue; }
      if (op === 10) continue;
      if (op !== 1) return socket.destroy();
      let msg;
      try { msg = JSON.parse(p.toString('utf8')); } catch { return socket.destroy(); }
      receive(msg);
    }
  };
  socket.on('data', parse);
  if (head.length) queueMicrotask(() => parse(Buffer.alloc(0)));
  return (msg) => send(Buffer.from(JSON.stringify(msg)));
}
