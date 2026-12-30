// SPDX-License-Identifier: AGPL-3.0-or-later
// The T3SUCS's traction equipment ČKD TR 37 as the driver works it (#221): the pedals, the accelerator
// (zrychlovač), the motors and the brakes. Sources, numbers and the derivation:
// docs/research/prazsketramvaje/t3-accelerator.md (§ 2 pedals, § 3 accelerator, § 5 numbers, § 6 the
// model, § 8 the wiring diagram).
//
// Two pedals without detents (HG 14). A drive step sets a CURRENT, which the limiting relay holds by
// turning the 99-position accelerator at up to 20 positions/s: resistance out up to 75, then the bridging
// contactor M2 and four field-weakening stages at 80/85/90/95, rest at 99 ("on the trolley"). The car
// starts through two damping resistors. Pedal off, the motors stay in two cross-connected brake loops through the
// accelerator, and the same relay turns it the other way to hold a small "preparation" current (T3SU-24 § 4.2): the
// rollers go back towards the start as the speed falls, and up again when it rises downhill. A brake step sets a
// larger current in the same loops and the same relay holds it (§ 4.3), so the position comes from the motor chart
// and the loop's resistance, not from a table: nothing but the pilot motor moves it, at up to 20 positions/s. Below
// ≈4 km/h the loops no longer excite; from brake step 5 on (and parked) the relay LO hands over to the
// spring-applied shoe brakes once the brake current falls below 120 A; the end of the stroke adds the track brakes.
// The brake pedal off zero, an open door, the maximum relay or a stopped motor-generator keep the line contactor out.
// Units: m, s, N, V, Ω; currents are a car's (two motor groups of two motors in series, in parallel).
//
// The interface every vehicle's equipment gives src/tram.js (a T3M's chopper or a T3R.P's IGBT drive
// would be another class with the same): update(dt, ctx) → forces and the current, notch, lamps,
// autoDrive(want) for the autopilot, and its controls (here the pedals, the ratchet and the arcade lever).

import { MotorGenerator, AuxBus } from './electric.js';

export const TR37_SPEC = {
  lineVoltage: 600,
  // the pedal controller HG 14, degrees of the 40° stroke ([ckd16] p. 6, § 2)
  pedalMax: 40,
  driveAngles: [5, 12, 20, 27, 35],
  brakeAngles: [3, 7, 12, 18, 23],
  parkAngle: 27,
  trackAngles: [37, 39.5],   // the rear bogie's magnets, then both bogies' at the stop
  driveHold: 1.5,            // JK2 / R2 hold the line contactor down to here (the pre-step, [ckd24] p. 8)
  stopAngle: 1.5,           // BK10 closes just off rest, before step 1 (HG14 cam chart p. 6, estimated)
  brakeOff: 2,               // BK2 opens: no drive
  loAngle: 20.5,             // BK8 opens between brake steps 4 and 5: LO held by the brake current alone
  br1Angle: 9.5,             // BK9 opens between brake steps 2 and 3
  pedalRate: 20,             // °/s a held key moves a pedal (0 to the stop in 2 s)
  footRate: 45,              // °/s a pedal goes to the step asked for: a firm press, ≈0.5 s to brake step 5 [assumed]
  leverRate: 2,              // steps/s the Simple controls' lever moves held, and back to 0 let go (maintainer,
                             // #837)
  // currents (A, car)
  driveCurrent: [220, 290, 360, 420, 480],   // [ckd03] p. 4
  brakeCurrent: [140, 170, 210, 250, 350],   // step 5 [ckd26] p. 4; steps 1–4 Jansa 1987, in the ranges of Ivanov 1977, p. 137 (#1015)
  prepCurrent: 50,           // coasting (25 per group – 90 on the ammeter by source, § 3.5)
  relayBand: [1.0, 1.06],    // the limiting relay turns the pilot motor below the setting and back above it (±5 % held, [ckd03] p. 4) [assumed]
  relayPulse: 0.08,          // … in pulses (coil PC, T3SU-19 p. 3): at full speed only this share of the setting away from it [assumed]
  // (the setting falls with coil RC's current, so it rises as the 24 V side sags: step 1 240 A at 26 V, 270 A at 23 V,
  // T3SU-26 p. 4; the other steps by their RC current, 57 / 38 / 28 / 19 / 0 mA, § 8.2)
  rcShift: [10, 6.7, 4.9, 3.3, 0], // A per volt below 26
  maxRelay: 750,             // A: MR opens the line contactor until the drive pedal is back at 0 ([ckd24] p. 9)
  loCurrent: 120,            // A: LO drops below it ([ckd24] p. 16) …
  loDelay: 0.1,              // s … after the relay's drop time [assumed]
  // the accelerator and the circuit
  accRate: 20,               // positions/s at 24 V, both ways ([ckd17] p. 5: 5 ± 0.5 s a sweep)
  accDrive: 2.835,           // Ω over positions 1–77 in drive (§ 8.1)
  accBrake: 3.614,           // Ω over positions 1–99 in the brake loops, out as the position falls (§ 8.1, T3SU-24 § 1.4)
  pMin: 2.5,                 // pedal off, the pilot motor's return path ends at position 3 (ZR8, T3SU-17 p. 7) and the cross coasts on
  damping: [1.05, 0.7],      // Ω: R1 bridges 0.35, then R2 0.7 (§ 8.1) …
  dampStep: 0.1,             // s each [assumed]
  fieldStages: [[95, 0.55], [90, 0.66], [85, 0.78], [80, 0.89]], // position, field (55 % at the last, [ckd04] p. 2)
  // a group's field with its shunts: F4 or F1 alone 78 %, with F2 or F3 55 % (the car's stages above, by group); F2
  // alone 65 %, from the same shunts in parallel [calc]
  shunt: { first: 0.78, second: 0.55, f2: 0.65 },
  weakScale: 1,              // how much of the chart's weakened-field curve the stages reach (calibrated below)
  rMotor: 0.11,              // Ω per motor [assumed from 91 % efficiency]
  rLoop: 0.17,               // Ω per group's share of a brake loop outside the motors (cables, contactors, OR): 120 A at ≈4 km/h at the bottom of the
                             // accelerator ([ckd24] p. 16, [ckd03] p. 7), which also starts step 5's fade at ≈6 km/h [calibrated]
  remanence: 0.0047,         // V/rpm: what the loops excite from, 3 % of the flux at 150 A [assumed]
  loopLag: 0.2,              // s for the brake current to follow (the fields' inductance) [assumed]
  loopDelay: 0.25,           // s from the line contactor out to B1 and B2 in, which the loops and the pilot motor's way back go through [assumed]
  gear: 7.43,                // the sheet's gear ratio ([ckd-schema])
  wheelR: 0.35,              // m, 700 mm new
  gearEff: 0.97,
  // braking
  coastSettle: 2.5,          // s the autopilot coasts between drive and brake: the accelerator's way back (ČKD: 2–3 s, [ckd03] p. 11)
  shoeForce: [0, 13000, 27600], // N per car: shoe brakes released / partly (7269's last 1 km/h at 0.69 m/s², #1488: t3-ride-2026-12-24.md) / fully [assumed ≈1.5 m/s² empty]
  // the track brakes: two ČKD FC33 magnets a bogie, 60 kN attraction each (T3SU-22 p. 1, T3SU-02 p. 1), N per car per pair. Their
  // friction on the rail by speed (km/h, μ): a tram's, TU Dresden's braking lecture 2020/21 slide 97, held below 10 km/h. With it
  // the pedal on the floor stops an empty car from 42 and 50 km/h at 2.6 m/s², 2.2 at 40 km/h rising to 3 below 15, a T3 measured by
  // VUT Brno 2.85 and 2.65 (Krychtálek 2010 p. 26; ČKD's informative 2.3, T3SU-26 p. 5); with a flat μ 0.1 it was 2.24 at every speed
  trackPull: 120000,
  trackMu: [[10, 0.2], [20, 0.16], [40, 0.12], [50, 0.11], [60, 0.105], [70, 0.1]],
};
const C = TR37_SPEC;
// the track brake's friction at a speed (km/h), between the table's points
function trackMu(kmh) {
  const m = C.trackMu;
  if (kmh <= m[0][0]) return m[0][1];
  for (let i = 1; i < m.length; i++) if (kmh <= m[i][0]) return m[i - 1][1] + ((m[i][1] - m[i - 1][1]) * (kmh - m[i - 1][0])) / (m[i][0] - m[i - 1][0]);
  return m[m.length - 1][1];
}

