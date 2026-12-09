// SPDX-License-Identifier: AGPL-3.0-or-later
// Each voice and codec has one file of complete, independently decodable clips.
export class AnnouncementPacks {
  constructor(manifest, base, cache, decode) {
    Object.assign(this, { manifest, base, cache, decode });
    this.clips = new Map();
    this.files = new Map();
    this.previous = new Map();
    this.fallback = new Set();
  }

  load(voice, keys) {
    const missing = [...new Set(keys)].filter(key => !this.clips.has(voice + '/' + key));
    if (missing.length) {
      // Decide the fallback once before decoding later batches for the same voice.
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
    const bytes = await this.read(this.manifest.packs[voice][codec]);
    return Promise.all(keys.map(key => {
      const [offset, length] = this.manifest.segments[key].clips[voice][codec];
      return this.decode(bytes.slice(offset, offset + length));
    }));
  }

  read(file) {
    const url = new URL(file.path, this.base);
    url.searchParams.set('v', this.manifest.audioVersion);
    const name = url.href;
    if (!this.files.has(name)) {
      const loading = this.cache.then(async cache => {
        const saved = await cache?.match(name).catch(() => null);
        const response = saved || await fetch(name);
        const bytes = await response.arrayBuffer();
        if (response.status !== 200 || bytes.byteLength !== file.size) {
          if (saved) await cache.delete(name).catch(() => {});
          throw new Error('Invalid announcement pack ' + file.path + ' (HTTP ' + response.status + ')');
        }
        if (cache && !saved) await cache.put(name, new Response(bytes)).catch(() => {});
        return bytes;
      }).catch(error => {
        this.files.delete(name);
        throw error;
      });
      this.files.set(name, loading);
    }
    return this.files.get(name);
  }
}
