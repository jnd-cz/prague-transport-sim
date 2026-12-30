# SPDX-License-Identifier: AGPL-3.0-or-later
"""Review sets by rule and sample (#729): a set sorts its findings into classes, each with the rule the build
follows for it; the maintainer sees SAMPLE cards a class, and the rest of the class is decided by the rule.

Over the whole network (37 routes) a card a finding grows four to seven times; a rule confirmed on a sample does not.
A generator gives each class its members and rule, and the answers so far as verdicts; `plan` says which members get
a card and which follow the rule, and the set records the classes with their counts (`classes` in the file, below).

- **Sample:** a class's members in a fixed order of their keys' hashes (`order`), so the sample stays as it was when
  members come or go; an answer that keeps the rule counts toward the class's SAMPLE, an unsure one does not.
- **Against the rule:** one answer against it splits the class by the generator's next key (`splits`, coarse to fine),
  and each part is sampled again; the part with the answer against splits further. Where no key parts the members
  (or none is given), every member of the part is asked.
- **No rule** (`None`): every member is asked (a class the build cannot decide, kept in the set for its count).

The set's file (beside its `findings`; src/reviewFindings.js reads it for the cards, src/reviewIndex.js for the counts,
tools/review_sets.py checks it):

    "rule": "what the set asks, in a sentence" (optional),
    "classes": [{"class": "osm", "rule": "...", "members": 34, "answered": 3, "against": 0, "cards": 7, "byRule": 24},
                {"class": "far", "rule": "...", "members": 20, ..., "splitBy": "district", "into": ["far/2", "far/5"]},
                {"class": "far/2", "parent": "far", ...}, ...]

and each card its class: `"class": "osm"`. A class that was split (`into`) has no cards of its own; its parts do. In
every other class members = answered + cards + byRule (`check`), and `elsewhere` where another set holds some of its cards (#1545). city_stops_review.py wrote the first such set
(`stops` for `members`, no `byRule`; the page reads both).
"""
import hashlib

SAMPLE = 10   # cards a class (#729: 10-20)


def order(keys):
    """The keys in a fixed order of their hashes: a sample that stays as it was when members come or go."""
    return sorted(keys, key=lambda k: hashlib.sha1(str(k).encode("utf-8")).hexdigest())


def plan(members, rules, verdicts=None, splits=None, n=SAMPLE, leaf=None, rounds=None, must=(), ruled=()):
    """(the classes for the set's file, {key: class} of the members that get a card, {key: class} of those the rule
    decides).

    members: {class: [key]}; rules: {class: the rule's text, or None: every member asked}; verdicts: {key: True (the
    answer keeps the rule), False (against it), None (unsure)} of the members answered; splits: {class: [(name,
    key -> part)]}, coarse to fine, tried in turn where an answer goes against the rule; leaf: a dict that gets every
    member's class (the part it ended in), for `restrict`; rounds: {class: n}: where every member of a part of that
    class is to be asked (answers against its rule, no key left to part it), at most n get a card this round, in the
    sample's order, and the rest wait for those answers (`later` in its entry, neither carded nor the rule's); must: the keys that
    get a card whatever the sample holds: asked before and still without an answer, so an answer elsewhere in the class does not
    take their card (#1545); ruled: those the maintainer's word on the whole class decides: no card, and no proof of the rule."""
    verdicts, splits, must, ruled = verdicts or {}, splits or {}, set(must), set(ruled)
    classes, cards, by_rule = [], {}, {}

    def one(name, keys, rule, ways, parent=None):
        answered = [k for k in keys if k in verdicts]
        kept = sum(verdicts[k] is True for k in answered)
        against = sum(verdicts[k] is False for k in answered)
        open_ = [k for k in keys if k not in verdicts]
        entry = {"class": name, "rule": rule, "members": len(keys), "answered": len(answered), "against": against,
                 **({"parent": parent} if parent else {})}
        if rule is not None and against:
            for i, (way, part) in enumerate(ways):
                parts = {}
                for k in keys:
                    parts.setdefault(str(part(k)), []).append(k)
                if len(parts) > 1:
                    classes.append({**entry, "splitBy": way, "into": [f"{name}/{p}" for p in sorted(parts)]})
                    for p in sorted(parts):
                        one(f"{name}/{p}", parts[p], f"{rule} ({way}: {p})", ways[i + 1:], name)
                    return
        cap = next((v for c, v in (rounds or {}).items() if name == c or name.startswith(c + "/")), None)
        later = []
        ask = [k for k in open_ if k not in ruled]
        if cap is not None and rule is not None and against:
            ask, later = order(ask)[:cap], order(ask)[cap:]
        elif rule is not None and not against:
            due = [k for k in order(ask) if k in must]
            ask = due + [k for k in order(ask) if k not in must][:max(0, n - kept - len(due))]
        chosen, wait = set(ask), set(later)
        if leaf is not None:
            leaf.update(dict.fromkeys(keys, name))
        for k in open_:
            if k not in wait:
                (cards if k in chosen else by_rule)[k] = name
        classes.append({**entry, "cards": len(ask), "byRule": len(open_) - len(ask) - len(later),
                        **({"later": len(later)} if later else {})})

    for name, keys in members.items():
        one(name, list(keys), rules.get(name), list(splits.get(name, ())))
    return classes, cards, by_rule


