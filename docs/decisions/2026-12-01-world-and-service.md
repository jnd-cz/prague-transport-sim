# The world and the service: physical things keyed by place, the timetable bound to them (#715)

Status: **accepted** (the maintainer, #715, 2026-12-01: the seven decisions below, each answered). It amends
[the city data model](2026-11-29-city-data-model.md) §1 (a platform's identity) and §4 (facts by place) and builds on
its §2 (any line of a timetable) and "The timetable's state at the game's time".

## Why

Measured on main `c750bfe`, 2026-12-01. The city's world is built once (#715 step 4), and parts of it still read the
pinned timetable, so a stop renamed or moved in a later feed would change the world or drop a fact:

| what | keyed by |
|---|---|
| the maintainer's track style marks (`trackStyles`, 12) | the asking line on all; stop names (`from`, `to`, `via`) on 6; two points on 8 |
| the grassed-track list (`grassTrack`, 30 stretches) | stop names, as its source publishes them |
| the maintainer's stop signs (`stopSigns`, 64) | a point, found through the stop's name and the next or previous stop of a line |
| stop types (`stops`, 26) | a stop's name and a direction by a neighbouring stop |
| a stop's point (where the front stops) | the feed's stop position, replaced where a sign is found near it |
| a platform's name, code, lines and `unused` | the service date |
| a platform's side of the track and its front end | a route's direction of travel (in `tools/city_platforms.py` too, #958) |

## Decided

**Two layers.** The **world** is what stands: tracks, platforms, sign poles, shelters, track styles, heights. It is
built without reading a timetable and keyed by place (the city data model §1). The **service** is a timetable: stops
with their names, codes and lines, routes, trips. It is bound to the world by position, by the build for the pinned
feed and by the page for any other, with no build step between a new feed and a drive.

**Where this leads** (the maintainer, 2026-12-01): the page loads the current timetable, offers its lines assembled
on the fly and cached for the day; the player picks a line, then one of its route variants, then a trip by its time.
The world stays as built, and a timetable can be played as long as its lines fit the built network.

1. **A track style is a mark between two points on the track**, in the city frame, with points between them where
   the way along the graph is not the only one. The stretch is the track between them.
   - Today a mark covers a long stretch and rules change the style inside it (at junctions, crossings, platforms).
     The list is to become fine: one mark, one style, its ends the style's real borders, so that nothing is guessed,
     down to the short ballast pieces between grass and paving that the lidar cannot mark. The maintainer refines it
     over time.
   - So a mark says which it is: a stretch the rules still cut (`extent` as now: what the six converted marks are),
     or an exact piece laid as marked. The rules stay for track no exact mark covers.
   - There will be many exact pieces in the city, so marking one must be quick: a start pin, an end pin and a style,
     in place on the map. The first division is the rules' own (a marked stretch cut at junctions, pedestrian crossings
     and road crossings), offered as pieces to confirm or move; a first pass over the orthophoto can propose the
     styles (the maintainer, 2026-12-01). How the pieces are marked is its own piece of work, after the conversion.
2. **A mark holds on both tracks** of a double track unless it names one: each track within reach of its points
   (to be measured on the present marks; about 8 m). The few exceptions are marked per track, by a point on that
   track and its direction of travel, not by a line's `ours` and `back`.
3. **The grassed-track list is converted to points** the same way; each stretch keeps its source's stop names and
   year beside them (a fact over a source records what the source said, DATA.md).
4. **A stop's point is the sign's, a fact of the world,** for every platform of the city: the maintainer's placed
   sign, else the survey's sign point, else a rule at the platform's front end. The feed's stop position only chooses
   the platform a stop binds to; "the feed's point plus a fixed distance" goes. A stop point that moves when a source
   is refreshed is flagged.
   - A platform served in both directions has a stop point for each, the other direction's at the platform's far end
     by default. Which platforms they are is a fact by place (`data/truth.json` `platformsBothWays`), not read from the
     track: now the two at the end of the stub track south of Hlavní nádraží's regular stops, in a timetable only
     during a diversion. Pankrác and Libuš, first named with them, have a platform for each direction (at Pankrác the
     single track to turn on lies behind the platforms; at Libuš a platform on either side of the track), and the three
     stops of the closed track round Libeňský most (Maniny, Libeňský most, Palmovka's west leg) are one direction's
     each, though their track has no one way tagged (the maintainer, #965, 2026-12-01, on the pictures of the places).
5. **A platform is keyed by its place,** with its sources' identifiers beside it (OSM's way, the survey's area);
   the feed's stop ID is the service's key, bound to the platform. (The city data model §1 had "stop, platform:
   GTFS stop ID".)
6. **The world keeps OSM's name of a platform as a label** for tools and review; a sign's plate shows the service's
   name and lines at the game's time, and stays blank where no service stops (today's `unused`). Where OSM's name
   and the feed's differ, the place is flagged, by kind (the maintainer, 2026-12-01):
   - in spelling or capitals only (Okroulická / Okrouhlická, U kříže / U Kříže): the same name, a good match, listed
     and not asked;
   - by a suffix (Palackého náměstí (nábřeží)): the longer name labels the shelter, the stop sign shows the basic one;
   - otherwise: asked, one of the two is out of date or wrong.
7. **A platform's side and front end come from the way trams run on its track** (OSM's, in `data/city.speeds.json`),
   not from a route. On track run both ways the stop points decide (4).

Also: **a stop of the feed with no platform in OSM is flagged for review,** not silently given a point of its own.
The 16 of the pinned feed are of several kinds (the maintainer, 2026-12-01): the feed's stop in the wrong place
(Hercovka), a stop new or missing in OSM (Lihovar), and a street-level stop with no platform, its sign on the
sidewalk. The nearest OSM platform is often the other direction's or another stop's, so it is no hint. A card asks
for the stop's type and for the platform: its two ends as pins on the map, or a default length for one to four T3
cars.

**A platform may hold more than one stop** (the maintainer, #962, 2026-12-01), so a stop left over by "one stop
a platform" takes the platform of its own track that it stands along:
- a terminus's arrival and departure stops stand along one platform (Královka H and G on the inner loop track; line
  23's build had paired H with OSM's platform between the other two tracks, 11.5 m from its track);
- a loop's final platform is common to both its tracks, and the farther track lets its passengers off onto the
  track's surface beside it (Olšanské hřbitovy D): that stop stands across its track from the platform.
The other direction's platform is never taken so: its track is not the stop's.

Terminus loop tracks (`loopTracks`: which line rests where) are operation and stay with the service.

## What is flagged, and how many now

| flag | now (the pinned feed, `tools/city_platforms.py`) |
|---|---|
| a tram stop of the feed with no OSM platform | 14 (16 beside the routes, #958): Hercovka B; Hládkov C; Lazarská C, D; Lihovar C, D; Líbeznická A, B; Náměstí Bratří Synků D; Orionka A; Pražské Jezulátko A; Staroměstská G, H; Vysočanská A. Nádraží Braník D has its platform by its own track; Ústřední dílny DP G shares B's |
| OSM's platform name is not the feed's | 11 platforms of 7 names: Ke stírce / Ke Stírce, Okroulická / Okrouhlická, U kříže / U Kříže, Vitězné náměstí / Vítězné náměstí, Divadlo Pod Palmovkou / Divadlo pod Palmovkou, Museum / Muzeum, Palackého náměstí (nábřeží) / Palackého náměstí; 390 OSM platforms with a stop carry no name |
| a stop point moved by a source refresh | counted from the first city-wide build of the signs |

The stop signs of the whole city will bring review cards as the five lines' did (#258: 64 placed); they are asked
by rule and sample (#729), not one card a sign. Most places should have the survey's sign; the count that matters is
how many signs lie over 2 m from OSM's stop position or the feed's point (the five lines' rule,
`tools/stop_signs_review.py`; the maintainer, 2026-12-01), measured when the city's signs are fetched.
Measured 2026-12-01 (`tools/city_signs.py`, #962): 573 of the feed's 633 tram stops have the survey's sign; it lies
a median 1.2 m along the track from OSM's position, over 2 m at 199 stops and over 5 m at 66. The survey's sign is
taken without asking up to 5 m from its reference; the 66 beyond and the 60 stops without a sign are asked (the
maintainer, 2026-12-01: accept within 5 m; a place that looks off is reported and fixed then).

## Files

- `data/city.platforms.json` holds what stands: outline, width, shelter, OSM's name and way, the track edge and side
  it lies beside, its stop points by direction with each one's source.
- A binding of the pinned feed's stops to the platforms (stop ID, name, code, lines, the platform's place), written
  by the build and made by the page for another feed with the same module.
- `data/truth.json`: `trackStyles` and `grassTrack` by points; `stopSigns` and `stops` (the stop types) by the
  platform's place, each keeping the words it was given in.

## Order

1. The platforms as the world's (7, 5, 6), the feed's stops bound in a step of their own, and the two flags' review
   sets. `tools/city_platforms.py` and its `--check` against the five lines.
2. The stop signs city-wide (4): the survey's sign points for every track (a new fetch into a snapshot, as
   `tools/dtm_points.py` fetches a line's; the maintainer, 2026-12-01: yes), the stop points per platform and
   direction, their review by rule.
   The review sets of 1 and 2 (#967, `tools/city_stops_review.py`): the stops with no platform (14 cards) and the stop
   points (the 20 far a card each, the 34 with OSM's stop position by a sample of 10), keyed by the stop's ID; the
   answers go to `stopSigns` by place, a platform OSM lacks to `cityPlatforms` (a platform of the world beside OSM's)
   and a stop whose timetable point is wrong to `stopPlaces` (the service's, by the stop's ID: Hercovka B now). The
   maintainer's earlier answers (#965) are on the cards or settle them. The stop points answered 2026-12-01: 30
   signs placed or confirmed, each its stop's point; the own marks at the ten sampled stops lie 0.4-3.8 m along the
   track from OSM's stop position, within the 5 m the rule allows; the other 24 are asked too (the maintainer, 2026-12-01).
3. `trackStyles` and `grassTrack` converted to points (1-3), proven by the five lines' styles staying as they are.
   Done 2026-12-02: a mark is the way between its two points over the graph (`tools/track_marks.py`), and a line takes
   the part its route shares. The six marks by stops and the list's 27 live stretches have their points; six
   stretches name a stop the timetable no longer has, and the maintainer placed that end (`placed`: a stop's present
   name, a junction, another stop's place). The asking lines' sections are the same. By the style at every metre
   (`tools/bench/styles_facts.py`; #966's first count summed overlapping sections and gave line 23 545 m of new grass
   that an answered review had laid already): line 9 changes over 339 m (its return pass past Bertramka embedded, 217 m;
   55 m at Újezd and 67 m at Slánská to unmarked track), line 22 over 570 m (417 m of the list's grass between Dubečská
   and Průběžná and at Koh-i-noor; 127 m of the lidar's ballast there left as unmarked track), line 23 over 4 m. The lines are
   rebuilt with the batch of the track facts on every edge (the maintainer, #966, 2026-12-02: a detail, folded with
   the later steps).
4. The track styles and the other track facts on every edge (#715 step 4, stage B), read from the marks by place.
   Done 2026-12-01 (the tools and their numbers against the five lines: DEVELOPING.md, The track facts on every
   edge): styles, structures and cross level by the lines' rules, each edge read as a line of its own. Two of them
   are fields of the graph, not each edge's own reading, because a place is reached by several routes and each gave
   its own answer: the rails' lift over the bed (it stepped at 46 passes between edges) and the cross level (at 214).
   A line with no route of its own beside it had no cross level on double track (line 9 on 15.6 km); an edge reads
   every track.
5. Marking exact pieces quickly (1): the rules' division offered as pieces, the orthophoto's first pass.
