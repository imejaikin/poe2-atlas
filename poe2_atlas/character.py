"""Local build inspection. Only the Lab requests the visual payload."""
from collections import defaultdict
from contextlib import closing
import json
import math
import re
import sqlite3

from . import builds, catalog, knowledge, parser, portraits, rag, item_art


def layout(tree, allocated, ascendancy=None):
    """Use PoB's orbit angles, not equal spacing. Include one hop of context."""
    nodes, groups, constants = tree["nodes"], tree["groups"], tree["constants"]
    selected = {i: k for k, ids in allocated.items() for i in ids}
    pairs = set()
    for key, n in nodes.items():
        if not key.isdecimal():
            continue
        i = int(key)
        for link in n.get("connections", []):
            j = int(link["id"])
            if i in selected or j in selected:
                pairs.add(tuple(sorted((i, j))))
    rows = []
    for i in sorted(set(selected).union(*pairs)):
        n = nodes.get(str(i), {})
        if not n.get("group") or not n.get("name"):
            continue
        if i not in selected and (n.get("classStartIndex") is not None or
                                  n.get("ascendancyName") not in (None, "", ascendancy)):
            continue
        group = groups[n["group"]-1]
        if not group or i not in group["nodes"]:
            continue
        orbit = n["orbit"]
        r = constants["orbitRadii"][orbit]
        a = constants["orbitAnglesByOrbit"][orbit][n["orbitIndex"]]
        rows.append(dict(id=i, name=n["name"].strip(), stats=n.get("stats", []),
                         kind=("reward" if n.get("isQuestReward") else "ascendancy" if n.get("ascendancyName")
                               else "jewel" if n.get("isJewelSocket") else "notable" if n.get("isNotable")
                               or n.get("isKeystone") else "passive"),
                         set=selected.get(i, "nearby"), icon=n.get("icon"),
                         x=round(group["x"]+r*math.sin(a)), y=round(group["y"]-r*math.cos(a))))
    visible = {n["id"] for n in rows}
    return rows, [list(p) for p in sorted(pairs) if visible.issuperset(p)]


def local_tree(snapshot, pob, images):
    version = snapshot["tree"] or ""
    if not re.fullmatch(r"\d+_\d+", version):
        return [], [], {}
    directory = pob / "TreeData" / version
    try:
        tree = json.loads((directory / "tree.json").read_text("utf8"))
        nodes, links = layout(tree, snapshot["nodes"], snapshot.get("ascendancy"))
    except (OSError, ValueError, KeyError, TypeError, IndexError, AttributeError):
        return [], [], {}
    art = portraits.read(directory, tree.get("ddsCoords", {}), {n["icon"] for n in nodes}) if images else {}
    return nodes, links, art


def skill_rows(character):
    rows = []
    for group in character["skills"] or []:
        if not group["enabled"] or not group["gems"] or not group["gems"][0]["enabled"]:
            continue
        main, *others = group["gems"]
        rows.append(dict(name=main["name"] or "?", level=main["level"], source=group["slot"] or "gem",
                         sets=[k for k in ("1","2") if group["weapon_sets"][k]],
                         supports=[g["name"] for g in others if g["enabled"] and g["name"]
                                   and g["role"] != "skill"]))
    return rows


def compatibility(skills, index):
    categories, pairs, version = {}, {}, None
    if index and index.is_file():
        try:
            with closing(knowledge.open_db(index)) as db:
                db.execute("BEGIN")
                categories = rag.categories(db)
                version = knowledge.metadata(db).get("site_version")
                for row in skills:
                    for gem in row["supports"]:
                        try:
                            match = rag.check_pair(db, row["name"], gem)
                        except ValueError:
                            continue
                        if match["version"] == version:
                            pairs[row["name"], gem] = match["compatible"]
        except (sqlite3.Error, OSError, KeyError, ValueError):
            return {}, {}, None
    return categories, pairs, version


