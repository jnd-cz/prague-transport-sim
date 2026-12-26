# Prague's drives after the T3: what the Czech theses hold (#1533)

Read in full on 24 December 2026, `raw/reference/theses/`: Krupička 2017 (`krupicka-2017-zcu.pdf`, **Kr**, energy return in trams, with the
operator's data), Šihlovec 2017 (**Ši**), Freml 2019 (**Fr**, Plzeň's fleet), Hradil on Kotlářka's loop (**Hr**), Bartoš 2024
(**Ba**, Ostrava's line voltage), Skorus (**Sk**, a drivers' course for Brno), a slide deck on tram technology
(`technika_tramvaji_darkblue`, **Te**, unsourced) and VŠB's thesis on Ostrava (**Vs**). Pages are the PDF's. Trust: second hand, B at best. A
number is **M** only where the author measured it. Equipment by type is in [tram-types.md](../tram-types.md), the old TV1–TV3 drives in
[tv1-tv3.md](../tv1-tv3.md).

## The T3R.P's drive (TV14 Progress), for a later model

Kr pp. 34–37:

| | value |
|---|---|
| Pedals | 7 drive and 7 brake steps over about 35 pedal positions; a step is a **current**, held as long as wanted |
| Current, whole car | drive 120–500 A, brake 96–400 A |
| Field weakening | smooth, from step 5 |
| Pedal released | converters off, **no current in the motors**: it coasts, with no 40–50 A preparation as the T3 has |
| Electric brake | holds its current down to 2–4 km/h |
| Shoe brakes | not on steps 1–3; from 4 the currents fall 10 A under the demand and the shoes come in; 4–6 can still be let off; 6 and 7 hold in the second stage at 45–50 A |
| Line | brake chopper from 800 V; contactor out above 900 or under 550 V while braking, over 1,000 and under 400 V otherwise |
| Slip protection | gear-wheel sensors |

The shoe rule on steps 1–3 is read from a garbled passage headed by the shoe brake's control (p. 37); it can also be read as "no braking".

Other steps: TV3 on the KT8D5 and T6A5 has 7 drive steps of 60, 105, 150, 195, 240, 285 and 330 A a group, with the shoe brakes joining in two stages on
brake steps 3 to 7 (Kr pp. 25–26). TV8 on the first T3R rises at 300 A/s and falls at 1,500 (Kr p. 31).

**The T3 for comparison** (Kr p. 12): 220, 290, 360, 420, 480 A and, braking, 140, 170, 210, 350, 360. The 350 stands alone against
250 in the other sources and is most likely a misprint.

## Energy

- **Prague's own figures, kWh per car-km** (Kr p. 46): T3R.P 1.78, T3M2 2.61, T6A5 2.80, T3SU 3.04; long trains: two T3R.P 3.57, 14T 3.81,
  KT8D5R.N2P 4.12, 15T 4.12–4.24 (4.45 with air conditioning), two T6A5 5.13, two T3SU 6.08. The same thesis has 3.66 for "the T3 with TR 37" (p. 47).
- Mean of the fleet in 2016 2.97 kWh a vehicle-km (p. 57). Ostrava 1.75–2.03 (Vs p. 42).
- A hill, Hlubočepy to Geologická, 1,485 m and 89.5 m up in 114 s, T3R.P empty: 6.45–6.66 kWh, back down −2.46 if the line takes
  it (Kr pp. 57–63, calculated). Coasting into the stop saves about 0.5 kWh (p. 67).

These are what an energy counter in the game could be held against. #1488 found the game's T3 has none.

## Line voltage

- Ostrava, eleven days at five feeders, **M** (Ba pp. 31–41): idle 695–705 V, up to 785 V while a car brakes back, regeneration to 250 A.
  Busbar 660 V (p. 20).
- Plzeň 650 V nominal, 720 idle, 400 least (Fr p. 16). Sections are about 300 m (Te p. 2). The city mode's constant 600 V is under
  all of them.

## Running resistance

Krupička uses 14.54 N/kN for an empty T3R.P at 50 km/h, 11.1 half full at 43 and 10.7 empty at 32 (pp. 57–62), assumed means. Šihlovec takes the Russian
KTM-5's formula (p. 27). Neither is a measurement. [t3-manuals.md](../t3-manuals.md) holds the game against such figures.

## The driver's trade

- **Doors:** the signal "do not get on or off" is sound and light together, **at least 3 s, before the doors close** (Sk p. 32, a rule of the
  railway signal code). In the game the buzzer starts with the closing.
- **Points and crossings** (Sk p. 15): 10 km/h over a facing switch set for the branch, 15 set straight, 30 if it is secured; 15 over crossings in a
  curve, 30 in a straight; 5 over a pit and through gates. Brno's rules; Prague's are in `data/truth.json`.
- **Section insulators:** pantographs up, no current drawn, no energy fed back (Sk p. 32).
- **Gradients over 80 ‰:** up at the highest speed, down with the brakes let off between touches at 20–25 km/h (Te p. 38). A sign makes
  every train stop before a descent of 70 ‰ or more (Te p. 32).
- **Slide:** get the wheels turning again, brake with less force, sand (Sk p. 74). Slip at the start: start more gently.
- **Rail brake** only for an unexpected obstacle: the jolt at low speed injures people (Sk p. 59). 44 kN each (Te p. 14) or 5–7 t by type
  (Sk p. 58).
- **Rescue brake** lets the driver leave the cab before a head-on collision (Sk p. 59).
- **Maximum relay:** a lamp, and pressing it closes the contactor again (Sk p. 59); on the T3SU the drive pedal does it.
- **Power cut:** cars start one after another, with heating off (Sk p. 21). With the motor-generator out, a resistor car must not brake
  long: nothing cools the resistors (Sk p. 49).
- **Timetable:** 0 to +179 s is on time; leaving early is a fault (Te p. 37, and the PID standard in [equipment.md](equipment.md)).
- **Stopping at a signal:** 30 m from 30 km/h, 50 from 40 (Te p. 37), that is 1.2 m/s² [calc]. No source given.
- No Prague T3 has a dead man (Fr p. 35). Cars with a hand controller give a warning and about 3 s (Sk p. 64).

## Points and signals

A working contact on the wire sets the points by the current a car draws. A blocking contact lies about 15 m behind the points and
frees them at about 30 m (Te pp. 19–24). A tram calls its signal by contacts too; a lamp flashes 5 s before the clear one (Te p. 35; Sk p. 37).

## Curves and platforms

An R50 switch 15 km/h, an R100 turnout 25 (Hr p. 61). The design limit is 80 mm of missing cant, 0.52 m/s² sideways [calc]; the game's limit for
comfort is 1.0. Platforms are 35 m for one train; new edges 230–240 mm because of the T6A5's doors (Hr pp. 61–62).

## Masses and lengths

T3 16.0 t and 14,000 × 2,500 × 3,050 mm without couplers (Fr p. 36). T3R.P 16.25 t (Fr p. 45). Over couplers: T3R.P 15.104 m, T3R.PLF 16.200,
T6A5 15.640, KT8D5R.N2P 31.240; without couplers 14T 30.250 and 15T 31.400 (Hr p. 66). KT8D5R.N2P 38.5 t, eight TE 023 of 45 kW,
wheel radius 0.35 m, 1:7.36 (Ši p. 25). 15T: sixteen motors of 46.6 kW and 2,270 Nm (Kr p. 43).
