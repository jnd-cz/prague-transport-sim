# The overhead line's supports: types, dimensions, sources (2026-12-23, #1234)

What Prague's masts, bracket arms, wall rosettes and span ropes measure, for the models in `src/supportModels.js`. Where a
support stands and its style (`span`, `arm`, `centre`, `span+arm`, `wall`, `node`) is the build's
([decision](../decisions/2026-12-05-catenary-supports.md), `tools/catenary.py` `styles`). Signal heads are in
[signal-heads.md](signal-heads.md).

Tags: **S** a source states it, **M** measured on a picture (its scale is named), **E** an estimate, **A** stated for another
city or by a maker, not for Prague.

Sources, by their short names (files and addresses: `raw/reference/SOURCES.md`, `overhead/`):

- **IPR**: IPR Praha, *Standardy tramvajových tratí*, chapter 04 *Stožáry a závěsy trolejového vedení*, v1.00, 2026
  (`raw/reference/ipr-katalog/detaily-standardy-tramvajovych-trati.pdf`, printed page n is PDF page 90 + n). A
  recommendation the city's bodies agreed on, not a binding rule.
- **DPP**: *JDCT standardy MR, TV, EOV a NSO*, a tender annex whose author field says DPP (2018).
- **Olomouc**: DPMO's standards (2020). **Brno**: DPMB's annex T07 part 1 (2022), drawings by Elektroline, Prague.
- **Elektroline**, **Siemens**: the makers' catalogues.
- **photos**: 24 on Wikimedia Commons, 2006–2022, and the maintainer's four (Krejcárek, Ohrada, 2026-11). Measured with the
  mast taken as 8.5 m, so ±5–10 %.
- **S24**: the maintainer's own photos of 23 October to 19 December 2026, by file name (outside the repository; the
  catalogue is `reports/photos-s24ultra/`). Scaled by the mast's 8.5 m, by the 0.37 m of a rosette, or by the feet of the
  portals, whose places the record has.
- **A1–A5**: five photos from the maintainer's archive, handed over on 2026-12-23 (`raw/reference/photos/supports/`): the
  portals below Krejcárek (A1, A2), Barrandov's arches at the tunnel (A3), by a crossing (A4) and by the road (A5).
  **A6, A7**: two more, the arches on the viaduct from the stop Hlubočepy.
- **W1–W3**: the same viaduct on Wikimedia Commons, 2008, 2012 and 2022, named by the maintainer (authors and licences in
  `SOURCES.md`).

## What was missing (the gap list)

The game drew every mast as a plain dark green cone 7.4 m tall, or up to its span, every arm as a tube at the span's height
with a rigid stay, every rosette as a disc facing north.

| Style, part | Before | Now modelled | Still guessed |
|---|---|---|---|
| round mast, three steps | a plain cone | `mast:three-step`, `mast:three-step-light` | which stands where |
| round mast, two steps | none | `mast:two-step` | the same |
| octagonal mast | none | `mast:octagon` | its diameters are Olomouc's |
| rolled H (HEB 320) at tensioning points | none | `mast:heb` | no weights or ratchet; the record does not say which masts tension |
| bracket arm, its rope stays | a tube at the span's height, one rigid stay | `arm:short`, `mid`, `long`, stays as ropes | how many stays at which length |
| span rope's end | none | `rope-end`: eye, turnbuckle, loop insulator | |
| wall rosette | a disc facing north | `rosette`, square to the track, the nearest to its wall the record tells | two more ends stand in Spálená, a two-eared bracket and a bare hook: which wall has which |
| mast shared with a street lamp | none | `lamp` | its pipe and luminaire (one photo) |
| portal with leaning legs (the bridge below Krejcárek) | none | `gate:portal` | where the lamp on a leg stands (A2 shows one) |
| arch over both tracks (Barrandov) | none | `gate:arch`, with its dome lamp | at the tunnel it hangs on the walls by brackets, not modelled |
| two arches side by side (seven places at Barrandov) | none | `gate:twin` | seen from above only: how its rungs and its span ropes run |
| the wire under a gate | none | a V in an arch's rope; under a portal a hanger, two oblique ropes and `pull-off` | |
| lattice mast | none | **no**: none found on Prague's trams. The survey's 147 lattice masts are power lines and an airport's lights | |
| concrete mast | none | **no**: of the survey's 8,506 supports 8,504 are metal, 2 have no material | |
| ornamental mast with a cast base | none | **no**: one 1897 photo and one island stop on IPR's page 146 give proportions, no size | |
| catenary with a messenger wire (Čechova čtvrť) | none | **no**: the wire's own, not a support's | |

