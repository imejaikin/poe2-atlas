"""Connected one and two point exchanges, followed by paired full PoB reloads."""
from collections import defaultdict
from itertools import combinations
import json
import math
import re

from . import catalog, dual

MODES = {"common":0, "1":1, "2":2}
LOCKS = ("classesStart","ascendancyName","isQuestReward","isAttribute","isJewelSocket",
         "isFreeAllocate","isSwitchable","isKeystone","isOnlyImage","isOnlyWeaponSet","options",
         "unlockConstraint","isMultipleChoice","isMultipleChoiceOption","isMultipleChoiceVariant",
         "variantRequirement","containJewelSocket","isQuestFlagNode","aliasPassiveSocket")


def connected(graph, root, allowed):
    seen = set()
    queue = [root]
    while queue:
        node = queue.pop()
        if node not in seen:
            seen.add(node)
            queue.extend(graph[node] & allowed - seen)
    return seen == allowed


def exchanges(graph, root, groups, mode, removable, available, count):
    """Keep the original point split. Every refund precedes every allocation."""
    def valid(owned):
        return all(connected(graph,root,owned["common"] | owned[k]) for k in MODES)
    if count not in (1,2) or mode not in MODES:
        raise ValueError("Unsupported exchange.")
    if not valid(groups):
        raise ValueError("Unsupported disconnected allocation. Check start and special paths.")
    occupied = set.union(*groups.values())
    for drops in combinations(sorted(groups[mode] & removable), count):
        owned = dict(groups)
        for order in (drops, drops[::-1]):
            for n in range(1,count+1):
                owned[mode] = groups[mode]-set(order[:n])
                if not valid(owned):
                    break
            else:
                break
        else:
            continue
        start = owned["common"] | owned[mode]
        def extend(route, edge):
            for i in sorted(edge):
                path = route+(i,)
                if len(path)==count:
                    if count==1 or i not in first or route[0]<i:
                        yield order,path
                else:
                    yield from extend(path,(edge | (graph[i] & available))-occupied-set(path))
        first = set.union(*(graph[i] for i in start)) & available - occupied
        yield from extend((), first)


def spec(root):
    tree = root.find("Tree")
    i = int(tree.get("activeSpec","1"))
    if not 1<=i<=len(tree.findall("Spec")):
        raise ValueError("Missing selected tree.")
    return tree.findall("Spec")[i-1]


def topology(snapshot, xml):
    version = snapshot["tree"] or ""
    if not re.fullmatch(r"\d+_\d+",version):
        raise ValueError("Unknown passive tree.")
    tree = json.loads((catalog.POB/"TreeData"/version/"tree.json").read_text("utf8"))
    nodes = {int(i):n for i,n in tree["nodes"].items() if i.isdecimal()}
    full = {k:set(snapshot["nodes"].get(k,[])) for k in MODES}
    ids = set.union(*full.values())
    if (len(ids)!=sum(map(len,full.values())) or ids-nodes.keys() or
        any(x.get("nodes") for x in spec(xml).findall("WeaponSet3"))):
        raise ValueError("Use a supported two-set tree without overlapping node IDs.")
    roots = [i for i in full["common"] if nodes[i].get("classesStart")]
    if len(roots)!=1:
        raise ValueError("Unknown class start.")
    graph = defaultdict(set)
    protected = set()
    for i, n in nodes.items():
        for link in n.get("connections",[]):
            j = int(link["id"])
            graph[i].add(j)
            graph[j].add(i)
        if i in ids:
            protected.update(map(int,(n.get("unlockConstraint") or {}).get("nodes",[])))
    groups = {k:{i for i in v if not nodes[i].get("isQuestReward") and not nodes[i].get("ascendancyName")}
              for k,v in full.items()}
    plain = {i for i,n in nodes.items() if n.get("stats") and not any(n.get(key) for key in LOCKS)}
    return nodes, full, (graph, roots[0], groups), plain-protected, plain-ids


def patch(root, groups, mode, drop, add):
    updated = {**groups,mode:groups[mode].difference(drop).union(add)}
    if len(updated[mode])!=len(groups[mode]):
        raise ValueError("Point split changed.")
    tree = spec(root)
    tree.set("nodes",",".join(map(str,sorted(set.union(*updated.values())))))
    if mode!="common":
        tree.find("WeaponSet"+mode).set("nodes",",".join(map(str,sorted(updated[mode]))))
    return updated


