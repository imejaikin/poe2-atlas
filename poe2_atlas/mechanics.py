"""Conservative, directed relationships extracted from the local reference index.

A path is a conditional hypothesis. A trigger condition is never treated as an
effect, and an item that substitutes for a condition does not grant that state.
"""
from collections import defaultdict, deque
from contextlib import closing
from functools import lru_cache
import re

from . import catalog, knowledge, retrieval, routing


# Source documents are the evidence, not the mere presence of two concepts.
# Patterns are deliberately narrow. On unknown wording we omit the edge.
RULES = (
    ("skill", r"noxious stab that Poisons enemies", None, "applies", "Poison",
     "Requires the stab. Do not infer the damage of other skill parts."),
    ("skill", r"Impaling targets Hit", None, "applies", "Impale", "A projectile must hit."),
    ("skill", r"gain Darkness regeneration when you Critically Hit", None, "regenerates", "Darkness",
     "Requires an active buff and critical hit."),
    ("unique", r"Grants Skill: Level \d+ Herald of Ice", None, "grants", "Herald of Ice",
     "An equipped source grants the skill. Verify activation separately."),
    ("skill", r"icy explosion that deals Attack damage to surrounding enemies", None,
     "deals", "Area Damage", "The explosion must trigger and have surrounding targets."),
    ("skill", r"killing Shocked enemies with a non- ?Herald Attack Hit", "Shock",
     "triggers", None, "While active, kill a shocked enemy with a non-Herald attack hit."),
    ("skill", r"subsequent Attack Hits to release lightning bolts", None,
     "releases", "Lightning bolts", "After the qualifying kill, land subsequent attack hits."),
    ("skill", r"sufficiently Overkill with non- ?Herald Attacks", "Overkill",
     "triggers", None, "Requires sufficient overkill from a non-Herald attack while active."),
    ("skill", r"an explosion that Ignites nearby enemies", None,
     "applies", "Ignite", "Requires the explosion and nearby enemies."),
    ("skill", r"enemies you Ignite, rapidly Freezing them", "Ignite",
     "triggers", None, "Requires this buff and an enemy you ignite."),
    ("skill", r"rapidly Freezing them but preventing them from being Ignited", None,
     "freezes", "Freeze", "During this ignite, additional ignites are prevented."),
    ("skill", r"\benter Stealth, creating a Shade", None, "enters", "Stealth",
     "Use the part of the skill that creates a shade."),
    ("skill", r"Triggering Grasp of Darkness on enemies Hit", None,
     "triggers", "Grasp of Darkness", "Requires the dagger hit."),
    ("passive", r"Regenerate \d+(?:\.\d+)? Darkness per second", None,
     "regenerates", "Darkness", "Requires allocating this passive. Check ascendancy and recovery restrictions."),
    ("ascendancy", r"Targets you Electrocute are Shocked", "Electrocution",
     "applies", "Shock", "Requires this ascendancy passive and a target you electrocute."),
    ("base", r"Impales inflicted with this Weapon are Electrified", None,
     "modifies", "Electrified Impale", "Apply the impale with this weapon."),
    ("unique", r"Freezes targets with Opening Blows", None, "freezes", "Freeze",
     "Opening blow with this weapon. Check per-target limits for the current patch."),
    ("unique", r"Hits with this Weapon Impale Frozen Enemies \d+ times", "Freeze", "enables", "Impale",
     "Requires a hit with the referenced weapon against a frozen target."),
    ("unique", r"Enemies Chilled by your Hits can be Shattered as though Frozen", None, "permits", "Shatter",
     "Kill an enemy chilled by your hits. This does not apply Freeze."),
    ("mechanic", r"Frozen enemies Shatter when killed", "Freeze", "permits", "Shatter",
     "The enemy must die while frozen."),
    ("skill", r"Shattering an enemy with a non- ?Herald Attack Hit", "Shatter", "triggers", None,
     "Buff active and a non-Herald attack hit caused the shatter."),
    ("skill", r"every Attack you make counts as being used from Stealth", None, "counts_as", "Attack from Stealth",
     "Only while the skill is active. This does not grant permanent stealth."),
    ("skill", r"Build Glory by gaining Darkness", "Darkness", "builds", "Glory",
     "Requires gaining Darkness for the referenced skill. Check active skill restrictions."),
    ("skill", r"Build Glory by gaining Darkness.*maximum Glory", "Glory", "enables", None,
     "Requires maximum Glory."),
    ("skill", r"damaging and Impaling them", None, "applies", "Impale",
     "Use the impaling part of the skill. Spectral behaviour can differ."),
    ("support", r"remove an additional Impale on Hit", "Impale", "consumed_by", None,
     "Requires a supported attack hit and a remaining impale."),
    ("base", r"Extracts (?:up to )?\d+ additional Impales? on Hit", "Impale", "consumed_by", None,
     "Hit with this base while the enemy has enough impales."),
)
PATTERNS = [(kind, re.compile(p, re.I), *other) for kind, p, *other in RULES]


