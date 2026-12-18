// SPDX-License-Identifier: AGPL-3.0-or-later
// See ../tv1-tv3.md for the source and uncertainty of each parameter.
// A flat track, SI units, independent TV3 traction groups. Commands are -1..1.
const limit = (x, hi = 1) => Math.min(hi, Math.max(0, x));
// Tanygin pp. 14, 25, 56 and ČKD UB26P pp. 7, 21–24, 182, 377.
// Mass includes illustrative passengers. The UB26P ripple is an approximate common band.
const cars = {
  t3m: {name:'T3M', motor:'TE 022', equipment:'TV1', mass:20100, groups:2, gear:7.43},
  t6b5: {
    name:'T6B5', motor:'TE 023', equipment:'UB26P', mass:21900, groups:2, gear:7.36,
    steps:[0,65,100,135,170,205,240,275], start:40, brakeStart:40, driveBand:48, brakeBand:48,
    brakeLimit:235, spread:[1.01,.99], width:[1.01,.99], maxSpeed:65,
    driveAngles:[0,3,8,12.5,16,20,25,29], brakeAngles:[0,3,6,9,12,15.5,18.5,21.5],
  },
  kt8d5: {
    name:'KT8D5', motor:'TE 023', equipment:'UA22P', mass:43000, groups:4, gear:7.36,
    steps:[0,60,105,150,195,240,285,330], start:60, brakeStart:0, driveBand:40, brakeBand:54,
    brakeLimit:225, spread:[1.005,.985,1.015,.995], width:[1.003,.99,1.01,.997],
  },
};
// Nominal shaft speed and estimated mesh tones for 700 mm wheels.
// The 18/34 and 10/39 tooth counts are proxies from the two-stage T3SU.
function gearTones(speed, ratio) {
  const wheel = speed / (Math.PI * .7);
  const shaft = wheel * ratio;
  return {shaft, mesh:ratio === 7.43 ? [shaft * 7] : [shaft * 18, wheel * 39]};
}
const gears = 7.43 / 0.35; // T3 shaft radians per metre
const motors = [
  // TE 022 full-field chart, src/tr37.js
  [60, 80, 100, 125, 150, 175, 200, 250, 300, 350],
  [3280, 2610, 2170, 1945, 1775, 1670, 1570, 1430, 1320, 1235],
];
function flux(i, tv3) {
  // TV1 and braking. Keep the TE 023 nameplate approximation for braking only.
  const [amps, rpm] = motors;
  let j = 1;
  while (j < amps.length - 1 && i > amps[j]) j++;
  const n = rpm[j-1] + (rpm[j] - rpm[j-1]) * limit((i-amps[j-1]) / (amps[j]-amps[j-1]));
  return (600 - (tv3 ? .225 : .22) * i) * (tv3 ? 7.36 / .35 : gears) * 30 / (Math.PI * n)
    * limit(i / 60) * (tv3 ? 1670/1720 : 1);
}

// KT8D5 ch. 03, drawing 1-40-500280. Approximate 300 V rpm at 100 A
// and every 25 A thereafter. 55% refers to field current, not magnetic flux.
const te023 = [
  [2340, 2040, 1880, 1720, 1610, 1530, 1460, 1400, 1340],
  [3910, 3200, 2770, 2510, 2310, 2160, 2040, 1940, 1840],
];
function motorPair(i, weak, factor) {
  // Assume J2 ultimately diverts ~45% of current around both 0.0285 Ω fields.
  const resistance = .225 - weak * .45 * 2 * .0285;
  const x = limit((i - 100) / 25, 8);
  const j = Math.min(7, Math.floor(x));
  const rpm = curve => curve[j] + (x-j) * (curve[j+1] - curve[j]);
  const full = (600 - .225 * i) / rpm(te023[0]);
  const reduced = (600 - (.225 - .45 * .057) * i) / rpm(te023[1]);
  // Below the chart use a linear low-current flux approximation.
  const emf = (full + weak * (reduced-full)) * limit(i / 100) * factor
    * (7.36 / .35) * 30 / Math.PI;
  return {emf, resistance};
}

function rateTV3(duty, i, volts, band) {
  if (i <= 5) return 0;
  return Math.min(400, (1-duty)/.00033, volts*duty*(1-duty)/(.0106*band));
}

// With the switch continuously on, solve for current at the available line voltage.
function lineCurrent(target, voltage) {
  let lo = 0, hi = target;
  for (let k = 0; k < 14; k++) {
    const mid = (lo + hi) / 2;
    if (voltage(mid) > 600) hi = mid;
    else lo = mid;
  }
  return lo;
}

