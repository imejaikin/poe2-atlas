"""Local first-pass sorting of manually supplied loot. No client or trade access."""
from collections import Counter
from hashlib import sha256
import json
import re
import sqlite3

from . import appraisal, builds, parser, recrafting, settings, trade

MAX_ITEMS = 576
MAX_TEXT = 1_000_000
HEADER = re.compile(r"^(?:(?:item class|класс предмета|класс):[^\n]*\n)?(?:rarity|редкость):", re.I | re.M)
AFFIX = re.compile(r'^\{\s*(?:\w+\s+)*(Prefix|Suffix) Modifier "', re.M | re.I)
DEFENCE = {"Helmet", "Body Armour", "Boots", "Gloves"}
KEYS = ("life_flat", "evasion", "energy_shield", "armour", "move_speed", "spirit", "fire_res",
        "cold_res", "lightning_res", "chaos_res", "attack_speed_inc", "melee_levels",
        "attack_levels", "phys_avg", "phys_inc", "pdps", "str_flat", "dex_flat", "int_flat", "rarity",
        "more_spell", "cast_speed_inc", *appraisal.KEYS)
ACTIONS = ("craft", "compare", "sell", "review", "skip", "vendor", "invalid")


def split_text(text):
    text = "\n".join(line.strip().removesuffix("\\").strip() for line in text.lstrip("\ufeff").splitlines())
    starts = [m.start() for m in HEADER.finditer(text)]
    if not starts or starts[0] and text[:starts[0]].strip():
        starts.insert(0, 0)
    if len(starts) > MAX_ITEMS:
        raise ValueError("Split the batch into at most 576 items.")
    return [text[i:j].strip() for i, j in zip(starts, starts[1:] + [len(text)])]


def sources(text, saved, demo):
    if saved:
        if demo or text is not None:
            raise ValueError("Choose saved items only in the personal Lab.")
        file = settings.HOME / "poe2.json"
        if not file.exists():
            return []
        if file.stat().st_size > 16_000_000:
            raise ValueError("Saved item file is too large.")
        data = json.loads(file.read_text(encoding="utf-8-sig"))
        if not isinstance(data, dict) or not isinstance(data.get("saved_items"), list):
            raise ValueError("Invalid saved items.")
        return [(x.get("raw"), str(x.get("tab") or "")[:80], str(x.get("saved_at") or "")[:40])
                for x in data["saved_items"] if isinstance(x, dict) and not x.get("demo")]
    if not text or not text.strip() or len(text) > MAX_TEXT:
        raise ValueError("Paste item text or select the saved list.")
    return [(x, "", "") for x in split_text(text)]


def visible_stats(item):
    stats = Counter(item["properties"])
    unknown = 0
    for mod in item["mods"]:
        line = re.sub(r"(?<=\d)\(-?[\d.,]+--?[\d.,]+\)", "", mod["text"])
        if "stat" in mod:
            stats[mod["stat"]] += mod["value"]
        elif m := re.fullmatch(r"\+(\d+) (?:to Spirit|к духу)", line, re.I):
            stats["spirit"] += int(m[1])
        elif m := re.fullmatch(r"\+(\d+) to Level of all Attack Skills", line, re.I):
            stats["attack_levels"] += int(m[1])
        elif m := re.fullmatch(r"(\d+)% more Spell Damage", line, re.I):
            stats["more_spell"] += int(m[1])
        elif m := re.fullmatch(r"Adds (\d+) to (\d+) Physical Damage to Attacks", line, re.I):
            stats["phys_avg"] += (int(m[1]) + int(m[2])) / 2
        elif m := re.fullmatch(r"(\d+)% increased Rarity of Items found", line, re.I):
            stats["rarity"] += int(m[1])
        elif not appraisal.collect(line,stats):
            unknown += 1
    for element in ("fire", "lightning", "cold"):
        stats[element+"_res"] += stats["all_elem_res"]
    phys = re.search(r"^(?:Physical Damage|Физический урон): (\d+)\s*[-–]\s*(\d+)", item["raw"], re.I | re.M)
    speed = re.search(r"^(?:Attacks per Second|Атак в секунду): (\d+(?:[.,]\d+)?)", item["raw"], re.I | re.M)
    if phys and speed:
        stats["pdps"] = round((int(phys[1])+int(phys[2])) / 2 * float(speed[1].replace(",", ".")), 1)
    result = {k:stats[k] for k in KEYS if stats[k]}
    if any(not 0 <= v <= 1e9 for v in result.values()):
        raise ValueError("Invalid stat.")
    return result, unknown