# Modifier, restriction and compatibility links are deliberately non-causal.
MODIFIER = re.compile(r"\b\d+% increased (Freeze Buildup|Shock Duration|Critical Damage Bonus|"
                      r"Attack Speed|Cast Speed|Area of Effect|Maximum Life|Maximum Energy Shield|"
                      r"Physical Damage|Lightning Damage|Cold Damage|Fire Damage|Chaos Damage|"
                      r"Projectile Damage|Melee Damage|Impale Magnitude|Poison Magnitude)\b", re.I)
BLOCK = re.compile(r"\b(?:unable to inflict|cannot inflict) (Elemental Ailments|Bleeding|Poison|Ignite|Shock|Freeze)\b",re.I)
TERMINAL = {"prevents", "scales", "redirects"}


@lru_cache(maxsize=1)
def graph(index, stamp):
    edges = defaultdict(list)
    aliases = {}
    seen = set()
    with closing(knowledge.open_db(index)) as db:
        meta = knowledge.metadata(db)
        pages = dict(db.execute("SELECT page,fetched FROM source WHERE lang='us'"))
        def add(a, verb, b, condition, evidence):
            key = (a, verb, b, row["slug"])
            if key in seen or a == b:
                return
            seen.add(key)
            edges[catalog.normalize(a)].append({
                "from": a, "relation": verb, "to": b, "condition": condition,
                "reference": row["name"], "kind": row["kind"], "source": retrieval.url(row["slug"]),
                "cached": pages.get(row["page"]), "evidence": evidence,
            })
        for row in db.execute("""SELECT kind,slug,name,ru,body,page FROM docs
                WHERE kind IN ('skill','unique','mechanic','support','base','passive','ascendancy','keystone')
                AND (kind!='unique' OR page IN ('Unique_item','sample')) ORDER BY id"""):
            name, body = row["name"], row["body"]
            if name.startswith(("[DNT", "Legacy of ")):
                continue
            if row["ru"]:
                aliases[catalog.normalize(row["ru"])] = catalog.normalize(name)
            for kind, pattern, a, verb, b, condition in PATTERNS:
                if row["kind"] == kind and (match := pattern.search(body)):
                    add(a or name, verb, b or name, condition, match.group()[:150])
            if row["kind"] in ("passive", "keystone", "ascendancy"):
                for m in MODIFIER.finditer(body):
                    add(name, "scales", m[1].title(), body[:300], m.group())
            if row["kind"] == "support":
                for m in BLOCK.finditer(body):
                    effects = ["Freeze", "Chill", "Ignite", "Shock", "Electrocution"] if m[1].lower()=="elemental ailments" else [m[1].title()]
                    for effect in effects:
                        add(name, "prevents", effect, "Only for the supported skill.", m.group())
            if row["kind"] == "unique":
                for m in re.finditer(r"\b100% of (" + routing.ELEMENT + r") Damage Converted to ("
                                     + routing.ELEMENT + r") Damage\b", body, re.I):
                    src, dst = (x.title() + " Damage" for x in m.groups())
                    add(name, "redirects", src, "Full conversion can remove the damage input. Verify the final hit.", m.group())
                    add(name, "converts_to", dst, "Requires " + src + " as input.", m.group())
    return meta, aliases, edges


