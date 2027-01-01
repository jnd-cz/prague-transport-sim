// SPDX-License-Identifier: AGPL-3.0-or-later
// The tram's sounds (Web Audio). The game raises named events and sets parameters; the loops follow the parameters.
// A sound pack (#528; docs/vehicles.md, Sound packs) gives an event a recording (or a list, one picked at random)
// and a loop a recording pitched by its parameter; every event and loop it leaves out keeps the built-in sound,
// synthesised here: traction motor whine, rolling noise, rail joints, the frogs, flange squeal, the T3 bell, door
// buzzer and the clicks of the controller, the contactors and the relays.
import { T3, CAR_PITCH } from './tram.js';
import { TR37_SPEC } from './tr37.js';
import { AnnouncementPacks } from './announcementPacks.js';
import { patient } from './patient.js';
import { missing, came } from './missing.js';

// A pack's `gain` and a loop's, held to 0..PACK_GAIN_MAX whatever the pack says (src/packageRules.json sound.maxGain:
// the check refuses others at install, #713; here for a pack installed before it): the master's 0.6 times a recording
// at full scale times more than this is past clipping.
const PACK_GAIN_MAX = 2;
const packGain = (g) => (g == null ? g : Math.min(PACK_GAIN_MAX, Math.max(0, Number.isFinite(g) ? g : 1)));

// The events the game raises (one entry a line: tools/sound_lists.py writes them into docs/vehicles.md).
export const EVENTS = {
  'door.open': 'the doors start opening (their clip starts)',
  'door.close': 'the doors start closing (their clip starts)',
  'door.buzzer': 'the door alert before the doors close',
  'bell': 'the main bell',
  'joint': 'a bogie over a rail joint (every 18 m)',
  'points': 'an axle over a switch\'s frog',
  'crossing': 'an axle over a rail of a diamond crossing',
  'notch.up': 'the controller moved to a higher command',
  'notch.down': 'the controller moved to a lower command',
  'lineContactor': 'the line contactor closes or opens',
  'lineContactor.close': 'the line contactor closes; falls back to lineContactor',
  'lineContactor.open': 'the line contactor opens; level follows interrupted traction current, falls back to lineContactor',
  'contactor': 'a field-weakening stage of the accelerator',
  'trackBrake.on': 'the track brakes\' magnets drop',
  'trackBrake.off': 'the track brakes\' magnets lift',
  'indicator.tick': 'the indicators\' relay, lamps on',
  'indicator.tock': 'the indicators\' relay, lamps off',
  'switch.radio': 'a switch set by the radio control (IRC)',
  'switch.contact': 'a switch set by the overhead contact',
  'switch.iron': 'a switch set by hand with the switch iron',
  'heating': 'a heating switch',
  'warning': 'the cab\'s warning beep',
  'crash': 'a collision',
};
// The loops a pack may replace and the parameter that pitches each (its reference: `refSpeed` m/s or `refRpm`).
export const LOOPS = {
  'motor': 'traction motors and gears: pitched by speed, loud by the motor current',
  'rolling': 'rolling noise: pitched and loud by speed',
  'flange': 'flange squeal in curves under 20 m radius and on sliding wheels: not pitched',
  'mg': 'the motor-generator and its fans: pitched by mgRpm',
};
// The parameters the loops follow (TramAudio.params).
export const PARAMS = {
  'speed': 'm/s',
  'motorCurrent': 'A',
  'curveRadius': 'm (the curve\'s speed limit standing in for it: under 20 m radius squeals)',
  'mgRpm': 'rpm',
  'slide': '0/1: wheels locked and sliding',
  'trackBrake': '0/1: the track brakes on',
};
// a loop's built-in loudness at its loudest (the synthesis below): a pack's recording plays at its share of it
const LOOP_MAX = { motor: 0.145, rolling: 0.4, flange: 0.07, mg: 0.05 };
const SOUND_WAIT = 8000; // ms: the longest a ride's start waits for its sound pack (usePack, #1605)

// T3 hypoid mesh and TE 022 armature slots (docs/research/tram-equipment.md §§8, 11).
// Per shaft turn: the 7-tooth pinion, its second harmonic and the 29 slots. Levels are listening settings.
const SHAFT_HZ = TR37_SPEC.gear / (2 * Math.PI * TR37_SPEC.wheelR);
const MOTOR_TONES = [[2, 0.32], [7, 0.48], [7.03, 0.14], [14, 0.10], [29, 0.095]];
// Listening settings, not measured physical constants (#590). The master still controls mute and pause.
export function lineContactorReleaseLevel(current, config) {
  const { minGain = 0.25, maxGain = 1, refCurrent = 480 } = config ?? {};
  return minGain + (maxGain - minGain) * Math.min(1, Math.max(0, current || 0) / refCurrent);
}
// a T3 set's axles behind its front, m (src/tram.js T3: the pivots 6.4 m apart, a bogie's wheelbase 1.9 m)
const WHEELBASE = 1.9;
export const axlesBehind = (cars) => Array.from({ length: cars }, (_, k) => k * CAR_PITCH + T3.length / 2)
  .flatMap((c) => [c - T3.bogies / 2, c + T3.bogies / 2]).flatMap((p) => [p - WHEELBASE / 2, p + WHEELBASE / 2]);
// a diamond crossing's two rails of the other track, either side of where the data puts it (the angle is not known)
const RAILS = [-0.7175, 0.7175];

// A short wheel impact with a low knock and a brighter rail ring. The previous narrow-band click
// could be masked by the rolling noise (#634). Frequencies and decay are synthesis settings.
const RAIL_IMPACTS = {
  points: [160, 540, 2200],
  crossing: [190, 720, 1650],
};

function railImpactBuffer(ctx, noise, [body, rail, ring], offset) {
  const rate = ctx.sampleRate, n = Math.ceil(0.1 * rate);
  const buffer = ctx.createBuffer(1, n, rate), samples = buffer.getChannelData(0);
  let peak = 0;
  for (let i = 0; i < n; i++) {
    const t = i / rate, phase = 2 * Math.PI * t;
    const knock = Math.sin(phase * body) * Math.exp(-t / 0.022);
    const metal = (0.46 * Math.sin(phase * rail) + 0.19 * Math.sin(phase * ring)) * Math.exp(-t / 0.015);
    const attack = (noise[offset + i + 1] - noise[offset + i]) * 0.26 * Math.exp(-t / 0.004);
    samples[i] = (knock + metal + attack) * Math.min(1, t / 0.001, (0.1 - t) / 0.015);
    peak = Math.max(peak, Math.abs(samples[i]));
  }
  // Leave headroom when the two rails of a diamond and consecutive axles sound close together.
  for (let i = 0; i < n; i++) samples[i] *= 0.32 / peak;
  return buffer;
}

