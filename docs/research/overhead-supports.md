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
| wall rosette | a disc facing north | `rosette`, square to the track, the nearest to its wall the record tells | seen only on IPR's drawing |
| mast shared with a street lamp | none | `lamp` | its pipe and luminaire (one photo) |
| gate over both tracks (Barrandov) | none | `gate:round`, `gate:level` | tube and shape; only its length and height are measured |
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
| `shoulder` | `0.18` | M | IPR's drawing of the step, schematic |
| `collar` | `0.3` | S | IPR: the foot's sleeve to 300 mm over the ground |
| `collarOver` | `0.012` | M | IPR's drawing: 10–18 mm |
| `threeStep` | `[[0.324, 3.3], [0.245, 5.85], [0.168, 8.5]]` | S | IPR p. 28–29, type C 10 m; the steps fit Plzeňská and Spořilov (M) |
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
| `farStay` | `5.0` | E | one stay on arms over one track, two fanning on arms over both (Trojská; Krejcárek, Ohrada, Čechova čtvrť) |
| `vee` | `0.4` | E | the hangers under an arm are short on every photo |
| `underTop` | `0.5` | M | Prašný most: the span rope 0.5–1.15 m under the top |
| `rope` | `0.0075` | S | DPP: stainless rope 25 and 35 mm²; drawn as a line |
| `insulator` | `[0.21, 0.03]` | A | Siemens p. 411, a loop insulator |
| `insulatorAt` | `1.5` | S | DPP's depot Slovany: the second insulation at least 1.5 m from the mast |
| `rosette` | `[0.37, 0.24]` | M | IPR p. 46, scaled from its stated holes, 280 × 155 mm |
| `lampUp` | `2.0` | M | Prašný most |
| `lampOut` | `1.0` | M | the same |
| `lampPipe` | `0.06` | S | IPR: a 60 mm hole for the pipe in the mast's top |
| `gateSpan` | `9.6` | M | Barrandov by IPR's surface model (`tools/dsm_corridor.py`): 8–11 m |
| `gateHeight` | `6.9` | M | the same: over the rail |
| `gateTube` | `0.245` | E | a middle mast tube |

The contact wire is 5.4 m up at a support by DPP, 5.34 m in the game (`CONTACT_WIRE`): left alone. The span's height is
the record's: 6.74 m over the rail (`tools/tile_features.py` `SPAN_OVER`), so on an 8.5 m mast it hangs 1.76 m under the
top, where Prašný most has 0.5–1.15 m. Either the build's spans are too low at their masts or these masts are shorter
than IPR's; `underTop` holds for the arms' stays only.

## Colours

| What | Colour | Tag | Source |
|---|---|---|---|
| new masts | RAL 7021, `0x2f3234` | S | IPR p. 4 |
| most masts standing | light to mid grey, `0xa3a8aa` | M | photos 2006–2015: Trojská, Plzeňská, Ohrada |
| Chotkova | grey green, `0x748988` | M | one photo, 2022 |
| the foot's band | black, 0.3 m | M | Modřanská, Trojská, Chotkova, Čechova čtvrť |
| arms | nearly black | M | sold in RAL 6022 (Elektroline) |
| rosettes | bronze brown | S | IPR p. 46, coat "Brunito" |

Pixels of uncalibrated pictures order the tones; they are not paint values.

## Not known

- Which mast type and which paint stands where. The survey has neither.
- Prague's stagger of the wire (Olomouc ±0.3 m, Brno ±0.35 m), the octagon's diameters, the gates' tubes.
- The size of the ornamental masts, and at which stops they stand (IPR p. 146 names four).
