// SPDX-License-Identifier: AGPL-3.0-or-later
// The controller core (src/junctionCore.js) as the city's page runs it behind `?core=1` (#33, step 1 of
// docs/decisions/2026-12-23-junction-controller.md): one of today's records with its plan (data/city.plans.json,
// tools/junction_plan.py `records`), asked and read by the names src/cityJunctions.js uses for src/junction.js.
//
// - **Calls** are the collectors': each check-in at a trolley wire contact is one call, to every group the contact
//   calls, and the check-out withdraws it from all of them. The page knows the tram (`who`), so a check-out takes the
//   tram's own call, never the next tram's; with nobody named, the oldest of the group that goes or went last.
// - **A shared section** (the record's `sections`, #1218): counted here from its contacts, and the core told that the way
//   on is taken (`block`). The entry's go ends behind the last collector that called it, or once a tram at the other end
//   has waited its limit, however many follow. A way that waited while the other had its go comes next, before the other
//   goes again. Trams still inside are waited for: that is outside the limit.
import { JunctionCore, AMBER, HOLD } from './junctionCore.js';
import { crc32 } from './buildId.js';

const ENTRY_GAP = 3;    // s after the last collector entered a shared section its entry's go ends (src/junction.js)
const STALE = 240;      // s after which a collector counted in a section with no check-out is forgotten (the same)
const FORMAT = 1;       // of data/city.plans.json (tools/junction_plan.py)

export class CoreProgram extends JunctionCore {
  // plan: the record's own (tools/junction_plan.py `records`); rec: its contacts and shared sections
  constructor(plan, rec, options = {}) {
    super(plan, options);
    this.ctl = rec.ctl;
    this.given = plan.prefer === 0 && this.prefer > 0;   // (no preference on record, and the menu's option gives it)
    this.contacts = new Map((rec.contacts ?? []).map((c) => [c.id, c]));
    this.entries = new Map();   // a shared section's entry group -> { g, inside: [{ who, key, at }], lastIn, was, other }
    this.first = null;          // the entry whose turn it is: it waited while the other had its go
    for (const s of rec.sections ?? []) {
      const [a, b] = s.groups.map((id) => ({ g: this.byId.get(id), inside: [], lastIn: -1e6, was: false }));
      if (!a.g || !b.g) continue;
      a.other = b; b.other = a;
      this.entries.set(a.g.id, a); this.entries.set(b.g.id, b);
    }
  }

  get clock() { return this.now + this.rest; }

  // ------------------------------------------------------------ calls

  // (each call has a key of its own, { who }: two collectors of one tram are two calls. A tram that calls again moves its own)
  request(id, ready = this.clock, who = null, led = false) {
    const g = this.byId.get(id);
    if (led || g?.kind !== 'tram') { super.request(id, ready, who, led); return; }
    const c = who === null ? null : g.calls.find((x) => x.who.who === who);
    super.request(id, ready, c ? c.who : { who });
  }

  move(who, ready = this.clock) {
    for (const g of this.trams) for (const c of g.calls) if (c.who.who === who) super.request(g.id, ready, c.who);
  }

  // one collector over trolley wire contact `cid`: the groups it called or entered by, or the one it checked out of
  pulse(cid, ready = this.clock, who = null) {
    const c = this.contacts.get(cid);
    if (!c) return null;
    const gs = c.groups.filter((id) => this.byId.has(id));
    if (c.kind === 'in') {
      const key = { who };
      for (const id of gs) super.request(id, ready, key);
      return gs;
    }
    if (c.kind === 'enter') {
      for (const id of gs) this._enter(id, who);
      return gs;
    }
    // (two heads of one track may check out by one contact, ct2203514435's: the tram is past them both, so its oldest call of
    // each goes, and no call of its next collector's)
    const id = this._checkedOut(gs, who), keys = who === null ? [] : gs.map((i) => this._call(this.byId.get(i), who)?.who).filter(Boolean);
    if (id !== null) this.leave(id, who);
    for (const key of new Set(keys)) this._withdraw((c) => c.who === key);
    return id;
  }

  _enter(id, who) {
    const e = this.entries.get(id);
    if (!e) return;
    // (it is through its head: that call is done. The other groups its check-in called keep theirs till it checks out)
    const key = this._call(e.g, who)?.who ?? null;
    e.inside.push({ who, key, at: this.clock });
    e.lastIn = this.clock;
    if (key) super.leave(id, key);
  }

  // the oldest call of the group, of tram `who` where one is named
  _call(g, who) { return g.calls.find((c) => !c.led && (who === null || c.who.who === who)); }

  _in(id, who) { return this.entries.get(id)?.inside.findIndex((x) => who === null || x.who === who) ?? -1; }

  // a tram's collector checked out of the group: its call withdrawn, here and from whatever else its check-in called
  leave(id, who = null) {
    const g = this.byId.get(id);
    if (g?.kind !== 'tram') return;
    const k = this._in(id, who);
    const key = k >= 0 ? this.entries.get(id).inside.splice(k, 1)[0].key : this._call(g, who)?.who;
    if (key) this._withdraw((c) => c.who === key);
  }

  _withdraw(which) {
    for (const g of this.trams) for (const c of g.calls.filter(which)) super.leave(g.id, c.who);
  }

  // the tram is gone from the game, or on another route: it calls nothing and is in no section
  gone(who) {
    for (const e of this.entries.values()) if (e.inside.length) e.inside = e.inside.filter((x) => x.who !== who);
    this._withdraw((c) => c.who.who === who);
  }

