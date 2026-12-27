"""Replay a single drop on every compatible profile, weapon set and slot."""
from copy import deepcopy
import re
import xml.etree.ElementTree as ET

from . import builds, dual, engine, optimizer, parser

EFFECT = re.compile(r"convert|shatter|grants? (?:skill|level)|impale|freez|herald|"
                    r"\bwhile\b|\bif\b|\bwhen\b|cannot|darkness|level of|opening blow|"
                    r"gain .* as extra|equipped ring|reservation|leech|trigger", re.I)


def slots(info):
    family = info["slot_type"]
    if family == "Weapon" and (info["class"] or "").lower() not in ("dagger","daggers"):
        return []
    if info["rarity"].upper() not in ("RARE","UNIQUE") or not info["base"] or not info["class"]:
        return []
    return [s for s in engine.SLOTS if parser.slot_family(s)==family]


def effects(item):
    return {m["text"] for m in item["mods"] if EFFECT.search(m["text"])}


def changes(before, after, info, slot, level):
    if after.get("equipment",{}).get(slot)!=info["name"]:
        raise ValueError("PoB did not confirm the requested slot.")
    if before.get("part")!=after.get("part"):
        raise ValueError("PoB changed the selected skill part.")
    result = dual.compare([before],[after])[0]
    req = info["requirements"]
    if level is not None and req.get("level",0)>level:
        result["worsened"].append("Level")
    for attr in ("Str","Dex","Int"):
        needed=req.get(attr.lower(),0)
        if needed and after.get(attr,-1)<needed and attr not in result["worsened"]:
            result["worsened"].append(attr)
    result.update(prior=optimizer.constraints(before,1,-200,0),
                  shortfalls={attr:round(max(after.get("Req"+attr,0),req.get(attr.lower(),0))-after[attr],2)
                              for attr in ("Str","Dex","Int") if attr in after and
                              max(after.get("Req"+attr,0),req.get(attr.lower(),0))>after[attr]},
                  before=round(before["TotalDPS"],3),part=before.get("part"),
                  check_mods=engine.unparsed(after,slot),
                  removed_supports=sorted(set(before.get("supports",[]))-set(after.get("supports",[]))),
                  defence={k:[before[k],after[k]] for k in builds.STATS
                           if result["delta"].get(k,0)<0})
    return result


def compare(path, item, clear_skill, boss_skill, snapshot=None):
    s, xml = engine.load(path)
    if s["demo"] or snapshot is not None and snapshot!=s["signature"]:
        raise ValueError("Reload the personal save and screen this item again.")
    info = parser.parse_item(item)
    places = slots(info)
    if not places or any(flag.lower()=="unidentified" for flag in info["flags"]):
        raise ValueError("Use an English rare or unique armour piece, belt, ring, amulet or dagger.")
    # Each comparison starts from the same saved conditions. Never enable a disabled skill.
    jobs, profiles, skipped = [], [], []
    for role, skill, enemy in (("clear",clear_skill,"None"),("boss",boss_skill,"Boss")):
        _, group = engine.skill_group(xml, skill)
        for n in (1,2):
            suffix = " Swap" if n==2 else ""
            profile = dict(role=role,skill=skill,set=n)
            if "Weapon 1"+suffix not in s["gear"] or group.get(f"set{n}")=="false":
                reason = "missing_weapon" if "Weapon 1"+suffix not in s["gear"] else "disabled"
                skipped.append(dict(profile,reason=reason))
                continue
            root = engine.scenario(xml,skill,n,enemy=enemy)
            profiles.append((profile,len(jobs)))
            jobs.append(root)
            for slot in places:
                variant = deepcopy(root)
                items = engine.active(variant,"Items","ItemSet")
                key = slot+suffix if slot.startswith("Weapon") else slot
                if items.find(f"Slot[@name='{key}']") is None:
                    ET.SubElement(items,"Slot",name=key,itemId="0")
                engine.swap_item(variant,n,slot,item)
                jobs.append(variant)
    if not jobs:
        raise ValueError("No compatible weapon set with enabled skills.")
    rows = engine.calculate(jobs)
    options = {}
    for profile,i in profiles:
        n,skill = profile["set"],profile["skill"]
        engine.validate(rows[i],jobs[i],skill,n,False)
        for j,slot in enumerate(places,i+1):
            engine.validate(rows[j],jobs[j],skill,n,False)
            key = slot+" Swap" if n==2 and slot.startswith("Weapon") else slot
            if key not in options:
                raw = s["items"].get(key)
                old = effects(parser.parse_item(raw)) if raw else set()
                new = effects(info)
                options[key] = dict(slot=key,replaces=s["gear"].get(key),
                                    removed=sorted(old-new),added=sorted(new-old),runs=[])
            run = changes(rows[i],rows[j],info,slot,s["level"])
            options[key]["runs"].append(dict(run,**profile))
    req = info["requirements"]
    uncertain = bool(not s["level"] or info["unparsed_requirements"] or req.get("class") or not req.get("level"))
    warnings = list(s["warnings"])
    if uncertain:
        warnings.append("Check item requirements manually.")
    for option in options.values():
        runs = option["runs"]
        incomplete = len({r["role"] for r in runs})<2
        status = dual.status(runs)
        if status=="checked" and (warnings or incomplete or option["removed"] or option["added"]
                or any(r["defence"] or r["removed_supports"] or r["check_mods"] for r in runs)):
            status="review"
        option["status"]=status
    if builds.digest(path)!=s["signature"]:
        raise ValueError("The save changed during comparison. Screen this item again.")
    return dict(name=info["name"],saved=s["saved"],snapshot=s["signature"],warnings=warnings,
                requirements=req,options=list(options.values()),skipped=skipped,
                scope="Selected skill TotalDPS only. Saved conditions with normal and boss enemies. "
                      "Check changed effects in game. No shared gear or forced skills.")
