// SPDX-License-Identifier: AGPL-3.0-or-later
// See ../tv1-tv3.md for the source and uncertainty of each parameter.
// A flat track, SI units, equal mean currents in all bogies. Commands are -1..1.
const limit = (x, hi = 1) => Math.min(hi, Math.max(0, x));
const steps = [0, 60, 105, 150, 195, 240, 285, 330];
const gears = 7.43 / 0.35; // T3 shaft radians per metre
const motors = [
  // TE 022 full-field chart, src/tr37.js
  [60, 80, 100, 125, 150, 175, 200, 250, 300, 350],
  [3280, 2610, 2170, 1945, 1775, 1670, 1570, 1430, 1320, 1235],
];
function flux(i, tv3) {
  // Motor pair back EMF per m/s. Scale the TE 022 curve to TE 023's 175 A nameplate.
  const [amps, rpm] = motors;
  let j = 1;
  while (j < amps.length - 1 && i > amps[j]) j++;
  const n = rpm[j-1] + (rpm[j] - rpm[j-1]) * limit((i-amps[j-1]) / (amps[j]-amps[j-1]));
  return (600 - (tv3 ? .225 : .22) * i) * (tv3 ? 7.36 / .35 : gears) * 30 / (Math.PI * n)
    * limit(i / 60) * (tv3 ? 1670/1720 : 1);
}

class Drive {
  constructor(tv3 = false, v = 0) {
    Object.assign(this, {tv3, v, s: 0, ramp: 0, sign: 0, shunt: false, delay: 0});
    this.update(0, 0);
  }
  update(dt, demand) {
    const {tv3, v} = this;
    const pedal = Math.abs(demand);
    const step = pedal ? Math.max(1, Math.round(pedal * 7)) : 0;
    const sign = Math.sign(demand);
    const brake = sign < 0;
    const groups = tv3 ? 4 : 2;
    const resistance = tv3 ? .225 : .22;
    const resistor = tv3 ? 4.5 : 4.25;
    const request = tv3 ? steps[step] * (brake ? .855 : 1)
      : !sign ? 0 : brake ? 40 + pedal * 140 : 50 + pedal * 210;
    if (this.sign !== sign) {
      this.ramp = tv3 && !brake && sign ? 60 : 0;
      this.sign = sign;
    }
    const target = Math.min(request, tv3 ? (brake ? 225 : 300) : 260);
    this.ramp = Math.min(target, this.ramp + dt * (tv3 ? 250 : 310));
    if (!tv3 || sign !== 1) {
      this.shunt = false;
      this.delay = 0;
    }

    // One armature loop. In traction the switch inserts the line, in braking it bypasses R.
    let i = this.ramp, duty = 0, force = 0, volts = 0;
    if (sign === 1) {
      const field = tv3 ? (this.shunt ? .68 : 1) : .85;
      const need = a => flux(a, tv3) * field * v + resistance * a;
      duty = limit(need(i) / 600);
      if (step < 3) this.delay = 0;
      if (tv3 && step >= 3 && !this.shunt) {
        this.delay = duty > .998 ? this.delay + dt : 0;
        if (this.delay > .12) this.shunt = true;
      }
      if (duty === 1) {
        let lo = 0, hi = i;
        for (let k = 0; k < 14; k++) {
          const mid = (lo + hi) / 2;
          if (need(mid) > 600) hi = mid;
          else lo = mid;
        }
        i = lo;
      }
      volts = 600;
      force = .94 * groups * i * flux(i, tv3) * field;
    } else if (brake) {
      const fade = limit((v - .7) / 1.65);
      i *= fade;
      volts = i * resistor;
      const emf = Math.min(flux(i, tv3) * v, volts * .98 + resistance * i);
      duty = i ? limit(1 - (emf - resistance * i) / volts) : 0;
      const shoes = (1 - fade) * (.22 + pedal * 1.12);
      force = -groups * i * emf / Math.max(.1, v) - this.mass * shoes;
    }
    const band = tv3 ? (brake ? 54 : 40) : (brake ? 46 : 36);
    const inductance = tv3 ? .0106 : .009;
    const ideal = volts * duty * (1 - duty) / (inductance * band);
    // PE15 restart inhibit. A minimum off interval bounds the cycle rate near full duty.
    const maxRate = tv3 ? Math.min(400, (1 - duty) / .00033) : 400;
    const hz = ideal && i > 5 ? Math.min(maxRate, Math.max(tv3 ? 0 : 25, ideal)) : 0;
    const acceleration = force / this.mass - .035 - .0009 * v * v;
    this.v = limit(v + dt * acceleration, 70 / 3.6);
    this.s += (v + this.v) / 2 * dt;
    Object.assign(this, {duty, hz, i, step, band, groups, request, brake});
  }
  get mass() { return this.tv3 ? 43000 : 20100; }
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
    this.duty = this.hz = 0;
    this.set({tv3:false, duty:0, hz:0, i:0});
  }
  set(m) {
    const c = m.tv3 ? 60e-6 : 90e-6;
    const angle = 1 / (this.rate * Math.sqrt(60e-6 * c));
    const decay = Math.exp(-1 / (this.rate * .00058));
    this.cos = decay * Math.cos(angle);
    this.sin = decay * Math.sin(angle);
    this.goal = m;
  }
  fill(out) {
    const m = this.goal;
    const gain = m.hz ? Math.min(1, m.i/120) * Math.min(1, m.hz/55)
      * Math.sqrt(4*m.duty*(1-m.duty)) * .21 / Math.sqrt(m.groups) : 0;
    const glide = 1 / (.009 * this.rate);
    for (let n = 0; n < out.length; n++) {
      this.hz += (m.hz - this.hz) * glide;
      this.duty += (m.duty - this.duty) * glide;
      let y = 0;
      for (let b = 0; b < 4; b++) {
        const g = this.gains[b] += ((b < m.groups ? gain : 0) - this.gains[b]) * glide;
        if (g < .000001) continue;
        const p = this.p[b], d = this.duty;
        const next = p + Math.min(400, this.hz * this.spread[b]) / this.rate;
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