// The TE 022 motor at 300 V ([ckd04] p. 14, read from the chart, § 5.2): current A → rpm and torque Nm at
// full field, and at the weakened field (drawn for 50 %; at 60 and 80 A the 100 A ratios)
const MI = [60, 80, 100, 125, 150, 175, 200, 250, 300, 350, 390];
const N_FULL = [3280, 2610, 2170, 1945, 1775, 1670, 1570, 1430, 1320, 1235, 1165];
const T_FULL = [45, 72, 125, 168, 216, 267, 330, 466, 574, 680, 750];
const N_WEAK = [6035, 4800, 4000, 3460, 3090, 2820, 2610, 2300, 2100, 1910, 1720];
const T_WEAK = [22, 36, 62, 95, 133, 175, 216, 307, 406, 511, 550];
const CHART = MI[MI.length - 1]; // A per motor, not a current limiter
const RPM = (C.gear * 60) / (2 * Math.PI * C.wheelR); // motor rpm per m/s (202.7)

function lin(x, xs, ys) {
  let i = 1;
  while (i < xs.length - 1 && x > xs[i]) i++;
  return ys[i - 1] + ((ys[i] - ys[i - 1]) * (x - xs[i - 1])) / (xs[i] - xs[i - 1]);
}

// [rpm at 300 V, torque] of one motor at current Im and field phi (1 full … 0.55); below 60 A the flux follows
// the current from the iron's remanence (a self-excited loop's flux never quite starts from nothing)
export function motor(Im, phi = 1) {
  const w = Math.min(1, ((1 - phi) / 0.5) * C.weakScale);
  // Beyond the last TE 022 point, approximate saturated iron: hold flux (E/rpm) and torque
  // per ampere at their chart-end values. Extending the last rpm slope would eventually divide by zero.
  if (Im > CHART) {
    const [rpm, torque] = motor(CHART, phi);
    return [rpm * (300 - Im * C.rMotor) / (300 - CHART * C.rMotor), torque * Im / CHART];
  }
  if (Im < MI[0]) {
    const f60 = (300 - MI[0] * C.rMotor) / (N_FULL[0] * (1 - w) + N_WEAK[0] * w);
    const f = C.remanence + ((f60 - C.remanence) * Im) / MI[0];
    return [(300 - Im * C.rMotor) / f, (T_FULL[0] * (1 - w) + T_WEAK[0] * w) * (f / f60) * (Im / MI[0])];
  }
  return [lin(Im, MI, N_FULL) * (1 - w) + lin(Im, MI, N_WEAK) * w, lin(Im, MI, T_FULL) * (1 - w) + lin(Im, MI, T_WEAK) * w];
}

// Solve V − R·I + n·E(I) = 0 for one group. E is back-EMF per rpm and n is negative
// in drive, positive in the brake loop. Below the chart E is linear, above it constant.
// Within the chart locate the interval first. Its rpm at 300 V is linear in I, so
// multiplying through by rpm leaves a quadratic in current above the lower knot.
function motorCurrent(V, R, n, phi) {
  const w = Math.min(1, (1 - phi) * 2 * C.weakScale), r = C.rMotor;
  let lo = 0, hi = MI.length - 1;
  let low = N_FULL[lo] * (1 - w) + N_WEAK[lo] * w, high = N_FULL[hi] * (1 - w) + N_WEAK[hi] * w;
  const sat = (V + n * (300 - r * CHART) / high) / R;
  if (sat >= CHART) return sat;
  const f = (300 - r * MI[0]) / low;
  if (V - R * MI[0] + n * f <= 0) return Math.max(0, (V + n * C.remanence) / (R - n * (f - C.remanence) / MI[0]));
  while (hi - lo > 1) {
    const j = (lo + hi) >> 1, i = MI[j], rpm = N_FULL[j] * (1 - w) + N_WEAK[j] * w;
    if ((V - R * i) * rpm + n * (300 - r * i) > 0) { lo = j; low = rpm; }
    else { hi = j; high = rpm; }
  }
  const i = MI[lo], slope = (high - low) / (MI[hi] - i);
  const a = -R * slope, b = (V - R * i) * slope - R * low - n * r, c = (V - R * i) * low + n * (300 - r * i);
  // Smaller root, rationalized to avoid cancellation near the lower knot.
  const x = i + 2 * c / (Math.sqrt(Math.max(0, b * b - 4 * a * c)) - b);
  return Math.max(i, Math.min(MI[hi], x));
}

// Two motors in series per group, both groups' currents through the common lead R.
export function groupCurrent(U, v, R, phi) {
  return motorCurrent(U / 2, R + C.rMotor, -Math.abs(v) * RPM, phi);
}

// rail force of a car's four motors (N): traction at group current Im loses the gears' 3 %, the brake at
// loop current Ib (car) gains it
const tractive = (Im, phi) => (4 * motor(Im, phi)[1] * C.gear * C.gearEff) / C.wheelR;
const braking = (Ib, phi = 1) => (4 * motor(Ib / 2, phi)[1] * C.gear) / C.gearEff / C.wheelR;

const FORCE_AT = new Map(); // (TR37.driveForceAt's per car, by step and speed)
export const accR = (p) => (p >= 75 ? 0 : (C.accDrive * (77 - p)) / 76); // M2 bridges it from 75 (§ 8.4)
// (a stage's contactor closes over one position: the relay holds the current there, where the real one hunts; a
// step would make the bar flicker)
const stage = (p, at) => Math.max(0, Math.min(1, p - at));
export function field(p) {
  let phi = 1, was = 1;
  for (let i = C.fieldStages.length - 1; i >= 0; i--) { const [q, f] = C.fieldStages[i]; phi += (f - was) * stage(p, q); was = f; }
  return phi;
}

// The field of the brake loops at position p. F1 and F3 hang on the accelerator's contacts alone (ZR6, ZR5: T3SU-24 p. 8),
// so they shunt 4M+3M in the loops too, from 85 and 90; F4 and the drive's F2 need M2, which is out. In coasting F2 shunts
// 1M+2M so that "the accelerator's resistance is enough" at speed (p. 9); the brake pedal opens it. The loops are
// crossed, each group's armature feeding the other's field through the one accelerator, so in the excitation they count
// as the harmonic mean of the two fields [calc].
export function loopField(p, coasting) {
  const a = coasting ? C.shunt.f2 : 1;
  const b = 1 + (C.shunt.first - 1) * stage(p, 85) + (C.shunt.second - C.shunt.first) * stage(p, 90);
  return (2 * a * b) / (a + b);
}
export const brakeR = (p) => (C.accBrake * (p - 1)) / 98;