// The shared Czech announcement catalogue (#894).
const PACK = new URL('../assets/announcements/manifest.json', import.meta.url);
const CLIP_CACHE = 'tram-announcement-audio-';
let recordedVoices = ['Aoede', 'Algieba', 'Sulafat'];
let catalogueRequest;
const BROWSER_VOICE = 'browser';
// How long a call that is due waits for its recording before the browser's own Czech voice says it (ms, #1605; the
// maintainer, 2026-12-29). Short, for 100 m before the sign are some 7 s at 50 km/h. No such voice: it waits on.
const SPEECH_WAIT = 3000;
const DISTANCES = [100, 50, 0];
const options = { voice: recordedVoices[0], distance: DISTANCES[0], volume: 100 };
try {
  const voice = localStorage.getItem('tram.announcementVoice');
  const distance = localStorage.getItem('tram.announcementDistance');
  const volume = localStorage.getItem('tram.announcementVolume');
  if (voice) options.voice = voice;
  if (distance !== null && DISTANCES.includes(+distance)) options.distance = +distance;
  if (volume !== null && +volume >= 0 && +volume <= 100) options.volume = +volume;
} catch { /* storage unavailable */ }
// the master volume, 0..100 % of the master's 0.6 (the menu's Audio tab, #896): the shift's sounds and the announcements
let masterVolume = 100;
try { const v = localStorage.getItem('tram.volume'); if (v !== null && +v >= 0 && +v <= 100) masterVolume = +v; } catch { /* storage unavailable */ }
export const volume = () => masterVolume;

function czechSpeechVoice() {
  if (typeof globalThis.SpeechSynthesisUtterance !== 'function') return null;
  const voices = globalThis.speechSynthesis?.getVoices().filter(voice => /^cs(?:[-_]|$)/i.test(voice.lang));
  return voices?.find(voice => voice.default) ?? voices?.find(voice => voice.localService) ?? voices?.[0];
}

function selectedAnnouncementVoice() {
  const { voice } = options;
  if (voice === 'off' || (voice === BROWSER_VOICE && czechSpeechVoice()) || recordedVoices.includes(voice)) return voice;
  return recordedVoices[0];
}

function announcementCatalogue() {
  catalogueRequest ??= fetch(PACK).then(response => {
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    return response.json();
  }).then(pack => {
    if (!pack.lines || !pack.segments || !pack.voices?.length ||
        !pack.voices.every(voice => pack.packs?.[voice]?.opus && pack.packs?.[voice]?.mp3)) {
      throw new Error('Invalid announcement catalogue');
    }
    recordedVoices = pack.voices;
    return pack;
  }).catch(error => {
    catalogueRequest = null;
    throw error;
  });
  return catalogueRequest;
}

export function initAnnouncementMenu(getLang, onLangChange) {
  const line = document.getElementById('selLine');
  const voice = document.getElementById('optAnnouncementVoice');
  const distance = document.getElementById('optAnnouncementDistance');
  const volume = document.getElementById('optAnnouncementVolume');
  for (const value of DISTANCES) distance.add(new Option(String(value), String(value)));
  const off = new Option('', 'off');
  const browser = new Option('', BROWSER_VOICE);
  const addRecorded = () => voice.replaceChildren(...recordedVoices.map(value => new Option(value, value)), off);
  addRecorded();
  distance.value = String(options.distance);
  volume.value = String(options.volume);
  const rows = [voice.closest('label'), distance.closest('label'), volume.closest('label')];
  const showVolume = () => { rows[2].querySelector('output').value = `${volume.value}%`; };
  const visibility = () => { for (const row of rows) row.hidden = !line.value; };
  const translate = () => {
    const cs = getLang() === 'cs';
    rows[0].querySelector('span').textContent = cs ? 'Hlas hlášení' : 'Announcement voice';
    rows[1].querySelector('span').textContent = cs ? 'Spuštění hlášení' : 'Announcement timing';
    rows[2].querySelector('span').textContent = cs ? 'Hlasitost hlášení' : 'Announcement volume';
    off.text = cs ? 'Vypnuto' : 'Off';
    const native = czechSpeechVoice();
    if (native) {
      browser.text = `${cs ? 'Český hlas prohlížeče' : 'Browser Czech voice'} (${native.name})`;
      if (!browser.parentNode) voice.add(browser, off);
    } else browser.remove();
    voice.value = selectedAnnouncementVoice();
    for (const opt of distance.options) opt.text = +opt.value ? `${opt.value} m` : cs ? 'Při zastavení' : 'On arrival';
  };
  voice.addEventListener('change', () => {
    options.voice = voice.value;
    try { localStorage.setItem('tram.announcementVoice', options.voice); } catch { /* storage unavailable */ }
  });
  distance.addEventListener('change', () => {
    options.distance = +distance.value;
    try { localStorage.setItem('tram.announcementDistance', distance.value); } catch { /* storage unavailable */ }
  });
  volume.addEventListener('input', () => {
    options.volume = +volume.value;
    showVolume();
    try { localStorage.setItem('tram.announcementVolume', volume.value); } catch { /* storage unavailable */ }
  });
  showVolume();
  translate();
  announcementCatalogue().then(() => { addRecorded(); translate(); }).catch(() => {});
  onLangChange(translate);
  globalThis.speechSynthesis?.addEventListener('voiceschanged', translate);
  visibility();
  // main populates the line menu after loading the world.
  new MutationObserver(visibility).observe(line, { childList: true });
  line.addEventListener('change', visibility);
}

// What a call says at a platform before the next stop (#894, tools/announcements.py `notices`, by the stop's ID): the
// transfer to the metro or a train while it runs (its marked span of the service day, `t` in s: the stop's departure,
// else the clock), the roadway one gets off onto. Nobody gets off at a trip's first stop (`first`): no roadway there
// (the maintainer, 2026-12-19).
const DAY_BREAK = 3 * 3600; // s: the service day's first second (tools/announcements.py)
function noticesAt(pack, id, t, first) {
  const n = pack.notices?.[id];
  if (!n) return [];
  const s = t == null ? null : ((t - DAY_BREAK) % 86400 + 86400) % 86400 + DAY_BREAK;
  const runs = (span) => span && (s === null || (s >= span[0] && s <= span[1]));
  return [...['metro', 'train'].filter((k) => runs(n[k])), ...(n.road && !first ? ['road'] : [])];
}