## Which types stand where

No source counts masts by type. In the data (graph dc3f5662): 10,485 poles, 2,890 wall rosettes, 96 air nodes. Styles:
`span` 8,257, `arm` 1,102, `span+arm` 590, `centre` 536. Within 1 m of a pole 2,169 (21 %) have a street light of the survey: those are the masts for `lamp`.

- Three-step round tubes are the usual mast on the photos (Plzeňská, Trojská, Spořilov, Modřanská, Chotkova, Ohrada).
- Two-step tubes stand at stronger places (Čechova čtvrť, probably Krejcárek).
- HEB sections stand at line ends and tensioning points (Podolské nábřeží, Klárov, Milady Horákové).
- Octagonal masts are IPR's type for new lines (the store in Troja, probably Milady Horákové).

## Dimensions the models use

Metres. `tools/test_street_models.py` compares each value with `DIM` in `src/supportModels.js`, and the geometry with it;
whether the source says so it cannot check.

| Key | Value | Tag | Source |
|---|---|---|---|
| `mastHeight` | `8.5` | S | IPR p. 26–41 for most types; DPP states 8.4 |
| `sunk` | `[3.7, 4.7]` | M | 27 masts on ground over their track by their shadows, below |
| `shoulder` | `0.18` | M | IPR's drawing of the step, schematic |
| `collar` | `0.3` | S | IPR: the foot's sleeve to 300 mm over the ground |
| `coat` | `0.52` | M | S24 `20261217_083142`, `20261206_113908`, `20261211_085914`: 0.51, 0.51, 0.55 |
| `collarOver` | `0.012` | M | IPR's drawing: 10–18 mm |
| `threeStep` | `[[0.324, 3.3], [0.245, 5.85], [0.168, 8.5]]` | S | IPR p. 28–29, type C 10 m; the steps fit Plzeňská and Spořilov (M); S24 `20261217_083142` 39 and 69 % of the height, `20261206_113908` 35 and 65 % |
| `threeStepLight` | `[[0.273, 3.3], [0.219, 5.85], [0.159, 8.5]]` | S | IPR p. 26–27, type B 10 m |
| `twoStep` | `[[0.324, 4.0], [0.245, 8.5]]` | S | IPR p. 34–35, type D 10 m |
| `octagon` | `[0.37, 0.17]` | A | Olomouc PDF p. 160, 8 kN; IPR p. 18–25 gives heights only |
| `heb` | `[0.3, 0.32]` | S | IPR p. 6–17: HEB 320 |
| `hebWeb` | `0.0115` | S | the rolled section's standard |
| `hebFlange` | `0.0205` | S | the same |
| `arm` | `0.055` | A | Olomouc, Brno, Elektroline: glass-fibre rod 55 mm |
| `sleeve` | `0.075` | M | Milady Horákové, Krejcárek: a dark thicker piece by the mast |
| `armOver` | `0.35` | A | Brno PDF p. 169, 1 : 50; Prague's arms are 5.7–6.0 m up (M) |
| `stayUp` | `2.0` | M | Modřanská, Milady Horákové, Krejcárek: stays at 7.8–8.2 m, arms at 5.8–5.9 m |
| `stayIn` | `0.28` | A | Brno PDF p. 169, on a 3 m arm |
| `farStay` | `5.0` | E | one stay on arms over one track, two on arms over both, from one eye on the mast, each over its wire (S24 `20261110_082509`, `20261217_083142`) |
| `vee` | `0.4` | E | the hangers under an arm are short on every photo |
| `underTop` | `0.5` | M | Prašný most: the span rope 0.5–1.15 m under the top |
| `rope` | `0.0075` | S | DPP: stainless rope 25 and 35 mm²; drawn as a line |
| `insulator` | `[0.21, 0.03]` | A | Siemens p. 411, a loop insulator |
| `insulatorNear` | `0.7` | E | on an arch the rope's piece from the leg to the first wire is 1.3 m |
| `insulatorAt` | `1.5` | S | DPP's depot Slovany: the second insulation at least 1.5 m from the mast |
| `rosette` | `[0.37, 0.24]` | M | IPR p. 46, scaled from its stated holes, 280 × 155 mm |
| `drum` | `[0.11, 0.11]` | M | S24 `20261212_151320`, `20261212_151312` |
| `lampUp` | `2.0` | M | Prašný most |
| `lampOut` | `1.0` | M | the same |
| `lampPipe` | `0.06` | S | IPR: a 60 mm hole for the pipe in the mast's top |
| `portalSpan` | `11.5` | M | the record's 22 pairs of poles on the bridge, 10.6–11.8 m apart |
| `portalHeight` | `6.5` | M | A2, two portals nearly head-on: 6.49, 6.46 |
| `portalLean` | `1.23` | M | A2: 1.31 and 1.13, 1.29 and 1.20 |
| `portalBend` | `0.5` | M | A2: 0.43–0.5 |
| `portalTube` | `0.25` | M | A2: 0.24–0.27 |
| `archSpan` | `10.06` | M | the record: DPP's 26 pairs of poles on edges 278 and 297, median 10.06 |
| `archHeight` | `7.0` | M | A5 7.1 and A4 6.8 by their feet; the surface model 6.9 over the rail (`tools/dsm_corridor.py`) |
| `archIn` | `0.1` | M | A5: the feet at 0.98 of the widest, the rest within 2 % of a half circle |
| `archTube` | `0.245` | M | A5: 0.24 |
| `twinApart` | `0.74` | M | the orthophoto, twins at edge 297 m 115 and 1203: the tubes' axes 0.7–0.8 m apart |
| `rung` | `0.15` | E | the same: thinner than the arches |
| `rungs` | `5` | E | the same |
| `archOver` | `6.9` | M | the surface model, over the rail |
| `portalOver` | `6.5` | M | A2 |
| `archSag` | `0.26` | M | A6: 22 px on a rope of 5.9 m, 495 px |
| `portalSag` | `0.12` | M | A2: 13 px at 109 px/m, both tracks |
| `bridle` | `0.25` | M | A6, A7: the V takes 0.4–0.57 m of the rope |
| `pullOff` | `1.03` | M | A2, the first portal |
| `oblique` | `0.8` | E | A2, seen nearly along the wire |
| `body` | `[0.6, 0.075, 0.05]` | M | S24 `20261107_152943`: 443 px, by the wire's 12 mm (9 px) and by the cable's 30 mm (22 px) alike |
| `runners` | `1.65` | M | the same: 1,233 px; Siemens' own type is 1.11–1.26 m long |
| `hook` | `0.27` | M | the same |
| `diamond` | `0.4` | M | the sign's side by a mast of 8.5 m (`trojska-from-kobylisy`) |
| `cable` | `0.03` | S | DPP: one core of 240 mm² copper in rubber; about 30 mm over the sheath (E) |
| `pair` | `0.07` | M | S24 `20261107_152943`: two cables a hand apart in their clamps |
| `beads` | `0.6` | M | the same and `20261218_090209`: 0.4–0.8 m |
| `feedAt` | `0.95` | M | `20261218_090209`: the clamp two thirds out along a hanger's V |
| `bridgeAt` | `1.15` | M | `20261107_152943`: 0.3 m past the runner's end |
| `ropeUp` | `0.45` | M | S24 `20261107_153003`: 90 px on the mast, by its tube of 0.168 m (35 px) |
| `arrester` | `[0.61, 0.13]` | M | S24 `20261110_082509`, by the tube of 0.168 m |
| `arresterUp` | `0.55` | M | the same |
| `lineAt` | `2.15` | M | A7: 157 px on an arch half as wide of 370 px |
| `lineUnder` | `0.2` | M | the same: on an insulator on top of the tube |
| `dome` | `0.38` | M | A5 |
| `domeAt` | `0.35` | M | A5 |

