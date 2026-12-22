// SPDX-License-Identifier: AGPL-3.0-or-later
// The worker of tools/bench/sim_messages.py (#37, docs/decisions/2026-12-20-simulation-worker.md, stage 1): a stand-in
// for the simulation's core. It steps by its own clock as the design has it (a short timer, the time passed added up, a
// step for each 1/hz s owed, at most CAP a wake) and posts a snapshot a step: a buffer of `bytes`, every value written.
// `transfer`: the buffer moves to the page and comes back to be filled again; else it is copied (one kept here).
// At the end it posts what it saw of itself: the gaps between its wakes, the steps a wake took, the time to fill a
// buffer, the buffers it had to make, the steps it dropped at the cap.
const CAP = 6, WAKE = 4; // steps a wake at most; ms between wakes asked of the timer
const pool = [];

self.onmessage = ({ data }) => {
  if (data.type === 'back') { pool.push(data.buffer); return; }
  if (data.type !== 'start') return;
  const { bytes, hz, seconds, transfer } = data, step = 1000 / hz;
  const wakes = [], perWake = [], fills = [];
  let tick = 0, owed = 0, made = 0, dropped = 0, own = null;
  const t0 = performance.now();
  let last = t0;
  const timer = setInterval(() => {
    const now = performance.now();
    wakes.push(now - last);
    owed += now - last;
    last = now;
    let n = 0;
    while (owed >= step && n < CAP) {
      owed -= step; n++; tick++;
      const f0 = performance.now();
      let buf = transfer ? pool.pop() : own;
      if (!buf || buf.byteLength !== bytes) { buf = new ArrayBuffer(bytes); made++; if (!transfer) own = buf; }
      const a = new Float32Array(buf);
      for (let i = 0; i < a.length; i++) a[i] = tick + i * 0.001;
      const f1 = performance.now();
      fills.push(f1 - f0);
      const msg = { type: 'snap', tick, sent: performance.timeOrigin + f1, buffer: buf };
      if (transfer) postMessage(msg, [buf]); else postMessage(msg);
    }
    if (n) perWake.push(n);
    if (owed >= step) { dropped += Math.floor(owed / step); owed %= step; } // (too slow for real time: the game plays slower)
    if (now - t0 >= seconds * 1000) {
      clearInterval(timer);
      postMessage({ type: 'done', ticks: tick, made, dropped, wakes, perWake, fills });
    }
  }, WAKE);
};
