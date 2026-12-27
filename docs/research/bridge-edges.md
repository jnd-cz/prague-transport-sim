# Bridge edges and shared lamp posts (#1573)

The maintainer’s photos reviewed on 27 December 2026 establish the silhouettes.
The profiles’ dimensions, colours and repeat pitches are estimates. The station and
offset coordinates in `data/truth.json` come from the fitted ZPS pavement outlines
on graph `dc3f5662`, checked against Mosty 3D and the placed overhead supports.
Station increases along the recorded axis in both driving directions.

## What to check in the two pilots

* Čechův most has three arch runs, 122 iron bays and six pairs of masts carrying
  two hanging globes each. The two outer pier intervals follow the measured
  soffit. The cross braces and circular bosses dress the simplified solid shell.
  Its underside remains solid. Check the globes in daylight and against the cool
  strips at night.
* Most Legií has 295 stone bays. Four pairs of lookout projections take three
  domed posts each. Keep the left opening at stations 149–151 m and both
  pavilion clearances at 319–324 m. There are 18 lantern heads on existing
  masts and two independent lamp points at the east end in these tiles.

## Placement and verification

`tools/tile_decks.py` stores the complete repeat origin in each affected deck
header. The local key includes the profile and the lamp type it reads from
`streetLamps`. Repacking the 18 existing deck headers in memory added 14,224
bytes across the city. The triangle payload is unchanged. Before the next
rebuild, the same profiles come from the facts on the line page or one read of
them on the city page. After rebuilding, check for `layers.decks.edges` in the
index and compare the two sets of runs in `window.tileObjects.bridgeEdges`
(`game.bridgeEdges` in a line game). Look there for missing paving and for
the mast coordinates and IDs behind each head.

A bay belongs to its centre’s tile and a separate post to its foot’s tile.
The fitted footway supplies the height, tied at tile seams to the measured
grade. Krejcárek follows the existing wall tops instead. The mesh levels
switch together at 42 m. The bridge heads stay on by day even with the
optional street detail off. The archive’s matched light points give way to
one head on the mast that actually stands there. Turn on `?gfx=lamps` and
repeat after dark to spot duplicates. Check in both directions and reload
on each side of the Čechův boundary at city x = −194 m.

The synthetic tile tests check local invalidation, retained deck coordinates,
fascia clearance and shared supports. The street-lamp bench checks the seam,
an opening, an unrelated light below the deck, both lighting states and unload.
Before and after the batch, compare the same cab views and confirm the rail
and wire samples, camera timing, triangle counts and retained meshes.

## Limits of the evidence

At Trojský most the existing shell has a high arch and lacks long tension rods.
Dense survey points labelled as lights converge into the tram envelope. Their
longitudinal spacing informs the new hangers. The transverse feet, rake and
attachment heights are provisional. The model leaves wire anchors in place.
Hlávkův has plain centres in the relief rings. Palackého has only a coarse
infill. Dvorecký keeps the existing joints until their stations are confirmed.
The 2024 lamps on Libeňský await a dated check of surviving spans after the
2026 works. No part of this change moves tracks, kerbs or wire endpoints.