The contact wire is 5.4 m up at a support by DPP, 5.34 m in the game (`CONTACT_WIRE`): left alone. The span's height is
the record's: 6.74 m over the rail (`tools/tile_features.py` `SPAN_OVER`), so on an 8.5 m mast it hangs 1.76 m under the
top. That is within what stands: 1.1 and 1.9 m at Olšanské náměstí (S24 `20261206_113908`), 0.5–1.15 m at Prašný most.
`underTop` holds for the arms' stays only.

## Masts on ground above their track

On a slope or behind a wall by the track a mast does not stand 8.5 m out of the ground: only its upper part shows. The
maintainer showed it on the embankment under Letná (2026-12-25, a street photo of September 2025): of DPP's mast 059 12 a
stub stands over the wall's parapet, and the rope runs to it at its normal height. The shadows on IPR's flight of March 2025
say the same of all of them. The sun's height that day comes from two masts by the same street (ÚD 66, 038 01), 7.9 and
8.4 m tall by the flight of 7–8 April 2026, whose day is known: a mast's height is 0.617 of its shadow, plus the ground's
rise under the shadow (the tiles' ground).

| The ground at the foot over the rail | Masts measured | They stand out of the ground | Their top over the rope's normal height |
|---|---|---|---|
| 0.3–2.0 m | 9 | 4.4–8.6 m, median 7.6 | median 2.1 m |
| 3.2–5.9 m | 13 | 1.6–4.4 m, median 2.6 | median 0.1 m |
| 6.3–8.9 m | 5 | 0.9–2.0 m, median 1.5 | the ground is about as high as the rope, or higher |

A height is good to about half a metre: the ground's own error on a slope is in it. So (`mastHeight`, `stand` in
`src/supportModels.js`): with its rope tied 4.7 m or more over the foot a mast stands whole, with it 3.7 m or less it
ends 0.4 m over the rope, never under 0.9 m, and between the two it goes from one to the other ([the wall before and after](../reviews/1234/mast-wall.jpg), [two slopes](../reviews/1234/mast-slope.jpg), [the shadows](../reviews/1234/mast-shadows.jpg)). The mast is drawn whole with its
foot under the ground, so that its thin upper tube shows. The plain pole ends 0.4 m over its rope everywhere, and is no
longer 3 m tall at the least. `window.tileObjects.fetched.sunk` counts them.
The build (`tools/tile_features.py` `CLEAR`, `RISE`) leaves a rope at its normal height where that is 0.3 m or more over the
pole's ground, and ties it 1.0 m over the ground where it is not; it was 1.5 m over the ground for both.