def audit(data, categories, pairs, version):
    """A missing reference is unknown. Unverified benefits are review hints only."""
    findings = []
    def add(code, target, detail, action, *, tab="audit", key=None, severity="review"):
        findings.append(dict(code=code, target=target, detail=detail, action=action,
                             tab=tab, key=key, severity=severity))

    stats = data["stats"]
    if stats.get("SpiritUnreserved", 0) < 0:
        add("spirit", "Spirit", f'{stats["SpiritUnreserved"]:g} / {stats.get("Spirit","?")}',
            ["Check reservations and item-granted skills in game. PoB may count an extra copy.",
             "Сверь резерв и умения с предметов в игре. PoB может считать лишнюю копию."],
            severity="warning")
    for stat in ("FireResist","ColdResist","LightningResist","ChaosResist"):
        if stat in stats and stats[stat] < 75:
            add("resistance", stat, f'{stats[stat]:g}% → 75% (+{75-stats[stat]:g})',
                ["Compare gear against the 75% reference. Check the actual cap in game.",
                 "Сравни вещи с ориентиром 75%. Фактический предел проверь в игре."], tab="gear")
    for slot, item in data["gear"].items():
        if parser.weapon_number(slot) not in (None, data["active"]):
            continue
        for stat, minimum in item.get("requirements", {}).items():
            actual = data["level"] if stat == "level" else data["attrs"].get(stat)
            if actual is not None and actual < minimum:
                add("requirement", slot, f"{stat} · {actual} < {minimum}",
                    ["Check the requirement on the active set.", "Проверь требование в активном комплекте."],
                    tab="gear", key=slot, severity="warning")
    total = known = 0
    by_name = defaultdict(list)
    for i, row in enumerate(data["skills"]):
        name = row["name"]
        by_name[name].append((i,row))
        if not row["sets"]:
            add("unassigned", name, "I ×  II ×",
                ["Neither set I nor II is selected. Verify the skill assignment.",
                 "Не выбран ни I, ни II комплект. Проверь назначение умения."], tab="skills", key=i)
        seen = {}
        for gem in row["supports"]:
            total += 1
            family = categories.get(gem) or re.sub(r" (I|II|III|IV|V)$", "", gem)
            if family in seen:
                add("category", name, seen[family]+" + "+gem,
                    ["Check for two supports of the same family. Keep one if their categories match.",
                     "Проверь категорию двух поддержек. Если совпадает, оставь одну."], tab="skills", key=i)
            seen[family] = gem
            valid = pairs.get((name, gem))
            if valid is not None:
                known += 1
            if valid is False:
                add("incompatible", name, gem,
                    ["Missing from a covered compatibility list. Check the current gem tooltip.",
                     "Пары нет в полном списке совместимости. Проверь подсказку камня в игре."],
                    tab="skills", key=i, severity="warning")
    for name, entries in by_name.items():
        overlap = [k for k in ("1","2") if sum(k in r["sets"] for _,r in entries)>1]
        if overlap and name != "Dagger Stab":
            add("duplicate", name, " / ".join(r["source"] for _,r in entries)+" · "+",".join(overlap),
                ["Compare the sources on the same set before disabling a copy.",
                 "Сверь источники на одном комплекте перед отключением копии."],
                tab="skills", key=entries[0][0])
    for k in ("1","2"):
        active = [r for r in data["skills"] if k in r["sets"]]
        nodes = [n for n in data["nodes"] if n["set"]==k and n["kind"]!="reward"]
        if nodes and not active and data.get("skills"):
            add("unused_set", k, str(len(nodes)),
                ["No enabled group uses these set-specific nodes. Check the import first.",
                 "Для этих узлов нет включённых групп. Сначала проверь импорт."], tab="tree", key=nodes[0]["id"])
        attack_tags = {"Attack", "Damage", "Hit", "DamageOverTime", "Minion", "Trigger", "Totem"}
        offensive = [n for n in nodes if re.search(r"\b(?:damage|attack|critical|poison|impale)\b",
                                                    " ".join(n["stats"]), re.I)]
        if (offensive and active and all("Buff" in r.get("tags", ()) and attack_tags.isdisjoint(r["tags"])
                                         for r in active)
                and any(attack_tags.intersection(r.get("tags", ())) and r["sets"] for r in data["skills"])):
            add("buff_set", k, f'{len(offensive)} · '+offensive[0]["name"]+" … · "+
                ", ".join(r["name"] for r in active),
                ["Offensive passives here, but only buff groups in the export. Verify swaps and triggers in game.",
                 "В этом наборе есть узлы урона, а в экспорте видны только бафы. Проверь смену оружия и триггеры в игре."],
                tab="tree", key=offensive[0]["id"], severity="hint")
        weapons = [v for slot, v in data["gear"].items() if parser.weapon_number(slot)==int(k)]
        if (nodes or active) and not weapons:
            add("weapon", k, "XML",
                ["No weapon saved here. Verify shared slots in game before moving skills.",
                 "Оружие не записано. Проверь общие слоты в игре до переноса умений."], tab="gear", key=k)
        elif weapons and all(w.get("weapon") for w in weapons):
            for family in ("Dagger","Bow","Mace","Spear","Crossbow","Quarterstaff","Sword","Axe","Wand"):
                if any(family.lower() in w["weapon"].lower() for w in weapons):
                    continue
                mismatch = [n for n in data["nodes"] if n["set"] in ("common", k) and
                            re.search(r"\bwith "+family+r"s?\b", " ".join(n["stats"]), re.I)]
                if mismatch:
                    add("weapon_type", family, f'{k} · '+", ".join(n["name"] for n in mismatch),
                        ["No matching weapon in this set. Check the other set and any secondary effects.",
                         "Подходящего оружия в наборе нет. Проверь другой набор и остальные эффекты."],
                        tab="tree", key=mismatch[0]["id"])
        for word in ("Poison","Impale","Bleeding","Minion","Totem","Warcry"):
            group = [n for n in nodes if re.search(r"\b"+word, n["name"], re.I)]
            if len(group)<2 or not active:
                continue
            terms = " ".join(" ".join([r["name"], *r["supports"]]) for r in active)
            sources = [slot for slot, item in data["gear"].items()
                       if parser.weapon_number(slot) in (None,int(k)) and
                       re.search(r"\b"+word, " ".join(item["mods"]), re.I)]
            if not re.search(word, terms, re.I) and not sources:
                add("specialization", word, f'{k} · {len(group)} × '+group[0]["name"],
                    ["No matching skill or support name in this set. Check other sources before refunding.",
                     "В названиях умений и поддержек комплекта совпадений нет. Проверь другие источники перед сбросом."],
                    tab="tree", key=group[0]["id"], severity="hint")
    from .decisions import diagnose
    topics = {name: diagnose({"findings":findings}, q)["evidence"]
              for name,q in (("start",""),("spirit","spirit"),("supports","supports"),
                             ("sets","weapon sets"),("resistance","resistances"))}
    return dict(topics=topics, readings={k:stats[k] for k in ("FireResist", "ColdResist", "LightningResist", "ChaosResist", "Spirit", "SpiritUnreserved") if k in stats}, findings=findings, support_total=total, support_known=known, index=version,
                unresolved=data["allocated"]-sum(n["set"]!="nearby" for n in data["nodes"]),
                saved=data["saved"], demo=data["demo"], active=data["active"])


