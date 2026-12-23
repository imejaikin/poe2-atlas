"""Use local item text, not cached market estimates. No transactions."""
from functools import lru_cache
import re
from copy import deepcopy
from . import catalog,engine


@lru_cache(maxsize=1)
def mod_pool(stamp):
    bases={}
    for file in (catalog.POB/"Data/Bases").glob("*.lua"):
        for block in re.split(r'^itemBases\["',file.read_text(encoding="utf-8"),flags=re.M)[1:]:
            tags=re.search(r"^\s*tags = \{(.*?)\}",block,re.M)
            if tags:
                bases[catalog.field(block,"name").casefold()]=set(re.findall(r"(\w+) = true",tags[1]))
    mods=[]
    for line in (catalog.POB/"Data/ModItem.lua").read_text(encoding="utf8").splitlines():
        match=re.search(r'type = "(Prefix|Suffix)", affix = "([^"]+)", (.*?)statOrder = .*?level = (\d+), group = "([^"]+)".*?weightKey = \{(.*?)\}, weightVal = \{(.*?)\}',line)
        if match:
            typ,affix,stats,level,group,keys,weights=match.groups()
            keys=re.findall(r'"([^"]+)"',keys)
            weights=[int(x) for x in re.findall(r"-?\d+",weights)]
            if len(keys)==len(weights):
                mods.append((typ,affix," / ".join(re.findall(r'"([^"]+)"',stats)),int(level),group,list(zip(keys,weights))))
    return bases,mods


def craft(item, target):
    lines=[x.strip() for x in item.splitlines()]
    lvl=re.search(r"Item Level: (\d+)",item)
    rarity=re.search(r"Rarity: (Normal|Magic|Rare)\b",item,re.I)
    if not lvl or not rarity or len(re.findall(r"Rarity:",item))!=1:
        raise ValueError("Provide the advanced English text for one item, including Item Level.")
    data=catalog.POB/"Data/ModItem.lua"
    if not data.is_file():
        raise ValueError("Set ATLAS_POB to a Path of Building 2 directory with Data/ModItem.lua")
    bases,mods=mod_pool(data.stat().st_mtime_ns)
    title=lines[lines.index(rarity[0])+1:][:2]
    matches=[b for b in bases if b and any(re.search(r"\b"+re.escape(b)+r"\b",x.casefold()) for x in title)]
    if not matches:
        raise ValueError("Item base missing from PoB.")
    base=max(matches,key=len)
    tags=bases[base]
    usable=[]
    for kind,name,stats,level,group,weights in mods:
        if next((w for k,w in weights if k in tags),0)>0:
            usable.append((kind,name,stats,level,group))
    have=re.findall(r'\{[^{}\n]*?\b(Prefix|Suffix) Modifier "([^"]+)"',item)
    if not have and rarity[1].lower()!="normal":
        raise ValueError("Include the Prefix Modifier and Suffix Modifier lines from the advanced item text.")
    used=set()
    uncertain=[]
    for kind,name in have:
        groups={m[4] for m in usable if m[:2]==(kind,name)}
        if len(groups)==1:
            used.update(groups)
        else:
            uncertain.append(name)
    counts={k:sum(t==k for t,_ in have) for k in ("Prefix","Suffix")}
    hits=[]
    for kind,name,stats,level,group in usable:
        if target.casefold() not in (name+" "+stats+" "+group).casefold():
            continue
        reasons=[]
        if level>int(lvl[1]):
            reasons.append("ilvl")
        if group in used:
            reasons.append("occupied_group")
        if counts[kind]>=3:
            reasons.append("full")
        hits.append(dict(affix=name,kind=kind,stats=stats,min_ilvl=level,blocked=reasons))
    hits.sort(key=lambda m:(bool(m["blocked"]),-m["min_ilvl"]))
    return dict(base=base,ilvl=int(lvl[1]),rarity=rarity[1],occupied=counts,unresolved=uncertain,
                matches=len(hits),tiers=hits[:8],
                scope="Uses the standard ModItem pool and a three-prefix, three-suffix limit after upgrading to rare. Check special crafting, base restrictions, exclusions and odds separately.")


def market(path,skill,weapon_set,slot,offers,budget,gold,league,observed,**options):
    if not isinstance(offers,list) or not 1<=len(offers)<=10:
        raise ValueError("Provide 1–10 offers.")
    s,root=engine.load(path)
    r=engine.scenario(root,skill,weapon_set,**options)
    jobs=[r]
    accepted=[]
    skipped=[]
    for i,offer in enumerate(offers,1):
        if not isinstance(offer,dict) or set(offer)!={"item","chaos","gold"}:
            raise ValueError("Each offer requires item, chaos and gold.")
        price,fee=offer["chaos"],offer["gold"]
        if type(price) not in (float,int) or not 0<=price<=1e9 or type(fee)!=int or fee<0:
            raise ValueError("Check the price and gold fee.")
        if fee>gold or price>budget:
            skipped.append(i)
            continue
        test=deepcopy(r)
        name=engine.swap_item(test,weapon_set,slot,offer["item"])
        jobs.append(test)
        accepted.append(dict(index=i,item=name,chaos=price,gold=fee))
    base,*rows=engine.calculate(jobs)
    engine.validate(base,r,skill,weapon_set,options.get("ambush"))
    for offer,row in zip(accepted,rows):
        engine.validate(row,r,skill,weapon_set,options.get("ambush"))
        if row.get("equipment",{}).get(slot)!=offer["item"]:
            raise ValueError("PoB did not confirm the swap for offer "+str(offer["index"]))
        offer["delta"]=engine.delta(base,row)
        offer["check_mods"]=engine.unparsed(row,slot)
        offer["dps_per_chaos"]=round((row["TotalDPS"]-base["TotalDPS"])/offer["chaos"],2) if offer["chaos"] else None
    accepted.sort(key=lambda x:x["delta"].get("TotalDPS",0),reverse=True)
    return dict(saved=s["saved"],demo=s["demo"],league=league,observed=observed,offers=accepted,over_budget=skipped,
                scope="Prices in Chaos Orbs and gold fees come from your input. Listings may have sold. Check requirements and defences before buying.",
                warnings=s["warnings"],unparsed=base["unparsed"])
