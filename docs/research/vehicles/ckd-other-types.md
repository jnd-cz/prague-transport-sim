# ČKD's other papers: K2, T3M SU and T6B5, T2, drawings, patents (#1533)

Read on 24 December 2026 from `raw/reference/ckd/`, `patents/` and `books/linert-1975-dopravni-prostredky.pdf`. How much of each is in the
[ledger](../sources-read/vehicles.md). Pages are the file's. The K2's steps and the T3M SU's circuit stand in [tram-types.md](../tram-types.md);
the thyristor T3M that Prague ran in [tv1-tv3.md](../tv1-tv3.md). Here is what they leave out.

## K2 with UA 12 (1968): the T3's equipment with a third bogie

**What it says of the T3's shoe brakes.** The K2 has the same relays under the same names, and its manual tells in words what the T3's only draws:

- From brake step 3, once the accelerator has run back (contact ZR10), BR1 drops and a resistor of 6 Ω enters the magnets' circuit: the first stage (p. 157; p. 74).
- Relay LO has two coils. The pedal cuts one at step 4, the brake current holds the other. When both let go, BR2 drops and the shoes brake in full (p. 157).
  The pedal's drawing puts that contact at about 27 of 40°, later than step 4 (p. 128): the two do not agree. On the T3 it is step 5.