// The calls of a run, each its clips' keys: the stop's name, whether it is a request stop, its platform's notices, the next
// stop's name or the terminus. A prebuilt line's stops do not carry their platforms' IDs: the catalogue has them in the run's
// order (`lines`); another itinerary's stops without an ID are called by their names alone.
export function callsForRun(pack, line, stops, terminus, clock = null) {
  const verified = pack.lines[line];
  const same = verified?.length === stops.length && verified.every((stop, i) =>
    stop.name === stops[i].name && stop.request === !!stops[i].request &&
    (stops[i].id == null || stops[i].id === stop.id));
  const names = new Map(Object.entries(pack.names)), id = (i) => (same ? verified[i].id : stops[i].id);
  const clipFor = (i) => pack.platformClips?.[id(i)] ?? names.get(stops[i].name) ?? names.get(pack.platformNames?.[id(i)]);
  return stops.map((stop, i) => {
    const name = clipFor(i), first = i === 0 || !!stops[i - 1].last; // (a shift's next trip starts past the last stop of the one before)
    if (!name) return [];
    const segments = [name, ...(stop.request ? ['request'] : []), ...noticesAt(pack, id(i), stop.dep ?? stop.sched ?? clock, first)];
    const next = stops[i + 1];
    // (the city's: a run's trip's last stop, `last`, #1285; else the ride's end stop)
    if (line === 'city' ? stop.last ?? (terminus != null && stop.id === terminus) : !next) segments.push('terminus');
    else if (next && clipFor(i + 1)) {
      segments.push('next', clipFor(i + 1));
      if (next.request) segments.push('next-request');
    }
    return segments;
  });
}

async function openClipCache(version) {
  if (!globalThis.caches || !version) return null;
  const name = CLIP_CACHE + version;
  try {
    const cache = await caches.open(name);
    for (const old of await caches.keys()) {
      if (old.startsWith(CLIP_CACHE) && old !== name) void caches.delete(old).catch(() => {});
    }
    return cache;
  } catch { return null; }
}

function trimAnnouncement(buffer) {
  // Keep a margin around spoken audio for quiet consonants.
  const samples = buffer.getChannelData(0);
  const audible = x => Math.abs(x) >= 0.005;
  const first = samples.findIndex(audible);
  if (first < 0) return samples;
  const margin = Math.round(buffer.sampleRate * 0.065);
  return samples.subarray(Math.max(0, first - margin), samples.findLastIndex(audible) + margin + 1);
}

export class StopAnnouncements {
  constructor() {
    this.run = null;
    this.current = null;
    this.source = null;
    this.playing = false;
    this.stoodIn = 0; // the calls the browser's voice said for a recording (game.audio.announcements: the tests, the console)
  }

  prepareRun(line, stops, startStop) {
    this.stopSource();
    this.stopSpeech();
    this.current = null;
    this.run = stops[startStop] ? {
      line: String(line), stops, startStop, queue: [], seen: new Set(), preloads: new Map(),
      through: startStop + 1, progress: startStop, started: false,
    } : null;
    if (this.active) this.startRun();
  }

  prepareRide(stops, nextStop, terminus, clock = null) {
    let run = this.run;
    if (run?.line !== 'city') {
      this.prepareRun('city', stops, nextStop);
      run = this.run;
    }
    if (!run) return;
    // The free ride keeps its metres when it extends or diverts. Carry forward only calls
    // for the same visit, and make the queued calls and preloads follow the new way.
    const visit = stop => stop.id + ':' + Math.round(stop.target);
    const seen = new Set([...run.seen].map(i => run.stops[i]).filter(Boolean).map(visit));
    const currentStop = run.stops[this.current?.i];
    if (currentStop) {
      const currentIndex = stops.findIndex(stop => visit(stop) === visit(currentStop));
      if (currentIndex < 0) {
        this.stopSource();
        this.stopSpeech();
        this.current = null;
      } else this.current.i = currentIndex;
    }
    run.seen = new Set(stops.map((stop, i) => seen.has(visit(stop)) ? i : -1)
      .filter(i => i >= 0));
    Object.assign(run, { stops, terminus, clock, queue: [], progress: nextStop, through: nextStop + 1 });
    run.preloads.clear();
    if (run.pack) run.calls = callsForRun(run.pack, run.line, stops, terminus, clock);
    this.preload(run.through);
  }

  setAudio(ctx, active, finishing, muted) {
    if (!ctx) return;
    if (!this.output) {
      this.ctx = ctx;
      this.output = ctx.createGain();
      this.output.connect(ctx.destination);
    }
    this.output.gain.value = muted ? 0 : 0.6 * options.volume / 100 * masterVolume / 100;
    this.active = active;
    this.playing = active || finishing;
    this.muted = muted;
    if (muted && this.run) {
      this.run.queue = this.run.queue.filter(clip => clip.voice !== BROWSER_VOICE);
      if (this.current?.voice === BROWSER_VOICE) {
        this.stopSpeech();
        this.current = null;
      }
    }
    if (!this.playing) {
      this.stopSpeech();
      if (this.source) {
        this.current.offset += this.ctx.currentTime - this.current.started;
        this.stopSource();
      }
      return;
    }
    if (active) {
      this.startRun();
      if (this.run) this.preload(this.run.through);
    }
    this.play();
  }

  startRun() {
    const run = this.run;
    if (!run || run.started) return;
    run.started = true;
    announcementCatalogue().then(pack => {
      if (this.run !== run) return;
      run.calls = callsForRun(pack, run.line, run.stops, run.terminus, run.clock);
      run.pack = pack;
      if (this.reader?.manifest !== pack) {
        this.reader = new AnnouncementPacks(pack, PACK, openClipCache(pack.audioVersion),
          bytes => this.ctx.decodeAudioData(bytes).then(trimAnnouncement));
      }
      run.reader = this.reader;
      if (run.line !== 'city') this.announce(run.startStop);
      this.preload(run.through);
      this.play();
    }).catch(error => {
      if (this.run === run) {
        this.run = null;
        console.warn('Could not load the stop announcements', error);
      }
    });
  }

