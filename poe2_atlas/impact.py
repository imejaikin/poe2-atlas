"""Join snapshot changes to equipped items and enabled skill groups."""
from collections import defaultdict, deque

from . import catalog, mechanics, retrieval


def dependencies(build, index):
    refs = defaultdict(list)
    for slot,name in build["gear"].items():
        refs[name].append(slot)
    for skill,groups in build["links"].items():
        for sets,origin,level,*gems in groups:
            if not sets:
                continue
            refs[skill].append("Set "+sets)
            for gem in gems:
                refs[gem.split("@")[0]].append(skill)
    matches = defaultdict(list)
    meta,_,edges = mechanics.graph(index,index.stat().st_mtime_ns)
    reverse = defaultdict(list)
    for links in edges.values():
        for link in links:
            reverse[catalog.normalize(link["to"])].append(link)
    for name in sorted(refs):
        start = catalog.normalize(name)
        record = dict(target=name,slots=sorted(set(refs[name])))
        matches[start].append(dict(record,direction="direct",path=[]))
        for graph,forward in ((edges,True),(reverse,False)):
            seen = {start}
            queue = deque([(start,[])])
            while queue:
                current,path = queue.popleft()
                for edge in graph.get(current,()):
                    if edge["relation"] in mechanics.TERMINAL:
                        continue
                    dest = catalog.normalize(edge["to" if forward else "from"])
                    if dest in seen:
                        continue
                    seen.add(dest)
                    steps = path+[edge] if forward else [edge]+path
                    matches[dest].append(dict(record,direction="downstream" if forward else "upstream",path=steps))
                    if len(steps)<4:
                        queue.append((dest,steps))
    return meta, matches


def attach(result, changed, build, index, limit):
    meta, matches = dependencies(build,index)
    by_target = {}
    for kind,slug,name,page,status,note in changed:
        related = matches.get(catalog.normalize(name),())
        if kind not in ("mechanic","table") and not any(r["direction"]=="direct" for r in related):
            continue
        for record in related:
            key = slug,record["target"]
            if key not in by_target or note:
                by_target[key] = dict(record, changed=name,kind=kind,status=status,
                                      source=retrieval.url(slug),note=note)
    hits = list(by_target.values())
    hits.sort(key=lambda hit:(len(hit["path"]),not hit["note"],hit["changed"],hit["target"]))
    result["impact"] = dict(saved=build["saved"],total=len(hits),hits=hits[:limit],
                            graph_indexed=meta["indexed"],same_index=meta["indexed"]==result["after"]["indexed"],
                            scope="Name matches and conditional paths in the current graph. Only note matches have patch evidence. No DPS inference.")
