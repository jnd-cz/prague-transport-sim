// SPDX-License-Identifier: AGPL-3.0-or-later
// Our tram's vehicle in the menu (src/main.js's until #421): the model, its preferred set (#527), its livery (#529) and
// its sounds (#636), the last three remembered per vehicle; and our set as a shift's start deals it from them.
import { rng } from './random.js';
import { pickVehicle } from './models.js';
import { vehicleName, FleetDealer, preferredSet, fleetChoices, liveries, liveriesFor, soundPacks, soundPacksFor, defaultSounds } from './vehicles.js';
import { t, getLang } from './i18n.js';

const $ = (id) => document.getElementById(id);
const FLEET_KEY = 'tram.fleet', LIVERY_KEY = 'tram.livery', SOUNDS_KEY = 'tram.sounds';

export class VehicleMenu {
  // vehicles: the registry's (src/vehicles.js loadRegistry); useVehicle(id): the page loads a model picked
  constructor(vehicles, useVehicle) {
    this.vehicles = vehicles;
    this.modelMenu();
    // The player's preferred set (maintainer, #527): the
    // vehicle's listed sets, then its numbers by type (a lone number: the second car dealt of its type); remembered per
    // vehicle. Our tram runs as it and no AI tram is dealt it; "any" deals ours like the others.
    this.fleetPicks = {};
    try { this.fleetPicks = JSON.parse(localStorage.getItem(FLEET_KEY) || '{}'); } catch { /* storage unavailable */ }
    this.fleetMenu();
    // Our tram's livery (#529): the vehicle's own, one of its liveries, or one dealt as an AI tram's is; remembered per
    // vehicle.
    this.liveryPicks = {};
    try { this.liveryPicks = JSON.parse(localStorage.getItem(LIVERY_KEY) || '{}'); } catch { /* storage unavailable */ }
    this.liveryMenu();
    // Our tram's sounds (#636; a pack is an alternative to the built-in sounds, shipped with the game): the vehicle's own (the built-in sounds) or a sound pack for it, shipped or installed; remembered
    // per vehicle, played from the next shift's start.
    $('soundCredit').textContent = [...defaultSounds].map((id) => soundPacks.get(id)?.licence?.credit).filter(Boolean).join(' ');
    this.soundPicks = {};
    try { this.soundPicks = JSON.parse(localStorage.getItem(SOUNDS_KEY) || '{}'); } catch { /* storage unavailable */ }
    this.soundsMenu();
    $('optModel').addEventListener('change', () => { this.fleetMenu(); this.liveryMenu(); this.soundsMenu(); useVehicle($('optModel').value); });
    $('optSounds').addEventListener('change', () => {
      this.soundPicks[$('optModel').value] = $('optSounds').value;
      try { localStorage.setItem(SOUNDS_KEY, JSON.stringify(this.soundPicks)); } catch { /* storage unavailable */ }
    });
    $('optFleet').addEventListener('change', () => {
      this.fleetPicks[$('optModel').value] = $('optFleet').value;
      try { localStorage.setItem(FLEET_KEY, JSON.stringify(this.fleetPicks)); } catch { /* storage unavailable */ }
    });
    $('optLivery').addEventListener('change', () => {
      this.liveryPicks[$('optModel').value] = $('optLivery').value;
      try { localStorage.setItem(LIVERY_KEY, JSON.stringify(this.liveryPicks)); } catch { /* storage unavailable */ }
    });
  }

  // the menus again: a package added or removed, the language changed
  refresh() { this.modelMenu(); this.fleetMenu(); this.liveryMenu(); this.soundsMenu(); }

  // the menu's tram models, in the index's order with their names in the menu's language; the first is the default.
  // One not loaded at start downloads when the player picks it (maintainer, 2026-11-04, of the classic model).
  modelMenu() {
    const vehicles = this.vehicles, sel = $('optModel'), was = sel.value;
    sel.replaceChildren(...vehicles.map((v) => new Option(vehicleName(v, getLang()), v.id)));
    sel.value = vehicles.some((v) => v.id === was) ? was : vehicles[0]?.id;   // (a package removed: the first again)
  }
  fleetMenu() {
    const v = this.vehicles.find((x) => x.id === $('optModel').value), c = fleetChoices(v), sel = $('optFleet');
    $('fleetRow').hidden = !c;
    if (!c) { sel.replaceChildren(); return; }
    const group = (label, opts) => { const g = document.createElement('optgroup'); g.label = label; g.append(...opts); return g; };
    sel.replaceChildren(new Option(t('fleet.dealt'), ''),
      ...(c.sets.length ? [group(t('fleet.sets'), c.sets.map((s) => new Option(`${s.value.replace('+', ' + ')} (${s.type})`, s.value)))] : []),
      ...c.types.map((x) => group(x.type, x.numbers.map((n) => new Option(String(n), String(n))))));
    sel.value = preferredSet(v, this.fleetPicks[v.id]) ? this.fleetPicks[v.id] : '';
  }
  liveryMenu() {
    const v = this.vehicles.find((x) => x.id === $('optModel').value), list = liveriesFor(v), sel = $('optLivery');
    $('liveryRow').hidden = !list.length;
    sel.replaceChildren(new Option(t('livery.own'), ''), ...(list.length ? [new Option(t('livery.dealt'), '*')] : []),
      ...list.map((l) => new Option(vehicleName(l, getLang()) + (l.types ? ` (${l.types.join(', ')})` : ''), l.id)));
    const pick = this.liveryPicks[v?.id];
    sel.value = pick === '*' || list.some((l) => l.id === pick) ? pick : '';
  }
  soundsMenu() {
    const v = this.vehicles.find((x) => x.id === $('optModel').value), list = soundPacksFor(v), sel = $('optSounds');
    $('soundsRow').hidden = !list.length;
    sel.replaceChildren(new Option(t('sounds.own'), ''), ...list.map((p) => new Option(vehicleName(p, getLang()), p.id)));
    // (none picked for this vehicle: the index's default pack for it, assets/vehicles.json; the built-in ones once picked)
    const pick = this.soundPicks[v?.id];
    sel.value = pick === '' ? '' : list.some((p) => p.id === pick) ? pick : list.find((p) => defaultSounds.has(p.id))?.id ?? '';
  }
}

// the run's fleet: its own stream from the run's seed (src/random.js), so dealing draws nothing from the traffic's
// and a replay deals the same
export const fleetDealer = (vehicle, seed) => new FleetDealer(pickVehicle(vehicle), rng((seed ^ 0x6a09e667) >>> 0));
// Our set as the menu has it: the preferred set and the livery picked. (A livery limited to some types: our set dealt of
// one of them, unless the preferred set is of another; then the vehicle's own)
export function ourSet(dealer, vehicle, cars) {
  const v = pickVehicle(vehicle), pick = $('optLivery').value, l = liveries.get(pick);
  const s = dealer.ours(cars, preferredSet(v, $('optFleet').value), l?.types && !l.types.includes('T3SUCS') ? l.types[0] : 'T3SUCS');
  if (pick !== '*') s.livery = l && (!l.types || l.types.includes(s.type)) ? l.id : null;
  return s;
}
