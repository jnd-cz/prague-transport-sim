# Vehicles: adding your own, changing one

**English** · [Česky](vehicles.cs.md)

For contributors and modders who want to bring a tram model into the game or change one that is there.
The game is plain ES modules and Three.js with no build step ([DEVELOPING.md](../DEVELOPING.md)); a vehicle
is a model file or code that draws one, and the code that hands it to the game. Changes come as a pull
request ([AGENTS.md](../AGENTS.md): an issue first, the checks below in the PR).

## The models today

The menu's *Tram model* picks one of three, listed in `assets/vehicles.json` with a manifest each (below);
a model that does not load falls back to the first loaded one in that list.

| model | where | made of | licence | moves |
|---|---|---|---|---|
| detailed, animated (the default) | `assets/t3h/`, the rigged loader `src/rigged.js` | a glTF (`.glb`) and `rig.json` naming its moving parts | CC BY-NC 4.0 | doors, collector, bogies, wheels, couplers, track-brake shoes, brake lamps, indicators, high beams; a lighter level for AI trams far away |
| detailed, classic | `src/models.js` (`loadDetailedT3`), `assets/t3/` | a glTF, one texture; loaded when picked | CC BY-NC 4.0 | headlights, indicators, position, tail, stop and reversing lamps |
| simple (built in) | `src/t3simple.js` | code: shapes measured on the T3's drawings and the maintainer's photos, the livery painted on a canvas | AGPL-3.0 | bogies, wheels, couplers, collector; the lamps by state (brake lamps, indicators, high beams) |

`makeT3({ line, cars, vehicle, dest, run, variant })` in `src/models.js` builds a set as the vehicle with that id. Our tram is made in `src/main.js`, AI trams in `src/traffic.js`.

## The manifest

Every model is a folder `assets/<id>/` with a `vehicle.json`, listed in `assets/vehicles.json`. The index's order
is the menu's (the first is the default) and the fallback's: a vehicle that does not load gives way to the first
loaded one in that order, and the built-in car always loads. The game builds its menu, its loading screen and its
credits from the manifests (`src/vehicles.js`, `src/main.js`); `tools/test_vehicles.py` checks them, and
`tools/test_vehicles_game.py` loads each one in the game, with a sample added as a folder alone.

