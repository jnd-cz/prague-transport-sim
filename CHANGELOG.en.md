# What's new

What changed in each version of the closed alpha on [sim.8b.cz](https://sim.8b.cz/), newest first. The menu names
the version you play under its buttons (Version alpha-N …), and the game shows this list under What's new. The numbers
in brackets are the [repository's issues](https://github.com/jnd-cz/prague-transport-sim/issues). Česky: CHANGELOG.md.

<!-- help -->
## alpha-10 (31 December 2026)

- **Track surface:** setts, panels and asphalt in the track as the aerial photos show them on a further 17 km of
  track; the ballast at Nádraží Modřany is back (#1545, #1553, #1620, #1637).
- **Signals:** stop lines stand at their own signals again, a signal takes the call of every tram that passes its
  stop line, and each switch has one lamp; cars obey lights on 615 more lanes (#1035, #1607, #1160).
- **Cars:** a tram no longer stands for good behind a car that never moves; cars come in ten classes at real
  sizes, from small cars to buses and lorries (#1160, #864).
- **Termini:** trams resting at a terminus stand on their own line's track, and a late one stays behind (#1608).
- **Buildings:** a building with something passing through it keeps its ground floor; walls stand on the map's
  outline, windows run unbroken along each wall (#199, #984, #732).
- **Bridges and underpasses:** railings, parapets and lamps on nine bridges; an underpass's road and sidewalk are
  no longer drawn over the street, track or bridge above it (#1573, #1638).
- **Trams:** exterior line signs and six-row PID departure boards; the T3's floor joined to its chassis and the
  front entrance open (#1572, #1250).
- **Stops:** the new furniture is lit after dark (shelter roofs, names, sign posts) and a shelter faces its own
  road (#1557, #889).
- **Driving:** the autopilot no longer stalls before a contact on a climb; the first shoe-brake stage as measured
  (13 kN); the city ride now scores passenger comfort (#1623, #1488, #1308).
- **Timetable:** holes in the run orders filled, and trams search ahead from their kept places (#1299, #1438).
- **Robustness:** the game survives the computer's sleep, lost graphics and slow sounds; a lost file is asked for
  again and a script that never answers no longer holds it up (#1605, #1590).
- **Text:** the panel and the boards look the same on every system, in a font the game brings (#1600).
- **Overhead line:** the wires that hold the air nodes slope from height to height (#1234).
- **Menu:** the experimental drawing switches are ticks in the Graphics tab; a link to the asset viewer
  (#1583, #726).
- **To try, by a switch in the address:** `&lanechange=1` cars change lane before a junction to reach their turn
  (#1508).
- **City rides:** Continue no longer doubles the passengers, and the card after a graphics failure
  says truthfully whether the ride is kept and from when. **Doors:** reversed while moving they no longer jump, and
  closing them again no longer charges the same passenger twice. After a collision, comfort points no longer drain
  while the tram stands (#1652).
- **Drivers' signs:** in the city they have their fixings and come in more kinds: section insulators, radio
  receivers and signs added from photographs. They are drawn without setting anything; the Graphics tab can turn
  them off (#1521).
- **Christmas lights on the lamps** follow the season by day, without a tick of their own (#1089).
- **Known faults:** low ceilings deep inside the depot halls; notches in the sidewalk at Divadelní, a dip in
  Legerova and a few small pits beside the track on lines 17 and 37 (#199, #1638).

## alpha-9 (2026-12-26)

- **Performance:** about twice the frames on a slow computer (the test Intel N100: from 12 to 24 a second) and no
  long stalls; the other trams, signs, signals and lamps are drawn together (#908, #1006, #1481, #1495).
- **First start:** a first screen with three choices: First drive with a short lesson, Take a ride (the tram drives
  itself, take over whenever you like) and Drive a shift. Both rides stay in the menu (#1450).
- **The screen while driving** is clearer: fewer messages at once, the controls on request with F1 (#1469).
- **Bridges:** decks with their roadway, sidewalks and tracks like a street, the track's surface from aerial photos;
  the hump in Nádražní street is gone (#733, #1510, #1114).
- **Christmas:** until 6 January a few trams wear strings of lights, and the greasing car 5572 drives its real
  route (#1547, #1554).
- **Day and night:** the light follows the game's clock and today's date: dusk, and after dark street lamps,
  windows and our headlights. New and on trial: if the game is slow after dark, choose Light → day in the menu. The
  state of the rail is now chosen apart from the weather (#1557).
- **Derailing:** a tram within the speed limit no longer derails just past a curve (#1475).
- **Overhead line:** masts on a slope or behind a wall show only what stands out of the ground (#1234).
- **Updates:** the game says when the server has a new version or is being updated (#1459).
- **To try, by a switch in the address** (`&gfx=` and names separated by commas): `lamps` street lamps, `stops` stop
  furniture, `signs` the driver's signs, `supports` overhead line supports, `tramtypes` low-floor tram types;
  `&historic=1` historic cars (#1089, #889, #1521, #1234, #1520, #1519).

## alpha-8 (2026-12-20)

- **Trips** run their own route in the right direction with a newer timetable too (#1017).
- **Performance:** traffic is "automatic": a slower computer lowers it by itself after 20 seconds; the mirror in
  every other frame on a slow machine, less computing for cars and pedestrians (#705, #908).
- **The view** from the cab no longer sways on straight track (#705).
- **Pedals:** the Logitech G29 works by itself; calibrate others under Controls → Physical pedals (#592).
- **A wrong turn at a terminus:** serve the other platform for 30 points, not 150 (#1261).
- **Map:** F2 or a tap on the minimap shows the whole trip; the minimap shows 1.2 km ahead (#1261).
- **Signals and switches:** switch lamps agree with the signals and no longer hide each other; at five places
  trams no longer stop short of the stop sign (#1252, #1399, #733).
- **Pedestrians and cars:** people on the pavements, not the rails; cars in tunnels and people in underpasses
  below ground; people walk to the doors along the platform (#1189, #1244, #556, #1203).
- **Announcements:** changes to the metro and trains, exits into the roadway; pronunciation corrected (#894).
- **Rails** no longer sink under their bed and have a groove (#1407); **the desk** is continuous on a wide
  screen (#734).

## alpha-7 (2026-12-17)

- **Free ride across Prague** from any stop, with a destination and the way to it; the five original lines stay
  (#1111, #1146, #1125, #1126, #1183).
- **Drive a scheduled run:** a trip by line, time or stop, a whole duty from the depot and back, a ride resumed
  from the menu (#985, #1184, #1185, #1257, #1261, #1263, #1382).
- **Traffic:** other trams by the timetable, cars in lanes, pedestrians on pavements and crossings; High traffic
  is experimental (#35, #1190, #1191, #1192, #1193, #1284, #1285).
- **Pedestrians and passengers:** new animated figures that keep their look on the way into the tram; boarding
  shows in the mirror (#944, #945, #1203, #1342, #1382).
- **Signals and switches:** trams obey the junction signals; switch numbers and signal plates (#33, #1057, #1068,
  #1195, #1252, #1382).
- **Weather and heating:** longer braking in rain, on leaves and on ice; points lost for a cold or hot saloon
  (#1310).
- **Driving the T3:** brake lights, the reverser and backing up at up to 10 km/h (#640).
- **Phone and tablet:** brake on the left, drive on the right, hold STOP, tap the mirror to enlarge it (#661,
  #1288).
- **Sound and look:** the T2R 6004 saloon sound, the bell of car 6003, an Advent tram and 4K liveries (#50, #956).
- **The city** loads as you drive; bridges with pavements, surveyed poles, three tunnels (#715, #1018, #1078,
  #1152, #1174, #1378).
- **Stops:** the name and the platform's letter on the stop sign, Czech announcements on the whole network (#674,
  #894).
- **Timetables** from the nightly archive: the past month and the days ahead (#1201, #1204, #1210, #1299).
- **The menu** has tabs and opens anywhere in the city; a performance report can be sent from it (#896, #1202,
  #1225).

## alpha-6 (2026-11-29)

- **Stops:** shelters from IPR's catalogue where the survey has them and in sidewalk recesses (instead of the old
  glass box), benches, bins, bicycle stands, bollards and glass railings along the platforms (#889).
- **Streets:** manhole covers, gully grates, hydrant and valve boxes at their real sizes; catenary poles and wall
  rosettes stand where the line's build places them (#14).
- **Stop announcements** in Czech on line 17, a pilot (#894).
- **The contact wire** comes down under low bridges and structures, and the pantograph follows it (#71).
- **Passengers:** those boarding wait beside their doors, those getting off go straight out and keep to the platform;
  with only the front door open (Dveře I), those waiting walk to it and the first car's passengers leave through it;
  the first terminus starts with an empty car (#249).
- **Cars** keep off the tracks where they would have to stand on them: they wait for room past them (#602).
- **The ground:** every line built again: walls, stairs, walkways at walls, ramps, lawns, islands, bridges at their
  heads and under streets (#757, #653, #13, #742, #770, #638, #867, #824), track heights on grass track (#876).
- **Performance and picture:** render scale and antialiasing in the menu (antialiasing on), no black frame when the
  quality changes, and the performance test says where a frame's time goes even without the graphics card's timer
  (#705).
- **The version** in the menu names the release, and this list is new (#931).

## alpha-5 (2026-11-25)

- Passengers on our tram: boarding and getting off at the doors, seated and standing (#249); pedestrians animated in
  view (#251).
- Five types of street vehicles (#250) that give way at the tracks (#602).
- The ground loads in tiles from a prebuilt mesh (#30, #509); walls, stairs, terraces, paved yards and platforms from
  the survey (#757, #697, #447, #776).
- The driver's panel and cab after car 6921 (#246); the T2R 6004 sound pack (#636).
- Simple controls with a sprung lever (#837); a run independent of the frame rate (#722).

## alpha-4 (2026-11-15)

- The game keeps real time below 20 frames a second (#609); draw distance by the fog and by size (#610).
- The autopilot drives closer to a real ride's times (#502).
- Vehicle packages, liveries, fleets and sound packs (#530, #529, #527, #528).
- Gamepad controls (#592); cab and outside views (#597, #541).
- Track beds by their style (#52, #547, #548), lowered kerbs at crossings (#303), street surfaces (#512).

## alpha-3 (2026-11-11)

- Phone: full screen, landscape, the controls under both thumbs (#485).
- The distance to a speed limit in whole metres (#486); the version in the menu with its accents right (#487).

## alpha-2 (2026-11-11)

- The performance test measures from the departure, the reference run from Palackého náměstí (#350).

## alpha-1 (2026-11-11)

- The first closed alpha on sim.8b.cz (#350).
<!-- /help -->
