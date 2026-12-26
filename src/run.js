// SPDX-License-Identifier: AGPL-3.0-or-later
// A run of the simulation from a plain options object (#226): our tram, the game, the traffic and the autopilot, and
// one step for all of them. src/main.js start() builds it from the menu's options (menuOpts) and steps it each frame;
// the benches start it with their own options (window.startRun) and step it in their loops (tools/bench/u3.js,
// redruns.js, walkers.js). Before, the benches set the menu, clicked Start and each copied the stepping loop.
// Nothing here reads the page: what the page draws of a run (our tram's model, the sound, the HUD) stays in main.js.
import { Tram } from './tram.js';
import { Game } from './game.js';
import { GameView } from './gameView.js';
import { Traffic } from './traffic.js';
import { TrafficView } from './trafficView.js';
import { Autopilot } from './autopilot.js';
import { rng } from './random.js';
import { railFor } from './rail.js';

// world: what the page loaded for its line { scene, data, route, ground, audio, saloon (the T3's, for the passengers) }; o: the run's options:
//   seed (the run's seeded stream, src/random.js), cars, wiring ('su' / 'early'), controls ('arcade' / 'advanced'), autopilot (it drives),
//   trip, startStop, weather (drawn by the page), rail (what lies on it, with its changes, or 'auto': by the weather, src/rail.js),
//   obstacles, traffic (low, medium, high), assist, deadman, autoSwitch, toutAt (the outdoor temperature by the clock),
//   vehicle, dealer (the fleet's, its own stream from the seed), facts (the maintainer's facts the game reads: substations,
//   speedFacts, signFacts), extra (Game options over these: the performance test's lead)
export function createRun({ scene, data, route, ground, audio, saloon }, o) {
  const tram = new Tram(o.cars, o.wiring);
  tram.eq.mode = o.controls;
  // one seeded stream for the whole run (rules and traffic), apart from Math.random
  const random = rng(o.seed);
  const game = new Game(data, route, tram, audio, {
    rail: railFor(o.rail, o.weather),
    tripIndex: o.trip,
    startStop: o.startStop,
    assist: o.assist,
    deadman: o.deadman,
    // onboard computer sets every switch by radio (no overhead contacts to work)
    autoSwitch: o.autoSwitch,
    autoIrc: o.autoSwitch,
    obstacles: o.obstacles,
    traffic: o.traffic, // (the menu's "Traffic": how many cars and walkers, src/traffic.js TRAFFIC_LEVELS)
    toutAt: o.toutAt,
    vehicle: o.vehicle,
    dealer: o.dealer,
    seed: Math.floor(random() * 1e9),
    saloon,
    ...o.facts,
    ...o.extra,
  });
  game.runSeed = o.seed; // (replay: ?seed=N)
  // (the game as drawn, #228: its furniture built, what moves in it posed after a step that is drawn)
  const gameView = new GameView(scene, game);
  const traffic = new Traffic(data, route, ground, game, random);
  // (the traffic as drawn, #228: posed from the traffic's state after a step that is drawn; the rules read none of it)
  const trafficView = new TrafficView(scene, traffic);
  const pilot = o.autopilot ? new Autopilot() : null;
  game.autopilot = !!pilot;
  const run = {
    game, gameView, traffic, trafficView, pilot, tram,
    // the game's half of a step: the autopilot (`driver`: the page's, which a key turns on and off; else the run's),
    // the tram and the rules. The traffic's focus is taken first, where the step begins (src/traffic.js update).
    // go: whether the traffic steps with it (not while paused, nor once the shift ended before this step)
    stepGame(h, input, driver = run.pilot) {
      const focus = traffic.focus(), ended = game.finished;
      if (driver && !game.paused && !game.finished) driver.step(game, h);
      game.update(h, driver ? driver.input : input);
      return { h, focus, go: !game.paused && !ended };
    },
    // the traffic's half; draw: the game's and the traffic's models posed for drawing after it (`view` the camera, for
    // what only drawing reads)
    stepTraffic(s, view = null, draw = true) {
      if (!s.go) return;
      traffic.update(s.h, s.focus);
      if (draw) { gameView.sync(); trafficView.sync(view); }
    },
    step(h, input = null, view = null, draw = true) {
      const s = run.stepGame(h, input);
      run.stepTraffic(s, view, draw);
      return s;
    },
  };
  return run;
}
