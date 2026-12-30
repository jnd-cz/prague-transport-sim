// SPDX-License-Identifier: AGPL-3.0-or-later
// A file fetched with patience (#1590). A server that refuses a connection or never answers stopped the start, or left it
// waiting for good. Now a file that is lost is asked for again, `tries` times in all, without a word to the player; each
// loss is kept in `lost`, which goes with a note (src/report.js; the maintainer, 2026-12-28).
//
// Lost is: the connection refused or broken off, an answer that says "later" (408, 429, 5xx), or no byte for `quiet` s.
// Not lost: a file the server does not have (404), and a slow one, as long as it keeps coming. Nor is one that waits its
// turn: the browser asks for a few at once, so a file's quiet time begins when those asked for before it bring no more
// bytes. The time the page's own work blocks its thread is not the server's: a look counts 2 s at the most.
// (src/loading.js) again: the first and the longest pause before a file the page went on without is asked for once more;
// anew: how long after its last try a file lost for good is asked for afresh when it is needed again;
// (src/later.js) code: how long a script fetched after the start may take; (src/groundFile.js) work: how long a worker with
// tiles to decode may say nothing
export const patience = { quiet: 20, tries: 3, pauses: [1, 3], again: [30, 480], anew: 60, code: 60, work: 30, ...globalThis.patience }; // (s; the tests shorten it)

// the losses since the page opened: { t: s since then, file, why, n: which try } and, when the file came after all,
// { t, file, why: 'came', n }; the newest KEEP
export const lost = [];
const KEEP = 40;
const LATER = new Set([408, 429]);
const fileOf = (url) => String(url).split('?')[0].replace(/^(https?:\/\/[^/]+)?\//, '');
export function note(url, why, n) {
  if (lost.length >= KEEP) lost.shift();
  lost.push({ t: Math.round(performance.now() / 100) / 10, file: fileOf(url), why, n });
}

// ---- the quiet time, one clock for all files on their way
const open = new Set(); // { came: a byte since the last look, quiet: ms, stop() }, in the order asked
const LOOK = 500, MOST = 2000; // ms
let clock = null, last = 0;
function look() {
  const now = performance.now(), dt = Math.min(now - last, MOST);
  last = now;
  let moving = false;
  for (const f of open) {
    if (f.came) moving = true;
    f.quiet = moving ? 0 : f.quiet + dt;
    f.came = false;
    if (f.quiet > patience.quiet * 1000) f.stop();
  }
}
function watch(f) {
  open.add(f);
  if (!clock) { last = performance.now(); clock = setInterval(look, LOOK); }
}
function done(f) {
  open.delete(f);
  if (!open.size) { clearInterval(clock); clock = null; }
}

const answer = (status, bytes) => ({ ok: !!bytes, status, bytes, json: () => JSON.parse(new TextDecoder().decode(bytes)) });

// one try: the answer, and its bytes when it is a file
async function ask(url, hear) {
  const c = new AbortController(), f = { came: false, quiet: 0, silent: false, stop() { this.silent = true; c.abort(); } };
  watch(f);
  try {
    const res = await fetch(url, { ...hear.init, signal: c.signal });
    f.came = true;
    if (!res.ok) return answer(res.status, null);
    hear.start?.(res);
    if (!res.body) { const b = new Uint8Array(await res.arrayBuffer()); hear.bytes?.(b.length); return answer(res.status, b); }
    const reader = res.body.getReader(), chunks = [];
    let n = 0;
    for (;;) {
      const { done: end, value } = await reader.read();
      if (end) break;
      f.came = true;
      chunks.push(value);
      n += value.length;
      hear.bytes?.(n);
    }
    const bytes = new Uint8Array(n);
    let o = 0;
    for (const b of chunks) { bytes.set(b, o); o += b.length; }
    return answer(res.status, bytes);
  } catch (e) {
    throw f.silent ? new Error(`no answer for ${patience.quiet} s`) : e;
  } finally { done(f); }
}

// The file at `url`: { ok, status, bytes (Uint8Array, null when not ok), json() }. Throws when every try was lost to the
// connection. hear: { init (fetch's), start(response), bytes(n so far), lost(why, n: the try, more: whether it is asked
// for again) }
export async function patient(url, hear = {}, tries = patience.tries) {
  for (let n = 1; ; n++) {
    let got = null, error = null;
    try { got = await ask(url, hear); } catch (e) { error = e; }
    const later = got && !got.ok && (got.status >= 500 || LATER.has(got.status));
    if (got && !later) {
      if (n > 1) note(url, got.ok ? 'came' : `HTTP ${got.status}`, n);
      return got;
    }
    const why = error ? String(error.message || error) : `HTTP ${got.status}`, more = n < tries;
    note(url, why, n);
    hear.lost?.(why, n, more);
    if (!more) {
      if (error) throw error;
      return got;
    }
    await new Promise((r) => setTimeout(r, 1000 * (patience.pauses[n - 1] ?? patience.pauses[patience.pauses.length - 1])));
  }
}