class Bogie {
  constructor() {
    this.reset();
  }
  reset() {
    this.shunt = false;
    this.delay = this.weak = 0;
  }
  drive(dt, v, target, step, band) {
    // ZLOS-1 watches its own RIA or RIB signal. Close only near full
    // conduction, latch until drive releases. The net response time is estimated.
    const voltage = a => {
      const pair = motorPair(a, this.weak, this.factor);
      return pair.emf * v + pair.resistance * a;
    };
    if (!this.shunt) {
      const d = limit(voltage(target) / 600);
      const nearOn = d > .95 && rateTV3(d, target, 600, band) < 8;
      this.delay = step >= 3 && nearOn ? this.delay + dt : 0;
      this.shunt = this.delay >= .100;
    }
    // Field and inductive shunt currents redistribute over time after J2 closes.
    if (this.shunt) this.weak += (1 - this.weak) * -Math.expm1(-dt / .060);
    this.duty = limit(voltage(target) / 600);
    this.i = this.duty === 1 ? lineCurrent(target, voltage) : target;
    this.hz = rateTV3(this.duty, this.i, 600, band);
    return .94 * this.i * motorPair(this.i, this.weak, this.factor).emf;
  }
}

class Drive {
  constructor(type = 't3m', v = 0, blend = 0) {
    this.type = type;
    this.loopMH = 9; // Experimental TV1 motor-loop inductance, not the turn-off choke.
    this.spec = cars[type];
    this.tv3 = !!this.spec.steps;
    this.bogies = (this.spec.spread ?? []).map(() => new Bogie());
    this.setBlend(blend);
    Object.assign(this, {v, s: 0, ramp: 0, sign: 0});
    this.update(0, 0);
  }
  // Sample 2 varies EMF and playback pitch. Sample 3 varies the physical
  // current comparator band instead. Keep controller state when moving the slider.
  setBlend(value) {
    this.blend = this.tv3 ? limit(value) : 0;
    this.detune = [1,.993,1.004,1.011].map(x => x + this.blend*(1-x));
    this.bogies.forEach((b,j) => {
      const {spread,width} = this.spec;
      b.factor = spread[j] + this.blend*(1-spread[j]);
      b.width = 1 + this.blend*(width[j]-1);
    });
  }
  update(dt, demand, fixedSpeed = null) {
    if (fixedSpeed !== null) this.v = fixedSpeed;
    const {tv3, v, spec} = this;
    const pedal = Math.abs(demand);
    const step = pedal ? Math.max(1, Math.round(pedal * 7)) : 0;
    const sign = Math.sign(demand);
    const brake = sign < 0;
    const {groups, steps} = spec;
    const band = tv3 ? (brake ? spec.brakeBand : spec.driveBand) : (brake ? 46 : 36);
    const resistance = tv3 ? .225 : .22;
    const resistor = tv3 ? 4.5 : 4.25;
    const request = tv3 ? steps[step] * (brake ? .855 : 1)
      : !sign ? 0 : brake ? 40 + pedal * 140 : 50 + pedal * 210;
    if (this.sign !== sign) {
      this.ramp = tv3 && sign ? (brake ? spec.brakeStart : spec.start) : 0;
      this.sign = sign;
    }
    const target = Math.min(request, tv3 ? (brake ? spec.brakeLimit : 300) : 260);
    this.ramp = Math.min(target, this.ramp + dt * (tv3 ? 250 : 310));
    this.traction = tv3 && sign === 1 ? this.bogies : null;
    if (sign !== 1) for (const bogie of this.bogies) bogie.reset();

    let i = this.ramp, duty = 0, force = 0, volts = 0;
    if (this.traction) {
      for (const bogie of this.traction) force += bogie.drive(dt, v, i, step, band * bogie.width);
      // The scope and numeric meters describe the first bogie throughout.
      ({ i, duty } = this.traction[0]);
    } else if (sign === 1) {
      const field = .85;
      const need = a => flux(a, false) * field * v + resistance * a;
      duty = limit(need(i) / 600);
      if (duty === 1) i = lineCurrent(i, need);
      volts = 600;
      force = .94 * groups * i * flux(i, tv3) * field;
    } else if (brake) {
      // T6B5 has about 4 km/h electric-to-disc handover. Blend around it.
      const ub = this.type === 't6b5';
      const fade = ub ? limit((v * 3.6 - 3) / 2) : limit((v - .7) / 1.65);
      i *= fade;
      volts = i * resistor;
      const emf = Math.min(flux(i, tv3) * v, volts * .98 + resistance * i);
      duty = i ? limit(1 - (emf - resistance * i) / volts) : 0;
      const shoes = (1 - fade) * (ub ? (step < 3 ? 0 : step < 6 ? .55 : 1.34) : .22 + pedal * 1.12);
      force = -groups * i * emf / Math.max(.1, v) - this.mass * shoes;
    }
    let hz;
    if (this.traction) hz = this.traction[0].hz;
    else if (tv3) {
      // Common brake request, independent instantaneous current comparators.
      for (const b of this.bogies) {
        b.duty = duty;
        b.i = i;
        b.hz = rateTV3(duty, i, volts, band * b.width);
      }
      hz = this.bogies[0].hz;
    }
    else {
      const ideal = volts * duty * (1 - duty) / (this.loopMH / 1000 * band);
      hz = ideal && i > 5 ? Math.min(400, Math.max(25, ideal)) : 0;
    }
    this.shunts = this.bogies.filter(b => b.shunt).length;
    this.meanCurrent = this.traction ? this.traction.reduce((sum,b) => sum + b.i, 0) / groups : i;
    const acceleration = force / this.mass - .035 - .0009 * v * v;
    this.v = fixedSpeed ?? limit(v + dt * acceleration, (spec.maxSpeed ?? 70) / 3.6);
    this.s += (v + this.v) / 2 * dt;
    this.band = band * (this.bogies[0]?.width ?? 1);
    Object.assign(this, {duty, hz, i, step, groups, request, brake});
  }
  get mass() { return this.spec.mass; }
}