// the car's current in the brake loops at position p: a group's EMF drives its own and the shared resistance (the
// accelerator carries both groups, as in drive), E = Im·(Rm + Rloop + R(p)). E grows with Im less and less, so one root; it
// collapses towards the remanence's trickle below the speed where the flux per ampere no longer reaches that resistance.
export function loopCurrent(v, p, phi) {
  const n = Math.abs(v) * RPM;
  if (n < 1) return 0;
  return 2 * motorCurrent(0, C.rMotor + C.rLoop + brakeR(p), n, phi);
}

// the step a pedal angle is on (0 below the first)
export function stepOf(angle, angles) { let s = 0; for (let i = 0; i < angles.length; i++) if (angle >= angles[i]) s = i + 1; return s; }

export class TR37 {
  constructor(cars = 1, wiring = 'su') {
    this.wiring = wiring === 'early' ? 'early' : 'su';
    this.peakBrakeA = 0;    // highest actual loop current per car this shift, including beyond the meter
    this.cars = cars;
    this.mainSwitch = 1;    // VŘ, already started on entering a shift
    this.control = true;    // Ř holds after releasing 2, drops at 0
    this.rescueTrip = false; // RB dropped by the cab button, reset only at 2
    this.direction = 1;     // PZ, +1 forward / 0 neutral / −1 reverse
    this.kind = 'pedals';  // which controls and HUD (src/hud.js pedal bar)
    this.mode = 'arcade';  // 'arcade': the lever and the helper; 'advanced': the pedals as they are
    this.lever = 0;        // arcade: −5…+5 steps, −6 the emergency stop
    this.held = 0;         // arcade: +1 drive or −1 brake held (press), 0 neither
    this.leverT = 0;       // s towards the lever's next step while held
    this.pedal ={ drive: 0, brake: 0 }; // degrees
    this.goal = null;      // { drive, brake }: where setStep sends the pedals, reached at footRate
    this.parked = true;    // the brake pedal in its ratchet (the car starts at a stop)
    this.p = C.pMin;       // accelerator position 1…99
    this.mg = new MotorGenerator();
    this.aux = new AuxBus();
    this.mg.settle(C.lineVoltage, 26 * 12);
    this.sn = true;        // SN: the motor-generator's current holds it (T3SU-24 § 2.1): no fans, no traction
    this.Iset = 0;         // A: what the relay holds now
    this.ls = false;       // line contactor in (traction)
    this.tractionCurrent = 0; // A immediately before the next switching step, never the brake-loop current
    this.onLineContactor = null; // optional observer; equipment without audio keeps no event history
    this.lsT = 0;          // s since it closed (the damping resistors)
    this.relT = -1;        // s into a release (the dampers back in before it opens), −1: none
    this.mr = false;       // the maximum relay tripped
    this.coastT = 99;      // s since the line contactor opened
    this.brakeT = 99;      // s since the brake pedal was last off zero
    this.Ib = 0;           // brake-loop current (A, car)
    this.lo = false;       // relay LO (shoe brakes held off)
    this.loT = 0;
    this.shoe = 2;         // shoe brakes: 0 released (BR1), 1 partly (BR2), 2 fully applied
    this.shoeF = C.shoeForce[2] * cars;
    this.drive = 0;        // tractive force at the rail (N)
    this.auto = { hold: 0, step: 0 };
  }

  // ČKD T-50172 B3 and 1-38-370444 F. 1 alone cannot pick up Ř after switch-off.
  setMain(position) {
    this.mainSwitch = position;
    if (position === 2) { this.control = true; this.rescueTrip = false; }
    if (position === 0) this.control = false;
  }
  releaseMain() { if (this.mainSwitch === 2) this.setMain(1); }
  tripRescue() {
    // At 2 VŘ2 bridges the cab button (DPP pp. 4–5). The pedal still works.
    if (!this.control || this.mainSwitch !== 1 || this.rescueTrip) return false;
    this.rescueTrip = true;
    return true;
  }
  get stopContact() { return this.brakeAngle >= C.stopAngle; }
  // With M1 out, P1 or Z1 bridges 226 to 226a on the SU. The early wiring omits that
  // interlock: B2 can still feed the pilot motor in neutral. PZ opens the motor loops on both.
  get brakeContactors() { return this.control && !this.ls && (this.direction !== 0 || this.wiring === 'early'); }
  get brakeAngle() { return this.parked ? Math.max(this.pedal.brake, C.parkAngle) : this.pedal.brake; }
  get driveStep() { return stepOf(this.pedal.drive, C.driveAngles); }
  get brakeStep() { return stepOf(this.brakeAngle, C.brakeAngles); }
  // for logs and tests: the drive step, minus the brake step, −6 with the track brakes
  get notch() { const b = this.brakeAngle; return b >= C.trackAngles[0] ? -6 : this.brakeStep ? -this.brakeStep : this.driveStep; }
  // ZR1: the accelerator's positions 1–80, fed through BK9 (brake pedal 0–2) or ZR10 (positions 3–99) (§ 8.2)
  get lamps() { return { acc: this.p < 80 && (this.brakeAngle < C.br1Angle || this.p >= 3), shoe: this.shoe > 0 }; }
  get drawing() { return this.ls; } // traction current through the pantograph
  // the switch button: drive off and the accelerator at 1–30 (M1's rest contact and ZR9, § 8.2)
  get buttonLive() { return this.control && !this.ls && this.p <= 30; }
  // a step's force standing to the end of the resistors (N), for the autopilot's choice
  driveForce(step) { return tractive(C.driveCurrent[step - 1] / 2, 1) * this.cars; }
  // … and what it gives at speed v: its current while the accelerator can hold it (the resistances, then the field weakened as far
  // as it goes), past that what the motors take with all of it out, which falls with the speed (at the line's 600 V; by half m/s)
  driveForceAt(step, v) {
    const key = step * 1000 + Math.round(Math.abs(v) * 2), hit = FORCE_AT.get(key);
    if (hit !== undefined) return hit * this.cars;
    const half = C.driveCurrent[step - 1] / 2, u = Math.round(Math.abs(v) * 2) / 2;
    let f = null;
    for (let p = 1; p <= 99 && f === null; p += 2) { const phi = field(p); if (groupCurrent(C.lineVoltage, u, accR(p), phi) >= half) f = tractive(half, phi); }
    if (f === null) { const phi = field(99); f = tractive(groupCurrent(C.lineVoltage, u, 0, phi), phi); }
    FORCE_AT.set(key, f);
    return f * this.cars;
  }
  // … and a brake step's at this speed: what the relay can hold between the two ends of the accelerator (N)
  brakeForce(step, v = 10) {
    const low = loopCurrent(v, C.pMin, 1), high = loopCurrent(v, 99, loopField(99, false));
    return braking(Math.max(high, Math.min(low, C.brakeCurrent[step - 1]))) * this.cars;
  }
  // the lowest brake step that holds the accelerator at 30 or under at this speed, where the switch button works (ZR9): the relay turns
  // it down for more current, so a step asking at least the current the loops make at 30 holds it there or under. 6 where none does
  buttonStep(v) {
    const I = loopCurrent(v, 30, loopField(30, false));
    for (let k = 1; k <= 5; k++) if (this._setting(C.brakeCurrent, k) >= I) return k;
    return 6;
  }
  // a setting on coil RC's 24 V (T3SU-26 p. 4)
  _setting(table, step) { return table[step - 1] + (26 - this.aux.U) * C.rcShift[step - 1]; }
  // the pilot motor's turn in dt for current I against setting: dir +1 where a low current wants a higher position (drive),
  // −1 where it wants a lower one (the brake loops). The rate follows the 24 V side (T3SU-17 p. 5 sets 5 s at 24 V).
  _relay(I, set, dir, dt) {
    const [lo, hi] = C.relayBand, e = I < set * lo ? (set * lo - I) / set : I > set * hi ? -(I - set * hi) / set : 0;
    if (!e) return 0;
    return Math.sign(e) * dir * C.accRate * (this.aux.U / 24) * Math.min(1, Math.abs(e) / C.relayPulse) * dt;
  }

