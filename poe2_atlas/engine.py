"""Recalculate in-memory variants. Only the worker executes PoB's bundled Lua."""
from copy import deepcopy
from functools import lru_cache
import json
import math
import os
from .settings import GRAPHICS
import re
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path
from hashlib import sha256

from .parser import parse_item, slot_family

from . import builds, catalog

WORKER = Path(__file__).with_name("worker.py")
SLOTS = ("Weapon 1","Weapon 2","Helmet","Body Armour","Gloves","Boots","Amulet","Ring 1","Ring 2","Belt")
METRICS = ("TotalDPS","CombinedDPS","TotalDotDPS","TotalPoisonDPS","ImpaleDPS","AverageDamage","ManaCost","Speed","HitChance","CritChance","Life","Mana",
           "Spirit","SpiritUnreserved","EnergyShield","Evasion","Armour","FireResist","ColdResist",
           "LightningResist","ChaosResist","Str","Dex","Int","ReqStr","ReqDex","ReqInt")


def calculate(roots, depth=0, *, probes=None):
    if not 1 <= len(roots) <= 24:
        raise ValueError("Send 1–24 scenarios per request.")
    if sys.platform != "win32" or not (catalog.POB/"lua51.dll").is_file() or not GRAPHICS.is_file():
        raise ValueError("Simulation needs Windows, ATLAS_POB and ATLAS_GRAPHICS. See README.")
    payload = json.dumps([dict(xml=ET.tostring(root, encoding="unicode"),depth=depth,probes=probes) for root in roots])
    try:
        proc = subprocess.run([sys.executable,"-I","-B","-X","utf8",str(WORKER)],
                              env={**os.environ,"ATLAS_POB":str(catalog.POB),"ATLAS_GRAPHICS":str(GRAPHICS)},
                              input=payload, capture_output=True, encoding="utf-8", errors="replace",
                              timeout=55, creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
    except subprocess.TimeoutExpired as e:
        raise ValueError("PoB timed out after 55 seconds.") from e
    if proc.returncode:
        raise ValueError(f"PoB worker {proc.returncode}: {proc.stderr[-510:]}")
    rows = json.loads(proc.stdout)
    if len(rows) != len(roots):
        raise ValueError("PoB returned an incomplete batch.")
    for root, row in zip(roots, rows, strict=True):
        # Content address the actual worker input and output, independent of batch order.
        evidence = json.dumps([depth, probes, row], sort_keys=True, allow_nan=False).encode()
        row["call_id"] = sha256(ET.tostring(root) + evidence).hexdigest()
    return rows


def active(root, section, tag):
    parent = root.find(section)
    if parent is None:
        raise ValueError("Missing section " + section)
    chosen = parent.get("active"+tag)
    entries = parent.findall(tag)
    for row in entries:
        if row.get("id")==chosen or (chosen is None and len(entries)==1):
            return row
    raise ValueError("Cannot identify the active group for " + tag)


def get_slot(root, slot, number):
    if number==2 and slot.startswith("Weapon"):
        slot += " Swap"
    result = active(root,"Items","ItemSet").find(f"Slot[@name='{slot}']")
    if result is None:
        raise ValueError("Missing slot "+slot)
    return result


def skill_group(root, name):
    wanted = catalog.normalize(name)
    groups = active(root,"Skills","SkillSet").findall("Skill")
    found = [(i,g) for i,g in enumerate(groups,1) if g.get("enabled")!="false"
             and g.find("Gem") is not None and g.find("Gem").get("enabled")!="false"
             and catalog.normalize(g.find("Gem").get("nameSpec",""))==wanted]
    if len(found)!=1:
        raise ValueError("The XML must contain exactly one enabled skill with this name.")
    return found[0]


def config(root, name, attr, value):
    section = active(root,"Config","ConfigSet")
    for old in section.findall(f"Input[@name='{name}']"):
        section.remove(old)
    ET.SubElement(section,"Input",name=name,**{attr:str(value)})


def scenario(root, skill, number, *, enemy="saved", shared=False, ambush=False, impales=None, force=False):
    r = deepcopy(root)
    i,g = skill_group(r,skill)
    gem = g.find("Gem")
    if g.get("set"+str(number))=="false" and not force:
        raise ValueError("The skill is disabled for this weapon set in the XML. Use force=true to simulate enabling it.")
    g.set("set"+str(number),"true")
    r.find("Build").set("mainSocketGroup",str(i))
    r.find("Items").set("weaponSet",str(number))
    active(r,"Items","ItemSet").set("weaponSet",str(number))
    if shared and number==2:
        first = get_slot(r,"Weapon 2",1).get("itemId")
        if not first or first=="0":
            raise ValueError("No off-hand weapon to share.")
        get_slot(r,"Weapon 2",2).set("itemId",first)
    if enemy!="saved":
        config(r,"enemyIsBoss","string",enemy)
    if impales is not None:
        config(r,"multiplierImpalesOnEnemy","number",impales)
    if ambush:
        if gem.get("nameSpec")!="Blade of Night":
            raise ValueError("Ambushing is only available for Blade of Night.")
        for node in gem.findall("StatSetIndex[@grantedEffect='BladeOfNightPlayer']"):
            gem.remove(node)
        ET.SubElement(gem,"StatSetIndex",grantedEffect="BladeOfNightPlayer",index="2")
        config(r,"conditionInStealth","boolean","true")
    return r


@lru_cache(maxsize=2)
def gems(stamp):
    data=(catalog.POB/"Data/Gems.lua").read_text(encoding="utf-8")
    result={}
    for block in re.split(r'^\t\["',data,flags=re.M)[1:]:
        if "support = true" not in block:
            continue
        name=catalog.field(block,"name")
        attrs={k:catalog.field(block,v) for k,v in (("gemId","gameId"),("skillId","grantedEffectId"),("variantId","variantId"))}
        if name and all(attrs.values()):
            result[name.casefold()] = dict(attrs,nameSpec=name)
    return result


def swap_support(root, skill, old, new):
    _,group=skill_group(root,skill)
    slots=group.findall("Gem")[1:]
    current=[g for g in slots if g.get("nameSpec","").casefold()==old.casefold() and g.get("enabled")!="false"]
    if len(current)!=1:
        raise ValueError("The original support is missing or ambiguous.")
    spec=gems((catalog.POB/"Data/Gems.lua").stat().st_mtime_ns).get(new.casefold())
    if not spec or any(g.get("nameSpec")==spec["nameSpec"] for g in slots):
        raise ValueError("Unknown or duplicate support.")
    current[0].clear()
    current[0].attrib.update(spec,level="1",quality="0",count="1",enabled="true",enableGlobal1="true",enableGlobal2="true")


def swap_item(root, number, slot, raw):
    if slot not in SLOTS or not isinstance(raw,str) or not 1<=len(raw)<=5000 or "\0" in raw:
        raise ValueError("Check the slot and provide one item.")
    lines=[line.strip() for line in raw.splitlines() if line.strip()]
    if lines and lines[0].startswith("Item Class:"):
        lines.pop(0)
    if len(lines)<3 or not re.fullmatch("Rarity: (Rare|Unique|RARE|UNIQUE)",lines[0]):
        raise ValueError("Copy a rare or unique item in English from PoB or press Ctrl+C in game.")
    if any(line.startswith("Rarity:") for line in lines[1:]):
        raise ValueError("Expected a single item.")
    family=parse_item(raw).get("slot_type")
    if family and family!=slot_family(slot):
        raise ValueError("The item class does not match the slot.")
    lines[0]="Rarity: "+lines[0].split()[-1].upper()
    lines=[re.sub(r"(?<=\d)\(-?\d+(?:\.\d+)?--?\d+(?:\.\d+)?\)","",line)
           for line in lines if not re.fullmatch(r"\{ .* \}",line)]
    items=root.find("Items")
    item_id=str(max([int(x.get("id")) for x in items.findall("Item")]+[0])+1)
    node=ET.Element("Item",id=item_id)
    node.text="\n".join(lines)
    items.insert(0,node)
    get_slot(root,slot,number).set("itemId",item_id)
    return lines[1]


def validate(row, root, skill, number, ambush):
    _,group=skill_group(root,skill)
    if row["set"]!=number or row["skill"]!=group.find("Gem").get("nameSpec"):
        raise ValueError(f"PoB selected a different skill or weapon set — {row['skill']} / {row['set']}")
    if ambush and row.get("part")!="Ambushing":
        raise ValueError("PoB did not confirm Ambushing mode.")
    if not all(isinstance(row.get(k),(float,int)) and math.isfinite(row[k]) for k in ("TotalDPS","Life")):
        raise ValueError("PoB returned no numeric result for this skill.")


def unparsed(row,slot):
    return (row.get("unparsed") or {}).get(slot,[])[:6]


def delta(a,b):
    changes={k:round(b[k]-a[k],3) for k in METRICS if k in a and k in b and abs(b[k]-a[k])>0.0005}
    if a["TotalDPS"]:
        changes["dps_pct"]=round(100*(b["TotalDPS"]/a["TotalDPS"]-1),2)
    return changes


def load(path):
    s=builds.read_build(path)
    raw=path.read_bytes()
    if sha256(raw).hexdigest()!=s["signature"]:
        raise ValueError("The XML changed during the calculation.")
    return s,ET.fromstring(raw)


def simulate(path, skill, weapon_set=0, replace_support=None, with_support=None, slot=None, item=None, **options):
    s,root=load(path)
    sets=[weapon_set] if weapon_set else [1,2]
    if (replace_support is None)!=(with_support is None) or (slot is None)!=(item is None):
        raise ValueError("A swap requires both parameters.")
    jobs=[]
    for n in sets:
        base=scenario(root,skill,n,**options)
        jobs.append(base)
        if replace_support or item:
            variant=deepcopy(base)
            if replace_support:
                swap_support(variant,skill,replace_support,with_support)
            if item:
                name=swap_item(variant,n,slot,item)
            jobs.append(variant)
    results=calculate(jobs)
    report=[]
    for i,n in enumerate(sets):
        index=i*len(jobs)//len(sets)
        row=results[index]
        validate(row,jobs[index],skill,n,options.get("ambush"))
        detail={"base":{k:round(v,3) if isinstance(v,float) else v for k,v in row.items()}}
        if item or replace_support:
            alt=results[index+1]
            validate(alt,jobs[index+1],skill,n,options.get("ambush"))
            if with_support and with_support.casefold() not in [g.casefold() for g in alt["supports"]]:
                raise ValueError("PoB did not confirm the new support.")
            if item and alt.get("equipment",{}).get(slot)!=name:
                raise ValueError("PoB did not confirm the item swap in the selected slot.")
            detail.update(after_call_id=alt.get("call_id"),delta=delta(row,alt),after_dps=round(alt["TotalDPS"],2),after_supports=alt["supports"])
            if item:
                detail["equipped"]=name
                detail["check_mods"]=unparsed(alt,slot)
        detail["base"].pop("equipment",None)
        report.append(detail)
    if builds.digest(path) != s["signature"]:
        raise ValueError("Snapshot changed during simulation.")
    return dict(snapshot=s["signature"],saved=s["saved"],demo=s["demo"],options=options,results=report,warnings=s["warnings"],
                scope="PoB TotalDPS for the selected skill. Actual Eclipse uptime and pack behaviour are outside this calculation.")


def paths(path, skill, weapon_set, points, metric="dps", limit=3, **options):
    s,root=load(path)
    test=scenario(root,skill,weapon_set,**options)
    row=calculate([test],points)[0]
    validate(row,test,skill,weapon_set,options.get("ambush"))
    tree=row["tree"]
    if not math.isclose(tree["baseline"],row["TotalDPS"],rel_tol=1e-6):
        raise ValueError("The base calculation differs from the passive tree calculation.")
    key={"dps":"TotalDPS","life":"Life","es":"EnergyShield","evasion":"Evasion"}[metric]
    candidates=[c for c in tree["candidates"] if c.get(metric,0)>row[key]+0.0001]
    candidates.sort(key=lambda c:(-c[metric],len(c["path"]),c["node"]))
    best=[]
    for c in candidates:
        if any(c[metric]==b[metric] and set(b["path"])<=set(c["path"]) for b in best):
            continue
        c["gain"]=round(c[metric]-row[key],2)
        c["dps_pct"]=round(100*(c["dps"]/row["TotalDPS"]-1),2) if row["TotalDPS"] else None
        c["dps"]=round(c["dps"],2)
        best.append(c)
        if len(best)==limit:
            break
    if builds.digest(path) != s["signature"]:
        raise ValueError("Snapshot changed during simulation.")
    return dict(snapshot=s["signature"],saved=s["saved"],demo=s["demo"],call_id=row.get("call_id"),skill=row["skill"],weapon_set=weapon_set,
                part=row.get("part"),options=options,metric=metric,base=round(row[key],2),
                checked=len(tree["candidates"]),best=best,warnings=s["warnings"],unparsed=row["unparsed"],
                scope="One path from shared nodes within budget. Attributes and ascendancy stay fixed. Conditional bonuses depend on PoB settings.")
