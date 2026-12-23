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
                "reference": row["name"], "source": retrieval.url(row["slug"]),
                "cached": pages.get(row["page"]), "evidence": evidence,
            })
        for row in db.execute("""SELECT kind,slug,name,ru,body,page FROM docs
                WHERE kind IN ('skill','unique','mechanic','support','base') ORDER BY id"""):
            name, body = row["name"], row["body"]
            if name.startswith(("[DNT", "Legacy of ")):
                continue
            if row["ru"]:
                aliases[catalog.normalize(row["ru"])] = catalog.normalize(name)
            for kind, pattern, a, verb, b, condition in PATTERNS:
                if row["kind"] == kind and (match := pattern.search(body)):
                    add(a or name, verb, b or name, condition, match.group()[:150])
            if row["kind"] == "unique":
                for m in re.finditer(r"\b100% of (" + routing.ELEMENT + r") Damage Converted to ("
                                     + routing.ELEMENT + r") Damage\b", body, re.I):
                    src, dst = (x.title() + " Damage" for x in m.groups())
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