  // (which of a check-out's groups the collector came from: the one that goes now, else the one whose go ended last)
  _checkedOut(gs, who) {
    let best = null, score = -Infinity;
    for (const id of gs) {
      const g = this.byId.get(id);
      if (this._in(id, who) < 0 && !this._call(g, who)) continue;
      const s = this.open(id) ? Infinity : g.at;
      if (s > score) { best = id; score = s; }
    }
    return best;
  }

  waiting(id) {
    const g = this.byId.get(id);
    return g.kind === 'tram' ? g.calls.filter((c) => !c.led).length : g.since === null ? 0 : 1;
  }

  // ------------------------------------------------------------ the shared section

  update(dt) {
    if (this.entries.size) this._sections();
    super.update(dt);
  }

  _sections() {
    const { clock } = this, waits = (e) => e.g.since !== null && e.g.since <= clock;
    for (const e of this.entries.values()) {
      while (e.inside.length && clock - e.inside[0].at > STALE) e.inside.shift();
      if (e.was && !e.g.on && waits(e.other)) this.first = e.other;
      e.was = e.g.on;
    }
    if (this.first && (this.first.g.on || !waits(this.first))) this.first = null;
    for (const e of this.entries.values()) {
      const { g, other } = e, taken = other.inside.length > 0 || this.first === other || (g.on && waits(other) && clock - other.g.since >= other.g.bound);   // (that ends a go; both late, neither keeps the other out)
      this.block(g.id, taken);
      if (g.on && (taken || (!g.calls.length && clock - e.lastIn >= ENTRY_GAP))) this.close(g.id);
    }
  }

  // ------------------------------------------------------------ what is read

  // s until the group goes: 0 while it does, Infinity while no change to it is under way
  toGo(id) {
    const g = this.byId.get(id);
    return g.on ? 0 : g.starting ? Math.max(0, this.eta(g) - this.clock) : Infinity;
  }

  // s its warning (a car's amber) lasts yet, 0 unless it shows one
  warnLeft(id) {
    const g = this.byId.get(id);
    return g.on || g.kind === 'walk' ? 0 : Math.max(0, AMBER - (this.clock - g.at));
  }

  // s a tram committed to the junction can still be held for: its warning, or its go past the stage's green
  holdLeft(id) {
    const g = this.byId.get(id);
    if (!g.on) return Math.max(0, HOLD - g.stretched);
    const past = this.now - this.since - (this.put ? 0 : this.stages[this.stage].green + this.owed[this.stage]);
    return Math.max(0, HOLD - Math.max(0, past));
  }

  // which pairs conflict, as src/junction.js has it: for the benches that look for two of them open together
  get conf() {
    return (this._conf ??= new Map(this.groups.map((g) => [g.id, new Map(g.foes.map((f) => [f.g.id, f.s]))])));
  }

  // the program and its phase in a line (F8), as the signal of group `id` has it
  describe(id) {
    const { stages, stage, log } = this, g = this.byId.get(id), next = this._next(), why = log.at(-1);
    const s = (x) => Math.round(x);
    return `core stage ${stage + 1}/${stages.length}${next >= 0 && next !== stage ? `→${next + 1}` : ''} ${s(this.now - this.since)} s` +
      `${why ? ` (${why.why})` : ''} [${stages[stage].gs.map((x) => (x === g ? 'this' : x.kind)).join(' ')}], ${this.aspect(id)}` +
      (this.waiting(id) ? `, ${this.waiting(id)} called` : '') +
      (g.since !== null && g.since <= this.now ? `, waits ${s(this.now - g.since)} s of ${g.bound}` : '') +
      (g.blocked ? ', its way on taken' : '') + (this.given ? ', preference by the option' : this.prefer ? '' : ', no preference here') +
      (this.groups.some((x) => x.assumed) ? ', its cross street or walkers assumed' : '');
  }

  // the shared section the group enters ('' for none)
  shared(id) {
    const e = this.entries.get(id);
    return e ? `, shared section: ${e.inside.length} collectors in from here, ${e.other.inside.length} from the other end` : '';
  }
}

// The plans the page may run: { plans: Map(controller -> plan) } where data/city.plans.json is of this junction file and
// this graph and has every record's groups; else { plans: null, why } and today's program runs. file: null where there is
// none, anything else that is no such file where it cannot be read. bytes: the junction file's.
// demand: the controllers of an on-demand crossing (src/cityJunctions.js), whose walkers the plan must have.
export function readPlans(file, junctions, bytes, demand) {
  const no = (why) => ({ plans: null, why });
  if (!file) return no('there is no data/city.plans.json (tools/rebuild.py junction_plan)');
  if (file.format !== FORMAT || !Array.isArray(file.plans)) return no(`data/city.plans.json cannot be read (format ${file.format}, the page's is ${FORMAT})`);
  if (file.graph !== junctions.graph) return no(`data/city.plans.json is of graph build ${file.graph}, data/city.junctions.json of ${junctions.graph}`);
  const crc = crc32(bytes);
  if (file.junctions !== crc) return no(`data/city.plans.json was made from another data/city.junctions.json (${file.junctions}, this one is ${crc})`);
  const plans = new Map(file.plans.map((p) => [p.ctl, p]));
  for (const rec of junctions.junctions) {
    const p = plans.get(rec.ctl), has = new Map(p?.groups.map((g) => [g.id, g]));
    if (!p || rec.groups.some((g) => !has.has(g.id)) || demand.has(rec.ctl) !== p.groups.some((g) => g.yields)) return no(`data/city.plans.json has no plan of ${rec.ctl} as it is`);
  }
  return { plans, why: null };
}