  preload(i) {
    const run = this.run;
    if (!run) return;
    run.through = Math.min(Math.max(run.through, i), run.stops.length - 1);
    const voice = selectedAnnouncementVoice();
    if (!run.pack || voice === BROWSER_VOICE || voice === 'off') return;
    const pending = [];
    for (let j = run.progress; j <= run.through; j++) {
      const keys = run.calls[j];
      if (keys?.length && !run.preloads.get(j)?.has(voice)) pending.push([j, keys]);
    }
    if (!pending.length) return;
    const keys = [...new Set(pending.flatMap(([, keys]) => keys))];
    const clips = run.reader.load(voice, keys);
    const indexed = clips.then(parts => new Map(keys.map((key, i) => [key, parts[i]]))).catch(error => {
      if (this.run === run) console.warn('Could not preload the stop announcement', error);
      return null;
    });
    for (const [j, keys] of pending) {
      const voices = run.preloads.get(j) ?? new Map();
      const preload = indexed.then(parts => {
        if (!parts && voices.get(voice) === preload) voices.delete(voice);
        return parts && keys.map(key => parts.get(key));
      });
      voices.set(voice, preload);
      run.preloads.set(j, voices);
    }
  }

  updateVoice() {
    if (this.menuVoice === options.voice) return;
    this.menuVoice = options.voice;
    if (this.run) this.preload(this.run.through);
  }

  approach(i, ahead, at) {
    const run = this.run;
    if (!this.active || !run?.pack || (run.line !== 'city' && i <= run.startStop) || run.seen.has(i)) return;
    if (!at && (options.distance === 0 || ahead < 0 || ahead > options.distance)) return;
    this.announce(i);
  }

  announce(i) {
    const run = this.run;
    run.seen.add(i);
    run.progress = Math.max(run.progress, i);
    this.preload(i);
    const voice = selectedAnnouncementVoice();
    if (voice === 'off' || (voice === BROWSER_VOICE && this.muted)) return;
    run.queue.push({ i, voice });
    this.play();
  }

  play() {
    const run = this.run;
    if (!this.playing || !run?.pack || this.source || this.utterance) return;
    if (!this.current) {
      const next = run.queue.shift();
      if (!next) return;
      const { i, voice } = next;
      if (voice === BROWSER_VOICE) {
        this.current = next;
        this.playSpeech(next);
        return;
      }
      const buffers = run.preloads.get(i)?.get(voice) ?? Promise.resolve(null); // (none: it was lost)
      const clip = this.current = { i, voice, offset: 0 };
      // (in a pause it is said when the ride goes on)
      const speak = () => {
        if (this.current !== clip || clip.buffer || !czechSpeechVoice()) return false;
        clip.voice = BROWSER_VOICE;
        this.stoodIn++;
        this.play();
        return true;
      };
      const timer = setTimeout(speak, SPEECH_WAIT);
      buffers.then(parts => {
        clearTimeout(timer);
        if (this.current !== clip || clip.voice === BROWSER_VOICE) return; // (said meanwhile)
        if (!parts && speak()) return;
        if (parts) {
          // One buffer keeps the segment boundaries sample-accurate and resumes at the same point after pause.
          const gap = Math.round(this.ctx.sampleRate * 0.09);
          const length = parts.reduce((sum, part) => sum + part.length, gap * (parts.length - 1));
          clip.buffer = this.ctx.createBuffer(1, length, this.ctx.sampleRate);
          let offset = 0;
          for (const part of parts) {
            clip.buffer.copyToChannel(part, 0, offset);
            offset += part.length + gap;
          }
        } else this.current = null;
        this.play();
      });
      return;
    }
    const clip = this.current;
    if (clip.voice === BROWSER_VOICE) {
      this.playSpeech(clip);
      return;
    }
    if (!clip.buffer) return;
    const source = this.source = this.ctx.createBufferSource();
    source.buffer = clip.buffer;
    source.connect(this.output);
    clip.started = this.ctx.currentTime;
    source.onended = () => {
      if (this.source !== source) return;
      source.disconnect();
      this.source = null;
      this.current = null;
      this.play();
    };
    source.start(0, Math.min(clip.offset, clip.buffer.duration));
  }

  playSpeech(clip) {
    const voice = czechSpeechVoice();
    if (!voice || this.muted) {
      this.current = null;
      this.play();
      return;
    }
    const { pack } = this.run;
    const android = navigator.userAgentData?.platform === 'Android' || /\bAndroid\b/i.test(navigator.userAgent);
    const text = this.run.calls[clip.i].map(key => {
      const segment = pack.segments[key];
      if (android && segment.androidSpoken) return segment.androidSpoken;
      return segment.spoken ?? segment.text;
    }).join(' ');
    if (!text) {
      this.current = null;
      this.play();
      return;
    }
    const utterance = this.utterance = new SpeechSynthesisUtterance(text);
    utterance.voice = voice;
    utterance.lang = voice.lang;
    utterance.rate = pack.speakingRate;
    utterance.volume = options.volume / 100 * masterVolume / 100;
    utterance.onend = utterance.onerror = () => {
      if (this.utterance !== utterance) return;
      this.utterance = null;
      this.current = null;
      this.play();
    };
    globalThis.speechSynthesis.speak(utterance);
  }

  stopSpeech() {
    if (!this.utterance) return;
    // Mobile engines can end paused speech. Restart the current announcement when the shift resumes.
    this.utterance = null;
    globalThis.speechSynthesis.cancel();
  }

  stopSource() {
    if (!this.source) return;
    const source = this.source;
    this.source = null;
    source.stop();
    source.disconnect();
  }
}

export class TramAudio {
  constructor() {
    this.ctx = null;
    this.announcements = new StopAnnouncements();
    this.muted = false;
    this.active = false;
    this.finishing = false;
    this.epoch = 0;
    this.lastJoint = 0;
    this.late = null;      // a pack's recordings still on their way after SOUND_WAIT: { files, buffers, told } (usePack)
    this.pack = null;      // the sound pack in use: { events: Map(event -> [AudioBuffer]), loops: { name: {...} } }
    this.frogs = [];       // [{ s, e: 'points' | 'crossing' }] by s: the route's frogs (setTrack)
    this.params = {};
    this.trace = null;     // an array to log each event into ({ e, by, s, x }: a test's)
    this.contactorEvents = [];
  }

