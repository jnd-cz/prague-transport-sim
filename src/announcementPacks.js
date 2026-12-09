// SPDX-License-Identifier: AGPL-3.0-or-later
// Each pack is a sequence of complete clips. A request can cover several nearby names.
function ranges(entries) {
  const groups = [];
  for (const clip of entries.sort((a, b) => a.start - b.start)) {
    const last = groups.at(-1);
    if (last && clip.start - last.end <= 4096) {
      last.end = clip.end;
      last.clips.push(clip);
    } else groups.push({ start: clip.start, end: clip.end, clips: [clip] });
  }
  while (groups.length > 3) {
    let nearest = 0;
    for (let i = 1; i < groups.length - 1; i++) {
      if (groups[i + 1].start - groups[i].end < groups[nearest + 1].start - groups[nearest].end) nearest = i;
    }
    const [right] = groups.splice(nearest + 1, 1);
    groups[nearest].end = right.end;
    groups[nearest].clips.push(...right.clips);
  }
  return groups;
}

export class AnnouncementPacks {
  constructor(manifest, base, cache, decode) {
    Object.assign(this, { manifest, base, cache, decode });
    this.clips = new Map();
    this.whole = new Map();
    this.previous = new Map();
    this.fallback = new Set();
  }

  load(voice, keys) {
    const missing = [...new Set(keys)].filter(key => !this.clips.has(voice + '/' + key));
    if (missing.length) {
      // Serial requests for a voice let a whole-file response satisfy all following ranges.
      const last = this.previous.get(voice);
      const batch = Promise.resolve(last).catch(() => {}).then(async () => {
        if (this.fallback.has(voice)) return this.decodeClips(voice, missing, 'mp3');
        try {
          return await this.decodeClips(voice, missing, 'opus');
        } catch {
          const parts = await this.decodeClips(voice, missing, 'mp3');
          this.fallback.add(voice);
          return parts;
        }
      });
      this.previous.set(voice, batch);
      for (const [i, key] of missing.entries()) {
        const id = voice + '/' + key;
        const clip = batch.then(parts => parts[i]).catch(error => {
          this.clips.delete(id);
          throw error;
        });
        this.clips.set(id, clip);
      }
    }
    return Promise.all(keys.map(key => this.clips.get(voice + '/' + key)));
  }

  async decodeClips(voice, keys, codec) {
    const groups = await Promise.all(['common', 'stops'].map(async group => {
      const entries = keys.filter(key => key.startsWith('stop-') === (group === 'stops')).map(key => {
        const [start, length] = this.manifest.segments[key].clips[voice][codec];
        return { key, start, end: start + length };
      });
      if (!entries.length) return [];
      const file = this.manifest.packs[voice][group][codec];
      const url = new URL(file.path, this.base);
      url.searchParams.set('v', this.manifest.audioVersion);
      const cache = await this.cache;
      const clipUrl = key => url.href + '&clip=' + key;
      const ready = new Map();
      const missing = (await Promise.all(entries.map(async clip => {
        const saved = await cache?.match(clipUrl(clip.key)).catch(() => null);
        if (!saved) return clip;
        ready.set(clip.key, await saved.arrayBuffer());
      }))).filter(Boolean);
      const batches = group === 'common' && missing.length
        ? [{ start: 0, end: file.size, clips: missing }] : ranges(missing);
      for (const { start, end, clips } of batches) {
        const { bytes, offset } = await this.read(url.href, file.size, start, end, cache);
        for (const clip of clips) {
          const part = bytes.slice(clip.start - offset, clip.end - offset);
          ready.set(clip.key, part);
          if (cache) await cache.put(clipUrl(clip.key), new Response(part)).catch(() => {});
        }
      }
      return [...ready];
    }));
    const bytes = new Map(groups.flat());
    return Promise.all(keys.map(key => this.decode(bytes.get(key))));
  }

  async read(url, size, start, end, cache) {
    const whole = this.whole.get(url);
    if (whole) return { bytes: whole, offset: 0 };
    const saved = await cache?.match(url).catch(() => null);
    const full = start === 0 && end === size;
    const response = saved || await fetch(url, full ? {} : { headers: { Range: 'bytes=' + start + '-' + (end - 1) } });
    const bytes = await response.arrayBuffer();
    if (response.status === 200 && bytes.byteLength === size) {
      this.whole.set(url, bytes);
      if (cache && !saved) await cache.put(url, new Response(bytes)).catch(() => {});
      return { bytes, offset: 0 };
    }
    if (response.status === 206 && bytes.byteLength === end - start &&
        response.headers.get('Content-Range') === 'bytes ' + start + '-' + (end - 1) + '/' + size) {
      return { bytes, offset: start };
    }
    throw new Error('Invalid announcement pack response for ' + url + ' (HTTP ' + response.status + ')');
  }
}