def weapon_types(pob):
    types = {}
    for file in (pob / "Data" / "Bases").glob("*.lua"):
        for name, kind in re.findall(r'^\s*name = "([^"]+)",\s*type = "([^"]+)"', file.read_text("utf8"), re.M):
            types[name] = kind
    return types


def inspect(path, *, full=False, pob=catalog.POB, index=knowledge.INDEX):
    snapshot = builds.read_build(path)
    c = parser.parse_build(path)
    if snapshot["signature"] != builds.digest(path):
        raise ValueError("Build changed while reading. Save again.")
    if snapshot["demo"]:
        index = None
    skills = skill_rows(c)
    nodes, edges, art = local_tree(dict(snapshot, ascendancy=c["ascendancy"]), pob, full)
    directory = pob / "Data" / "Skills"
    if not snapshot["demo"]:
        try:
            found, tags = portraits.definitions(directory, {s["name"] for s in skills})
        except (OSError, ValueError):
            found, tags = {}, {}
        for s in skills:
            s["tags"] = sorted(tags.get(s["name"], ()))
    if full and not snapshot["demo"]:
        try:
            coords = portraits.gem_maps(directory)
            art.update(portraits.read(directory, coords, set(found.values())))
            for s in skills:
                s["icon"] = found.get(s["name"])
        except (OSError, ValueError):
            pass
    types = weapon_types(pob) if not snapshot["demo"] else {}
    gear = {}
    for slot, item in {**c["equipment"], **c["other_weapons"]}.items():
        if full and not snapshot["demo"] and (image := item_art.cached(item)):
            art[slot] = image
        gear[slot] = dict(name=item["name"], base=item["base"], rarity=item.get("rarity"),
                          requirements=item["requirements"], weapon=types.get(item["base"]),
                          mods=[m["text"] for m in item["mods"] if not m["text"].startswith("Unique ID:")],
                          ranges=any(m.get("needs_manual_review") for m in item["mods"]))
    data = dict(signature=snapshot["signature"], saved=snapshot["saved"], active=snapshot["active_set"], version=snapshot["tree"],
                level=snapshot["level"], ascendancy=c["ascendancy"] or c["class"], demo=snapshot["demo"],
                stats=snapshot["pob_stats"], attrs=c["attributes"], gear=gear, skills=skills, nodes=nodes,
                allocated=sum(map(len,snapshot["nodes"].values())), edges=edges, art=art)
    data["audit"] = audit(data, *compatibility(skills, index))
    data["audit"]["signature"] = snapshot["signature"]
    return data if full else data["audit"]


