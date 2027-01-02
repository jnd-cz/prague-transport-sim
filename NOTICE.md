# Data sources and attribution

The game world is built from open data. The built data is not in this repository: it is fetched from the data store,
and each alpha tag's from that tag's public release ([DATA.md](DATA.md), Public data releases), with its
`LICENCES.md`; the game shows the attribution line on screen. Per source its licence, whether its raw files may be
public and what the built data owes each licence: `python -I tools/sources.py --licences`
([the decision](docs/decisions/2026-12-14-public-data-release.md)).

| Source | Used for | Licence and credit |
|---|---|---|
| OpenStreetMap (Geofabrik extract) | tracks, roads, stops, signals, buildings (fallback), greenery, water | © OpenStreetMap contributors, [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/) |
| PID GTFS (data.pid.cz) | timetable, stops, lines | ROPID, CC BY 4.0 |
| ČÚZK DMR 5G | terrain | © ČÚZK, CC BY 4.0 |
| ČÚZK correction grid (via PROJ-data) | ETRS89 → S-JTSK conversion | © ČÚZK, CC BY 4.0 |
| IPR Praha Geoportál: Budovy 3D, Mosty 3D, retaining walls, trees, orthophoto, terrain and surface models | buildings, bridges, walls, trees, lane lines, street lamps, terrain | datový podklad © IPR Praha, CC BY 4.0 (the surface model and the planning layers: CC BY, no version stated) |
| TSK hl. m. Prahy on Geoportál Praha: parking sections, street sections with their road class | parking at the kerb, the lanes' class | TSK hl. m. Prahy, CC BY (no version stated) |
| Prague Digital Technical Map (DTM, ZPS; archived DTMP) | surveyed streets, kerbs, street furniture | datový podklad © IPR Praha / DTM Praha, CC BY 4.0 |
| IPR Praha, *Standardy tramvajových tratí*: the network scheme of track surfaces (the network at 2025-12-31) | what a track is laid in where no fact, list, survey or lidar says | published by IPR Praha, no licence stated; the built data holds only the surface class per stretch of track read from the drawing, not the drawing |

**ODbL:** the built world data contains data derived from OpenStreetMap. Whoever receives it
(the published game data) receives it under the ODbL: it may be used, shared and adapted, with the
attribution above, and adapted databases shared further must stay under the ODbL. Its contents from the sources under
CC BY keep their credit.
