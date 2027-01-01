// SPDX-License-Identifier: AGPL-3.0-or-later
// tools/bench/ride_repeat.html's start (#1676), run before anything of the game: what a tool sets before the page loads
// (window.headless: the ride is stepped by the player of the recording alone), the maths functions wrapped where asked,
// then the game's page in place of this one. A classic script: the game's import map must come before any module.
//   ?ride=FILE     the recording to play at once, and its result shown (/reports/ride_repeat/ride.json without it)
//   ?by=tool       nothing played: tools/ride_repeat.py calls tools/bench/ride_repeat.js itself
//   ?maths=log     every call of a maths function inside a step counted: its inputs and its result (rideMaths below)
//   ?maths=near    their results rounded to 32 bits: a last digit that differs between two browsers is gone
(() => {
  const asked = new URLSearchParams(location.search), mode = asked.get('maths');
  window.headless = true;
  window.headlessDraw = false;

  // `**` is no function and cannot be wrapped: tools/bench/ride_repeat.js maths() tries it on inputs of its own
  const NAMES = ['sin', 'cos', 'tan', 'asin', 'acos', 'atan', 'atan2', 'exp', 'expm1', 'log', 'log2', 'log10', 'hypot', 'pow', 'sinh', 'cosh', 'tanh', 'cbrt', 'log1p'];
  const KEEP = 1 << 16; // calls kept of each function, spread over the ride
  if (mode === 'near') {
    for (const k of NAMES) { const f = Math[k]; Math[k] = (...a) => Math.fround(f(...a)); }
  } else if (mode === 'log') {
    const f64 = new Float64Array(1), u32 = new Uint32Array(f64.buffer), imul = Math.imul;
    const bits = (h, v) => { f64[0] = v === v ? v : 0; h = imul(h ^ u32[0], 16777619); return imul(h ^ u32[1] ^ (v === v ? 0 : 1), 16777619); };
    // `in`: inside a step (or the ride's making); `want`: how many more calls are listed in `calls`, with their place in the
    // code; `sites`: the places met so far, where `where` is set for the step
    const M = window.rideMaths = { in: false, want: 0, where: false, n: 0, a: 0, r: 0, calls: [], sites: {}, kept: {} };
    const place = () => {
      const at = new Error().stack.split('\n').map((l) => /\/(src\/[\w./-]+\.js|npm\/three@[^:?]*)[^:]*:(\d+):(\d+)/.exec(l)).filter(Boolean)[0];
      return at ? `${at[1]}:${at[2]}:${at[3]}` : 'elsewhere';
    };
    NAMES.forEach((name, i) => {
      const f = Math[name], kept = M.kept[name] = { every: 1, seen: 0, calls: [] };
      Math[name] = (...a) => {
        const r = f(...a);
        if (!M.in) return r;
        let h = bits(2166136261, i);
        for (const v of a) h = bits(h, v);
        // (sums, so the order of the calls does not count)
        M.n++; M.a = (M.a + h) | 0; M.r = (M.r + bits(h, r)) | 0;
        if (kept.seen++ % kept.every === 0) {
          kept.calls.push(a);
          if (kept.calls.length >= KEEP) { kept.calls = kept.calls.filter((_, k) => k % 2 === 0); kept.every *= 2; }
        }
        if (M.want > 0) { M.want--; M.calls.push([name, a, r, place()]); }
        if (M.where) { const k = `${name} ${place()}`; M.sites[k] = (M.sites[k] || 0) + 1; }
        return r;
      };
    });
  }

  const said = (text) => { const p = document.getElementById('said'); if (p) p.textContent = text; };
  (async () => {
    const r = await fetch('/index.html');
    if (!r.ok) throw new Error(`index.html: ${r.status}`);
    const html = await r.text();
    // (a ride behind the menu alone, as the tests open the page; the game reads the address as it starts)
    history.replaceState(null, '', '/index.html?line=city&trams=0&traffic=off');
    document.open();
    document.write(html);
    document.close();
    if (asked.get('by') === 'tool') return;
    const { show } = await new Promise((done, failed) => {
      // (the game's own modules first: its import map has to be there before one of ours is asked for)
      const t = setInterval(() => { if (window.cityPage?.ride) { clearInterval(t); import('/tools/bench/ride_repeat.js').then(done, failed); } }, 200);
    });
    await show(asked.get('ride') || '/reports/ride_repeat/ride.json');
  })().catch((e) => { console.error(e); said(`Not played: ${e.message || e}`); });
})();
