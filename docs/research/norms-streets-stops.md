# The Czech norms for city streets and for stops, read for the simulator

Three standards, read in full on 2026-12-24 (#1531): **ČSN 73 6110**, design of local roads (January 2006, 128 pages),
its amendment **Z1** (February 2010, 24 pages) and **ČSN 73 6425-1**, bus, trolleybus and tram stops, part 1 (May 2007,
52 pages). They are paid standards published for free reading; the files are private in the store
(`raw/reference/norms/`), and this is a paraphrase with single values, not a copy.

**How to read it.** Short names: *6110*, *Z1*, *6425*. A printed page is the PDF's page in all three. The text was read
from the files' own text layer; the tables and drawings that carry a tram number were looked at as pictures (6110
pp. 24, 30, 33, 34, 42, 53, 71, 74; Z1 pp. 5, 14; 6425 pp. 34–51). Whether a newer edition exists was not checked.

**How far to trust it.** Everything here is *national*, a rule for new design, with softer values for rebuilds in tight
places. Prague's streets are mostly older. No clause is Prague's own. Prague's rule is IPR's
[tram track standard](ipr-katalog/tram-track-standards.md), and it wins for a street built today; both are weaker than
the survey for a street that stands. What the code does with each size is in
[standards-vs-ours.md](ipr-katalog/standards-vs-ours.md).

**Street groups** (6110 p. 20). A: fast roads, 80 km/h. B: collectors, 50. C: service streets, 30 to 50. D1: shared and
pedestrian zones. Below, "tight" is the norm's lower value for rebuilds or cramped places.

## The tram belt

- **Track spacing: 3.00 m at least** on straight track and curves over 500 m radius. It is drawn in figures 2, 3 and 4
  (6110 pp. 33–34) and in the crossing of figure 44 (p. 71). It grows to **3.50 m where buses share the belt**
  (6110 7.3.4, p. 26) and to **4.00 m with a pole between the tracks** (p. 34).
  - 6425 says 3.45 m plus the curve's widening for a belt shared with buses (7.3.9, p. 28). The two norms differ by 5 cm.
  - IPR's 3.50 m everywhere is therefore the norm's bus case, not its base value. IPR's islands all serve buses too.
  - *Measured on our graph* (`data/city.graph.json`, straight stretches every 20 m, 13,172 places, 2026-12-24): half lie
    3.18 m apart or less, one in twenty 3.00 m or less, only 0.2 % under 2.95 m. So 3.00 m is Prague's real minimum too.
- **Clearance edge: 1.75 m from the track's axis**, straight track (figures 2 to 4, pp. 33–34). The number comes from
  ČSN 28 0318, which we do not hold.
- **A two-track belt** is 7.00 m: 0.25 + 1.75 + 3.00 + 1.75 + 0.25 (figures 2 and 3, p. 33).
  - Unraised: 6.00 m in rebuilds, 5.70 m in the tightest (6110 pp. 21, 33).
  - Raised: 8.00 m with a centre pole, 7.50 m with buses (p. 34).
- **Raised or not:** a belt up to 7 cm over the road still counts as unraised (p. 33).
- **The separating kerb** (*tvarovka*) stands at most 9 cm over the road. Its inner edge is 1.50 m from the axis, 1.30 m
  in rebuilds. The car lane between it and the sidewalk's kerb is 3.50 m, 3.00 m at least (6110 3.1.18, p. 13).
- **Kinds of street** (11.2.4, p. 92): new track goes on a raised belt or its own body. A rebuild separates the trams as
  well as it can, by separating kerbs, marking or stop capes. Only on lightly used collectors may the rails lie level
  with the traffic.
- **In curves under 500 m radius** an unraised belt's edge is marked by a separating kerb or a solid line, moved out by the
  profile's widening, and the car lane beside it keeps its width (11.2.8, p. 93).
- **The narrowest tram street drawn** is 7.50 m between kerbs with the cars on the rails; the raised kerb is then 1.75 m
  from the axis (figure 13, p. 42). With a lane each side the same figure runs from 13.0 to 25.5 m between kerbs.

### What may stand how near

Distances from the track's axis on a straight (6110 table 4, p. 24, unless named):

| thing | distance |
|---|---|
| edge of a platform, island or stop cape | 1.30 m (also drawn in 6425 figure G.3, p. 49) |
| any other raised kerb; the clearance edge; a railing | 1.75 m |
| fixed obstacle (post, pole, tree) | 2.25 m |
| car lane's edge | 0.25 m outside the clearance edge, so 2.00 m |
| a walking strip, or the sidewalk's side as a whole | 0.50 m from the belt |

