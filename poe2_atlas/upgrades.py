"""Bounded exhaustive planning over user-entered swaps and two PoB scenarios."""
from contextlib import closing
from copy import deepcopy
from itertools import permutations

from . import builds, dual, engine, knowledge, optimizer, parser, proofs, rag

LANES = ("clear","boss")
SCOPE = ("Normal enemy TotalDPS is a proxy for clear. Boss damage is one selected component. "
         "Defence is the lower of two readings. Prices are manual. Review import issues in game.")


def cents(value):
    if not proofs.numeric(value) or not 0 <= value <= 1e9 or round(value, 2) != value:
        raise ValueError("Use a nonnegative chaos amount with up to two decimals.")
    return round(value * 100)


def routes(states, count, budget, gold, boss_metric, defence_metric):
    """Enumerate all valid prefixes including doing nothing. Block unreachable subsets."""
    def scores(i):
        a,b = (states[str(i)][lane]["values"] for lane in LANES)
        return {"clear":a["TotalDPS"], "boss":b.get(boss_metric,0),
                "defence":min(a[defence_metric],b[defence_metric])}

    paths = {(0,)}
    for order in permutations(range(count)):
        path = (0,)
        for index in order:
            mask = path[-1] | (1 << index)
            if str(mask) not in states or states[str(mask)]["blocked"]:
                break
            path += (mask,)
            paths.add(path)
    values = {i:scores(i) for path in paths for i in path}
    result = []
    for goal in ("clear","boss","defence"):
        def rank(path):
            end = states[str(path[-1])]
            return (-values[path[-1]][goal],end["cost"],end["gold"],len(path),
                    tuple(-values[i][goal] for i in path),path)
        for tier,cap in (("lower",budget//2),("current",budget),("higher",budget*2)):
            pool = [p for p in paths if states[str(p[-1])]["cost"] <= cap
                    and states[str(p[-1])]["gold"] <= gold]
            best = min(pool, key=rank)
            result.append(dict(goal=goal,tier=tier,budget=cap/100,gold=gold,path=list(best),
                               metric={"clear":"TotalDPS","boss":boss_metric,"defence":defence_metric}[goal]))
    return result, len(paths)


def candidate(xml, change, skills, level):
    price = cents(change["chaos"])
    fee = change["gold"]
    if type(fee) is not int or not 0 <= fee <= 10**12:
        raise ValueError("Invalid gold fee.")
    keys = change.keys() - {"chaos","gold"}
    test = deepcopy(xml)
    note = None
    if keys == {"slot","item"}:
        slot,raw = change["slot"],change["item"]
        info = parser.parse_item(raw)
        if slot not in engine.SLOTS or info.get("slot_type") != parser.slot_family(slot):
            raise ValueError("Use an English item with a matching Item Class.")
        req = info["requirements"]
        if req.get("level",0) > level:
            raise ValueError("The item requires a higher level.")
        if info["unparsed_requirements"] or req.get("class") or not req.get("level"):
            note = "Check item requirements"
        name = engine.swap_item(test,next(iter(skills.values())),slot,raw)
        label, key = slot+" · "+name, (slot,)
    elif keys == {"skill","replace_support","with_support"}:
        skill,old,new = change["skill"],change["replace_support"],change["with_support"]
        if skill not in skills or rag.support_check(skill,new).get("compatible") is not True:
            raise ValueError("Choose a confirmed support for one of the selected skills.")
        engine.swap_support(test,skill,old,new)
        label, key = skill+" · "+old+" → "+new, (skill,old.casefold())
    else:
        raise ValueError("Supply a slot and item, or a skill with original and replacement supports.")
    return dict(label=label,key=key,cost=price,gold=fee,note=note)


def apply(xml, changes, skills, categories):
    variant = deepcopy(xml)
    gear, supports, notes = {}, {}, []
    for c in changes:
        if "slot" in c:
            gear[c["slot"]] = engine.swap_item(variant,next(iter(skills.values())),c["slot"],c["item"])
        else:
            engine.swap_support(variant,c["skill"],c["replace_support"],c["with_support"])
            supports.setdefault(c["skill"],[]).append(c["with_support"])
    for skill in supports:
        _,group = engine.skill_group(variant,skill)
        names = [g.get("nameSpec","") for g in group.findall("Gem")[1:] if g.get("enabled")!="false"]
        for name in optimizer.check_categories(names,categories):
            notes.append("Unknown category · "+name)
    return variant,gear,supports,notes


def plan(path, clear_skill, boss_skill, changes, budget, gold, clear_set=1, boss_set=1,
         boss_metric="TotalDPS", defence_metric="Life", min_life=1, min_resist=-200,
         disable_blind=False, strict=False, snapshot=None):
    cap = cents(budget)
    source,xml = engine.load(path)
    if source["demo"] or (snapshot is not None and snapshot != source["signature"]):
        raise ValueError("Use the current personal snapshot.")
    if not 1 <= len(changes) <= 4:
        raise ValueError("Choose 1–4 changes.")
    if clear_set != boss_set and any(c.get("slot","").startswith("Weapon") for c in changes):
        raise ValueError("Compare weapons on a single set.")
    if not source.get("level"):
        raise ValueError("Missing character level.")
    profiles = ((clear_skill,clear_set,"None"),(boss_skill,boss_set,"Boss"))
    skills = {skill:n for skill,n,_ in profiles}
    if disable_blind:
        engine.config(xml,"conditionEnemyBlinded","boolean","false")
    conditions = [v.get("name") for v in engine.active(xml,"Config","ConfigSet").findall("Input")
                  if v.get("boolean")=="true" and v.get("name","").startswith("condition")]
    for skill,n,_ in profiles:
        if engine.get_slot(xml,"Weapon 1",n).get("itemId") in (None,"","0"):
            raise ValueError("Missing weapon. No automatic sharing between sets.")
        if engine.skill_group(xml,skill)[1].find("Gem").get("nameSpec") != skill:
            raise ValueError("Use exact skill names.")
    entries = [candidate(xml,c,skills,source["level"]) for c in changes]
    categories = {}
    if any("skill" in c for c in changes):
        with closing(knowledge.open_db()) as db:
            categories = rag.categories(db)
    jobs, metadata, rejected = [],[],[]
    for mask in range(1 << len(entries)):
        ids = [i for i in range(len(entries)) if mask & (1 << i)]
        picked = [entries[i] for i in ids]
        if len({c["key"] for c in picked}) < len(ids):
            rejected.append(dict(mask=mask,reason="Conflicting replacements"))
            continue
        try:
            variant,gear,gems,notes = apply(xml,[changes[i] for i in ids],skills,categories)
        except ValueError as exc:
            rejected.append(dict(mask=mask,reason=str(exc)))
            continue
        notes.extend(c["note"] for c in picked if c["note"])
        metadata.append((mask,picked,gear,gems,notes))
        for skill,n,enemy in profiles:
            jobs.append(engine.scenario(variant,skill,n,enemy=enemy))
    rows = optimizer.batches(jobs)
    if len(rows) != len(jobs) or builds.digest(path) != source["signature"]:
        raise ValueError("Incomplete batch or modified XML. Re-run the plan.")
    states = {}
    for i,(mask,picked,gear,gems,notes) in enumerate(metadata):
        state = dict(cost=sum(c["cost"] for c in picked),gold=sum(c["gold"] for c in picked),
                     blocked=[],review=notes)
        pair = rows[2*i:2*i+2]
        for j,(skill,n,enemy) in enumerate(profiles):
            row,job = pair[j],jobs[2*i+j]
            engine.validate(row,job,skill,n,False)
            if row.get("enemy") != enemy or row.get("group") != engine.skill_group(job,skill)[0]:
                raise ValueError("PoB selected a different enemy or group.")
            proof = state[LANES[j]] = proofs.receipt(row)
            if any(row.get(k) != rows[j].get(k) for k in ("version","part","partIndex")):
                raise ValueError("Inconsistent skill parts or PoB versions.")
            if defence_metric not in proof["values"] or (j and boss_metric not in proof["values"]):
                if not mask:
                    raise ValueError("Selected metric is missing in PoB.")
                state["blocked"].append("Missing metric")
            for slot,name in gear.items():
                if row.get("equipment",{}).get(slot) != name:
                    state["blocked"].append("Unconfirmed slot · "+slot)
            for name in gems.get(skill,[]):
                if name not in row.get("supports",[]):
                    state["blocked"].append("Inactive support · "+name)
            state["review"].extend(proof["issues"])
            if row.get("unparsed"):
                state["review"].append("Unparsed modifiers")
            state["blocked"].extend(k for k in optimizer.constraints(row,min_life,min_resist,0)
                                    if k in ("Life","FireResist","ColdResist","LightningResist"))
        for check in dual.compare(rows[:2],pair):
            state["blocked"].extend(check["worsened"])
        state["review"] = sorted(set(state["review"]))
        if strict and (state["review"] or source["warnings"]):
            state["blocked"].append("Review required")
        state["blocked"] = sorted(set(state["blocked"]))
        states[str(mask)] = state
    choices, checked = routes(states,len(entries),cap,gold,boss_metric,defence_metric)
    review = source["warnings"] or any(s["review"] for s in states.values())
    from . import decisions
    check = decisions.crosscheck(states,entries,choices,cap,gold,boss_metric,defence_metric)
    report = dict(route_check=check,snapshot=source["signature"],saved=source["saved"],status="review" if review else "calculated",
                warnings=source["warnings"],conditions=conditions,disable_blind=disable_blind,scope=SCOPE,
                changes=entries,states=states,routes=choices,paths_checked=checked,calls=len(rows),rejected=rejected)
    report["answers"] = decisions.summarize(report)
    return report


def example():
    """Synthetic inputs for the public UI, ranked by the same prefix solver."""
    changes = [dict(label=name,cost=cost,gold=fee) for name,cost,fee in (
        ("Boots · Gale Road",100,80),("Ring 1 · Ice Loop",200,150),("Gloves · Raven Hand",300,220))]
    states = {}
    for i in range(8):
        picked = [c for j,c in enumerate(changes) if i & (1<<j)]
        boots,ring,gloves = (int(bool(i & bit)) for bit in (1,2,4))
        state = dict(cost=sum(c["cost"] for c in picked),gold=sum(c["gold"] for c in picked),
                     blocked=["Dex"] if gloves and not boots else [],review=[])
        for lane,skill,dps in (("clear","Blade of Night",3200+250*ring+640*gloves),
                               ("boss","Ethereal Knives",2100+400*ring+130*gloves)):
            state[lane] = dict(skill=skill,part="Example",set=1 if lane=="clear" else 2,
                               enemy="None" if lane=="clear" else "Boss",call_id=f"example-{lane}-{i}",
                               values=dict(TotalDPS=dps,Life=1340+110*boots+45*ring))
        states[str(i)] = state
    choices, checked = routes(states,3,400,500,"TotalDPS","Life")
    return dict(demo=True,status="example",changes=changes,states=states,routes=choices,
                paths_checked=checked, rejected=[], warnings=[], conditions=[],calls=0)
