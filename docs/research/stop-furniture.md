# The furniture of Prague's tram stops: kinds, dimensions, sources (2026-12-24, #889)

What stands at a tram stop, for the models in `src/stopModels.js`. Where each thing stands and what it says is the build's
(`tools/city_placement.py`, `tools/features.py`, `tools/tile_platforms.py`; #14, #1150). Drawn with `?gfx=stops`.

Tags: **S** a source states it, **M** measured on a photo (its scale is named), **E** an estimate from a photo without a
sure scale.

- **IPR**: IPR Praha's catalogue of the new city furniture (`raw/reference/ipr-katalog/mobiliar-novy-mestsky-mobiliar.pdf`):
  shelters p. 6–9, bins, bicycle stand, the table of dimensions p. 29.
- **photos**: the maintainer's own, 28 October to 19 December 2026, cited by date and stop. They were looked at and measured,
  none of their pixels is in the repository. Scale: the post's width of 0.56 m and height of 3.45 m, a shelter's 2.455 m, a railing's
  1.1 m, a platform's edge of 0.24 m, a T3's width of 2.5 m. So ±5 %, a thing far away ±15 %.

## What stands at a stop

| Thing, form | Evidence | Kind of stop | Model | Which record places it |
|---|---|---|---|---|
| stop post, straight: a red double frame, from the top the blue-framed tram sign, the white case with the name, the platform's letter and the lines, a case for notices, six timetable sheets, a yellow warning sticker, a black bin | 7 Nov Václavské náměstí, 22 Nov Královský letohrádek, 4 Dec Palmovka | kerbside, and islands where it stands before the railing | `post:straight` | the stop's sign (634) |
| stop post, island: the frame turned along the track in the railing's line, its cases to the platform; the sign and the name's case still face the tram, carried out over the platform on a brace | 8 Nov Okrouhlická, 22 Nov Národní divadlo, 26 Nov Strážní | islands with a railing | `post:island` | the same, by a railing's record within 2 m |
| stop post, plain: the sign, a plate "Výstupní / Exit only", an open frame | 5 Dec Královka | where people only get off | `post:exit` | none: no record says a stop is one |
| old red and yellow post; a post on two rubber feet | 21 Nov Královka; 21 Nov Nákladové nádraží Žižkov | the first at a loop, the second at works | no | — |
| shelter, IPR's: black-grey round columns that flare into the roof, a dark roof rising to the track on ribs, a strip of light under each rib (5 on the 4 m one, 11 on the 7 m one), a fascia with the lit name, glass with two rows of black dots and small rings, a slatted bench on two arms | nearly every photo: 20 Nov Krejcárek, 22 Nov Palmovka, 4 Dec Palmovka, 5 Dec Hradčanská, 18 Dec Nákladové nádraží Žižkov, 19 Dec Biskupcova | all; the shallow P.12 on narrow islands | `shelter:P.3`, `P.12` and the kinds with a passage | the surveyed shelters (298: 137 P.3, 105 P.12, 53 P.7, 3 none) and the rule's P.3 (190) |
| the same with a lit poster case at one end | 22 Nov Palmovka, 17 Dec Arena Libeň jih, 19 Dec Náměstí Míru, Průběžná | kerbside | `shelter:P.1`, `P.6`: the case is blank | none: no record says which has one |
| the same, 7 m with a middle column | 5 and 19 Dec Vozovna Žižkov | long islands | `shelter:P.7` | the surveyed ones |
| older shelter: a square steel frame, two barrel vaults of dulled plastic, a concrete slab, a map | 11 Dec Ke Stírce, the only one on 1,334 photos | kerbside | `shelter:old` | none |
| railing, red and white tube | 31 Oct and 7 Nov Strážní, 7 Nov Štvanice, 8 Nov Okrouhlická, 10 Nov Chmelnice, 3 Dec Kněžská luka | older islands | `rail:red-white` | none: see below |
| railing, black tube, three rails | 22 Nov Národní divadlo, 4 Dec Starý Hloubětín and Palmovka | islands | `rail:black` | none |
| railing, black, glass with small rings held by clips between two tubes | 30 Oct Kobylisy, 31 Oct Moráň, 3 Dec Nádraží Libeň, 5 Dec Vozovna Žižkov | newer islands | `rail:glass` | the survey's railings (3,933, every one said to be glass: a default) |
| railing, black upright bars | 19 Nov Krejcárek | on a wall by a ramp | `rail:bars` | none |
| bench on concrete sides, slatted seat and back | 27 Nov Kobylisy | by a loop, a park | `bench:concrete` | none; IPR's two benches (`src/benches.js`) take the 1,931 records |
| litter bin: oval, expanded metal, a sloped hood | 30 Oct Kobylisy, 22 Nov Palmovka, 19 Dec Vozovna Žižkov | all | `bin` | the bins (966) |
| departures board: a black panel hung from a black post at its right end, two aerials; letter, name, line, terminus, minutes | 30 Oct Kobylisy, 8 Nov Okrouhlická, 8 Nov Náměstí Republiky | large stops | `board` | none |
| clock: three white faces round a mast | 31 Oct Moráň | a large stop | `clock`, `clock:pole` | the survey's clocks (193), most of them not at stops |
| ticket machine: a slim yellow case, a dark unit in its upper half | 31 Oct Moráň, from afar | a large stop | `machine` | none |

Not found on any photo at a stop: a ticket validator (they are inside the trams) and a post with a button that announces the
trams. The catalogue's "announcement button" is one in a driver's cab. Neither has a model.

## Which railing stands where

The survey draws a railing's line, not its make, and the build writes `railing-glass` for all of them. The photos tell it for twelve
stops, which can be facts of `data/truth.json` once `tools/features.py` reads one (`railKey` in `src/stopModels.js` already takes
`railing-red-white` and `railing-three-bars`):

| Railing | Stops |
|---|---|
| red and white | Okrouhlická, Strážní, Štvanice, Kněžská luka, Chmelnice |
| black tube | Národní divadlo, Starý Hloubětín, Palmovka |
| glass | Kobylisy, Moráň, Nádraží Libeň, Vozovna Žižkov |

## After dark, and the roof's glass by day (#1557)

Read off the maintainer's photos of eleven evenings and nights, 18 August 2025 to 24 December 2026 (**M** where a figure stands). In
the model everything here comes up with the street lamps, from civil dusk (`src/daylight.js`), but the board's writing.

| Thing | On the photos | In the model |
|---|---|---|
| a shelter's roof | one white strip under every rib (5 and 11), neutral beside the sodium-yellow street, from near the wall to short of the front edge; by day they are off, grey | the same strips, near and far, dull by day; two lights a 4 m shelter and three a 7 m one fall on the platform and the people |
| its name | white letters lit from inside on a dark plate | the letters shine, the plate does not |
| its poster case | lit from inside | its faces shine |
| a post's sign | the white and blue square lit from inside on every post seen at night; the name's case and the timetables are not | the same: the case is read by the street's light |
| a clock | faces lit a warm white | the same |
| a departures board | white writing on black, lit by day too | the same |
| the older shelter | no photo by night | unlit |
| a shelter's glass | dark after dark | dims with the sky, as the glass of `src/shelters.js` does |

By day the roof's glass is dark: on two photos of 23 December, 14:42, a pane shows the overcast sky at (69-74, 79-86, 78-82)
of 255 where the open sky beside it is (212-216, 206-211, 216-218), so it lets through 9 to 14 % of the light (**M**, both
values made linear). The model's roof glass, 80 % of a dark grey over the same sky, comes to (75, 81, 81).

## What the game draws today, and what replaces it

| Today, without the switch | With `?gfx=stops` |
|---|---|
| `makeStopSign` (`src/models.js`): 13 meshes and a canvas texture of its own a stop, one form | `post:*`, instanced; its text from one sheet of glyphs for the city |
| `makeIprShelter` (`src/shelters.js`): 6 to 10 meshes and a canvas a shelter, three levels, a flat roof | `shelter:*`: one opaque geometry and one of glass, two levels; the same layouts, kinds and places |
| the pack `assets/furniture/ipr-street.glb` (773,364 bytes) and three's loader for it: bin, bicycle stand, bollard, railings, one level | `bin`, `cycle-stand`, `bollard`, `rail:*` in code; neither the pack nor the loader is fetched |
| `makeIprBench` (`src/benches.js`), two meshes a kind, one level | the same benches as one geometry, a plain far level |
| nothing | `clock`, `clock:pole` |

## The size of a shelter's name

A capital's height, in millimetres. The real ones by the fascia (0.44 m) at the same place on the photo, two of them also by the
bench (1.80 m); ±10 %.

| Name on a shelter | Capital | By |
|---|---|---|
| `src/shelters.js`, today's | 134 | its code: the em 187.5, one row |
| the models until 26 December 2026 | 86 | their code: the em 120 |
| the models now | 134 | `shelterName` below |
| Biskupcova, 19 Dec 2026 | 77 | the bench; 78 by the fascia |
| Vozovna Žižkov, 5 Dec 2026 | 75 | the bench; 77 by the fascia |
| Albertov, 29 Nov 2026 | 70 | the fascia |
| Basilejské náměstí, 26 Sep 2026 | 69 | the fascia |
| Palackého náměstí (nábřeží), 23 Dec 2026, two rows | 67 | the fascia |
| Urbanova, 21 Aug 2025 | 106 | the fascia |

So the real capitals are 67 to 78 mm on five of the six, and the models' first size was nearer them. The larger one is
deliberate, the maintainer's decision of 26 December 2026: it is more readable in the game, and may be adjusted after further
testing. `shelterName`, in the module and in the table below, is the one value to change: an em of 0.10 gives capitals of
72 mm, the real ones' middle. While it is the size of `src/shelters.js`, `tools/test_stop_models.py` also holds each name to
that shelter's lettering.

## Dimensions the models use

Metres; a pair of heights is from and to over the paving. `tools/test_stop_models.py` compares each value with `DIM` in
`src/stopModels.js`, and the geometry with it; whether the source says so it cannot check.

| Key | Value | Tag | Source |
|---|---|---|---|
| `postHeight` | `3.45` | M | 22 Nov Královský letohrádek, by the platform's edge and a person; today's model has the same |
| `postWidth` | `0.56` | M | the same: 0.54 to 0.56 |
| `postRail` | `0.035` | M | the same |
| `postDepth` | `0.14` | M | 7 Nov Štvanice, a post without its cases, from the side |
| `sign` | `[2.87, 3.45]` | M | 22 Nov Královský letohrádek |
| `signDepth` | `0.2` | E | 4 Dec Palmovka, 26 Nov Strážní, at an angle |
| `signFace` | `0.5` | M | 22 Nov Královský letohrádek |
| `nameCase` | `[2.22, 2.85]` | M | the same |
| `noticeCase` | `[1.83, 2.18]` | M | the same |
| `timetable` | `[1.15, 1.75]` | M | the same |
| `warning` | `[0.89, 1.13]` | M | the same |
| `postBin` | `[0.19, 0.8]` | M | the same |
| `postFoot` | `[0.62, 0.28]` | E | the same |
| `islandHead` | `0.24` | E | 8 Nov Okrouhlická, 26 Nov Strážní: the head's edge about over the frame |
| `islandFrame` | `2.3` | E | 8 Nov Okrouhlická, 22 Nov Národní divadlo |
| `shelterRise` | `0.09` | E | 20 Nov Krejcárek, 4 Dec Palmovka from the side: 0.07 to 0.11 |
| `shelterPost` | `0.125` | M | 18 Dec Nákladové nádraží Žižkov |
| `shelterRibs` | `[6, 12]` | M | 5 strips of light on 19 Dec Biskupcova, 11 on 5 Dec Vozovna Žižkov: one under each rib between the columns |
| `fascia` | `[1.87, 2.31]` | M | 5 Dec Vozovna Žižkov 1.82, 22 Nov Palmovka 1.90 for its foot; its top IPR's |
| `shelterName` | `0.1875` | the maintainer | The size of the name's letters (the em): as `src/shelters.js` has it, capitals of 134 mm, larger than the real ones on purpose, to be readable in the game (the maintainer, 26 December 2026; see above) |
| `glass` | `[0.23, 2.245]` | S | IPR p. 6–9 |
| `glassDots` | `[0.9, 1.5]` | S | IPR p. 29: signs for people with poor sight at 0.8–1.0 and 1.4–1.6 m; on the photos a single row in each |
| `dotPitch` | `0.15` | M | 5 Dec Vozovna Žižkov: 21 dots in a bay of 3.2 m; IPR's table has 0.125 |
| `seat` | `0.485` | S | IPR p. 6–9, as `src/shelters.js` |
| `seatLength` | `1.8` | S | IPR p. 29 |
| `oldShelter` | `[2.75, 1.45, 2.35]` | E | 11 Dec Ke Stírce, one photo, no sure scale |
| `railHeight` | `1.1` | S | IPR p. 29 |
| `railTube` | `0.0483` | S | IPR's railings, the top tube |
| `railInfill` | `0.0337` | S | IPR's railings, the rails under it |
| `railBay` | `2.0` | S | IPR p. 29: bays of 1 and 2 m; the red and white one's posts about 2 m apart (M) |
| `railGlass` | `[0.19, 0.99]` | S | IPR p. 29: panes 0.80 m high; between the two tubes by 3 Dec Nádraží Libeň (E) |
| `bin` | `[0.675, 0.375, 1.015]` | S | IPR, the large bin with a sloped hood |
| `concreteBench` | `[1.8, 0.6, 0.8]` | E | 27 Nov Kobylisy |
| `cycleStand` | `[0.59, 0.99]` | S | IPR's stand, as the pack's |
| `cycleTube` | `0.05` | S | the same |
| `bollard` | `[0.1, 1.1]` | S | the same |
| `board` | `[1.4, 0.7, 2.55]` | E | 30 Oct Kobylisy, by a person beside it |
| `clockFace` | `0.6` | E | 31 Oct Moráň |
| `clockAt` | `4.0` | E | the same |
| `clockPole` | `4.4` | E | no clock on its own pole on a photo |
| `machine` | `[0.5, 0.4, 1.65]` | E | 31 Oct Moráň, from afar |
