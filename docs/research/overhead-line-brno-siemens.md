# The overhead line in Brno's standard and Siemens' catalogue (#1531)

What two documents say about tram overhead lines, for the build's supports (`tools/catenary.py`), the wire's height
(`src/wire.js`) and the models of #1234. **Neither is Prague's rule: every value here is an analogue** unless marked
*national*. Prague's and Olomouc's own standards are in a digest of their own, [overhead-line-standards.md](overhead-line-standards.md).

- **Brno**: DPMB's directive T07, annex 1, revision 6, issued 25 April 2022, in force 1 May 2022, 172 pages. An operator's
  binding technical conditions. The sample drawings (2019) and most of the parts are by Elektroline of Prague, which also
  supplies DPP, so its *parts* are a better analogue than its *rules*. Cited by the printed page ("Strana N / 172"), which
  is the PDF's page too.
- **Siemens**: *Product catalog Contact line equipment*, CL 2.0, 2021, 847 pages. A maker's catalogue: dimensions and
  loads are exact, advice is general. The printed page is the PDF page.

Both files are private in the store (`raw/reference/overhead/docs/`) and are paraphrased. **C** marks our own arithmetic,
**M** a length measured on a drawing by its stated dimensions.

## Voltage, wire, tension

- 600 V DC. In operation 400–720 V, up to 820 V while a vehicle recuperates (Brno p. 14).
- Tram wire: copper 120 mm², on climbs 150 mm². Trolleybus: 2 × 100 mm² (Brno p. 14).
- Tension 100 N/mm², so 12 kN on 120 mm²; at most a third of the wire's strength (Brno p. 14). Siemens gives the same:
  10 kN on 100 mm², 12 kN on 120 mm² (p. 11). DPP's tender annex has the same wire and tension.
- The wire, by section (Siemens p. 791): 100 mm² is 12.0 mm thick, 0.89 kg/m, 0.18 Ω/km; 120 mm² is 13.2 mm, 1.07 kg/m,
  0.15 Ω/km; 150 mm² is 14.8 mm, 1.33 kg/m, 0.12 Ω/km. All at 20 °C and unworn.
- **Sag at mid-span (C)**, 120 mm² at 12 kN: 0.07 m on 25 m, 0.13 m on 35 m. A plain wire looks straight between supports.
  An uncompensated wire is slacker in summer and tighter in winter; neither document gives figures.

## Types of line and the longest span

Brno p. 15 (checked by the place of each number on the page), Siemens p. 10–11.

| Line | Speed | Wire kept tight by weights | Longest span |
|---|---|---|---|
| plain wire, town centre, many junctions | 50 km/h | no | **25 m** (Siemens 25 m) |
| plain wire, faster streets and own track | 50 km/h | yes | **35 m** (Siemens 35 m) |
| plain wire, over 50 km/h | 70 km/h | yes | 30 m |
| catenary with a messenger wire, own track | 90 km/h | yes | 70 m (Siemens 65 m) |
| rigid wire: halls, tunnels, under bridges | 50 km/h | no | 12 m (Siemens 12 m on elastic supports) |
| depot yard | 20 km/h | no | 20 m |

- So a surveyed gap of 25–35 m on the straight is normal where the wire has weights. By these two documents a gap over 35 m needs a
  messenger wire, or hides a support we do not know of.
- These are upper limits. Both documents leave the spacing in curves to the designer, bounded by the angles below.

## Stagger

- Brno (p. 17): 0.35 m to each side of the track's axis. On the straight one swing takes two spans.
- Neither document gives a stagger for curves. Siemens has none at all: the steady arms' lengths only allow it.
- Prague's stagger stays unknown. Both sides of the axis can be reached by the usual parts: a steady arm of 0.8 or 1.0 m
  (Siemens p. 243–248).

## Curves: how much one support may turn the wire

Brno's table for tram suspensions (p. 23):

