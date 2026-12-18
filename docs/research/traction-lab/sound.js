// SPDX-License-Identifier: AGPL-3.0-or-later
// Adapted from Prague Transport Sim src/audio.js (a7a107e), shared T3 comparison bed.
const motorTones = [[2, .32], [7, .48], [7.03, .14], [14, .10], [29, .095]];
// src/random.js, kept inline for file:// playback
function rng(seed) {
  let t = seed | 0;
  return () => {
    t = (t + 0x6d2b79f5) | 0;
    let r = Math.imul(t ^ (t >>> 15), 1 | t);
    r ^= r + Math.imul(r ^ (r >>> 7), 61 | r);
    return ((r ^ (r >>> 14)) >>> 0) / 4294967296;
  };
}

class Sound {
  constructor() {
    const ctx = this.ctx = new AudioContext();
    const master = this.master = ctx.createGain();
    master.gain.value = 0;
    master.connect(ctx.destination);
    this.chip = ctx.createGain();
    this.chip.connect(master);
    this.mech = ctx.createGain();
    this.mech.connect(master);
    this.motor = ctx.createGain();
    this.motor.gain.value = 0;
    this.lp = ctx.createBiquadFilter();
    this.lp.Q.value = .7;
    this.lp.connect(this.motor).connect(this.mech);
    this.voices = motorTones.map(([, amp]) => {
      const o = ctx.createOscillator(), g = ctx.createGain();
      o.frequency.value = 0;
      g.gain.value = amp;
      o.connect(g).connect(this.lp);
      o.start();
      return o;
    });
    this.roll = ctx.createGain();
    this.roll.gain.value = 0;
    this.bp = ctx.createBiquadFilter();
    this.bp.type = 'bandpass';
    this.bp.Q.value = .7;
    const noise = ctx.createBufferSource();
    noise.buffer = ctx.createBuffer(1, ctx.sampleRate*3, ctx.sampleRate);
    const rand = rng(8088), samples = noise.buffer.getChannelData(0);
    for (let j = 0; j < samples.length; j++) samples[j] = 2*rand() - 1;
    noise.loop = true;
    noise.connect(this.bp).connect(this.roll).connect(this.mech);
    noise.start();
    this.ready = this.install();
  }
  async install() {
    const ctx = this.ctx;
    if (ctx.audioWorklet) {
      const source = [triangle.toString(), Choppers.toString(), `
        class Processor extends AudioWorkletProcessor {
          constructor() {
            super();
            this.synth = new Choppers(sampleRate);
            this.port.onmessage = e => this.synth.set(e.data);
          }
          process(inputs, outputs) { this.synth.fill(outputs[0][0]); return true; }
        }
        registerProcessor('traction', Processor);`].join('\n');
      const url = location.protocol === "file:" ? "data:text/javascript;charset=utf-8," + encodeURIComponent(source) : URL.createObjectURL(new Blob([source], {type:'text/javascript'}));
      try {
        await ctx.audioWorklet.addModule(url);
        this.node = new AudioWorkletNode(ctx, 'traction', {numberOfInputs:0, outputChannelCount:[1]});
        this.node.connect(this.chip);
        return;
      } catch (e) {
        console.warn('Using main-thread audio fallback', e);
      } finally { if (url.startsWith("blob:")) URL.revokeObjectURL(url); }
    }
    this.synth = new Choppers(ctx.sampleRate);
    const proc = this.proc = ctx.createScriptProcessor(1024, 0, 1);
    proc.onaudioprocess = e => this.synth.fill(e.outputBuffer.getChannelData(0));
    proc.connect(this.chip);
  }
  update(m, mix) {
    const t = this.ctx.currentTime;
    const smooth = (p, value, dt = .025) => p.setTargetAtTime(value, t, dt);
    smooth(this.master.gain, mix.on ? .82 : 0);
    smooth(this.mech.gain, mix.mechanical);
    smooth(this.chip.gain, mix.chopper);
    const load = Math.min(1, 2 * m.meanCurrent * (m.brake ? .85 : 1) / 450);
    const speed = m.v, shaft = speed * gears / (2*Math.PI);
    // Estimated 18/34 spur, 10/39 bevel. Keep the same gain envelope for comparison.
    const kmh = speed * 3.6;
    const kt = [2 * speed * 7.36 / (.35 * 2*Math.PI), 16.7*kmh, 16.77*kmh, 4.93*kmh, 9.86*kmh];
    this.voices.forEach((o,j) => smooth(o.frequency, mix.ktBox ? kt[j] : shaft*motorTones[j][0], .05));
    smooth(this.lp.frequency, 380 + speed*35 + load*950, .1);
    smooth(this.motor.gain, Math.min(1,speed/2) * (.012 + load*.121 + Math.min(speed/18,1)*.012), .08);
    smooth(this.bp.frequency, 180 + speed*28, .1);
    smooth(this.roll.gain, Math.min(.32, speed*.022), .1);
    const {tv3, hz, duty, i, groups, traction} = m;
    if (this.node) this.node.port.postMessage({tv3, hz, duty, i, groups, traction});
    else this.synth?.set(m);
  }
}
