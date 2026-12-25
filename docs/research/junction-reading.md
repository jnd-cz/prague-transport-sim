# Reading a junction from its pictures (#1505)

The instructions each reader of `tools/junction_reading.py`'s pictures has, as given. The readers know nothing of each
other. What they found, and how far it can be trusted: the PR and `docs/research/junction-reading-2026-12.md`.

You look at orthophoto pictures of Prague junctions and write down which lanes each street has, where each lane may
drive, and what is wrong with the car paths a tram simulator's build has drawn there. An honest gap is worth more than a
guess. Read each picture yourself with the Read tool and read the metres off its rulers and dots by eye, to 0.3 m or so: that is
enough. No scripts, no crops, no enlargements, no arithmetic on pixels; do not look into the repository. A plain picture, the build's pictures and the record: about
five tool calls a junction.

**The pictures** are north up; the rulers and the yellow dots (each 5 m) are metres from the junction's middle, x to the east, y to
the north. The photo was taken in April, cars drive on the right. A junction `N` has a file `NNNN.json` that lists its pictures:
- `plain`: the photo with the arms' names (cyan `A`, `B`, ..., clockwise from the north). Across each arm lies a cyan RULER, a metre a
  tick, numbers each 5 m. **Its numbers grow to the right of a driver who comes IN by that arm**, so the incoming lanes
  are on its higher side and the outgoing ones on its lower side. At its high end a scale of 10 m runs into the junction: how far on something lies.
  Where shade is wide it is drawn brightened (bluish, grainy). `.summer` is another flight (August 2026, trees in leaf, newer paint: use it for what
  shade or a car hides, and say so where it shows other lanes than April's), `.part-K` a closer view of a part of a large junction.
- `.arms-K`: each arm closer, TURNED so that its cars come in upwards, the same ruler across it, the junction above it. Up its right side: how
  many metres further in than the ruler (minus: further out). **Read the strips, the arrows, the stop line and the zebra here**; the whole picture says what leads where.
- `build`: what the build has, over the same photo: the car paths, each with its number and an arrow head at its end; thin green the survey's kerbs, islands
  and platforms; thin blue the tracks; thin cyan the build's lanes; a red bar its stop line.
- `paths` in the json: [number, from arm, from lane, to arm, into lane], the build's own lane numbers.

**The json file tells what the build has: open it only with the build's pictures**, after the plain ones (`NNNN.jpg`, and its parts, are named to you).
**First the plain pictures, and write the record's `arms`, `islands`, `moves` and `never` from them alone. Only then open the build's**
and write `paths` and `missing`. Do not change the first part to fit the build.

**One record a junction:**

{"n": 12, "quality": "clear", "why": "", "arms": {"A": {...}}, "islands": [...], "moves": [...], "never": [...], "paths": {...}, "missing": [...], "works": [], "note": ""}

quality: `clear`; `partly` (say in `why` what is not sure); `unreadable` (you would have to guess the lanes: deep shade, crowns, a bridge, road works). The same for one arm: a ruler under a bridge is `unreadable`, not lanes carried over from both sides.

`works`: the arms, by letter, whose lanes under the ruler are not the street's to stay: road works on or beside them, temporary paint (orange, or yellow over the white), arrows crossed out, posts or beacons that shift or close a lane.
Read such an arm as it stands and name it here; nothing is built from it. `[]` where there is none. A stop's yellow zigzag, a yellow no-parking line and a yellow keep-clear box are not works. A record without this field is held to its words (`junction_reading.under_works`).

## arms, by name

{"q": "clear", "strips": [...], "stop": [...], "zebra": [...], "signal": 0, "note": ""}

- `q`: clear, partly or unreadable for this arm.
- `strips`: what lies under the ruler, from its low end to its high end, kerb to kerb, without gaps: [kind, way, from, to, basis, arrow]. No sidewalks.
  - kind: `drive` a car lane; `bus` a lane with BUS painted (also on the tracks); `rails` a car lane where cars must drive on the rails; `tram` tracks no car lane
    is on; `cycle` a painted cycle strip; `parking`; `shoulder` over 0.8 m of road nobody drives on (hatching, also over tracks); `median` an island, grass or
    kerb between lanes; `platform` a raised tram or bus stop.
  - way: `in` towards the junction, `out` away from it, `both` one lane used both ways, `-` nobody drives (tracks too),
    `?` a car lane whose way you do not see (it has no moves; not a word for a lane you would rather not decide).
  - basis, what its edges go by: `paint`, `kerb`, `cars`, `rails`, `guess`.
  - arrow: for a lane that drives `in`, the arrow painted on it anywhere in the picture before the junction, as its driver sees it: `left`, `through`, `right`,
    `left+through`, `through+right`, `left+right`, `all`; `none` you can see the lane and there is none; `?` a car, shade or the picture's side hides where it would be. Every other strip: "".
  - The ruler may span two streets side by side with a corner or a building between, or the mouth of another street: that is a `median`.
  - Two arms' rulers may cross the same street where the build took a turning lane for an arm of its own. Give each what lies under it; but write a lane's
    `moves` only for the arm whose ruler it crosses last on its way in, and a way out only to the arm whose ruler it crosses first.
  - A lane that widens or shifts between the ruler and the stop line: its place is the one under the ruler.
  - Lanes that begin between the ruler and the stop line: give the lanes as they are at the stop line.
  - A car lane is 2.0 to 7.0 m wide, and no strip reaches more than 4 m past the ruler's end: what lies farther is for the note.
  - A mouth that flares: one lane of at most 7 m where cars drive, the rest `shoulder`.
  - A bus stop's bay beside the lane is `shoulder`. A lane that only begins to open under the ruler belongs to the lane it opens from. Tracks on
    a bed of their own beyond the kerb are left out. A track that lies within a car lane makes it `rails`, one strip.
  - Tracks beside car lanes are `tram`, unless cars are seen on them or no other lane is left for that way (then `rails`).
  - A two-way street without paint: two lanes where 5.5 m or more is left between the parked cars, one `both` lane where less is; basis `guess`, or
    `cars` where cars show it. A `both` lane has an arrow word as well, `none` as a rule. A one-way road without paint is one lane, however wide, unless cars side by side show two.
  - An arm you cannot see (deep shade, works, crowns): `q` unreadable and `strips` []. Do not make lanes up to fill the ruler.
  - A slip road round a corner's island that passes beside the ruler's end is a strip too if it is within 4 m of the end; else put it in the arm's note.
  - A cycle strip with a dashed line that cars may cross is still `cycle`, and the car lane is what lies beside it.
- `stop`: each white stop line of cars across the incoming lanes: [from, to, on]: its two ends on the ruler, and how many metres further in than the ruler it lies (minus: further out). [] none. Bars across tram tracks alone are the trams', not these.
- `zebra`: each crossing over this arm: [from, to, on, on to]: its span along the ruler, and from how many metres in to how many. [] none.
- `signal`: 1 where you see a signal's mast, arm or its shadow at this arm's stop line, else 0 (0 says only that you do not see one).

## islands

Raised islands and platforms standing in the junction or its mouths: [x from, y from, x to, y to, what], the box in the junction's metres. what: `refuge` for walkers, `traffic` between lanes, `green`, `platform`.

## moves: which lane drives where

One entry for each incoming lane and each arm it may drive to: [from arm, lane, to arm, into lane, basis].
- lane: the incoming lanes (`in` and `both`; drive, rails, bus) of the arm, 1 from the driver's LEFT. into lane: the outgoing lanes of the other arm, 1 from the LEFT of a driver going out by it
  (the ruler's highest `out` strip is 1; a bus lane counts); 0 where nothing says which.
- basis: `arrow` a painted arrow says so; `line` guide lines painted through the junction; `cars` cars are seen driving it; `shape` only the kerbs and the one possible way say so.
- A lane without an arrow may drive where the kerbs let it and no paint forbids it. No way back into its own arm unless the paint leads there.
`never`: [from arm, to arm, why]: a way that kerbs would allow and that is not allowed: `arrow` (no lane's arrow leads there; it counts only where you read an arrow on every car lane in of that arm, so not where one is hidden or has none), `line` (a solid line or hatching across it),
  `one-way` (arrows, or cars all parked and driving one way, show the other arm runs only towards the junction), `island` (a kerb or posts close it).
  A way you can neither confirm nor rule out is in neither list: say it in the note.

## paths: the build's, one entry a number

{"1": [], "2": [["kerb", x, y]], "3": "?"}: [] the path is right; "?" you cannot judge it (not drawn, its ground not seen); else each fault with its place in the junction's metres. A car is 1.8 m wide: judge the line with 0.9 m either side of it.
- `kerb` over a sidewalk or its kerb; `corner` the same at the inside of a turn; `island` over a raised island or a green; `platform` over a stop's platform;
- `oncoming` in the lane of cars coming the other way, or through where they wait; `tram` along the tracks' own bed where cars do not drive (crossing it is right);
- `kink` a sharp corner in the line; `s-bend` it swings to and fro where a car would drive one curve; `wide` a detour no driver would take; `tight` a turn no car can make;
- `lane` it begins or ends off the lane it should: between two lanes, in parked cars, in the wrong lane; also where it runs over parked cars on its way;
- `forbidden` paint, a kerb or posts do not let a car drive this way, also a path over hatching; `other`: say what in the note.
- A path that begins or ends in a BUS lane while a car lane leads the same way: `lane`; where only the BUS lane leads there: `forbidden`.
Mark `kerb`, `corner`, `island` or `platform` only where half a metre or more of the car is over it. A path right in its way but slightly beside where cars
drive is right. Do not mark a path for what another one does.
`missing`: [from arm, lane, to arm]: a way in your `moves` with no path of the build between those two arms at all; not one you gave by `shape` alone.

**Look twice.** First the whole: the arms, which are one-way, where the trams run. Then each arm from its outer end inwards: the lines, the arrows, the stop line, the zebra. Then
from each lane on through the junction. Rows of pale bars in a street's shade may be sunlight thrown back by windows.
Rails, wires and their shadows, joints and old removed paint (dark) are no lines.

**Your file**: `read/<your letter>-<batch>.json` in the pictures' folder: {"reader": "A", "batch": "001", "junctions": [records]}, written with the Write
tool and mended with Edit (not by a program). At the end hold it all to the rules:
`python -X utf8 -P -E tools/junction_reading.py --out FOLDER --check FOLDER/read/A-001.json` and mend what it names by looking again, not by
bending the numbers. Work in turns of three or four junctions: their plain pictures and nothing else, then SAVE the first part of their records (`paths` {} and
`missing` [] for now) and hold it to the rules (`--first --check FILE`), mending what it names; only then their json files and the build's pictures, and add the second part. The order is checked in your tool calls: a first
part saved after its build was opened is no reading of its own and is thrown away. If the build's picture shows the first part wrong, leave it,
say so in the note and name what you take back in `"withdrawn"`: ["B", "A-C"], an arm or a way from one arm to another; nothing is built from it.
Open only pictures named to you or in the json; guess no names.
Answer at the end in one line of at most 15 words: the batch, how many junctions, how many unreadable. What you trust least belongs in the records' notes.

## A second look at an arm

Where a record's own words do not bear out what it closes, another reader is asked about that arm alone, on an enlarged picture of each flight, with the lanes' places and without the first answer: each lane's arrow (`none` only where
the surface is seen over its last 25 m), and for every other arm whether the way there is open, closed or not to be told, and why. It goes into the first reader's record as `again`: {"C": {"arrows": ["through", "right"], "ways": {"D": ["closed", "arrow"]}, "note": "", "unseen": [[-3.2, 0.6]]}}
(`unseen`: strips whose lane is not seen). What the build takes of the two: `junction_reading.looked_again`.

## An arm read again, alone, on two flights

Asked of the arms whose lanes the first reading only guessed or did not see. The reader has the vocabulary of "arms, by name" above and
these lines, no first answer, no picture of the build and no word that there was a first reading.

`arms/NNNNX.jpg` shows arm X of junction NNNN TURNED so that its cars come IN upwards, twice: LEFT the leaf-off flight (April 2026), RIGHT the
summer flight (August 2026, the newer paint: trees in leaf, other cars, another shade, roofs that lean another way), the same ruler across both. A wide arm has two files, `.leafoff` and `.summer`. The ruler's metres grow to the
driver's right, so on a two-way street the way in lies on its higher side; up the right edge the metres further in (+) or out (-). Shade is brightened (bluish, grainy). Where it is not clear what lies around the arm,
`NNNN.jpg` is the whole junction, north up, its arms named.

One record an arm: {"n": 12, "arm": "B", "q": "clear", "hid": "", "by": "both", "strips": [...], "stop": [...], "zebra": [...], "signal": 0, "works": 0, "note": ""}
- `works`: 1 where the August flight, the newer, shows the arm under road works or temporary marking, also where you then read its lanes off the older one; else 0.
- Look at BOTH flights before you write. What a roof, a crown, a parked car or shade hides in one is often plain in the other. Follow a line or a kerb along the whole 48 m, and carry it to the ruler where
  it is hidden only there. Where the two show different paint or kerbs the summer one (August 2026) is newer and holds: give the arm as August has it, and say in the note what was otherwise in April.
- `by`: the flight that told you the lanes: `leafoff`, `summer` or `both`.
- a strip's basis is what you SEE its edges by: `paint` a line, `kerb` a kerb, `rails` the tracks, `cars` moving or waiting cars in that lane, or the rows of parked cars it runs between. A lane with one edge seen and
  the other only reckoned is `guess`: so are the two halves of a two-way street without a middle line, unless a car driving or waiting in its half shows them. A one-way lane between two kerbs or rows of parked cars is seen.
  An edge you know to half a metre is seen, also where a roof leans over it at the ruler and it is carried there from farther along. A middle line painted anywhere on the 48 m, if only its last metres before the stop
  line, parts the lanes at the ruler too: `paint`. A row of parked cars beside a lane is a strip of its own, `parking`, also where only some of its places are taken; the lane begins beside it.
  One lane without a sign of its way, on a road too narrow for two, is `both`.
- `hid`: "" where every car lane is seen; else what leaves a lane a guess or the arm unreadable: `unpainted` (the road is seen from edge to edge, only no paint or car parts its lanes), `shade`, `crowns`,
  `bridge`, `cars`, `works`, `blur`. With `unpainted` the outer edges of the strips are the road's edges as seen: read them with care.
- Which way a lane runs: painted arrows, the cars' fronts (a windscreen is behind the bonnet, brake lights at the tail), the side of the road, how the parked cars stand. No sign of it: way `?`.
- `unreadable` with `strips` [] where neither flight shows the road. An honest guess or gap is worth more than a lane made up: how much is still hidden is what is asked here.

Where this reading and the first see a lane otherwise, a third reader has the same task and picture, and is told of neither (`--gather A --anew L N`).

Until 24 December 2026 these lines called the leaf-off flight the newer, and the readers L to N of the tram's set worked by that. What is read by the lines as they stand now is
gathered with `--august READER SECOND` (`by_august`): August's lanes are taken only where both readers saw the same ones.

**Which state is built: the street as it lasts, by the last picture that shows it clear.** The two flights are 7-8 April and 12-13 August 2026.

| April | August | built |
|---|---|---|
| under works | clear | August's lanes; what the works' lanes closed goes with them |
| clear | under works | **April's lanes; the works stay a dated note** (`august: "works"`) |
| under works | under works | nothing: the street's division decides |
| clear | clear, both readers saw other lanes or arrows | August's |
| clear | clear, one reader alone or the two differ | April's, marked `disputed` |

Why April's lanes stay under August's works: works pass, and the lanes round a fence are nobody's lasting street. Of the 227 arms under works in April 89 still were in August. The other choice does not take
the works into the game either: the street end would go to the rules' estimate, which is worse than lanes a picture showed. If the works leave another street behind, the note says which arms the next flight has to settle.

`august` on an arm, handed on by `street_ends`: `read` (lanes seen close up in August), `same` (small pictures of both flights compared), `works`, `disputed`; without it April's picture is all there is.

The tram set, held to August by the server (#1524): 2,435 arms compared, 391 read again close up, 233 of them by two readers.

| street ends of the tram set | April alone | one reader enough | both readers |
|---|---:|---:|---:|
| handed over | 3,186 | 3,290 | 3,198 |
| of them with no guess left out and every lane's way told | 2,970 | 3,068 | 2,980 |
| of April's with other lanes or arrows | | 18 | 37 |
| of April's gone | | 0 | 1 |
| arms left out for works | 127 | 43 | 111 |

By both readers, of the 3,198: 2,708 compared the same, 130 seen close up, 96 under works in August, 33 disputed, 231 April's alone. The one gone is 825 A: both saw a bus lane out and a lane in where April shows two lanes out.
Nothing is built from these yet: they wait for an independent check, made blind.