  start() {
    if (this.ctx) return;
    const ctx = (this.ctx = new (window.AudioContext || window.webkitAudioContext)());
    this.master = ctx.createGain();
    this.master.gain.value = this.active && !this.muted ? this.level() : 0;
    this.master.connect(ctx.destination);
    this.announcements.setAudio(ctx, this.active, this.finishing, this.muted);

    // noise buffer shared by several voices
    const len = ctx.sampleRate * 2;
    this.noise = ctx.createBuffer(1, len, ctx.sampleRate);
    const d = this.noise.getChannelData(0);
    for (let i = 0; i < len; i++) d[i] = Math.random() * 2 - 1;

    // The small spread of the mesh voices stands in for four wheelsets of slightly different wear.
    this.motorGain = ctx.createGain();
    this.motorGain.gain.value = 0;
    const lp = ctx.createBiquadFilter();
    lp.type = 'lowpass';
    lp.frequency.value = 1400;
    lp.Q.value = 0.7;
    this.motorFilter = lp;
    this.motorOsc = MOTOR_TONES.map(([, level]) => {
      const o = ctx.createOscillator();
      o.frequency.value = 0;
      const g = ctx.createGain();
      g.gain.value = level;
      o.connect(g).connect(lp);
      o.start();
      return o;
    });
    // (each loop's voices through an output a pack's recording mutes: _synth)
    [this.motorOut, this.rollOut, this.squealOut, this.mgOut] = [0, 1, 2, 3].map(() => { const g = ctx.createGain(); g.connect(this.master); return g; });
    lp.connect(this.motorGain).connect(this.motorOut);

    // rolling noise
    this.rollGain = ctx.createGain();
    this.rollGain.gain.value = 0;
    const src = ctx.createBufferSource();
    src.buffer = this.noise;
    src.loop = true;
    this.rollFilter = ctx.createBiquadFilter();
    this.rollFilter.type = 'bandpass';
    this.rollFilter.frequency.value = 300;
    this.rollFilter.Q.value = 0.7;
    src.connect(this.rollFilter).connect(this.rollGain).connect(this.rollOut);
    src.start();

    // the motor-generator and its two fans (src/electric.js): always running, its speed following the wire, so its
    // tone falls when the tram draws current. A hum at twice the shaft speed, the blades' tone, the air.
    this.mgGain = ctx.createGain();
    this.mgGain.gain.value = 0.05;
    this.mgGain.connect(this.mgOut);
    this.mgOsc = [['triangle', 0.5], ['sawtooth', 0.12]].map(([type, level]) => {
      const o = ctx.createOscillator(), g = ctx.createGain();
      o.type = type;
      o.frequency.value = 60;
      g.gain.value = level;
      o.connect(g).connect(this.mgGain);
      o.start();
      return o;
    });
    const air = ctx.createBufferSource();
    air.buffer = this.noise;
    air.loop = true;
    this.mgAir = ctx.createBiquadFilter();
    this.mgAir.type = 'bandpass';
    this.mgAir.frequency.value = 700;
    this.mgAir.Q.value = 1.2;
    const airGain = ctx.createGain();
    airGain.gain.value = 0.7;
    air.connect(this.mgAir).connect(airGain).connect(this.mgGain);
    air.start();
    // the accelerator's pilot motor and worm gear, whenever the cross turns
    this.pilotGain = ctx.createGain();
    this.pilotGain.gain.value = 0;
    this.pilotOsc = ctx.createOscillator();
    this.pilotOsc.type = 'sawtooth';
    this.pilotOsc.frequency.value = 300;
    const pilotLp = ctx.createBiquadFilter();
    pilotLp.type = 'lowpass';
    pilotLp.frequency.value = 1100;
    this.pilotOsc.connect(pilotLp).connect(this.pilotGain).connect(this.master);
    this.pilotOsc.start();

    // flange squeal in tight curves
    this.squealGain = ctx.createGain();
    this.squealGain.gain.value = 0;
    this.squeal = ctx.createOscillator();
    this.squeal.type = 'sine';
    this.squeal.frequency.value = 2900;
    const sq2 = ctx.createOscillator();
    sq2.frequency.value = 3170;
    const sqg = ctx.createGain();
    sqg.gain.value = 0.5;
    this.squeal.connect(this.squealGain);
    sq2.connect(sqg).connect(this.squealGain);
    this.squealGain.connect(this.squealOut);
    this.squeal.start();
    sq2.start();
  }

  setMuted(m) {
    if (this.muted === m) return;
    this.muted = m;
    this.announcements.setAudio(this.ctx, this.active, this.finishing, this.muted);
    this._fade(this.active && !m ? this.level() : 0, 0.05);
  }

  // the master's level at the menu's volume
  level() { return 0.6 * masterVolume / 100; }

  // the menu's master volume, 0..100 (stored; heard at once)
  setVolume(v) {
    masterVolume = Math.max(0, Math.min(100, +v || 0));
    try { localStorage.setItem('tram.volume', String(masterVolume)); } catch { /* storage unavailable */ }
    this.announcements.setAudio(this.ctx, this.active, this.finishing, this.muted);
    this._fade(this.active && !this.muted ? this.level() : 0, 0.05);
  }

  // On finish, let an already-started crash play as the shift fades out. A pause or menu
  // transition mutes promptly; the separate preference remains unchanged.
  setActive(on, finishing = false) {
    if (this.active === on && this.finishing === finishing) return;
    if (this.active && !on) this.epoch++;
    this.active = on;
    this.finishing = finishing;
    this.announcements.setAudio(this.ctx, on, finishing, this.muted);
    if (!on) this.contactorEvents.length = 0;
    this._fade(on && !this.muted ? this.level() : 0, finishing && !this.muted ? 1.3 : 0.05);
  }

  _fade(target, seconds) {
    if (!this.master) return;
    const g = this.master.gain, t = this.ctx.currentTime;
    if (g.cancelAndHoldAtTime) g.cancelAndHoldAtTime(t);
    else { const value = g.value; g.cancelScheduledValues(t); g.setValueAtTime(value, t); }
    g.linearRampToValueAtTime(target, t + seconds);
  }

  // `told`: its edges are handed over by contactor() (the city's, events of its step, src/cityStep.js), not called back
  watchEquipment(eq, told = false) {
    if (this.equipment === eq) return;
    if (this.equipment) this.equipment.onLineContactor = null;
    this.equipment = eq;
    this.contactorEvents.length = 0;
    // Observe every simulation substep, including a close and protection opening in the same step.
    if (!told) eq.onLineContactor = (edge) => this.contactor(edge);
    this.lastP = this.lastShoe = undefined;
  }
  contactor(edge) { if (this.active) this.contactorEvents.push(edge); }

