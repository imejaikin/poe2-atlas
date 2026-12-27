"""Compare a saved character with a versioned, explicitly scoped target."""
import argparse
import json
from pathlib import Path
import re

from . import builds, catalog, parser, transition

KEYS = ("kingpin", "waggle", "assassin")
PATCH = r"\d{1,2}\.\d{1,2}(?:\.\d{1,3}[a-z]?)?"
MAX_INPUT = 24000


def presets():
    sources = json.loads(catalog.GUIDES.read_text("utf8"))
    by_url = {g["url"].rsplit("/", 1)[-1]: g for g in sources}
    def skill(name, *supports, sets="1"):
        return dict(kind="skill", name=name, supports=list(supports), sets=sets)

    def plan(slug, core, upgrades):
        src = by_url[slug]
        checks = {
            "infinite-eclipse-blade-of-night-speedfarmer":["Shroud → Eclipse → Blade of Night", "Winter's Bite → Freeze → Impale"],
            "waggle-whirling-blades-infiltrator":["Whirling Blades + Ricochet II", "Eclipse → Blade of Night"],
            "scorpius-shadow-league-starter":["Shroud → Eclipse", "Ethereal Knives + Viper Strike"],
        }
        return dict(activation=checks[slug],name=src["name"], patch=src["patch"], ascendancy=src["ascendancy"],
                    source=src["url"], required=core, optional=upgrades)

    # Roles describe Atlas's interpretation of one route, not every guide variant.
    return {
        "kingpin": plan("infinite-eclipse-blade-of-night-speedfarmer",
            [dict(skill("Shroud"), id="shroud"), dict(skill("Eclipse"),after=["shroud"]),
             dict(kind="item", name="Winter's Bite", sets="1",id="blade"),
             dict(skill("Blade of Night"), after=["blade"])],
            [dict(kind="item", name="The Coming Calamity"), skill("Herald of Ice"),
             skill("Shadow Assault", sets="2")]),
        "waggle": plan("waggle-whirling-blades-infiltrator",
            [skill("Whirling Blades", "Ricochet II"), skill("Eclipse"),
             dict(kind="base", name="Storm Dagger", sets="1",
                  alternative=dict(kind="base", name="Charged Dirk", sets="1")), skill("Blade of Night")],
            [skill("Shroud", "Conceal"), skill("Eclipse", "Glorious Carnage", "Rapid Casting II"),
             dict(kind="item", name="Belmund's Bane", sets="1",
                  alternative=dict(kind="base", name="Storm Dagger", sets="1", count=2))]),
        "assassin": plan("scorpius-shadow-league-starter",
            [skill("Shroud"), skill("Eclipse"), skill("Ethereal Knives"), skill("Viper Strike")],
            [skill("Bloodstalker"), skill("Blade of Night")]),
    }


def _label(value):
    if not isinstance(value, str) or not 1 <= len(value.strip()) <= 96 or not value.isprintable():
        raise ValueError("Expected a short nonempty label.")
    return value.strip()


def _rule(row, alt=False):
    keys = {"kind","name","sets","price","slot","supports","count"}
    if not alt:
        keys.update(("alternative","after","id","minimum"))
    if not isinstance(row, dict) or row.keys()-keys or row.get("kind") not in ("item","base","skill"):
        raise ValueError("Invalid target entry.")
    _label(row.get("name"))
    if row.get("sets","1") not in ("1","2","12") or ("price" in row and
            (type(row["price"]) not in (int,float) or not 0 <= row["price"] <= 1e9)):
        raise ValueError("Use sets 1, 2 or 12 and non-negative chaos prices.")
    if "slot" in row:
        _label(row["slot"])
    gems = row.get("supports", [])
    if not isinstance(gems, list) or len(gems)>6:
        raise ValueError("Invalid supports.")
    for name in gems:
        _label(name)
    if len(set(map(str.casefold,gems)))!=len(gems):
        raise ValueError("Duplicate support.")
    count = row.get("count",1)
    if type(count)!=int or count not in (1,2) or (row["kind"]=="skill" and (count!=1 or "slot" in row)) or (
            row["kind"]!="skill" and "supports" in row):
        raise ValueError("Invalid count, slot or support list.")
    if "alternative" in row:
        other = row["alternative"]
        _rule(other, True)
        if other.get("sets","1")!=row.get("sets","1") or (other["kind"]=="skill")!=(row["kind"]=="skill"):
            raise ValueError("Alternative must cover the same weapon sets and role.")


