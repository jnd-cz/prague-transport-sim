# Bridge edges and shared lamp posts (#1573)

The maintainer’s photos reviewed on 27 December 2026 establish the silhouettes.
The profiles’ dimensions, colours and repeat pitches are estimates. The station and
offset coordinates in `data/truth.json` come from the fitted ZPS pavement outlines
on graph `dc3f5662`, checked against Mosty 3D and the placed overhead supports.
Station increases along the recorded axis in both driving directions.

## What to check in the two pilots

* Čechův most has 114 iron bays with medallions, eight short returns and six
  pairs of masts carrying two hanging globes each. The three arch runs follow
  the two measured pier intervals. The flanged web, paired roundels and braces
  dress the simplified solid shell. Its underside remains solid. Check the warm
  globes against the cool wash at each springing and the white centres of the
  roundels at night. The shared lamp level drives the wash on the weathered
  truss material. Its intensity and the pier facing are visual estimates.
* Most Legií has 295 stone bays. Each of the eight lookout projections has three
  domed posts and two curved returns with four balusters each. The fourth value
  on a post gives the outward bow to the next post. It ranges from 0.44 to
  0.70 m on these paving outlines. Check the gilded crest facing an approaching
  tram. Keep the left opening at stations 149–151 m and both
  pavilion clearances at 319–324 m. There are 18 lantern heads on existing
  masts and two independent lamp points at the east end in these tiles.

## Other deck checks

* On Štefánikův most the right sidewalk is missing between the surveyed road
  edge and the outer paved strip. The shell projects through this gap by up to
  44 cm. The right path uses those two outlines and the opposite sidewalk’s
  height. Its only shell correction is on the right, from 4 to 248 m, between
  offsets −12.32 and −10.04 m. Check the 671 affected corners again if the
  survey changes. The stair on the left remains open.
* At Dvorecký most compare the white blade railings and rectangular masts on
  both paths. The two left supports at stations 14.29 and 30.32 m have surveyed
  ties on the other side of a tile boundary from their track. With both ordinary
  supports and `?gfx=supports` there should be 35 fitted shafts, one short lamp
  per shaft. Wire geometry stays unchanged. Deck triangles between red sidewalk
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
header. The local key includes the profile and the lamp type it reads from
`streetLamps`. Repacking the 18 existing deck headers in memory added 16,648
bytes across the city. The triangle payload is unchanged. Before the next
rebuild, the same profiles come from the facts on the line page or one read of
them on the city page. After rebuilding, check for `layers.decks.edges` in the
index and compare the two sets of runs in `window.tileObjects.bridgeEdges`
(`game.bridgeEdges` in a line game). Look there for missing paving and for
the mast coordinates and IDs behind each head.

A bay belongs to its centre’s tile and a separate post to its foot’s tile.
The fitted footway supplies the height, tied at tile seams to the measured
grade. Krejcárek follows the existing wall tops instead. The detailed ironwork
switches to a simpler silhouette at 70 m, the balusters at 42 m. The bridge
heads stay on by day even with the
optional street detail off. The archive’s matched light points give way to
one head on the mast that actually stands there. Turn on `?gfx=lamps` and
repeat after dark to spot duplicates. Check in both directions and reload
on each side of the Čechův boundary at city x = −194 m.

Three strips of the Čechův Mosty 3D shell protruded through the outer paving
by up to 49 cm. The measured `shellTrim` bands affect only the bridge class in
the cut buildings layer. They lower 102 distinct corners just below the pavement
before face normals are calculated. The source buffer and deck remain intact.
Check the left edge at stations 63–67 m and the right edge at 11–61 m and
172–182 m after a rebuild. A survey update may retire these adjustments.

The synthetic tile tests check local invalidation, retained deck coordinates,
fascia clearance and shared supports. The street-lamp bench checks the seam,
an opening, the shell correction, an unrelated light below the deck, both
lighting states and unload.
Before and after the batch, compare the same cab views and confirm the rail
and wire samples, camera timing, triangle counts and retained meshes.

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
