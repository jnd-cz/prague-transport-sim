// SPDX-License-Identifier: AGPL-3.0-or-later
// The last minute's frames as a strip on the F8 overlay (#1225 step 2): each frame the log counted (src/perf.js PerfLog,
// its latest frames) a bar as high as its interval, up to 100 ms, the hitches red (50 ms or 3 medians), the frames
// over 33 ms orange; lines at 16.7, 33 and 50 ms; under it the minute's count of frames and hitches and the longest. Drawn
// twice a second while F8 is on, nothing while it is off. Both pages (src/main.js, src/cityDrive.js).
const W = 480, H = 64, SPAN = 60000, TOP = 100; // px; ms of the strip; ms at its top
const EVERY = 500; // ms between draws

export class PerfStrip {
  constructor() {
    const c = (this.canvas = document.createElement('canvas'));
    c.id = 'perfStrip';
    c.width = W; c.height = H + 14;
    c.hidden = true;
    Object.assign(c.style, { position: 'fixed', top: '8px', left: '50%', transform: 'translateX(-50%)', zIndex: 7, pointerEvents: 'none',
      background: 'rgba(0,0,0,.55)', borderRadius: '6px' });
    document.body.appendChild(c);
    this.on = false;
    this.drawn = -Infinity;
  }

  // each frame: shown with the overlay (`on`), drawn from the log every EVERY ms
  update(now, on, log) {
    if (on !== this.on) { this.on = on; this.canvas.hidden = !on; this.drawn = -Infinity; }
    if (!on || now - this.drawn < EVERY) return;
    this.drawn = now;
    const g = this.canvas.getContext('2d'), frames = log.recent(now, SPAN), lim = log.hitchMs, y = (ms) => H - (Math.min(ms, TOP) / TOP) * H;
    g.clearRect(0, 0, W, H + 14);
    g.strokeStyle = 'rgba(255,255,255,.25)';
    g.beginPath();
    for (const ms of [1000 / 60, 1000 / 30, 50]) { g.moveTo(0, y(ms) + 0.5); g.lineTo(W, y(ms) + 0.5); }
    g.stroke();
    let hitches = 0, max = 0;
    for (const [t, ms] of frames) {
      const x = Math.floor(((t - (now - SPAN)) / SPAN) * W), hitch = ms >= lim;
      if (hitch) hitches++;
      if (ms > max) max = ms;
      g.fillStyle = hitch ? '#f44' : ms > 33.4 ? '#fa3' : '#7c9';
      g.fillRect(x, y(ms), 1, H - y(ms));
    }
    g.fillStyle = '#ddd';
    g.font = '11px system-ui, sans-serif';
    g.fillText(`last minute: ${frames.length} frames, ${hitches} hitches (from ${Math.round(lim)} ms), the longest ${Math.round(max)} ms`, 4, H + 11);
    this.last = { frames: frames.length, hitches, max }; // (tools/test_city_perf.py)
  }
}
