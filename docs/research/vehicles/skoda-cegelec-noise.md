# Škoda's trams, Cegelec's drives, and measured tram noise (#1533)

Read in full on 24 December 2026: `raw/reference/skoda/` (six sheets and catalogues), `cegelec/` (seven), `equipment/motors/` (seven). Makers'
sheets print labels and values in separate columns; they are paired by order. Pages are the PDF's. What each type is stands in
[tram-types.md](../tram-types.md). Here are the numbers, and what a sound model can be held against.

## Dimensions and power

| | 15T | 14T | 29T / 30T (Bratislava) | 52T |
|---|---|---|---|---|
| Length | 31,400 mm without couplers | 30,250 | 32,495 | "32 metres" |
| Width | 2,460 | 2,460 | 2,480 | – |
| Height over the rail | 3,600 without the pantograph | – | 3,560 | – |
| Entry over the rail | 320 (350–450 in another source) | 350 | 350 | – |
| Bogies | 4, all driven; pivots over the axles | 3, all driven, turning ±2° at most | 4, one a trailer | 4: the outer two swivel, the inner ones partly |
| Wheels | 666 mm ([equipment.md](equipment.md)) | 610 | – | – |
| Power | 16 × 45 kW, 60 km/h | 6 × 90 kW, 60 | 6 × 100 kW, 65 | – |
| Seats, standing at 4 a m² | 61, 119 | 69, "279" in all | 69, 138 (one-way) | 70 |
| Source | the maker's sheet p. 2; Čepák p. 20 | Vik p. 20; ZČU report p. 38 | sheet of 2014 p. 4 | catalogue p. 18 |

Vik gives 300 passengers for the 15T, against the maker's 180. **The 52T is not the 29T**; no sheet held gives its width, height or doors.

## Braking on the newer types

- 29T, 30T: electric first, the disc joins at low speed, down to a stand; the electric brake works without the wire; if it fails the discs take over (2014 sheet p. 4).
- Vik's textbook account has the electric brake lose its effect at about 4 km/h (p. 35); Škoda claims energy return down to a standstill (catalogue p. 8).
- 52T: a camera and lidar look for obstacles, warn, and can put the emergency brake on (catalogue pp. 7, 18).

## Cegelec

TV Progress, the T3R.P's drive: 2 × 180 kW driving and 2 × 250 braking, anti-slip, 40–43 % less energy than with resistors (leaflet pp. 1–2). Prague took 202 sets
for T3s in 2000–2004 and ordered 280 more (list to 2004 p. 1; annual report 2003 p. 5). One Prague T3 had the AC drive TV Europulse, modulated at
1,800 Hz (list p. 1; leaflet p. 2). The driver's side is in [prague-drives.md](prague-drives.md).

## Measured noise

| what | level | where |
|---|---|---|
| 15T passing, 0.5 m from its side | about 70 dB(A) at 5 km/h, 75 at 10, 83 at 20 | Čepák 2012 p. 42, **M** |
| … loudest part | the roof when slow, the bogies from 20 km/h | p. 43 |
| … tones | 1,600 Hz from the roof fans, 10 kHz from the wheel motors | his figures |
| Combino, two Solaris Tramino, bogies | 90–100 dB(A) at 20 km/h, 100–110 at 50 | Nowakowski 2019 pp. 3–4, **M** |
| … away from the bogies | 75–90 at 20, 75–95 at 50 | the same |
| Wheel in a curve, Tramino | 93 and 88 dB on a motor bogie, 76 on a trailer one | p. 7, **M** |
| Rolling noise | 500–5,000 Hz; more than the drive at 50 km/h, less at 20 | pp. 3, 9 |

Čepák's track had joints near the microphones and he calls it unsuitable (p. 51). The step to take from it: **about 5 dB between 5 and 10 km/h and 8
between 10 and 20**. For a T3 a textbook has one band only, 85–91 dB inside and
88 outside at 10–40 km/h, not said how measured ([Efremov p. 144](efremov-mechanics.md)).

## Motors

Dvořák 2014: a water-cooled 100 kW induction motor, 2,218 rpm, 178 A at 75 Hz (p. 4, **M**). The components catalogue gives ranges only.
