# The track in the road: the bed's surface and the rails (#1407)

Status:
- **Decided by the maintainer (PR #1409, 2026-12):** the bed of a track embedded in asphalt keeps the road's own colour
  (`#55565a`): it is the road's surface. The groove and the rail's darker sides stay.
- **Proposed here (Claude Code, 2026-12-23):** the look below, a prototype behind `?line=city&bed=1`
  (`src/trackSurface.js`). Without the switch nothing changes and nothing more is fetched. No data was rebuilt.
- **Asked for by the maintainer (2026-12-23):** textures made from their own photographs where usable, and drawn ones after the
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
| **Where tracks meet** | the rows run straight across both tracks of a street; at a switch the main track's rows go on to its own course of stones and the branch's begin there | the same |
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

## How it is drawn

| | Triangles added | First load | A tile | Junctions | |
|---|---:|---:|---:|---|---|
| A strip with its texture over each track | two for each metre or two of track | the sheet | none (from the edges) | strips overlap and flicker | no |
| Detail in the world's frame, by position | none | the sheet | none | clean | no: rows, joints and seams must follow the track |
| **The ground's own bed in the track's frame** | cuts where two tracks' beds meet | the sheet | (d, s) a vertex | the main track's rows run on, the branch's begin beside them | **chosen** |

**The frame.** Each vertex of the bed gets (d, s): metres across from its track's line and along it. One frame serves the whole net
(`src/trackSurface.js` TrackFrame), by what the maintainer's photographs of junctions show:

- s runs on through the nodes. The edges are joined into runs, each with the one that goes on straightest.
- A track beside a longer run, or leaving it at a switch, takes that run's s where the two beds meet. So a street's two tracks have
  one course of rows and one line of panel joints.
- Within 1.05 m of a longer run's line (its rail and the course beside it) the bed is that run's, else the nearest track's.
- The triangles are cut where the bed goes over from one run to another, or from a street's setts to a junction's. The outer parts of a layer are
  mirrored, so halfway between two tracks the one's stones meet the other's as they meet themselves.

Over the whole city, halfway between two tracks that go the same way, the rows meet within 5 cm at 87 % of the places (half within 0.5 cm,
nine tenths within 22 cm; `tools/track_look.py`, run.json `frames`). They are off where the run beside a track changes: the difference is
spread along the track. Tracks that cross at more than 18° have each their own rows, which end at the main track's course.

**The sheet.** One picture of five layers (a street's setts, a junction's setts, panels, grass, ballast), each 3.6 m
across and up to 6 m along. A layer is a factor on the bed's colour with a mean of 1, so its mipmaps give the plain colour far
off. It holds the light and, for the setts, the colour from stone to stone. The page makes the slopes for the light from the
same picture. The setts' own colours are in the sheet's description, the others' in `src/groundDraw.js`.

**Drawn, or cut from the photographs?** Both were made and looked at in the game. The photographs' setts are a little richer
near the cab, but that sheet weighed 217 KB for the drawn one's 153 at the time, a stain comes back every few metres (on panels every 1.35 m),
and no photograph is close enough for asphalt or grass. Once the drawn stones had the photographs' sizes, joints, grain and colours
the two looked nearly alike from the cab, by day, in rain and under lamps. **Proposed: the drawn sheet.** The other is not in the repository: it exists only in this issue's worktree, in `reports/1407/photo-set/`.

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
| First load, compressed | | +89 KB: the sheet 79 KB, the code 10 KB. Only the code and 0.2 KB are waited for. Without the switch +0.3 KB |
| Files of a tile | | none |
| Triangles, draw calls | | no draw calls; bed vertices +36 % (cut where the bed goes over from one track to another) |
| Graphics memory | | +7 MB for the sheet |
| Page's time a tile | | 28 ms on the thread that draws (30 tiles; a fast PC), once; the net's frame 0.4 s at the start |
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

## What the build takes over

The prototype finds (d, s) in the page, because no data may be rebuilt here. As the game's own there are two ways:

1. **The build writes them into the tiles' ground files.** With the first frame, on 13 tiles: the median tile 15.6 KB more compressed
   (+7.5 %), at the 90th percentile 39 KB, the largest 212 KB. The frame above cuts more triangles, so it would be more; if the ground is
   triangulated with the borders as edges (tools/ground_mesh.py does so for the rails and the beds' edges), less than cut here. To be
   measured on a place's build.
2. **The page's ground worker finds them:** no bytes, 28 ms a tile on a fast PC, off the thread that draws, and 0.4 s for the net at the start.

**Recommended: the first.** What can be worked out before goes in the build (the maintainer, 2026-12-06), and the net's frame is the same for every page.
It needs: the frame in Python, per edge its run and s (some 2,600 edges); two numbers a bed vertex in the tile format, whose version changes; the
borders as edges of the triangles; a rebuild of the ground. The tiles' files could then also say where a rail is covered (below). An earlier version of this page recommended the worker.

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
- Tracks on bridges' decks and the prebuilt lines' page keep today's look.
- The game has no night. The night pictures are lit by stand-in lamps of `tools/track_look.py`.
- three.js r188 (#1482) changes the light of the rails' standard material: their gloss is to be looked at again there.

## Sources

IPR's tram standard, `raw/reference/ipr-katalog` (read, not shipped; [surface textures](../research/ipr-katalog/surface-textures.md));
the city's orthophoto of April 2026 (read, not shipped); the maintainer's photographs of October to December 2026 (not in the
repository); [track surface sources](../research/track-surface-sources.md).
