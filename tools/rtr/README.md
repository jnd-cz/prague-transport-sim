# Prague vehicle study

Run `python -I tools/rtr_preview.py` from the checkout and open
[the viewer](http://127.0.0.1:8743/tools/rtr/?drive). A different port can be selected with
`--port`. The console prints the address. Ctrl+C stops the preview.

- Choose a vehicle and colour. Drag to orbit, scroll to zoom, or use **Side** and **Reset view**.
  **Compare** places the game's corresponding car in the far lane at the same scale.
- **ČD 810** starts with a Bdtax 782. Switch between red and light blue or uncouple the trailer.
  This is a static study on standard-gauge rails. The tram game has no heavy-rail service.
- **Drive line 17** opens the actual game with the local road fleet. This requires the usual
  [game data](../../DATA.md). The normal development server can display the studio at
  `/tools/rtr/` but keeps its regular traffic. Both pages use the game's Three.js CDN.

The loopback server substitutes two ES modules in HTTP responses. The original modules remain
accessible with `?original`. Small cars and saloons become Fabias and Octavias, one in three
compact IDs becomes a 120, and every 23rd moving ID cycles through the five Karosa liveries.
This deliberately raises their frequency for inspection. Buses follow ordinary car paths, with
no passenger service, swept-path checks for long vehicles or timetable. Traffic receives the
vehicle dimensions in [types.js](types.js) before spawning. The Škodas take the traffic paint.
Each visible material is one instanced draw with the normal traffic pose and fade. The models
use a single mesh level, fixed wheels, lamps and plates. The generated fleet retains its LOD,
steering and lighting. No production module imports the study. The release excludes `tools/`.

## Source and terms

Models and textures by **Karel**. [The author's terms](https://rtrmodels.weebly.com/) allow
editing, copying and use in other products provided use is free to others. Contact the author
before any financial release. The project's code licence does not apply to these models.
The [asset register](../../ASSETS.md#karels-vehicle-study) lists each file and its source.
The [30 December 2026 decision](https://github.com/jnd-cz/prague-transport-sim/pull/1354#issuecomment-8218822940)
keeps the twelve conversions in this repository under Karel’s terms, outside the AGPL.
See the [licence notice](models/LICENSE.txt) beside the files. The [converter](../rtr_models.py)
pins each ZIP by SHA-256.

| Author's pages | Inputs | Selected models |
|---|---|---|
| [Road](https://rtrmodels.weebly.com/others.html) | [col-cars_pack02.zip](https://rtrmodels.weebly.com/uploads/1/5/4/2/15421924/col-cars_pack02.zip) | Škoda Fabia, Octavia and 120, lights off |
| [Road](https://rtrmodels.weebly.com/others.html) | [czech_buses.zip](https://rtrmodels.weebly.com/uploads/1/5/4/2/15421924/czech_buses.zip) | Karosa C 734 and C 954e, two and three liveries |
| [Rail](https://rtrmodels.weebly.com/models.html) | [czech_local_train.zip](https://rtrmodels.weebly.com/uploads/1/5/4/2/15421924/czech_local_train.zip) | ČD 810 + Bdtax 782, red |
| [Rail](https://rtrmodels.weebly.com/models.html) | [810_in_other_colors.zip](https://rtrmodels.weebly.com/uploads/1/5/4/2/15421924/810_in_other_colors.zip) and [810_lightblue.zip](https://rtrmodels.weebly.com/uploads/1/5/4/2/15421924/810_lightblue.zip) | Alternate meshes with blue textures, stored separately |

To regenerate, put the five ZIPs together outside the site and run
`python -P -E tools/rtr_models.py PATH_TO_ZIPS` with NumPy and Pillow. The converter reads only
the selected text DirectX meshes and textures, changes axes to +X forward and Y up, centres at
ground level and embeds the DDS images as PNGs in each GLB. The missing road shadow DDS occurs
on two flat triangles per model. The converter checks and drops those triangles. No game files,
audio or installation scripts are needed.

Fabia and Octavia lengths approximate the source bodies within 2 cm. Length references for the
[120](https://auta5p.eu/katalog/skoda/s120_03.php),
[C 734](https://static.bmhd.cz/data/bmhd-archiv/prospekty/docs/C734.pdf),
[C 954e](https://wikibus.blob.core.windows.net/sources1557/Karosa%20C954E.pdf#page=6),
[810](https://www.atlaslokomotiv.net/loko-810.html) and
[trailer](https://www.atlasvozu.cz/rada/cd/63-BDtax782.html) set the longitudinal scale.
Both rail vehicles measure 13.970 m over buffers. The preview uses nominal road body widths
without mirrors. In particular the C 734 mesh measures about 2.38 m below the mirrors and the
simulation reserves 2.50 m.

Run `python -P -E tools/test_rtr_models.py` for the asset and register checks.
Run `python -I tools/test_all.py --browser -k test_rtr_preview` for the viewer and traffic checks.
For pictures run `python -P -E tools/test_rtr_preview.py --pictures reports/rtr` in a heavy
queue turn. The traffic check skips without line 17 data.
