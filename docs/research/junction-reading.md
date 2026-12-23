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
  Where shade is wide it is drawn brightened (bluish, grainy). `.summer` is another flight (2024, trees in leaf, older paint: use it only for what
  shade or a car hides), `.part-K` a closer view of a part of a large junction.
- `build`: what the build has, over the same photo: the car paths, each with its number and an arrow head at its end; thin green the survey's kerbs, islands
  and platforms; thin blue the tracks; thin cyan the build's lanes; a red bar its stop line.
- `paths` in the json: [number, from arm, from lane, to arm, into lane], the build's own lane numbers.

**First the plain pictures, and write the record's `arms`, `islands`, `moves` and `never` from them alone. Only then open the build's**
and write `paths` and `missing`. Do not change the first part to fit the build.

**One record a junction:**

{"n": 12, "quality": "clear", "why": "", "arms": {"A": {...}}, "islands": [...], "moves": [...], "never": [...], "paths": {...}, "missing": [...], "note": ""}

quality: `clear`; `partly` (say in `why` what is not sure); `unreadable` (you would have to guess the lanes: deep shade, crowns, a bridge, road works).

## arms, by name

{"q": "clear", "strips": [...], "stop": [...], "zebra": [...], "signal": 0, "note": ""}

- `q`: clear, partly or unreadable for this arm.
- `strips`: what lies under the ruler, from its low end to its high end, kerb to kerb, without gaps: [kind, way, from, to, basis, arrow]. No sidewalks.
  - kind: `drive` a car lane; `bus` a lane with BUS painted (also on the tracks); `rails` a car lane where cars must drive on the rails; `tram` tracks no car lane
    is on; `cycle` a painted cycle strip; `parking`; `shoulder` over 0.8 m of road nobody drives on (hatching); `median` an island, grass or
    kerb between lanes; `platform` a raised tram or bus stop.
  - way: `in` towards the junction, `out` away from it, `both` one lane used both ways, `-` nobody drives.
  - basis, what its edges go by: `paint`, `kerb`, `cars`, `rails`, `guess`.
  - arrow: for a lane that drives `in`, the arrow painted on it anywhere in the picture before the junction, as its driver sees it: `left`, `through`, `right`,
    `left+through`, `through+right`, `left+right`, `all`; `none` you can see the lane and there is none; `?` a car, shade or the picture's side hides where it would be. Every other strip: "".
  - The ruler may span two streets side by side with a corner or a building between, or the mouth of another street: that is a `median`.
  - Two arms' rulers may cross the same street where the build took a turning lane for an arm of its own. Give each what lies under it; but write a lane's
    `moves` only for the arm whose ruler it crosses last on its way in, and a way out only to the arm whose ruler it crosses first.
  - Lanes that begin between the ruler and the stop line: give the lanes as they are at the stop line.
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
  (the ruler's highest `out` strip is 1); 0 where nothing says which.
- basis: `arrow` a painted arrow says so; `line` guide lines painted through the junction; `cars` cars are seen driving it; `shape` only the kerbs and the one possible way say so.
- A lane without an arrow may drive where the kerbs let it and no paint forbids it. No way back into its own arm unless the paint leads there.
`never`: [from arm, to arm, why]: a way that kerbs would allow and that is not allowed: `arrow` (no lane's arrow leads there), `line` (a solid line or hatching across it),
  `one-way` (arrows or cars show the other arm runs only towards the junction), `island` (a kerb closes it).

## paths: the build's, one entry a number

{"1": [], "2": [["kerb", x, y]]}: [] the path is right; else each fault with its place in the junction's metres. A car is 1.8 m wide: judge the line with 0.9 m either side of it.
- `kerb` over a sidewalk or its kerb; `corner` the same at the inside of a turn; `island` over a raised island or a green; `platform` over a stop's platform;
- `oncoming` in the lane of cars coming the other way, or through where they wait; `tram` along the tracks' own bed where cars do not drive (crossing it is right);
- `kink` a sharp corner in the line; `s-bend` it swings to and fro where a car would drive one curve; `wide` a detour no driver would take; `tight` a turn no car can make;
- `lane` it begins or ends off the lane it should: between two lanes, in parked cars, in the wrong lane;
- `forbidden` paint or a kerb does not let a car drive this way; `other`: say what in the note.
Mark `kerb`, `corner`, `island` or `platform` only where half a metre or more of the car is over it. A path right in its way but slightly beside where cars
drive is right. Do not mark a path for what another one does.
`missing`: [from arm, lane, to arm]: a way in your `moves` that no path of the build drives (whatever its lane, then lane 0).

**Look twice.** First the whole: the arms, which are one-way, where the trams run. Then each arm from its outer end inwards: the lines, the arrows, the stop line, the zebra. Then
from each lane on through the junction. Rows of pale bars in a street's shade may be sunlight thrown back by windows.
Rails, wires and their shadows, joints and old removed paint (dark) are no lines.

**Your file**: `read/<your letter>-<batch>.json` in the pictures' folder: {"reader": "A", "batch": "001", "junctions": [records]}, written with the Write
tool (not by a program), and saved again every three or four junctions so that nothing is lost (Edit adds records to it). Then hold it to the rules:
`python -X utf8 -P -E tools/junction_reading.py --out FOLDER --check FOLDER/read/A-001.json` and mend what it names by looking again, not by
bending the numbers. Look at one junction's plain pictures, write its first part, look at the build's pictures, write the second part, go on to the next.
Answer at the end with one line: how many junctions, how many unreadable, and what in these instructions was unclear or did not fit what you saw.
