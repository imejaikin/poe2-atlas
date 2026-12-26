"""Bounded search over user-supplied changes. No trade or save mutations."""
from copy import deepcopy
from contextlib import closing
from itertools import combinations
import math

from . import builds, engine, knowledge, rag


def dominates(a, b):
    """Use separate defences instead of treating life + ES as an EHP model."""
    directions = {"dps":1, "life":1, "es":1, "chaos":-1, "gold":-1, "mana":-1, "points":-1}
    if "evasion" in a and "evasion" in b:
        directions["evasion"] = 1
    diff = [(a[k] - b[k]) * sign for k, sign in directions.items()]
    return min(diff) >= 0 and max(diff) > 0


def frontier(rows):
    return sorted([row for row in rows if not any(dominates(x,row) for x in rows)],
                  key=lambda r: (-r["dps"], r["chaos"], r["gold"]))


def replay(rows, width):
    """Replay the same scored candidates to compare search policies."""
    beam = [()]
    best = None
    visited = 0
    if width is None:
        best = min(rows, key=lambda r: (-r["dps"],r["chaos"],r["gold"]), default=None)
        return {"visited":len(rows), "best":best["changes"] if best else None,
                "dps":best["dps"] if best else None}
    for _ in range(max((len(row["changes"]) for row in rows), default=0)):
        choices = [r for r in rows if any(len(r["changes"]) == len(p)+1 and
                   set(p).issubset(r["changes"]) for p in beam)]
        visited += len(choices)
        if not choices:
            break
        choices.sort(key=lambda r: (-r["dps"], r["chaos"], r["gold"]))
        if best is None or choices[0]["dps"] > best["dps"]:
            best = choices[0]
        beam = [r["changes"] for r in choices[:width]]
    return {"visited":visited, "best":best["changes"] if best else None,
            "dps":best["dps"] if best else None}


def constraints(row, life, resist, spirit):
    checks = {"Life":life, "SpiritUnreserved":spirit, "FireResist":resist,
              "ColdResist":resist, "LightningResist":resist}
    failures = []
    for key, floor in checks.items():
        if key not in row or not math.isfinite(row[key]) or row[key] < floor:
            failures.append(key)
    for attr in ("Str","Dex","Int"):
        req = "Req"+attr
        if attr not in row or req not in row or not math.isfinite(row[attr]-row[req]) or row[attr] < row[req]:
            failures.append(attr)
    return failures


def check_categories(names, categories):
    seen = set()
    unknown = []
    for name in names:
        category = categories.get(name)
        if not category:
            unknown.append(name)
        elif category in seen:
            raise ValueError("Duplicate support category: " + category)
        else:
            seen.add(category)
    return sorted(unknown)


def shortlist(row, points, count, focus="balanced", exclude=()):
    """Round-robin endpoints across objectives before exact subset search."""
    pool = {}
    for c in row["tree"]["candidates"]:
        path = c["path"]
        if (0 < len(path) <= points and path[-1] == c["node"]
                and len(set(path)) == len(path) and c["node"] not in exclude):
            pool[c["node"]] = c
    metrics = {"dps":"TotalDPS", "life":"Life", "es":"EnergyShield", "evasion":"Evasion"}
    order = list(metrics) if focus == "balanced" else [focus]
    queues = []
    for metric in order:
        baseline = row.get(metrics[metric])
        if baseline is None:
            continue
        choices = [c for c in pool.values() if c.get(metric,0) > baseline + 1e-5]
        choices.sort(key=lambda c:(-c[metric],len(c["path"]),c["node"]))
        queues.append((metric, choices))
    chosen = {}
    while len(chosen) < count:
        before = len(chosen)
        for metric, choices in queues:
            for c in choices:
                if c["node"] not in chosen:
                    chosen[c["node"]] = dict(node=c["node"], name=c["name"], path=c["path"],
                                              focus=metric, stats=c.get("stats",[]))
                    break
            if len(chosen) == count:
                break
        if before == len(chosen):
            break
    return list(chosen.values())


def merge_paths(paths, points):
    """Deduplicate shared travel nodes while retaining a valid allocation order."""
    route = list(dict.fromkeys(n for path in paths for n in path))
    if len(route) > points:
        raise ValueError("point_budget")
    return route


def batches(jobs):
    rows = []
    for i in range(0,len(jobs),12):
        rows.extend(engine.calculate(jobs[i:i+12]))
    return rows