def trace(topic, goal, depth=4, index=knowledge.INDEX):
    if not index.is_file():
        raise ValueError("Create the local reference index with sync-db first.")
    meta, aliases, edges = graph(index, index.stat().st_mtime_ns)
    def key(term):
        term = catalog.normalize(term)
        return aliases.get(term, term)
    start, target = key(topic), key(goal)
    if not start or not target or start == target or not 1 <= depth <= 4:
        raise ValueError("Choose different endpoints and a depth of 1–4.")
    queue = deque([(start, [], {start})])
    paths = []
    while queue and len(paths) < 6:
        vertex, path, seen = queue.popleft()
        for edge in edges.get(vertex, ()):
            if edge["relation"] in TERMINAL:
                continue
            following = catalog.normalize(edge["to"])
            if following in seen:
                continue
            chain = path + [edge]
            if following == target:
                paths.append(chain)
                if len(paths) == 6:
                    break
            elif len(chain) < depth:
                queue.append((following, chain, seen | {following}))
    return dict(topic=topic, goal=goal, paths=paths, version=meta["site_version"],
                indexed=meta["indexed"], status="conditional" if paths else "unknown",
                scope="Partial directed graph. Check every condition and source date. Missing paths are inconclusive.")


@lru_cache(maxsize=1)
def _skill_slugs(index, stamp):
    """Memoize the dictionary, leaving the full compatibility table in SQLite."""
    with closing(knowledge.open_db(index)) as db:
        names = defaultdict(set)
        for slug, name in db.execute("SELECT slug,name FROM docs WHERE kind IN ('skill','support')"):
            names[catalog.normalize(name)].add(slug)
        return names, db.execute("SELECT COUNT(*) FROM supports").fetchone()[0]


def discover(topic, depth=4, index=knowledge.INDEX):
    """Expand one topic, separating prerequisites, restrictions and catalogue links."""
    if not index.is_file() or not 1 <= depth <= 4:
        raise ValueError("Choose depth 1–4 and create the local index with sync-db first.")
    stamp = index.stat().st_mtime_ns
    meta, aliases, edges = graph(index, stamp)
    key = catalog.normalize(topic)
    start = aliases.get(key, key)
    if not start:
        raise ValueError("Choose a topic.")
    incoming = defaultdict(list)
    counts = defaultdict(int)
    for group in edges.values():
        for edge in group:
            incoming[catalog.normalize(edge["to"])].append(edge)
            counts[edge["relation"]] += 1
    # Return maximal simple paths. Never follow a modifier into an activation path.
    paths, warnings, modifiers = [], [], []
    visited = set()

    def visit(node, path, seen):
        visited.add(node)
        following = []
        if len(path) < depth:
            for edge in edges.get(node, ()):
                dest = catalog.normalize(edge["to"])
                if edge["relation"] not in TERMINAL and dest not in seen:
                    following.append((dest, edge))
        if path and not following:
            paths.append(path)
        for dest, edge in following:
            if len(paths) >= 12:
                break
            visit(dest, path+[edge], seen | {dest})

    visit(start, [], {start})
    paths.sort(key=lambda p: (-len(p), p[-1]["to"]))
    for node in sorted(visited):
        for edge in incoming[node] + (edges.get(node, []) if node == start else []):
            if edge["relation"] in ("prevents", "redirects") and edge not in warnings:
                warnings.append(edge)
            if edge["relation"] == "scales" and edge not in modifiers:
                modifiers.append(edge)
    prior = [e for e in incoming[start] if e["relation"] not in TERMINAL]
    # The supports table stores a published compatibility relation, not an activation.
    with closing(knowledge.open_db(index)) as db:
        names, pair_count = _skill_slugs(index, stamp)
        slugs = names.get(start, ())
        links = []
        for slug in sorted(slugs):
            for skill, gem, name in db.execute("""SELECT skill,gem,name FROM supports
                    WHERE skill=? OR gem=? ORDER BY skill,gem LIMIT 12""", (slug,slug)):
                links.append(dict(skill=skill, support=name, source=retrieval.url(skill),
                                  gem_source=retrieval.url(gem)))
    if stamp != index.stat().st_mtime_ns:
        raise ValueError("Reference index changed. Retry discovery.")
    return dict(topic=topic, paths=paths, incoming=prior[:12], conflicts=warnings[:12],
                modifiers=modifiers[:12], compatible=links[:12],
                counts=dict(effect_edges=sum(counts.values()), support_pairs=pair_count,
                            effect_nodes=len(set(edges) | set(incoming)), by_relation=dict(counts)),
                version=meta["site_version"], indexed=meta["indexed"],
                status="conditional" if any((paths, prior, warnings, modifiers, links)) else "unknown",
                scope="Possible interactions only. Restrictions apply to the stated source, not every skill. "
                      "Check equipment, passive access and trigger requirements separately. Lists capped at 12.")
