# The KT4, energy and newer drives: papers and books (#1533)

Read on 24 December 2026, `raw/reference/`: Lehtla 2006 (**Le**, a Tallinn thesis on a new drive for the KT4), four Vinnytsia books on the KT4SU
(Hrabko 2015 **Hb**, Mokin 2005 **Mo**, Rozvodiuk 2012 **R12** and 2017 **R17**) and an article, Brodawka 2001 (**Br**), CVAG 2025 (**CV**, driving a
T3D-M by computer in Chemnitz) and SIGNAL 1/1996 (**SI**). Pages are the PDF's. The measured stop, the motor's resistances and the friction of
the drum are in #1488's part of [t3-manuals.md](../t3-manuals.md). **M** is measured.

## How the old Tatra drives, from outside

- **T3D-M** (CV p. 20): 99 steps, two pedals. The pedal step sets how fast the car gains speed, not the speed it ends at.
- **It never rolls freely** (CV p. 21): with the drive pedal up the motors carry about 40 A. The speed traces a sawtooth. A computer that held a narrow
  speed band had to switch on and off all the time, which was hard on passengers and contacts. Le p. 89 says the same of the KT4.
- **Quick changes between steps, or from drive to brake, burn or weld the contacts** (CV p. 21), so pauses must be kept.
- A failed brake contactor (a missing screw) left the spring brakes on: the command showed, the car did not react; the crew
  heard it by the contactors' sound (CV pp. 28, 35).
- No slip control is possible with one accelerator for both bogies (Le p. 89). The bridge between two motors notices only one of them
  slipping, and only once it has begun (Le p. 45; Hb p. 27).
- **KT4SU**: accelerator OA22 with 101 positions (R12 p. 11), first drive step 240 A (R17 p. 65), about 30–60 A when coasting (Mo).
- A quarter of all faults were the accelerator's: 22 faults a car and year, 25 % accelerator, 27 % relays and contactors (Mo p. 12, **M**, 1998).

## The drum brake (KT4SU)

A spring applies it and a solenoid releases it, through seven joints with play that must be taken up before the lining touches (Hb p. 38). Rain, snow or
gearbox oil on the drum lowers its torque (Hb p. 29). A depot tests it by applying the brake and raising the drive current until the
car moves. It must hold on 90 ‰ (Hb p. 14). The electric brake works alone above, both between, the drum alone under about 5 km/h (Hb p. 30).

## Energy

| car | kWh/km | where |
|---|---|---|
| T3, equipment not said | 1.09 empty, 1.35 with 7.3 t on board | Br p. 3, **M** |
| KT4SU in service, Vinnytsia | 2.63 mean; 2.29–3.53 by month | R17 p. 10; Mo p. 40, **M** |

- KT4SU 40–43 kWh an hour in January and 32 in June: heating and winter cost 8–11 (R17 p. 21).
- **The driver:** the lightest foot 28.7 kWh an hour, the average 34.8, the heaviest 40.1 (R17 p. 11, **M**). Meters with a bonus saved 12.5 % (p. 20).
- With resistors the saving way is a short, strong start and long coasting, using the accelerator as little as possible; with a chopper it is
  a gentle start and steady speed (Le p. 48).
- A chopper with energy return saves 40–43 % (Br p. 1), Prague's own 45 % ([prague-drives.md](prague-drives.md)).

## Line voltage

600 V nominal, up to 720 while a car brakes back and 800 for a short time (Le pp. 30, 41). Vinnytsia is nominally 550 and often 640 (R17 p. 44). Many cars
starting at once pull a substation down; drivers space their starts by hand (Le p. 40; CV p. 13).

## New drives' numbers

- Alstom's chopper on a 105Na: 60–300 A driving and 50–250 braking a bogie, 250 A/s, 500–2,000 Hz (Br p. 2). Measured: over 1.4 m/s² to 30 km/h
  empty; all brakes together over 2.6 (Br p. 3, **M**).
- Tallinn: 100 A/s up to 240 A (Le p. 62). A slide cuts the brake current to a quarter (Le p. 102).
- The KT4D's 1.3 m/s² is called theoretical; in service about 1.0, since standing passengers hardly bear more (SI p. 2).

## Not read

Hrabko pp. 101–128 (annexes, read by #1488) and pp. 49–82 only searched (slip controllers in theory); Mokin pp. 47–128 searched (statistics of spare
parts); Rozvodiuk 2017 pp. 25–34 and 70–96 (a forecasting program, pantograph devices); Lehtla's references. Nothing in them bears on driving.