  update(tram, curvatureLimit, dt) {
    this.watchEquipment(tram.eq);
    const edges = this.contactorEvents.splice(0);
    if (!this.ctx || !this.active) return;
    this.announcements.updateVoice();
    for (const edge of edges) this.emit(edge.closed ? 'lineContactor.close' : 'lineContactor.open', { current: edge.current });
    const t = this.ctx.currentTime;
    const v = Math.abs(tram.v);
    // The rotating parts follow the rim on slip or slide. The rolling bed follows travel.
    const rim = tram.slipping ? Math.abs(tram.vw) : v;
    const shaft = rim * SHAFT_HZ;
    for (let i = 0; i < MOTOR_TONES.length; i++) this.motorOsc[i].frequency.setTargetAtTime(shaft * MOTOR_TONES[i][0], t, 0.05);
    // Coasting still carries the preparation current. The electric brake sings more softly than drive
    // (maintainer, 2026-12-14). Keep a little mesh at speed even without current, none at standstill.
    const amps = tram.current < 0 ? Math.max(0, -tram.current - TR37_SPEC.prepCurrent) * 0.85 : tram.current;
    const load = Math.min(1, amps / 450);
    this.motorFilter.frequency.setTargetAtTime(380 + rim * 35 + load * 950, t, 0.1);
    const motor = Math.min(1, rim / 2) * (0.012 + load * 0.121 + Math.min(rim / 18, 1) * 0.012);
    this.motorGain.gain.setTargetAtTime(motor, t, 0.08);
    this.rollFilter.frequency.setTargetAtTime(180 + v * 28, t, 0.1);
    this.rollGain.gain.setTargetAtTime(Math.min(0.32, v * 0.022), t, 0.1);
    let squeal = curvatureLimit <= 20 && v > 2.5 ? Math.min(0.03, (v - 2.5) * 0.008) : 0;
    if (tram.slide) squeal = 0.07; // locked wheels grinding on the rail
    this.squealGain.gain.setTargetAtTime(squeal, t, tram.slide ? 0.03 : 0.2);
    this.squeal.frequency.setTargetAtTime(tram.slide ? 1900 : 2900, t, 0.05);
    if (tram.trackBrake) this.rollGain.gain.setTargetAtTime(0.4, t, 0.05);

    const eq = tram.eq;
    if (eq.mg) {
      const f0 = eq.mg.rpm / 60; // (≈30 Hz)
      this.mgOsc[0].frequency.setTargetAtTime(Math.max(1, f0 * 2), t, 0.05);
      this.mgOsc[1].frequency.setTargetAtTime(Math.max(1, f0 * 12), t, 0.05); // (the impellers' blades)
      this.mgAir.frequency.setTargetAtTime(Math.max(50, f0 * 24), t, 0.05);
      this.mgGain.gain.setTargetAtTime(0.05 * Math.min(1, f0 / 25), t, 0.2);
      // the contactors: the line contactor's clunk, M2 and the four field stages as the cross passes them
      const moved = eq.p - (this.lastP ?? eq.p);
      this.lastP = eq.p;
      const rate = dt > 0 ? Math.abs(moved) / dt : 0;
      this.pilotGain.gain.setTargetAtTime(Math.min(0.012, rate * 0.0007), t, 0.04);
      this.pilotOsc.frequency.setTargetAtTime(150 + rate * 12, t, 0.05);
      if (eq.ls) for (const q of [75, 80, 85, 90, 95]) if ((eq.p - q) * (eq.p - moved - q) < 0) this.emit('contactor');
      if (eq.shoe !== this.lastShoe) { if (this.lastShoe !== undefined) this.emit(eq.shoe ? 'trackBrake.on' : 'trackBrake.off'); this.lastShoe = eq.shoe; }
    }
    Object.assign(this.params, { speed: v, motorCurrent: Math.abs(tram.current), curveRadius: curvatureLimit, mgRpm: eq.mg?.rpm ?? 0,
      slide: tram.slide ? 1 : 0, trackBrake: tram.trackBrake ? 1 : 0 });
    this._loops(t, { motor, rolling: tram.trackBrake ? 0.4 : Math.min(0.32, v * 0.022), flange: squeal, mg: eq.mg ? 0.05 * Math.min(1, eq.mg.rpm / 60 / 25) : 0.05 }, rim);

    // rail joints every 18 m: a bogie "ta-dum"
    const joint = Math.floor(tram.s / 18);
    if (joint !== this.lastJoint && v > 1 && !tram.slide) {
      this.lastJoint = joint;
      const k = Math.min(v / 18, 1);
      this.emit('joint', { level: k, gain: 0.06 + k * 0.1, freq: 140 });
      const epoch = this.epoch;
      setTimeout(() => { if (epoch === this.epoch) this.emit('joint', { level: k, gain: 0.05 + k * 0.08, freq: 120 }); }, (2.0 / Math.max(v, 1)) * 1000);
    }
    // the frogs: each axle as it passes one, either way
    const last = this.lastS ?? tram.s;
    this.lastS = tram.s;
    if (tram.s !== last && v > 0.3 && this.frogs.length) {
      const lo = Math.min(last, tram.s), hi = Math.max(last, tram.s), k = Math.min(v / 12, 1);
      for (const a of axlesBehind(tram.cars || 1)) {
        for (const f of this.frogs) {
          const x = f.s + a;   // the front's s when this axle is on the frog
          if (x > lo && x <= hi) this.emit(f.e, { level: 0.4 + 0.6 * k, s: tram.s, x: f.s });
        }
      }
    }
  }

  // The route's frogs (src/game.js): a facing switch's `frog` m past its fork, a trailing one's before it, a diamond
  // crossing's two rails.
  setTrack({ switches = [], trailing = [], crossings = [] } = {}, frog = 11.5) {
    this.frogs = [...switches.map((w) => ({ s: w.s + (w.frog ?? frog), e: 'points' })),
      ...trailing.map((w) => ({ s: w.s - (w.frog ?? frog), e: 'points' })),
      ...crossings.flatMap((s) => RAILS.map((d) => ({ s: s + d, e: 'crossing' })))].sort((a, b) => a.s - b.s);
    this.lastS = undefined;
  }

  // An event: the pack's recording where it has one, else the built-in sound. o: { level 0..1 (sample or rail
  // impact loudness), current (contactor release), gain, freq (a click's), s, x (the trace's) }.
  emit(e, o = {}) {
    if (!this.ctx || !this.active) return;
    const directional = e === 'lineContactor.close' || e === 'lineContactor.open';
    const sampleEvent = directional && !this.pack?.events.get(e)?.length ? 'lineContactor' : e;
    const files = this.pack?.events.get(sampleEvent);
    const level = e === 'lineContactor.open' ? lineContactorReleaseLevel(o.current, this.pack?.lineContactorRelease) : o.level ?? 1;
    if (files?.length) this._play(files[Math.floor(Math.random() * files.length)], level * (this.pack.gain ?? 1));
    else BUILT_IN[e]?.(this, { ...o, level });
    this.trace?.push({ e, by: files?.length ? 'pack' : 'built-in', sampleEvent: files?.length ? sampleEvent : null,
      current: o.current, level, s: o.s, x: o.x, t: this.ctx.currentTime });
  }