// Unit ripple for a linear inductor current, from lower threshold to upper and back.
function triangle(p, d) {
  if (d <= 0 || d >= 1) return 0;
  return 2 * (p < d ? p/d : (1-p)/(1-d)) - 1;
}

// Same sample kernel in AudioWorklet, legacy fallback and offline tests.
class Choppers {
  constructor(rate) {
    this.rate = rate;
    this.p = [0, .29, .57, .81];
    this.spread = [1, .993, 1.004, 1.011];
    this.ring = [0, 0, 0, 0];
    this.quad = [0, 0, 0, 0];
    this.gains = [0, 0, 0, 0];
    this.duty = [0, 0, 0, 0];
    this.hz = [0, 0, 0, 0];
    this.level = [0, 0, 0, 0];
    this.set({tv3:false, duty:0, hz:0, i:0});
  }
  set(m) {
    if (m.detune) this.spread = m.detune;
    const c = m.tv3 ? 60e-6 : 90e-6;
    const angle = 1 / (this.rate * Math.sqrt(60e-6 * c));
    const decay = Math.exp(-1 / (this.rate * .00058));
    this.cos = decay * Math.cos(angle);
    this.sin = decay * Math.sin(angle);
    // Copy inputs so the fallback and worklet observe the same snapshots.
    this.goal = Array.from({length:4}, (_,b) => {
      const {hz, duty, i} = m.bogies?.[b] ?? m;
      this.level[b] = b < m.groups && hz ? Math.min(1, i/120) * Math.min(1, hz/55)
        * Math.sqrt(4*duty*(1-duty)) * .21 / Math.sqrt(m.groups) : 0;
      return {hz, duty};
    });
  }
  fill(out) {
    const glide = 1 / (.009 * this.rate);
    for (let n = 0; n < out.length; n++) {
      let y = 0;
      for (let b = 0; b < 4; b++) {
        const target = this.goal[b];
        const hz = this.hz[b] += (target.hz - this.hz[b]) * glide;
        const d = this.duty[b] += (target.duty - this.duty[b]) * glide;
        const g = this.gains[b] += (this.level[b] - this.gains[b]) * glide;
        if (g < .000001) continue;
        const p = this.p[b];
        const next = p + Math.min(400, hz * this.spread[b]) / this.rate;
        this.p[b] = next % 1;
        // A damped commutation transient at turn-off, plus a weaker opposite edge.
        const impulse = p < d && next >= d ? 1 : next >= 1 ? -.22 : 0;
        const a = this.ring[b] + impulse, q = this.quad[b];
        this.ring[b] = a * this.cos - q * this.sin;
        this.quad[b] = q * this.cos + a * this.sin;
        const ripple = triangle(p, d);
        y += g * (.74*ripple + .24*(ripple*ripple - 1/3) + .62*q);
      }
      out[n] = y;
    }
  }
}