| Where | Suspension | Load | Largest turn of the wire |
|---|---|---|---|
| **junction, depot** | **fixed hanger clamped to the rope** | 3.0 kN | **14°** |
| open line | steady arm (holds the stagger) | 2.5 kN | 12° |
| open line, long spans | delta (rope V over a pulley) | 1.7 kN | **2°** |

- The limits follow from the wire's tension (C): 12 kN turned by 14° pulls 2.9 kN sideways, by 12° 2.5 kN.
- **A delta belongs on straight track only.** On all three tram drawings of a plain wire the curve has a steady arm, single
  or double, in the delta's place (p. 166, 168, 169).
- For a larger turn the parts are made in twos and threes: double and triple fixed hangers on a rope (p. 88) or an arm
  (p. 89–90), and a double steady arm (p. 86–87). Siemens' double hanger takes the wire at two points 110 mm apart
  (p. 399–406). "Curve sections" on bends also save supports (p. 11).
- **Spacing by radius (C)**, one hanger at 14°: 5 m at R 20, 6 m at R 25, 12 m at R 50, 24 m at R 100. With two hangers a
  support twice that.
- **Spacing by the stagger (C)**, a wire from 0.35 m outside the axis at the supports to 0.35 m inside between them: 12 m at
  R 25, 17 m at R 50, 24 m at R 100. The two limits agree from about R 100 up; under it the angle rules.

## Heights and slope of the wire

- At a support 5.5–5.7 m usually (Brno p. 14, 18). The drawings have 5.6 m, and 5.4 m on the one with a side mast (p. 166–172).
- Range 4.8–6.0 m over the rail or road. Own tram track at least 4.4 m, underpass 4.8 m, a new building 4.3 m, an existing
  depot hall 3.4 m; where the place forces it, down to 3.8 m (p. 18, from ČSN 33 3516, *national*).
- **Steepest slope of the wire** (p. 18, from ČSN 33 3516, *national*):

| Speed up to | Slope |
|---|---|
| 80 km/h | 1 : 135 |
| 65 km/h | 1 : 111 |
| **50 km/h** | **1 : 88** (11.4 ‰) |
| 30 km/h | 1 : 50 (20 ‰) |
| service track | 1 : 30 |
| depot | 1 : 20 |

- Over a railway crossing the spans hang from a net of their own, to keep the sag small (p. 22).
- Insulating boards under a bridge are at least as wide as the collector and reach at least 0.5 m past the end of the
  structure (p. 24, from ČSN EN 50122-1, *national*).

## Spans, ropes and the nodes in the air

- **A simple rope span carries at most two tracks. Three or more get a transverse catenary**: a second, sagging rope above,
  with vertical hangers down to the straight one (Brno p. 22, hangers p. 113).
- Rope: stainless 25, 35, 50 and 70 mm², galvanised steel 35 and 50 mm², or Parafil (a synthetic rope, itself an insulator) of
  11 and 13 mm (p. 21). The sample spans use 35 mm². Bronze rope is 6.3 mm thick at 25 mm² and 7.5 mm at 35 mm²
  (Siemens p. 795).
- **Where ropes meet in the air there is a small ring**: a permanent joint of three ropes, each ending in its own eye on one
  ring of 59 mm inner diameter, 78 mm for Parafil (Brno p. 76–77). That is the hardware of our `node`. No joint of four or
  more ropes is listed, and the rules for where a node stands are not given.
- The rope's height, on the drawing of two masts 25 m apart across the street (M, p. 166): tied 6.5 m up the masts, 0.9 m
  over the wire, coming down by 0.25 m in 10 m to 0.65 m over it at the tracks. So about 1 : 40, much flatter than ours.
- With a messenger wire two ropes cross the street: the lower 0.2 m over the contact wire, the upper about 0.8 m higher at the
  tracks (M, p. 167).
