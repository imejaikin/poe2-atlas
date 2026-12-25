"""Hybrid evidence plus bounded, directed, source-backed graph expansion."""
from collections import deque
from contextlib import closing
from time import perf_counter
import re

from . import builds, catalog, knowledge, mechanics, retrieval, routing


def _expand(index, stamp, question, hits, limit, expand):
    _, aliases, edges = mechanics.graph(index, stamp) if expand else (None, {}, {})
    terms = retrieval.canonical(routing.expand(catalog.normalize(question)))
    ids = retrieval.mentions(index, terms, None)
    if not ids:
        return hits[:limit], [], []
    with closing(knowledge.open_db(index)) as db:
        pages = dict(db.execute("SELECT page,fetched FROM source WHERE lang='us'"))
        # Resolve homonyms in favour of mechanic definitions unless explicitly asking about supports.
        support = any(word.startswith(("support","сап","поддерж")) for word in terms.split())
        preferred = "support" if support else "mechanic"
        documents = {}
        def include(row):
            h = retrieval.evidence(row)
            h["catalogue"] = dict(page=row["page"],cached=pages.get(row["page"]))
            documents.setdefault(h["source"], h)
        for doc in sorted(ids):
            row = db.execute("SELECT * FROM docs WHERE id=?", (doc,)).fetchone()
            if row:
                if not support and row["kind"]=="support" and re.search(r" (I|II|III|IV|V)$",row["name"]):
                    if not any(" "+retrieval.canonical(label)+" " in " "+terms+" "
                               for label in (row["name"],row["ru"]) if label):
                        continue
                if row["kind"] in ("support","mechanic") and row["kind"]!=preferred:
                    alt = db.execute("SELECT * FROM docs WHERE slug=? AND kind=? ORDER BY id LIMIT 1",
                                     (row["slug"],preferred)).fetchone()
                    row = alt or row
                include(row)
        names = {aliases.get(catalog.normalize(h["name"]),catalog.normalize(h["name"]))
                 for h in documents.values()}
        seeds = set(names)
        for links in edges.values():
            for e in links:
                if catalog.normalize(e["reference"]) in names:
                    seeds.add(catalog.normalize(e["from"]))
        queue = deque((a, [], {a}) for a in sorted(seeds))
        paths = []
        seen = set()
        for _ in range(120):
            if not queue:
                break
            a, trail, visited = queue.popleft()
            for e in edges.get(a,()):
                b = catalog.normalize(e["to"])
                if b in visited or (not trail and a not in names and catalog.normalize(e["reference"]) not in names):
                    continue
                route = [*trail,e]
                signature = tuple((x["source"],x["relation"],x["to"]) for x in route)
                if signature in seen:
                    continue
                seen.add(signature)
                # A restriction can be evidence but cannot enable another transition.
                if e["relation"] not in mechanics.TERMINAL and len(route)<3:
                    queue.append((b,route,visited|{b}))
                bridge = b in names or (len(route)>1 and catalog.normalize(e["reference"]) in names)
                paths.append((bridge,route))
        paths.sort(key=lambda pair:(not pair[0],len(pair[1])))
        # Prioritise named entities and complete bridges. Reserve room for dense/lexical results.
        bridges, definitions, adjacent = {}, {}, {}
        for bridge,route in paths[:32]:
            for edge in route:
                key = edge["source"]
                if key not in documents:
                    row = db.execute("SELECT * FROM docs WHERE slug=? AND kind=? AND instr(body,?)>0 ORDER BY id LIMIT 1",
                                     (key.rsplit("/",1)[1],edge["kind"],edge["evidence"])).fetchone()
                    if row:
                        include(row)
                if key in documents:
                    (bridges if bridge else adjacent)[key] = documents[key]
                if edge["relation"] in ("applies","modifies","regenerates","enters","permits","converts_to"):
                    row = db.execute("SELECT * FROM docs WHERE name=? COLLATE NOCASE AND kind='mechanic' ORDER BY id LIMIT 1",
                                     (edge["to"],)).fetchone()
                    if row:
                        include(row)
                        pool = definitions if catalog.normalize(edge["reference"]) in names else adjacent
                        pool[retrieval.url(row["slug"])] = documents[retrieval.url(row["slug"])]
        primary = [h for h in documents.values() if catalog.normalize(h["name"]) in names]
        primary.sort(key=lambda h:(h["kind"] in ("passive","ascendancy"),-len(h["name"])))
        ordered = [*primary, *bridges.values(), *definitions.values(), *hits[:1], *list(adjacent.values())[:2], *hits]
        ranked = {}
        for hit in ordered:
            ranked.setdefault(hit["source"],hit)
            if len(ranked)==limit:
                break
        chains = [route for _,route in paths if all(e["source"] in ranked and
                  e["evidence"] in ranked[e["source"]]["evidence"] for e in route)]
        def priority(chain):
            vertices = {catalog.normalize(chain[0]["from"]), *(catalog.normalize(e["to"]) for e in chain)}
            return (-len(names & vertices),catalog.normalize(chain[0]["from"]) not in names,len(chain))
        chains.sort(key=priority)
        return list(ranked.values()), chains[:6], [h["name"] for h in primary]


def search(question, *, mode="graph", limit=5, index=knowledge.INDEX, path=None, lexical=False):
    if mode not in ("graph","hybrid","guided","anchors") or not 1<=limit<=8 or not question.strip():
        raise ValueError("Check question, mode and limit.")
    started = perf_counter()
    route = routing.route(question)
    result = dict(mode=mode, backend="lexical" if lexical else "hybrid", anchors=[], hits=[], paths=[],
                  status="abstain", reason=route, scope="Retrieved evidence only. Verify each condition. "
                  "A path does not establish support compatibility or a DPS gain.")
    if route not in ("external","clarify"):
        if not index.is_file():
            raise ValueError("Run sync-db to create the reference index.")
        stamp = index.stat().st_mtime_ns
        raw = retrieval.search(question,index=index,mode="lexical_guided" if lexical else ("guided" if mode=="guided" else "hybrid"),limit=limit)
        hits = raw["hits"]
        result.update(version=raw["version"],indexed=raw["indexed"])
        if mode in ("graph","anchors"):
            hits, result["paths"], result["anchors"] = _expand(index, stamp, question, hits, limit, mode=="graph")
        if stamp!=index.stat().st_mtime_ns:
            raise ValueError("Index changed. Retry.")
        # Use the same abstention gate in every arm.
        words = retrieval.canonical(routing.expand(catalog.normalize(question)))
        known = retrieval.mentions(index,words,None)
        if hits and (known or retrieval.concepts(question)):
            result.update(status="evidence",reason=None,hits=hits)
        else:
            result.update(reason="no_anchor",paths=[])
    if path:
        from .targets import snapshot
        s = snapshot(path)
        result.update(saved=s["saved"],demo=s["demo"])
        for h in result["hits"]:
            name = h["name"]
            h["slots"] = [k for k,i in s["equipment"].items() if name in (i["name"],i["base"])]
            h["sets"] = sorted({n for g in s["groups"] if name in (g["name"],*g["supports"]) for n in g["sets"]})
    result["elapsed_ms"] = round((perf_counter()-started)*1000,2)
    return result