def target(key):
    if key in KEYS:
        return presets()[key]
    if not isinstance(key,str) or len(key)>MAX_INPUT:
        raise ValueError("Use a named plan or a compact JSON target.")
    try:
        g = json.loads(key)
    except (ValueError, RecursionError):
        raise ValueError("Unknown plan or invalid JSON.") from None
    if not isinstance(g,dict) or g.keys()-{"name","patch","ascendancy","required","optional","nodes","tree","activation"}:
        raise ValueError("Unexpected target fields. URL and file imports are disabled.")
    _label(g.get("name"))
    _label(g.get("ascendancy"))
    if not re.fullmatch(PATCH,_label(g.get("patch"))) or g["patch"]!=g["patch"].strip():
        raise ValueError("A numeric patch is required.")
    checks = g.get("activation",[])
    if not isinstance(checks,list) or len(checks)>8:
        raise ValueError("Supply up to eight manual activation checks.")
    for check in checks:
        _label(check)
    g.setdefault("optional",[])
    for role in ("required","optional"):
        rows = g.get(role)
        if not isinstance(rows,list) or len(rows)>40 or (role=="required" and not rows):
            raise ValueError("Supply 1–40 required and 0–40 optional entries.")
        for row in rows:
            _rule(row)
    transition.validate(g["required"]+g["optional"])
    if "tree" in g and not re.fullmatch(r"\d{1,2}_\d{1,2}(?:_\d{1,3})?",_label(g["tree"])):
        raise ValueError("Invalid tree revision.")
    nodes = g.get("nodes",{})
    if not isinstance(nodes,dict) or nodes.keys()-{"common","1","2"} or any(
            not isinstance(ids,list) or len(ids)>220 or any(type(i)!=int or i<0 for i in ids)
            for ids in nodes.values()):
        raise ValueError("Invalid node groups.")
    return g


def snapshot(path):
    if path == builds.DEMO:
        from .character import example
        c = example()
        return dict(saved=None, demo=True, tree="sample", ascendancy=c["ascendancy"],
                    equipment=c["gear"], groups=c["skills"], warnings=[], nodes={},
                    level=c["level"],attributes=c["attrs"],pob_stats=c["stats"])
    s = builds.read_build(path)
    s["equipment"] = {slot:parser.parse_item(raw) for slot,raw in s["items"].items()}
    s["groups"] = [dict(name=name, sets=list(sets), supports=[a.split("@")[0] for a in gems])
                   for name,groups in s["links"].items() for sets,_,_,*gems in groups if sets]
    return s


def _check(s, row):
    missing = {}
    name = row["name"].strip().casefold()
    for n in row.get("sets","1"):
        if row["kind"]=="skill":
            links = [g for g in s["groups"] if n in g["sets"] and g["name"].casefold()==name]
            gaps = [[x for x in row.get("supports",[]) if x.strip().casefold() not in
                     {v.casefold() for v in group["supports"]}] for group in links]
            need = min(gaps,key=len) if gaps else [row["name"], *row.get("supports",[])]
        else:
            field = "base" if row["kind"]=="base" else "name"
            found = sum(1 for slot,item in s["equipment"].items()
                        if (not slot.startswith("Weapon") or slot.endswith(" Swap")== (n=="2"))
                        and ("slot" not in row or slot.removesuffix(" Swap")==row["slot"])
                        and (item.get(field) or "").casefold()==name)
            need = [row["name"]]*max(0,row.get("count",1)-found)
        if need:
            missing[n] = need
    return dict(row, missing=missing, matched=not missing)


