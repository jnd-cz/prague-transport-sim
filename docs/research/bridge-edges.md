# Bridge edges and shared lamp posts (#1573)

The maintainer’s photos reviewed on 27 December 2026 establish the silhouettes.
The profiles’ dimensions, colours and repeat pitches are estimates. The build selects the fitted ZPS pavement outlines and their heights on
each side of the openings recorded in `data/truth.json`. Check these against
Mosty 3D and the placed overhead supports after a survey change.
Station increases along the recorded axis in both driving directions.

## What to check in the two pilots

* Čechův most has 125 fitted bays including the short returns and six
  pairs of masts carrying two hanging globes each. The three arch runs follow
  the two measured pier intervals. The flanged web, paired roundels and braces
  dress the simplified solid shell. Its underside remains solid. Check the warm
  globes against the cool wash at each springing and the white centres of the
  roundels at night. The shared lamp level drives the wash on the weathered
  truss material. Its intensity and the pier facing are visual estimates.
* Most Legií has 314 stone bays including the short and curved returns. Each of the eight lookout projections has three
  domed posts and two curved returns with four balusters each. The fourth value
  on a post gives the outward bow to the next post. It ranges from 0.44 to
  0.70 m on these paving outlines. Check the gilded crest facing an approaching
  tram. Keep the left opening at stations 149–151 m and both
  pavilion clearances at 319–324 m. There are 18 lantern heads on existing
  masts and two independent lamp points at the east end in these tiles.
  The two shallow offsets and the broad island landing keep plain corners
  until there is evidence of their caps.

## Other deck checks

* On Štefánikův most the right sidewalk is missing between the surveyed road
  edge and the outer paved strip. The shell projects through this gap by up to
  44 cm. The build fills the walkable gap from those two outlines and the
  opposite sidewalk’s height before cutting the shell. Check the right path
  around station 104 m and the open stair on the left.
* At Dvorecký most compare the white blade railings and rectangular masts on
  both paths. The two left supports at stations 14.29 and 30.32 m have surveyed
  ties on the other side of a tile boundary from their track. With both ordinary
  supports and `?gfx=supports` there should be 34 fitted shafts, one short lamp
  per shaft. The right support at station 6.7 m has no tie height and stays unlit. Wire geometry stays unchanged. Deck triangles between red sidewalk
  pieces receive the same colour. White stripes follow the actual bed triangles
  and inner sidewalk edges. No rail, bed or sidewalk vertex changes.
* At Trojský most inspect the diagonal stays from across the carriageway.
  Each side has 49 distinct crown pins. The paired lower shoes sit on a
  continuous median. The two rows of 10 cm rods have at least 16 cm between
  their axes on this fit. Below 5.6 m the nearest bracket vertex was 1.81 m
  from a track centre sampled every 20 cm. The six outer lamp heads turn
  towards the carriageways above their rope collars. No new lamp columns
  stand under the arch.

## Placement and verification

`tools/tile_decks.py` stores the complete repeat origin in each affected deck
header. Pitch, profile and other approximations travel in `estimated`.
Source notes stay in truth. The page reads the deck records, with no second
request for the facts. Existing tiles keep their original bridges until the
batch owner builds decks, cut shells, features and packed objects together.
Check `layers.decks.edges` in the new index. In the console inspect
`window.tileObjects.bridgeEdges` (also `game.bridgeEdges` in either ride)
for runs, missing paving, estimates, support coordinates and lamp IDs.

A bay belongs to its centre’s tile and a separate post to its foot’s tile.
The fitted footway supplies the height, tied at tile seams to the measured
grade. Krejcárek follows the existing wall tops instead. The detailed ironwork
switches to a simpler silhouette at 70 m, the balusters at 42 m. The bridge
heads stay on by day even with the
optional street detail off. The build follows each archive lamp’s recorded mast first.
Only unassigned lamps need a nearby support on the same level. Only crossings with evidence for a repeating
installation allow the build to fill a missing record. Look for
`sources[].inferred` in the inspector. On graph `dc3f5662` the fit against the published
28 December features has 55 matched and 53 inferred mast heads and two
free-standing lights. The 98 converging survey points at Troja keep their IDs with
`lampBy: hanger` and light the road at night without columns in the tram path.
All six outer heads use archive lamps, including the final pair at station 249.6 m.

Turn on `?gfx=lamps` and repeat after dark to spot duplicates. Check in both
directions and reload on each side of the Čechův boundary at city x = −194 m.
The shader samples share the street light level. At dusk a daylight head
remains until the corresponding street batch is ready.

`tools/tile_bridges.py` clears the cut shell against the fitted paved edge
before packing the building triangles. Inspect both sides from below and
from the river. At Legií concentrate on stations 158–187 and 192–197 m
on the left and 310–318 m on the right. Check Hlávkův north left at
6–25 m and Čechův left at 63–67 m and right at 11–61 and 172–182 m.
Verify the plinth remains visible and the foot is closed underneath.
Compare the same cab views, rail and wire samples, timings, triangle counts
and retained batches on the two sides of the data change.

## Stone profiles

Hlávkův has five rails with four pairs of crossed rings on the centre post.
On Mánesův the solid panels carry a zigzag border and a folded diamond.
The stepped feet, narrow openings and upper shadow under the coping identify
Palackého. The far level keeps the openings between balusters and removes the
smaller facets. Check both levels in the view along the bridge.

## Limits of the evidence

At Trojský most the existing shell has a high arch and lacks long tension rods.
Dense survey points labelled as lights converge into the tram envelope. Their
longitudinal spacing informs the hangers. The two underside heights at each
crown station come from vertical intersections with the cut arch. The lateral
positions of the feet, their pairing, the rake and the bracket shapes are
estimates from the deck widths and oblique views. The round recesses in the
arch are unlit pending night evidence.
Hlávkův has plain centres in the relief rings. The six carved balusters per bay on
Palackého are a visual estimate. Dvorecký keeps the existing joints until their stations are confirmed.
The 2024 lamps on Libeňský await a dated check of surviving spans after the
2026 works. No part of this change moves tracks, kerbs or wire endpoints.