## The span's rope

A rope is tied 6.74 m up its masts or walls and slopes down to its wires: it was drawn level, 1.40 m over them, until the
maintainer pointed at it (2026-12-23). How a wire hangs from it is read off S24 `20261218_090209`, scaled by the wire's 12 mm
(12 px) and the cable's 30 mm (27 px): a flat V along the wire, 1.4–1.5 m each way and 0.28 m high, and the rope lies on its
top. So `src/tileOverhead.js` puts the rope 0.30 m over each wire (`DELTA_RISE`, `DELTA_HALF`), which with the build's height at
the supports makes a slope of about 1 in 7 at 7.5 m from the track; `20261107_153003` shows the rope 6.7 m up a mast there.
Beside a mast nearer than 3.7 m the slope is held to 0.3 and a hanger is left between the rope and the V (E). Ropes clamped
to the wires with no V stand too, at Malovanka (S24 `20261206_130621`); no rule tells which, so all get the V for now. The
maintainer (2026-12-24, #1234): 0.30 m everywhere until a photo shows another height; next, a junction's ropes clamped
straight to the wires, the V kept on plain track.

A rope is tight, so it bends upwards only: a wire higher than its neighbours has the rope closer, never under 0.12 m
(`ropeHeights`). It crosses each wire where the drawn wire passes under it, not at the place the record names for the span.
Where it crosses none within 8 m of that place it runs to the wire all the same: `bent`, red under F8.
`window.tileObjects.fetched` has the height used (`ropeRise`) and how many spans are bent (`bent`).

What hangs over the track hangs from the rope the tile draws (`ropeOver` in `src/tileObjects.js`): the city's signs and the
switch lamps with no mast to stand on. They were set for the rope at 6.74 m; under a lower one a lamp's box comes down with it.

## Colours

| What | Colour | Tag | Source |
|---|---|---|---|
| new masts | RAL 7021, `0x2f3234` | S | IPR p. 4 |
| most masts standing | light to mid grey, `0xa3a8aa` | M | photos 2006–2015: Trojská, Plzeňská, Ohrada |
| Chotkova | grey green, `0x748988` | M | one photo, 2022 |
| the foot's band | black, 0.52 m | M | S24, three grey masts; also Modřanská, Trojská, Chotkova, Čechova čtvrť |
| the portals below Krejcárek | near black, `0x2f3234` | M | S24 `20261115_153551`, A1, A2 |
| Barrandov's arches | bare zinc, light grey | M | A3–A5 |
| arms | nearly black | M | sold in RAL 6022 (Elektroline) |
| rosettes | grey, `0x8d949b` | M | S24, three in Spálená; IPR p. 46 asks for the coat "Brunito", bronze brown |

Pixels of uncalibrated pictures order the tones; they are not paint values.

## A gate in the record

The feet of a gate are two poles of the record whose style says which gate (`gate:arch`, `gate:twin`, `gate:portal`) and
whose `ties` name the other foot. Which stretches have them is `supportGates` in `data/truth.json`; `tools/support_fit.py` puts the feet
square to the track. The span rope of a portal is tied to its legs 5.9 m up, an arch's 6.05 m (A2, A5), so its height is a
gate's own (`tools/tile_features.py` `GATE_OVER`), not the 6.74 m of a span between poles.

How the wire hangs in it (A2, A5–A7, W1): an arch's rope sags to each track, where a small V in the rope's own plane takes
the wire. A portal's rope is nearly taut; each wire hangs from it by a hanger and two short oblique ropes along the wire, and a rod
holds it sideways. The rods of both tracks point to one side, on A2 the outer side of the curve; on the straight the model
puts them to the west, which no photo decides. Without `?gfx=supports` a gate's feet are two poles.

## Supply: section insulators, feeding points, cables

DPP numbers the supports: `ÚD n` holds the section insulators (256 in the record), `NB n` with a letter is a feeding point
(686). The number is in the record's `label`, so the page needs nothing more to place them. A support numbered so gets its
equipment on the wires of the span, or the arm, that its record names first; those it holds besides get none.

- **ÚD** (S24 `20261107_152943`, `20261107_153003`, `20261204_080116`, `20261110_082509`): an insulator in each contact wire
  under the span or the arm, a cable down to the wire on each side of it, the green sign between the wires, two cables
  along the rope from the mast in clamps.
- **NB** (`20261218_090209`, `20261122_112551`): the same cables, one drop to each wire on one side of the support.
- **Over Barrandov's arches** (A5–A7): each track's feeder line, on an insulator on top of the tube at about 10 and 2
  o'clock, from one arch to the next (`tools/tile_features.py` `gate_lines`). The portals carry none (A1, A2).
- On the mast: two surge arresters on a bar 0.55 m over the arm, the cables down its outer side.

Not known: on which side of its support a feeding point's drop comes down (the model takes one way along the edge); which insulators
are diode ones (a white bar in the sign: S24 has two, at Ohrada and Národní třída); whether the sign shows both ways.

## Not known

- Which mast type and which paint stands where. The survey has neither.
- Prague's stagger of the wire (Olomouc ±0.3 m, Brno ±0.35 m), the octagon's diameters.
- The size of the ornamental masts, and at which stops they stand (IPR p. 146 names four).