- A spring in the span, 1–3 kN, keeps ropes up to about 40 m tight (Siemens p. 101).
- Fixing (Brno p. 22): in centres and at junctions a clamp round the mast; on plain track a swivel joint under a steel band; on
  a building an anchor with a rubber or Parafil damper.
- **On a house where people live the damper is obligatory**, and any wall needs a structural report (Brno p. 45). Siemens'
  rubber damper is a body 190 mm long and 88 mm thick (p. 90–93). It would be seen on the rope by the rosette.
- Wall anchors in Brno: plain ones, and one in a historic style with three fixings (p. 73–74, 77–78).

## Bracket arms

- Glass-fibre rod of 55 mm; 76 mm or a pair of 55 mm for more load. Steel of 55 mm only for temporary lines (Brno p. 21).
  Made 2–12 m long single, 3–12 m double (p. 78–79).
- **One mast beside both tracks** (p. 168): arm up to 8 m, single on the straight, single or double in a curve. **Three
  stays** from one point 2.0–2.5 m over the arm, to about 1.8, 4.6 and 7.6 m from the mast; the wires at about 3.4 and
  7.2 m, the arm 0.39 m over them (M).
- **Mast between the tracks** (p. 169): two arms of 3.0 m, one stay each, 1.5 m up, its foot 0.3 m from the tip (M), the arm
  0.35 m over the wire (M).
- **Messenger wire, mast between the tracks** (p. 170): arms of 3.0 m with a second, shorter tie 1.2 m higher and a strut between.
- Loads on an arm over two tracks assume the far wire 0.5 m from the tip and the near one 3.5 m further in (p. 53–54). A
  single 55 mm arm of 8 m soon runs out in a curve, so long arms in curves are double.
- Siemens: arms over both tracks are the economical choice, plain spans the one for junctions and depots (p. 11). Rods are
  olive yellow (RAL 1020) or olive drab (RAL 6022) (p. 202–205).

## The delta

- Brno's lengths along the wire: 2.6, 3.0, 5.0 and 8.0 m; it is meant for long spans (p. 23). Siemens makes 2.60 m only
  (p. 394–395). Both are a 9 mm synthetic cord or thin rope over a pulley on the span or arm.
- It comes with a steady arm as well, where it must hold the stagger (Brno p. 84–85).

## Masts

- Total length 11 m set in the ground, 9.5 m on a flange (Brno p. 43). The foundation's top is 0.6 m under the ground and the
  mast is 2.1 m deep, so it stands **8.9 m** (C) or, for 10 m masts, 7.9 m over the ground (p. 61, 166–170).
- Three-step tube of 324, 245 and 168 mm for up to 16 kN at the top; two steps, 324 and 245 mm, for 22–40 kN (p. 61). The
  same sections as Prague's in IPR's detail sheets.
- **H sections (HEB) stand where the wire is tensioned to both sides**, the weights running in the profile (p. 43).
- A mast leans back from its load by at most 2 % of its height, by ČSN 37 6754 (p. 43): up to 0.18 m at the top (C).
- The foot's sleeve ends at least 0.3 m over the ground (p. 43). Coat RAL 9006, light grey metal (p. 43): Brno's, not Prague's.
- A mast with weights inside has a hatch of 230 × 300 mm 4.3 m from its foot, so about 2.2 m over the ground (p. 43).

## Tensioning

- Wires end usually at junctions, before a terminal loop, and where the stress changes. Each wire is anchored alone (p. 19).
- **Exchange section, normally three spans** (p. 19): in the outer two the wire not in use climbs away to its mast; in
  the middle one the collector passes from one wire to the other. So two parallel wires over one track for about 75–100 m.
- Weights by pulleys at 1 : 2, 1 : 4, or a ratchet wheel at 1 : 3; round weights in or on a tube, square ones in an H section; a
  cage round them where people walk (p. 19). Or a spring drum, on a mast or a wall, with no weights. Springs alone
  serve sections up to about 200 m (p. 20).