def restrict(classes, leaf, verdicts, cards, keys):
    """The classes counted over `keys` only: a set of one line's findings out of a plan over the whole network (the
    sample is the network's; each line's file counts its own members, so the files' counts add up to the plan's).
    leaf: plan's; a class with no member among the keys is left out."""
    keys = list(keys)
    out = []
    for c in classes:
        name = c["class"]
        ks = [k for k in keys if leaf.get(k) == name or str(leaf.get(k, "")).startswith(name + "/")]
        if not ks:
            continue
        e = {k: v for k, v in c.items() if k not in ("members", "answered", "against", "cards", "byRule", "into")}
        e.update(members=len(ks), answered=sum(k in verdicts for k in ks), against=sum(verdicts.get(k, True) is False for k in ks))
        if c.get("into"):
            e["into"] = [p for p in c["into"] if any(leaf.get(k) == p or str(leaf.get(k, "")).startswith(p + "/") for k in ks)]
        else:
            e["cards"] = sum(k in cards for k in ks)
            e["byRule"] = e["members"] - e["answered"] - e["cards"]
        out.append(e)
    return out


def check(doc):
    """What is wrong with a set's classes (a list of texts; empty when it holds): every card's class is a class of
    the set that has cards, and a class's counts add up."""
    out = []
    cs = doc.get("classes")
    if cs is None:
        return out
    if not isinstance(cs, list) or not all(isinstance(c, dict) and isinstance(c.get("class"), str) for c in cs):
        return ["`classes` is not a list of classes"]
    names = {c["class"]: c for c in cs}
    if len(names) != len(cs):
        out.append("a class named twice")
    for c in cs:
        m = c.get("members", c.get("stops"))
        if c.get("into"):
            missing = [p for p in c["into"] if p not in names]
            if missing:
                out.append(f"{c['class']}: its parts {missing} are not classes")
            elif m is not None and sum(names[p].get("members", 0) for p in c["into"]) != m:
                out.append(f"{c['class']}: its parts' members do not add up to its {m}")
        elif "byRule" in c and m != c.get("answered", 0) + c.get("cards", 0) + c["byRule"] + c.get("later", 0) + c.get("elsewhere", 0):
            out.append(f"{c['class']}: {m} members, not answered + cards + byRule + later + elsewhere")
    leaves = {c["class"] for c in cs if not c.get("into")}
    for f in doc.get("findings") or []:
        k = f.get("class") if isinstance(f, dict) else None
        if k is not None and k not in leaves:
            out.append(f"a card of class {k!r}, which the set does not list (or was split)")
    return out