  // ------------------------------------------------------------------ the driver's controls
  // advanced: a tap moves to the next step's angle along one axis from full brake (−) to full drive (+);
  // the brake stops at step 5 (parking and the track brakes take their own action)
  tap(dir) {
    const P = this.pedal, B5 = C.brakeAngles[4];
    this.goal = null;
    if (dir > 0) {
      if (P.brake > 0) P.brake = [0, ...C.brakeAngles].filter((a) => a < P.brake - 0.01).pop() ?? 0;
      else if (!this.parked) P.drive = C.driveAngles.find((a) => a > P.drive + 0.01) ?? C.pedalMax;
    } else if (P.drive > 0) P.drive = [0, ...C.driveAngles].filter((a) => a < P.drive - 0.01).pop() ?? 0;
    else P.brake = Math.max(P.brake, C.brakeAngles.find((a) => a > P.brake + 0.01) ?? B5);
  }
  // … and held: the pedal moves on at 20°/s; the brake stops at step 5 unless it is already deeper
  hold(dir, dt) {
    const P = this.pedal, d = C.pedalRate * dt, B5 = C.brakeAngles[4];
    this.goal = null;
    if (dir > 0) { if (P.brake > 0) P.brake = Math.max(0, P.brake - d); else if (!this.parked) P.drive = Math.min(C.pedalMax, P.drive + d); }
    else if (P.drive > 0) P.drive = Math.max(0, P.drive - d);
    else if (P.brake < B5) P.brake = Math.min(B5, P.brake + d);
  }
  // a number key: drive step n (n > 0), brake step −n, or both pedals released (0); −6 the emergency stop
  // (a foot takes its time: going for brake step 5 the loops have ≈0.5 s to build their current past LO's 120 A; off one
  // pedal before the other; the pedal to the floor at once)
  setStep(n) {
    const P = this.pedal;
    if (n > 0) { if (this.parked) return; this.goal = { drive: C.driveAngles[n - 1] + 1, brake: 0 }; }
    else if (n <= -6) { P.drive = 0; P.brake = C.pedalMax; this.goal = null; }
    else if (n < 0) this.goal = { drive: 0, brake: C.brakeAngles[-n - 1] + 0.5 };
    else this.goal = { drive: 0, brake: 0 };
  }
  // a gamepad's trigger (#592): the pedal straight on step n's angle, as setStep's, the other one released; how fast it
  // goes from one step to another is the player's foot on the trigger, their own skill
  // (#592). Drive waits for the ratchet released, as a tap does.
  pressTo(n) {
    const P = this.pedal;
    this.goal = null;
    if (n > 0) { if (this.parked) return; P.brake = 0; P.drive = C.driveAngles[n - 1] + 1; }
    else if (n < 0) { P.drive = 0; P.brake = n <= -6 ? C.pedalMax : C.brakeAngles[-n - 1] + 0.5; }
    else { P.drive = 0; P.brake = 0; }
  }
  // A physical pedal's fraction of full stroke goes directly to the HG 14 angles.
  pressPedals(drive, brake) {
    this.goal = null;
    this.pedal.brake = brake * C.pedalMax;
    this.pedal.drive = this.parked || this.pedal.brake >= C.brakeOff ? 0 : drive * C.pedalMax;
  }
  _foot(dt) {
    const g = this.goal, P = this.pedal;
    if (!g) return;
    const d = C.footRate * dt;
    if (P.brake > g.brake || g.brake === 0) P.brake += Math.max(-d * 2, g.brake - P.brake);
    if (P.drive > g.drive || g.drive === 0) P.drive += Math.max(-d * 2, g.drive - P.drive);
    if (g.brake > P.brake && P.drive === 0) P.brake = Math.min(g.brake, P.brake + d);
    if (g.drive > P.drive && P.brake === 0) P.drive = Math.min(g.drive, P.drive + d);
    if (P.brake === g.brake && P.drive === g.drive) this.goal = null;
  }
  // the ratchet: press to the station position and tip the plate; tipped back, the springs return it to 0
  park(on = !this.parked) {
    this.parked = on;
    this.goal = null;
    if (on) this.pedal.drive = 0;
    else this.pedal.brake = 0;
  }

  // arcade: the lever is sprung (#837). Drive or brake held (dir +1 / −1) moves it a step at once and on at leverRate, through
  // 0 from the other side; held 2 s it is on step 5. Let go (dir 0), it is on 0 at once, as N puts it: the helper lifts the
  // pedal at twice footRate, from drive step 5 in 0.4 s, from brake step 5 in 0.26 s (the Simple controls' rate from full
  // power to neutral on N, #837). A tap drives or
  // brakes for as long as the finger is down. (While the emergency stop is held, −6, drive or brake held waits for it.)
  press(dir) {
    this.leverT = 0;
    this.held = dir;
    if (this.lever <= -6) return;
    this.lever = dir ? Math.max(-5, Math.min(5, this.lever + dir)) : 0;
  }
  // the emergency stop (Space / STOP) held, −6; let go, brake step 5 where brake is held, else 0 (drive held steps on from
  // there): maintainer, 2026-11-23
  emergency(on) {
    this.leverT = 0;
    this.lever = on ? -6 : this.held < 0 ? -5 : 0;
  }
  // a number key or a trigger: the lever on step n, where it stays
  setLever(n) {
    this.lever = n;
    this.held = 0;
    this.leverT = 0;
  }
  // (with the doors open it doesn't step into drive: the helper wouldn't drive, and the step would come as they close)
  _lever(dt, doorsOpen) {
    const L = this.lever, dir = this.held;
    const to = Math.max(-5, Math.min(doorsOpen ? Math.max(0, Math.min(5, L)) : 5, L + dir));
    if (L <= -6 || to === L) { this.leverT = 0; return; }
    this.leverT += dt;
    if (this.leverT < 1 / C.leverRate) return;
    this.leverT -= 1 / C.leverRate;
    this.lever = to;
  }

  // arcade: the lever's step on the pedals, with what a driver does without thinking: off one pedal before
  // the other, parked whenever the car stands without drive, unparked to drive
  _arcade(doorsOpen, v) {
    const L = this.lever;
    if (L !== this.leverWas) { this.leverWas = L; if (L <= 0 || !doorsOpen) { if (L > 0 && this.parked) this.parked = false; this.setStep(L > 0 ? L : L <= -6 ? -6 : L); } }
    if (L > 0 && !doorsOpen) {
      if (this.parked) { this.parked = false; this.setStep(L); }
      if (this.pedal.drive === 0 && !this.goal) this.setStep(L);
    } else if (L <= 0) {
      if (Math.abs(v) < 0.1) this.parked = true;
    } else { this.pedal.drive = 0; if (this.goal?.drive) this.goal = null; if (Math.abs(v) < 0.1) this.parked = true; }
  }

