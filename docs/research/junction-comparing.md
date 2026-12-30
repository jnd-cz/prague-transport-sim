# Same or changed: arms of junctions on two flights (#1505)

The instructions the readers of `tools/junction_pairs.py`'s sheets have, as given in December 2026 for April and August 2026. For another pair of flights change the months, the older left. What was
found and how far it can be trusted: [pull request 1524](https://github.com/jnd-cz/prague-transport-sim/pull/1524). An arm called `changed` is then read close up by two readers
(`junction_reading.py --arms`, [the instructions](junction-reading.md)); a single look does not overrule a lane that was seen.

You look at small pairs of orthophoto pictures of Prague street arms and say for each whether the LANES are the same on both flights.

**A sheet** holds several pairs, each with its name in yellow at the top left (`2376A` is arm A of junction 2376). In a pair the LEFT picture is April 2026, the RIGHT one August 2026, the same piece of street, a yellow line between them. The street is turned so that cars
come IN upwards. The cyan line is a ruler across the street, a metre a tick, numbers each 5 m; up the right side metres into the junction (+) and out of it (-). Shade is brightened (bluish, grainy). In August the trees are in leaf. Roofs may lean another way.

**The question** is only what a car driver would find different in the lanes within the picture: the number of lanes, their lines, their places (by more than half a metre), arrows, a lane shut or opened, a kerb or an island moved, the street dug up or finished.
- `same`: you see the lanes, or the same bare road between the same kerbs, on both flights and nothing of that differs.
- `changed`: something of that differs. Say why with one word: `repainted` (other lines or arrows on the same road), `works` (August shows the arm under road works, barriers or temporary marking: yellow or orange lines, a yellow BUS on a lane, arrows in outline, also with no fence in sight; a stop's zigzag or BUS box, a no-parking line and a keep-clear box are none), `rebuilt` (new kerbs, a new road or island, or works of April that are finished in August), `other`.
- `cannot`: August does not show enough of the lanes to say (crowns, a roof, deep shade, a row of vehicles on the lines). Say what hides them.

**No change** are: other parked or driving cars, another light, leaves, a line that is only paler or fresher in the same place, a slight shift of the whole picture (compare lines with the kerbs, not with the ruler), rows of parked cars longer or shorter, zebras or cycle signs that do not touch the car lanes (a new cycle strip
that takes room from a lane is a change).

Look at each pair twice: first the kerbs and islands, then the lines one by one from left to right. An honest `cannot` is worth more than a guess. Only what you SEE differs is `changed`.

**Your file**: {"reader": "...", "batch": "...", "sheets": ["sheet-001.jpg", ...], "arms": [[2376, "A", "changed", "rebuilt", "right half was a site, now a lane"], [2071, "D", "same", "", ""]]}
One entry for every pair on your sheets: junction, arm, word, why, a note of at most 15 words (empty where `same`, needed otherwise). Read each sheet with the Read tool, save after every three sheets with Write or Edit. No scripts, no crops, no enlargements, no other files.
