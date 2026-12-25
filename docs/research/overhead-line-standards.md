# The tram's overhead line: what the operators' standards ask

Read in full 2026-12-24 (#1531) from the private reference store, `raw/reference/overhead/docs/`. The files are not public
in this repository; everything here is paraphrased. Pages are PDF pages. The mast, arm and rope sizes the models use are in
`overhead-supports.md` (#1234); this note has the rules around them.

| Short name | Document | How far to trust it |
|---|---|---|
| **JDCT** | *JDCT standardy MR, TV, EOV a NSO*, DPP's section for the traction supply; Word file, no pages, no date in the text, so section names are cited | **Prague's own** requirements for new and rebuilt equipment; an annex of a public tender. What stands may be older |
| **KRSTC** | the same section's requirements for trolleybus lines, Word file, no pages | Prague, but trolleybuses: good for comparing |
| **Olomouc** | DPMO's standards, valid from 31 July 2020, 172 p. (body p. 1–86, annexes from p. 87) | **analogue**: another Czech city, same voltage and gauge, many of the same makers |
| **Plzeň** | technical report on the overhead line of the depot Slovany, stage DPS, November 2019, 12 p. | **analogue**, a depot. Earlier notes called it DPP's: it is not (p. 1–4) |
| **Elzel** | the builder's page on Klárov – Štefánikův most, its parts list for city transport, its railway leaflet (8 p.) | press and maker's sheet; the first is about Prague |

No national standard is among them. JDCT and Olomouc both lean on ČSN 33 3516 (rail bonding, protection) and Olomouc on
ČSN 28 0318 (clearances); neither is in this folder.

"Measured" below means read off a to-scale drawing by its 1.435 m gauge, about ±0.1 m. The drawings are samples, not rules.

## Voltage and substations

**Prague**

- The tram system is 660 V DC and runs at 600 V (JDCT, *Trakční trolejové vedení*, supply system).
- A traction transformer of 1,650 or 2,500 kVA gives 520 V AC to a 6- or 12-pulse diode rectifier of 3,000 or 2,250 A,
  which takes three times its current for a minute (JDCT 1).
- 660 V reads as the voltage without load. The trolleybus document calls its own system voltage, 825 V, the no-load one;
  it has 650 V AC behind it, and 520 × 825 / 650 = 660. (Our inference; [k-report](forums/k-report.md) agrees.)
- A feeder's high-speed breaker is rated 2,600 A and can be set to trip between 2 and 8 kA; it has a test of the line's
  resistance. A feeder splits into up to four cables (JDCT 1).
- The dispatcher switches feeders remotely, and also the motor disconnectors of single feeding points and insulators, so
  a neighbour substation can take over a section. The signals include one for such an "extended section" (JDCT 3, 4).
- A trolleybus feeder there stands about 2,400 A for an hour and 4,100 A for a minute (KRSTC). The tram text has no such row.

**Analogues.** Olomouc: 660 V at no load, plus in the wire, minus in the rail, 600 V in operation (p. 15). Its six
substations feed separate areas that meet at section insulators (p. 140–143).

## Cables

| Cable | Resistance | Current in air | Source |
|---|---|---|---|
| aluminium 500 mm², feeders and returns | 0.061 Ω/km | 970 A | JDCT, *Kabelové rozvody* |
| copper 240 mm² | 0.075 Ω/km | 618 A | the same |
| copper 240 mm² in rubber, fine-stranded | 0.082 Ω/km | 796 A | the same |
| copper 120 mm² in rubber, jumpers on the line | 0.164 Ω/km | 538 A | Olomouc p. 39 |

- Return cables are metered in the substation to 500 A each (JDCT 1).
- Olomouc brings one to four parallel cables of 500 mm² to a feeding point, eight at one substation (p. 143).

## The wire

**Prague**

- Copper, 120 mm², held at a constant 100 N/mm², so 12 kN, by weights (JDCT, *Vodiče TV*). It is tensioned wherever that
  is possible and effective; in turning loops from one side only.
- **5.4 m over the rail at the support** (JDCT, *Výška TV*). By the usual parabola a wire of this mass and tension sags
  about 7 cm in a 25 m span, so the middle of a span is near 5.33 m (computed here, not stated).
- Klárov – Štefánikův most was rebuilt in 2006 this way: simple line, 120 mm², 2,720 m of wire, weights inside HEB masts
  on a 1:3 pulley block with a ratchet (Elzel, *Klárov*).

**Olomouc (analogue)**

- **Stagger: 0.3 m to each side of the track's axis** (p. 18). On the sample drawings the wire of each track is pulled
  about 0.25 m off the axis (measured, p. 145–147).
- Height at the hanger 5.3–5.7 m (p. 15). Limits (p. 18): over a road or in the street 4.8–6.0 m; on the tram's own bed at
  least 4.4 m; in an underpass at least 4.8 m; in a depot hall 4.3 m where old, 4.4 m where new.
- Wire 120 mm², 150 mm² on new lines; up to 12 kN (p. 15).
- Five kinds of line, each with its top speed and longest span (p. 17). For us: untensioned simple wire, 50 km/h and 25 m,
  for centres with many junctions; tensioned simple wire, 35 m at 50 km/h or 30 m at 70 km/h; with a messenger wire, 70 m
  at 80 km/h; depots, 20 m at 20 km/h.
- The slope of the wire at a change of height is defined (p. 8) but given no figure.

**Plzeň (analogue).** In the depot: 4.4 m at the hanger, untensioned, 98 N/mm² (p. 7); a rigid conductor in the hall
(p. 8); 5.5 m over the yard's roads (p. 11).

## Tensioning, anchors, change of wire

- Prague: a pulley block with square weights that run inside an HEB mast (JDCT, *Dopínání*).
- Olomouc: anchors stand at junctions, at the end of a section before a loop, and where the pull changes; each wire has its
  own (p. 18). Two sections overlap over two or three spans. In the outer spans the ending wire climbs to its anchor at
  1:40; the pantograph changes wires in the middle of the middle span (p. 18).
- Weights hang inside a round mast, outside it (in a basket in public places), or in an HEB. Tight places get a spring:
  8–12.5 kN, for a section of up to about 200 m (p. 19).
- A section tensioned at both ends needs a fixed point about its middle (p. 20).

## Masts and where they stand

**Prague (JDCT, *Podpěry*)**

- New masts are steel and octagonal; those that tension are HEB. 8.4 m over the ground, zinc-sprayed, with an anti-poster
  coat up to 2.5 m **in the mast's own colour**. They lean back at most 2 % of their height.
- **No spacing is given.** On rebuilt lines the places are found on a walk along the route and from the buried networks.
- The trolleybus version allows round and concrete masts too, 8.5 m high (KRSTC).

**Olomouc (analogue)**

- A new mast's edge is at least 0.5 m from the kerb (p. 25). Its foot has a 0.6 m sleeve, half of it over the ground; in
  open ground also a concrete collar 0.83 m across (p. 25, 165).
- Sample cross-sections, measured: a side mast 2.8 m from the nearer track's axis with a 7.8 m arm over both tracks
  (p. 145); a centre mast between tracks 4.5 m apart, arms 7.5 m tip to tip (p. 147). An arm reaches about 1.5 m past
  the axis of its far track.
- Arm 6.05 m over the rail, its stays fixed 2.0 m higher on a side mast and 1.5 m on a centre mast (measured, p. 145, 147).
- With a messenger wire a side mast has two arms, 1.5 m apart, and is 10–10.5 m tall (measured, p. 146).
- During works a three-step mast stands on two bolted concrete blocks, together 2 × 2 × 1.5 m and 15 t; its top is 8 m up
  (p. 170).
- A mast with weights inside cannot also carry a feeder's outlet (p. 157).

## Cross-spans

**Prague.** Stainless rope of 25 or 35 mm², clamped round the mast. The wire hangs by an extra insulating rope or by a side
holder (JDCT, *Nosná síť*).

**Olomouc (analogue)**

- Sample street with a mast on one side and a wall on the other (measured, p. 150): the rope starts 6.2–6.3 m up, comes
  down at about 1 in 9 and lies **0.3 m over the wires**. That is the height the maintainer settled for #1234.
- A wide street, 26 m from mast to wall: the rope starts 6.9 m up the mast and 7.6 m up the wall (measured, p. 152).
- **Across 34 m and three tracks there are two ropes** (measured, p. 153): the lower one level at 6 m, the upper one from
  8 m, joined by a hanger over each wire. A depot yard with five tracks has the same (p. 154).
- **At a section insulator the cables have a span of their own**, at least 0.5 m over the one that holds the wires; on an
  arm they run along the arm (p. 39, drawn on p. 151).
- Hangers (p. 22, 145–153): on the straight the V along the wire ("delta"), 2.6, 3.0 or 5.0 m long; in a curve a side
  holder, single or double, that pulls the wire outward; at junctions a rigid clamp on the rope.
- On the wall of a house people live in there is a damper against vibration, such as a piece of plastic rope (p. 27).

**Plzeň (analogue).** Two insulations in a row; the second at least 1.5 m from the mast (p. 11).

## Junctions

- Two wires crossing at less than 50° are joined by a bridging strip, from 50° to 90° by an adjustable cross. Every
  crossing also has a cable that joins the two wires (Olomouc p. 24).
- The wires of both tracks are joined by a cable every 300–500 m, and over points (Olomouc p. 39).
- None of the documents describes a contact in the wire that works points. Prague asks for radio (below).

## Section insulators and feeding points

- Prague: no distances, no section lengths, no list. Insulators and feeders have motor disconnectors (JDCT, *EOMP*).
- Olomouc has two types (p. 38). One with magnets joins the sections as a tram passes. One with three diodes stands between
  two substations' areas and never joins them. Olomouc's text has both passed under power; **Brno's, with the same table, has the
  magnet type passed without current** ([p. 33](overhead-line-brno-siemens.md#section-insulators)), and so has DPP's D 1/2
  (§ 49.23 and 49.27, p. 56): in Prague only the diode type, with its own sign, is passed under power.
- **An insulator that must be passed without current stands at least 20 m before a stop's post and from a junction's
  edge, and at least 35 m from a pedestrian crossing or points** (p. 38). So a tram is not asked to coast where it starts.
- The sign is on both sides (p. 38) and is the one we know from Prague: a green diamond with four white dots, two and two.
- Each insulator place has two surge arresters, a feeding point one, a line's end one; never more than 2 km apart (p. 24).
- Depot and stabling tracks behind an insulator have a green lamp that lights when the wire is dead (Olomouc p. 39, Plzeň
  p. 10).
- Olomouc's scheme has a feeding point in nearly every piece between two insulators, often about its middle, and also
  insulators inside one substation's area (p. 143, not to scale).

## Rails as the return

- Prague: the rails are cross-bonded at least every tenth joint or twentieth weld, at points and crossings and where return
  cables join, by at least 100 mm² of copper, 200 mm² at a return cable (JDCT, *Příčné propojky*).
- On open track the bonds go to a level crossing within about 30 m, and iron strips are kept out of stops (the same).

## Points: control and heating

**Prague (JDCT, *Zařízení elektrického ovládání a ohřevu výměn*)**

- Points are set by a **radio signal** and locked by **track circuits**. They are fed from the 660 V of the line only.
- What the driver sees stays the existing signalling; an extension may be proposed.
- The box has a defined, electrically separate **output to the traffic signals' controller**.
- Heating with a thermostat on **both facing and trailing** points, and on hand-worked ones whose design needs it.
- **Two electric points with no stop between them need an IRCOM device**, so that the driver can choose anew. (With a stop
  between, the choice is made there: our reading.)

**Olomouc (analogue)**

- Outputs to the traffic signals: the way set (left, straight, right), locked, occupied, and a further radio receiver far
  before the points (p. 49).
- Safety level SIL 2 is enough up to 15 km/h straight on and 5 km/h to the branch; faster needs SIL 3 (p. 49).
- Track circuits 2–20 m long, other kinds up to 100 m; loops 2–4 m (p. 51). At least two locking elements: one just before
  the blades, one between the machine and the frog. How far ahead the first reaches depends on the trams' speed. Road
  vehicles must not lock the points (p. 52).
- The lock also takes hold as soon as a tram's radio signal is received (p. 52).
- Points must be built for at least: 15 km/h facing straight, 10 km/h facing into the branch, 15 km/h trailing from the
  branch, line speed trailing straight (p. 171). These are the least the design must bear, not a driver's limits. Prague's
  limits are D 1/2's ([rules-d1-2.md](prazsketramvaje/rules-d1-2.md)).
- The danger zone where a broken wire may fall is 3 m each side of the axis on the straight and 5 m under R 600 (p. 58–59).

## Corrections to earlier notes

- The 1.5 m of the second insulation is Plzeň's, not DPP's (`overhead-supports.md`, `insulatorAt`; the store's
  `overhead/findings.md`): an analogue, tag A.
- JDCT's text carries no date. The 2018 of earlier notes is the file's metadata at best.
- Elektroline's three saved catalogue pages hold menus only. The values cited from its catalogue (arm rods, side holders,
  weights) cannot be checked again in the store, except where Olomouc p. 88–139 repeats them.
- [signals.md](prazsketramvaje/signals.md) SIG-W5 took the diode insulator and the website's "insulator with magnets" for one
  thing. They are two (above). The row is corrected; the driver's rule does not change.
- DPP's anti-poster coat reaches 2.5 m and has the mast's colour. The black 0.52 m band of `overhead-supports.md` is
  something else; JDCT does not mention it.

## What it does not say

For Prague, none of these documents gives:

- the wire's stagger, or its slope where the height changes, or its least height under a bridge;
- the spacing of supports on the straight or in curves, or how far a mast stands from a track or a kerb;
- how long a tensioned section is, or where its fixed point and its anchors stand;
- the octagonal mast's diameters;
- the lengths of the supply sections, the distance between substations, or how many cables a feeding point has;
- how far an insulator stands from a stop, a signal or points, and which are of the diode type;
- where the radio receiver stands before points, how long the locking circuit is, how the IRCOM device is used;
- the 660 V system's tolerance, or the voltage at the far end of a section.
