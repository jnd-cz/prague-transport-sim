# The T3SU's manuals and Ivanov's book: what they hold for the simulation (#1533)

Read page by page on 23 and 24 December 2026: ČKD's 30 T3SU files (parts 01–29, 01v, the schema) and Ivanov 1977 (122 PDF pages, two
printed ones each). This digest keeps the facts the simulation or a fault model can use that no other note holds. The rest is where it was:

- the pedals, the accelerator, its circuit and equations: [t3-accelerator.md](../prazsketramvaje/t3-accelerator.md);
- each number against today's code: [t3-manuals.md](../t3-manuals.md);
- the desk: [t3-cab.md](../prazsketramvaje/t3-cab.md); doors, wheels, pantograph as objects: [tram-equipment.md](../tram-equipment.md).

**24 p. 16** is ČKD part 24, PDF page 16. **Iv p. 98** is Ivanov's PDF page. **[D]** is worked out here, with the basis. Ivanov's car is
the Soviet T-3 (safety pedal, 17.0 t, 1,524 mm gauge), with the same motors, accelerator and relay.

## The shoe brakes' three states, in numbers

One circuit decides three things the driver feels: whether the car stands on a slope with the pedal released, how a stop on a low step
ends, and how hard the end of a stop is.

- **Four actuators in parallel on 24 V**, fuse 40 A (24 p. 15; schema). A spring brakes, the current releases. Each coil is 2.7 Ω, so
  8.9 A cold at 24 V (05 p. 3) and about 36–40 A for the car (03 p. 13).
- **BR1 closed**: full voltage, shoes off. **Only BR2 closed**: the coils are fed through the common resistor RČ, "partly released", the
  first stage. **Both open**: the springs brake fully (24 pp. 15–16).
