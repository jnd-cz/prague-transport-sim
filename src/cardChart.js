// SPDX-License-Identifier: AGPL-3.0-or-later
// A review card's own chart (#1107): the heights the finding carries along a line (`f.chart`: { unit, x: [...], xy:
// [[x, y], ...], series: [{ key, name, color, dash?, dots?, y: [...] }] }, written by the tool that made the card, e.g.
// tools/edge_radius_review.py), drawn as the track-height profile is (src/trackHeightProfile.js): the same element ids
// and series buttons, so the card's cursor, its click that moves the camera and its series' switches work on it. It
// needs no route: review mode on the city's tiles draws it (src/cityMain.js).
const esc = (s) => String(s).replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const ok = (v) => Number.isFinite(v);

export function cardChart(f) {
  const c = f.chart;
  if (!c || !Array.isArray(c.x) || c.x.length < 2 || !Array.isArray(c.series)) return null;
  const lines = c.series.filter((s) => !s.dots), core = (lines.length ? lines : c.series).flatMap((s) => s.y).filter(ok);
  if (!core.length) return null;
  // (the scale is the lines': a point far off them, the ground under a bridge, is left out of the picture)
  const lo = Math.min(...core), hi = Math.max(...core), pad = Math.max((hi - lo) * 0.2, 0.05);
  const z0 = lo - pad, z1 = hi + pad, x0 = c.x[0], x1 = c.x[c.x.length - 1];
  const w = 360, h = 210, left = 42, right = 350, top = 12, bottom = 180;
  const X = (x) => left + (x - x0) / (x1 - x0) * (right - left), Y = (z) => bottom - (z - z0) / (z1 - z0) * (bottom - top);
  let svg = `<svg id="heightProfile" viewBox="0 0 ${w} ${h}" width="100%" style="background:#1b1f27;border-radius:6px;cursor:crosshair">`;
  const step = [0.02, 0.05, 0.1, 0.2, 0.5, 1, 2, 5, 10].find((t) => (z1 - z0) / t <= 7) || 20;
  for (let z = Math.ceil(z0 / step) * step; z < z1; z += step) {
    svg += `<line x1="${left}" x2="${right}" y1="${Y(z)}" y2="${Y(z)}" stroke="#333a46"/><text x="${left - 4}" y="${Y(z) + 3}" fill="#aaa" font-size="8" text-anchor="end">${z.toFixed(step < 0.1 ? 2 : step < 1 ? 1 : 0)}</text>`;
  }
  for (const s of c.series) {
    let body = '';
    if (s.dots) {
      body = s.y.map((v, i) => (ok(v) && v >= z0 && v <= z1 ? `<circle cx="${X(c.x[i])}" cy="${Y(v)}" r="1.8" fill="${esc(s.color)}"><title>${esc(s.name)}: ${v.toFixed(2)} m</title></circle>` : '')).join('');
    } else {
      let path = '', drawing = false;
      s.y.forEach((v, i) => {
        if (!ok(v)) { drawing = false; return; }
        path += `${drawing ? 'L' : 'M'}${X(c.x[i]).toFixed(1)},${Y(Math.max(z0, Math.min(z1, v))).toFixed(1)}`;
        drawing = true;
      });
      body = `<path d="${path}" fill="none" stroke="${esc(s.color)}" stroke-width="1.6"${s.dash ? ` stroke-dasharray="${esc(s.dash)}"` : ''}/>`;
    }
    svg += `<g data-series="${esc(s.key)}">${body}</g>`;
  }
  svg += `<line x1="${X(0)}" x2="${X(0)}" y1="${top}" y2="${bottom}" stroke="#ff2fd0" stroke-dasharray="2 3"/>`;
  svg += `<line id="heightCursor" x1="0" x2="0" y1="${top}" y2="${bottom}" stroke="#fff" visibility="hidden"/><text x="${left}" y="198" fill="#ddd" font-size="9">${Math.round(x0)} m</text><text x="${right}" y="198" fill="#ddd" font-size="9" text-anchor="end">${Math.round(x1)} m</text></svg>`;
  const exaggeration = ((bottom - top) / (right - left) * (x1 - x0) / (z1 - z0)).toFixed(0);
  const buttons = c.series.map((s) => `<button data-height-series="${esc(s.key)}" aria-pressed="true" style="border-color:${esc(s.color)}">${esc(s.name)}</button>`).join('');
  const built = c.series.find((s) => s.key === 'built') || lines[0] || c.series[0];
  return {
    html: `<div class="dim" style="font-size:11px;line-height:1.2">${esc(c.unit || 'm')} · vertical exaggeration ${exaggeration}× · click chart: move camera</div><div class="rvRow">${buttons}</div>${svg}`,
    points: c.x.map((x, i) => ({ x, xy: c.xy?.[i] || [f.x, f.y], game: ok(built.y[i]) ? built.y[i] : null })), x0, x1, left, right, width: w,
  };
}
