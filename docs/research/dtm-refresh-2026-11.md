# What a refresh of the street survey would change (2026-12-23, #63)

The pinned survey packages (`raw/dtm/`, `raw/dtm-di/`) against the state of 2026-11-30. All 20 of our districts, sets
2 and 3 (streets) and 7 (tracks): 60 packages, 460 MB, read outside the store. Asked for by the maintainer on
2026-12-23 to prepare an update. Nothing was pinned or rebuilt.

## Verdict

**Take November in with the next full rebuild. It is not worth a rebuild of its own.** One month changed 0.65 % of the
survey's records, and beside the tracks three places matter: the new stop Hodkovičky, the rebuilt square at Strašnická
and the ramps at Těšnov. The tracks got heights at Staroměstská.

**The heights are better where something was surveyed anew, and only there.** Almost everything else that calls itself
more accurate has kept its old heights and got a better label.

**One thing has to be done first:** November has an area type our build does not know, and it would stop on it (see
[Before a refresh](#before-a-refresh)).

## How many changes

17 districts from October to November; Praha 15, Slivenec and Štěrboholy are already at November in our snapshot. Of
4,940,322 records:

| | Records | Share |
|---|---:|---:|
| new | 8,651 | 0.18 % |
| gone | 7,693 | 0.16 % |
| moved | 1,063 | 0.02 % |
| same place, other heights | 22 | – |
| same shape, another label (mostly the accuracy class) | 14,874 | 0.30 % |

About 1,600 of the new and gone ones are not changes of the city. They come with the format of November: 707 lines of
technical structures left the survey, and some 900 fittings, dams and ponds got records of their own.

| District | Records | New | Gone | Moved | Changed within 25 m of a track | Height class better | worse |
|---|---:|---:|---:|---:|---:|---:|---:|
| Praha 6 | 723,861 | 1,373 | 1,153 | 140 | 270 | 2,806 | 252 |
| Praha 4 | 733,592 | 1,170 | 887 | 184 | 267 | 368 | 111 |
| Praha 8 | 492,438 | 860 | 979 | 189 | 507 | 2,337 | 114 |
| Praha 9 | 261,690 | 794 | 593 | 35 | 72 | 17 | 4 |
| Praha 10 | 474,388 | 745 | 628 | 45 | 433 | 23 | 20 |
| Praha 5 | 583,253 | 658 | 450 | 75 | 63 | 187 | 37 |
| Praha 12 | 267,713 | 444 | 683 | 39 | 59 | 401 | 67 |
| Praha 14 | 243,097 | 505 | 492 | 91 | 0 | 109 | 34 |
| Praha 3 | 194,008 | 468 | 412 | 82 | 31 | 28 | 2 |
| Praha 17 | 71,286 | 464 | 437 | 10 | 3 | 224 | 69 |
| Praha-Libuš | 74,592 | 361 | 281 | 48 | 0 | 95 | 25 |
| Praha 7 | 122,773 | 218 | 165 | 11 | 74 | 585 | 8 |
| Praha 13 | 234,663 | 116 | 230 | 42 | 0 | 9 | 1 |
| Praha 1 | 171,783 | 157 | 83 | 26 | 31 | 147 | 1 |
| Praha-Zličín | 63,425 | 176 | 65 | 10 | 0 | 9 | 14 |
| Praha 2 | 148,483 | 89 | 76 | 20 | 31 | 7 | 1 |
| Praha-Troja | 79,277 | 53 | 79 | 16 | 0 | 4,200 | 3 |

## Are the heights better?

- **By the label, yes: 11,552 records got a better height class and 763 a worse one.** Mostly from class 5 (0.35 m) to
  class 3 (0.12 m).
- **By the heights, no: 11,442 of the 11,552 have the same heights as before**, to 5 mm. The keeper rated them anew.
  4,200 of them are in Troja alone, over half of them terrain edges. We gain nothing we could draw.
- **New records are better than the ones they replace.** Of the new lines and points with a class, 74 % are class 3 or
  better; of those gone, 22 %. This is the real gain, and it is where a street was rebuilt or surveyed again.
- **A few errors were corrected**: 22 records kept their place and got other heights, typically by 4.6 m. Their
  distance from the lidar ground fell from 0.40 m to 0.07 m (median).
- **The whole hardly moved**: 17.7 % of the lines and points with a class were class 3 or better, now 17.9 %. The
  vertices without any height (4 % of all) stayed as they were.

## Where it shows

1,841 changed records lie within 25 m of a track, in 122 places. Three of them hold 1,153.

![The three places on the orthophoto of April 2026: red what is gone or moved from, cyan what is new](../reviews/63/changed-places-2026-11.jpg)

*Aerial photo and survey © IPR Praha, CC BY 4.0.*

- **Hodkovičky** (line 17 at (-2378, -7404)). The stop is newer than the photo of April 2026, which shows bare track.
  Our platforms there are laid from OSM by rule. November has them measured: two platforms 87 and 90 m long with their
  walls, stairs, shelters and the crossing between them. Within 8 m of the track our ground is typically 0.40 m off
  the new points, at 61 % of them over 0.3 m.
- **Strašnická** (4695, -2271). The square beside the stop was rebuilt: new kerbs, paths and sidewalks, nearly all
  class 3. Our ground is typically 0.09 m off within 8 m of the track.
- **Těšnov** (1202, 411). The ramps, the walls and the tunnel's mouth are redrawn. Most of the new lines are of class
  5 or unknown, so this is a better drawing, not better heights.
- Smaller: Výstaviště, Štěpničná, K Barrandovu by Geologická, and lamp and wire posts rated anew along Na Petřinách
  and Bělohorská.

**Track axes** (set 7): 11,926 records become 11,922. One place matters, náměstí Jana Palacha by Staroměstská: 23 axes
were replaced by 22 in the same place, now with heights on all 291 m where there were none. Our track there lies
typically 5.5 cm over them (at most 33 cm). Half of the city's track axes still have no height: 188.3 km of 377.5 km
before, 188.0 km now. All 11 track records that `data/truth.json` names are still there.

## Before a refresh

1. **The area type `010000038103 Rozestavěná plocha`** (land under construction, new with JVF 1.5.0.2) is in
   `tools/zps_layers.py` now, left out, so the lidar has the ground there. `dtm.py` stopped on it before. All 20
   November packages pass the table. There is one such area, 1 m² in Praha 5, 242 m from any track.
2. **Compare the sources' months** (`python -I tools/dtm_packages.py --dates`) and take the GeoPackages unless DMVS is
   ahead ([decided 2026-12-23](dtm-download-formats.md#geopackage-or-jvf-from-dmvs)). A refresh now takes every
   district held, the three of the city outside the five lines' table too, and replaces a JVF pair as well.
3. **Keep October's packages in the store.** The 707 lines of technical structures (`Průběh technologické konstrukce`,
   road gantries among them) exist nowhere else: the new gantry layer of set 7 has 83 of them. No tool reads them, and
   65 are near a track.
4. **Compare again on the day**, by then with a newer month: `python -P -E tools/dtm_months.py --new DIR`. It takes
   about 10 minutes.

## Would JVF's 3D outlines make the heights better?

No. JVF gives each area an outline with heights, which the GeoPackage leaves out (`Obvod3D`). Compared at 1.58 million
vertices with the heights the build has made from the lines around the areas:

- At ground level 87 % are equal to 2 cm. Where they differ by over 0.2 m, ours is nearer the lidar at 57,568 vertices
  and the outline at 18,360. (Ours are cleaned with that lidar, so this favours us; but it shows the outline carries
  the same errors as the lines.)
- On bridges the outline often has the height of the ground below: the tram track on the viaduct by Krejcárek 10 to 12
  m too low, the railway over Sokolovská 12 m. Ours has the deck.

So this is no reason to choose JVF.

## How it was measured

`tools/dtm_months.py` compares each record with itself by its ID, which the survey keeps from month to month. A record
that went and one that came with the same shape count as the same. "Near a track" is 25 m from a track of
`data/city.graph.json`. The distance from the built ground was measured on the published tiles at main 8567de28, for
new points of class 3 at ground level.
