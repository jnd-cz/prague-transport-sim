# Lanes between the kerb line and the traced paint: a trial (#1681), January 2027

Can the readings and the survey we have give lanes that follow the road's surface, or does that need a new reading? **Along the
streets they can: what is missing is code. Inside the junctions the painted guide lines were never read.** Tools: `tools/lane_ribbons.py`
(the pictures and the numbers), `tools/lane_trace.py` (the trial). Nothing of the build reads either; nothing was rebuilt.

"Today" is main's data of 1 January 2027 (lanes `f5b9b632`), "read" the build of #1497 (`abc829d1`, lanes `5737d9e2`), "trial" this method.

## What the readers had already recorded

- **Street readings (#1497)**, 5,335 pictures of some 50 m, 5,216 of them readable: besides the cuts across (`rows`), 22,234 painted lines
  (`lines`), each from where to where and split at its bends; 2,178 hatched fields and 571 islands. **The build takes the cuts alone**
  (`tools/carriageway.py` `Read`) and joins them by straight lines. So the shape of the paint was read and is not used.
- **Junction readings (#1505)**, 1,010 junctions: one cut per arm, arrows, stop lines, islands, which lane leads where. No painted line
  inside a junction: there the maintainer's "apparently not everywhere" holds.
- **The kerb** is in `data/city.dtm.json` as outlines. The build asks it in 0.5 m cells, which is the staircase in the pictures.

## The method

The kerb is the rim of the survey's road areas. Each painted line is looked for in the photo within 0.7 m of where the reader put it and
followed every 0.5 m. A lane is the space between two such lines, so two lanes share an edge. It goes round a marked island, opens or closes
where its line begins or ends, and ends at its own place on its stop line. A turn is the way of a 4.5 x 1.8 m car from there with the
steadiest bend that keeps 0.4 m from the kerb and off the turn beside it. The steps are in the docstring of `tools/lane_trace.py`.

## Nine stretches

Chosen for variety, not at random. Metres of lane edge off the road (parking apart) / metres over another lane / metres of driving lane under 2.3 m.

| Stretch (pictures) | Today | Read | Trial |
|---|---|---|---|
| Karlovo náměstí into Resslova, tight corner (`-320,-1196` `-327,-1236`; `-352,-1241@22:46` `-397,-1235`) | 46 / 0 / 0 | 39 / 30 / 0 | 9 / 0 / 0 |
| Chotkova, hairpin (`-988,772`) | 0 / 0 / 0 | 31 / 0 / 0 | 0 / 0 / 0 |
| Táborská, lanes begin (`638,-3156`) | 0 / 0 / 0 | 0 / 6 / 0 | 0 / 0 / 0 |
| Michelská, two lanes and parking (`1713,-3974@0:32`) | 0 / 19 / 0 | 0 / 15 / 0 | 0 / 0 / 0 |
| Senovážné náměstí, one lane, no paint (`600,-281@0:36`) | 4 / 34 / 0 | 10 / 0 / 0 | 0 / 0 / 5 |
| Husinecká, one lane round a bend (`1598,-434`) | 0 / 45 / 0 | 0 / 29 / 0 | 0 / 0 / 0 |
| Karmelitská, narrow with rails (`-1243,-92` `-1237,-48`) | 4 / 0 / 0 | 4 / 9 / 0 | 0 / 0 / 0 |
| Klárov, a lane ends (`-770,661`) | 0 / 34 / 0 | 0 / 3 / 0 | 0 / 0 / 7 |
| Chodovská, three lanes a way (`3306,-4384` `3338,-4418@0:27`) | 0 / 0 / 0 | 0 / 17 / 0 | 0 / 0 / 0 |

Zeros do not say a lane is right: Chotkova today has none because its lanes are too narrow and leave the kerb side empty.

**The corner** (Karlovo náměstí into Resslova, two turning lanes):

| Turn | Least radius, m: today → trial | Car's room to the kerb, m: today → trial | Turned by 20°: today → trial |
|---|---|---|---|
| inner | 13.3 → 8.9 | 0.13 → 1.03 | 3.9 m later |
| outer | 14.6 → 7.5 | 1.72 → 0.40 | 5.2 m later |

Today's outer path cuts over the painted line between the two turning lanes. The trial's run where the cars wait in the photo, begin later and use the
road's width. They are tighter, not wider: a later turn is. A first trial without the slanting stop line cut the corner as today's does.

## A random sample

240 pictures drawn at random (seed 1681) from the 5,216, all tiles held, all traced without a failure.

| | Today | Read | Trial |
|---|---|---|---|
| lane edge in them, m | 56,725 | 59,027 | 67,755 |
| off the road, m (parking apart) | 1,285 | 1,583 | 331 |
| parking off the road, m | 948 | 1,010 | 921 |
| over another lane, m | 1,741 | 1,968 | 10 |
| driving lane under 2.3 m, m | 108 | 21 | **372** |

- **The first and the fourth row are won by construction**: the trial cuts lanes at the kerb and lets them share edges. They say the faults are gone, not that the
  lanes are where the street has them. 291 of the 331 m are two roads the survey does not have.
- **Narrow lanes get worse**: 28 of 576. Causes seen: a parked car's side read as the edge, an island taken as its box where it is a
  triangle, and lanes painted some 2.2 m wide. They were not counted apart.
- The trial's lanes run on through the junctions' mouths, where the builds have paths: hence more metres.

**How far the builds' edges lie from the paint and the kerb** traced beside driving lanes (each metre of a lane's side; only where a built edge is within 1.5 m):

| | within 0.3 m of the paint | nine tenths within | within 0.3 m of the kerb | nine tenths within |
|---|---|---|---|---|
| Today | 76 % | 0.70 m | 77 % | 0.69 m |
| Read | 88 % | 0.37 m | 87 % | 0.38 m |

So #1497 alone brings about half of the gain.

**Can the tracing be trusted?**

- 160 pictures that two readers had read blind to each other: 573 lines both gave and both traced lie 4.5 cm apart as read (nine tenths within 13 cm) and
  0.7 cm as traced (within 2 cm). Where a reader puts a line no longer matters, within the 0.7 m looked at. 102 of 689 lines had no partner.
- It does not decide whether there is a line. 98 % of read lines pass as seen, but so do 19 % of decoys set 1.2 m beside one (bays, arrows, kerbs). It
  places a line a reader saw; it must not look for lines by itself.
- What holds the 70 km of edge: paint 41 %, kerb 27 %, rails 6 %, islands 1 %, and 26 % nothing but the reader's place, joined straight between two cuts. Of driving lanes in clear pictures 21 %, of parking strips 34 to 43 %.

## The answer, and what it costs

1. **Along the streets: no new reading.** The 5,216 readable pictures need about half a second each to trace, some 45 minutes in one process, and no fetch: the
   tiles are held. The work is code: a lane with two edges of its own every metre or so in place of an offset and a width every 10 m, and its readers in the page and the traffic. That
   touches `city.lanes.json`'s format and size, which this trial did not measure.
2. **The quarter without evidence** is mostly parking without paint. There the survey has no line to read either; the reader's place stays.
3. **Inside the junctions: one small reading**, if the kerb and the stop lines are not enough. The readers would give the guide lines through the 1,010 tram junctions as they gave the
   streets' lines: 1,010 pictures against the 3,911 of the tram streets, which a first reader's pass took one afternoon (#1497's log). An estimate, not a measurement. Karlovo náměstí got by without it.

## What the trial does not do

- Directions, kinds and lane counts are the readers': Husinecká is drawn both ways because the reader said so.
- It knows level 0 only. Bridges are left out of the count, and roads the survey lacks are not held to any kerb.
- A line more than 0.7 m from where it was read is lost; a lane cut off by the picture's side is left out.
- Turns were made at one corner, from points given by hand. The car is a box on a line: no wheels that cut in, no lorry or bus.
