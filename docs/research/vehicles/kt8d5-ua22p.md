# The KT8D5's equipment, UA22P: ČKD's manual (#1533)

Read in full on 24 December 2026: parts 01–33 and 24-00 to 24-28 of the manual and its ten diagrams (`raw/reference/ckd-kt8d5/`), about 460 pages.
**02 p. 9** is part 02, PDF page 9. This is the car as built, before the KT8D5R.N2P's rebuild
([prague-drives.md](prague-drives.md)). ČKD's own papers, trust A. **[D]** is worked out here. Its place among the types is in
[tram-types.md](../tram-types.md); pantograph, coupler and seats are in [tram-equipment.md](../tram-equipment.md).

## What it says about the T3's open questions

By likeness only: the same maker, the same contactor names (LO, BR1, BR2), a different control.

- **Two stages, on two ranges of steps** (02 p. 9). When the electric brake has run out, the mechanical brakes come in by themselves on steps 3 to 7:
  the **first stage** on 3 to 5, the **second, full one only on 6 and 7**, by relay LO. The pedal's contacts agree: the one that lets
  go of LO opens at 3.9 of 7 (diagram of the pedals). The T3's papers contradict themselves on "step 3 or 5" for the same reason
  ([t3su-tr37.md](t3su-tr37.md)).
- **How the first stage is made:** BR1 out, BR2 still feeding the magnets through a resistor; both out for the full brake (control diagram).
  No ohms and no force are given. The driver "must" press to the latch at every stop, since only there does the full brake hold (02 p. 9).
- **The shoes' force is not one number.** The LA20's rod pulls 657 N with new or worn linings and 810 in between (04 p. 6), 23 % more. An actuator
  takes about 1 s to release (02 p. 23).

## Driving

| drive step | 1 | 2 | 3 | 4 | 5 | 6 | 7 | where |
|---|---|---|---|---|---|---|---|---|
| Current of a motor group, A | 60 | 105 | 150 | 195 | 240 | 285 | 330 | 02 p. 6 |
| Braking, 0.855 of it [D] | 51 | 90 | 128 | 167 | 205 | 244 | 282 | 02 p. 8 |

- The current **jumps to 60 A and then climbs 250 A/s** (02 pp. 6, 8): full traction in 1.1 s, full brake in 0.9 [D]. Down is at once.
- **The regulator's own papers give less.** Its set-points of 1.42 to 6.00 V driving and 1.06 to 4.50 V braking (24-15 p. 6) are 71 to 300 A and 53 to 225 at its 50 A
  a volt [D], which is what the chopper is rated for (25 p. 4). The scale is the current sensor's too: 400 A are 8 V (31 p. 3; 24-28 p. 26). It climbs 3 V/s, about 150 A/s, from 40 A (24-16 pp. 4, 6). Part 02 calls its table "informative".
  A model should take the regulator's numbers and the chopper's limit.
- One stage of field weakening, from step 3. On steps 1 and 2 the car never reaches its top speed (02 p. 6).
- Pedal let go: the choppers stop and no current flows; a charged capacitor kicks the fields at the next braking (02 pp. 7–8).
- All seven brake steps lie before the latch, at 5.2 of the travel. The middle bogies' track brakes come at 5.8, the end ones, with the bell, at
  6.45 (diagram; 02 p. 10).
- The mechanical brakes let go **on the drive pedal, and only with voltage in the wire** (02 p. 5).
- Motor TE 023: 45 kW at 175 A, 300 V and 1,720 rpm; 24 kW at 100 A and 3,910 rpm on 55 % field; 4,350 rpm at most (03 pp. 2–3). Read off its curve: 311 Nm
  at 200 A, 417 at 250, best efficiency about 89 % (03 p. 13). Gear 7.36 (02 p. 6).
- Track brakes 60 kN each, 24 V and 38 A, 12 mm over the rail (05 p. 1). The T3's is the FC 32.
- Brake resistor 5 Ω for each two motors (26 p. 1). Nothing goes back to the wire (diagram).

## Slip and slide