def equipped(snapshot):
    result = {}
    for slot, raw in snapshot["items"].items():
        if parser.slot_family(slot) not in trade.CATEGORIES:
            continue
        # Resolve simple PoB integer ranges only. No DPS reconstruction or variant guesses.
        def roll(m):
            lo, hi = int(m[2]), int(m[3])
            return str(round(lo + float(m[1]) * (hi-lo)))
        raw = re.sub(r"\{range:(0(?:\.\d+)?|1)\}\+?\((\d+)-(\d+)\)",
                     lambda m: ("+" if "}+" in m[0] else "") + roll(m), raw)
        try:
            item = parser.parse_item(raw)
        except ValueError:
            continue
        result[slot] = {"name":item["name"], "stats":visible_stats(item)[0]}
    return result


def recipe(item, stats, space, dagger, ilvl):
    """Conservative pairs for a magic-to-rare upgrade. ilvl 65 is a resale filter."""
    if (item["rarity"].casefold()!="magic" or ilvl < 65 or item["flags"]
            or space != {"prefix":2,"suffix":2}):
        return None
    slot = item["slot_type"]
    v = Counter(stats)
    if dagger:
        if v["phys_inc"] < 100 or not v["pdps"] or re.search(r"Adds .* Physical Damage",item["raw"],re.I):
            return None
        if v["attack_speed_inc"] >= 15 or max(v["melee_levels"], v["attack_levels"]) >= 2:
            return ("Abrasion", "physical", "16–24 / 28–42", {})
        return None
    if slot not in DEFENCE | {"Amulet","Belt","Ring"}:
        return None
    if slot == "Boots" and v["move_speed"] < 30:
        return None
    resist = max(v["cold_res"], v["fire_res"], v["lightning_res"]) >= 33 or v["chaos_res"] >= 20
    suffix = resist or (slot=="Gloves" and v["attack_speed_inc"]>=13) or max(v[k+"_flat"] for k in ("str","int","dex"))>=30
    if not suffix:
        return None
    good_base = (slot=="Boots" or v["spirit"]>=40 or v["phys_avg"]>=12
                 or (slot in DEFENCE and v["evasion"] >= (1000 if slot=="Body Armour" else 450)))
    if good_base and not v["life_flat"] and slot!="Ring":
        low = 120 if slot in ("Helmet","Body Armour","Belt") else 100
        return ("the Body", "life", f"+{low}–{low+19}", {"life_flat":low})
    if v["life_flat"]>= (150 if slot=="Body Armour" else 100) or slot=="Ring" and v["phys_avg"]>=12:
        for element, essence in (("fire","Insulation"),("cold","Thawing"),("lightning","Grounding")):
            if not v[element+"_res"]:
                return (essence, element+"_res", "+31–35%", {element+"_res":31})
    return None