def example():
    """Authored schematic and illustrative values, never derived from a personal XML."""
    gear = {}
    def equip(slot, name, base, *mods, rarity="RARE"):
        gear[slot] = dict(name=name, base=base, rarity=rarity, mods=list(mods))
    equip("Weapon 1", "Winter's Bite", "Glass Shank", "Freezes targets with Opening Blows", rarity="UNIQUE")
    equip("Weapon 2", "Frost Needle", "Mail Breaker", "Adds 14 to 31 Cold Damage", "+2 to Level of all Melee Skills")
    equip("Weapon 1 Swap", "Dusk Fang", "Phantom Kris", "+6 to Maximum Darkness")
    equip("Helmet", "Hollow Crown", "Veiled Mask", "+24% to Cold Resistance", "+80 to maximum Life")
    equip("Body Armour", "Frostweave", "Silk Robe", "+30 to Spirit", "+105 to maximum Life")
    equip("Amulet", "Pale Star", "Lapis Amulet", "+14 to Intelligence", "+24 to Spirit")
    equip("Gloves", "Storm Grip", "Firm Bracers", "+2 to Level of all Melee Skills")
    equip("Ring 1", "Polcirkeln", "Sapphire Ring", "Enemies Chilled by your Hits can be Shattered as though Frozen",rarity="UNIQUE")
    equip("Ring 2", "Moon Band", "Iron Ring", "+55 to maximum Life")
    equip("Belt", "Ash Cord", "Wide Belt", "+24% to Fire Resistance")
    equip("Boots", "Dust Trail", "Leather Boots", "30% increased Movement Speed")
    names = ["Shadow","Attack Speed","Ambush","Cold Damage","Freeze Buildup","Frozen Edge",
             "Dagger Damage","Impale","Quick Strike","Poison Damage","Poison Duration","Toxic Edge",
             "Evasion","Energy Shield","Life","Cold Resistance","Lightning Resistance","Fire Resistance"]
    xy = [(0,0),(-120,0),(-230,-60),(-340,0),(-230,60),(-230,170),(120,0),(230,60),(230,-60),
          (0,-120),(110,-180),(0,-240),(-110,-180),(0,120),(110,180),(0,240),(-110,180),(340,0)]
    nodes = []
    for i, (name,(x,y)) in enumerate(zip(names,xy)):
        group = "common" if i<3 or i in (6,13) else "1" if i<9 else "2" if i<12 else "nearby"
        nodes.append(dict(id=i+1,name=name,x=x,y=y,set=group,stats=[name+" · +10%"] if i else [],
                          kind="notable" if i in (0,2,5,8,11,15) else "passive"))
    edges = [[1,2],[2,3],[3,4],[4,5],[2,5],[5,6],[1,7],[7,8],[7,9],[8,18],[9,18],
             [1,10],[10,11],[11,12],[12,13],[13,10],[1,14],[14,15],[15,16],[16,17],[17,14]]
    skills = [dict(name=name,level=16,source="gem",sets=sets,supports=gems) for name,sets,gems in [
        ("Blade of Night",["1"],["Rapid Attacks I","Rapid Attacks II"]),
        ("Herald of Ice",["1"],["Magnified Area II"]),("Shroud",["1","2"],[]),
        ("Ethereal Knives",["2"],["Brutality II"]),("Shadow Assault",[],[])]]
    data = dict(saved=None,active=1,version="sample",level=72,ascendancy="Infiltrator",demo=True,
                stats=dict(Life=1340,Mana=490,EnergyShield=245,Spirit=100,SpiritUnreserved=10,
                           FireResist=75,ColdResist=75,LightningResist=61,ChaosResist=28),
                attrs=dict(str=60,dex=100,int=80),gear=gear,skills=skills,nodes=nodes,art={},edges=edges,
                allocated=sum(n["set"]!="nearby" for n in nodes))
    from .upgrades import example
    data["upgrades"] = example()
    data["audit"] = audit(data, {}, {}, None)
    return data