Every axle has a speed sensor, and all are compared (02 p. 13).
- **Slip at a start:** that bogie's current drops at once to about 70 A and climbs back at a set slope. After several the demand is lowered for both.
- **Slide:** the same with the brake current. A series of slides brings the middle track brakes, sand, and a lower limit for LO (02 pp. 13–14).
- **All wheels locked by the shoes** on a very slippery rail: the control cannot help. The driver frees them with a short press of the drive pedal, or the
  wheels get flats (02 p. 14). This is ČKD's own advice for the state a T3 driver is always in.
- Sand goes before bogies 1 and 3, by foot or with a series of slides, not with the track brakes (02 p. 12; diagram).

- **In the regulator:** the quick cut takes only the bogie concerned to about 40 A. A slow one lowers the demand while slips go on, with a time constant of 0.12 s, and gives it
  back with 1.2 s (24-20). The shoes' first stage waits until it is over (24-13; 24-20 p. 2). The driver's lamp is held for 0.33 s (24-22 p. 4).
- The first stage comes in when both choppers are fully on, told by their frequency falling under 8 or 10 Hz (24-13 p. 2; 24-28 p. 18).

## What the driver sees when something fails

| event | the car | where |
|---|---|---|
| No line voltage | the start is refused and the brakes stay on. The lamp comes late, so not over a section insulator; the saloon's 12 extra tubes last 30 s | 02 pp. 5, 16, 21 |
| Converter's voltage window | blocks under about 400 V and over 870–900 | 21 p. 5 |
| Over 750 A | line contactor out, red lamp; the control button closes it | 06 p. 4; 02 p. 22 |
| Over about 500 A in a bogie (580 and 590 in the regulator's parts) | red lamp until control is switched off | 02 p. 23; 24-28 p. 19; 24-11 p. 1 |
| Battery under 20 V or over 30 | the regulator stops, no traction or electric brake for a second or more | 24-18 pp. 2–3 |
| Brake resistor at about 500 °C | next start blocked | 02 p. 23 |
| Door not closed | start blocked; it does not brake | diagram |
| Speed sensor lost | slip lamp stays on; sand and the middle track brakes all through braking | 02 p. 32 |
| A bogie out | on without passengers; with more than two out the car does not start | 02 p. 31 |
| Both converters out | short starts, much coasting, short braking: nothing cools the choppers | 02 p. 33 |
| Set parts | rescue brake with the bell on the torn-off cars | 02 p. 11 |

The rescue brake (one press, the driver may leave the cab) switches the electric brake off and puts on all track brakes and the full
mechanical brakes; the bell rings until reset (02 pp. 10–11).

## Doors and lights

- Closing: hold the button for light and sound, the doors stay open; **let go and they close** (02 p. 15). The same order as Budapest's notes.
- Saloon heat comes from the brake resistors by fans on the roof (02 p. 18). Cab heater 6 kW (09 p. 1).
- Points lever: "without current" cuts everything but the converters, "with current" adds a 7.7 Ω resistor, 78 A at 600 V [D] (02 p. 27; 33 p. 3).

## For its sound

The chopper runs at 0–400 Hz, 200 for long in driving and 100 in braking (25 p. 4); the static converter at 400 Hz (21 p. 2). The bell is a
motor of 3,000 rpm throwing a hammer (08 p. 1). No clock sets the chopper's pitch: it follows from the band of 40 A driving and 54 braking and the choke, with a ceiling at 550 Hz
(24-09 p. 4; 24-28 p. 17). The pitch falls to nothing as the chopper stays on for good.

## Not in it

Masses, dimensions, wheel diameter, accelerations and decelerations, resistance, the speed at which the electric brake ends, door times.
Papers disagree on: weakening from 135 or 150 A (both 02 p. 6), pre-charging resistor 0.55 or 1 Ω, door resistor 4 or 6 Ω, working
height of the KE 23/29 430–2,630 mm in the data table and 430–2,830 in the drawing, which the 2,400 mm stroke supports (27 pp. 1, 2, 6).