def decide(item, stats, space, unknown, dagger):
    # These are screening thresholds, never a build simulation or a price model.
    v = Counter(stats)
    slot = item["slot_type"]
    life, move = v["life_flat"], v["move_speed"]
    res = sum(v[k+"_res"] for k in ("fire","cold","lightning","chaos"))
    desirable = sum((life >= (130 if slot == "Body Armour" else 80), res >= 65,
                     v["chaos_res"] >= 20, v["spirit"] >= 35, v["rarity"] >= 15,
                     v["attack_speed_inc"] >= 12, v["phys_avg"] >= 10,
                     v["evasion"] >= (1200 if slot == "Body Armour" else 450),
                     (slot == "Boots" and move >= 30)))
    rarity = item["rarity"].casefold()
    if any(re.match("unidentified|неопозн", f, re.I) for f in item["flags"]):
        return "review", "unidentified"
    if re.match("unique|уникаль", rarity):
        return "review", "unique"
    if not re.fullmatch(r"rare|magic|normal|редк[а-я]+|волшебн[а-я]+|обычн[а-я]+", rarity):
        return "review", "special"
    if rarity in ("magic","normal") and (slot in DEFENCE or dagger or slot in ("Belt","Ring","Amulet")):
        return ("review","unknown") if not space or unknown else ("skip","pair")
    if dagger:
        levels = max(v["melee_levels"], v["attack_levels"])
        if v["pdps"] >= 300 or (levels >= 2 and v["pdps"] >= 200):
            return "compare", "dagger"
        if levels >= 2 and v["pdps"] >= 160:
            return "sell", "dagger"
        return "review", "weapon"
    if slot not in DEFENCE | {"Ring", "Amulet", "Belt"}:
        return "review", "special"
    if desirable >= 3 and (slot != "Boots" or move >= 30):
        return "compare", "multiple"
    if slot == "Boots" and not move and space and not space["prefix"]:
        return ("review", "unknown") if unknown or desirable >= 2 else ("vendor", "no_speed")
    if desirable >= 2 and (life >= 100 or v["spirit"] >= 45) and slot!="Boots":
        return "sell", "defence"
    if slot=="Body Armour" and not life and not v["spirit"] and max(v["armour"],v["evasion"],v["energy_shield"]) < 500 and res:
        return "skip", "filler"
    if unknown or item["flags"] or not space or any(space.values()) or desirable:
        return "review", "unknown"
    return "vendor", "weak"


def wand_search(league, stats, broad=False):
    """Search the trade display total, without inferring an in-game DPS multiplier."""
    def stat(code, minimum):
        return dict(id=f"explicit.stat_{code}", value=dict(min=minimum), disabled=False)
    school = appraisal.spell_key(stats)
    filters = [stat(appraisal.SPELL_IDS[school], stats[school])]
    filters[0]["value"]["max"] = stats[school]
    cast = int(stats.get("cast_speed_inc", 0)) // 5 * 5
    if cast:
        filters.append(stat(2891184298, cast))
    groups = [dict(type="and", filters=filters)]
    damage = stats.get("more_spell", 0) // 5 * 5
    if damage and not broad:
        groups.append(dict(type="count", filters=[stat(code, damage) for code in (2886964002, 586295982)],
                           value=dict(min=1)))
    return trade.search_url(league, dict(status=dict(option="securable"), stats=groups,
        filters=dict(type_filters=dict(filters=dict(category=dict(option="weapon.wand"))))))