| field | what |
|---|---|
| `schema` | 1 |
| `id` | the folder's name |
| `names` | `cs` and `en`: the menu's text |
| `type` | the vehicle type whose dimensions it has (`VEHICLE_TYPES` in `src/tram.js`: today `T3`) |
| `loader` | `builtin` (drawn in code: `src/t3simple.js`), `gltf` (a still glTF, tier 1, no code), `gltf-classic` (conflig's model: its axes found from its wheels, `src/models.js`), `gltf-rigged` (a glTF with a rig file, no code: `src/rigged.js`, below) |
| `model`, `rig` | the glTF or GLB among its files; the rig file (`gltf-rigged`) |
| `forward` | `gltf` only: the axis the model faces, `+Z` (the game's) unless `+X`, `-X` or `-Z` |
| `files` | every file with its `path` in the folder and its size in `bytes` (the loading screen counts them) |
| `preload` | `true`: downloaded with the line; else when the player picks it |
| `licence` | `spdx` (a licence that allows redistribution), `commercial` (false for NC), `file` (its `LICENSE.txt`), `authors`, `sources` (URLs), `credit` (the line the game shows) |
| `tier` | its tier of movement (below), `moves` the parts it moves, `levels` its distance levels |
| `fleet` | the numbers its sets run as (#527): `types`, per type (e.g. `T3SUCS`) its `ranges` `[first, last]` with `except` (holes), or a `list`; `sets`, the pairs that run together and with no other car, though either car may run alone where a line runs single cars, its partner then free for another single car (a set not listed is two numbers of one type); `liveries`, number → livery id (#529). The run deals them (`src/vehicles.js` `FleetDealer`): a deck of every number shuffled by the run's seed, so each type comes up as often as it has numbers, none twice on the street, given back when a set leaves; our tram runs as the player's preferred set from the menu, else as a T3SUCS dealt the same way, and no AI tram is dealt its numbers. `tools/test_fleet.py` checks the dealing |
| `slots` | a glTF vehicle's livery slots (#529): a slot's name and the materials it paints, e.g. the hybrid's `body` (`Red_Hull`) and `band` (`Beige`, `Beige_wbackface`); the rigged loader keeps their parts apart (with their uv) so a livery can give them a texture or a colour |
| `colours` | a model painted by colour: the names of the colours a livery may replace (the built-in car's `body`, `band`, `roof`) |
| `passengers` | the model shows its passengers (*Passengers*, below): `saloon`, the id of its saloon `assets/passengers/<id>-saloon.json`, measured from this model; `accepted`, who accepted it, when and where |

A **tier-1 glTF** needs no code: a still model in metres, its origin on the rail plane midway between the bogie
pivots, +Y up, facing `forward`; its pivots are its type's. The menu offers it, it loads when picked and the
credits name it.

## Liveries

A livery (#529; the decision record `docs/decisions/2026-11-10-vehicle-packages.md`, section 3) is a folder
`assets/<id>/` with a `livery.json`, listed under `liveries` in `assets/vehicles.json`; its id is its author's name and
its own (`sample.t3h-blue`). The menu offers our tram the vehicle's own look, one of its liveries, or one dealt as an AI
tram's; AI trams are dealt one (`src/vehicles.js` `liveryOf`). `tools/test_vehicles.py` checks the manifests,
`tools/test_liveries.py` the looks and the dealing in the game.

| field | what |
|---|---|
| `schema`, `id`, `names`, `licence`, `files` | as a vehicle's |
| `kind` | `livery` |
| `requires` | `{ "<vehicle id>": ">=1" }`: the vehicle it paints |
| `textures` | slot → an image among its files: replaces the slot's materials' texture and colour; WebP, PNG or JPEG, power-of-two sides up to 4096 px and at most 4,194,304 pixels per map (for example 4096 × 1024) |
| `colours` | slot or painted colour → `#rrggbb`: replaces the slot's materials' colour, or the built-in car's colour |
| `numbers` | the fleet numbers' `font` (a CSS font family, Arial where it is missing) and `colour` |
| `types` | the fleet types it fits (default: all) |
| `share` | the part of AI sets of those types that wear it, 0 to 1 (default 0: only our tram's, or a number's in the fleet's `liveries`) |

Every slot it leaves out keeps the vehicle's own. A livery naming a slot or a type its vehicle lacks is left out with
the slot's name (`livery x left out: texture slot roof: t3h has no such slot`).
The built-in T3 1.1 adds two optional texture slots. `body` replaces its full painted atlas, including the alpha
cutouts at the wheels and under the ends. `lights` uses the same UVs for emission, with black where the body is
unlit. The top 80% of the image wraps from the middle of the door side towards the front, then around the far side
and rear. The optional painted colours `bumper` and `coupler` tint the metal fittings. Height there runs from 3.06 m at the top to 0.30 m at the bottom. The last 20% paints the roof.
Prague Advent supplies both maps. Fleet numbers, route plates and working signal lamps are drawn separately.

Local ZIP and folder imports also accept personal-use liveries with `licence.spdx` set to `LicenseRef-Private` and `commercial` set to false. Catalogue submissions and URL imports require a redistributable licence.

## Sound packs

For passenger announcements, see [Make a Czech stop announcement voice pack](announcement-packs.md).

The game's sounds are events and loops (#528; the decision record, section 5): the game raises an event (`bell`,
`door.close`, `points` as an axle passes a frog) and sets the parameters the loops follow; `src/audio.js` plays each
with a sound pack's recording where the pack has one, else with the built-in sound it synthesises (the sounds the game
had before the packs). A pack is a vehicle manifest's `sounds` (its files among the vehicle's) or a folder
`assets/<id>/` with a `sounds.json` (`kind` `sounds`, `requires` its vehicle, `names`, `licence`, `files`), listed under
`sounds` in `assets/vehicles.json`, or a package. The menu's *Sounds* (#636) offers the packs for the chosen vehicle,
shipped and installed, beside its own sounds (the built-in ones where it has none). The default is a shipped pack
listed under `defaultSounds` in `assets/vehicles.json` where the vehicle has one. The menu remembers the player's
choice per vehicle, including an explicit choice of built-in synthesis. It takes effect on the next ride.
Installing a ZIP with one compatible pack selects it for the current model.

**The format.** A pack is a folder: its manifest (`sounds.json` in the repository, `package.json` as a package), the
files it plays, their masters, and its notes. The manifest holds the fields every package has (*Packages*, below:
`schema`, `kind` `sounds`, `id`, `version`, `game`, `requires` its vehicle, `names`, `licence`, `files`) and these:

| field | what |
|---|---|
| `alsoFor` | Optional list of additional model IDs for a shipped pack. Any listed model or the model in `requires` can use it independently. Installed packages still target only the vehicle in `requires`. |
| `events` | event → a file, or a list of files (one picked at random each time); WAV, MP3, or Ogg Opus with an MP3 fallback (below) |
| `loops` | loop → `{ "file", "refSpeed" (m/s, motor and rolling) or "refRpm" (mg), "gain" }`: the recording plays pitched by its parameter over the reference, as loud as the built-in loop's share of its loudest, times `gain` (default 1) |
| `gain` | the pack's events' loudness (default 1); an event over a joint or a frog plays louder with speed |
| `lineContactorRelease` | optional `{ "minGain": 0.25, "maxGain": 1, "refCurrent": 480 }`; opening gain rises linearly from the minimum at 0 A to the maximum at the reference current, clamped there. Requires `0 < minGain <= maxGain <= 1`, `refCurrent > 0` A. Listening settings, not physical constants. |

A file's entry in `files`:

| key | what |
|---|---|
| `path` | the file's path in the folder. In a package: folders by `/`, each name of letters, digits, `.`, `_`, `-` and spaces, starting with a letter, a digit or `_` (`path` in `src/packageRules.json`) |
| `bytes`, `sha256` | its size and SHA-256, checked at an install (a package) and by `tools/test_vehicles.py` (a shipped pack) |
| `fallback` | an `.ogg`'s: its MP3, which a browser that cannot decode Opus plays instead |
| `master` | an encoded file's: the recording it was encoded from (`tools/sound_encode.py` reads it; the game does not) |
| `at` | a shipped pack's clip: the byte it begins at in its format's file (`packs`, *Shipping it*, below). Not in a package |

An author lists the masters by `path` and names them in `events` and `loops`; `tools/sound_encode.py` (below) writes
the rest, and `tools/pack_package.py` (*Packages*, below) every size and hash. The template's `package.json`
(`tools/templates/sounds/`), a pack for the hybrid with a bell, two takes of the line contactor closing and a motor loop:

```json
{
  "schema": 1,
  "kind": "sounds",
  "id": "author.t3-sounds",
  "version": "1.0.0",
  "game": ">=1.3 <2",
  "requires": {"t3h": ">=1"},
  "names": {"cs": "T3 – moje zvuky", "en": "T3, my sounds"},
  "description": {"cs": "Zvonek, stykač a motor. Šablona balíčku.", "en": "A bell, the line contactor and the motor. A package template."},
  "licence": {"spdx": "CC0-1.0", "authors": ["Author"], "sources": ["own work"], "credit": "T3, my sounds: Author (CC0)", "commercial": true},
  "events": {"bell": "bell.wav", "lineContactor.close": ["start-1.wav", "start-2.wav"]},
  "loops": {"motor": {"file": "motor-30kmh.wav", "refSpeed": 8.3}},
  "files": [
    {"path": "bell.wav"},
    {"path": "start-1.wav"},
    {"path": "start-2.wav"},
    {"path": "motor-30kmh.wav"},
    {"path": "README.txt"},
    {"path": "LICENSE.txt"}
  ]
}
```

After the encoder `events` names `bell.ogg`, and the bell has three entries: `bell.wav`, `bell.ogg` (with `fallback`
`bell.mp3` and `master` `bell.wav`) and `bell.mp3` (with `master` `bell.wav`).

`lineContactor.close` and `lineContactor.open` replace the generic `lineContactor` for their respective edge.
Each edge plays once: directional recording, else generic recording, else synthesis. Opening carries traction
current from immediately before the equipment opens (the maximum relay uses the current that tripped it),
captured at simulation-step resolution. The gain floor is below the pack and master gains; mute and pause still
silence it. Reapplying power before LS opens cancels the pending release without another start sound.

**The recordings** (the masters): WAV, mono or stereo, 16 or 24 bits, or 32-bit float as field recorders write
them, at 44.1 or 48 kHz. An event plays from the file's first sample at its recorded level, times the event's level
and the pack's `gain`: trim the silence before the sound, and keep the takes at their real loudness to each other (the
shipped pack's peaks: −1.9 dBFS the bell, −11.6 a start). A loop plays its whole file end to start, pitched by its
parameter over its reference: record it at its `refSpeed` or `refRpm` and cut it where its end joins its start.

**The playback files.** The game plays Ogg Opus (`.ogg`; Chromium, Firefox, Safari from 18.4); a browser that cannot
decode it plays the `.ogg`'s MP3 `fallback` instead (the decision record, section 5: "Ogg/Opus only with an MP3
fallback"), and `soundProblems` (`src/vehicles.js`) refuses an `.ogg` without one. Both decode to their master's
length to the sample, so an event starts on its first sample and a loop cut in its master loops the same: Opus's
pre-skip and end granule, and the MP3's LAME info frame (the encoder's delay and padding), trim what the encoders add.
`python -P -E tools/sound_encode.py <folder>` writes both from the masters the manifest names (in `events` and
`loops`, or as the `.ogg` files' `master` on a later run):
- Opus by Chromium's WebCodecs encoder (headless), at a variable bitrate of 64 kbit/s mono and 96 stereo (`--kbps`
  sets the mono one), 20 ms frames, complexity 10;
- MP3 by LAME 3.100 at -V2, its variable-bitrate setting for transparent quality through the `lameenc` module (`python -m pip install --user lameenc`). A
  master that is an MP3 is its `.ogg`'s fallback itself.

It decodes each file back in the browser and compares it with its master (the length, a shift over 1 ms, the loudness
envelope, the peak), writes nothing while one fails, then names the `.ogg` files in `events` and `loops` and refreshes
every file's size and hash; `--check` checks a folder without writing. Saloon 1.4 has 31 WAV masters (4.70 MB),
828 kB of Opus at `--kbps 128` and 502 kB of MP3.

**Shipping it.** In the repository: a folder `assets/<id>/` with `sounds.json`, listed under `sounds` in
`assets/vehicles.json`, its masters kept beside what it plays (the game does not fetch them), with a `README.txt`,
a `LICENSE.txt` and a `provenance.json` (where each recording came from, its hashes). What it plays is one file a format
(#1682): `python -I tools/sound_pack.py assets/<id>` puts the encoded clips one after another into `sounds.ogg.pack` and
`sounds.mp3.pack`, names both under `packs` in `sounds.json` (`path`, `bytes`, `sha256`), gives each clip its `at` and
deletes the clips' own files. A later `tools/sound_encode.py` writes into the packs, `--check` of either tool holds them,
and `--split DIR` gives the clips as files again. As a package: the same folder
with the manifest named `package.json`, in a .zip (*Packages*, below). A package installs every file it lists, so it
may leave its masters out (their entries too; the `master` keys may stay).

[T2R 6004 · Saloon 1.4](../assets/jnd.t2r6004/README.txt) is the default for all three T3 models
(maintainer, 2026-12-16). Its ID `jnd.t2r6004` carries over from the partial pack (#590, #636).
The pedals and turn indicators use the original synthesized clicks. The game fetches one file for all its clips, 828 kB of Opus, and the MP3 one (502 kB) only where
a clip does not decode. It starts the four loops only after all clips have decoded. If neither
encoding works for a clip, the ride keeps the built-in synthesis and the game says that sounds are missing.

A pack naming an event or a loop the game does not have, a file it does not list, or a loop without its reference is
left out with the name (`sound pack x left out: event gong: the game raises no such event`). The frogs: a facing
switch's `frog` m past its fork, a trailing switch's before it (11.5 m where the build found none, `src/speedRules.js`
`FROG`), a diamond crossing's two rails 0.72 m either side of its place; each axle of the set sounds as it passes
(`src/audio.js` `axlesBehind`: the T3's pivots 6.4 m apart, a bogie's wheelbase 1.9 m).

<!-- sound-lists -->
(written by `tools/sound_lists.py` from `src/audio.js`)

| event | when |
|---|---|
| `door.open` | the doors start opening (their clip starts) |
| `door.close` | the doors start closing (their clip starts) |
| `door.buzzer` | the door alert before the doors close |
| `bell` | the main bell |
| `joint` | a bogie over a rail joint (every 18 m) |
| `points` | an axle over a switch's frog |
| `crossing` | an axle over a rail of a diamond crossing |
| `notch.up` | the controller moved to a higher command |
| `notch.down` | the controller moved to a lower command |
| `lineContactor` | the line contactor closes or opens |
| `lineContactor.close` | the line contactor closes; falls back to lineContactor |
| `lineContactor.open` | the line contactor opens; level follows interrupted traction current, falls back to lineContactor |
| `contactor` | a field-weakening stage of the accelerator |
| `trackBrake.on` | the track brakes' magnets drop |
| `trackBrake.off` | the track brakes' magnets lift |
| `indicator.tick` | the indicators' relay, lamps on |
| `indicator.tock` | the indicators' relay, lamps off |
| `switch.radio` | a switch set by the radio control (IRC) |
| `switch.contact` | a switch set by the overhead contact |
| `switch.iron` | a switch set by hand with the switch iron |
| `heating` | a heating switch |
| `warning` | the cab's warning beep |
| `crash` | a collision |

| loop | what |
|---|---|
| `motor` | traction motors and gears: pitched by speed, loud by the motor current |
| `rolling` | rolling noise: pitched and loud by speed |
| `flange` | flange squeal in curves under 20 m radius and on sliding wheels: not pitched |
| `mg` | the motor-generator and its fans: pitched by mgRpm |

| parameter | unit |
|---|---|
| `speed` | m/s |
| `motorCurrent` | A |
| `curveRadius` | m (the curve's speed limit standing in for it: under 20 m radius squeals) |
| `mgRpm` | rpm |
| `slide` | 0/1: wheels locked and sliding |
| `trackBrake` | 0/1: the track brakes on |
<!-- /sound-lists -->

## Packages

A player installs packages in the menu's *Vehicles…* (#530; the decision record
[2026-11-10-vehicle-packages.md](decisions/2026-11-10-vehicle-packages.md), sections 1, 6 and 7). A package is a
folder with `package.json` at its root, of one of four kinds: a `vehicle`, a `livery`, a `sounds` pack or a `fleet`.
The page installs from a .zip, a folder or an address (a `package.json`, whose files are fetched from beside it, or a
`.zip`). One archive may hold several packages, each in its own folder with its own `package.json` (a complete
vehicle pack: separate packages that can be bundled in one archive; maintainer, 2026-11-11). Each is
checked, installed, switched off and removed on its own.

`package.json` holds the fields every kind has, then its kind's own:

| field | what |
|---|---|
| `schema` | 1 |
| `kind` | `vehicle`, `livery`, `sounds` or `fleet` |
| `id` | `author.package` in lower case (`jnd.t3-dpp-1990s`), so two authors never collide; not one of the game's own ids |
| `version` | `major.minor.patch`; installing another version of an installed id replaces it, and the installed one stays if the new one is refused |
| `game` | the vehicle interface versions it fits, comparators separated by spaces (`">=1.0 <2"`), against `interface` in `src/packageRules.json` |
| `requires` | a livery, sound pack or fleet: `{ "<vehicle id>": ">=1.0" }`, the vehicle it is for and its versions (a vehicle without a `version` counts as 1.0.0); a vehicle requires nothing |
| `names`, `description` | `cs` and `en`; the description is optional (a warning without it) |
| `thumbnail` | optional: one of its images, shown in the list |
| `licence` | `spdx` (one of `licences` in `src/packageRules.json`, or `LicenseRef-Private` for a personal livery imported from disk), `authors`, `credit` (the line the game shows), `sources`, `commercial` (false: listed with a warning) |
| `files` | every file with its `path`, `bytes` and `sha256`; files in the archive not listed are not kept |

The kinds' own fields are those of the repository's manifests: a `vehicle` has `vehicle.json`'s (*The manifest*,
above; its `loader` `gltf` or `gltf-rigged`), a `livery` `livery.json`'s (*Liveries*), a `sounds` pack
`sounds.json`'s (*Sound packs*). A `fleet` has a vehicle's `fleet` fields (`operator`, `types`, `sets`,
`liveries`), and while it is switched on it replaces that vehicle's fleet in the dealing and the menu.

**Making one** (#726). Start from a template and replace its files with yours. The menu's *Vehicles and add-ons* page
links the four, under *Submit a package to the project*: a [vehicle](../assets/templates/vehicle.zip) (`assets/templates/vehicle.zip`), a
[livery](../assets/templates/livery.zip) (`assets/templates/livery.zip`), a [sound pack](../assets/templates/sounds.zip)
(`assets/templates/sounds.zip`) or a [fleet](../assets/templates/fleet.zip) (`assets/templates/fleet.zip`). Each installs
as it is, is CC0, and says in its `README.txt` what to change. Then pack the folder:

```sh
python -P -E tools/pack_package.py FOLDER                    # <id>-<version>.zip
python -P -E tools/pack_package.py FOLDER --with OTHER.zip   # for a vehicle that is a package itself
```

It writes each file's `bytes` and `sha256` into the archive's `package.json`; the folder stays as it is. Without a `files`
list every file of the folder goes in, with one those it lists. A folder with several packages makes one archive of them.
The archive is checked as the game checks it at an install, and what the game would refuse is not packed: the tool says
why. The templates are made by `tools/package_templates.py` from `tools/templates/`.

**The check** (the record's section 7), at install and at every start, from `src/packageRules.json`, which
`tools/test_vehicles.py` reads too:
- the manifest's fields above, `game` and `requires` met, the vehicle installed and switched on;
- every file listed: a type the game reads (`types`), present, of its `bytes` and `sha256`, within the caps (`caps`:
  the package, a model, an image, a sound);
- before a .zip is unpacked, by its directory: the archive's own size and what it unpacks to (`caps.archive`), the
  number of its files (`caps.entries`), each file's declared size against its type's cap; a file is then unpacked to
  its declared size and no further. A folder is held to the same before it is read, an address before more than the
  caps is fetched;
- at an install, what the files hold: image dimensions against the limits for their use (see Liveries), a
  sound's length (`sound.maxSeconds`), a sound pack's and its loops' `gain` (0 to `sound.maxGain`); an `id` is none of
  the store's own names (`reserved`);
- a vehicle's model, loaded by the game's own loader: its rig's names for the `moves` it claims
  (`src/rigged.js` `rigProblems`), and one car as the game draws it (`src/models.js` `vehicleFit`): at most `fit`'s
  `maxLength` (33 m) long, at most its type's width (`VEHICLE_TYPES` in `src/tram.js`) plus `widthOver` wide, its
  lowest point on the rail plane, within the budget (`budget`: 100,000 triangles and 100 draw calls a car at its full
  level, wide for now to see what authors bring: maintainer, 2026-11-13). A car longer than its type's length over the
  coupler faces is offered with a warning: it runs on its type's two pivots until it has a type of its own
  (articulated vehicles: #579). The model is measured at install; at a start the hashes stand for it;
- a model's links: every `uri` in a `.gltf` or `.glb` is data inside the file or one of the package's listed files
  beside or below the model (a `.bin`, a texture). A package is its listed files: a model names nothing elsewhere;
- a livery's slots, a sound pack's events and loops, a fleet's types: among those its vehicle and the game declare.

A package that fails is listed with its reasons and not offered; one with warnings is offered with them. The
repository's glTF vehicles measure within the rules (`tools/test_packages.py` prints them: the hybrid 43,612
triangles and 62 draw calls a car, the classic model 19,896 and 41).

**Where they live:** the browser's origin private file system (OPFS), `packages/<id>/` and `packages/index.json`
(switched on or off, where it came from, its model's measures). Nothing leaves the browser. At a start the switched-on
ones join the registry after the repository's (`src/packages.js` `loadInstalled`); their files answer at
`packages/<id>/<path>` through blob URLs (`src/localFiles.js`), so every loader reads them as it reads `assets/`. A
package installed from a `package.json` address offers *Update* when a newer version is there.

**The curated list** of what others submitted (maintainer, 2026-11-11):
`assets/catalogue.json`, shown under the installed ones with an *Install* button. An entry: `id`, `version`, `names`
(cs, en), `author`, `licence`, `url`, `home` (its page), `submission` and `pins`: each package in it (a bundle has
several) with the version and the sha256 of its `package.json` as the project's check saw them (#713). That file lists
every other file's sha256, so the files at the `url` install only as reviewed (`src/packages.js` `installCatalogued`):
another version or `package.json`, or a package the entry does not name, is refused. A package installed from the list
offers *Update* when the list names a newer version, never for one at the address not yet reviewed.
`tools/test_vehicles.py` checks the entries.

**Submitting a package** through the project's website, for the project to pick up and review (maintainer, #580):
the Vehicles… page's *Submit a package to the project* takes a .zip or its address
(an https `package.json` or `.zip` on the author's host, which must let the game's page fetch it: CORS), an optional
contact for the verdict (an email or a Discord name) and a note. A box says whether the project may host the files on
its server and offer them to everyone from the menu; unticked, they stay on the author's host and the list links
them (maintainer, 2026-11-15). The page checks the package as an install does, keeping nothing (`src/packages.js`
`dryCheck`), and sends only one that passes, with the check's report, to the host's `submit.php`
(`tools/submit.php`: 10 an hour from everyone together and 3 of them from one sender, whose address the host keeps an hour
only as a hash with its own salt, #713; 64 MB each, 2 GB kept until a pull; only the file types of
`src/packageRules.json`; no IP address stored). The review ([package submissions](deployment.md#package-submissions)) adds an accepted one to the list.
A GitHub issue with the same facts stays a way in.

`tools/test_packages.py` installs a sample bundle and broken packages in headless Chromium (docs at its top);
`tools/test_pack_package_game.py` installs the templates and what the tool packs;
`tools/test_submission_check.py` submits one, checks it, accepts it and installs it from the list.

## The rig

A vehicle that moves without code of its own (loader `gltf-rigged`, `src/rigged.js`) names its parts in a rig file
(`assets/t3h/rig.json` is the hybrid's), in the model's own frame (its `forward` axis, +Y up). The game drives them by
name; a part its manifest's `moves` claims and the model lacks makes the game refuse the vehicle, naming the part.

| moves | the rig names | the game does |
|---|---|---|
| `bogies` | `bogies`: each `name` (a node) and `pivot` | puts them at the type's pivots (`T3`: 3.2 m from the centre), turns each to the chord between its axles |
| `wheels` | `wheels`: each `name` (a node under its bogie) and `radius` | rolls them by the distance; half a bogie's wheelbase comes from where they stand |
| `couplers` | `couplers`: `front` and `rear`, the bar's meshes | turns each about the type's pin (6.25 m), its bar refitted from the pin to the coupling plane, along the link to the next car |
| `collector` | `pantograph`: `root`, `head`, `linkages`, `clip` (lowering it, 0 raised .. 1 down), `minContactHeight`, `maxContactHeight` | scrubs the clip to the wire's height, lowers it below its range |
| `lamps` | `signals`: `left`, `right` (glow nodes); `brakes`; `headlights` (a node at each headlight's centre, for the high beams' glow); `tailLamps` (the tail lamps' glow meshes, lit on every car) | lights them by state (`src/lamps.js`) |
| `doors` | `doors`: each `name`, `clip` (opening it) and `leaves` (`outer`, `inner` nodes) | scrubs the clips by the doors' openness |
| `trackBrakes` | `shoes`: a bogie's name and the shoes' meshes under it | hangs them at the type's gap over the rail (12 mm), drops them when the magnets are on |

Also by name: `root` (the car's node), `saloon` (the node the saloon's parts are under; left out far away), `numberPlates` (drawn with the fleet number, its digits `fleetDigits` m tall), `routeStyles`
(each route plate and its style: `normal`, `inverted`, `mirror`), `infoPlates` (`frontDestination`, `runNumber`,
`sideBoards`). Transparent materials are the glass. The lighter level for AI trams far away is built at load: the
doors shut, the collector at the wire, everything but the saloon merged by material. `tools/test_rigged.py` makes a
sample vehicle with every part and checks each of them moves. A rig of interface 1.0 may still give the headlights'
centres as `beams` (points), the tail lamps as boxes (`tailLamps`: `size`, `at`) and the saloon as `materials` and a box
`within`: the loader reads both forms (#525).

The hybrid is maintained in the repo: the asset lab it came from is retired (maintainer, 2026-11-12: the lab only
shows the model and its animations and exports nothing). Its rig is generated by [`tools/export_t3h_rig.py`](../tools/export_t3h_rig.py) from
[`tools/t3h_rig_roles.json`](../tools/t3h_rig_roles.json) and the base rig, with its bindings checked
against the GLB (#471). The model names its own parts: the shoes, couplers, headlights, tail lamps and the
saloon were named in it by [`tools/edit_t3h_glb.py`](../tools/edit_t3h_glb.py) (#525), so the roles file holds names
only. When the model changes, update the part assignments in the roles file and the
base rig as needed, then regenerate `assets/t3h/rig.json` and update its byte count in `vehicle.json`.
`revision` records the asset revision and `rigRevision` versions the generated rig.

```sh
python -I tools/export_t3h_rig.py --out assets/t3h/rig.json
```

## What a set must be

- A `THREE.Group` holding one `Group` per car in `userData.cars`, in order from the front.
- Each car in metres, facing **+Z**, **+Y** up, the right side (the doors) at **−X**, its origin on the rail
  plane midway between the bogie pivots. Models from other tools usually face +X: turn them −90° about Y at
  load, as the rigged loader does by the manifest's `forward`.
- `userData.bogie` (half the pivot distance), `userData.bodyFront` (the body's front from the car's origin),
  `userData.mats` (the plates' and cards' materials), `userData.kind`, `line`, `dest`, `run`.
- The T3's numbers in `src/tram.js` (`T3`: 15.2 m over the couplers, body 14.0 m, pivots 6.4 m apart, the
  coupler's pin 6.25 m from the centre, the track-brake shoes 12 mm over the rail) are what the physics, the
  coupling and the clearances use. A model fits them; a new vehicle type brings its own, with their source.

## What the game does with a set

- **Every frame** `placeConsist(model, s, at)` sets each car on its two bogie pivots, so it yaws, pitches
  and leans with the track. For the hybrid and the built-in car it hangs the next car on the coupling and
  poses each car's running gear (`hangConsist`, `src/consist.js`): a car with moving gear carries
  `userData.gear`, which turns its bogies to the chord between their axles, rolls its wheels by the distance
  and swings its couplers along the link between the cars (the free ones straight ahead). The hybrid's gear
  moves its rig's nodes, the built-in car's its instanced meshes.
- **Its texts:** `setConsistLine(model, line, dest, run)` redraws the route plates, the destination and run
  cards (canvas textures, `src/models.js`), `setNextStop` a T3M's side display.
- **Its state:** `poseT3(model, { doors, collector, braking, track, indicate, clock, highBeam, tail, head, reverse })` (`src/models.js`):
  the doors 0–1, the collector's contact height over the rail (below its working range it lowers), the brake lamps,
  the track brakes' magnets, the indicators (`'left'`, `'right'`, `'hazard'` or none, blinking by `clock`:
  `src/lamps.js`), the high beams. A rigged vehicle takes all of it its rig names (`poseRigged`), the built-in car all but the doors and
  the shoes (`poseSimple`). All three menu models share the circuits in `src/lamps.js`.
  The classic car uses the existing corner lenses. The loader adds the supplementary red pair
  and white reversing lamp to its rear panel, following the layout of the built-in T3.
  On t3h the GLB's `brakes` are the tail and stop corners. Its `tailLamps` are the supplementary
  stops, with a white reversing lens added between them at load. Our driver works the indicators and high
  beams with keys; the autopilot and AI trams indicate by themselves (`src/indicators.js`), and an AI T3M shows its
  next stop (`setNextStop`).
- **AI trams** (`src/traffic.js`) fade in and out with `setOpacity`, per material: a material's own
  opacity under 1 stays in `userData.opacity`, a material blended from the start stays blended. Far from
  the camera a rigged vehicle switches to its lighter level (`setRiggedLevel`, 50–60 m). A set that leaves is freed
  with `disposeModel`; geometry and textures marked `userData.shared` are kept for the next one.

## Tiers of movement

What a model can offer and the game drives. A model states its tier; the game asks no more of it.

1. **Still:** the body and running gear as one, the plates and cards parametric (route, destination, run,
   fleet numbers); the car rests on its pivots. The classic model today.
2. **Running:** the bogies swivel to the track, the wheels roll, the couplers swing between cars, the
   collector rides the wire's height and lowers, brake lamps, indicators and headlights by state. The hybrid
   and the built-in car have it (#454, #436).
3. **Living:** the doors open and close at stops, the track-brake shoes drop, the wipers run in the rain,
   roof vents and hatches open, the mirror arm folds, the body moves on its springs (leaning in curves,
   pitching as it brakes), the saloon and cab lights, the driver, sparks at the collector on a frosty wire.

Apart from the tiers, a model can have **distance levels**: the full one near the camera and a lighter one
(merged meshes, no saloon) for AI trams farther away, as the hybrid has.

## Passengers

The passengers (#249) are simulated by vehicle type and drawn by model. **The simulation** runs the type's saloon for
every set of that type, whichever model is drawn, so a seeded run counts the same whatever the player picks: the T3's
is `assets/passengers/t3-saloon.json` (24 seats and 81 standing places, 105 shown a car; above them, up to the crush
load, passengers are counted only), the queues at its doors set the time at a stop (`src/passengers/`,
[knowledge.md](knowledge.md), *The passengers at a stop*). **The drawing** shows them only on a model with working doors
and an interior (maintainer, 2026-11-25): its doors move (`moves`), its rig names its saloon, and its manifest's
`passengers` names a saloon measured from this very model (the saloon's `assetSha256` is the model file's), which the
maintainer has accepted. `tools/test_vehicles.py`
checks all four. Today the hybrid shows them; the classic model and the built-in one do not.

The optional `passengers.grabPoles` and `passengers.overheadBars` list upright tubes and longitudinal
overhead rails. Before merging the interior, the loader measures the tops of the uprights and the height,
centre and usable span of each overhead bar. Standing Mint riders within 8.5 cm of the upright grip's
reach turn to grip it with the right hand, or the left for the man carrying a cane. Otherwise a rig with a raised grip can shift up to 5 cm to
face across the aisle and hold a bar at its hand height. Six tall rigs can reach the overhead bars. Seated riders align the bottom of their
pelvis with the simulation's cushion.

The stroller and wheelchair use only ambient footway slots. The baby shares the stroller transform.
Both wheelchair axles turn by distance travelled divided by radius. The chair stays visible beyond
the animated slots using its simpler mesh. Neither role enters a stop queue. The current fleet has
steps. A future low-floor vehicle needs a step-free door, a clear path and a space for each wheeled
passenger before the boarding controller can assign one (maintainer, 2026-12-15).

The [Mint manifest](../assets/people/mint/manifest.json) records the inputs, hashes, joint counts and
pose anchors. All 14 walking rigs retain the source face and hand regions on their detailed meshes.
A forearm joint on each side shares the turn with the elbow above the cuff. The wrist bends
independently, keeping the palm rigid as the fingers curl. The rigid seats
and pole poses reuse the matching street rig's UVs, vertex order and texture at runtime. Colour masks
use the standing mesh even on a bent limb. The other twelve bodies use animated batches for every
pose. A slot keeps the same clothes when boarding. The boy is fitted to 1.38 m with a shorter
stride and his own seat and upright grip anchors. He cannot reach the overhead bars.

The renderer takes the shorter turn at up to 6 radians per second across the platform and car
frames. A change of motion interpolates local joint rotations from the displayed pose for about
0.2 s. The last stride shortens before the steps, where each foot follows the core's own target.
Sitting and rising use the core's timing and 17 sampled poses with a forward lean midway.
The pelvis follows the knee bend to keep the feet above the floor. The exit trace reserves the seat
while the passenger rises. The view moves to the boarding approach during the rise and turns there
until the trace reaches the aisle. Both directions use the same poses. The seated hands rest on
the thighs, except for the right hand on the cane. The closed fist follows the forearm. Its unused
finger joint becomes a pivot for the cane inside the palm. On steps the left foot gives the cane
its tread and lift, and when seated the tip follows the saloon floor.
Steady loops read baked matrices and settled rigid poses need no animation row.

At the usual 62° field of view, nearby Mint figures switch to detailed hands and faces within
5 m and keep them to 6 m. Zoom scales those distances. Beyond that and in mirror-only views,
the street rigs and rigid poses use a 2,200-triangle index list from the street GLB. The two
levels share vertices, clothing and pose data. The kit simplifies the standing mesh using
the seated pose, pole grip and a rail grip, stroller grip or stride to preserve bent limbs.
A batch that spans the transition takes two draws. The existing switch to animated lab figures
at 40–46 m and the cap of 64 remain.

Each textured GLB embeds one WebP via `EXT_texture_webp`. The loader already handles it.
The seated and pole meshes share their street texture. There are 17 distinct images.
Thirteen walkers use 1536² WebP at quality 85. The winter jacket keeps 2048² at quality 87.
Including the three smaller roles the maps occupy about 198 MiB as RGBA8 with mipmaps.
One 4096 × 2048 test atlas saved 90 bytes over eight 1024² WebPs of equal quality
before adding gutters. Different bodies still need separate batches. Keeping images
separate lets the smaller roles use different resolutions. WebP decodes to ordinary GPU textures.

The game prefetches two files under `assets/people/` (maintainer, #1342). Each is a stored ZIP of
named GLBs. The `.bin` extension lets deploy compress the whole archive once. With Brotli quality 11
the three lab figures in `fallback.bin` take 34,370 bytes and the 21 members of `mint/mint.bin`
take 4,290,286 bytes. The lab figures also
draw distant people and work alone if Mint is missing. The saloon tools hash the original
`person-near.glb` member. To repack either set use Python's `zipfile.ZipFile` with
`writestr(ZipInfo(path.name), path.read_bytes())` in sorted filename order.

To reproduce the assets, unpack the store's `handoff/Prague-Transit-Handoff.zip` outside the game.
Place the 14 additional Mint originals listed in the manifest alongside the three kit inputs.
Check all 17 source hashes against the manifest. In a fresh copy of the kit with
its own Python requirements and Node, apply [the asset recipe](mint-kit.patch) from the kit root.
The recipe reuses the kit's baked stroller. Use Pillow with WebP support. The checked-in files
were made with Pillow 13.0.0 and libwebp 1.6.0. No viewer or kit dependency ships with the game.

```powershell
git apply --no-index /path/to/transport-game/docs/mint-kit.patch
Set-Location inputs
node ../tools/simplify.mjs
python -P -E -c "import sys; sys.path.insert(0, '../tools'); import make"
node ../tools/check.cjs models
```

The simplifier checks every triangle inside the detailed face and hand masks against the input. The validator checks
the 21 GLBs in `inputs/models/` and compares the four rigid poses with their skinned clips.
The validator checks for axial twist at the wrist across all clips and measures the hand
vertices against the hybrid's vertical and overhead tubes at saloon scale. It also checks the
clearance of each free hand against the posed thigh triangles. Copy only
`mint.bin` and `manifest.json` from `inputs/models/` to `assets/people/mint/` after review.

How a model comes to show them:

1. **Its saloon, from its model:** `python -P -E tools/saloon.py --model assets/<id>/<model>.glb` runs the passenger lab's
   preparation on it (the seats from their meshes, the doors and their entry steps from the floor, the cab's
   exclusion, the floor's 2 cm grid, the standing packings; the lab's mesh names, `tools/saloon/`, or the preparation
   taught the model's), and `--packing` searches denser packings (#249 step 1).
2. **For a T3, against the T3's plan:** `assets/passengers/t3-saloon.json` is the T3's floor and seating plan. A new T3
   model's seats, doors, steps and floor height come out where the plan's are, or the difference is the model's to
   explain or fix.
3. **The checks:** `tools/saloon.py --timing` and `--alight` (every packing filled and emptied, 10 out / 10 in, both
   streams of every door used, no place taken twice, the counts conserved; a full car empties before it fills with
   the game's pace), `tools/test_passengers.py`.
4. **The maintainer accepts** the places shown (seated and standing); `tools/saloon.py --game` writes the saloon, the
   manifest names it in `passengers` with the acceptance.

**Another vehicle type** starts from step 1 too, its seat and standing capacity measured and decided anew, and brings
its own saloon for the simulation.

## Adding a vehicle

1. **The licence first.** Only what may be redistributed (CC0, CC BY, CC BY-SA, CC BY-NC, …). The files go
   into `assets/<name>/` with a `LICENSE.txt` (author, source URL, licence, what you changed), a row in
   [ASSETS.md](../ASSETS.md), and the credit line the game shows (the manifest's `licence.credit`).
   A non-commercial model cannot ship in a commercial release; the built-in one can.
2. **The file:** glTF or GLB in metres, the origin and axes as above or adapted at load. Keep it lean: the
   hybrid is 2.9 MB and 44,000 triangles a car, and several AI sets are in view at once. The deploy compresses
   `.glb` and `.gltf` ([deployment](deployment.md#to-a-web-host)).
3. **The moving parts** (tier 2 and 3): separate, named nodes and clips listed in its rig (*The rig*, above). A
   model drawn in code instead gives each car a `gear` for
   `src/consist.js`, as `src/t3simple.js` does with instanced meshes (a car of it draws 8 meshes besides its
   plates).
4. **The manifest:** `assets/<id>/vehicle.json` (above) and the id in `assets/vehicles.json`. A still model
   (tier 1, loader `gltf`) needs nothing more, nor does one that moves by its rig (loader `gltf-rigged`). A player
   installs one without the repository as a package (*Packages*, above).
5. **The checks:** `python -I tools/test_vehicles.py` (the manifest), `tools/test_vehicles_game.py`, `tools/test_rigged.py`, a test like `tools/test_t3h.py` (levels, coupling, bogies, doors, cards, the fade), the
   frame time with `tools/frametime.py --models …`, and pictures of every model from the same views with
   `python -P -E tools/test_t3simple.py --shots DIR` (side, three-quarter, front, top, the bogie, the coupler; a
   two-car set on a 25 m curve and its running gear in plan; the collector lowered).

## Changing a model

- **The built-in T3** (`src/t3simple.js`): its measurements are named constants at the top of the file
  (`NOSE`, `CORNER`, `LIV`, `CUTOUT`, `HEADLIGHT`, `FLEET`, …), each with where it comes from; the livery is
  painted in `livery()`, the fixed parts in `partsGeometry()`, the moving ones in `bogie()`, `wheelset()`,
  `coupler()` and `pantoBars()` (the pantograph's frame for a contact height), the types and their fleet numbers in
  its manifest's `fleet` (`assets/t3simple/vehicle.json`). `tools/test_t3simple.py` checks it against those numbers.
- **The plates and cards** for every model: `src/models.js` (`routeBoxTexture`, `destinationTexture`,
  `numberTexture`, the T3M's dot-matrix `ledFace`).
- **The hybrid:** maintained in the repo (its asset lab is retired): a change to the model is made by a repo tool and
  listed in `assets/t3h/LICENSE.txt`, as CC BY-NC 4.0 asks; a change to its part assignments goes into its rig's roles
  (its shoes, couplers, saloon, headlights, tail lamps and the fleet numbers' size, #467, #471).
- **Facts:** a dimension, colour or detail of the real car cites its source (a drawing, a photo with its
  fleet number, the maintainer) in a comment or in [docs/knowledge.md](knowledge.md). The maintainer's facts as a
  Prague tram expert win over a drawing or a guess.