- Z1 moves a railing at a crossing out by 0.25 m, so to 2.00 m (Z1 p. 14, on figure 44).
- A centre pole at 4.00 m spacing stands 2.00 m from both axes, nearer than the 2.25 m of the table. The norm does not
  explain it.
- **Prague's platform edge is 1.35 m** (IPR pp. 154, 208, and the thesis behind `platform-edge-offset`), 5 cm further
  than this norm draws.
- For cars: 0.50 m from a lane's guide strip to a fixed obstacle, 0.25 m to a railing or where the limit is 30 km/h or
  less. A lamp post always counts as a fixed obstacle (6110 p. 24).
- A tree's trunk stands at least 1.20 m behind the kerb's face, 0.50 m on service streets with a reason (15.10.2,
  p. 117). Kiosks and the like stand 1.50 m from the road and 20 m from a junction (15.9.2, p. 116).

## Kinds of tram stop

6425 7.1 (pp. 25–26), in the norm's order of preference:

1. **A platform of its own** wherever the belt is raised or separated.
2. **An island** beside an unraised belt.
3. **A cape** (*mys*): the sidewalk comes out to the rails, the cars are led onto the track, in a lane at least 3.50 m
   wide.
4. **A raised roadway** (*pojížděný mys*, our `vienna`): only where neither an island nor a cape fits. The norm advises
   against it with low-floor trams.
5. **Boarding from the road's own level**: only in rebuilds or tight places, on C and D1 streets with one lane beside
   the track. It is guarded by access for residents only, by a time island, or by humps before the stop (7.1.2, p. 26).

**The raised roadway in detail** (7.1.1, p. 25; example drawings G.3 and G.4, p. 49):

- The road rises to the sidewalk less 2 cm. Its edge at the track is 1.30 m from the axis and 20 cm over the rails.
- From that edge there is a 0.50 m safety strip with a line, then the lane at the width it has outside the stop.
  So the sidewalk's kerb stands at least 1.30 + 0.50 + the lane from the axis: 4.55 m with a 2.75 m lane.
- A ramp of 3.0 m at each end. Before the first ramp the lane runs straight for 10.0 m or more beside a separating kerb,
  so that no car gets onto the rails.
- On the sidewalk a 0.40 m warning strip, with bollards 1.10 m high; 4.0 m apart in the drawing, never under 1.50 m.
- For **more than one train** the stop needs a signal that keeps cars out until the trams have left.

**The time island** (*časový ostrůvek*, 6425 3.20, p. 7): a light signal before the stop stops the cars while people
board. The tram asks for it by a radio beacon, GPS, an induction loop or a contact on the wire. This is the only place
where the three norms name how a tram makes a request.

## Where a stop stands

- 300 to 700 m from the next, at most 500 m to walk (5.4.2, p. 8).
- After the junction by preference. Between two junctions the two directions face each other (7.2.3, p. 27).
- Track grade at the stop at most 50 ‰ (7.2.2, p. 26). Where trams lay over, at most 2.5 ‰ (7.3.4, p. 28).
- Not on the outer side of a curve, unless the driver sees every door (7.2.4, p. 27).
- Beyond a crest or a blind curve it is further than the stopping sight distance (7.2.2, p. 26).
- A stop before a junction should not share its place with the queue at the signal (7.2.5, p. 27).
- Over 40 trams an hour one way with many people changing, two or more parallel tracks with platforms may be built
  (7.2.6, p. 27).
- On streets with co-ordinated signals the tram's passage goes first, before cars (7.2.5, p. 27).

## The platform

- **Boarding edge:** the two longest trains and 1 m more, at most 67 m. One train's length does where one line stops,
  the place is tight, or 12 trams an hour or fewer come at the peak (7.3.3, p. 27).
- **It begins at the stop's post.** The platform runs about 0.50 m on past the edge at each end. The far end is marked
  by a board, a beacon or an end-of-stop sign (7.3.1–7.3.2, p. 27).
- **Width.** The two norms differ:
  - 6425 7.3.5 (p. 28) asks for *free* width: 2.20 m, better 2.50 m; tight 1.70 m, better 2.00 m.
  - 6110 (pp. 34 and 93) asks for *built* width: 2.50 m, better 3.00 m. It is made of 0.50 m safety on both sides and
    1.50 m to walk.
  - The post, the end board and a shelter's roof may stand in the free width. A shelter's side wall may take 0.50 m of
    it only in tight old streets, and only where 2.20 m is free at that place.
- **Height:** to suit the trams in use. The step between the edge and a *low floor* is at most 16 cm (7.3.6, p. 28).
  It is not a height over the rail. With a floor 35 cm over the rail, the edge is at least 19 cm. The drawings show
  0.20 m (6110 p. 34; 6425 p. 49), and the notes on the drawings for the blind 0.20 to 0.24 m (6425 pp. 38–42).
