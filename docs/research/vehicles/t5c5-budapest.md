# Budapest's T5C5, T5C5K and T5C5K2: BKV's drivers' notes (#1533)

Read in full on 24 December 2026: three textbooks for tram drivers, in Hungarian, in `raw/reference/bkv/`. **T** is the T5C5 (118 pages, the
resistor car with contactors), **K** the T5C5K (106 pages) and **K2** the T5C5K2 (2025, 130 pages), both with choppers. Pages are the PDF's.
They are the operator's own words on ČKD-built cars with the T3's bogies, spring brakes and track brakes. None gives a measurement. They
matter here for two things: they say outright what ČKD's T3 papers leave open, and they describe what a driver sees when something fails.

## What they settle or suggest for the T3

- **The shoe brake's first stage is about half force.** Two relays and a voltage-dividing resistor; the resistor is chosen so that the
  weakened magnet leaves about 50 % of the brake (T pp. 58, 66). It comes in on brake steps 2 to 4 once all resistors are out; step 5 gives
  the full force; step 1 none. Going back to 0 from step 5 leaves the car held, from 2 to 4 it releases (T p. 58). The T5C5K2 keeps
  both stages with BR1, BR2 and a series resistor that leaves the coils half their voltage: on steps 1 to 3 weakened, then full **after a
  short delay**, "for a softer stop"; from 4 full at once (K2 p. 62).
- **Where the electric brake ends:** 3–5 km/h (T p. 35), 5 km/h, but 8 km/h if the car had been going slowly and the motors never
  excited (K p. 79; K2 p. 62). A stop from a crawl is therefore on the shoes from the start. In the game the T3 hands over at 120 A
  whatever came before.
- **A safety relay for the electric brake:** under 180 A on any step but the first, the spring brake comes on by itself (T pp. 34, 67).
  The T3's LO relay does the same at 120 A.
- **The brake's delay** is cut by exciting the fields from the battery to 30 A, for 1.5 s at most (K2 p. 29).

## Steps

| | steps | where |
|---|---|---|
| T5C5 drive | T 50 A; S1–S4 100, 140, 180, 200 A in series; P 400 A parallel; Sh 540 A weakened | T pp. 54–55 |
| T5C5 brake | F1–F5 180, 200, 300, 400, 500 A; two emergency positions add one bogie's track brakes, then both | T pp. 57–59 |
| T5C5K, K2 drive | 70, 95, 135, 170, 205, 240, 275 A a motor | K p. 42; K2 p. 79 |
| T5C5K, K2 brake | 85, 135, 180, 220, 260 A a motor, the same in both emergency positions | K p. 42; K2 p. 60 |

Track brakes 68 kN each, two a bogie (K p. 80); the pedal takes one bogie, then both (T p. 70). Service braking 1.8 m/s² empty and 1.3
loaded, emergency 3.1 (K p. 9). Starting 1.8 and 1.3 (K pp. 8–9). Maximum relay 750 A (K2 p. 22), as the T3's.

## Slip, slide and sand

- The control compares motor and wheel speeds and acts **only on the car that slips** (T p. 61). Spinning: half the current. Sliding: the
  brake current down to the minimum of 180 A, sand, and one bogie's track brakes, because the stop gets longer.
- It **cannot see all wheels sliding alike**. The driver must (T p. 61; K2 p. 82).
- Four boxes a car, by gravity through a gate held by a magnet; always two outlets work, ahead of axle 1 and 3 (or 4 and 2) (T p. 85). A
  chopper makes the sand come in bursts even with the pedal held. Boxes are heated (T p. 12).

The T3 has none of the protection. Its driver is always in the case the notes call undetectable.

## Doors

- **Signal first.** Closing starts after the horn and orange lamps have run 3 s (T p. 92, the rebuilt cars; K p. 31) or 2 s after the button is let
  go (K2 p. 54). Holding the button delays the closing.
- The plain T5C5 has no link between doors and traction: it starts with doors open (T p. 89).
- A blocked door opens and tries again, three times in all, then waits for the driver (T p. 92; K2 p. 51).

## Line, points, faults

- **Dead section:** the line contactor drops under 350 V and traction is refused (K2 p. 23). The driver goes to 0 early and coasts through,
  with the button that stops the car feeding back (K2 p. 87). A car stopped under an insulator releases its brakes only in emergency
  run and rolls out (K2 p. 86).
- **Points:** the button makes the car draw at least 130 A (K p. 53), on the K2 for 10 s at most (p. 92). Heating and the converter drop out meanwhile
  (T p. 81).
- **Reverser:** 4–6 s to turn (T p. 26), only standing.
- **Converter lost:** the magnets hold the spring brakes off for 20–30 minutes, then the car stays braked (K2 p. 34).
- **A motor fault** shows as a slip lamp that keeps coming on, in drive and brake (K2 p. 81–82).
- **Ice on the wire:** two pantographs, the front one dead and scraping, the rear one feeding; sparks (T p. 41–43).
- **A standing pantograph** may carry 60 A, a moving one 750 A (K p. 66).
- Coupling: the driver brings the car to 1–2 m, then small movements at 2–3 km/h guided from the ground (T p. 115).

## Dimensions

Length over couplers 15,640 mm, body 14,700, width 2,500, height 3,140 (T p. 9); bogie centres 6,700, floor 900 (K p. 8). 18.5 t, 25.57 t with
five people a square metre, 28 t at most (K p. 8). Tyres 690 mm new, 630 worn (K2 p. 12). 26 seats and 74 standing (T p. 9). K and K2 print
labels and values in separate columns; they are paired by order.