- LO lets go at 120 ± 5 A, tested falling from 150 (p. 97), as the T3's.
- The weak current only “partly weakens” the springs (p. 158, of the middle bogie's 4 Ω). **No newtons.**

| | K2 | page |
|---|---|---|
| Mass | 25.8 t empty (a digit is overtyped), 32.8 average, 37.2 full | 14 |
| Starting, braking, emergency | 1.1, 1.2, 2.5 m/s² | 14 |
| Speed | 65 km/h, 45 for long | 14 |
| Slope | 80 ‰; 63 ‰ with an empty car in tow | 14 |
| Speed held uphill, average load | about 48 km/h at 10 ‰, 42 at 20, 37 at 30, 33 at 50, 29 at 70 | 16, off a curve |
| Actuator LA13 | spring 1,360 N, pull at most 670 N; must release at 17.5 V | 37, 42 |
| Track brake KB37 | 49 kN each, 12 mm over the rail | 139 |
| Maximum relay | 750 ± 20 A | 118 |

- **The middle bogie** has no motors. Its spring brake works in two stages, from brake step 2 and in full with LO's pedal contact (pp. 158–159). The manual knows
  no disc brake; DPP's annex for car 7000 names one.
- **The strongest step, 540 A driving and 404 braking, is a button** held beside the pedal (pp. 154, 157).
- **The dead man's pedal** is held whenever the car works. Let go: shoes in full, track brakes, traction off, the bell (pp. 159–160). It can be let go once
  the brake pedal is latched.
- **Slip**: a relay puts the resistance back until the wheels hold (p. 160).
- **Points**: with current the button loads the line through resistors (pp. 161–162).

## T3M SU and T6B5 with UB 26P (1982, 1986)

The car the KT8D5's equipment grew from: seven steps, a chopper for each bogie.

- **The hand-over to the shoes** is the KT8D5's: first stage on brake steps 3–5, full only on 6 and 7, so the driver presses to the latch **at every stop** (p. 24).
- LO lets go at 60 ± 2 A in its test (p. 162), against 120 on the resistor cars.
- **What sets the hand-over is no speed.** The first stage comes when both choppers are fully on (they switch slower than 8 Hz), the step is 3 to 7 and no
  wheel slides, seen after 125–200 ms (pp. 259–262, 411). On steps 1 and 2 the regulator never calls the shoes.
- **Brake currents** a bogie on steps 1–7: 53, 82, 110, 139, 168, 196, 225 A; drive: 65, 100, 135, 170, 205, 240, 275 (pp. 273, 408, at 50 A a volt [D]). The description's factor
  of 0.855 (p. 24) would make 235 at the top; the regulator's own sheet has 0.818, the brake column written by hand. The KT8D5's is the same.
- **The current rises** at 250 A/s by the description (p. 22), at 3 V/s, 150 A/s [D], by the regulator's sheet (p. 278, the digit typed over); it falls to nothing in
  0.03 s. An emergency brake has no ramp. The KT8D5's papers disagree with themselves the same way.
- **Shoes let go in about 1 s**; the lamp for a stuck brake waits 3 s (p. 36).
- **Slip**: the bogie's current falls to about 70 A at once and climbs back; repeated slips lower both bogies (pp. 26–27). The set value falls in 0.12 s and comes back in 1.2
  (pp. 308–311). Sliding again and again puts the rear track brakes and the sand on (p. 27).
- Once the shoes are in, the slide protection is off: no lamp, no relief (pp. 351, 415). While it works, the shoes stay out (pp. 415–416). The lamp stays lit at least
  0.33 s (p. 338). The rear track brakes answer a slide in braking, never a slip in drive (p. 307).
- **All axles locked by the shoes**: the protection cannot see it. A short press of the drive pedal frees them (p. 28).
- **Emergency** by the pedal: first the rear bogie's track brakes, then the front's with the bell (pp. 25–26). After it the doors stay as they are.
- **With a bogie cut out** two motors drive and brake, no passengers. With a car cut out the shoes hit in full from step 6: slow on 1–5 (pp. 44–45).
- **The ammeter** shows both bogies' currents together, to 600 A (pp. 336–339).
- **A dip in the 24 V supply**, however short, blocks drive and electric brake for 1 s, then they come back alone (pp. 292–298).
- **From the rear desk** only drive steps 2–4 and brake steps 2, 4 and 6; a green button must be held, and letting it go is an emergency brake (p. 43).
- **Line voltage**: the relay holds down to 300 V and comes back at 480; the converter stops under 380–400 and over 870–900 (pp. 108–109, 118).
- **Converter lost**: after 30 s the chopper's fan stops and the car will not start (p. 46).
- Pantograph KE 28: 70 ± 10 N, 495 to 2,845 mm over its base (pp. 428–431).

## Dimensions off ČKD's drawings

`ckd/type-drawings/`, in millimetres; KT8D5N, T3RF and T6A5 read twice.

| | body | over couplers | end to bogie, between bogies | width | door openings | coupler over the rail |
|---|---|---|---|---|---|---|
| T3RF (Russia, 1,524 gauge) | 14,000 | 14,944 | 3,800, 6,400 | 2,500 | 1,200 middle, 1,080 end | 520 |
| T6A5 | 14,700 | 16,100 | 4,000, 6,700 | ~2,500 | ~1,230 all | ~545 and ~920 |
| T6B5, T7B5 | 15,300 | 16,400, 16,240 | 3,900, 7,500 | – | ~1,300; 1,400 and 1,200 | 525 |
| T5C5 | 14,700 | 15,640 | 4,000, 6,700 | – | ~1,300 | ~525 |
| T6A2 | 14,500 | 15,342 | 3,900, 6,700 | 2,180 | 1,160 and 860 | 485 |
| KT4Dt | 18,110 | 19,054 | 4,605, 8,900 | 2,180 | ~1,160, ~1,300 | 485 |
| KT8D5, KT8D5N | 30,300 | 31,240 | 3,900, 3 × 7,500 | 2,500 | 1,300; ends 950, N ~860 | 525, 545 |

- A thesis has the T6A5 at 15,640 over couplers (Hradil p. 66): folded ones, it seems.
- Wheelbase 1,900 and wheels 700 on all, 690 on the T5C5. Roof: T3RF 3,058, T6A5 ~3,160, KT8D5N ~3,170. Pantograph up to 6,100 over the rail.
- **The pantograph stands over the front bogie's centre** on the T3RF (3,800 behind the front) and T6A5 (4,000), over both end bogies on the KT8D5N.
- KT8D5N's floor: 925, 995 over the joints' bogies, 375 at the middle door, with steps between. Side windows 1,710 × 1,130.
- **The T2** (sales leaflet): body 14,000, over couplers 15,200, bogies 6,400 apart, 2,500 wide, 3,050 high, wheels 640; about 17.5 t, 4 × 44 kW, 65 km/h; 25 seats and
  75 standing with three doors, 36 and 64 with two.

## Linert 1975, a supplement to a Prague magazine

- **T3: at most 162 passengers**, T1 136 (p. 11). The game's `crush` 160 fits it; people were packed closer in that count than in the
  [trial of 2016](equipment.md#how-many-fit), which got 110 in.
- The T1 had a dead man's pedal (p. 4). Of the T3 the text says only that its parameters stayed “practically” the same: no proof for the T3, which has none.

## Three ČKD patents

None names a car or gives a value. DE 2115998 (1971) changes a chopper car from drive to brake with one contactor, and brakes without the wire. GB 1361301
(1972) switches the chopper off at the highest current it can still break, also at low voltage. DE 2506649 (1975) staggers two choppers. They explain why the
thyristor cars brake through a dead section; nothing more for the game.