- With weights at both ends the wire has a **fixed point** in between (p. 21). Tensioning length at most 1,400 m, including the
  fixed point (Siemens p. 11).
- Ratchet wheel about 0.5 m across, at most 1.5 m of wire taken up at 1 : 3 (Siemens p. 589–599).

## Wires over switches and crossings

- Tram wires over points and crossings are joined by clamps and a strap: a strap for crossings up to 50°, an adjustable
  crossing piece from 50° to 90° (Brno p. 26). Every crossing also has a cable between the wires (p. 26, 142).
- Siemens' crossing guides for plain wires are 1.25 and 2.68 m long, the insulated one 1.9 m (p. 573–575).
- Tram with trolleybus (Brno p. 29): crossing pieces with insulated parts, 20–90°, where the tram coasts, or "current"
  crossings, 15–65°, which feed both without a gap. The hardware allows 50 km/h on every type.
- Such crossings hang on a net of their own, or share the junction's (p. 29).
- **The lamp that shows which way a tram's facing points lie must be visible to the driver from the radio receiver until the
  first bogie is on the points** (Brno p. 28). A speed may be written on the lamp (p. 27).
- Trolley contacts for switch control: neither document has them. Brno sets its points by radio.

## Section insulators

- A tram section is parted by one insulator in the wire (Brno p. 33). Two kinds:
  - **with blow-out magnets**: passed *without* current. The collector joins the two sections for a moment.
  - **with three diodes**: passed *under* current, the sections stay apart. Used between two substations.
- **Where the kind passed without current goes** (p. 34): at least 20 m before a stop's sign, 20 m from the edge of a junction, and
  35 m from a pedestrian crossing or points, in plain sight; the place itself decides in the end. The aim is that no tram
  has to stop or start under it.
- It has a sign visible from both sides (p. 31, 34). There are two signs, for passing without and with current.
- Brno requires a green light by depot and storage tracks behind an insulator, showing that their wire is dead (p. 34).
- Made for 80 km/h, 1.11–1.26 m long, 0.12 m high, 0.08–0.15 m wide, 8–14 kg (Siemens p. 638–641). Its hanger spreads
  about 1.8–2.5 m along the wire, from one point on the span or arm (p. 656–658).

## Feeding, disconnectors, arresters

- Cables on a plain line hang on **a span of their own, at least 0.5 m over the wire's**. On an arm they run along the arm
  (Brno p. 34). Copper 1 × 120 mm² there; Prague's is 240 mm² by DPP's annex.
- **The two tracks' wires are joined every 300–500 m**, and over switches (p. 35).
- Surge arresters stand at every section insulator, feeding point and end of the line, no more than 2 km apart. An
  insulator has two horn gaps, a feeding cable another arrester (p. 31).
- Disconnectors sit on the mast (or a wall) with a drive lower down, a pull rod between them, and warning plates (p. 31,
  148–164). Siemens' switch is about 0.5 m long, with a rod stroke of 200 mm (p. 677–698), its drive box about 0.85 m high (p. 723).

## Against our earlier notes

The citations of Brno and Siemens in the notes for #1234 (`overhead-supports.md`) hold: arms 2 × 3.0 m, 0.35 m over the
wire, stay 0.28 m from the tip (p. 169), tie 1.2 m (p. 170), loop insulator 210 × 30 mm (Siemens p. 411). To correct or add:

- The 9 m arm with three stays (p. 172) is drawn for a **trolleybus**. The tram's own is p. 168: up to 8 m, also three stays,
  2.0–2.5 m up. Prague's photos show two stays on such arms; they decide for Prague.