  _play(buffer, level) {
    const ctx = this.ctx, src = ctx.createBufferSource(), g = ctx.createGain();
    src.buffer = buffer;
    g.gain.value = level;
    src.connect(g).connect(this.master);
    src.start();
  }

  // A sound pack (src/vehicles.js soundsFor): its recordings fetched and decoded (url(path) their address, clip(path) their
  // place in a file of several); null, the
  // built-in sounds. Resolves when the pack plays. A file the browser cannot decode (Ogg Opus before Safari 18.4,
  // #636) plays as its fallback, the pack's MP3 of it (fallback(path)); this.fellBack lists those.
  // A ride's start waits for this, and a browser may leave a decode, or the host a file, without any answer (#1605): so
  // after SOUND_WAIT ms it resolves with the recordings there are. The built-in sounds play for the others, and each
  // recording takes its sound over as it comes (`tellLate`: the ride says so once).
  async usePack(pack, url = pack?.url ?? ((p) => p)) {
    if (!this.ctx) this.start();
    // Installing an update replaces the manifest under the same id, even between rides on one page.
    // (one of whose late recordings failed is asked for again)
    if (pack && this.pack?.id === pack.id && this.pack?.version === pack.version && !this.pack.short) return;
    // A later selection (including Built-in) supersedes a pending download.
    const request = this.packRequest = {};
    for (const l of Object.values(this.pack?.loops || {})) { l.src.stop(); l.out.disconnect(); }
    this.pack = null;
    this.fellBack = [];
    this.late = null;
    for (const name of Object.keys(LOOPS)) this._synth(name, true);
    if (!pack) return;
    // Bound the number of simultaneous downloads and decodes on a cold start. Decode each
    // file once, including shared variants. Keep all synth voices live until the pack is ready.
    const ctx = this.ctx, buffers = new Map();
    const shots = Object.entries(pack.events || {}), beds = Object.entries(pack.loops || {});
    const files = new Set([...shots.flatMap(([, f]) => f), ...beds.map(([, l]) => l.file)]);
    const paths = files.values();
    // (recordings in one file, pack.clip: it is asked for once and each is cut out of it, #1682. A file of another
    // length is another version's: its places would play anything)
    const whole = new Map(), file = async (u) => { const r = await patient(u); if (!r.ok) throw new Error(`${u}: HTTP ${r.status}`); return r.bytes; };
    const get = async (p) => {
      const u = url(p), c = pack.clip?.(p);
      if (!c) return ctx.decodeAudioData((await file(u)).buffer);
      if (!whole.has(u)) whole.set(u, file(u));
      const b = await whole.get(u);
      if (b.length !== c.of) throw new Error(`${u}: ${b.length} bytes, its manifest says ${c.of}`);
      return ctx.decodeAudioData(b.slice(c.at, c.at + c.bytes).buffer);
    };
    const load = async () => {
      for (const p of paths) {
        if (request !== this.packRequest) return;
        try { buffers.set(p, await get(p)); }
        catch (e) {
          if (request !== this.packRequest) return;
          const fb = pack.fallback?.(p);
          if (!fb) throw e;
          this.fellBack.push(p);
          buffers.set(p, await get(fb));
        }
        if (this.late && request === this.packRequest) this._install(pack, shots, beds, buffers);
      }
    };
    const loads = () => Promise.all(Array.from({ length: Math.min(6, files.size) }, load));
    const all = loads();
    let timer;
    const limit = new Promise((r) => { timer = setTimeout(r, SOUND_WAIT, 'late'); });
    let how;
    try { how = await Promise.race([all, limit]); }
    catch (e) {
      if (request !== this.packRequest) return;
      this.packRequest = null;
      throw e;
    } finally { clearTimeout(timer); }
    if (request !== this.packRequest) return;
    if (how === 'late') {
      this.late = { files, buffers, told: false };
      console.warn(`sounds: ${files.size - buffers.size} of ${files.size} not there after ${SOUND_WAIT / 1000} s, the built-in ones play for them`);
      // (the files after the unanswered ones are still to be asked for: by as many again)
      Promise.all([all, loads()]).then(() => { if (request === this.packRequest) came(`sounds:${pack.id}`); }, (e) => {
        if (request !== this.packRequest) return;
        console.warn('sounds: a late one failed, its built-in one stays', e);
        this.pack.short = true;
        missing(`sounds:${pack.id}`);
      });
    }
    this._install(pack, shots, beds, buffers);
  }

  // the pack's recordings that are there put to use: all of them, or of a late pack those so far
  _install(pack, shots, beds, buffers) {
    const ctx = this.ctx, loops = this.pack?.loops ?? {};
    const events = new Map(shots.map(([e, f]) => [e, [f].flat().map((p) => buffers.get(p)).filter(Boolean)]));
    for (const [name, l] of beds) {
      if (loops[name] || !buffers.has(l.file)) continue;
      const src = ctx.createBufferSource(), out = ctx.createGain();
      src.buffer = buffers.get(l.file);
      src.loop = true;
      out.gain.value = 0;
      src.connect(out).connect(this.master);
      src.start();
      loops[name] = { ...l, gain: packGain(l.gain), src, out };
      this._synth(name, false);
    }
    this.pack = { id: pack.id, version: pack.version, gain: packGain(pack.gain), lineContactorRelease: pack.lineContactorRelease, events, loops,
      ...(this.pack?.short ? { short: true } : {}) };
  }

  // some recordings of the pack are still on their way, or were lost there
  get waiting() { return !!this.late && this.late.buffers.size < this.late.files.size; }

  // whether a ride beginning now is to say that some sounds are still on their way: once for a late pack
  tellLate() {
    if (!this.waiting || this.late.told) return false;
    return (this.late.told = true);
  }

  // a built-in loop's voices on or off (a pack's recording plays in its place)
  _synth(name, on) {
    const node = { motor: this.motorOut, rolling: this.rollOut, flange: this.squealOut, mg: this.mgOut }[name];
    if (node) node.gain.value = on ? 1 : 0;
  }