def assess(raw, snapshot, gear, league):
    if not isinstance(raw, str) or not 1 <= len(raw) <= 12000 or any(len(l)>600 for l in raw.splitlines()):
        raise ValueError("Invalid item size.")
    if not HEADER.match(raw.strip().lstrip("\ufeff")):
        raise ValueError("Expected an item header.")
    item = parser.parse_item(raw)
    if re.match(r"^-{4,}|^.{0,30}:", item["name"]) or len(item["name"]) > 160:
        raise ValueError("Missing item name.")
    stats, unknown = visible_stats(item)
    level = re.search(r"^(?:Item Level|Уровень предмета): (\d{1,3})$",raw,re.M|re.I)
    ilvl = int(level[1]) if level else 0
    slot = item["slot_type"]
    dagger = bool(re.fullmatch("daggers?|кинжалы?", item["class"] or "", re.I))
    affixes = Counter(s.lower() for s in AFFIX.findall(raw))
    space = None
    if (slot in trade.CATEGORIES and re.fullmatch("Rare|Magic", item["rarity"], re.I)
            and affixes and max(affixes.values()) <= 3 and not item["flags"]
            and not re.search(r"modifier allowed|modifiers allowed|fractured|unmodifiable", raw, re.I)):
        space = {k:3-affixes[k] for k in ("prefix","suffix")}
    action, reason = decide(item, stats, space, unknown, dagger)
    plan = recipe(item,stats,space,dagger,ilvl)
    craft = None
    projected = stats.copy()
    if plan:
        essence, reason, roll, added = plan
        action = "craft"
        projected.update(added)
        if dagger:
            speed = re.search(r"^Attacks per Second: (\d+(?:\.\d+)?)",raw,re.M|re.I)
            if speed:
                # Lower roll, no future quality, runes or exalt slams assumed.
                projected["pdps"] = round(stats["pdps"]+22*float(speed[1])*(1+stats["phys_inc"]/100),1)
        craft = dict(essence="Greater Essence of "+essence, roll=roll, projected=projected)
    compare = {}
    for key, old in gear.items():
        if parser.slot_family(key) != slot or slot == "Weapon" and not dagger:
            continue
        req = item["requirements"]
        available = {"level":snapshot["level"], **snapshot["attributes"]}
        unmet = [k for k, n in req.items() if k not in available or available[k] is None or
                 available[k] - old["stats"].get(k+"_flat", 0) < n]
        compare[key] = {"name":old["name"], "unmet":unmet, "stats":old["stats"]}
    if action == "compare" and (not compare or all(x["unmet"] for x in compare.values())
                                or item["unparsed_requirements"]):
        action, reason = "sell", "requirements"
    url = None
    base_url = None
    broad = None
    fit = None if reason=="unidentified" else appraisal.profile(item, projected, dagger)
    school = appraisal.spell_key(stats)
    if fit and fit["role"]=="caster" and school and item["rarity"].casefold()=="rare":
        if fit["fit"] in ("strong","solid"):
            action, reason = "sell", "caster"
        if league:
            url = wand_search(league, stats)
            if stats.get("more_spell",0) >= 5:
                broad = wand_search(league, stats, broad=True)
    if fit and fit["role"]=="minions":
        if fit["fit"] in ("strong","solid"):
            action, reason = "sell", "minions"
        if league:
            filters = [dict(id=f"explicit.stat_{code}",value=dict(min=max(1,int(stats[k]*scale))),disabled=False)
                       for k,code,scale in (("ally_damage",1798257884,.9),("minion_levels",2162097452,1),
                                             ("ally_crit",3057012405,.9)) if stats.get(k)]
            if filters:
                url = trade.search_url(league,dict(status=dict(option="securable"),
                    stats=[dict(type="and",filters=filters)],
                    filters=dict(type_filters=dict(filters=dict(category=dict(option="weapon.sceptre"))))))
    if (fit and fit["fit"] in ("strong","solid") and action in ("vendor","skip","review")
            and not craft and not item["flags"]):
        action, reason = "sell","synergy"
    if league and (slot in trade.CATEGORIES and (slot != "Weapon" or dagger)) and reason != "unidentified":
        filters = {}
        for key in ("fire", "cold", "lightning", "chaos_res", "life", "movement"):
            stat = {"life":"life_flat","movement":"move_speed","chaos_res":"chaos_res"}.get(key,key+"_res")
            if fit and not craft and stat not in fit["core"] + fit["extra"]:
                continue
            if projected.get(stat,0) > 0 and (key != "movement" or slot == "Boots"):
                filters[key] = int(projected[stat] * (1 if key=="movement" else .9))
        conditions = [dict(id=trade.STATS[k], value=dict(min=v), disabled=False) for k,v in filters.items()]
        for key, code in (("spirit",3981240776),("phys_avg",3032590688),("melee_levels",9187492),("attack_levels",3035140377),
                          ("attack_speed_inc",210067635 if dagger else 681332047)):
            if projected.get(key) and (not fit or craft or key in fit["core"]+fit["extra"]):
                minimum = int(projected[key]) if key.endswith("levels") else max(1,int(projected[key]*.9))
                conditions.append(dict(id=f"explicit.stat_{code}", value=dict(min=minimum), disabled=False))
        query = dict(status=dict(option="securable"), stats=[dict(type="and", filters=conditions)],
                     filters=dict(type_filters=dict(filters=dict(category=dict(option=trade.CATEGORIES[slot])))))
        if reason == "unique":
            query.update(name=item["name"], type=item["base"], stats=[])
        elif dagger and projected.get("pdps"):
            query["filters"]["equipment_filters"] = {"filters":{"pdps":{"min":int(projected.get("pdps",0)*.9)}}}
        if conditions or reason=="unique" or dagger and stats.get("pdps"):
            url = trade.search_url(league,query)
        if craft:
            query["filters"]["type_filters"]["filters"]["rarity"] = {"option":"magic"}
            if dagger and stats.get("pdps"):
                query["filters"]["equipment_filters"]["filters"]["pdps"]["min"] = int(stats["pdps"]*.9)
            added_tags = {trade.STATS[key] for key in added_keys(craft,stats) if key in trade.STATS}
            conditions[:] = [f for f in conditions if f["id"] not in added_tags]
            base_url = trade.search_url(league,query)
    routes = recrafting.options(item,fit,space,ilvl,stats)
    if routes and action in ("skip","vendor"):
        action, reason = "review", "recraft"
    return dict(name=item["name"], base=item["base"], routes=routes, action=action, reason=reason, craft=craft, ilvl=ilvl,base_trade=base_url,
                stats=stats, unknown=unknown, space=space, equipped=compare, trade=url, broad_trade=broad,
                profile=fit, iron=appraisal.iron(item, stats, space) if dagger and fit else None)