def optimize(path, skill, weapon_set, changes, budget, gold, min_life=1,
             min_resist=0, min_spirit=0, points=0, auto_paths=0, focus="balanced", **options):
    if (not 1 <= len(changes)+auto_paths <= 6 or not math.isfinite(budget)
            or not 0 <= auto_paths <= 4 or len(changes)>4):
        raise ValueError("Choose 1–6 candidates including up to four input changes and four paths.")
    if auto_paths and not points:
        raise ValueError("Automatic selection requires a positive point budget.")
    if focus not in ("balanced","dps","life","es","evasion"):
        raise ValueError("Invalid path focus.")
    changes = list(changes)
    snapshot, xml = engine.load(path)
    if snapshot["demo"]:
        raise ValueError("Use your own saved build for simulations.")
    base = engine.scenario(xml,skill,weapon_set,**options)
    _, group = engine.skill_group(base,skill)
    active = {g.get("nameSpec","") for g in group.findall("Gem")[1:] if g.get("enabled") != "false"}
    inputs = []
    for change in changes:
        if not isinstance(change,dict):
            raise ValueError("Each change must be an object.")
        keys = set(change)
        if keys not in ({"slot","item","chaos","gold"},{"replace_support","with_support","chaos","gold"},
                        {"passive_node","chaos","gold"}):
            raise ValueError("Use an item, support swap or passive node with chaos and gold.")
        if (type(change["chaos"]) not in (int,float) or not 0 <= change["chaos"] <= 1e9
            or type(change["gold"]) is not int or not 0 <= change["gold"] <= 10**12):
            raise ValueError("Invalid change cost.")
        if "passive_node" in change:
            if not points or type(change["passive_node"]) is not int or not 1 <= change["passive_node"] <= 65535:
                raise ValueError("Provide a passive node ID and a positive points budget.")
            inputs.append(("tree",change["passive_node"]))
            continue
        if any(not isinstance(change[k],str) or not 0 < len(change[k]) <= (5000 if k=="item" else 180)
               for k in keys - {"chaos","gold"}):
            raise ValueError("Invalid change text.")
        if "slot" in change:
            if change["slot"] not in engine.SLOTS:
                raise ValueError("Unknown slot.")
            inputs.append(("slot", change["slot"]))
        else:
            if change["replace_support"] not in active:
                raise ValueError("Original support missing in the selected skill.")
            check = rag.support_check(group.find("Gem").get("nameSpec"), change["with_support"])
            if check["compatible"] is not True:
                raise ValueError("No verified compatibility for " + change["with_support"])
            inputs.append(("gem", change["replace_support"]))

    routes, categories = {}, {}
    selected, scanned = [], 0
    if auto_paths or any(kind=="tree" for kind,_ in inputs):
        reference = engine.calculate([base],points)[0]
        engine.validate(reference,base,skill,weapon_set,options.get("ambush"))
        if not math.isclose(reference["tree"]["baseline"],reference["TotalDPS"],rel_tol=1e-6):
            raise ValueError("PoB passive baseline mismatch.")
        scanned = len(reference["tree"]["candidates"])
        selected = shortlist(reference,points,auto_paths,focus,{v for k,v in inputs if k=="tree"})
        if not selected and not changes:
            raise ValueError("No path improved the selected metrics. Change focus or point limit.")
        for choice in selected:
            choice["id"] = len(changes)+1
            changes.append(dict(passive_node=choice["node"],chaos=0,gold=0))
            inputs.append(("tree",choice["node"]))
        routes = {c["node"]:c["path"] for c in reference["tree"]["candidates"]
                  if 0 < len(c["path"]) <= points and c["path"][-1] == c["node"]}
    if any(kind=="gem" for kind,_ in inputs):
        with closing(knowledge.open_db()) as db:
            categories = rag.categories(db)
    jobs, metadata, rejected = [base], [([],0,0,{},set(),[],[])], []
    seen = set()
    for count in range(1,len(changes)+1):
        for ids in combinations(range(len(changes)),count):
            labels = [i+1 for i in ids]
            price = math.fsum(changes[i]["chaos"] for i in ids)
            fee = sum(changes[i]["gold"] for i in ids)
            if fee > gold or price > budget + 1e-9:
                rejected.append({"changes":labels,"reason":"budget"})
                continue
            if len({inputs[i] for i in ids}) < count:
                rejected.append({"changes":labels,"reason":"same_slot"})
                continue
            try:
                tree_ids = [inputs[i][1] for i in ids if inputs[i][0]=="tree"]
                if any(node not in routes for node in tree_ids):
                    raise ValueError("No verified shared path within the points budget.")
                route = merge_paths([routes[node] for node in tree_ids],points)
                key = (tuple(i for i in ids if inputs[i][0]!="tree"),frozenset(route),price,fee)
                if key in seen:
                    raise ValueError("duplicate_route")
                seen.add(key)
                test, gear, gems, unknown = deepcopy(base), {}, set(), []
                if route:
                    tree = test.find("Tree")
                    spec = tree.findall("Spec")[int(tree.get("activeSpec","1"))-1]
                    spec.set("nodes", ",".join([spec.get("nodes",""),*map(str,route)]).strip(","))
                for i in ids:
                    change = changes[i]
                    if "passive_node" in change:
                        continue
                    if "slot" in change:
                        slot = change["slot"]
                        gear[slot] = engine.swap_item(test,weapon_set,slot,change["item"])
                    else:
                        new = change["with_support"]
                        engine.swap_support(test,skill,change["replace_support"],new)
                        gems.add(new)
                if gems:
                    _, updated = engine.skill_group(test,skill)
                    names = [g.get("nameSpec","") for g in updated.findall("Gem")[1:]
                             if g.get("enabled")!="false"]
                    unknown = check_categories(names,categories)
            except ValueError as exc:
                rejected.append({"changes":labels,"reason":str(exc)})
                continue
            jobs.append(test)
            metadata.append((labels,price,fee,gear,gems,route,unknown))

    rows = batches(jobs)
    if builds.digest(path) != snapshot["signature"]:
        raise ValueError("The XML changed during the search.")
    viable = []
    for root, row, (ids,price,fee,gear,gems,route,unknown) in zip(jobs,rows,metadata,strict=True):
        engine.validate(row,root,skill,weapon_set,options.get("ambush"))
        if (not set(route) <= set(row.get("sharedNodes",[]))
                or any(row.get("equipment",{}).get(k)!=v for k,v in gear.items())
                or not gems <= set(row.get("supports",[]))):
            rejected.append({"changes":ids,"reason":"PoB could not confirm the changes"})
            continue
        invalid = constraints(row,min_life,min_resist,min_spirit)
        if invalid:
            rejected.append({"changes":ids,"reason":"constraints","failed":invalid})
            continue
        viable.append(dict(call_id=row.get("call_id"),changes=ids, chaos=price, gold=fee, dps=row["TotalDPS"], life=row["Life"],
                           evasion=row.get("Evasion",0), points=len(route),path=route,unknown_categories=unknown,
                           es=row.get("EnergyShield",0), mana=row.get("ManaCost",0),
                           spirit=row["SpiritUnreserved"], delta=engine.delta(rows[0],row),
                           unparsed={slot:engine.unparsed(row,slot) for slot in gear if engine.unparsed(row,slot)}))
    alternatives = [r for r in viable if r["changes"]]
    return dict(snapshot=snapshot["signature"],base_call_id=rows[0].get("call_id"),saved=snapshot["saved"], warnings=snapshot["warnings"], skill=skill, weapon_set=weapon_set,
                status="no_feasible_scenario" if not viable else (
                    "review_warnings" if snapshot["warnings"] or any(r.get("unparsed") for r in rows)
                    or any(v["unknown_categories"] for v in viable) else "calculated"),
                options=options, feasible=len(viable),
                labels=[(c.get("slot") or c.get("with_support") or
                         next((s["name"] for s in selected if s["id"]==i),str(c.get("passive_node"))))
                        for i,c in enumerate(changes,1)],
                auto=selected, scanned=scanned, combinations=2**len(changes),
                scenarios=[{k:r[k] for k in ("call_id","changes","dps","life","es","evasion","chaos","gold","mana","points","path")} for r in viable],
                checked=len(rows), base_dps=rows[0]["TotalDPS"], unparsed=rows[0].get("unparsed"),
                frontier=frontier(viable), rejected=rejected,
                strategies={"greedy":replay(alternatives,1), "beam_2":replay(alternatives,2),
                            "exhaustive":replay(alternatives,None)},
                scope="Exact subsets of shortlisted inputs only. Automatic paths start from shared nodes on the original build. Costs are supplied. No purchases. IDs are one-based. Empty IDs mean unchanged. Strategies replay feasible subsets. Check warnings and gem restrictions.")
