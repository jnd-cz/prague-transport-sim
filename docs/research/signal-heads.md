# Signal heads: types, dimensions, aspects, sources (2026-12-23, #1234)

What Prague's tram, car, walkers' and cyclists' heads and their posts measure, for the models in `src/signalModels.js`.
Where a head stands and what carries it is the placement record's (#1035; `carrier` in `data/city.heads.json`,
`tools/signal_carriers.py`). The tram signals' meaning is in
[prazsketramvaje/signals.md](prazsketramvaje/signals.md).

Tags: **S** a source states it, **M** measured on a photo, **E** an estimate. Files and addresses:
`raw/reference/SOURCES.md`, `signals/`. Photos on Wikimedia Commons, 2006–2016:

- **B** Bělohorská–Vaníčkova 2010 (scale: a 200 mm chamber is 280 mm; the push button's height agrees), ±5 %;
- **V** Výtoň 2006 and **I** I. P. Pavlova 2012, the same scale, ±5 %;
- **E** Evropská 2006, **P** Podbabská 2016, **R** Rohanské nábřeží 2013, **Mo** Modřany 2015, ±10 %.

## What was missing (the gap list)

| Part | `src/models.js` today | Real | Now modelled |
|---|---|---|---|
| tram head | board 860 mm, housing 560, lamps 140, pitch 170 × 220 | 450–500, 270 × 360, 60, 76 × 84: **1.6 to 2.3 times too large** | `tram:new`, `tram:old`, true size, `scale` to enlarge |
| its board | white, a thin black line set in from the edge | old: white with a black edge, corners cut. New: black edge, white band, black field | both |
| its hood | none | square, open below, 150 mm | yes |
| aspects S 15e, f, g (two ways at once) | none | in the decree | yes |
| call signal | 420 mm | 270 × 360, face 230 | `call` |
| P plate | 300 × 400 mm | 170 × 270 | `p-plate` |
| contact lock | none | 100 × 210 × 100 | `lock` |
| car head | pitch 300 mm, a contrast board on every one, no visors | pitch 280, visors, no board on any clear photo | `car:200:3` |
| 300 mm heads, arms over the carriageway | none | on arms | `car:300:3`, `mast`, `arm` |
| green arrow beside red, amber walker beside green | none | S 5, S 4a | `car:200:1` |
| walkers' head | square lamps, its foot 1.99 m up | round lamps with figures, at least 2.20 m up | `walk:200:2` |
| push button | none | on most posts | `button` |
| cyclists' head | none | 3 × 100 mm | `cycle:100:3` |
| posts | one plain cylinder, walkers' 2.6 m | stepped tubes, walkers' 3.5–3.8 m | `post`, `mast` |
| countdown, acoustic unit, contrast board, bus lane heads | none | sizes not found | **no** |

## Aspects of the four lamps

Decree 294/2015 Sb., annex 9, S 15a–g. The row is L M R, B stands under M.

| No. | Meaning | Lit | Name in the module |
|---|---|---|---|
| S 15a | stop | L R | `stop` |
| S 15b | straight on | M B | `straight` |
| S 15c | left | L B | `left` |
| S 15d | right | R B | `right` |
| S 15e | straight on and right | M R B | `straight-right` |
| S 15f | straight on and left | L M B | `straight-left` |
| S 15g | right and left | L R B | `left-right` |

- The head has no *Pozor* aspect, in the decree or in D 1/2. Where a signal has none, its change to stop is read as one
  (§ 43.8).
- The game blinks GO before it ends. Neither text has that: the **call signal** blinks while GO shows when GO is about to
  end (§ 42.5), and while GO does not show when it is about to come (§ 42.4). A rule of the game, not of the models.

## Dimensions the models use

Metres. `tools/test_street_models.py` compares each value with `DIM` in `src/signalModels.js`, and the geometry with it;
whether the source says so it cannot check.

| Key | Value | Tag | Source |
|---|---|---|---|
| `car200` | `{"w": 0.27, "pitch": 0.28, "caps": 0.066, "d": 0.187, "lens": 0.2, "visor": 0.235, "out": 0.22}` | S, visor M | Swarco Futurit STANDARD p. 2; ČSN EN 12368 cl. 6.2 (lens); visor on B and I. Prague's makers agree in ratio only (V) |
| `car300` | `{"w": 0.35, "pitch": 0.354, "caps": 0.08, "d": 0.187, "lens": 0.3, "visor": 0.33, "out": 0.3}` | S, visor E | the same |
| `cycle100` | `{"w": 0.16, "pitch": 0.165, "caps": 0.03, "d": 0.14, "lens": 0.1, "visor": 0.12, "out": 0.11}` | M, depth and visor E | P; TSK's parts list has 3 × 100 mm |
| `tramFace` | `[0.27, 0.36]` | S | Siemens MHD-230: 27 × 36 cm; B 284 × 324 (M) |
| `tramBody` | `0.09` | S less M | Siemens' 24 cm with the hood, less the hood as measured |
| `boardAt` | `0.04` | E | B: the housing's front stands before the board, by how much is not to be read |
| `hood` | `0.15` | M | B, ±0.03 |
| `lamp` | `0.06` | S | ČSN 36 5601-1 cl. 6.1.2 by CMaDŽ RS 18; 58–65 on five photos |
| `across` | `0.076` | M | an LED head close up; 68–72 on older ones |
| `down` | `0.084` | M | the same; 72–90 |
| `rowAt` | `0.3` | M | the same and B |
| `boardOld` | `[0.47, 0.47]` | M | E 478, Trojská 467, by the lens 453 |
| `cut` | `0.05` | M | the same |
| `edgeOld` | `0.025` | M | the same |
| `boardNew` | `[0.45, 0.5]` | M | B; its colours also in TP 81, C.5 p. 93 (S) |
| `round` | `0.065` | M | B |
| `edgeNew` | `0.01` | M | the maintainer's photo `20261108_102557` (Okrouhlická), by the housing's 270 mm; B 0.014 |
| `white` | `0.048` | M | the same; B 0.057 |
| `callFace` | `0.23` | S | [web-notes](prazsketramvaje/web-notes.md) 1.2 |
| `callGap` | `0.11` | M | B 0.13, Trojská 0.09 |
| `pPlate` | `[0.17, 0.27]` | S | decree 173/1995 Sb., annex 1, the distant signal: "170 x 270 mm"; Evropská has a larger one, about 0.30 × 0.50 (M) |
| `pEdge` | `0.03` | S | the same decree |
| `pHigh` | `0.12` | S | the same |
| `pStroke` | `0.03` | S | the same |
| `button` | `[0.11, 0.19, 0.08]` | M, depth E | P, B |
| `buttonAt` | `1.1` | S | 1.0–1.2 m by a design quoting ČSN 36 5601-1; 1.16 on B |
| `lock` | `[0.1, 0.21, 0.1]` | S | web-notes 1.3 |
| `post` | `[[0.133, 1.4], [0.089, 3.5]]` | S length, M rest | TSK's parts list: 3.5, 3.6 or 3.8 m; I, E, P for the diameters |
| `mast` | `[[0.159, 1.6], [0.114, 6.3]]` | S height, M rest | TSK's list: 6.3 m without the arm; B 157 and 111 mm |
| `bend` | `1.05` | M | R, Mo |
| `rise` | `4` | M | R, Mo: 2–9 degrees |
| `arm` | `[0.114, 0.068]` | M | R: 60–76 mm at the tip |
| `armReach` | `3.5` | S | TSK's list: 1 to 6 m, 3.5 the standard; 4.5–4.9 seen on R and Mo |
| `armPast` | `0.5` | M | R about 1.1, Mo less |
| `figure` | `0.88` | S | the decree's drawings |
| `carBottom` | `2.44` | M | B; at least 2.20 over a footway by two designs outside Prague |
| `walkBottom` | `2.3` | M | the same rule |
| `tramBottom` | `2.86` | M | B: the board's lower edge |
| `distantBottom` | `2.73` | M | E |

## Mounting and colours

- A tram head stands on the car signal's mast most often (Výtoň, Bělohorská, Dejvice), on its own post (Evropská, Modřany),
  on a traction mast (Trojská) or an arm of its own over the track. None hung from a span wire. On a shared mast it is above
  its call signal on the track's side, the car head beside it on the lane's.
- An arm's head has its lower edge at least 5.20 m over the carriageway by the same two designs; 4.8–6.3 m seen.
- Housings are black on the newer photos; in 2006 many had black doors and light grey backs (V).
- Lit colours, the middle of EN 12368's boxes brought into sRGB: red `0xff1a0c`, amber `0xff7900`, green `0x00ff9c`. The
  game's amber `0xffb000` and green `0x2bff6a` are too yellow. Tram lamps: LED `0xfffdf4`; bulbs behind clear lenses
  `0xffc98a` (V reads `0xf5e1ab` with an orange rim). The call signal stays `CALL_LIT`. Unlit LED lenses are a nearly
  colourless dark grey (B).

## Not known

- ČSN 73 6021 (placing) and ČSN 36 5601-1 are paid and were not read: their figures come from designs that quote them.
- No Prague drawing of the tram board, Eltodo's housings, the contrast board or TSK's post diameters was found.
- The mix of old and new tram heads today: the Commons photos end in 2016; the maintainer's of 2026 show the new board at Okrouhlická, Chmelnice
  and Orionka.
- Which tram heads still have warm lamps, if any: B (2010) shows them red-orange. On the maintainer's photos of November and
  December 2026 they are white (Okrouhlická, Chmelnice, Orionka), as the decree and Siemens say. `tramPost({ bulb: true })`
  draws them warm.