- **Slopes:** across 0.5 to 2 % (6.2.2.3, p. 24); grade and crossfall together at most 5 % (7.3.4, p. 28).
- **Widening the belt for a platform** goes at 1 in 10 or gentler (7.3.8, p. 28). An island's corners towards the road
  are rounded to 0.50 m or more (7.3.9, p. 28).
- **Between two islands** there is 5.60 m from edge to edge, 6.10 m with buses, 6.60 m with a centre pole. Over the
  islands' outer kerbs it is 10.60 m (6110 figure 4, p. 34).
- **Safety strip** along the edge 0.50 m, painted or paved in one contrasting colour, not tactile (6425 pp. 37, 44).
- **The post** stands 0.60 to 2.00 m behind the edge at every stop (5.6.1.8, p. 10). Its boards hang 2.20 m up or more,
  or stick out no more than 0.20 m (5.6.1.4, p. 10). The tactile signal strip lies 0.80 ± 0.20 m before the post and
  leads to the first door.
- **Shelter:** 2.20 m clear inside. A roof under 3.00 m over the rails stays 0.60 m behind the edge; a higher one may
  reach the clearance profile (5.6.2.2, p. 10). Fixed things stand 1.70 m or more behind the edge (6.2.2.8, p. 24).
- **Railing** 1.10 m high on the back of a platform with a car lane behind it, wherever the width allows (5.6.2.5,
  p. 11); the informative annex D says always (p. 41). Nothing stands at it but the shelter.
- **The rear end of an island** carries a striped board (Z 4), with a keep-right sign or a beacon if wanted, 0.50 m
  from the end and 0.60 m from the outer edge (7.4.1, p. 29).
- **Getting there:** no crossing over the tracks inside the platform. An island has a marked crossing at one end at
  least. The kerb there is 2 cm high at most, the ramp 1 in 8 at most (7.3.10, p. 28).
- **On the road before a stop at the road's level** the marking is a yellow zigzag with "TRAM" at both ends, from 5 m
  before the edge to 5 m past it (figure F.3, p. 46).

## Crossings

- **Width** 4.00 m, 3.00 m at least (Z1 10.1.3.3.4, p. 9). Z1 replaced the whole of 6110's crossing clauses
  (10.1.3.1 to 10.1.3.21), so cite Z1.
- **Length without signals** 6.50 m, 7.00 m with buses or in rebuilds (Z1 10.1.3.3.2, p. 9).
- **Length with signals** 10.00 m, in rebuilds 12.50 m. In a rebuilt street with four lanes and a tram belt 17.00 m
  between kerbs, 18.50 m with a reason, 22.00 m where tracks branch (Z1 10.1.3.4.3–4, p. 10). So one undivided crossing
  may run over the belt, at a signalled junction.
- **Over a raised belt with refuges** (figure 44, 6110 p. 71): the walk is shifted between the two halves by railings,
  the part over the tracks has its own signal, asked for by a button, and is not painted.
- **If the way to an island has signals with sound, so has the way over the tracks** (6425 7.2.7, p. 27).
- **At a stop** the way over the tracks is marked by edge lines and the words "POZOR TRAM", not by a zebra (6425
  pp. 38–40).
- **Frogs and points** should not lie in a crossing. Where tracks branch they may, a frog rather than blades
  (Z1 10.1.3.3.10, p. 10).
- **Signal posts** at a crossing stand 0.90 to 1.25 m from the road's edge and 0.90 m or more apart (the same clause).
- **Kerb** 2 cm over the road, ramps of 12.5 % at most (Z1 p. 14; 6110 10.1.2.12, p. 58).
- **Sight:** at 50 km/h the driver sees the crossing from 100 m and the people waiting from 50 m; at 30 km/h from 50 m
  and 30 m (6110 table 17, p. 77).
- **Walking speed** on a signalled crossing 4.5 km/h, 1.25 m/s (6110 10.1.5.2.5, p. 80); free walking 4.8 km/h (p. 79).
  TP 81's green times use 5 km/h ([signal-design-tp81.md](signal-design-tp81.md)).
- **A pedestrian zone:** the belt's edge has a tactile warning strip unless it is 8 cm or more high (6110 pp. 82, 92).

## Lanes, parking, cycling

- **Lane widths** (6110 table 3, p. 21): A 3.50 m; B 3.25 or 3.00 m; C 3.00 or 2.75 m, down to 2.25 m in tight streets.
  Only A streets and industrial zones have 3.50 m. Z1 keeps 3.00 m on C streets with buses (p. 4).
- **Bus lane** 3.50 m on A, 3.50 or 3.25 m on B, 3.25 or 3.00 m on C (p. 22). It is worth having from 15 buses an hour
  one way and 20,000 cars a day (7.3.4, p. 26).
