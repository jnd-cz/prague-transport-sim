# Prague's street lamps along the tram network: types, dimensions, sources (2026-12-24, #1089)

What the lamps measure, for the models in `src/lampModels.js`, and what decides which of them stands at a point of the
city's archive (`tools/lamp_types.py`). The masts they share with the overhead line are in
[overhead-supports.md](overhead-supports.md).

Tags: **M** measured on the maintainer's photos, **S** a source states it, **E** an estimate read off a photo by eye.

The photos are the maintainer's own, taken from 23 October to 19 December 2026, cited by date; no picture of them is in the repository. Heights come
from the horizon (the phone's camera taken as 1.6 ± 0.1 m over the ground, its lens 2,658 pixels at 4,000 × 3,000) and, on
an overhead mast, from the mast's own steps (3.3, 5.85, 8.5 m). Both are good to about a tenth.

## The types the photos show

| Type | Where it stands | Photos | Drawn as |
|---|---|---|---|
| swan-neck pipe with one luminaire, on its own column with a cast shell at the foot | the most common one: Nad Trojou, Myslbekova, Olšanská (grey), Na Slupi and Moráň (dark green) | 31 October, 8 November, 5 and 12 December | `crook` |
| the same head on an overhead mast | all along Hartigova, on both sides | 10, 12 and 29 November, 3, 6 and 18 December | `head` |
| level arm on a dark green column | Na Poříčí, Mariánské hradby | 14 November, 5 and 12 December | `level` |
| two swan-necks at two heights, a V seen from above, on an overhead mast on the parapet | Štefánikův most | 7 November | `twin` |
| two long and two short swan-necks, the long ones tied by a bar, on an overhead mast | Hlávkův most | 7 November | `quad` |
| a hanging glass lantern under a wrought bracket, on a stepped green mast with a finial | Vítězná at Újezd; most Legií on ornate masts, with a simpler bracket | 14 and 22 November | `lantern`, `lantern-head` |
| a low post with a box luminaire, its foot in a concrete shell | the loop at Spojovací | 26 and 27 November | `park` |
| a box luminaire with a tapered glass bowl on a wire across the street, two to a wire or one in its middle, as the archive's point lies | Spálená, Lazarská, Vodičkova, Ječná, Jindřišská; Revoluční | sent on 27 December; 1 August, 22 November | `span` |

Seen and not modelled: two luminaires on a T (nábřeží Kpt. Jaroše, 7 November), three on one column (Karlovo náměstí,
31 October), leaning tapered dark poles (Trojský most, 8 November),
a globe on a post (Královský letohrádek, 6 December), lamps on walls.

**At night** every street lamp on the about 60 dusk and night photos looked at is warm orange. The phone balanced the white by
itself, so the colour is a look and no measurement. White light shows only in the stops' shelters.

**What the photos could not tell:** a height better than a tenth; how many lamps are LED, and what light the newer flat
luminaires give (none is on a night photo); the types of streets with no photo.

## What the sources hold

- **The city's archive** (IPR's survey points, `tools/city_points.py`) is the only source of the lamps' places: along the
  network 59,898 on poles, 395 decorative ones and 577 on buildings. A point has a code and an object's number, and in the
  second layer a year and an angle. **The angle (`uhel`) is 0 on all 39,420 points that have it**, so it tells no arm's way.
- **No attribute tells the type.** The decorative code does not either: it stands on 40 lamps along Bělohorská and 40 in
  Pod Dráhou, and four of the six lit masts photographed on most Legií are coded plain.
- **Against the overhead line's poles** (10,485): 2,042 lamps lie within half a metre of one, 2,215 within a metre, 2,735
  within two; 2,171 poles have a lamp within a metre. The photographed shared masts (Hartigova, both bridges) match at 0 to
  0.3 m, so within a metre a
  lamp hangs on the mast, as the feature layer already has it (`on`, `tools/features.py`).
