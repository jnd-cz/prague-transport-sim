# What's new

What changed in each version of the closed alpha on [sim.8b.cz](https://sim.8b.cz/), newest first. The menu names
the version you play under its buttons (Version alpha-N …), and the game shows this list under What's new. The numbers
in brackets are the [repository's issues](https://github.com/jnd-cz/prague-transport-sim/issues). Česky: CHANGELOG.md.

<!-- help -->
## alpha-9 (draft)

- **Performance:** about twice the frames on a slow computer (the test Intel N100: from 12 to 24 a second) and no
  long stalls; the other trams, signs, signals and lamps are drawn together (#908, #1006, #1481, #1495).
- **First start:** a first screen with three choices: First drive with a short lesson, Take a ride (the tram drives
  itself, take over whenever you like) and Drive a shift. Both rides stay in the menu (#1450).
- **The screen while driving** is clearer: fewer messages at once, the controls on request with F1 (#1469).
- **Bridges:** decks with their roadway, sidewalks and tracks like a street, the track's surface from aerial photos;
  the hump in Nádražní street is gone (#733, #1510, #1114).
- **Christmas:** until 6 January a few trams wear strings of lights, and the greasing car 5572 drives its real
  route (#1547, #1554).
- **Derailing:** a tram within the speed limit no longer derails just past a curve (#1475).
- **Overhead line:** masts on a slope or behind a wall show only what stands out of the ground (#1234).
- **Updates:** the game says when the server has a new version or is being updated (#1459).
- **To try, by a switch in the address** (`&gfx=` and names separated by commas): `lamps` street lamps, `stops` stop
  furniture, `signs` the driver's signs, `supports` overhead line supports, `tramtypes` low-floor tram types;
  `&historic=1` historic cars (#1089, #889, #1521, #1234, #1520, #1519).

## alpha-8 (2026-12-20)

- **Trips run their own route in the right direction.** With a newer timetable many trips started at the wrong
  terminus or took another line's route: line 12 to Barrandov left from Barrandov, and line 24 from Spořilov stood
  at Vozovna Kobylisy. Every trip now gets its own route from its stops, however new the timetable is (#1017).
- **Smoother driving on slower computers.** Traffic is now set to "automatic". When a computer cannot keep up with
  medium traffic, the game lowers it to low after about 20 seconds of driving, says so, and starts there next
  time. Your own choice on the Gameplay tab still holds. Cars and pedestrians take less computing, the mirror is
  drawn in every other frame on a slow machine, and the game frees memory after the previous ride or a
  performance test (#705, #908).
- **A steady view from the cab.** The cab no longer sways artificially on straight track. Cant in curves, changes
  of gradient, acceleration and braking still show (#705).
- **Physical pedals.** The Logitech G29 works by itself in Advanced controls. Calibrate other pedals under
  Controls → Physical pedals (#592).
- **A wrong turn at a terminus.** If you end up at another passenger platform of the terminus, you can serve it
  and lose 30 points in all, not 150. Backing out and long detours still cost 150 (#1261).
- **Map.** F2 or a tap on the minimap shows the trip you are driving from terminus to terminus. The cab's minimap
  shows the route 1.2 km ahead, without later passes through the same place (#1261).
- **Signals and switches.** At eleven reviewed forks the switch lamp agrees with the tram signal. The lamps of
  neighbouring switches hang side by side and no longer hide each other. A signal shared by two directions
  stands before the fork, and doubled signals are drawn once. At Palackého náměstí and four other places trams
  no longer stop at a signal short of the stop sign (#1252, #1399, #733).
- **Pedestrians and cars.** On streets with trams people walk on the pavements, not on the rails. Cars in tunnels
  and people in underpasses and metro vestibules are below ground. Cars no longer drive over the platforms at
  Želivského and Trojská. People at a stop walk to the doors along the platform, not through the road
  (#1189, #1244, #556, #1203).
- **Announcements.** Free rides and timetable runs now say "Přestup na metro", "Přestup na vlak" and "Výstup do
  vozovky". The pronunciation of several names is corrected, and Nákladové nádraží Žižkov in Olšanská street is
  announced by platform (#894).
- **Rails** no longer sink under their bed in places, and they have a groove (#1407).
- **Wide screens.** The cab's desk is continuous on an ultrawide screen, with no gaps or cut panels (#734).

## alpha-7 (2026-12-17)

- **Free ride across Prague.** Choose any stop and direction. Set a destination to see the route and let the game
  set the switches for you. The original five lines are still in the menu (#1111, #1146, #1125, #1126, #1183).
- **Drive a scheduled run.** Find a trip by line, time or stop. You can drive the whole duty from leaving the depot
  to returning there, skip the wait before departure and resume a ride from the menu. Only trips that end at Libuš
  show the warning about finishing there (#985, #1184, #1185, #1257, #1261, #1263, #1382).
- **Traffic around your tram.** Other trams follow the timetable and yield to one another at junctions. Cars follow
  lanes and pedestrians use pavements and crossings. Traffic defaults to Medium. High is experimental and can cause
  traffic jams (#35, #1190, #1191, #1192, #1193, #1284, #1285).
- **Pedestrians and passengers** have new textured, animated models. They keep the same appearance and clothes from
  the pavement to the tram, choose available doors and turn towards the exit before getting off. You can also watch
  them boarding in the mirror (#944, #945, #1203, #1342, #1382).
- **Signals and switches.** Trams obey the junction signals. At Palackého náměstí the signal beyond the platform
  lets you go straight or turn right. More switches have numbers, and each lamp in a P and L pair has its own plate
  (#33, #1057, #1068, #1195, #1252, #1382).
- **Weather and heating.** Allow more braking distance in rain, on fallen leaves and on ice across the network.
  Heating affects the temperature in the cab and saloon. You can lose points if passengers get too cold or too hot
  (#1310).
- **Driving the T3.** All three models have working brake lights and a reverser. After stopping you can back up along
  the route you just travelled at up to 10 km/h (#640).
- **On a phone or tablet**, brake on the left and drive on the right. Tap a step or slide along the pedal to select
  it. Hold STOP for emergency braking. Tap the mirror to enlarge it (#661, #1288).
- **Tram sounds and liveries.** All three T3s default to the T2R 6004 Saloon pack with recorded doors and contactors.
  The bell comes from car 6003. The built-in T3 gains an Advent tram and 4K liveries (#50, #956).
- **The city** loads as you drive. Look for bridges with pavements, surveyed overhead poles and the tunnels at
  Barrandov, in Třebenická and under Vyšehrad. Plain walls no longer flicker over building façades. The mirror now
  follows your antialiasing setting (#715, #1018, #1078, #1152, #1174, #1378).
- **Stops** have names in capitals and a platform letter on the stop sign. Czech announcements cover the whole
  network (#674, #894).
- **Timetables** from the nightly archive cover the past month and upcoming days. They include weekend run numbers
  and flag days with incomplete data (#1201, #1204, #1210, #1299).
- **The tabbed menu** opens anywhere in the city. Send a performance report with a breakdown of frame time from
  the menu, while paused or at the end of a ride (#896, #1202, #1225).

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
