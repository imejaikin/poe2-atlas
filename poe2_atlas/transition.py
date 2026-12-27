"""One safe next action from a structural target. Re-evaluate after each change."""
from graphlib import TopologicalSorter, CycleError
from decimal import Decimal

RESOURCES = {"level", "str", "dex", "int", "spirit"}


def validate(rows):
    graph = {}
    for i,rule in enumerate(rows):
        key = rule.get("id",str(i+1))
        deps = rule.get("after",[])
        if (not isinstance(key,str) or not key.isidentifier() and "id" in rule
                or len(key)>40 or key in graph or not isinstance(deps,list) or len(deps)>40
                or not all(isinstance(d,str) for d in deps)):
            raise ValueError("Use unique step identifiers and a list of prerequisite ids.")
        graph[key] = deps
        floor = rule.get("minimum",{})
        if not isinstance(floor,dict) or floor.keys()-RESOURCES or any(
                type(v)!=int or not 0<=v<=100000 for v in floor.values()):
            raise ValueError("Invalid intermediate requirements.")
    if any(d not in graph for deps in graph.values() for d in deps):
        raise ValueError("Unknown step dependency.")
    try:
        tuple(TopologicalSorter(graph).static_order())
    except CycleError:
        raise ValueError("Circular step dependency.") from None


def route(save, steps, nodes, expected_nodes, patch_match, same, budget):
    resources = dict(save.get("attributes",{}),level=save.get("level"),
                     spirit=save.get("pob_stats",{}).get("SpiritUnreserved"))
    gates = []
    if not same:
        gates.append("ascendancy")
    if patch_match is not True:
        gates.append("patch" if patch_match is None else "patch_mismatch")
    if expected_nodes and not nodes:
        gates.append("tree")
    if any(n["add"] for n in nodes.values()):
        gates.append("passives")
    if resources["spirit"] is not None and resources["spirit"]<0:
        gates.append("spirit")
    if save.get("gear") and any(
            "Weapon 1"+(" Swap" if n=="2" else "") not in save["gear"]
            for row in steps if row["role"]=="required" and row["kind"]=="skill"
            for n in row.get("sets","1")):
        gates.append("weapons")
    if save["warnings"]:
        gates.append("import")
    indexed = {r.get("id",str(i+1)):r for i,r in enumerate(steps)}
    done = set()
    order = tuple(TopologicalSorter({k:r.get("after",[]) for k,r in indexed.items()}).static_order())
    for key in order:
        row = indexed[key]
        options = [row] + ([row["alternative"]] if "alternative" in row else [])
        # Prefer an equipped substitute, then the least expensive known option.
        choice = min(options,key=lambda o:(not o["matched"],o.get("price",float("inf"))))
        price = 0 if choice["matched"] else choice.get("price")
        needs = [indexed[d]["name"] for d in row.get("after",[]) if d not in done]
        deficits = {k:dict(have=resources.get(k),need=v) for k,v in row.get("minimum",{}).items()
                    if resources.get(k) is None or resources[k]<v}
        state = "ready"
        if needs:
            state = "waiting"
        elif deficits:
            state = "requirements"
        elif choice["matched"]:
            state = "present"
            done.add(key)
        elif price is None:
            state = "price"
        elif price and budget is None:
            state = "budget"
        elif budget is not None and price>budget:
            state = "over_budget"
        row["next"] = dict(state=state,choice=choice["name"],price=price,needs=needs,deficits=deficits)
    required = {k for k,r in indexed.items() if r["role"]=="required"}
    for k in reversed(order):
        if k in required:
            required.update(indexed[k].get("after",[]))
    core = [indexed[k]["next"] for k in order if k in required]
    missing = [n for n in core if n["state"]!="present"]
    known = sum((Decimal(str(n["price"])) for n in missing if n["price"] is not None),Decimal(0))
    if missing:
        gates.append("core")
    if budget is not None and known>Decimal(str(budget)):
        gates.append("cost")
    candidates = [r["next"] for k,r in indexed.items()
                  if (k in required or not missing) and r["next"]["state"]!="present"]
    ready = [n for n in candidates if n["state"]=="ready"]
    first = min(ready,key=lambda n:n["price"],default=None)
    if not same or patch_match is False:
        first = None
    review = next((n for n in candidates if n["state"]!="waiting"),None)
    return dict(gates=gates,first=first,review=review if not first else None,
                remaining=len(missing),resources=resources,known=float(known),
                unpriced=sum(n["price"] is None for n in missing),
                status="incomplete" if missing or not same or "passives" in gates else
                       "review" if gates else "matched")