- **Among themselves**: 1,319 lamps have another within half a metre, 2,561 within 1.5 m: one lamp in both layers, or a
  column and its luminaire.
- **IPR's booklet of street furniture** gives ranges (S): street lamps with an arm 8.5 to 9.5 m, post-top lamps about 8 m,
  historic ones 5 to 6 m, park lamps 3.5 to 4 m, new ones in RAL 7021. The photographed columns stand higher.

## Which type stands where

The rule is in `tools/lamp_types.py`, its order and figures there. The build writes each lamp's type, the rule's name
(`lampBy`), its mast and its way to the carriageway into the tiles; F8 paints every lamp in its rule's colour and
`tileObjects.lamps.counts()` counts them. Only the streets of `streetLamps` in `data/truth.json` are known from a photo. All others are the rule's guess.

## Lamps the orthophoto's reading takes away and adds

The archive is of June 2024. The reading of the 2026 photos (#1542, [lamp-reading.md](lamp-reading.md)) says which of its lamps are gone and
finds others. `tools/lamp_changes.py` decides what the build takes from it, on the maintainer's words of 31 December 2026: "I would
remove only those on the top (visible from above) level", and no unlit main streets. Its order and figures are in its own text.

- **Removed:** a lamp gone for every reader, or for the third where two differed, open to the sky by every source, and no main street dark by it: 1,901 of 2,076.
  The 175 others stay: 96 may lie under or beside another level, 45 would leave a main street dark, 23 the tram's own track off the street, and beside 11 one
  reader saw a lamp that no list has.
- **Added:** 3,033 finds: 2,663 marked `high` or `medium` (the blind check, PR #1656, has 58 of 59 of these right), 357 marked `low` that a third blind
  reader confirmed, and 13 lamps two readers saw beside a gone one.
- **Their type** follows what each was read as: a park's low post, a historic lantern, one on a wire, else the rules above. Form and height were
  not checked, so two arms on one column (209 finds) are drawn as the common lamp with one. Eighteen on house walls give light and have no model.
- **F8** paints a lamp added white (`lampBy: found`) and the place of one removed dark red (`gone`).

## Lamps on wires over the street, and none in the roadway

The maintainer, 27 December 2026: in Revoluční the lamps stood in the middle of the street, where they hang on wires between the
houses. `tools/lamp_wires.py` decides, before the rules above: which lamps in a roadway hang, on what wire, and which are left
out, since no column stands in a roadway. Its order and figures are in its own text.

- **What the archive has** for such a lamp is a point like any other. In Revoluční nine of the 16 lie 0 to 3 m from a track's
  middle, and eight have one of the lighting company's hooks on the house exactly opposite.
- **Against the orthophoto's reading** (#1542, tier 1, which says of a lamp whether it hangs): of the lamps in a roadway with a hook within
  18 m, 85 hang and 4 have an arm; of 441 without one none hangs, some 240 stand as columns and 185 are gone. So a column the
  reading saw keeps its type, and one nobody has read is left out and counted (`roadway`).
- **One lamp or two:** the archive has one point a wire. In narrow streets it lies in the wire's middle, in wide ones at a third.
  Second lamps the readers noted beside such a point lie a median 1.6 m from where the rule hangs one (28 of them, 27 on a wire with two).
  The maintainer confirms both on 27 December. By the points: pairs on 5 of 5 wires in Spálená, 3 of 3 in Lazarská, 16 of 20 in Vodičkova,
  20 of 20 in Ječná and 7 of 8 in Revoluční, a single lamp on 5 of 5 in Lidická, whose wires are 12 m long.
  Of 111 wires over tram tracks 101 have two; of the ten with one, five are in Lidická, three in Dlážděná and one each in Štefánikova and Revoluční.
- **What a wire is tied to** is a wall the page draws, 9.06 m over the street: the tiles' buildings are cut level there. OpenStreetMap's outlines, which
  the rule took first, miss the houses mapped as relations: of 643 wires tied to them 73 had an end more than 1.5 m from any drawn wall, and
  some crossed the street aslant to the next outline (the review of PR #1588). By the walls 611 wires hang, each end on one, and 82 lamps
  have none to hang from: at 64 a side of the street has no house drawn, at the others the only walls lie aslant along the street, behind a
  lower house, or lower than that. Ten would hold a wire tied 5 to 8.5 m up; all lamps hang at one height, so they are left out too.
- **A lamp left out still lights the street, but where the reading shows none** (the maintainer, 28 December 2026). The 385 `roadway`
  and the 82 `nowire` points are written as `light`: nothing is drawn, no glow either, and the light of a hung lamp falls from 8.4 m
  over the point, at 0.8 of the common lamp's power. So are the 70 where the reading saw the lamp stand 1 to 6 m off its point (`off`):
  no wire belongs there, and the lamp is there. The 208 where the reading saw none (`gone`) give no light. Counted as points left
  out with no lamp that gives light within 25 m: 177 with no light kept, 79 of them within 30 m of a track; 36 with the 70 taken
  for gone, as PR #1588's table counted; now 17, every one within 30 m of a track.
  `python -P -E tools/lamp_wires.py --dark` lists them by quarter and street ([map](../reviews/1089/dark-places.jpg),
  [where in the city](../reviews/1089/dark-overview.jpg)): four along Poděbradská before Nademlejnská, five on the yard's tracks
  south of Ústřední dílny DP, three in Na Pankráci (one by Pražského povstání, two on the track north of Pankrác), one each at
  Výstaviště, in Holyně, at Muzeum, in Radlická by Křížová and on Podolské nábřeží. The price: nobody has seen 467 of these 537
  lamps, and of the lamps read near the tracks 13 % were gone, so some light a place that is dark today. The 70 light from the
  archive's point, a few metres from where the lamp stands. On Trojský most the 67 points in a tram's way light the deck, where
  the lamps under the arches do.
- **Left for a look at each place:** lamps let into a structure. On Trojský most they sit under the arches (the maintainer), and the
  archive has 98 points there. The 67 in a tram's way are left out. The others keep the type of the rules by place: which of them are the
  bridge's leaning poles and which lamps of the arches is for the look there.
- **Not known:** the height of a single wire, so all hang at the median; which lamps are LED; the lamps of streets where the
  archive has none over the road (Jugoslávská, though a photo shows them).

## Christmas lights on the masts

Figures of light rope on a frame of flat grey tube, clamped to the lamp's mast or column at two places about a metre apart,
in the plane of the lamp's arm and on its side, over the roadway. Hung by 10 November, dark; lit on 29 November, the first
Sunday of Advent, and on every evening photo after it. The rope gives a warm yellow-white; the star has small cold white
lamps between its two outlines and along its tails.

| Figure | Where a photo shows it | Photos |
|---|---|---|
| star with two tails | Na Poříčí, every column in view on both sides | 5 December (dark), 12 December |
| comet with a face | Hartigova by Chmelnice | 10 and 12 November (dark) |
| flying angel over four rays | Hartigova by Vozovna Žižkov | 29 November, 6 December |
| girl angel | Hartigova by Vozovna Žižkov | 6 December |
| bell | Hartigova, east of Chmelnice | 3 December (dark) |

- The comet, the two angels and the bell look like children's drawings bent in rope: someone's own work. `src/xmasModels.js`
  draws figures of the same kind and size anew and follows none of their lines.
- Not known: how many more hang along Hartigova (the photos show four masts), what other streets have, the day they go dark.
  The masts of the girl and the bell come from the photo's own position, which strays some 15 m.
- Which lamp has which is `christmasLights` in `data/truth.json`. The game shows them from the first Sunday of Advent to
  6 January, by day as after dark (`src/season.js`, the maintainer on 30 December 2026, #1640).

## Dimensions the models use

Metres and degrees. `tools/test_street_lamps.py` compares each value with `DIM` in `src/lampModels.js`, and the geometry with it.

| Key | Value | Tag | Source |
|---|---|---|---|
| `column` | `[[0.159, 5.2], [0.133, 9.2]]` | M | Olšanská, 12 December: the step at half the height, the pipe's joint at 9.2 to 9.4; diameters E |
| `foot` | `[0.42, 0.34, 0.95]` | M | Olšanská and Na Poříčí, 12 and 5 December: 0.9 to 1.0 high |
| `armPipe` | `0.06` | E | the same photos |
| `crookCrest` | `10.5` | M | Olšanská: 9.8 to 11.6 by the camera's height |
| `crookReach` | `2.0` | M | the same |
| `levelTop` | `10.3` | M | Na Poříčí, 5 December: 9.6 to 11.0 |
| `levelReach` | `2.6` | M | the same |
| `levelStub` | `0.85` | E | the same: the thicker piece by the column |
| `luminaire` | `[0.75, 0.3, 0.17]` | M | Hartigova, 10 November, against the pipe and the mast's top |
| `bowl` | `0.1` | E | the same |
| `headCrest` | `2.2` | M | Hartigova, 3, 6 and 10 November and December, three masts: 1.22 to 1.34 of the mast's height |
| `headReach` | `2.0` | M | the same |
| `socket` | `1.6` | E | hidden in the mast |
| `twinCrest` | `[2.0, 1.3]` | M | Štefánikův most, 7 November |
| `twinReach` | `1.6` | M | the same |
| `twinSpread` | `35` | E | the same |
| `quadCrest` | `[2.6, 1.7]` | M | Hlávkův most, 7 November |
| `quadReach` | `[2.8, 1.6]` | M | the same |
| `quadSpread` | `40` | E | the same |
| `lantern` | `[[0.33, 4.6], [0.24, 8.5], [0.14, 11.0]]` | M | Újezd, 14 November, the whole taken as 11.5 (measured 10.5 to 12.5) |
| `lanternTop` | `11.5` | M | the same |
| `lanternOut` | `0.92` | M | the same |
| `lanternCrest` | `11.0` | M | the same |
| `globe` | `0.46` | M | the same |
| `globeAt` | `9.3` | M | the same |
| `park` | `[[0.114, 3.2], [0.076, 5.2]]` | M | the loop at Spojovací, 27 November; diameters E |
| `parkTop` | `5.3` | M | the same: 5.1 to 5.7 |
| `parkFoot` | `[0.36, 0.26, 0.8]` | M | the same |
| `parkBox` | `[0.42, 0.24, 0.16]` | E | the same |
| `spanHigh` | `8.5` | M | 45 lamps' shadows on two or three flights of the orthophoto (#1542's readers' notes): 7.8 to 9.1 for the middle half |
| `spanBox` | `[0.45, 0.31, 0.15]` | M | the photos sent on 27 December; along the street E |
| `spanRim` | `[0.48, 0.34, 0.025]` | M | the same, five lamps by their height over the horizon: 0.47 to 0.52; along the street E |
| `spanBowl` | `[0.36, 0.22, 0.12]` | M | the same; along the street E |
| `spanBar` | `[0.36, 0.036, 0.26]` | M | the same, by the rim |
| `spanSag` | `0.3` | E | the same: the wires run nearly level |
| `star` | `[5.5, 8.2, 1.25]` | M | Na Poříčí, 5 and 12 December: 2.55 and 2.85 high, from 5.5 over the pavement |
| `comet` | `[3.55, 6.05, 1.9]` | M | Hartigova, 10 November: from the camera's height and the mast of 8.5 |
| `angel` | `[4.5, 6.7, 2.3]` | M | Hartigova, 29 November and 6 December |
| `girl` | `[4.6, 7.0, 1.5]` | M | Hartigova, 6 December |
| `bell` | `[3.05, 5.35, 1.75]` | E | Hartigova, 3 December: a close-up only, its height by the mast's step |