  // the autopilot's wish on the pedals, as a careful driver: want = { force (N, + drive / − brake), stand (stop and
  // stay), coast, power (true: current through the pantograph, false: none), urgent, v, dt, slip, slide, stopDist (m to
  // the stop point, or null), noDrive (braking for a stop: the drive pedal stays off), fixed (that point stays where it
  // is), aNeed (m/s² still needed to end there), aSoon (the same half a second on, what the foot and the shoes take),
  // aCoast (m/s² it slows by itself), inertia (kg), grade, speedErr (m/s over the speed to hold, null when not holding one), sandLeft, slideA (m/s² a sliding tram
  // still gets here), aService (m/s² step 5 gives here, the gradient with it), holdSag (m/s under the speed held before a new press),
  // trackOk (false: no danger, so not the track brakes), lowMu (true: slippery rail by the weather), railA (m/s² the rail
  // gives here rolling at its grip, the gradient with it, on slippery rail), maxDrive (N: no drive step pulling more,
  // on slippery rail: what the rail holds), behind (true: it slows for a tram ahead), minDrive (N: but not under the lowest step pulling this, what climbs the grade) }.
  // Stands parked; one step at a time unless urgent; drives as T3SU-03 p. 4 asks ("zpravidla" steps 1–3 on the level, more only
  // at speed or uphill, a step back before letting go), coasts 2.5 s between drive and brake unless urgent ([ckd03] p. 11).
  autoDrive(w) {
    this.mode = 'advanced';
    const A = this.auto, v = Math.abs(w.v), now = A.step;
    A.hold -= w.dt;
    if (w.stand && v < 0.05) { if (!this.parked) this.park(true); A.step = -5; return; }
    if (!w.stand && this.parked) this.park(false);
    const pick = (f, force) => { for (let k = 1; k <= 5; k++) if (force(k) >= f) return k; return 5; };
    const F = (k) => this.brakeForce(k, v);
    let s;
    // At a fixed point the plan can reach zero while the partly applied shoes are already
    // enough to stop short. Stepping up to 5 then gave 1.59 m/s² at 1.4 km/h (#640).
    // Allow 30 cm short of the point as for aNeed. Count the applied force and any downhill.
    if (w.stand) {
      const enough = w.fixed && v < 1 && this.shoe === 1 && !w.slide && w.stopDist > 0.3 &&
        v * v < 2 * (w.stopDist - 0.3) * (this.shoeF / w.inertia + Math.min(0, w.aCoast));
      s = now <= -3 && (enough || (v < 0.3 && (w.aCoast ?? 0) > -0.3)) ? (enough ? Math.max(now, -4) : now) : Math.min(-3, -pick(-w.force, F));
    } else if (w.coast) s = 0;
    else if (w.force > 0) s = pick(w.force, (k) => this.driveForce(k));
    else {
      // a brake step stays while it is about right: on the way in it would otherwise come and go, the force asked for
      // falling as soon as a step gives more than it (main let go and pressed again ≈5 times per stop)
      const f = -w.force, on = now < 0 ? -now : 0;
      if (on === 0) s = f >= 0.7 * F(1) ? -pick(f, F) : 0;
      else if (f > F(on) * 1.08) s = -pick(f, F);
      else if (on > 1 && f < F(on - 1) * 0.92) s = -(on - 1);
      else if (on === 1 && f < 0.4 * F(1)) s = 0;
      else s = now;
    }
    // holding a speed a step stays until the speed has moved, and so does nothing: the relay holds the force, and between
    // two steps' forces (a gradient) it let go and pressed every 2 s (main: 130–200 pedal changes a km). The plan's speed is
    // 0.4 m/s under the limit, so these bands stay under it.
    // (over the limit the drive pedal comes off, whatever force a climb still seems to ask: at position 99 step 1 passes 300 A, and it let
    // go only 2.8 km/h over the limit. 0.6 m/s over the plan's speed, 0.8 km/h over the limit: at 0.3 step 1 came off in every slow
    // spot up 40-50 per mille and the tram sagged 2-4 km/h under the plan, 5-12 s lost on line 23's climb to Kralovsky letohradek)
    if (w.speedErr != null && !w.urgent && s > 0 && w.speedErr > 0.6) s = 0;
    if (w.speedErr != null && !w.urgent && s !== now) {
      const e = w.speedErr;
      if (now < 0 && s > now && e > -0.4) s = now;
      else if (now < 0 && s < now && e < 0.3) s = now;
      // (a high step comes off sooner: each takes 0.6 s on the way down, and up 50 ‰ on step 4 it went 2.8 km/h over the limit)
      else if (now > 0 && s >= 0 && e < 0.2 - 0.25 * (now - 1) && e > -0.7) s = now;
      // (once it let go, it coasts down w.holdSag under the speed before it presses again, 1 m/s at 30 km/h and over: a wider band, fewer
      // presses, maintainer, 2026-11-08; at 0.35
      // the autopilot pressed 12.5-14.7 times a km on line 23, a driver 5.8 on a phone's count)
      else if (now === 0 && s > 0 && e > -(w.holdSag ?? 0.35) && v > 1) s = 0;
      else if (now === 0 && s < 0 && e < 0.25) s = 0;
      // (down a descent, where coasting gains the speed back in seconds, the brake comes down to step 1 rather than off, until
      // w.holdUnder m/s under (1 m/s unless the autopilot asks for less, #242), where step 1 slows it by less than 0.15 m/s²: let go
      // 0.4 under and pressed again 0.25 over, it braked every 4-5 s holding 15 km/h down Chotkova's 43 ‰, 16-19 brake presses to
      // Malostranská where the driver of 6921 braked 7 times, #396. Held to 1 m/s under wherever step 1 slows it, the eastbound runs
      // of line 23 ran 40 s later)
      if (now < 0 && s >= 0 && (w.aCoast ?? 0) < -0.05 && e > -(w.holdUnder ?? 1.0) && F(1) / (w.inertia || 2e4) + (w.aCoast ?? 0) < 0.15) s = -1;
    }
    // down a descent a higher step comes off only as far as the descent allows, until 1 m/s under (#1015):
    if (now < 0 && !w.stand && !w.urgent && (w.grade || 0) < -0.02 && w.speedErr != null) {
      const net = (k) => F(k) / (w.inertia || 2e4) + (w.aCoast ?? 0), top = Math.min(5, -now);
      if (s > now && w.speedErr > -1.0) {
        // behind a tram, where time under the plan costs nothing, not under the lowest step that slows it: down 67 ‰ it let go from step 5
        // to step 1, gained again at 0.24 m/s² and stepped back up to 5, 96-101 pedal changes in 0.5 km. Where none does (below about
        // 5 km/h the steps fade), the step it is on, 5 at most
        // on a free descent it may gain slowly, up to 0.1 m/s²: held to a step that slows it there too, it ran 1-3 km/h under the plan
        // and lost 11 s on main down Chotkova, line 22 seeds 1-3
        let k = 1;
        while (k < top && net(k) < (w.behind ? 0 : -0.1)) k++;
        if (s > -k && (w.behind || (k > 1 && net(5) >= 0))) s = -k;
      } else if (s === now && now < -1 && !w.behind && w.speedErr < 0 && Math.abs(net(-now - 1)) < 0.06) {
        // and there a step that all but balances it takes over as soon as the tram is back at the plan's speed, not 0.4 m/s under
        s = now + 1;
      }
    }
    if (w.power === true) s = Math.max(1, s);
    if (w.power === false) s = Math.min(0, s);
    if (w.noDrive) s = Math.min(0, s);
    // a wheel that spins: noticed after 0.5 s, the pedal off for 0.6 s, and back on a step lower, the cap held 6 s [assumed]; a wheel spins
    // up fast and a real driver reacts slower, eases off the drive and tries again with less power (#265). Spinning, the rail gives half its peak (#265's creep curve), and a step or two less still pulled more: stepped down one
    // at a time the spin went on through steps 4 to 1, and on step 1, the lowest, for good (109 s of a 150 s drive up 50 ‰ on leaves)
    A.slipT = (A.slipT || 0) - w.dt;
    A.slideT = (A.slideT || 0) - w.dt;
    A.easeT = (A.easeT || 0) - w.dt;
    A.spinT = w.slip && now > 0 ? (A.spinT || 0) + w.dt : 0;
    if (A.spinT > 0.5 && !(A.easeT > 0)) { A.easeT = 0.6; A.slipCap = Math.max(1, (A.slipT > 0 ? Math.min(A.slipCap, now) : now) - 1); A.slipT = 6; A.spinT = 0; }
    // a wheel that slides, the same: noticed after 0.3 s (not in an emergency, step 6 with the track brakes), the foot off the brake
    // until the wheels turn again (0.3 s at least, 1.5 s at most), and back a step lighter than where it slid, held 4 s, then heavier a
    // step each 3 s without a slide [assumed]. A locked wheel gets SPIN_LEFT of the grip (src/tram.js), and the equipment sees it
    // standing, so the shoes come in: stepping off one at a time it stayed locked down to step 1 and slid 5-8 s from 25 km/h to a stand,
    // 40-46 s a run on line 9 in snow and autumn (#265)
    // (not at a crawl: there a lock is a moment and stops it sooner than a release would; let go at 3 km/h behind a parked car, it rolled
    // into it, line 17 seed 4 in snow)
    A.slideRun = w.slide && now < 0 && now > -6 && v > 2.5 ? (A.slideRun || 0) + w.dt : 0;
    A.offT = (A.offT || 0) - w.dt;
    if (A.slideRun > 0.3 && !(A.offT > 0)) { A.offT = 0.3; A.offMax = 1.5; A.slideCap = Math.min(-1, (A.slideT > 0 ? Math.max(A.slideCap, now) : now) + 1); A.slideT = 4; A.slideRun = 0; }
    if (A.offT > 0 && w.slide && A.offMax > 0) { A.offMax -= w.dt; A.offT = Math.max(A.offT, 2 * w.dt); }
    if (!(A.slideT > 0) && A.slideCap != null && A.slideCap > -5) { A.slideCap--; A.slideT = 3; }
    if (A.easeT > 0 && s > 0) s = 0;
    // (and back up a step at a time, each after 4 s without a spin: free after 6 s, it went back to step 5 and spun again at once)
    if (!(A.slipT > 0) && A.slipCap != null && A.slipCap < 5) { A.slipCap++; A.slipT = 4; }
    if (A.slipT > 0 && s > A.slipCap) s = A.slipCap;
    // (the rail's grip, last: a step held from a lower speed comes down too, #265)
    if (w.maxDrive != null) while (s > 1 && this.driveForceAt(s, v) > w.maxDrive && this.driveForceAt(s - 1, v) >= (w.minDrive ?? 0)) s--;
    // right after drive the brake loops are not excited yet: steps 1–4 only build more slowly, step 5 would
    // drop LO and bring the shoes in at speed, so step 4 at most until they settle; after braking, coast
    // before driving again ([ckd03] p. 11). (From a stand the loops are not the question.)
    if (!w.urgent && v > 2) {
      if (s < -4 && (this.ls || this.coastT < C.coastSettle)) s = -4;
      if (s > 0 && this.brakeT < C.coastSettle && w.power !== true) s = 0;
    }
    // (braking with a stop or a signal ahead, the foot stays on where it would only coast: down to step 1 rather than off, where step 1
    // held from here does not stand it short of the point. Below ≈9 km/h steps 1–2 fade to nothing, so there it rolls in as if coasting
    // with the pedal held, as far as coasting reaches, and the last metres' rule below takes over without a new press. Let off where the
    // plan found it ahead of its curve, it was off at 12.7 m and 11.5 km/h and on again at 6 m, or off 2–3 m out at 3–6 km/h and on
    // again to stand, or off after braking for a lower limit 70-130 m out and on again for the stop: 27 of 45 stops on line 9 took two
    // brake presses or more, seed 2; a stop in a single pedal press, #502)
    // (only where the stop's own braking would begin within ≈3 s at 0.9 m/s²: held from further out, step 1 took away speed that the drive
    // pedal had to give back)
    if (w.holdBrake && now < 0 && s === 0 && w.power !== true && !w.stand && v > 0.05 && w.stopDist != null) {
      const a1 = F(1) / (w.inertia || 2e4) + (w.aCoast ?? 0), aC = Math.max(0.03, w.aCoast ?? 0), vf = 2.5;
      const reach = v > vf ? (a1 > 0 ? (v * v - vf * vf) / (2 * a1) + (vf * vf) / (2 * aC) : Infinity) : (v * v) / (2 * aC);
      if (reach >= w.stopDist - 2 && (v <= vf || w.stopDist - (v * v) / 1.8 < 3 * v)) s = -1;
    }
    if (w.fixed && w.aNeed != null && s < 0 && v < 1.6 && !w.stand) {
      // the last metres to a stop or a signal. The electric brake is out below ≈6 km/h; from step 3 on it hands over to the
      // shoes, partly (BR1 at position 3) or fully on step 5 (LO), and partly is as far as they let go again without the
      // drive pedal: so not before that alone is what it takes, until then the step it is on, which fades by itself. (Off the
      // pedal for those 2 s it was one more release and press per stop.)
      // (step 5 only when partly is well short of it: the full shoes come in at 1.4 m/s², and the point has a margin)
      const a1 = (C.shoeForce[1] * this.cars) / w.inertia + Math.max(0, w.aCoast);
      // (on slippery rail, lowMu, the full shoes lock the wheels: step 5 only where the partly applied ones are far short, #265)
      if (w.aNeed > a1 * (w.lowMu ? 2.5 : 1.8)) s = -5;
      // (nor while the current still flowing brakes enough by itself, #1488)
      else if (now < 0 && this.shoe === 0 && (braking(this.Ib) * this.cars) / w.inertia + (w.aCoast ?? 0) >= w.aNeed) s = Math.max(now, -2);
      else if (w.aSoon >= a1 * 1.1 || this.shoe > 0) s = -3;
      else s = now < 0 ? Math.max(now, -2) : 0;
    } else if (s < 0 && v < 2.5 && !w.fixed) {
      // behind something that moves: at a crawl (below ≈9 km/h) steps 1–2 fade out to nothing and steps 3–4 leave only the
      // shoes partly applied (≈0.6–0.7 m/s², less than a steep descent takes): a stop point within 8 m or needing more than
      // 0.15 m/s² gets step 5, so LO hands over to the full shoes, as a driver does (it overran stops by 1–4 m
      // and red signals at 0.8 km/h on step 3–4: #241's checks)
      const need = w.stopDist == null ? 0 : (w.v * w.v) / (2 * Math.max(0.3, w.stopDist));
      s = need > 0.15 || (w.stopDist != null && w.stopDist < 8) ? -5 : Math.min(s, -3);
    }
    // the shoes' first stage comes in on top of the electric brake at ≈6.5 km/h, and with step 5 that made 1.6 m/s² for the last metre
    // (#1488): the foot eases off to the lightest step from 3 on that still stops in time, the way until the shoes come in counted on
    // that step alone (counted with the shoes from the start, a full tram let go of step 5 too soon down 67 ‰ and ran 3 m past the stop)
    // (the shoes in, up to 0.2 m past the point: aNeed ends 0.8 m before it, and for those last centimetres it stayed on step 5 until LO
    // fell and stood at 1.4 m/s² on the full shoes, a jolt of 7 m/s³. Kept 0.1 m before it, 7 of 104 stops still did, for a few cm;
    // down a steep descent it is kept, the first stage hardly slows a full tram there)
    // (behind something that moves the same, 0.3 m kept: on step 5 throughout it stood 2.3 m sooner than meant behind a waiting car, on the
    // full shoes, and moved up twice at Karlínské náměstí. Only with the shoes in: moving up, steps 3 and 4 bring them in late)
    if ((w.fixed ? w.aNeed > 0 || w.stand : !w.urgent && w.stopDist > 0.3) && v < 2.5) {
      const spare = w.slide || this.shoe !== 1 ? 0 : !w.fixed ? w.stopDist - 0.3 : v < 1.6 ? w.stopDist + ((w.aCoast ?? 0) > -0.3 ? 0.2 : -0.1) : 0;
      const vs = 1.8, u = Math.min(v, vs), left = Math.max(w.fixed && w.aNeed > 0 ? (v * v) / (2 * w.aNeed) : 0, spare), shoes = (C.shoeForce[1] * this.cars) / w.inertia;
      const stopsIn = (k) => {
        const a = F(k) / w.inertia + (w.aCoast ?? 0);
        if ((v > vs && a <= 0) || a + shoes <= 0) return Infinity;
        return (v > vs ? (v * v - vs * vs) / (2 * a) : 0) + (u * u) / (2 * (a + shoes));
      };
      while (s < -3 && s > -6 && stopsIn(-s - 1) <= left) s++;
    }
    // (the slide's release and cap after the last metres' and the crawl's steps, which would put step 5 back on the locked wheels; the
    // track brakes below still come in where the rail does not hold)
    if (A.offT > 0 && s < 0 && s > -6) s = 0;
    else if (A.slideT > 0 && s < A.slideCap && s > -6) s = A.slideCap;
    // a stop the service brake (≈1.3 m/s² on step 5) cannot make: the pedal to the floor, the track brakes
    // with it, as a driver does for a signal turning red too close (line 17 seed 3: red 36 m ahead at
    // 38 km/h, 1.6 m/s² needed; the old force model braked 1.8 m/s²); let go once it is in hand. Up a climb
    // step 5 has the gradient with it (w.aService): at 1.15 flat a car stopping just past a stop up 40 ‰
    // brought the track brakes in at 2.3 m/s² where step 5 and the climb made 1.5
    // … and one the wheels cannot make, sliding on a leaf patch at 0.3 m/s² with the signal close and no sand left: the track brakes do
    // not depend on the rail (with sand, the sand first: the track brakes are a jolt of 2.3 m/s²)
    // (only past what a sliding tram still gets, w.slideA: over 0.35 they came in on ordinary approaches at 0.7 and stood it 7–13 m
    // short of Balabenka, Na Hroudě and Hlušičkova in autumn)
    if (w.stopDist != null && v > 0.8) {
      const need = (w.v * w.v) / (2 * Math.max(0.5, w.stopDist));
      // (once on for a slide, until the stop is in hand: between the two it went on and off 4 times on one patch. In hand is also where
      // the rail under it gives what is still needed: held to 0.3 m/s² past the patch's end, they let go at 20 km/h 53 m before Mezi
      // Hřbitovy, up 25 ‰, and it had to drive again to get there, line 9 seed 3 in autumn)
      A.slideTrack = w.fixed && !w.sandLeft && ((w.slide && need > Math.max(0.35, w.slideA ?? 0)) || (A.slideTrack && now === -6 && need > 0.3 && need > 0.8 * (w.slideA ?? 0)));
      // (w.trackOk false: no danger, the service brake at most, src/autopilot.js)
      // (… and on slippery rail one the rail cannot give rolling at its grip, sanded where the sand is on, less a descent's pull, w.railA:
      // unsanded a leaf patch down 42 ‰ gives 0.18 m/s², and coming to a red at 1.5 m/s on step 2, the wheels turning, it crept 3 m over
      // it, line 9 seed 1 in autumn, #265. The autopilot sands there first)
      // (held once on, as for a slide, until what is still needed is well within the rail: on and off, three times on one patch)
      A.railTrack = w.fixed && w.railA != null && (need > Math.max(0.3, 1.1 * w.railA) || (A.railTrack && now === -6 && need > 0.2 && need > 0.8 * w.railA));
      if (w.trackOk !== false && ((v > 2 && (need > Math.max(1.15, 0.95 * (w.aService ?? 0)) || (now === -6 && need > 0.6))) || A.slideTrack || A.railTrack)) s = -6;
    }
    // held at a walking pace by the electric brake: with a car over about half full down 60 ‰ and more, step 5 balances the
    // descent at 4.1 km/h on just over LO's 120 A, so the full shoes never come in: the autopilot rolled through Pod
    // Karlovem's stop (runs 13/7 and 11/6, 18 December 2026, #1017). The pedal to the floor for the last half metre then
    if (now <= -3 && v < 1.6 && v > 0.3 && w.stopDist != null) {
      A.creepT = (A.creepT ?? 0) + w.dt;
      if (A.creepT >= 1) { A.creep = v > (A.creepV ?? 0) - 0.05; A.creepT = 0; A.creepV = v; }
      if (A.creep && (now === -6 || w.stopDist < (v * v) / 3 + 0.5 * v)) s = -6;
    } else { A.creep = false; A.creepT = 0; A.creepV = v; }
    const contact = w.power != null;
    if (!w.urgent && !contact && s !== -6) {
      // from the lever's "nothing" a careful foot: brake and drive one step at a time; off a high drive step through a lower one
      // (down a descent past the steps that slow it by less than 0.15 m/s² there: at 140-210 A steps 1-3 do not hold a tram down 70 ‰, and
      // through them one by one it stood 3.4 m past a stop 20 m on, #1015)
      if (s < 0 && now <= 0 && s < now - 1) {
        let k = 1 - now;
        if ((w.grade || 0) < -0.02) while (k < -s && F(k) / (w.inertia || 2e4) + (w.aCoast ?? 0) < 0.15) k++;
        s = -k;
      }
      if (s > 0 && now >= 0 && s > now + 1) s = now + 1;
      // (T3SU-03 p. 4: on the level steps 1–3, more only at speed or uphill; at speed from 20 km/h, where a driver on 7290 went to steps 4-5.
      // And where step 3 cannot make what is asked, ≤ 1.0 m/s² pulling away: a full car, where it made 0.8 and lost 400-500 s on lines 17 and
      // 22 at 90 % of the capacity against 10 %, main 240-260 s)
      if (s > 3 && v < 20 / 3.6 && Math.abs(w.grade || 0) < 0.02 && this.driveForce(3) >= w.force) s = 3;
      if (now >= 3 && s <= 0) s = 1;
    }
    if (s !== now && (A.hold <= 0 || w.urgent || contact || w.slip || w.slide)) {
      A.step = s;
      // (a brake step comes on after 0.3 s, comes off after 0.8 s, sooner when far more than it takes: a car gone from the way left
      // it on step 5 and overbraking, and uphill it then rolled out 5 m short at Palackého náměstí; drive 0.6 s)
      A.hold = s < now && s < 0 ? 0.3 : s < 0 ? (-w.force < F(-s) * 0.7 ? 0.3 : 0.8) : 0.6;
      this.setStep(s);
    }
  }