def added_keys(craft,stats):
    return {k.removesuffix("_res") if k!="life_flat" else "life" for k in craft["projected"] if k not in stats}


def iron_search(league):
    return trade.search_url(league, {
        "status":{"option":"securable"}, "type":"Midnight Dirk",
        "stats":[{"type":"and","filters":[{"id":"explicit.stat_3035140377","value":{"min":2}}]}],
        "filters":{"type_filters":{"filters":{"category":{"option":"weapon.dagger"},"rarity":{"option":"rare"}}},
                   "equipment_filters":{"filters":{"pdps":{"min":250}}},
                   "misc_filters":{"filters":{"corrupted":{"option":"false"}}}}
    })


def cost_map(samples, size):
    grouped = {}
    if samples is None:
        return grouped
    if not isinstance(samples,list) or not 1<=len(samples)<=MAX_ITEMS:
        raise ValueError("Invalid sample count.")
    for x in samples:
        if (not isinstance(x,dict) or set(x)!={"index","chaos"} or type(x["index"])!=int
                or not 1<=x["index"]<=size or type(x["chaos"]) not in (int,float)
                or not 0 <= x["chaos"] <= 1e9):
            raise ValueError("Check sample row and Chaos amount.")
        if x["index"] in grouped:
            raise ValueError("Use one total cost per item.")
        grouped[x["index"]] = x["chaos"]
    return grouped


