# The T3's manuals against the simulation

Read 23 December 2026 for [#1488](https://github.com/jnd-cz/prague-transport-sim/issues/1488). The simulation's side is main at
1a2adb21, and its line numbers are that commit's. Nothing in the simulation was changed. On 24 December the rest of the vehicle sources
were read ([#1533](https://github.com/jnd-cz/prague-transport-sim/issues/1533), [ledger](sources-read/vehicles.md)): they settle one of the
three open questions, narrow the second and add [a table](#from-the-other-vehicle-sources-1533).

**Verdict.** The drive currents, the motor-generator, the interlocks and the order of the brakes follow the documents. The brake
pedal does not in three places: steps 1–4 brake too hard, the track brakes come in 3° too deep, and the first stage of the shoe
brakes is too weak to hold a full car on a steep street. The motor's curve is low at small currents and high in the weakened field.
Doors close without the warning the real circuit demands. Section insulators and a dead wire do not exist in the game, so the
driver's rules about them have nothing to act on.

The circuits and how they were modelled are in [t3-accelerator.md](prazsketramvaje/t3-accelerator.md), the driver's textbook in
[t3.md](prazsketramvaje/t3.md), other types in [tram-types.md](tram-types.md). Those files' "Game now" columns describe November's
game. This one is the comparison with today's.

## Which car, and what each document is worth for it

The game drives a **T3SUCS** with ČKD's resistor equipment **TR 37** (`src/tr37.js:2`, `src/tram.js:4`). The desk is drawn from car
6921, an older T3 with the same equipment. A menu option gives the early T3's wiring in neutral (`src/tr37.js:254`).

| key | document, under `raw/reference/` | car it describes | weight here |
|---|---|---|---|
| **01**–**28**, **schema** | `ckd-t3su/T3SU-01…` to `T3SU-28…`, `T3SU-schema.pdf`. ČKD, 1981–88, hand corrections to 1988 | T3SU for Czechoslovakia, the T3SUCS's own equipment | first |
| **DPP** | `DPP_ucebnice_T3.pdf`, Prague's textbook of 2009, pp. 4–8 | T3SUCS in Prague | first for the desk and the rules, and where Prague changed the car |
| **zr** | `dpp/…t3zr_20260201.pdf`, Prague's exam on the accelerator T3 | the same | first |
| **Iv** | `books/ivanov-1977-tramvajnye-vagony-t3.pdf` | Soviet T-3: 1,524 mm gauge, 17.0 t, 38 seats, a safety pedal | second: same motors, relay and accelerator. Its body, seats and safety pedal differ |
| **Ja** | `other/caletka-2007-t3-schema.pdf` p. 2, a table from Jansa 1987 | T3 | second: no conditions given |
| **Kr** | `theses/` Krupička 2017, with the operator's own energy calculation | T3R.P for the resistance, TR 37 for the currents | second |
| **Sk** | `theses/` Skorus, with Brno's driver training | T3 in Brno | third |
| **Ef**, **Hr** | `books/efremov-1970…`, Hrabko and Shevchuk 2015 | Soviet T-3 in general tables | third: no conditions given |
| T3M, T3R.P, T3R.PLF | `DPP_ucebnice_T3.pdf` pp. 9–21 | thyristor and transistor cars | not used for the T3SUCS |

Page numbers are the PDF's. Part 24 is one page ahead of its print from p. 12 on. An Ivanov PDF page holds two printed ones, given in
brackets. Every number below was read on the page image, or in the text of a PDF that has one.

Verdicts: **wrong**, the simulation should change. **Variant**, the document describes another car. **Unclear**, the documents
disagree or do not give the conditions. **Agrees**.

## The table

### Traction

| quantity | document | simulation | difference | verdict |
|---|---|---|---|---|
| Current by drive step | 220, 290, 360, 420 A ±5 %, 480 A at most (03 p. 4; Ja; Kr p. 12) | 220, 290, 360, 420, 480 A (`src/tr37.js:44`) | none | agrees |
| Step 1 at 26 V on the 24 V side | 220–240 A, 240 recommended; 250 at 25 V, 260 at 24, 270 at 23 (26 p. 4) | 220 A at 26 V, 10 A more a volt below (`src/tr37.js:44`, `:51`) | −20 A | unclear: 03 says 220. The slope is right, the base is the choice |
| Step 5 as set in the car | 460–480 A (26 p. 4) | 480 A (`src/tr37.js:44`) | at the top of the range | agrees |
| Peak current while starting | the setting ±5 %, 480 A at most (03 p. 4) | 230, 307, 389, 469, 537 A (measured, empty) | +5 to +12 % | unclear: the relay's lag, no recording of a real start's current |
| Acceleration by step, empty | about 0.6, 0.9, 1.2, 1.5, 1.8 m/s² (Ja) | 0.59, 0.88, 1.24, 1.58, 1.94 m/s² at most in a start (measured) | −2 to +8 % | agrees |
| Tractive effort, highest | 40 kN at the rim (01 p. 4) | 36.1 kN on step 5 (measured) | −10 % | unclear: 480 A through ČKD's own motor chart gives 36 kN |
| Tractive effort at speed | 32 kN at 30 km/h, 20 at 35.6, 12 at 42.4, 8 at 49, 4 at 63 (01 p. 5, diagram) | 30.7, 27.7, 21.9, 14.4, 7.1 kN (measured, 600 V) | up to 1.8 times more at 40–60 km/h | unclear: two T3SUCS rides gain 0.75–0.8 m/s² at 40–56 km/h, which the diagram cannot give |
| Tractive effort at a stand | 12 kN (01 p. 5) | 5.4 kN on the damping resistors, 10.6 after them (measured) | −12 % | agrees |
| Top speed, empty on the level | 65 km/h, on any step (01 p. 4; 03 p. 4) | 80.6 km/h, on step 1 as on step 5 (measured). 65 only caps the limits (`src/tram.js:27`) | +16 km/h | unclear: the maintainer accepts it from the rides |
| Motor torque, full field | 39 N·m at 50 A, 55 at 60, 90 at 80, 331 at 200, 445 at 250 (04 p. 14, chart) | 45 at 60 A, 72 at 80, 330 at 200, 466 at 250 (`src/tr37.js:99`) | −18 and −20 % at 60–80 A, +5 % at 250 | **wrong** below 100 A |
| Motor torque, weakened field | 210 N·m at 200 A, 287 at 250, 369 at 300, 460 at 350, 534 at 390 (04 p. 14) | 216, 307, 406, 511, 550 (`src/tr37.js:101`) | +3 to +11 % | **wrong** at 250–350 A |
| Motor speed, weakened field | 2,543 rpm at 200 A, 2,235 at 250, 2,035 at 300, 1,860 at 350 (04 p. 14) | 2,610, 2,300, 2,100, 1,910 (`src/tr37.js:100`) | +3 % | within the reading |
| Motor rating | 40 kW, 300 V, 150 A, 1,750 rpm, 4,200 at most, field 55 % (04 p. 2) | the chart's 150 A, 1,775 rpm, 216 N·m, weakest stage 55 % (`src/tr37.js:62`, `:97`) | none | agrees |
| Accelerator | 99 steps, 3.614 Ω, 480 A at most (17 p. 1); 1 to 99 in 5 ±0.5 s, the same back (17 p. 5) | 99, 3.614 Ω, 20 positions a second (`src/tr37.js:56`, `:58`) | none | agrees |
| Damping resistors, switch resistor | 1.05 + 3.5 Ω (02 p. 6) | 1.05 Ω (`src/tr37.js:60`), the button's circuit 5.5 Ω in all (`src/game.js:1256`) | 5.5 includes part of the accelerator | agrees |
| Pedal let up past position 97 | no effect until it is back at 0 (24 p. 12) | the same (`src/tr37.js:654`) | none | agrees |
| From a high step to a low one | allowed before coasting (03 p. 4); let go fully first, or the fingers spark and burn (Iv p. 95 (186), p. 98 (192)) | the relay turns the accelerator back, no harm done | none to 03 | agrees with ČKD; the documents disagree |

### Braking

| quantity | document | simulation | difference | verdict |
|---|---|---|---|---|
| Current by brake step | 140, 170, 210, 250 A, step 5 340–360 (Iv p. 70 and p. 97 (190); Ja; 26 p. 4 for step 5) | 160, 211, 262, 306, 350 A (`src/tr37.js:45`) | +14, +24, +25, +22, 0 % | **wrong** on steps 1–4 ([#1015](https://github.com/jnd-cz/prague-transport-sim/issues/1015), the fix is on its own branch) |
| Deceleration by brake step | 0.50, 0.61, 0.78, 0.95, 1.40 m/s² (Ja, with force ÷ deceleration = 23 t at every step) | 0.39, 0.68, 0.89, 1.08, 1.28 m/s² (measured, empty, 25 km/h) | −22 to +14 % | unclear: the table's mass is not an empty car's, and its force a current is above ČKD's chart |
| Pedal in the parking position, from 30–50 km/h, dry, level | mean 1.2 m/s² (26 p. 5) | 1.17–1.22 m/s² (measured) | none | agrees |
| Highest deceleration of the electric brake | 1.8 m/s² (01 p. 4; Iv p. 5 (7)) | 1.58 m/s² on step 5, with the shoes at the end (measured) | −12 % | unclear: 01 gives a maximum with no step or load |
| Pedal on the floor | mean 2.3 m/s² (26 p. 5; Iv p. 5 (7)) | 2.56–2.79 m/s² (measured, empty) | +11 to +21 % | unclear: a measured T3 gave 2.65–2.85 (`src/tr37.js:79`), which the model follows |
| Rescue brake (track and shoes) | mean 2.3 m/s² (26 p. 5); 2.3 at most (01 p. 4) | 3.25–3.53 m/s² (measured, empty) | +41 to +53 % | **wrong**: the shoes' full force comes on top of track brakes that already make 2.6 with the electric brake |
| First track brake, the rear bogie | pedal at 34° (16 p. 6; Iv p. 66) | 37° (`src/tr37.js:33`) | +3° | **wrong** |
| Both track brakes | pedal at 37° (16 p. 6; about 36°, Iv p. 66) | 39.5° (`src/tr37.js:33`) | +2.5° | **wrong** |
| Brake steps and parking latch | 3, 7, 12, 18, 23°, latch 27°, end 40° (16 p. 6) | the same (`src/tr37.js:29`, `:31`, `:32`) | none | agrees |
| Track brake magnet | 60 kN +0 −10 %, two a bogie, 12 mm clear (22 p. 1) | 120 kN a pair, 12 mm (`src/tr37.js:83`, `src/tram.js:17`) | at the top of the tolerance | agrees |
| Electric brake hands over | below 120 A ±5 %, about 4 km/h (24 p. 16); 5–3 km/h (DPP p. 5) | 120 A (`src/tr37.js:53`), 4.0 km/h (measured) | none | agrees |
| … from which brake step | the 3rd (24 p. 15) or past the 4th (16 p. 6; schema) | past the 4th, 20.5°, and the first stage from the 3rd (`src/tr37.js:37`, `:38`, `:688`) | none | agrees (settled in #1533: [both are right](vehicles/t3su-tr37.md#from-which-step-the-shoes-finish-a-stop), for two stages) |
| Shoe brakes, full | must hold the fullest car on 90 ‰ (Iv p. 33 (63)), about 24–27 kN | 27.6 kN a car (`src/tr37.js:78`) | none | agrees |
| Shoe brakes, first stage | a car on a slope neither starts to move nor rolls back (Iv p. 98 (193)) | 13 kN (`src/tr37.js:78`), [measured on 7269](t3-ride-2026-12-24.md) while rolling. With the running resistance an empty car rolls from 87 ‰, a full one (160 people) from 50 ‰ | a full car on 80 ‰ needs about 20 kN | **short on the steepest slopes with a load**: an empty car on 90 ‰, the steepest a T3 is built for (03 p. 3), needs about 14 kN, one with 160 people about 16 on 60 ‰ and 24 on 90, before the running resistance (0.5–0.7 kN). Standing friction may be higher than the rolling shoes'. The T5C5's same circuit is set to about half the full brake, here 13.8 kN; the T3's weaker current leaves more |
| Full release of the shoes | only when the drive pedal closes M1 (24 p. 16; Iv p. 98) | the same (`src/tr37.js:700`) | none | agrees |
| Coasting current | 30–60 A (Iv p. 70); 40–90 A (zr Q2); about 50 (Kr p. 14) | 50 A (`src/tr37.js:46`) | none | agrees |
| Coasting deceleration from it | up to 0.137 m/s² (Iv p. 91 (178)) | 0.078 m/s² at 15 km/h, 0.141 at 55, with the running resistance (measured) | – | agrees |
| Straight from drive to brake | the electric brake drops out, the shoes come in early (DPP p. 4); coast 2–3 s first (03 p. 11) | the shoes come in at 41 km/h, at once (measured, drive to step 5 at 40 km/h). The autopilot coasts 2.5 s (`src/tr37.js:77`) | none | agrees |
| Brake pedal eased | not allowed: go to 0 and press again (Iv p. 98 (192)) | free, no consequence | – | not modelled |

### Mass, size, wheels, resistance

| quantity | document | simulation | difference | verdict |
|---|---|---|---|---|
| Empty mass | 16 t (DPP p. 4); 17.0 (Iv p. 5 (7)); 16.3 (Ef p. 15) | 16.0 t (`src/tram.js:22`) | none to DPP | agrees; the others are the Soviet car |
| Heaviest car | 28.0 t (03 p. 3); 30.5 t (Iv p. 5 (7)) | 27.5 t with 160 passengers of 72 kg (`src/tram.js:24`, `:26`) | −2 % | agrees |
| Passengers | 24 seated, 86 standing (DPP p. 4); 38 and 77 (Iv p. 5 (7)) | 110 (`src/tram.js:25`) | none | agrees; Iv is a variant |
| Length, width | 15.20 m over couplers, 2.50 m (DPP p. 4); 15.104 (Iv p. 5 (7)) | 15.2, 2.5 m (`src/tram.js:13`, `:14`) | none to DPP | agrees |
| Bogies | 6.4 m apart, wheelbase 1.9 m (Iv p. 5 (7)) | the same (`src/tram.js:16`, `:37`) | none | agrees |
| Wheel, gear | 700 mm, 7.43 (01 p. 4; schema; Iv p. 5 (7)); 7.36 in Brno (Sk p. 53) | 0.35 m, 7.43 (`src/tr37.js:73`, `:74`) | none | agrees |
| Running resistance, empty | 10.7 N/kN at 32 km/h, 14.5 at 50 (Kr pp. 59, 57: the operator's energy model, T3R.P, 17.33 t) | 7.8 and 11.8 N/kN (`src/tram.js:209`) | −27 and −19 % | unclear: another car's model, not a run-out test |
| Running resistance, half full | 9.3 N/kN at 32 km/h, 11.1 at 43 (Kr pp. 62, 60, 23.08 t) | 5.4 and 7.0 N/kN: the force does not grow with the load (`src/tram.js:209`) | −42 and −37 % | **wrong** in form: rolling resistance goes with the weight |
| Steepest street | 80 ‰, up to 90 ‰ for 800 m (03 p. 3) | 80 ‰: an empty car starts from step 2 up, a full one from step 3. 90 ‰: a car at 160 passengers from step 4 (measured) | – | agrees |

### Doors

| quantity | document | simulation | difference | verdict |
|---|---|---|---|---|
| Opening and closing | 2–3 s (Iv p. 30 (56)) | 2.0 and 3.0 s (`src/game.js:19`, `src/rideGame.js:77`) | none | agrees |
| Closing all doors | the warning button first, or the doors stay open (24 p. 20) | one press closes them; the buzzer starts with the movement (`src/game.js:1049`, `src/rideGame.js:932`) | no warning before | **wrong** |
| "Nevystupujte" button | buzzers at all doors as long as it is held (03 p. 10) | a tap that closes the doors (`src/panel.js:556`) | another function | **wrong** |
| Open door and traction | the door relay holds the line contactor out (24 p. 7) | the same (`src/tr37.js:636`) | none | agrees |
| Lamp for closed doors | red (24 p. 20); green (DPP p. 7) | green (`src/panel.js:789`) | none to DPP | agrees |

### Protections, fuses, the wire

| quantity | document | simulation | difference | verdict |
|---|---|---|---|---|
| Maximum relay | 750 A ±5 %, back with the drive pedal at 0 (20 pp. 1, 2; 24 p. 9) | 750 A, the same reset (`src/tr37.js:52`, `:620`) | no lamp or message | agrees |
| Safety button | needs the control on (DPP p. 5); to reset: control off, brake parked, control to 2 (Iv p. 100 (196)) | needs the switch at 1; a turn to 2 resets it (`src/tr37.js:239`, `:247`) | parking is not required | agrees |
| Dead man | none: the pedal gave way to a button in 1982 (schema, revision a) | an option, off by default (`src/game.js:1229`) | – | agrees |
| Traction without the motor-generator | none (24 p. 7; Iv p. 100 (197)) | the same (`src/tr37.js:635`), but the wire never fails | – | agrees |
| Section insulator | cross it coasting (03 p. 11); stopped on one: unpark, "Mycí stroj" and drive to free the shoes, and roll off if the slope allows (DPP p. 7) | no insulators; the button is dead (`src/panel.js:28`) | – | not modelled |
| Dead wire | stop, never go on down a slope (03 p. 11) | the voltage never falls below 400 V (`src/electric.js:19`) | – | not modelled |

### Sand, bell, lamps, heating, switches

| quantity | document | simulation | difference | verdict |
|---|---|---|---|---|
| Sanding | a hand lever only, before both wheels of the first axle; no slip protection (DPP p. 6) | the lever, and also by itself with the track brakes (`src/tram.js:174`) | sand the car does not give | **wrong** for a T3SUCS |
| Bell | a motor's roller on a gong, 7 W, 3,000 rpm (14 p. 1): rings while pressed | two strikes a press, held or not (`src/audio.js:889`, `src/input.js:99`) | – | **wrong** |
| Bell with the safety button | rings by itself (DPP p. 5; 03 p. 7) | once, two strikes (`src/input.js:77`) | – | **wrong** |
| Orange accelerator lamp | standing unparked; in drive below position 80; in braking at 3–80 (24 p. 22) | the same (`src/tr37.js:261`) | none | agrees |
| Brake lamps | bogie 1, bogie 2, the other car, each its own (24 p. 20) | all from one state (`src/panel.js:790`) | matters only for a fault | simplified |
| Stop lamps | from the first touch of the pedal, and parked (24 p. 22; DPP p. 7) | the same (`src/lamps.js:10`, `src/tr37.js:35`) | none | agrees |
| Dipped lights | with the control on (DPP p. 7) | the same (`src/lamps.js:11`) | none | agrees |
| Cab heater | 6 kW, 10 A, half on position 2 (12 p. 1; 24 p. 19) | 2 and 4 kW (`src/game.js:1255`, `src/rideGame.js:1207`) | −33 % | **wrong**, small |
| Switch button | at most 10 s (03 p. 10); drive off (24 p. 18); 5 km/h coasting (Iv p. 101 (198)) | drive off, accelerator at 30 or under (`src/tr37.js:264`); no time limit | held for ever without harm | not modelled |
| Motor-generator | 5 kW, 600 V, 13 A, 1,750 rpm (15 p. 2) | the same (`src/electric.js:90`) | none | agrees |
| Battery, regulator | 17 cells, 80 or 100 Ah (13 p. 1); 26 ±0.5 V (23 p. 1) | 17, 100 Ah, 26 V (`src/electric.js:103`) | none | agrees |
| Pantograph | 70 ±40 N, 740–3,040 mm above its feet (10 p. 1) | no force, always up | – | not modelled |

### The driver's rules

| rule | document | does the game enforce it? |
|---|---|---|
| Coast as much as possible; no short presses of the drive pedal that gain no speed | DPP p. 4 | no, and it does not measure it |
| Coast 2–3 s between braking and driving | 03 p. 11; DPP p. 4 | by the physics: the shoes come in at speed. No message says why |
| From the highest step, drop to a lower one before coasting | 03 p. 4 | no: letting go from step 5 costs nothing but the jerk |
| Steps 1–3 on the level, 300 A usually, 360 at most | 03 p. 4 | no |
| Climbs over 45 ‰ (typed as %): leave a gap, so the climb is made with the resistors out | 03 p. 4 | no: the resistors do not heat |
| Coast into curves and stops | 03 p. 5 | no |
| The track brake is for danger only | DPP p. 5 | the line game shows a message (`src/game.js:1864`), the city does not |
| Cross a switch contact coasting or braking, not driving | DPP p. 6; Iv p. 101 (199) | yes: drive current throws the switch (`src/game.js:1487`) |
| Heating off under a contact in winter | DPP p. 6; 03 p. 11 | yes (`src/game.js:1487`) |
| Doors closed before starting | DPP p. 4 | yes, by the door relay |
| Turn the tubes' polarity at each terminus | DPP p. 7; 03 p. 10 | no: the switch is dead (`src/panel.js:80`) |
| After switching the control off, turn the headlights off by hand | DPP p. 7 | yes for the high beam (`src/lamps.js:11`) |

## The ten that matter most for how the tram drives

Each is a line on [#733](https://github.com/jnd-cz/prague-transport-sim/issues/733).

1. **Brake steps 1–4** hold 160, 211, 262, 306 A for 140, 170, 210, 250 (#1015).
2. **The first shoe-brake stage** was 9.2 kN and let a car roll on a slope it should stand on. Now 13 kN, measured (#1488).
3. **The track brakes** come in at 37 and 39.5° for 34 and 37°.
4. **The motor's torque** is about 20 % low at 60–80 A a motor (brake steps 1 and 2 with the right currents) and 7–11 % high at
   250–350 A in the weakened field.
5. **The rescue brake** stops an empty car at 3.3–3.5 m/s² for ČKD's 2.3.
6. **Running resistance** does not grow with the load, and is a fifth to two fifths under the operator's own figure.
7. **Doors** close without the warning that the circuit demands first.
8. **Sand by itself** with the track brakes: a T3SUCS has only the lever.
9. **Section insulators**: nothing to coast across, nothing to get stuck on.
10. **The LO relay's step**: settled, the game is right. The shoes finish a stop from step 3 at their first stage and from step 5 in full.
    How such a stop on step 3 or 4 feels hangs on point 2.

## In the manuals, not in the game

- Section insulators and trolleybus crossings, a dead wire (03 p. 11, DPP p. 7), the buzzer that sounds without line voltage
  (Iv p. 101 (198)).
- The "Mycí stroj" button: freeing the shoes with no line voltage (DPP p. 7).
- Heat: of the accelerator's resistors at low speed and on climbs, of the switch resistor after 10 s (03 pp. 4, 10), the thermostat of
  the cab heater (12 p. 1).
- Fuses: 40 A for the shoe brakes, which brake the whole car when it blows, and 60 A for each bogie's track brakes (DPP p. 5). With
  the first blown the line contactor still closes, and the car starts very heavily (zr Q4, Q5).
- An electric brake that fails, with the shoes taking over at speed (03 p. 7).
- The burnt accelerator fingers from easing a pedal instead of going back to 0 (Iv p. 98 (192)).
- The rear driving station: start and brake on step 2, five controls (03 p. 15, DPP p. 8).
- Towing with "Havarijní pojezd" (DPP p. 8), one car of a set at fault, the brake lamp of the other car.
- The front door opened from outside by the driver who throws a switch by hand (24 p. 20): the game opens it from inside.
- The pantograph's hand rope (DPP p. 6), its force on the wire (10 p. 1).
- Saloon and emergency lighting, the tubes' polarity (DPP p. 7, 28 p. 1), wipers, mirror heating.
- The buzzer between coupled cars (03 p. 11).

## From the other vehicle sources (#1533)

What the sister types' manuals, the theses, the standards and the papers on adhesion add. Read on 24 December 2026; the simulation's side is main at
0347559b. A sister type proves nothing about the T3 by itself: it says how the same maker built the same thing.

| quantity | document | simulation | verdict |
|---|---|---|---|
| Shoe brakes in two stages by brake step | KT8D5: first stage on steps 3–5 of 7, full on 6 and 7 (part 02 p. 9). T5C5: half on 2–4 of 5, full on 5 (BKV notes p. 58). K2: first from step 3, full from 4 (UA 12 p. 157) | first stage on 3–4 of 5, full on 5 (`src/tr37.js:696`–`:702`) | agrees |
| Current in the shoe magnets at the first stage | 14 % of the full one: four coils of 2.7 Ω behind 4–4.5 Ω (02 pp. 6, 12; 05 p. 3) | 30 % (`src/tr37.js` `magnets`: 2.7 × 3.3 Ω a coil, no common resistor) | **wrong**, small: the battery's load only |
| Shoe brakes let go after | about 1 s (KT8D5 part 02 p. 23, LA20) | about 0.5 s, assumed (`src/tr37.js:707`) | unclear: another actuator |
| Rescue brake at a sister type | 3.1 m/s² emergency, with the electric brake (T5C5K p. 9) | T3 rescue 3.3–3.5, without it | supports the row above: too strong |
| Wheels locked by the shoes on a slippery rail | the driver frees them with a short press of the drive pedal, or gets flats (KT8D5 part 02 p. 14) | the drive pedal releases the shoes (`src/tr37.js:700`) | agrees; no guide tells the player |
| A sanded rail | only from about 7.5 g a metre; a tram's sander gives 13–17 g/s ([rail-adhesion.md § 6](rail-adhesion.md#6-what-the-full-reading-added-2026-12-24-1533)), so at 30 km/h about 2 g/m | the same gain at any speed (`src/tram.js` `sandedMu`) | **wrong** in form |
| How long sand helps | counted in wheels that pass, no source in seconds | 60 s (`src/tram.js` `SAND_LIFE`) | unclear: assumed |
| A damp rail (dew, first drops) | 0.05–0.07, lower than real rain's 0.17–0.2; a slide goes on after the torque is off (WILAC) | no such state | not modelled |
| On time | 0 to +179 s on the way, 0 to +59 s at the first stop; early is a fault (ROPID 2025 p. 9) | 5 s early allowed, one scale for every stop | differs |
| Closing the doors | sound and light at least 3 s before (Skorus p. 32); before and during (ROPID p. 11) | with the movement | **wrong**, as point 7 |
| How many fit a T3 | 110 at the most in a trial, 65 comfortable, 70 planned (occupancy trial 2016 p. 16); 110 normal and 153 at most, 162 at most (Ef p. 15; Linert 1975 p. 11) | capacity 110, crush 160 (`src/tram.js:25`, `:26`) | agrees with the books; people pack themselves less today |
| Noise | T-3: 85–91 dB inside, 88 outside at 10–40 km/h, not said how (Ef p. 144); gears 350–700 Hz, wheels 170–210 | never set against a level | a yardstick, no verdict |
| Saloon heat | 15–20 °C, or outside + 15, when it is under 8 °C outside (ROPID p. 14); 14 at least (Ef p. 165) | a penalty under 12 °C or over 27 | differs |

## How the simulation's numbers were measured

- **Measured** values are `src/tram.js` run by itself at 60 steps a second in a page, one car on dry level track at 600 V: starts on
  each step, stops from 30, 40 and 50 km/h, 15 s of starting up slopes. Mean deceleration is v² ÷ 2s, as in 26 p. 5.
- **What the first shoe stage holds** is worked out from its force and the running resistance, not driven: a car at the start of its
  route cannot roll back in the model.
- **Tractive effort** is `src/tr37.js`'s motor chart, resistances and field stages solved at a constant speed and 600 V.
- **Rides**: speeds from the GPX files of T3s in `raw/reference/rides/`, best windows, gradients not taken out. T3SUCS 7290 gains
  0.75 m/s² from 41 to 50 km/h, T3SUCS 7122 0.79 from 47 to 56.
- ČKD's effort diagram (01 p. 5) does not say its voltage, step or load. Its corner, 36.5 kN at 29 km/h, is 294 kW at the rim,
  more than 480 A × 600 V.

## Open

Two forums were read for these on the same day: [k-report](forums/k-report.md) ([second](forums/k-report-2.md) and [third round](forums/k-report-3.md), [other cities](forums/k-report-4-cities.md)) and [Tram-fórum](forums/tram-forum.md) ([second round](forums/tram-forum-2.md), [other types](forums/tram-forum-3-types.md), [signals and network](forums/tram-forum-4-network.md), [priority, 14T and 15T](forums/tram-forum-5-priority.md)). A workshop
technician there gives 220 A for drive step 1 and 140, 170, 210, 250, 340 A for the brake steps. The rest goes to k-report as a
[post](forums/post-t3-cs.md).
A phone's record of [a line 23 ride](t3-ride-2026-12-05.md) gives the coasting, the time from drive to brake and the end of a stop.
One of [T3SUCS 7269](t3-ride-2026-12-24.md) gives the shoe brakes' force, about 13 kN, and the usual brake levels, 209 and 292 A.

1. **Step 1 at 220 or 240 A: both occur.** 03 says 220, the test sheet 26 recommends 240 at 26 V. The electronic regulator that Prague's cars had by 2010
   is set to 220, 232, 244 or 256 A ([k-report, 2010](https://www.k-report.net/discus/archiv2010/48/24410-archiv-1.html#POST1703354)). Which setting is usual is not known.
   Ivanov has 200–230 and adjusts to 220–230 (pp. 70, 114); a book on the KT4SU reckons with 240 (Rozvodiuk 2017 p. 65).
2. **LO from step 3 or step 5: settled (#1533).** Both contacts were read on ČKD's two drawings and on Ivanov's drawing and table: LO's lets go
   past step 4, BR1's past step 2. So the shoes finish a stop on steps 3 and 4 at their **first stage** and from step 5 in full, as the two
   forum writers say ([Tram-fórum, 2011](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=141489#p141489),
   [k-report, 2025](https://www.k-report.net/discus/messages/48/4424.html#POST4711335)) and as ČKD says outright of the KT8D5
   (part 02 p. 9). The game does this. The evidence is in [t3su-tr37.md](vehicles/t3su-tr37.md#from-which-step-the-shoes-finish-a-stop).
   A former driver finished stops below the two highest steps, on which the shoes come in at full force at once
   ([k-report, 2010](https://www.k-report.net/discus/archiv2010/48/4424-archiv-12.html#POST1804235)).
3. **The first shoe stage in newtons: narrowed.** No document gives it for the T3. Not 9.2 kN: the T5C5's same circuit is set to about half
   the full brake (13.8 kN of our 27.6), and the T3's magnets get a seventh of the voltage where the later T5C5K2's get half, so more force stays. The demand that
   a car stands on it gives 16 kN or more. The rides give about 13 kN for T3SUCS 7269 and 17 for T2R 6003, with the shoes sliding. **The game has 13**
   (the maintainer, 25 December 2026): the type it drives.