def compare(path, guide="kingpin", patch=None, budget=None):
    g = target(guide)
    s = snapshot(path)
    if patch is not None and not re.fullmatch(PATCH,patch):
        raise ValueError("Use a numeric game patch.")
    # A PoB tree revision is not a game patch.
    compatible = None if not patch else patch==g["patch"] or patch.startswith(g["patch"]+".")
    same = s["ascendancy"]==g["ascendancy"]
    steps, cost, unknown, minimum, gaps = [], 0, 0, 0, 0
    for role in ("required","optional"):
        for rule in g[role]:
            entry = _check(s,rule)
            entry["role"] = role
            if (other:=rule.get("alternative")):
                alt = _check(s,other)
                price = 0 if alt["matched"] else alt.get("price")
                alt["cheaper"] = (price < rule["price"] if not entry["matched"] and
                                  price is not None and "price" in rule else None)
                entry["alternative"] = alt
            if role=="required" and not entry["matched"]:
                choices = [rule.get("price")]
                if "alternative" in entry:
                    choices.append(0 if entry["alternative"]["matched"] else entry["alternative"].get("price"))
                known = [p for p in choices if p is not None]
                if known:
                    minimum += min(known)
                else:
                    gaps += 1
                if "price" in rule:
                    cost += rule["price"]
                else:
                    unknown += 1
            if not entry["matched"]:
                entry["action"] = ("equip" if rule["kind"]!="skill" else
                                   "link" if all(rule["name"] not in m for m in entry["missing"].values()) else
                                   "assign" if any(gem["name"]==rule["name"] for gem in s["groups"]) else "acquire")
            steps.append(entry)
    nodes = {}
    if compatible and same and s["tree"]==g.get("tree",g["patch"].replace(".","_")):
        for pool,ids in g.get("nodes",{}).items():
            current = set(s["nodes"].get(pool,[]))
            nodes[pool] = dict(add=sorted(set(ids)-current),remove=sorted(current-set(ids)))
    route = transition.route(s,steps,nodes,bool(g.get("nodes")),compatible,same,budget)
    route["activation"] = g.get("activation",[])
    template = {k:v for k,v in g.items() if k!="source"} if guide in KEYS else None
    return dict(template=template,saved=s["saved"],demo=s["demo"],guide=g["name"],source=g.get("source"),transition=route,
                patch=g["patch"],patch_match=compatible,ascendancy=g["ascendancy"],same_class=same,
                warnings=s["warnings"],steps=steps,nodes=nodes,nodes_skipped=bool(g.get("nodes") and not nodes),
                missing=sum(not r["matched"] and r["role"]=="required" for r in steps),
                known_chaos=cost,unpriced=unknown,budget=budget,alternative_chaos=minimum,
                alternative_unpriced=gaps,
                within_budget=False if budget is not None and cost>budget else
                    None if unknown or budget is None else True,
                scope="Structural match only. Prices are per missing step. Check drops with compare_drop. "
                      "Recheck the save after every step. No uptime, passive path or affordability guarantee.")


def from_xml(path, patch, name):
    """CLI only. Export structural facts, never item text, notes or account metadata."""
    if path.stat().st_size>8_000_000 or b"<!DOCTYPE" in path.read_bytes().upper():
        raise ValueError("Use a plain PoB save under 8 MB.")
    s = snapshot(path)
    groups = [dict(kind="skill",name=g["name"],sets="".join(g["sets"]),supports=g["supports"])
              for g in s["groups"] if g["sets"]]
    gear = []
    for slot,item in s["equipment"].items():
        if slot.startswith(("Jewel","Charm","Flask")):
            continue
        unique = item["rarity"]=="UNIQUE"
        gear.append(dict(kind="item" if unique else "base",name=item["name" if unique else "base"],
                         slot=slot.removesuffix(" Swap"), sets="2" if slot.endswith(" Swap") else "1"))
    record = dict(name=name, patch=patch, ascendancy=s["ascendancy"], required=groups+gear, optional=[])
    if s["tree"] and re.fullmatch(r"\d{1,2}_\d{1,2}(?:_\d{1,3})?",s["tree"]):
        record.update(tree=s["tree"],nodes=s["nodes"])
    return target(json.dumps(record,ensure_ascii=False))


if __name__=="__main__":
    cli = argparse.ArgumentParser(description="Convert an authorised local PoB2 target to editable JSON.")
    cli.add_argument("xml", type=Path)
    cli.add_argument("--patch",required=True)
    cli.add_argument("--name",default="Local target")
    options = cli.parse_args()
    print(json.dumps(from_xml(options.xml,options.patch,options.name),ensure_ascii=False,indent=2))