  // ------------------------------------------------------------------ one step
  _lineContactor(closed, current = this.tractionCurrent) {
    if (this.ls === closed) return;
    this.ls = closed;
    this.onLineContactor?.({ closed, current: closed ? 0 : Math.max(0, current) });
  }

  // ctx: { v, voltage, doorsOpen, rescue, forcedStop } → { drive, brake (wheel: electric + shoes), track
  // (magnet pairs), current (A, the ammeter, negative braking), line (A drawn from the line, all cars),
  // dissipated (W in the resistors) }
  update(dt, { v = 0, voltage = C.lineVoltage, doorsOpen = false, rescue = false, forcedStop = false } = {}) {
    rescue ||= this.rescueTrip;
    const directed = this.control && this.direction !== 0;
    if (this.mode === 'arcade') { this._lever(dt, doorsOpen || !directed); this._arcade(doorsOpen || !directed, v); }
    this._foot(dt);
    const k = this.cars, speed = Math.abs(v);
    const b = this.brakeAngle, d = this.pedal.drive;
    this.brakeT = b >= C.brakeOff ? 0 : this.brakeT + dt;

    // the line contactor LS: brake pedal at 0 (BK2), drive ≥ step 1 (JK1, then R2 holds it down to the
    // pre-step), doors closed (DBR), the maximum relay not tripped, the safety relay RB up
    if (this.mr && d < C.driveHold) this.mr = false;
    this.sn = this.control && this.mg.i > 2;
    const allowed = directed && b < C.brakeOff && !doorsOpen && !this.mr && !rescue && !forcedStop && this.sn;
    if (!this.ls && allowed && this.driveStep >= 1) { this._lineContactor(true); this.lsT = 0; this.relT = -1; this.Ib = 0; }
    else if (this.ls) {
      if (!allowed) this._lineContactor(false);
      else if (d < C.driveHold) { if (this.relT < 0) this.relT = 0; } // R1, R2 drop: the dampers back in, then LS out
      else this.relT = -1;
    }
    if (this.relT >= 0) { this.relT += dt; if (this.relT >= 2 * C.dampStep) { this._lineContactor(false); this.relT = -1; } }
    this.coastT = this.ls ? 0 : this.coastT + dt;

    let fDrive = 0, fElec = 0, I = 0;
    if (this.ls) {
      this.lsT += dt;
      const D = C.damping, Rd = this.relT >= 0 ? D[this.relT < C.dampStep ? 1 : 0] : this.lsT < C.dampStep ? D[0] : this.lsT < 2 * C.dampStep ? D[1] : 0;
      const phi = field(this.p), Im = groupCurrent(voltage, speed, accR(this.p) + Rd, phi);
      I = 2 * Im;
      const set = this.Iset = this._setting(C.driveCurrent, Math.max(1, this.driveStep));
      // the limiting relay turns the accelerator on below the setting, back above it; the pilot motor
      // stops at 97 and the cross coasts on to 99, where the pedal no longer matters until it is back at 0
      if (this.p < 97 && this.relT < 0) {
        this.p = Math.max(1, Math.min(99, this.p + this._relay(I, set, 1, dt)));
        if (this.p >= 97) this.p = 99;
      }
      // MR interrupts the line here. A stalled motor's prospective current must not deliver
      // a whole frame of torque after that trip. Keep the breaking current for the contactor sound.
      if (I > C.maxRelay) { this.mr = true; this._lineContactor(false, I); I = 0; }
      else fDrive = tractive(Im, phi) * k * this.direction;
    } else if (this.brakeContactors) {
      // the brake loops: the relay holds the preparation current coasting (its coil CP; T3SU-24 § 4.2) and the step's
      // current braking (§ 4.3) by turning the accelerator, down for more current, up for less. After drive it stands
      // far above what the loops need, and they do not excite until it is back: the 2–3 s of coasting ČKD asks for,
      // and with the pedal already at step 5 LO drops meanwhile and the shoes come in at speed ([ckd03] p. 11).
      const bs = this.brakeStep, on = b >= C.brakeOff;
      const set = this.Iset = on && bs ? this._setting(C.brakeCurrent, bs) : C.prepCurrent;
      const closed = this.coastT >= C.loopDelay;
      let phi = loopField(this.p, !on);
      let Ieq = closed && directed ? loopCurrent(speed, this.p, phi) : 0;
      // At low resistance a single pilot-motor step changes the surge considerably. Resolve it
      // in ≤5 ms slices, keeping the ordinary calibrated step and the drive-only MR separate.
      const surge = closed && directed && Math.max(Ieq, this.Ib) > 2 * CHART;
      const steps = surge ? Math.max(1, Math.ceil(dt / 0.005)) : 1, h = dt / steps;
      const gain = surge ? -Math.expm1(-h / C.loopLag) : Math.min(1, h / C.loopLag);
      for (let j = 0; j < steps; j++) {
        if (j) {
          phi = loopField(this.p, !on);
          Ieq = loopCurrent(speed, this.p, phi);
        }
        if (closed) this.p = Math.max(C.pMin, Math.min(99, this.p + this._relay(Ieq, set, -1, h)));
        this.Ib = directed ? this.Ib + (Ieq - this.Ib) * gain : 0;
        this.peakBrakeA = Math.max(this.peakBrakeA, this.Ib);
      }
      I = -this.Ib;
      fElec = braking(this.Ib, phi) * k;
    } else {
      this.Ib = this.Iset = 0;
    }

    // LO: its voltage coil (BK8) holds it up to brake step 4; from step 5 (and parked) only the brake
    // current does. Down, the shoe brakes apply fully; the pedal back at 0 lifts it (partly released),
    // the drive pedal (M1 → BR1) releases them. BR1 also falls when braking on step 3+ reaches position 2.
    if (b >= C.loAngle && !this.ls && this.Ib < C.loCurrent) this.loT += dt; else this.loT = 0;
    if (this.loT > C.loDelay) this.lo = false;
    if (b < C.brakeOff) this.lo = true;
    if (!this.control || rescue || !this.lo) this.shoe = 2;
    else if (this.ls) this.shoe = 0;
    else if (this.shoe === 2) this.shoe = 1;
    if (!this.ls && b >= C.br1Angle && this.p < 3) this.shoe = Math.max(this.shoe, 1); // (ZR10, closed at 3–99: T3SU-24 p. 14)
    const shoeT = C.shoeForce[this.shoe] * k;
    // (the springs apply in ≈0.3 s, the magnets release in ≈0.5 s [assumed]: slower, the fade left 1–2 m of
    // weak braking at 3.5–5 km/h and the autopilot overran stops, #241's check)
    // (the same 0.3 s partly or fully: stage 1 came in at 5 m/s³ otherwise)
    this.shoeF += Math.max(-60000 * k * dt, Math.min(((C.shoeForce[this.shoe] * k) / 0.3) * dt, shoeT - this.shoeF));

    // the tractive force builds with the motors' inductance (≈0.15 s)
    if (!directed) this.drive = 0;
    this.drive += (fDrive - this.drive) * Math.min(1, dt / 0.15);
    const track = (this.control && rescue) || b >= C.trackAngles[1] ? 2 : b >= C.trackAngles[0] ? 1 : 0;

    // the 24 V side: the shoe brakes' four release magnets, 2.7 Ω each, in full through BR1 and through RČ partly (T3SU-05 p. 3),
    // are ≈38 A of a running car; control and lamps 8 A, the power contactors 3 A more [assumed: with the charge that
    // comes to the dynamo's 50 A, T3SU-15 p. 3]; the track brakes' magnets, 0.632 Ω
    const U = this.aux.U;
    const magnets = this.shoe === 0 ? (4 * U) / 2.7 : this.shoe === 1 ? (4 * U) / (2.7 * 3.3) : 0;
    const demand = (this.control ? 8 : 0) + (this.ls ? 3 : 0) + magnets + (track * 2 * U) / 0.632;
    this.aux.update(dt, this.mg.rpm, demand);
    this.mg.update(dt, this.control ? voltage : 0, this.aux.U * this.aux.dynamoA);

    this.tractionCurrent = this.ls ? Math.max(0, I) : 0;

    return {
      drive: this.drive, brake: fElec + this.shoeF, track: track * C.trackPull * trackMu(speed * 3.6) * k, trackOn: track > 0, trackPairs: track,
      current: I, line: this.ls ? I * k : 0, dissipated: fElec * speed, auxLine: this.mg.i * k,
    };
  }
}
