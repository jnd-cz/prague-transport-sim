# One clock for the shared city (#37, #38)

Experimental entry point. The normal city and line games keep their controls and simulation.
A host owns one `CityWorld`. Whether a browser Worker or Node calls it, the input is the same
timetable, graph, seed and ordered commands. A camera never creates, steps or removes a controller.

## Try it

Use the repository's built city data and the pinned PID feed (see [DATA.md](../../DATA.md)).
These commands use Node 24 and Python with the project's packages. The packer prints the two file names.
Use the printed timetable path if the suffix changes. Leave the network beside it.

```powershell
python -P -E tools/timetable_pack.py pack raw/PID_GTFS.zip --out reports/service --first 2026-10-21 --days 2
node server/city.mjs reports/service/timetable-20261021-2-91caa928.ttp reports/city-state 8743
```

Open [the shared map](http://127.0.0.1:8743/) in two windows. The server binds to loopback.
Each connection is a separate player. Use a fresh state directory for a different pack.
Only one process should use a state directory. Keep it outside served files.

- **Watch** by panning and zooming. Pick a service from the map or the list. Zoom in for the
  nearby signal aspects. On a mapped tram, open 3D and switch between the chase and driver views.
  The existing 3D page's Three.js modules come from its CDN.
- **Drive** by claiming a tram. Control passes at a stop. Wait for boarding, close and depart,
  then move the lever to the right. Use coast and brake on approach. The host enforces movement
  limits and stops. A second player sees the claim. Hand back to AI at any time.
- **Ride** by choosing departure and destination platforms from the suggestions. Find a journey,
  start at the departure platform, select the stopped service, choose a later call and board.
  The host alights you there. Walk to a connecting platform and board the next leg yourself.
  Replan if the service changes. The planner searches four rides and departures up to four hours ahead.
- **Single player** opens [the Worker](http://127.0.0.1:8743/authority.html?local).
  Pause, run at up to 4× and save or restore on the same origin. IndexedDB holds one checkpoint per
  pack and city version. If storage is unavailable the save lasts for this tab.
  A static server can also serve `authority.html?local` and the built data. Choose the two .ttp files
  together under *Open a timetable* if it has no `service/timetable.ttp`.

## Where state lives

| Owner | Work and boundary |
|---|---|
| `src/cityService.js` | Read the [paired packs](2026-12-10-timetable-pack.md), check section checksums and network identity, bind covered tram shapes in stop order and build dated duties. Use the existing tram runs. Other modes chain a block only when every pair joins at the same stop without overlap. |
| `src/cityWorld.js` | One integer tick at 60 Hz. Apply commands by actor then sequence, wake scheduled events, decide limits from committed positions, advance movement. Each duty retains its identity through role and tier changes. |
| `src/cityRail.js`, `src/cityRoad.js` | Keep all junctions alive. Step the shared phases, detectors, track occupancy and locks at 10 Hz. Check the whole consist for shared sections. At 1 Hz, generate bounded lane queues and discharge them on green. A shared-track queue can ask the same controller for its car phase. Pedestrian buttons use each controller's seeded stream. |
| `src/cityPassengers.js` | Aggregate arrivals by stop, route and next call. Keep counts by destination call aboard. Enforce pickup, drop-off and capacity for players. Use recorded arrivals for timed transfers, bounded by the feed's waiting limit. A missing platform link within a station defaults to 120 seconds. |
| `src/cityHost.js` | Assign each connection its identity, validate commands, acknowledge the applied tick. Send a full local view on subscription, then changed fields and removals. A skipped send invalidates that peer's baseline. |
| `src/authority.js`, `src/authorityView.js` | Interpolate replicated positions, draw the local map or stream the existing city tiles. No gameplay decisions depend on a loaded tile or the frame rate. |

The default start is 07:00 on the first service day. Service-day origins are twelve elapsed hours
before local noon in Prague. Yesterday's trips can run after midnight. Tomorrow is loaded four hours
ahead. The service-day date and first trip identify a duty. Its active trip and call index identify
a visit, including return visits to a platform. At a cold start, a consist that would intersect
one already placed waits off scene until its track is free.

A driven tram runs the T3 traction model. Nearby AI trams use the same 60 Hz clock for movement
inside 800 m of any driver and leave that tier beyond 900 m. The remaining graph trams move at
10 Hz and obey the same signals. Overlapping driver areas share the same vehicles. Spectators
and passengers change only their subscriptions. Other modes and trips without a usable rail path
wake at stops, carry delay and loads, and interpolate on the packed shape or between stops.
This keeps every mapped tram in the junction simulation even when nobody watches.

## Persistence and capacity

A driver or passenger lease expires after ten simulated seconds without input. A driver loses control
to AI in place. The server checkpoints once a simulated minute, writes a tick marker each second and
logs accepted commands before execution. Recovery loads the matching checkpoint and replays the
complete journal lines after it. Use the same code, Node version and input files. This is a local
restart mechanism. It offers no guarantee of zero lost ticks after power failure or of bitwise
replay between JS engines.

One city has one simulation writer. The admission limits are 128 peers and 32 driver claims.
The target at real time is 16.67 ms per tick, including publication. Drivers receive up to 20
updates/s and others 10, staggered across ticks. The default subscription is 1.1 km, capped at
2.5 km, with a 650 m signal window and the selected tram's upcoming heads. Zoom and player count
affect output cost. Keep room for checkpoint writes, map loads, route searches and garbage collection.
Treat the caps as test scenarios until measured on the intended host.

```powershell
$tt = 'reports/service/timetable-20261021-2-91caa928.ttp'
node server/checks.mjs $tt
python -P -E server/test_city.py $tt
python -I tools/heavy.py --expect 5m "shared city 32 drivers 96 observers" -- node server/checks.mjs $tt --bench 120 128
python -I tools/heavy.py --expect 5m "morning peak" -- node server/checks.mjs $tt --bench 3600 1 --detail
```

The benchmark includes command application, subscriptions and JSON state encoding. It excludes
socket I/O, initial metadata, persistence and client rendering. Use 1, 32 or 128 peers and
`--cluster` for nearby drivers. For a service-only run use 0 peers. Report simulated seconds per
wall second, p95/p99 and worst tick, CPU seconds per simulated second, sampled peak RSS and KiB/s per peer.

On the development PC, the 120 simulated seconds from 07:00 with 32 drivers and 96 observers
ran at 2.62× real time. Of 7,200 ticks, 18 exceeded 16.67 ms. The p95, p99 and worst were
9.18, 11.04 and 35.86 ms. Peak sampled RSS was 830 MiB. CPU time was 0.43 core-seconds per
simulated second and state traffic averaged 10.29 KiB/s per client (1.29 MiB/s combined).
Start testing with a dedicated core for the writer, a second for I/O and other work, and
2 GiB for the server process. Measure again with real sockets and a longer pack before deployment.

The 21 October fixture has 51,710 trips across seven modes. All 7,286 tram trips bind to the graph.
The 07:00 startup has 1,289 controllers and 2,385 signalled lane queues. Before admission checks, bodies
overlapped on 30 edges. Queuing 32 starts left zero overlapping edges on the same snapshot.
The headless check also covers the two clock changes, midnight, competing claims, capacity limits,
shared aspects, a held section, a timed connection, a moving tram restored from a checkpoint and
journal recovery. The browser check uses a free port, two real clients and a Worker.

### Keeping a morning peak moving

From 07:00 to 08:00, one scripted driver and the other duties on AI, seed 37. The first run
found 222 duties stationary for at least five minutes outside boarding. Tracing each wait back
to its leading vehicle showed that new synthetic cars could join ahead of a waiting tram.
Once a tram approaches a shared interval, the existing queue drains and further demand stays
outside the model behind it. Project the queue only within the surveyed shared interval, even
when the car stop line lies on the next road. The next run found 46 prolonged waits.

One trip could start just before a reserved switch, ahead of the reservation holder. The two
blocked each other and the following trams. Admission now checks the nearby locks. The cab also
steps its equipment while boarding and releases traction when the host holds it. The scripted
driver coasts to reset a tripped relay before reapplying power.

On the final run, 4,369 trips completed. None of the admitted trams met that five-minute
threshold. Sampling occupied edge intervals once a second found no overlaps over 1 cm.
Synthetic arrivals balanced against completed journeys, 95,442 aboard and 55,315 waiting.
It ran at 24.57× real time with 862 MiB sampled peak RSS and a p99 tick of 3.78 ms.
This check excludes off-scene admission waits and layovers. It cannot rule out conflicts
between samples or on other timetables.

## Still open

- The loopback server has no accounts, durable player identity or remote deployment. Reconnecting
  creates a new actor. The pack has a finite end. Refresh and migration to a new archive need an
  explicit day boundary and compatible IDs.
- The experiment has an assisted lever and automatic stopping. The full cab, penalties, weather,
  depot and turnback movements remain in the existing game. A duty can reposition at a trip boundary.
  Only mapped trams are drivable and drawn in 3D. Buses and other modes run at timetable detail.
- Queue and pedestrian demand are synthetic. Individual road vehicles and pedestrians, walking from
  arbitrary street addresses and full GTFS routing rules remain open. The planner uses observed
  delay and can miss future holds. Synthetic passenger demand starts when the world starts.
- The acceptance checks cover one morning peak. Multi-day memory use,
  poor networks, feed rollover and driving parity need separate evidence before
  switching the normal game's entry point.