def confirmed(row, groups):
    return row.get("allocations")=={str(i):MODES[k] for k,ids in groups.items() for i in ids}


def respec(path, skill, mode, count, refund_gold, gold, metric="dps", limit=4, **options):
    if mode not in MODES or count not in (1,2) or not 1<=limit<=8:
        raise ValueError("Choose one or two points, one allocation pool and up to eight results.")
    s, roots, report = dual.prepare(path, skill, **options)
    cost = count*refund_gold
    report.update(mode=mode, count=count, gold=cost, gold_budget=gold, metric=metric,
                  refund_gold=refund_gold, candidates=0, verified=0, results=[])
    if cost>gold:
        return dict(report,reason="budget")
    nodes, groups, args, removable, available = topology(s, roots[0])
    report["allocations"] = {k:len(v) for k,v in groups.items()}
    routes = []
    for pair in exchanges(*args,mode,removable,available,count):
        routes.append(pair)
        if len(routes)>300000:
            raise ValueError("Too many combinations. Select one point or a dedicated pool.")
    report["candidates"] = len(routes)
    if not routes:
        return dict(report,reason="no_route")

    # Rank by the sum of marginal effects. Only the exact reloads below become results.
    probes = sorted({((i,),()) for d,_ in routes for i in d} |
                    {((),(i,)) for _,a in routes for i in a})
    if len(probes)>500:
        raise ValueError("Probe budget exceeded. Select one point.")
    base = dual.run(roots,skill,[dict(drop=d,add=a) for d,a in probes])
    if not all(confirmed(row,groups) and math.isclose(row["probeBase"],row["TotalDPS"],rel_tol=1e-6)
               for row in base):
        raise ValueError("PoB allocation or baseline mismatch.")
    report["base"] = list(map(dual.summary,base))
    focus = [0,1] if mode=="common" else [int(mode)-1]
    key = dual.METRICS[metric]
    if any(key not in base[i] or (metric=="poison" and base[i][key]<=0) for i in focus):
        raise ValueError("Selected metric is unavailable for this skill and allocation pool.")
    def score(values):
        return sum((values[i]-base[i][key])/max(1,abs(base[i][key])) for i in focus)
    scores = {p:score([row["probes"][j][metric] for row in base]) for j,p in enumerate(probes)}
    def priority(pair):
        drop, add = pair
        return -sum(scores[(i,),()] for i in drop)-sum(scores[(),(i,)] for i in add)
    # Keep multiple destinations on ties instead of replaying identical stats eight times.
    ordered = sorted(routes,key=priority)
    shortlist = []
    stats = set()
    for pair in ordered:
        signature = tuple(tuple(tuple(nodes[i]["stats"]) for i in part) for part in pair)
        if signature not in stats:
            shortlist.append(pair)
            stats.add(signature)
        if len(shortlist)==8:
            break
    if len(shortlist)<8:
        shortlist.extend([pair for pair in ordered if pair not in shortlist][:8-len(shortlist)])
    jobs, expected = [], []
    for drop,add in shortlist:
        for root in dual.copies(roots):
            expected.append(patch(root,groups,mode,drop,add))
            jobs.append(root)
    exact = dual.run(jobs,skill,[])
    report.update(probes=len(probes), exhaustive=len(routes)==len(shortlist), rejected=0)
    def describe(ids):
        return [dict(id=i,name=nodes[i]["name"],stats=nodes[i]["stats"]) for i in ids]
    for j,(drop,add) in enumerate(shortlist):
        pair = exact[2*j:2*j+2]
        if not all(confirmed(row,expected[2*j+i]) for i,row in enumerate(pair)):
            report["rejected"]+=1
            continue
        report["verified"]+=1
        sets = dual.compare(base,pair)
        gain = score([r.get(key,0) for r in pair])
        report["results"].append(dict(drop=describe(drop),add=describe(add),sets=sets,
            status=dual.status(sets),improves=gain>1e-8,score=round(gain/len(focus)*100,5)))
    report["results"].sort(key=lambda row:(row["status"]=="blocked",-row["score"]))
    report["results"] = report["results"][:limit]
    return report