  // the pack's loops: their loudness the built-in one's share of its loudest, their pitch their parameter over its
  // reference
  _loops(t, level, rim) {
    const P = this.params;
    for (const [name, l] of Object.entries(this.pack?.loops || {})) {
      const rate = name === 'mg' ? P.mgRpm / (l.refRpm || 1800) : name === 'flange' ? 1 : (name === 'motor' ? rim : P.speed) / (l.refSpeed || 10);
      l.src.playbackRate.setTargetAtTime(Math.max(0.05, rate), t, 0.05);
      l.level = (level[name] / LOOP_MAX[name]) * (l.gain ?? 1);
      l.out.gain.setTargetAtTime(l.level, t, 0.08);
    }
  }

  click(gain = 0.1, freq = 900) {
    if (!this.ctx || !this.active) return;
    const ctx = this.ctx, t = ctx.currentTime;
    const src = ctx.createBufferSource();
    src.buffer = this.noise;
    const f = ctx.createBiquadFilter();
    f.type = 'bandpass';
    f.frequency.value = freq;
    const g = ctx.createGain();
    g.gain.setValueAtTime(gain, t);
    g.gain.exponentialRampToValueAtTime(0.0001, t + 0.08);
    src.connect(f).connect(g).connect(this.master);
    src.start(t, Math.random());
    src.stop(t + 0.1);
  }

  railImpact(event, level) {
    this.railImpacts ??= {};
    const variants = this.railImpacts[event] ??= [0, 0.5, 1].map(s => railImpactBuffer(
      this.ctx, this.noise.getChannelData(0), RAIL_IMPACTS[event], Math.floor(s * this.ctx.sampleRate)));
    this._play(variants[Math.floor(Math.random() * variants.length)], level);
  }

  // T3 mechanical bell: two quick metallic strikes
  bell() {
    if (!this.ctx || !this.active) return;
    const ctx = this.ctx;
    for (const delay of [0, 0.16]) {
      const t = ctx.currentTime + delay;
      for (const [f, a] of [[1180, 0.25], [2650, 0.14], [4120, 0.08], [5400, 0.04]]) {
        const o = ctx.createOscillator();
        o.frequency.value = f;
        const g = ctx.createGain();
        g.gain.setValueAtTime(a, t);
        g.gain.exponentialRampToValueAtTime(0.0001, t + 0.9);
        o.connect(g).connect(this.master);
        o.start(t);
        o.stop(t + 1);
      }
    }
  }

  // door closing buzzer + pneumatic hiss
  doors(closing) {
    if (closing) this.buzzer();
    this.doorHiss(closing ? 1.3 : 0);
  }
  buzzer() {
    if (!this.ctx || !this.active) return;
    const ctx = this.ctx, t = ctx.currentTime;
    const o = ctx.createOscillator();
    o.type = 'square';
    o.frequency.value = 620;
    const g = ctx.createGain();
    g.gain.value = 0;
    for (let i = 0; i < 6; i++) {
      g.gain.setValueAtTime(0.05, t + i * 0.25);
      g.gain.setValueAtTime(0, t + i * 0.25 + 0.15);
    }
    o.connect(g).connect(this.master);
    o.start(t);
    o.stop(t + 1.6);
  }
  // the doors' pneumatic hiss, `after` s from now
  doorHiss(after = 0) {
    if (!this.ctx || !this.active) return;
    const ctx = this.ctx, t = ctx.currentTime;
    const src = ctx.createBufferSource();
    src.buffer = this.noise;
    const f = ctx.createBiquadFilter();
    f.type = 'highpass';
    f.frequency.value = 2500;
    const g = ctx.createGain();
    const start = t + after;
    g.gain.setValueAtTime(0, t);
    g.gain.setValueAtTime(0.12, start);
    g.gain.exponentialRampToValueAtTime(0.0001, start + 0.7);
    src.connect(f).connect(g).connect(this.master);
    src.start(t);
    src.stop(start + 0.8);
  }

  warning() {
    if (!this.ctx || !this.active) return;
    const ctx = this.ctx, t = ctx.currentTime;
    const o = ctx.createOscillator();
    o.type = 'square';
    o.frequency.value = 880;
    const g = ctx.createGain();
    g.gain.setValueAtTime(0.06, t);
    g.gain.setValueAtTime(0, t + 0.12);
    o.connect(g).connect(this.master);
    o.start(t);
    o.stop(t + 0.15);
  }

  crash() {
    if (!this.ctx || !this.active) return;
    const ctx = this.ctx, t = ctx.currentTime;
    const src = ctx.createBufferSource();
    src.buffer = this.noise;
    const f = ctx.createBiquadFilter();
    f.type = 'lowpass';
    f.frequency.value = 900;
    const g = ctx.createGain();
    g.gain.setValueAtTime(0.7, t);
    g.gain.exponentialRampToValueAtTime(0.0001, t + 1.2);
    src.connect(f).connect(g).connect(this.master);
    src.start(t);
    src.stop(t + 1.3);
  }
}

// The built-in sounds by event (each as the game sounded before #528).
const click = (gain, freq) => (a, o) => a.click(o.gain ?? gain, o.freq ?? freq);
const BUILT_IN = {
  'door.open': (a) => a.doors(false),
  'door.close': (a) => a.doorHiss(1.3),      // (the hiss as the buzzer ends)
  'door.buzzer': (a) => a.buzzer(),
  'bell': (a) => a.bell(),
  'joint': click(0.1, 140),
  'points': (a, o) => a.railImpact('points', o.level ?? 1),
  'crossing': (a, o) => a.railImpact('crossing', o.level ?? 1),
  'notch.up': click(0.12, 1600),
  'notch.down': click(0.12, 1600),
  'lineContactor': click(0.12, 420),
  'lineContactor.close': click(0.12, 420),
  'lineContactor.open': (a, o) => a.click(0.12 * o.level, 420),
  'contactor': click(0.05, 650),
  'trackBrake.on': click(0.1, 260),
  'trackBrake.off': click(0.1, 260),
  'indicator.tick': click(0.05, 1250),
  'indicator.tock': click(0.05, 950),
  'switch.radio': click(0.2, 2600),
  'switch.contact': click(0.25, 2000),
  'switch.iron': click(0.3, 400),
  'heating': click(0.15, 900),
  'warning': (a) => a.warning(),
  'crash': (a) => a.crash(),
};

// the tram's sounds as the player has them: `pack` (null: the built-in ones). Where it does not load the built-in sounds
// play and the player is told (src/missing.js, #1590); that is taken back once every recording is in, a late one too
export async function takeSounds(audio, pack) {
  try { await audio.usePack(pack); if (pack && !audio.waiting) came(`sounds:${pack.id}`); }
  catch (e) { console.warn('sound pack not loaded: the built-in sounds play', e); await audio.usePack(null); missing(`sounds:${pack?.id}`); }
}