- **Guide strip** beside the kerb 0.50 or 0.25 m; it may be left out in tight B and C streets (pp. 22–23).
- **In curves** each 3.25 to 3.50 m lane grows by 0.30 m at 50 m radius and 0.55 m at 30 m (table 5, p. 25).
- **Turning lanes** at a junction may go down to 2.25 m (6.2, p. 23).
- **Parking** along the kerb 2.00 to 2.25 m, 1.80 m where tight; across it 4.50 to 5.00 m (p. 21).
- **Cycle lane** 1.00 m plus its offsets, which are 0.75 m beside parked cars, 0.50 m where tight (pp. 22, 24). A cycle
  path crosses tram rails at nearly a right angle (10.4.5.4, p. 88). Nothing is said of a cycle lane running beside the
  belt.
- **Medians and refuges:** 2.50 m where a crossing goes over, 1.50 m at least (7.5.3, p. 27).

## Junctions and sight

- **Corner kerbs** at a right angle: 6.0 m radius on collectors, 4.0 m on service streets, 10.0 m where long vehicles
  turn. Sharper corners get more, open ones less, and always as small as will do (table 35, p. 113).
- **Junctions apart:** 150 m on collectors, 70 m at worst; 50 m on service streets (p. 20).
- **Stopping sight on the level:** 35 m at 50 km/h, 25 m at 40, 20 m at 30 (Z1 table 7, p. 5). This is for cars, with
  1.0 s to react. A tram's braking distance is far longer and is not in these norms.
- **At an exit** the driver's eye is 2.50 m from the lane's edge, 2.00 m at private exits. Nothing over 0.75 m stands in
  the sight triangle but single posts to 0.15 m thick, over 10 m apart (Z1 pp. 18–19).
- The sight triangle of a junction proper is in ČSN 73 6102, not held.

## Grades, curves, kerbs

- **Streets with a tram** take their grades from ČSN 73 6405, not from this norm (9.6.3, p. 53).
- **Other streets:** A 5 %, B 6 %, C 9 %, D1 5 % as a rule; with a reason 7, 8, 12 and 8.33 %; at worst B 9 % over 150 m,
  C 15 % over 50 m, D1 12.5 % over 100 m (6110 p. 53; the 100 m is Z1's, p. 5).
- **Least radius** of a street's curve at 2.5 % crossfall: 100 m at 50 km/h, 27 m at 30 km/h (table 10, p. 51).
- **Crossfall** 2.5 %, 2.0 % in rebuilds (9.5.1, p. 52). Its change lifts the edge by 1.2 % at most up to 50 km/h
  (9.8.3, p. 55).
- **Kerbs:** 10 to 20 cm, 8 cm in rebuilds (10.1.2.12, p. 58); 20 cm usual round medians and refuges (15.2.4.1.1,
  p. 109); 2 to 5 cm at driveways, 7 cm with a reason (Z1 p. 5).

## Corrections to what we had

- `docs/knowledge.md`, "Street design": "a raised kerb stands 1.75 m from the axis" is the clearance edge. A platform's
  or a cape's kerb stands at 1.30 m (6110 p. 24).
- The same section: the base track spacing is only drawn, true, and it reads **3.00 m** (p. 33).
- `docs/knowledge.md`, "Tram stops": the shelter's side wall may take 0.50 m only under the conditions above.
- `ipr-katalog/tram-track-standards.md` line 198: "a low-floor edge at most 160 mm over the rail top" is wrong. The
  160 mm is the step from the edge up to the floor. IPR's 24 cm edge does not contradict the norm.
- `profily-ulic/README.md` line 86: 3.5 m lanes "by ČSN 73 6110" on the main network hold for group A only. Its own
  `rules.md` puts those streets in group B: 3.25 or 3.00 m.
- `data/truth.json` `raised-belt` cites clause 7.3; table 3 belongs to clause 6.1 (p. 23). `kerbFacts.crossing` cites
  10.1.3.10, replaced by Z1 10.1.3.3.4 (p. 9). Both values stay.

## What it does not say

- The clearance profile itself, its widening in curves, and the platform edge's distance in curves: ČSN 28 0318.
- Tram curve radii, cant, grades and vertical curves: ČSN 73 6405 and 73 6412.
- Poles and wires: only where a centre pole widens the belt. No spacing, height or kind of support.
- The driver's signs, points, their heating or their control; nothing on contacts but the one line at the time island.
- How long a time island's signal lasts, how early the tram asks, or what aspects it shows.
- Anything about Prague: which stops have a time island, which standard an old platform was built to.
- How wide a clearance line, a tram-belt line or a zebra's bars are: that is TP 133 and ČSN 01 8020.
