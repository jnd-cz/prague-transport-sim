# The track in the road: the bed's surface and the rails (#1407)

Status:
- **Decided by the maintainer (PR #1409, 2026-12):** the bed of a track embedded in asphalt keeps the road's own colour
  (`#55565a`): it is the road's surface. The groove and the rail's darker sides stay.
- **Proposed here (Claude Code, 2026-12-23):** the look below, a prototype behind `?line=city&bed=1`
  (`src/trackSurface.js`). Without the switch nothing changes and nothing more is fetched. No data was rebuilt.
- **Decided by the maintainer (2026-12-23):** the rails mirror the sky, and the drawn sheet, not the one cut from photographs. The look as the
  default is not decided: what it waits for is under [Before it is the default](#before-it-is-the-default).
- **Asked for by the maintainer (2026-12-23):** a junction as one continuous area of setts, and the stones cut better at switches, curves and
  where tracks meet at an angle ([Junctions](#junctions)). Before that: textures made from their own photographs where usable, and drawn ones after the
  photographs' look; the setts of more than one kind, those at junctions weathered grey.

## Why

A track in a road reads as missing: the bed is one flat colour, the same as the road's, and the rails are two thin lines
that fade a few tens of metres ahead. Setts, panels and grass differ by colour only. The data are right (#1407's
measurements), so the picture has to say it.

## What a driver sees

Read on IPR's tram standard (its photographs, looked at and not copied), and on the city's orthophoto of April 2026.
Factors are light against the bed beside it.

| | Seen | Drawn |
|---|---|---|
| **The rail's head, by day** | 1.2-1.5 in even light; 2-6 where it mirrors the sky, about 7 against a low sun. Often one rail of the two is bright and the other dark | mirrors the scene's sky, more at a flat look |
| **The groove** | 0.2 of the bed up to 5 m, about 0.8 at 20 m, gone at 26 m | as today: its share of the rail strip's texture (#1409) |
| **By night, under lamps** | the head 2.3, the groove 0.34 | the head keeps its gloss for the lamps; the mirrored sky is dark with the sky |
| **In the wet** | far asphalt 3.5 times as light as near | asphalt darkens as the road beside it (0.8), not as the other beds (0.62): it showed as a dark band. No sheen on either; the rails keep their dry gloss |
| **Asphalt** | the road's own surface to the rail: no seam between or beside the rails | plain, as the road beside it: no grain or spots, which would end at the bed's edge as a strip (#1409) |
| **Setts of a street** | rows across at 0.18 m, one course along both sides of each rail, dark open joints; ochre, pink and blue-grey stones side by side | the same |
| **Setts of a junction** | rows at 0.195 m, worn smooth, the joints filled and pale; all grey | the same, where `data/city.styles.json` has the setts for a junction or a road crossing (`junction`, 18.1 km) or by an answer of the maintainer's (`surface`, 0.6 km): both are greyer than asphalt on the orthophoto |
| **Where tracks meet** | the rows run straight across both tracks of a street. In a junction one course of stones runs along both sides of every rail, the rows end at it, and where two rails come too near each other for a stone there is flat steel. All of it is one field, with what lies between the tracks | the same |
| **Panels** | 6.00 m long (± 0.03) and 2.4 m wide (± 0.1) at four places; a thin dark joint | the same |
| **Grass** | darker over the last 10 cm to the rail | the same |
| **Open ballast** | sleepers 0.66 m apart, 0.15 m of each bare | the same |

### The stones, measured

On the maintainer's photographs of October to December 2026, laid flat to scale by the track's gauge (the eye comes out 1.6-2.0 m over the ground on all of them, which is right):

| | Rows | A stone across the track (10 %, middle, 90 %) | Joint's light against a stone's | Spread of light | Spread of ln(red / blue) |
|---|---:|---:|---:|---:|---:|
| Radošovická, street | 0.18 m | 0.16, 0.21, 0.26 m | 0.30 | 0.13 | 0.16 |
| Olšanská, street, relaid | 0.18 m | 0.16, 0.20, 0.29 m | 0.15 | 0.10 | 0.16 |
| Náměstí Míru, junction | 0.195 m | 0.14, 0.19, 0.28 m | 0.44 | 0.10 | 0.06 |

(Measured once by hand on the photographs, which are not in the repository: 50-100 stones a street.)

**The city as a whole agrees** (`tools/track_colours.py`, on the orthophoto of April 2026). Red against blue is 0.95 of that of the asphalt
within 200 m at junctions and crossings (4,688 places), 0.93 where the maintainer answered setts (139), and 1.02 in streets (8,425).
So the first two are greyer than asphalt and the streets' about like it. It is a rule for most, not for all: some streets' setts are
grey too (Vodičkova), which the data do not tell apart.

**Two things said here before were wrong.**

- *The setts keep today's brown.* That compared the brown with the orthophoto as it is, whose light is warm: its asphalt is warm too.
  Against the asphalt beside it, today's brown (`#7a7268`) is redder by 1.59, the city's setts by 1.02. The setts are now near grey
  (`#757371` in streets, `#737373` at junctions), as light as before.
- *Asphalt has seams.* They were measured on one street. Across 34,156 asphalt places on the orthophoto the bed's light has no
  line between the rails (a place is darker than its surroundings there in 2 of 100), and photographs of eight streets show none.
  They are gone.

No photograph of rails from a cab at night beyond 20 m, of rain-wet track or of anything beyond 60 m was found: there
the drawing follows from the material, not from a picture.

## Junctions

The build lays a bed along each track by itself, in that track's own style. In a junction that leaves road showing between the tracks, and
stretches of asphalt where the orthophoto has setts. `tools/junction_setts.py` finds both, and the page draws what it writes.

**Where a junction is.** From fork to fork: the tracks' stretches where two lie nearer than a street's two do, 2 m on at each end, and what
is between two such stretches of one track within 40 m.

**Which asphalt becomes setts.** Only what something tells to be setts, stretch by stretch:

| Asphalt in the 106 junctions of setts (data of 26 December, #1569) | Metres of track | |
|---|---:|---|
| The maintainer answered asphalt | 182 | stays |
| The orthophoto reads as asphalt (`tools/style_reading.py`, #1498) | 419 | stays |
| It reads as setts | 1,233 | becomes setts |
| It cannot be read, and what was read in that junction is setts by 10 to 1 | 698 | becomes setts, with the rest |
| It cannot be read, and that is not so | 491 | stays |

A junction is of setts where they are then more than half of its paved beds: 106 of 248. The rest are left as built. 5,557 m² turn, in 30 junctions.
A reading is not a fact: of those #1498 checked, the ones sure of setts were right 20 times of 20, of asphalt 9 of 12. Its cards ask the
maintainer; an answer goes in the styles, and the rule then follows it.

**The first version of this rule was wrong** (8832b644, found by review). It took a junction for setts from 35 % on and turned all of its asphalt:
7,200 m², 182 m of track against the maintainer's own answers.

**The area** is the beds of setts, 59,777 m² in all, with 3,735 m² of road between them: gaps up to 4 m between two beds side by side, less where they run
apart, and holes no wider than 9 m. A larger hole keeps its own surface, as the asphalt triangles at two of the junctions looked at do.
Only a street's surface is taken: never an island, a platform or a pavement.

**Not every junction is one surface.** 83 of the 106 have no asphalt left in them, 23 have. In 31 a leg lies in grass, ballast or panels
(5,198 m²): it keeps its own bed and is no part of the area.

**The stones.** No stone is cut in the mesh. Each vertex in a junction also carries its place in the frames of the two rails nearest to it, and the
drawing decides at each pixel:

- within 0.24 m inside a rail and 0.27 m outside it: the course of single stones along that rail, whichever track's it is;
- where two such courses meet: a joint halfway between the rails;
- between two rails less than 0.26 m apart: steel;
- elsewhere the rows. Between a track's rails they are its own, between two tracks the longer run's, past the outer track that track's. The border from
  one to the other is a clean line.

So at a switch, in a curve and at a crossing the rows are cut at a course of stones along a rail, as the pavers do it, or along that one line. Over 26 tiles
with junctions 98.3 % of the courses' area is drawn so; the rest lies in triangles that reach three rails.

**It is a prototype's way.** The areas are in a file the page reads (`assets/track/junctions.json`, 161 KB, 58 compressed) and the page cuts the
street's triangles along them. A file of another build of the net is not used, and the console says so. In the end the build is to do both: the styles in `tools/track_styles.py`, the areas in
`tools/ground_partition.py`. **Not yet:** the styles also decide the track's lift, the bed's width and the heights, so it takes a full rebuild, and players
without the switch would see more of today's brown setts. It waits for the answers on #1498's cards and for this look as the default.

## How it is drawn

| | Triangles added | First load | A tile | Junctions | |
|---|---:|---:|---:|---|---|
| A strip with its texture over each track | two for each metre or two of track | the sheet | none (from the edges) | strips overlap and flicker | no |
| Detail in the world's frame, by position | none | the sheet | none | clean | no: rows, joints and seams must follow the track |
| **The ground's own bed in the track's frame** | cuts where two tracks' beds meet | the sheet | (d, s) a vertex | the main track's rows run on, the branch's begin beside them | **chosen** |

**The frame.** Each vertex of the bed gets (d, s): metres across from its track's line and along it. One frame serves the whole net
(`src/trackSurface.js` TrackFrame), by what the maintainer's photographs of junctions show:

- s runs on through the nodes. The edges are joined into runs, each with the one that goes on straightest.
- A track beside a longer run, or leaving it at a switch, takes that run's s where the two beds meet, or its mirror image where the two are
  drawn in opposite ways. It moves by whole rows at most (0.18 m of setts, 6 m of panels). So a street's two tracks have
  one course of rows and one line of panel joints. Of several longer runs beside it, it follows the nearest.
- Outside junctions, within 1.05 m of a longer run's line (its rail and the course beside it) the bed is that run's, else the nearest track's.
- The triangles are cut where the bed goes over from one run to another, or from a street's setts to a junction's. The outer parts of a layer are
  mirrored, so halfway between two tracks the one's stones meet the other's as they meet themselves.

Whether the rows meet, over the whole city (`tools/track_look.py`, run.json `frames`). Rows of setts are 0.18 m apart, so some meet by chance; the
measure used here before, "within 5 cm", would have passed 55 % of them so, and it counted asphalt, which has no rows.

| Rows within 2 cm | By chance | Halfway between two tracks | Where a branch goes over to its own rows |
|---|---:|---:|---:|
| Setts, street | 22 % | 84 % of 1,555 places | none left |
| Setts, junction | 21 % | 82 % of 326 | one place |
| Panels | 1 % | 93 % of 965 | 4 of 7 |
| Grass | 1 % | 96 % of 1,122 | 5 of 6 |
| Ballast | 6 % | 94 % of 1,959 | 87 % of 38 |

**Places inside a junction's area are left out:** 657 between two tracks and 314 at switches, nearly all of the setts' switches. There the page draws by the
rails and not by this frame: a course along each rail, the rows ending at it. An earlier version of this table counted them and gave the setts
almost 90 % at switches, of rows that nobody sees. Two tracks with another bed each (1,827 places) or at more than 18° (891) are left out too: their rows
cannot meet. Of the setts that miss, most are 2 to 5 cm off where the two are not quite parallel, or belong to a track between two others, which can follow only one.

**The sheet.** One picture of five layers (a street's setts, a junction's setts, panels, grass, ballast), each 3.6 m
across and up to 6 m along. A layer is a factor on the bed's colour with a mean of 1, so its mipmaps give the plain colour far
off. It holds the light and, for the setts, the colour from stone to stone. The page makes the slopes for the light from the
same picture. The setts' own colours are in the sheet's description, the others' in `src/groundDraw.js`.

**Drawn, or cut from the photographs?** Both were made and looked at in the game. The photographs' setts are a little richer
near the cab, but that sheet weighed 217 KB for the drawn one's 153 at the time, a stain comes back every few metres (on panels every 1.35 m),
and no photograph is close enough for asphalt or grass. Once the drawn stones had the photographs' sizes, joints, grain and colours
the two looked nearly alike from the cab, by day, in rain and under lamps. **The drawn sheet was chosen.** The other is not in the repository: it exists only in this issue's worktree, in `reports/1407/photo-set/`.

**Its size.** Grass and ballast weigh most and show it least, so they have half the texels: 153 KB became 79.

| Texels across a layer | The file | On the graphics card | A texel |
|---:|---:|---:|---:|
| **512, grass and ballast 256** | **79 KB** | **7 MB** | **7 and 14 mm** |
| 256, those 128 | 20 KB | 1.7 MB | 14 and 28 mm |

**It is not waited for.** The page fetches its description (0.2 KB) before the first tile and the picture beside the tiles. Until it is there the beds are their plain colours.

**The rails.** Their strip and texture stay (`src/railStrip.js`). The material adds the scene's sky colour, mirrored by the
head only: 0.28 of it seen from above, 0.5 at a grazing look. The gloss in the wet that the line game gives its rails
(roughness 0.2 for 0.4) was tried and dropped: it narrows a lamp's glint, and on the wet night's pictures the head at 20 m fell from
4.3 to 2.6 of the asphalt's light.

## Cost

| | Today | With `bed=1` |
|---|---:|---:|
| First load, compressed | | +152 KB: the sheet 79 KB, the junctions' areas 58 KB, the code 14 KB. The sheet is not waited for. Without the switch +0.3 KB. With every tile's pattern from the build the areas are not fetched: +94 KB |
| Files of a tile | | none; from the build +1.9 KB at the median, 109 KB at the most (below) |
| Triangles, draw calls | | one draw call more for a tile with a filled junction; bed vertices +61 % over the tiles round four large junctions (+31 % without the junctions' areas). **The tile with the junction itself 2.0 to 2.9 times** (Palmovka 30,943 to 90,908; by the review, with the first areas), triangles +32 to 58 % |
| A bed vertex | 36 bytes | 61: its place on the track, its layer, its place by the two nearest rails |
| Graphics memory | | +7 MB for the sheet |
| Page's time a tile, once, on the thread that draws (a fast PC) | | **median 11 ms, one in ten over 290, the longest 800** (26 tiles at four large junctions), all of it in one frame, when the tile comes into view and again when it comes back after it was dropped. Without the junctions' areas a mean of 22. The net's frame 0.3-0.6 s at the start |
| the same with the pattern from the build | 1-2 ms | **1-3 ms**, no frame at the start; the ground's worker 2-51 ms a tile more (ten tiles, an RTX 4070 laptop, where the page's own way took 7 to 1,690) |
| A tile's bed with the pattern from the build | | 15 to 41 % fewer vertices than the page's own cuts, a draw call fewer on seven of ten tiles |
| A frame's graphics time, 3840 × 2160, Dlabačov | 1.29 ms | 1.39 ms |
| the same, Plzeňská | 1.26 ms | 1.43 ms |
| the same, 1920 × 1080 | 1.19 and 0.73 ms | 1.17 and 0.74 ms |

The graphics times were taken by hand with the first sheet (five layers, grey) and not again. The setts' colour adds one multiplication a pixel and no
texture read. They are an Arc A770's, the materials switched frame by frame in one page. At 1920 × 1080 the difference is
under what the measurement shows; by the pixels of the large picture it would be 0.03-0.04 ms.

**Not measured on an N100.** Its graphics has about 1/60 of this card's arithmetic (24 units against 512, at a third of
the clock), which would make it 2-3 ms of the 33 ms a frame has at 30 a second. That is an estimate. It is to be measured
there before the look becomes the default; fewer samples at a flat look (`anisotropy` 8 to 4) is the first thing to give.

The free ride at Brusnice (`tools/cityframe.py --free --from U46Z2P`; main, branch, branch, main) took 3.9, 3.6, 2.5 and 2.5 ms a
frame: main differs from itself by more than from the branch, so it shows no cost and no gain.

## What the rails gain

The light of a head against the bed inside it, the track's own rails 20 m ahead (left / right), on the cab's pictures (`tools/track_look.py --rails`):

| | Asphalt, Plzeňská | Setts, Dlabačov | Panels, Radlická |
|---|---:|---:|---:|
| Day, today | 2.7 / 2.5 | 1.9 / 1.7 | 1.0 / 1.0 |
| **Day, `bed=1`** | **5.7 / 5.5** | **3.4 / 3.1** | **1.2 / 1.3** |
| Rain, today | 3.7 / 3.6 | 2.5 / 2.3 | 1.0 / 1.0 |
| **Rain, `bed=1`** | **6.4 / 6.3** | **4.6 / 4.4** | **1.8 / 2.0** |
| Night, today | 2.7 / 2.6 | 1.4 / 1.4 | 1.0 / 1.0 |
| **Night, `bed=1`** | **2.7 / 2.7** | **1.4 / 1.3** | **0.8 / 0.8** |
| Wet night, today | 4.3 / 4.3 | 2.2 / 2.2 | 1.1 / 1.2 |
| **Wet night, `bed=1`** | **3.4 / 3.4** | **2.2 / 2.2** | **1.1 / 1.1** |

By night the rails gain nothing: they were as light as the photographs' (2.3) on asphalt already, and on panels the head is as
light as the concrete and only the groove marks it. On a wet night the asphalt bed is lighter than today, so the ratio
falls; the head's own light is the same.

**On three.js r188** (the merge of #1482 with this branch; the left rail 20 m ahead):

| | Asphalt, Plzeňská | Setts, Dlabačov | Panels, Radlická |
|---|---:|---:|---:|
| Day: r160 / r188 as in #1482 | 5.7 / 5.7 | 3.4 / 3.4 | 1.2 / 1.2 |
| Day: r188's own light alone / with this look's sky too | 4.2 / 7.3 | 2.6 / 4.2 | 0.9 / 1.6 |
| Rain: r160 / r188 as in #1482 | 6.4 / 6.4 | 4.6 / 4.6 | 1.8 / 1.8 |
| Rain: r188's own light alone / with this look's sky too | 5.6 / 9.1 | 4.2 / 6.5 | 1.6 / 2.7 |

## Before it is the default

1. **The junctions' styles are settled:** the maintainer's answers on #1498's cards. Národní divadlo and Újezd are answered (2026-12-24): setts all
   through both, panels on most Legií between them, asphalt on most of Národní. It is in `data/truth.json` (`trackStyles`) in place of the older answer,
   asphalt from Újezd to Národní třída, and shows after a rebuild. With it laid by the build's rule on the edges there, both junctions come out without
   any asphalt (738 and 679 m² of setts), the other 246 as they were, and 30 m of the 182 m in the table above are left.
2. **The build writes the junctions and the beds' place on their track:** done (next section), and shows after a rebuild of the ground. Until then a tile
   with a large junction stops the picture for up to most of a second or more when it comes into view: too long for a drive.
3. The frame time on an N100.
4. The rails' mirrored sky shut off under roofs, and the look on bridges' decks (6.9 km of track on 84 spans, 2.6 km of it panels).
5. The browser matrix and the smoke drives.

## What the build takes over

What can be worked out before goes in the build (the maintainer, 2026-12-06), and the net's frame is the same for every page. So the ground's
build writes each bed corner's place on its track, (d, s), into the tile's ground file (2026-12-31, #1407; the format: `tools/track_pattern.py`).
The other way, the page's ground worker, would have cost no bytes, but its work on every visit and 0.4 s at the start.

- **The frame** (`tools/track_frame.py`, `data/city.trackframe.json`, 1.5 MB, not sent to the page): each edge's run and s, and the junctions'
  areas. It is the page's frame in Python: the same run and direction on all 2,582 edges, d and s on 60,000 places the same but one.
- **The borders are cut into the finished ground,** not given to the triangulation as lines. As lines they would have moved the ground's heights
  between them. Cut afterwards every new corner lies on the triangle it cuts: over the 260 tiles with a bed the ground moves 1.4 mm at the most.
  The first try moved it 23 mm at one place, where a corner rounded to a mm fell beside the side of a bank 36 cm high over 5 mm.
- **A border between two tiles is cut the same from both sides,** also where they are built in two blocks: of 721 such borders none differs that did
  not before.
- **A tile without it goes the page's old way,** so old and new tiles can stand side by side. Only when `data/tiles.json` says that every tile has it
  does the page leave out the net's frame and `assets/track/junctions.json`.

| The 260 tiles with a bed | Median | One in ten over | Largest | All |
|---|---:|---:|---:|---:|
| Ground file, before | 401 KB | 635 KB | 1,223 KB | 110.4 MB |
| with the pattern | 425 KB | 692 KB | 1,430 KB | 116.8 MB |
| Compressed (brotli 9), before | 257 KB | 407 KB | 777 KB | 70.3 MB |
| with the pattern | 266 KB | 437 KB | 875 KB | 72.5 MB |
| More, compressed | 1.9 KB | 23.5 KB | 108.4 KB | 2.2 MB (+3.1 %) |

The city's other 606 tiles have no bed, or beds in asphalt alone (31 tiles), which stay plain; they grow by 0.3 KB at the most of the 17 looked at.
With today's look nobody sees the pattern but everybody loads it. The build of the ground takes about 15 minutes more over all its blocks (57 before)
and no more memory (7 GB for the largest block).

The areas in the build are those of `tools/junction_setts.py` by the built styles and the orthophoto's kept readings (the maintainer, 2027-01-01).
The readings are committed (`reports/review/track-style-readings.json`), and the styles read them too. The first tiles with the pattern were built
without them. On the data of 1 January 2027:

| The junctions' setts | m² | Of the prototype's 59,779 missing | Laid that it has not |
|---|---:|---:|---:|
| without the readings (the tiles of 1 January) | 60,344 | 3,246 | 3,811 |
| with them | 63,471 | 338 | 4,031 |

The readings add 3,266 m² at 26 places (421 at Otakarova, 614 at Vozovna Střešovice) and take 138 away at 10. What the prototype has not is not
their doing: nearly all of it is setts settled by facts and pieces after its file was written (2026-12-26), as at Národní divadlo (150 m²).
This page said otherwise before.

## Limits

- Panels are drawn at one length, 6.00 m. Joints 1.36 m (Na Poříčí), 1.43 m (Chodovská) and 0.70 m (Hlávkův most) apart exist and
  would need their own layer and a fact in the data that says where.
- Setts are of two kinds. The small ones by the Castle (rows at 0.108 m) and the large sawn ones at Muzeum have none,
  nor do grey setts away from a junction.
- A panel's joints start where the run does, not where the street has them. All panels are one drawing, and every layer repeats each 4 or 6 m.
- A bed's edge cuts the stones: no border course is drawn, because nothing says there where the edge runs along the track.
- Wet stones have no sheen: no surface of the game has one, and the road beside would show it missing.
- **The rails mirror the sky under a roof too.** 1.4 km of the net is in tunnels and 16.8 km in depot halls
  (`data/city.structures.json`), and some runs under bridges. The day's light of the game reaches there as well, but a head shows it
  more. The build is to write it into the rails.
- Tracks on bridges' decks (6.9 km) have their style's strip in its plain colour (#1569), not this look: where setts run onto a deck, their colour changes
  at its end. The prebuilt lines' page keeps today's look.
- Along 1.0 km of bed with rows the rows are more than 20 % closer or wider than drawn, where a track is brought to another's rows.
- In a junction's open field a thin second joint shows here and there, where the drawing is turned back.
- The game has no night. The night pictures are lit by stand-in lamps of `tools/track_look.py`.
- **three.js r188 (#1482) mirrors the sky by itself.** With that pull request as it is nothing changes: it puts the old light back, and the rails
  measure the same as on r160. Without that bridge the two add up and the rails' share here has to come down (below).
- At a junction the bed's outer edge follows the tracks' beds, so it wavers where they end one after another.
- From above the field shows its drawing again every 4 m. From the cab it does not.

## Sources

IPR's tram standard, `raw/reference/ipr-katalog` (read, not shipped; [surface textures](../research/ipr-katalog/surface-textures.md));
the city's orthophoto of April 2026 (read, not shipped); the maintainer's photographs of October to December 2026 (not in the
repository); [track surface sources](../research/track-surface-sources.md).