- The delta is for turns up to 2°. The maintainer's word that a junction's ropes are clamped straight to the wires
  (2026-12-24, #1234) is Brno's rule as well.
- A rope clamped 0.65 m over the wire and nearly level is Brno's drawing; ours is 0.30 m over it, sloping 1 in 7, from a
  photo in Prague. Both occur.

## What our data shows beside these limits

Measured on the city's build of 2026-12-19 (graph dc3f5662) along each edge; **C**.

- On the straight (R over 200 m) 35 % of the gaps between supports are over 25 m and 7 % over 35 m.
- The wire turns more than 14° between two supports in 88 % of the gaps under R 25, 72 % at R 25–50, 28 % at R 50–100. With one
  hanger these need double or triple hangers, pull-offs between, or supports we do not have.
- Of 256 masts with a section insulator, 26 are within 35 m of a switch and 9 within 20 m of a stop's point.
- 23.3 km of wire is lower than normal round 22 low places, at our slope of 1 : 250. By a plain distance rule from the
  same low points it is 21.8 km at 1 : 250 and 8.2 km at 1 : 88.

## The slope we take, and Výtoň measured

**Decided by the maintainer, 2026-12-24: 1 : 88 everywhere**, the norm's limit at 50 km/h, in place of Melbourne's 1 : 250. One value
for the whole city, to keep it simple. The numbers below are kept in case it is adjusted later.

The wire from Výtoň's railway bridge to the stop, read off a T3's collector (car 7269) in 11 frames of the maintainer's video of
2026-04-17. The car is the scale: wheelbase 1.9 m, bogie centres 6.4 m, roof 3.06 m. All frames were solved together for one lens and
one phone height. **C**, heights in metres over the rail; the distance is from the bridge's edge towards the stop.

| Distance | Measured | Spread of six solutions | 1 : 250 | 1 : 150 | 1 : 88 |
|---|---|---|---|---|---|
| 0 m | 3.81 | 3.75–3.86 | 4.18 | 4.18 | 4.18 |
| 5 m | 3.89 | 3.84–3.94 | 4.20 | 4.21 | 4.24 |
| 10 m | 4.04 | 3.91–4.10 | 4.22 | 4.25 | 4.29 |
| 17 m | 4.33 | 4.06–4.43 | 4.25 | 4.29 | 4.37 |
| 24 m | 4.54 | 4.27–4.58 | 4.28 | 4.34 | 4.45 |
| 31 m | 4.71 | 4.49–4.77 | 4.30 | 4.39 | 4.53 |
| 38 m | 4.82 | 4.52–4.88 | 4.33 | 4.43 | 4.61 |
| 45 m | 4.78 | 4.54–4.90 | 4.36 | 4.48 | 4.69 |
| 53 m | 4.90 | 4.58–5.03 | 4.39 | 4.53 | 4.78 |
| 61 m | 4.89 | 4.70–5.03 | 4.43 | 4.59 | 4.88 |
| 67 m | 4.98 | 4.86–5.11 | 4.45 | 4.63 | 4.95 |

- The three slopes start from the build's own low point, 4.18 m at that edge. The real wire is 0.3–0.4 m lower there.
- It climbs at about 1 : 35 to 1 : 40 over the first 30 m, steeper than the norm's 1 : 50 at 30 km/h, then at about 1 : 130.
- The spread covers two other lens values, a free phone height, a solution without the wheels, and the plain ratio to the roof (not
  read at 5 and 67 m), which gives the low ends. The steep start and the flat end hold in all of them.
- One bridge, one side, one car. The maintainer takes Výtoň for the extreme case: the wire is lowest there and the speed is limited.

## What it does not say

- Anything about Prague (Výtoň's heights above are ours): its stagger, tensioning places, where fixed or delta hangers are used, or how old spans differ.
- The spacing of supports in curves, or how air nodes are laid out over a junction.
- The angle between a pull-off and the wire, or its pull, beyond the table above.
- How a driver passes a section insulator, beyond with or without current: the driver's rule is DPP's own
  (`section-insulator-coast` in `data/truth.json`).
- The spread between summer and winter of a wire without weights.
