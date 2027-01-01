# Tatra T3 — Prague trams

**English** · [Česky](README.md) · [For developers](DEVELOPING.md) · [Your own vehicles](docs/vehicles.md)

Tram driving on a Tatra T3 in a 3D Prague built from real data: the runs of the day's timetable and free
rides over the whole tram network. The data: OpenStreetMap (track network, roads, greenery), the Prague
Digital Technical Map (surveyed streets, the transport layer DI for the track), IPR Praha 3D buildings and
bridges, lidar terrain, and the PID GTFS timetable.

## Run

```bash
python tools/serve.py 8742
```

Open http://localhost:8742. There's no build step: plain ES modules, with Three.js loaded from a CDN.

A fresh clone first needs the game data: [Set up](DEVELOPING.md#set-up).

<!-- help -->

## Gameplay

### Your shift

- The first time, the game greets you with three choices: **First drive** (a short lesson on line 17 from Podolská
  vodárna by Výtoň to Palackého náměstí: one prompt at a time, the doors, setting off, coasting, braking, a stop, the first
  signal, switch, lower speed limit and car in the way; no timetable and no points, on the simple controls, and the lesson can be skipped), **Take a ride** (line 22 from Národní divadlo to Pohořelec: the tram
  drives itself, you watch from outside, and a strip over the desk offers to change the view and to take over; points
  count from the takeover) and **Drive a shift** (the menu). Both rides then stay in the menu, on the Drive tab; after a Reset (Data) the game greets you again.
- The game opens with the menu over the city, where you last drove (the first time at Dědina, a quiet stop whose
  surroundings load quickly). A run of the
  timetable or the free ride from the menu begins right there, with no page load; "Back to menu" pauses the ride and
  shows the menu over it. The games on the five built lines stay in the line list as legacy: each loads its own world.
  Their stop posts list the day lines serving each stop; trams of those lines run ahead of you.
- **Free ride** (first in the menu's line list): the whole network, no timetable. Type a start stop's name (without
  diacritics is fine), pick its platform by the stops that follow it, and Start: the tram stands at that platform,
  facing that way. You set the switches: Tab, like the radio, sets the junction ahead to its next way out, left,
  straight or right, every switch of that corner together; in a depot it sets the switch ahead alone, one at a time.
  The switch iron and the contacts in the wire work one switch too; with Automatic switches (the default) the radio
  sets the way to an end stop by itself and the contacts set none. Name an end stop as well and the menu shows the
  way there (km and facing switches), or why there is none (the planner looks for a forward route); in
  the ride the way is drawn on the map in blue and, before each facing switch, the screen says which side to take and
  whether the switch lies so. Leave the way and a new one is found from where you are. The autopilot does not drive
  the free ride yet. The free ride's choice is kept on this device.
- Stops come with real departure times. Open the doors, wait for boarding and depart on time; early
  departures cost the most. Request stops (✋) can be passed when nobody waits.
- You serve a stop when the tram stands in the place set by its front:
  - **At a platform at least 15 m long,** where the data has one: the whole set stands alongside it, its rear
    at most 3 m short of the platform's start and its front at most 4 m past its end. A second set can serve
    the stop behind the first, on a longer platform even two 2×T3 sets in a row (about three stops in four).
    At a platform shorter than the set, the front between 8 m before its end and 4 m past it is enough. The front at
    the stop sign (2.5 m before it to 3 m past it) always serves the stop, even where a longer set's rear stands off
    the platform: passengers board through the doors along the platform.
  - **Elsewhere:** the front between 20 m before and 12 m past the stop sign.
- The stopping point is the stop sign, for every set and whatever the signals: within 3 m of it earns a precision bonus of 15 points. Stopping a little
  past it happens in reality too and people still get on and off, so up to 4 m past the sign costs nothing;
  more than 4 m costs 20 points, even though the stop is served. Stopping further back in the allowed place costs
  nothing.
- Passengers: an on-board counter (normal capacity 110, crush 160 per car). Demand follows the time of day:
  morning (7–9:30) and afternoon (15:30–17:30) peaks bring crowds, nights are quiet; a full car leaves people
  for the next tram. At a line's first stop the car starts empty and people only get on. People waiting for other
  lines stand only at stops that other lines serve. While the tram stands at a stop, more people come from both ends
  of the platform, as many as come in the line's interval by the timetable, and board if they reach a door still open.
  Someone who sees that walking would not make the departure but running would breaks into a run. The driver does not
  wait for those walking; for those running when the tram is ready to leave they may: each of them who gets on is worth
  5 points, while lateness costs points. Whoever misses the tram stays at the stop, without a penalty. Those who got off
  walk to the nearer end of the platform. Whoever walks or runs in is one figure from the platform to their place inside.
- Getting on and off takes as long as the passengers need to pass the doors: each door has two streams, those
  standing or sitting nearest the doors get off first, then those waiting board and go to sit or stand. Those getting
  off stand up as the tram comes into the stop and wait at the doors, so they are out as soon as the doors open. A car has
  24 seats and 81 standing places; above these 105 it only counts the passengers (up to 160). About one boarder in
  five stands even with seats free; seats that come free go to standing passengers who want to sit, also while the
  tram drives.
  Whoever is on the steps when you close the doors gets through; the others wait at the doors and get on when you open
  them again (closing on them costs 15 points each); if you leave, they stay at the stop. Anyone who could not get off
  gets off at the next one.
  `U` (Dveře I) opens the front door by the driver alone: the driver gets out there with the switch iron, and you let in
  someone running up from the front. Those waiting walk to it and get on; the first car's passengers get off through it,
  the second car's can't until you open all the doors with `D`.
  With the detailed tram model (the default) you see them: sitting and standing through the windows, getting off and
  on by the steps, those waiting walking from the platform to the doors, and in the right mirror who is still
  boarding. Those above the 105 a car only counts are seen on the steps and outside only.
- Line changes: a trip can change its number along the line's route and at a terminus (line 9 continues as 10 at Nákladové
  nádraží Žižkov): passengers may stay aboard, only those who would get off there anyway do; the route boxes and the HUD
  switch, the tram departs as 10.

### Keys

| key | what it does |
|---|---|
| `W` / `↑` | towards drive (steps J1–J5; simple: a step at once, held two more a second, let go the lever is on 0 as after N; advanced: a tap to the next step, held on) |
| `S` / `↓` | towards brake (B1–B5, the same) |
| `Space` | emergency and track brakes (held) |
| `N` or `0` | both pedals released (coast) |
| `1`–`5` | a drive step; with `Shift` a brake step |
| `R` | park and unpark the brake pedal (advanced controls) |
| `End` / `Insert` / `Home` | control switch 0 / 1 / 2. A shift starts with control on. After switching off, select 2 to start and release to return to 1. |
| `Page Up` / `Delete` / `Page Down` | reverser forward / neutral / reverse. Neutral coasts without electric braking. Stop before changing to the opposite direction. Back along the route already travelled at up to 10 km/h. |
| `Backspace` | cab rescue brake. Reset with position 2. |
| `J` | exterior lights day / night. Night adds position and tail lamps. |
| `A` | sand (held) |
| `D` | doors (Dveře II: all of them) |
| `U` | the front door by the driver alone (Dveře I) |
| `B` | bell |
| `Y` | the **Výhybka** button: current through the contact (held) |
| `C` | heating cut-out (held under a contact, to coast through) |
| `X` | set a switch with the switch iron (tram stopped; the front door opens and shuts for the driver by itself) |
| `H` / `K` / `F` | saloon seat heaters / cab heater / waste-heat flap |
| `Q` / `E` or `←` / `→` | look out of the left / right window (held) |
| `G` | zoom the cab view three times, as a driver looks into the distance: a sign reads at 75 m (held, also while paused) |
| `Z` | right mirror on and off |
| `Tab` | the junction ahead set to its next way out, like the radio (in a line game: the driver's panel folded into a narrow strip and back) |
| `,` / `.` | indicators left / right (again: off); given before a turn at a junction and at a stop where passengers cross a car lane (right, from braking into it until pulling away) |
| `/` (on a Czech keyboard `-`) | hazard lights |
| `L` | high beams: held, a flash; with `Shift`, on and off |
| `V` | cab or outside view |
| `O` | autopilot on and off |
| `T` | the city, a run: skip a wait before a departure (the autopilot drives, to a minute before it) |
| `F1` | The controls drawn on the device you are using (keyboard, gamepad, touch), the basic ones first. The ride pauses. Close with `F1` or `Esc`. For the first 15 seconds of a ride a small hint above the desk names the key. |
| `F2` | Pause and show the current trip from terminus to terminus. You can also tap the minimap. Close with `F2` or `Esc`. The minimap shows the last 200 m in violet and up to 1,200 m ahead in red. |
| `M` | sound on and off |
| `P` / `Esc` | pause |
| `F9` | write to us (feedback) |

The dead-man pedal, when it is on in the menu, is `Shift` held.

### Driving

- **The T3's TR 37 equipment:** two pedals without detents. A drive step (J1–J5) sets a current, which the
  accelerator holds by stepping through its 99 positions (resistors to 75, field weakening at 80–95); a
  brake step (B1–B5) sets a brake current; the electric brake fades below ≈6 km/h, where the shoe brakes
  come in (partly on steps 3–4, fully from step 5 or parked); the end of the brake stroke adds the track
  brakes. An open door or a brake pedal off zero cuts traction. Right after driving the brake builds
  slowly, and step 5 then brings the shoes in at speed: wait 2–3 s between them, for the accelerator to return
  to its base position. The dashboard's pedal
  bar shows the pedal (drive up, brake down, P parked) and the accelerator.
- **The accelerator** (*zrychlovač*, the yellow bar beside the pedals, position 1 at the bottom, 99 at the top) is
  turned only by its pilot motor, about 20 positions a second at most, and steered by the limiting relay from the
  current: driving it cuts out resistance, the faster the higher the step. Pedal off it holds a small preparation
  current, so it comes back as the speed falls (about 31 at 20 km/h, 50 at 30 km/h) and rises again going
  downhill; braking it holds the step's current: the higher the step, the lower it stands. High means little
  resistance when driving and much when braking.
- **Power:** the voltage on the wire falls with your current, your distance from the substation and the current of
  other trams on the same feed (the line's resistances are an estimate, the substations from OSM). On the resistors
  that does not change the force, the accelerator only stands higher; above them a weak wire means less pull and a
  lower top speed. The electric brake does not care. The motor-generator and both fans share one shaft and its
  series motor runs with the voltage: so the tone falls as you pull away, and falls too when the shoes' release
  magnets load the dynamo; the regulator holds the on-board 26 V. The info panel shows the voltage, the
  substation, the on-board voltage and the rpm.
- **Controls** (menu): *Simple* moves a lever by steps and works the pedals as a driver would, parking
  whenever the car stands. The lever is sprung: W/S moves it a step at once and held two more a second (on
  step 5 after 2 s), let go it is on 0 as after N (the pedal up in under half a second), so a tap gives a
  step for a moment; 1–5 and Shift+1–5 set a step that stays; *Advanced* moves the pedals themselves (a tap to the next
  step, held on at 20°/s; held keys stop at brake step 5) and R parks and unparks the brake pedal; after
  parking the shoes release fully only with the drive pedal. Space is the emergency stop in both; in Simple,
  let go, the lever is on 0, and to brake on, hold S or the brake pedal while letting go: then it is on brake step 5.
- An empty car accelerates at 0.6–1.8 m/s² by step, a full car more slowly; gravity on gradients (Chotkova
  ~7 %), curve resistance, rolling back when the brake is released on a hill, lateral comfort in curves.
- What lies on the rail sets the adhesion: dry, wet, wet with leaves, snow and ice. Rain and snow reduce it. Watch
  for patches of crushed leaves in autumn and icy rails at pedestrian crossings in winter. Too much power spins the
  wheels, too much brake locks them (flats). Hold A to sand; the emergency brake sands automatically and its magnetic track
  brakes don't depend on adhesion.
- Speeds: 50 km/h unless the track's posted speed says otherwise, up to the T3's 65 km/h. Each curve allows
  √(a·R) with 0.8 m/s² unbalanced lateral acceleration, at least 15 km/h unless the track is posted lower. A facing
  switch is 15 km/h from its blades to its frog, whichever way it is set, until the rear of the tram has passed.
  A turning loop is 15 km/h from the switch into it to the switch out of it. The front passes the sign of a stop
  where the train does not stop at 30 km/h at most (a point limit: the train may speed up once the front is past).
  Curves on dedicated track are banked (up to 100 mm cant, level at stops and near the termini); the tram and the
  view lean into them.
- Sets: most lines run two-car T3 multiple-unit sets (2 × 15.2 m over couplers, both cars powered, six
  doors); line 23 runs a single heritage car. A run of the timetable has the set its line runs with. A free
  ride has one car, or as many as "Set" in the menu says. Each car follows the track on its own bogies.

### Switches

- Every facing switch has an overhead contact (yellow plate, white sign with a black triangle), worked by
  the pantograph: pass under it drawing current to set the turn, or coasting to go straight — also right
  after a stop, at a signal or on a hill (judging that is part of the driver's skill).
- Current also flows with the **Výhybka** button (Y, as on T3SUCS: only with drive off and the accelerator up to
  position 30, about 20 km/h) and — in winter — through the heating,
  unless you hold the heating cut-out (C) while coasting under the contact.
- Contacts are ~22 m before the switch but never where a tram stands with its pantograph at a stop or
  signal. Trailing switches (where tracks join) need nothing; diamond crossings are not switches.
- The red LED signal before each switch shows the blade position (an arrow left or right, a vertical bar for
  straight) and blinks while the switch is locked. If you got it wrong, stop and use the switch iron (X).
- The speed switches R07 (Kotlářka, line 9) and R09 (Podolské nábřeží, line 17) have their own signals: the
  number plate, the call signal, the entry sleeper signal and the white LED arrow over the number. With automatic
  switches the tram registers itself as its front passes the number plate (the receiver): the switch is thrown and
  locked, the call signal lights the way for 5 s, and in the circuits the number under the arrow is the speed the
  switch may then be passed at (R09 straight 30, R07 straight 50, diverging 35 km/h; a way at 15 km/h shows no
  number, the Simple controls show 15). Without registration the number stays dark and the switch is passed like any
  other, at 15 km/h. In the city without automatic switches, Tab before the number plate sets the radio's selector
  (the first press the way the route takes, each further press the next way).

### Signals

- Prague tram signals (four lamps: three on top, one below): the two outer top lamps = stop; top middle +
  bottom = go straight; top left/right + bottom = go left/right; a blinking GO aspect means it is ending. With a choice
  in the menu (Gameplay) the call signal tells it instead: it blinks under a steady GO, as DPP's rule book D 1/2 has it.
- The call signal below shows three LED bars (\ | /): the bar of the coming direction lights yellow once
  the tram is detected and blinks just before GO. Distant signals with a yellow "P" plate stand before
  signals hidden behind curves.
- Junctions: each signal belongs to a junction controller that serves the trams, the cars and the walkers in
  turn. A tram calls it with its pantograph under a contact in the wire before the junction, and trams have
  priority; the other trams obey it too. If the call signal stays dark, stop just before the signal: once the tram
  has stood for 10 s, the driver calls by hand. Cross traffic drives along the real crossing street and stops at its
  line while the tram has GO.
- Interlaced track in Letenská (under the building near Malostranské náměstí): both directions share ~65 m
  of track. Signals at both ends grant the section to one direction at a time, return to STOP behind the
  entering tram, and hold the other side until the section is clear and a few seconds more. Oncoming trams
  obey it.

### Heating

Heating follows the DPP T3SUCS manual: saloon seat heaters 0/1/2 (H: three seats each side / all seats),
cab heater (kalorifer) 0–3 (K: off / unheated air / half / full) and the flap that lets the accelerator resistors'
waste heat into the saloon (F). The info panel shows the outside, saloon and cab temperatures. Outside
temperature: Prague now or a fixed winter / autumn / summer day (menu). Cold passengers (< 12 °C) and heat
you caused cost points; open doors let the heat out; in summer passengers open the windows.

### The driver's panel

The panel is car 6921's: its controls in their order, with its plates (translated in English). Grey paint is the
tram, dark glass is the game.

- **Instruments:** the speedometer 0–80 km/h with the odometer, the ammeter 0–600 A (drive and brake alike), the
  battery voltmeter 0–40 V and the glow lamp NAPĚTÍ V TROLEJI (line voltage: a T3 has no line voltmeter). With the
  assist option the red mark shows the current speed limit. A yellow mark shows a lower limit ahead.
  It fades in from 150 m and reaches full brightness at 60 m. The yellow arc to the needle shows how much to slow down.
- **Lamps** as on the car: the indicators (green), V (EXIT, green: a passenger pressed the stop request to get off
  at the next request stop; lit until the doors open), DOORS (green when **all are closed**), BRAKES I, BRAKES II and
  TRAIN (red while the shoe brakes are on, TRAIN the second car's), ACCELERATOR (orange while its resistors are in),
  MIRROR HEATING.
- **Controls** can be pressed with the mouse or a finger and send the game's key (with the assist option the key is
  written on them). Those the game doesn't simulate yet (the washing plant, wipers, interior lighting, emergency drive and
  others) are drawn and do nothing. Hovering the mouse over a control says what it does.
- **The game's aids** in the glass on the right: the pedal column with the accelerator; with the assist option the
  helper lamps (overspeed, doors open, current through the contact, ready to depart, wheel slip, track brake, sand,
  dead-man); while looking out of a window, the speed. The info screen is on the left, where 6921 has its onboard
  computer.
- The panel grows with the browser's window. In a line game **Tab** folds it into a narrow strip and back.

### Looking around

- You sit where the T3 has the driver's seat: 0.32 m left of the car's centre line, 1.2 m behind its front. So the
  windscreen's left post stands in the view ahead.
- Hold Q / E (or ← / →) to look out of the left window to the cab's rear wall, which crosses it, or right through
  the front door. The cab's frame (the posts with the windows' rounded corners, the rear wall, the door) and the
  panel turn with the head: on the left the side wall with the reverser, the cab heater, the heating, the heating
  cut-out and the sanding lever; on the right the panel's wing with the lighting and the run's timetable.
- The right rear-view mirror (Z toggles) shows the side of the set and the doors, and nothing but the menus covers
  it. It grows with the window and keeps its field of view.
- **Outside view** (V): the camera orbits the tram. Drag to turn and tilt it; the wheel or two fingers
  zoom; a double click brings it back behind the tram. The leaves between the camera and the tram
  are left out, so you see it in an avenue too.

### Traffic

- The other trams are the day's timetable: each drives its own run, from the depot in the morning back to it,
  stops at its stops and at red signals, and falls behind when it is held up. Keep your distance from the one
  ahead.
- From the first Sunday of Advent to 6 January a few of the city's timetable trams wear strings of lights,
  like the real Christmas trams; the runs the operator published for the day decide which, otherwise the day
  does (the same for every player). Unless you pick a run of a particular day they go by today's date, so in
  December an ordinary free ride has them too, though the timetable shipped with the game is October's.
- In the same weeks the lit greasing car 5572 goes round the city in the afternoon and evening, on its real route
  and by the operator's run sheet (not on 24 and 31 December); it passes the stops without stopping.
  Its day is taken as the Christmas trams' is. F8 says where it is.
- Cars drive in the lanes beside the tracks, following the real road geometry and one-way streets, and on
  the surrounding road network, continuing across junctions. They give way at junctions, keep their
  distance, queue behind trams on shared track and stop for walkers; trams stop behind cars on their track.
- Pedestrians walk footways and sidewalks and keep off the tracks. Everything fades in and out.
- Traffic (Gameplay in the menu): automatic, low, medium or high (experimental); how many cars and walkers are round the tram, by
  the lane length and footway length within 420 m: low 2 cars a lane-km (at most 30) and 4 walkers a km of footway (at
  most 90), as in the line game, medium 5 (100) and 20 (500), high 10 (200) and 30 (800). High is experimental: it
  shows how the traffic behaves in a busy city, jams still being worked on included. Automatic means medium; when
  the computer cannot keep up with it on a city ride (under 30 frames a second with the simulation taking over a
  quarter of the time), the game goes on at low after 20 seconds, says so, and starts at low on this device from
  then on. The menu shows what automatic means now; your own choice always holds. Reset all settings (Data) or a
  performance test the computer passes brings medium back.
- Obstacles: parked cars fouling the track (ring the bell) and pedestrians crossing.

### The city

- Terrain: the ground follows the city's survey and the lidar; the retaining walls of the survey and of the
  city's data are part of it (Chotkova, the embankment under Letná), Most Legií on a deck with piers.
- Signs: classic red Prague stop signs; the speed signs of the D 1/2 rules (a restriction in black on yellow,
  a Rychlostník in white on black, the warning triangle, the "r" of a small-radius curve, the dangerous climb
  and descent), twice their real size so they can be read on a screen. Contact
  signs. Zebra crossings are painted where they are mapped (not across the tracks). Signals and signs
  stand off the road: on catenary poles, hung from span wires beside the contact wire, or at the kerb — not
  on platforms.
- Overhead line: span wires anchored on poles at the kerb (between carriageway and sidewalk), on wall
  rosettes where a building stands close, or a bracket arm where one side has no room; closer spacing on
  curves. Street trees are kept (pruned) clear of all tracks.
- Buildings are textured by type (old tenement, panel block, church, industrial hall, glass office). Real
  3D bridges set the deck height and the clearance under structures (station canopies included).

### Menu options

The menu opens on **Drive** (a run of the timetable, the free ride and the line games); Start and Help stay at its foot
and the language at its top whatever the tab. Coming back to the game (the page loaded again, its tab opened again)
opens the menu over the place you left, and **Continue** at its top begins the last ride again where it was: a run with
its clock, points and stops, a free ride with its end stop; paused until you go on. The game keeps it on this device as
the tram leaves each stop, every 10 s of driving and as the page is left. Start over a kept run with points asks
first; First drive and Take a ride leave it kept and ask nothing. **Drive a run of the timetable** lists every tram trip of the day
(today where a timetable covers it) with its run, by time (the default), by line and run or by stop (every line
through it), irregular ones too (short turns, pull-outs, pull-ins). In the menu over the city the trip leaving next by
your device's clock is picked until you pick another, or the free ride; **Start stop** under the list begins it at a
later stop of its trip (the first by default), and Start (or Enter or a double click in the list) begins it there
20 s before it leaves, the doors open and the boarding done, scored from then on; beside the button it says what
starts. At each trip's last stop a card shows its points and stops (and the run's points so far), gone as the tram
moves off. The run's end, leaving its route and a derailment show the results: Ride on free (after a derailment Back
on the rails: the derailment's points stay and the run goes on), Drive again or Back to menu. A switch thrown against
the run's route is said; thrown back before the tram gets there, nothing happens. Passed, it is **off the route** (−150),
and the card offers the ways back: to the next stop, the shortest way on (the stops left out count as missed), back to
the stop served before the switch, the run again, or its end; the way picked shows on the top bar, the minimap and the
switch chips, and where the tram gets onto the route the run goes on.
At a terminus you can choose another available arrival or departure platform. Stop and open the doors there
to reduce the deduction from 150 to **30 points**. Detours over 10 km appear after the shorter options. If
there is no forward route you can back clear of the switch. On a triangle drive the whole tram beyond the
switch, follow the prompts to back into the other stub, then drive out. Stop before changing direction
(Page Down for reverse, Page Up for forward).

On a run the doors open while moving (100),
rolling against the selected direction (30), wheel flats from locked wheels (40) and the dead-man pedal, where the menu turns it on (50), cost
points too. Where the run's tram stands before a departure from a terminus (or another stop) more than a minute
and a half off, a button under the top bar and the **T** key offer to skip the wait: time runs 20× faster, the autopilot
drives (it pulls up as the trams ahead leave and stands at the stop with the doors open), and a minute before the
departure the tram is the driver's again. Any control brings time back to ×1 sooner. Where another tram waits in front of you at a terminus, the top bar with the
driving hints names its line and run and when it leaves. Where it is known which track of the loop belongs to which line, your tram
stands on its own line's track, even when it waits there behind another tram of the same line; where the line's
overflow track is known too (the 18 at Vozovna Pankrác), it takes that one when its own is full. In a line game a trip of this line sets the stop
and the trip and one the network covers opens the city's page; one of another built line opens its world, the rest say
their route is not built yet. The other tabs hold the settings, kept on this device:

- **Gameplay:** driving hints, autopilot, the dead-man pedal, automatic switches, the end of GO on the call signal,
  obstacles, the weather, what is on the rail, the light and the outdoor temperature. **Weather** is what you see;
  **On the rail** is what you drive on: by the weather (the default), or dry, wet, wet with leaves, snow and ice in any
  weather. The rail and each change of it are in the run's record, so Continue and a repeated run have the same one. **Light** goes by the game's clock and
  today's date, or the day you picked a run for (the default): in December dusk falls around four, and at about a
  quarter to five the street lamps, the windows and the Christmas lights come on; your headlights light the road
  and the rails too, the high beams (`Shift+L`) farther. To drive in daylight always, or always at night, pick day
  or night.
- **Graphics:** render resolution, antialiasing, experimental drawing, the performance overlay, the Performance
  test (a run of line 17 from Palackého náměstí; in a line game that line's) and, during a ride, a report of how it runs.
- **Audio:** the volume and mute (also `M`), the stop announcements.
- **Vehicles and add-ons** includes the tram model, fleet number, livery, sounds, set and packages.
  **TR 37 wiring in neutral** applies to your whole set. With the default T3SU / SUCS wiring the
  accelerator holds its position. With early T3 wiring it runs down and the tram can brake sharply
  when you reselect a direction while moving. Choose the wiring independently of the model and fleet number.
- **Controls:** Simple or Advanced, every key, the gamepad drawn with what each button does, the touch buttons.
- **Data:** keep the settings on this device; the performance summary after a shift (ask, always or never);
  reset everything to the defaults (the language and the line stay); the timetable for the run cards: PID's zip
  (data.pid.cz/PID_GTFS.zip as you download it, or an older one), kept in the browser; a day is read from the
  newest that covers it, else from the game's own. The game's site also keeps PID's timetable each night in an
  archive (the last month's days with their changes, and the days ahead): a day from an older timetable is marked
  *(archive)* in the list and takes its run order from a timetable released on the same kind of day (PID orders the
  trips by run only for the day type it released the timetable on). The game lays each timetable's trip routes onto
  the city's tracks itself, those the game's own timetable lacks too (diversions, new lines); a trip whose route does
  not run on the city's tracks says why in the list.
- **About:** version, credits and licences, what's new, the source code.

During a shift, **Settings** on the pause panel (P) opens the same tabs: the graphics, sound and data apply at once,
the shift's own choices (line, tram, weather…) are greyed until the next shift, and Back (or Esc) returns to it.

In detail:

- Automatic switches, on by default (the onboard computer sets every switch by radio instead of the overhead
  contacts; in the city those of a run's route and of the way to the end stop);
  performance overlay (FPS, frame time, draw calls, triangles, JS heap); Performance test (a minute
  of the autopilot on a fixed stretch, [Testing](#testing)). With medium or high traffic, the test replays the
  first 15 seconds of driving with low traffic. Resolution and antialiasing stay the same.
- Resolution stays at 100% by default. You can select 75%, 50% or automatic scaling when frames are slow.
  You can turn off antialiasing (the page reloads). The browser remembers both settings.
- The drivers' signs in the city have their fixings and come in more kinds: section insulators, receivers of the radio
  signal and signs added from photographs. The Graphics tab can turn them off; the game then shows the earlier boards.
- The game needs a browser with WebGL 2; where there is none, the loading screen says what to try. When the browser
  takes the graphics card away during a ride (on a phone mostly for want of memory), the ride stops and a card offers
  Reload: in the city Continue then goes on with the ride, and a line game's menu is set to the same trip from the next
  stop. Where the city's ride could not be saved (the browser's storage is full, say), the card tells you from what time
  you will go on, or that the ride ends with the reload. After a wrong turn you go on from before it, and the card
  says so.
- **Experimental** (the menu's Graphics tab): unfinished drawing you can turn on: stop furniture, overhead line
  supports, low-floor trams and street lamps by day. The
  lamps stand all over the city by their types, after dark without the choice too; from the first Sunday of
  Advent to 6 January Christmas lights hang on some of their masts, by day and after dark. A line game has the
  stops and the supports only. A change reloads the page, and Continue brings back a ride under way. The
  browser remembers them. An address with `gfx=` applies instead of them (`?gfx=stops,supports`; an empty `?gfx=` turns
  on none), and a performance report says what was drawn with.
- Tram model: detailed and animated (a hybrid of "Tatra T3" by SimonStrikesBack, CC BY 4.0, and "Tatra T3"
  by Jakub Vaja (conflig), CC BY-NC 4.0, both on Sketchfab; CC BY-NC 4.0): its doors, collector, brake lamps
  and track-brake shoes follow the game, the second car of a set hangs on the coupling; detailed classic
  (conflig's model alone, CC BY-NC 4.0, downloaded when picked); or the built-in simple one, with the
  dimensions and livery of the T3's general-arrangement drawing, no saloon and no moving parts, the lightest
  to draw. With it the other trams run as T3 (a silver bumper with red stripes), T3SUCS and T3M sets (the T3M
  with the resistors' box on its roof and its green route display), each type as often as its range of fleet
  numbers is long.
- Fleet number: the set you drive, such as the historic 6892 + 6921, 7269 + 7290 or 8080 + 8074, or one number
  (the second car gets a number of the same type); the game remembers it for each model. "Any" deals yours
  like the others'. No number runs twice on the street, and no other set is dealt yours.
- Livery: only for a model with liveries besides its own (none yet): its own, one of them, or "Any", dealt like the
  others'; the game remembers it for each model. Some of the other sets wear the liveries too.
- All three T3 models default to **T2R 6004 · Saloon 1.4** under **Sounds**. Jan Tichavský recorded the doors
  and contactors in car 6004 and the bell in car 6003. The drive sound is based on measurements in car 7290.
  Choose **Built-in** for synthesis throughout. The game remembers the choice for each model and applies it
  on the next ride. It uses the built-in sounds if the pack fails to load. A ride's start waits for the recordings for
  8 seconds at most: for what has not arrived by then the built-in sound plays, the game says so once, and the
  recording takes over when it arrives.
  Installing one sound pack for the selected model selects it for the next ride.
- Stop announcements: choose Aoede, Algieba, Sulafat or an available browser Czech voice and set its volume.
  Announcements play when the shift starts and then 100 m or 50 m before the stop sign, or on arrival.
  The game downloads the selected recorded voice as one file and prepares the upcoming clips locally. The driver
  can hear the announcements in the cab. If a recording has not arrived 3 seconds after it was due, or does not load,
  the browser's Czech voice says the announcement where the device has one. Without one, the game waits for the
  recording. Depending on the platform they also give the transfer to the metro or a train
  while it runs, and "Výstup do vozovky" where passengers step off onto the roadway, except at the first stop. [Make a stop announcement voice pack](docs/announcement-packs.md).
- Packages (Vehicles and add-ons): made by others (a tram, a livery, sounds or a fleet), installed from a .zip, a folder or an
  address, a complete set in one archive too. The game checks each before it offers it (its files, its licence,
  the model's size and how heavy it is to draw) and shows a refused one with its reasons. Installed packages stay
  in this browser only and can be switched off or removed; a new tram appears in the Tram model menu. Below them
  are the list of submitted packages and a form where an author sends their package (a .zip or its address) to the
  project for review; the game checks it first and sends only one that passes. The form starts with how to begin:
  links to the contributor guide, the rules for contributors and AI agents (AGENTS.md) and the package rules.

### On a phone or tablet

Touch controls start on by default on a touch screen. The 🎮 button in the menu remembers your choice
on this device. When the controls are off, the button is also available during a shift.

- Brake on the left (B1–B5), drive on the right (J1–J5). Press a step directly or slide along the pedal.
  Step 1 is at the bottom. Lift to release. Braking cancels drive. Press the right pedal again to accelerate.
  Hold STOP for emergency braking. In advanced controls, release the parking brake first.
- The panel has doors, bell, indicators (left and right halves of the switch) and sand (hold).
  Tap the step readout for neutral. Near a contact, hold Switch to draw current or, when the heating
  draws current, hold Heat cut to disconnect it. In free ride, tap Route to choose the direction.
- Drag on the windscreen to look sideways, up or down. Spread two fingers to zoom in.
  Lift to face forward again. Tap the mirror to enlarge it or return it to its original size.
- **Panel → Game** has the outside view, map, mirror, autopilot, sound, feedback and panel layout.
  The centre of the real panel appears where it fits. The low panel leaves more room for the view.
  The other tabs give access to the rest of the cab controls.

**Which button is which** is on the picture of the controls: tap **?** under the pause button in a ride's first 15 seconds, or
**Controls** on the pause panel at any time.

**Full screen** works in either orientation. The game asks once in the menu. Use ⛶ there or on the
pause panel (two vertical bars at the top left). In Safari on an iPhone, use Share → Add to Home Screen
and start the game from that icon.

**The screen stays on during a ride**, also while the autopilot drives and nobody touches it. In the menu, on a pause
and after the ride's end the device's own setting applies again. Chrome and Edge from version 84, Safari from 16.4 (from
the icon on an iPhone's home screen since iOS 18.4) and Firefox from 126 can do this. In another browser, or where the
device refuses to save its battery, the screen goes off as usual: set a longer screen timeout on the device.

### With a gamepad

An Xbox or PlayStation pad in Chrome, Edge or Firefox; the browser shows it to the game after its first button. The pad sends
the keyboard's keys, so the keys work beside it. While a pad is connected, the dead-man pedal counts as held.
In advanced controls a trigger puts the pedal straight on its step: how fast you go from one step to another is up to
your finger. The tram starts with the parking brake on: Y releases it before the drive trigger moves the pedal.

| pad | does |
|---|---|
| right trigger | drive step 1–5, by how far it is pressed |
| left trigger | brake step 1–5, by how far it is pressed (over the right one); both released: both pedals free |
| D-pad ↑ / ↓ | towards drive / brake, held (as `W` / `S`) |
| D-pad ← / → | indicators left / right |
| A / ✕ | doors |
| B / ○ | bell |
| X / □ | sand (held) |
| Y / △ | parking brake on and off (advanced controls) |
| LB / L1 | emergency and track brakes (held) |
| RB / R1 | look closer (held) |
| right stick ← / → | turns the head left / right as far as the stick goes, at its end out of the side window |
| Back / Share | cab or outside view |
| Start / Options | pause |
| L3 | mirror |

### With physical pedals

Select **Advanced** controls and drive manually. Connect the G29 over USB, press a wheel button and let both
pedals rest before driving. The supported layout was measured in Firefox on Windows 11.

For a different set or G29 layout, select the device in **Controls → Physical pedals**. Record the released
position, full accelerator, full brake, both pedals together, and the return to rest. The browser must expose
two separate axes on one device. The game uses that device for pedals after calibration. Use `R` to release the
T3's parking ratchet before moving and to engage it again when parked.

Each pedal's full input range maps to the T3's 40° HG 14 stroke. Near the end of the brake stroke, the rear bogie's
track brakes apply at 92.5% and both bogies' at 98.75%. Release both pedals after pausing or reconnecting.

## Autopilot

Tick "Autopilot — just watch the ride" in the menu, or press **O** on a run of the timetable (it does not drive the
free ride yet). It plans speed from
limits, stops, signals, obstacles and the tram ahead, picks the force needed on the gradient and lets the
equipment work the pedals as a careful driver (the advanced model: pulls away on steps 1–3 on the level, brakes
step by step, into a stop on one curve and without going back to the drive pedal unless a tram stands ahead,
parks while standing, steps 1–4 only within 2.5 s of driving), works the doors, departs on time, rings the bell, sands on
slippery rail, and under contacts draws current for a turn (the switch button when slow enough, otherwise a short pulse of
the drive pedal) or coasts (straight), and indicates before a turn at a junction and at stops where passengers cross a car
lane. Press **V** for
the outside view. Any controller or door key (W/S/Space/N/D/R, 0–5) takes over, in the controls chosen in the
menu; O hands back to the autopilot.

## Language

The interface and this help are in Czech or English (Language at the top of the menu; remembered in the
browser).

## Your own street model

Drawing a lamp, a signal or a mast for the game? Look at it yourself in the asset viewer at
[sim.8b.cz/viewer](https://sim.8b.cz/viewer/). The menu links to it too, on Vehicles and add-ons under Submit a package to
the project (on your own computer `http://localhost:8742/asset-viewer.html`). The city is not loaded for it.

- **The file:** drop a `.glb` on the page, or a `.gltf` together with its files, or choose it from the disk. It stays in
  your browser, nothing is sent.
- **Side by side:** the model stands on a street beside one of ours that you choose from the list (lamps, signals, the
  overhead line's supports), at one scale, with a 1.8 m staff and, if you like, a T3. The slider changes the time of day
  in the game's own light; after dusk the street lamps burn. A signal stands there as the game draws it, simpler and
  mostly larger; under **Size** you can switch it to the real size.
- **To check:** the page says what is wrong with the model: its origin off the foot, lying on its side, units other than
  metres, a compression the game does not read. Beside that it shows triangles, draw calls, materials, textures and size.
- **Several models in one file:** the page lists them with their sizes and triangles. Pick one from the list, or click on
  it in the picture, to see it alone with its own numbers. The page's address then names it, so you can send a link to
  it; everyone opens the file for it themselves, it is sent nowhere. **Open the game's street furniture** shows the bins,
  the cycle stand, the bollard and the railings that the game stands in the streets.
- **Parts:** every node and material can be hidden or left to shine in its own colour, so you see whether the lens and
  the bulb are parts of their own. **Save picture** keeps the view, to go with the model.
- **Summary to hand on:** the findings and the numbers stand under the table once more as plain text. **Copy the
  summary** puts it on the clipboard, for instance for the AI assistant you make the model with.
- **A whole folder:** before you send your models, check the folder in one go. It holds the models, a file `LICENSE.txt` that
  names the licence (CC BY 4.0, for example), `CREDITS.txt` with a line "Author: Your Name", and notes if you like. The page
  says what to fix and what is worth a look, in the same words as for one model, and **Save the report** keeps it in Czech
  and English. Nothing in the folder is run.

## Testing

The game is in alpha: it can be driven end to end, but the world and the driving are still being built. What
helps most is how driving and the traffic feel to you.

- **What we ask:** how the controller, pulling away, coasting and braking feel; stops and the timetable;
  signals, switches and the rules; which terms don't sound like tram drivers'; what breaks the spell.
- **How to write:** ✉ Feedback (**F9**, on a phone in Panel, the Game tab) pauses the game and opens a note. It adds the place
  where you are, the tram's state, the game's version and, if you like, a screenshot, so it's enough to write what
  you see and how it should be. When the game doesn't start or the graphics stop, the "Send the error to the
  authors" button sends what happened.
- **Smoothness:** the Performance test in the menu lets the autopilot drive for a minute and shows how the game
  keeps up; you can send the result. Please run it at least once: it is always the same run of line 17 through the
  centre with the detailed model, so machines compare (in a line game it measures that line). After a shift the game asks whether to send
  its performance summary. When the game stutters or freezes during a ride, pause it (`Esc`) and press Performance
  report (or in the menu, Graphics): you see what goes and can add where and while doing what it happened; nothing
  goes without your Send. Record 30 s, in the same places, takes you back to the ride and records every frame for
  30 s, then shows the same report with the recording.
- **Leave for now:** the ground and kerbs, buildings and street furniture (they come with the next layers of the
  world), the simplified cars and pedestrians, the synthesised sound, and power in steps instead of current through
  the accelerator.
- **What is sent:** only what you send: the note and with it the place, the game's settings and version, the
  browser, graphics card, screen size and errors. No name, account or address.

## Licences

The game runs at [sim.8b.cz](https://sim.8b.cz/); its source code is on [GitHub](https://github.com/jnd-cz/prague-transport-sim).

Code and the project's own models (the built-in tram, the pedestrians): GNU AGPL v3 ([LICENSE](https://github.com/jnd-cz/prague-transport-sim/blob/main/LICENSE)). Whoever changes the game and offers it to people over a network must offer them its source code too. Other models and textures: [ASSETS.md](https://github.com/jnd-cz/prague-transport-sim/blob/main/ASSETS.md) (the detailed T3 models are CC BY-NC 4.0). Data sources and attribution: [NOTICE.md](https://github.com/jnd-cz/prague-transport-sim/blob/main/NOTICE.md).

Data © OpenStreetMap contributors (ODbL); timetable PID GTFS, data.pid.cz (CC BY 4.0);
terrain ČÚZK DMR 5G (CC BY 4.0); 3D buildings, retaining walls and trees: data base © IPR Praha (CC BY 4.0).

For the planned models of Prague's stop shelters, benches and litter bins, the design credit is
**studio Olgoj Chorchoj, spolupráce Aleš Boem** and the data credit is **Datový podklad © IPR Praha**.

<!-- /help -->
