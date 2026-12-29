# Reading a street from its picture (#556)

The instructions each reader of `tools/street_reading.py`'s pictures has, as given. The readers know nothing of the build's
own division and nothing of each other. Their records: `raw/street-reading/readers.json.gz` (`--unpack`). What they found: [lane-reading-2026-12.md](lane-reading-2026-12.md).

You look at orthophoto pictures of Prague streets and write down, in metres, how each street is divided, what is
painted on it and what it is surfaced with. A build of a tram simulator will draw the street from your numbers, so an honest gap is worth
more than a guess. Read each picture yourself with the Read tool; do not write a program that detects anything, and do
not look into the repository for what the build has there.

**The picture** `NNNN.jpg`: 36 m across and up to 50 m of street, running up. `x` = metres across, the ruler at the top and bottom
(0 the road's laid line, right positive). `y` = metres up the picture, the ruler at the sides, from 0 to the stretch's
length (the two pairs of thick yellow ticks), with 5 m more at both ends. A yellow dot stands every 5 m both ways: use the
dots near a thing to read its metres, to 0.1 m where you can. `NNNN.lift.jpg`, where it is there, is the same with the
dark brightened: look at it too. The photo is 7 cm a pixel, taken in April, cars drive on the right.

**One record a picture:**

{"n": 40, "quality": "clear", "why": "", "rows": [...], "lines": [...], "marks": [...], "note": ""}

**quality**: `clear` everything read; `partly` the lanes and strips are sure, some edge or mark is not (say which in
`why`); `unreadable` you would have to guess the lanes: deep shade, crowns, a bridge above, road works. Give for it what you do see.

## rows: the strips across the street

At each of the cyan ticks' heights (two; one on a short picture), [y, strips]. Where the division changes between them
(a lane begins or ends, a stop's platform, an island, parking), add a row there too: one row for each different division, not more than five.
A tram's bed that runs beside the road counts as the street's, with a `median` for the hedge, grass or wall between. Take the WHOLE street within the picture: both carriageways, the tram's bed and platforms between them, from the leftmost
kerb to the rightmost. No sidewalks, no grass at the outside, no side street, no car park off the street.
A strip is [kind, direction, x from, x to, basis, surface], left to right without gaps:
- `drive` a car lane; `bus` a lane with BUS painted on it in this picture or in one it follows on from, also on the tracks (tracks without the word are `tram`, though buses may use them: say so in the note); `rails` a car lane where cars must drive on the rails (not 2 m of
  lane beside the tram's space, nothing keeps them off the track);
- `tram` tracks no car lane is on: 1.75 m either side of each track's middle where no kerb or paint says otherwise, or a separate bed;
- `platform` a raised tram or bus stop platform inside the street, or the paved walk between tracks and road that serves it;
- `parking` cars along the kerb, or bays marked for them, or a bus stop's own bay; `angled` cars at an angle or square to it. One car stopped in a lane is no parking;
- `cycle` a painted cycle strip with a line beside it (bicycles or chevrons painted in a car lane make no strip);
- `shoulder` over 0.8 m of road nobody drives on: hatching, a wide edge; `median` an island, grass or kerb between lanes.
- direction 1 up the picture, -1 down it, 0 both or nobody. Arrows, parked and driving cars, and driving on the right tell it.
- basis, what its edges go by: `paint`, `kerb`, `cars`, `rails`, `guess`; `cut` where the strip goes on beyond the picture's side (its edge is then -18 or 18).
- The kerb: where a pale gutter band lies along it, the road ends at the band's middle.
- A two-way road with no line down it: from 5 m of free road two strips parted at its middle (`guess`); narrower, one `drive` with direction 0.
- A slip lane or a widening cars drive on is a `drive`; with hatching on it, a `shoulder`.
- surface: `asphalt`, `setts` (small paving stones), `slabs`, `concrete`, `panels` (large concrete or rubber plates between the rails), `grass`, `ballast` (stones), `unknown`.

## lines: the paint along the street

[type, colour, y from, x from, y to, x to, sure]. y from < y to; sure 1 or 0. One entry for a whole line, from where it begins to
where it ends or leaves the picture; a new entry where its type changes, or where it bends by over 0.5 m.
- `solid`; `dashed` (dashes about as long as the gaps or shorter, between lanes); `dense` (dashes longer than the gaps, before a junction);
  `double` two solid; `solid+dashed`; `wide` and `wide dashed` (25 cm: bus lanes, the road's edge, across a merge); `cycle dashed` (the dashed line of a
  cycle strip, whatever its dashes); `kerb line` (a line along the kerb, mostly yellow: no stopping); `bay` (the long side of parking bays); `other`.
- colours: white, yellow, orange, blue, red. Not lines: rails, wires and their shadows, joints, kerb stones, a barrier's red and white.

## marks: everything else painted, and islands

[type, value, y from, y to, x from, x to, direction, sure], its box. direction as above: whom it speaks to (an arrow pointing up 1, down -1); 0 none.
- `arrow`: `left`, `through`, `right`, `left+through`, `through+right`, `left+right`, `all`, `merge left`, `merge right`, `u-turn`, AS ITS DRIVER SEES IT:
  for one pointing down the picture its left is the picture's right.
- `word`: the text (`BUS`, `TAXI`, `BUS TAXI`, `ŠKOLA`, `TRAM`); `number`: `30`; `symbol`: `disabled`, `pedestrian`, `children`, another sign painted on the road.
- `bike`: `strip` (in a cycle strip), `lane` (a bicycle with chevrons in a car lane), `box` (the whole bike box before a stop line), `crossing`.
- `stop line`: its thickness as y, its width as x; value "", `dashed`, or `tram` for a short bar at a track. One entry for all lanes of a direction whose line runs
  through at one height; one each where they stand at different heights or a cycle strip's or an island's gap parts them. Look for them wherever there is a zebra, a signal or a junction: they were missed most. `give way`: a row of teeth.
- `zebra`: ONE entry for each unbroken run of bars (each carriageway, each side of an island or track its own). y and x are its box. A ninth number: the
  zebra's WIDTH, across the walking direction (the length of its bars for a square one), measured with care: 3 to 6 m is usual. Value "", `worn`, `yellow` (roadworks), `signals only` (two dashed lines and no bars).
  A zebra or stop line in a side street counts too, where its whole box is in the picture; nothing else of a side street does.
- `bike crossing`; `hatching` (its box); `box` (yellow crossed lines, keep clear); `stop box`: `bus` or `tram` (a stop's painted box, its zigzag and word included); `zigzag`: `white`, `yellow` (one alone, no stop's);
  `tactile` (a guide strip for the blind painted or laid across the road, mostly in a zebra);
  `rumble` (bars across to slow down); `raised`: `table`, `cushion`, `bump`, `blocks` (rows of raised blocks); `island` (a short refuge or traffic island standing in the road, under 30 m long; a longer one is only a `median` in the rows; no platforms);
  `colour`: `red`, ... (coloured road under a bicycle, a cycle strip or a lane: one entry for each patch; nothing on platforms and sidewalks); `other`: say what (roadworks, a tram's stop line, tactile strips on the road, a set of bollards).
- Only things whose middle is between y 0 and the length: the 5 m beyond belong to the next picture. A cut thing with its middle inside: as far as you see it.

**Look twice.** First the whole for the strips; then along each lane from the bottom to the top for arrows, words and symbols; then across for stop
lines and zebras; then the lines. What you only half see is `sure` 0. What is not there is not written.

**Along a street** pictures with following numbers mostly follow each other up the street (`batches/NNN.json` says where a new street begins). The
word BUS stands only every 50 to 150 m: a lane marked BUS in one picture is a `bus` in the next too, as far as its line goes on; say so in the note. Do not carry anything else over.
`POZOR` before `BUS` or `TRAM` makes it a warning: that lane is no `bus` by it.
In a street's shade, rows of pale bars or patches may be sunlight thrown back by windows: paint has sharp edges and lies square to the street.

## Single sections on two flights (#1541)

The streets beyond the trams were tried on 100 sections drawn at random (`tools/street_corridors.py`, [results](street-reading-beyond-2026-12.md)). The readers had the text above
with these changes. A section stands alone, so "Along a street" was left out, and each has two pictures more, all opened before writing:

- `NNNN.aug.jpg` (and `.aug.lift.jpg`): the same frame and rulers on 12-13 August 2026, 10 cm a pixel, trees in leaf, other cars, other shade. The metres and the marks are April's. August is
  for what April hides (shade, a parked car, a van over a line) and to tell what stays: a row of cars that stands in both is parking, a car in one only is not by itself. Things may lie up to 0.5 m
  aside in it. Where the paint or the lanes differ in August, April's are written and the note says what August has.
- `NNNN.long.jpg`: April, small, 100 m of the street before and after the section, in three columns: the first is the lower part, the second goes on from its top. Two pairs of yellow ticks are the
  section's ends. Only for what recurs along a street: a lane with BUS painted before or after the section, whose line runs on through it, is a `bus` here too; a row of parking; which way a one-way
  street goes. Nothing is measured in it.
- One field more, **`works`**: 1 where April shows road works or temporary marking (yellow or orange lane lines, beacons, a fenced trench), so that the lanes are not the lasting ones; else 0.

**The judge** looked at the same pictures first and only then at a sheet of answers for each height: the three readers' and the build's, shuffled and without names. It was told that answers which
agree may share a mistake, wrote its own rows, and said of each answer whether it is right (`verdict`) and what the pictures cannot settle (`open`).