def batch(path, text=None, saved=False, league="", listings=None, costs=None, exchange=False, base_costs=None, sales=None, scenarios=None,
          history=True, *, save_history=False):
    if league:
        trade.check_league(league)
    snapshot = builds.read_build(path)
    entries = sources(text, saved, snapshot["demo"])
    if len(entries)>MAX_ITEMS:
        raise ValueError("Too many items.")
    evidence = {}
    for field, data in (("listings",listings),("sales",sales)):
        if data is None:
            continue
        if not isinstance(data,list) or not 1<=len(data)<=1000:
            raise ValueError("Invalid sample count.")
        for record in data:
            if not isinstance(record,dict) or type(record.get("index"))!=int or not 1<=record["index"]<=len(entries):
                raise ValueError("Invalid evidence index.")
            entry = record.copy()
            evidence.setdefault(entry.pop("index"),{}).setdefault(field,[]).append(entry)
    spending = cost_map(costs,len(entries))
    bases = cost_map(base_costs,len(entries))
    if bases.keys() & spending.keys() or bases and not exchange:
        raise ValueError("Use base_costs with exchange only and omit all-in costs for the same item.")
    plans = {}
    if scenarios is not None:
        if not isinstance(scenarios,list) or not 1<=len(scenarios)<=3456:
            raise ValueError("Invalid scenario count.")
        for record in scenarios:
            fields = record.copy()
            index, route = fields.pop("index"), fields.pop("route")
            if not 1<=index<=len(entries) or route in plans.setdefault(index,{}):
                raise ValueError("Check scenario index or duplicate route.")
            plans[index][route] = fields
    market = None
    if exchange:
        from .exchange import snapshot as quotes
        market = quotes(league)
    gear = equipped(snapshot)
    rows, seen = [], {}
    for index, (raw, tab, date) in enumerate(entries, 1):
        try:
            row = assess(raw,snapshot,gear,league)
        except (ValueError, OverflowError):
            row = dict(name=f"#{index}", action="invalid", reason="format")
        else:
            if raw in seen:
                row["same_as"] = seen[raw]
            seen.setdefault(raw,index)
            row["item_key"] = sha256((league+"\n"+raw).encode()).hexdigest()
            if row["craft"] and market:
                essence = market.get("essences",{}).get(row["craft"]["essence"])
                if essence:
                    row["craft"]["essence_chaos"] = essence
                    if index in bases:
                        spending[index] = bases[index]+essence
            if row["craft"] and index in spending:
                row["craft"]["cost_chaos"] = spending[index]
            if index in evidence:
                signal = appraisal.signal(**evidence[index],cost=spending.get(index))
                row.update(market=signal,samples=signal["samples"],ask_chaos=signal["median"])
                if row["craft"] and signal["margin"] is not None:
                    row["craft"].update(low_chaos=signal["basis"],margin_chaos=signal["margin"],
                                        skip_spend=signal["decision"]=="skip")
        rows.append(dict(index=index,tab=tab,date=date,**row))
    materials = {}
    if exchange and any(row.get("routes") for row in rows):
        feeds = [market] + [quotes(league, category) for category in ("Forgemarks","Abyss","Ritual")]
        for feed in feeds:
            if feed.get("status")=="ok":
                materials.update(feed.get("materials",{}))
                materials.update(feed.get("essences",{}))
        dates = [feed["checked"] for feed in feeds if feed.get("checked")]
        market = dict(market,checked=min(dates,default=None),
                      partial=any(feed.get("status")!="ok" for feed in feeds))
    for row in rows:
        row.setdefault("routes",[])
        recrafting.price_routes(row,materials,plans.get(row["index"],{}))
    counts = Counter(r["action"] for r in rows)
    report = dict(saved=snapshot["saved"],demo=snapshot["demo"],total=len(rows),league=league,
                counts={k:counts[k] for k in ACTIONS},rows=rows,exchange=market,
                iron_search=iron_search(league) if league else None,
                scope="Manual input. Profiles are heuristics. Verify in PoB. Listing age is competition. Only supplied sales count as completed trades.")
    if history and league and not report["demo"]:
        from . import journal
        for i, samples in evidence.items():
            samples["cost"] = spending.get(i)
        try:
            journal.process(report,entries,write=save_history,evidence=evidence)
        except (sqlite3.Error,OSError):
            for row in rows:
                row.pop("history",None)
            report["history_unavailable"] = True
    if save_history and not report["demo"]:
        # Only the personal Lab needs the selected text. Keep it out of journal events and MCP summaries.
        from .drop import slots
        report["snapshot"] = snapshot["signature"]
        report["skills"] = [name for name,groups in snapshot["links"].items()
                            if len(groups)==1 and groups[0][0] and groups[0][1]!="Thorns"]
        for row in rows:
            raw = entries[row["index"]-1][0]
            if row["action"]!="invalid" and len(raw)<=5000 and slots(parser.parse_item(raw)):
                row["candidate"] = raw
    return report