- **RČ** is two resistors in parallel, 8 Ω each in the list (02 p. 6) and 9 Ω in the drawing (02 p. 12): 4 or 4.5 Ω together.
- **What the first stage leaves.** ČKD's papers do not say. Three things bound it:
  - *Current [D].* With four coils in parallel (0.675 Ω) behind 4–4.5 Ω each coil gets 1.2–1.3 A, about 14 % of the full current. An
    actuator is only sure to pull in at 17.5 V (05 p. 7), about 6.5 A. A magnet's pull goes roughly with the square of its current, so on
    a braked car the first stage takes off only a few per cent of the springs' force.
  - *From the released state* the armature is in and its gap closed, where a small current holds far more. No paper gives that pull.
  - *The sister car.* On ČKD's T5C5, which has the same spring brake, two relays and a resistor, the resistor is **chosen to leave about
    50 %** of the brake (BKV's T5C5 notes pp. 58, 66: [t5c5-budapest.md](t5c5-budapest.md)). On the later T5C5K2 the coils get half the
    voltage in that stage (p. 62). The T3's get a seventh, so its first stage should be the harder one.
  - *The K2*, with the same relays and a like resistor (6 Ω), says only that a weak current “partly weakens” the springs
    ([UA 12 pp. 157–158](ckd-other-types.md)).

  So half of the full force is the documented lower figure and nearly the whole of it the upper bound. A third (9.2 of 27.6 kN, as
  `src/tr37.js` had it) is under both. It has 13 kN since #1488, [measured on 7269](../t3-ride-2026-12-24.md), just under the half. Ivanov's rule that a car on a slope must neither start nor roll back with the pedal released
  (Iv p. 98) fits either.
- **Mechanics.** Rod force 540 N at most and 450 N at the mark "braked" (05 pp. 3, 8), spring 1,320 N (05 p. 3), stroke at least 18 mm
  (05 p. 10), drum 280 mm, lining 11 mm new and 5 worn (05 pp. 1, 5). No document gives the friction, the torque or a time.

### From which step the shoes finish a stop

| source | BK8 opens (LO then lives on the brake current alone) | BK9 opens (BR1 then needs the accelerator above position 3) |
|---|---|---|
| ČKD's contact program, 16 p. 6, revised 11/86 | about 19°, past step 4 (18°) | about 9°, past step 2 (7°) |
| ČKD's schema, revised 3/87 | the same place | the same place |
| Ivanov's shaft drawing, Iv p. 66 | about 19.5° | about 9° |
| Ivanov's contact table, Iv p. 120 | closed at 0–3, open from 4 | closed at 0–2, open from 3 |
| ČKD's text, 24 p. 15 | "third or higher step" | – |
| Ivanov's text, Iv p. 99 | position 3 | position 5 (the two look swapped) |

Four drawings and tables stand against two sentences, and the two contacts explain the sentences. On brake steps **3 and 4** the shoes do
come in by themselves, at the **first stage**: BK9 is open, so BR1 drops when the accelerator runs back under position 3 (ZR10, 24 p. 15).
On **step 5 and beyond** they come in fully when the current falls under 120 A. On steps 1 and 2 they stay off. The T5C5
does the same by its notes: nothing on step 1, half force on 2 to 4, full on 5. The K2's manual tells the T3's own sequence in words: first stage
from step 3, LO's coil cut at step 4 (UA 12 p. 157). `src/tr37.js` has both contacts at the right angles
(`br1Angle` 9.5, `loAngle` 20.5). The first stage's force (`shoeForce`) is measured on one car; whether that was the first stage is not certain.

## Traction and the relay

- **The limiting relay measures one motor group** (motors 3 and 4), half the car's current (19 p. 3; 24 p. 3; Iv p. 70). The ammeter's
  shunt is in one group too, but its scale is drawn for the whole car, so a fault in the other group does not show (Iv pp. 70, 84).
- **Settings in the workshop:** step 5 460–480 A by the relay's spring, step 1 by a resistor: 240 A at 26 V, 250 at 25, 260 at 24, 270 at
  23 (26 p. 4). Ivanov adjusts step 1 to 220–230 A and full drive to 460; reaching 500 A before the last step means switch off and look
  for the cause (Iv p. 114).
- **The start's first moment:** the field of motors 1 and 2 is shunted and both damping resistors are in, so the play in the shafts is
  taken up without a jerk (24 p. 7; Iv p. 94). First current about 200 A at 600 V (Iv p. 94).
- **Switching off** goes the other way: R1, then R2, then the line contactor, so the pull steps down before it ends (24 pp. 8–9; Iv p. 96).
- **LS comes in at 5° of the pedal and stays in to about 2°** (24 pp. 8–9).
- **Accelerator** 5 ±0.5 s from end to end (17 p. 5), but coasting it turns much slower (Iv p. 97).
- **The effort diagram** (01 p. 5) names no voltage, load or step. Its two curves fit a car of 30–35 t [D], more than the 28 t the other
  parts allow (03 p. 3).

## Protections and what the driver notices

| event | what the car does | how it ends | where |
|---|---|---|---|
| More than 750 A ±5 % | the line contactor opens; buzzer and the maximum relay's lamp | drive pedal back to 0 and press again; the reset button only on older cars | 20 pp. 1–4, 24 p. 9, schema; Iv p. 77 |
| No line voltage: gap, insulator, pantograph bounce | the motor-generator's current stops, the charging contactor drops, the line contactor opens, **the buzzer sounds**. The saloon's tubes go out | by itself when the voltage is back | 24 pp. 5, 21, schema; 28 p. 1; Iv pp. 80, 100–103 |
| Safety or passenger emergency button | traction off, all track brakes, shoes fully on, bell rings until reset | control switch to 2 and let go | 24 pp. 17, 21 |
| Electric brake fails | the shoes come in at once at full force if the pedal is on step 5 or deeper | the car stops much as usual but must be taken out of service | 03 p. 7; 24 p. 16 |
| Low battery | contactors need 17 V, the line contactor 13, the shoes 17.5 | the battery may be run down to 17 V, not below | 20 p. 4, 25 pp. 10–11, 05 p. 7; Iv p. 67 |
| Motor-generator failed | no traction: it cools the motors and the accelerator | empty car only, to the depot: its fuse out, "Mycí stroj" held all the way, full acceleration, few starts | 03 p. 14 |
| One motor group at fault in a coupled set | that car's direction contactors are cut out | drive on with the other car | 24 p. 24 |

Fuses at 24 V: shoe brakes 40 A, track brakes 60 A a bogie, control 20 A, pilot motor 15 A, each door 10 A, bell and buzzers 6 A
(schema; Iv pp. 78, 92). At 600 V: motor-generator 20 A, points 60 or 63 A, cab heater 10 A, saloon heating 10 and 6 A (schema; 24 p. 18).

## Doors, bell, lights

- The common door switch opens the doors only while at least one shoe brake is applied (schema, read from its contacts [D]; no text says
  it). The front door has its own switch without that condition.
- The passengers' bell buttons sound the driver's buzzer, and the buzzers at any open door (schema; 24 p. 21).
- The gong's motor throws a loose roller at the rim. At the rated 3,000 rpm that is up to 50 strokes a second [D from 14 p. 1], a ring
  rather than single strokes. The Soviet gong has two rollers (Iv p. 30).
- Stop lamps light from about 1° of the brake pedal, before the first step at 3° (16 p. 6). Two stronger ones light with the front track
  brakes or an emergency (24 p. 22, from 1987).

## The driver's rules not listed elsewhere

- Curves: enter coasting, start again half way on a low step, take a higher one just before the end (03 pp. 5–6).
- Full acceleration only on a clear street or a climb. To press hard, let go and press again is called wholly wrong: peaks of 480 A and
  jerks (03 p. 4). Smaller steps cut the peaks and cost more energy for the same time (03 p. 5).
- At least half of the way between stops without current (Iv p. 95 on).
- No pedal position holds a walking pace. The car goes on accelerating as long as the current is on (Iv p. 101).
- **Pushing or towing:** a full car takes an empty failed one up to 40 ‰, to 60 if it need not start above 40. Above 20 ‰ the failed car
  needs a working shoe or track brake. A full failed car: 10 ‰, or 30 if no start is needed above 10 (03 p. 13).
- Leaving the car: brake latched, direction to 0 and its handle out, control off, pantograph down, isolator and battery off (03 p. 8).
- The rear driving station starts and brakes on step 2 only (03 p. 15).

## Where the manuals disagree with themselves

- Step 1: 220 A ±5 % (03 p. 4) or 220–240 with 240 recommended (26 p. 4).
- BK8's step, above.
- 2.3 m/s² is the highest rescue deceleration in 01 p. 4 and the mean one in 26 p. 5.
- Field weakening to 55 % (04 p. 2, the rating) or 50 % (04 p. 14, the chart's label; Iv p. 54).
- RČ 8 or 9 Ω (02 pp. 6, 12).
- The door lamp: lit when the doors are closed (03 p. 9; 24 p. 20). On the Soviet car a lamp lights when one is open (Iv p. 103).

## What they do not say

Running resistance, adhesion, any amount of sand, brake forces or friction, how long the shoes take to come on, the pantograph's
speed, door times (Ivanov alone has 2–3 s, Iv p. 30), the bell's loudness. Part 03's section B18 and the speed tables it mentions are missing.
