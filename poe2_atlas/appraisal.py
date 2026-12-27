"""Explicit resale heuristics. Profiles describe buyers, market evidence describes prices."""
from collections import Counter
import re
from statistics import median

SPELL_IDS = {"physical_spells":1600707273,"fire_spells":591105508,"cold_spells":2254480358,
             "lightning_spells":1545858329,"chaos_spells":4226189338,"all_spells":124131830}
EXTRA = {
    "decay":r"(\d+)% increased Decay inflicted",
    "mana_kill":r"Gain (\d+) Mana per enemy killed",
    "life_kill":r"Gain (\d+) Life per enemy killed",
    "life_hit":r"Grants (\d+) Life per Enemy Hit",
    "spell_crit":r"(\d+)% increased Critical Hit Chance for Spells",
    "crit":r"(\d+)% increased Critical Hit Chance",
    "crit_bonus":r"\+?(\d+)% (?:to|increased) Critical Damage Bonus",
    "minion_levels":r"\+(\d+) to Level of all Minion Skills",
    "ally_damage":r"Allies in your Presence deal (\d+)% increased Damage",
    "ally_crit":r"Allies in your Presence have (\d+)% increased Critical Damage Bonus",
    "ally_res":r"Allies in your Presence have \+(\d+)% to all Elemental Resistances",
    "ignite":r"(\d+)% increased Ignite Magnitude",
    "flammability":r"(\d+)% increased Flammability Magnitude",
    "herald":r"Herald Skills deal (\d+)% increased Damage",
    "impale_limit":r"You can apply \+(\d+) Maximum Impales on targets",
    "melee_damage":r"(\d+)% increased Melee Damage",
    "elemental":r"(\d+)% increased Elemental Damage",
    **{f"{k}_damage":rf"(\d+)% increased {k} Damage" for k in ("fire","cold","lightning","chaos")},
}
PATTERNS = [(key,re.compile(pattern,re.I)) for key,pattern in EXTRA.items()]
KEYS = (*SPELL_IDS, *EXTRA, "mana_flat", "spell_damage_inc", "charm_slots")


def collect(line, stats):
    match = re.fullmatch(r"\+(\d+) to Level of all (?:(Physical|Cold|Lightning|Fire|Chaos) )?Spell Skills",line,re.I)
    if match:
        stats[(match[2] or "all").lower()+"_spells"] += int(match[1])
        return True
    for key, pattern in PATTERNS:
        if match := pattern.fullmatch(line):
            stats[key] += int(match[1])
            return True
    return False


def spell_key(stats):
    return next((k for k in SPELL_IDS if stats.get(k)),None)


def profile(item, stats, dagger):
    """Thresholds screen endgame rares. Missing keys are suggestions, never implied rolls."""
    if not re.fullmatch("rare|magic|редк[а-я]+|волшебн[а-я]+",item["rarity"],re.I):
        return None
    v = Counter(stats)
    slot = item["slot_type"]
    kind = (item["class"] or "").casefold()
    # Only count one damage family at a time. Nested keys represent alternatives.
    if kind in ("wand","wands","жезлы"):
        role = "caster"
        school = spell_key(stats)
        core = [({school:3} if school else {"all_spells":3}), {"more_spell":50,"spell_damage_inc":70},
                {"cast_speed_inc":15}]
        bonus = {"spell_crit":30,"crit_bonus":15,"mana_flat":100}
        if school:
            element=school.split("_")[0]
            if element in ("fire","cold","lightning","chaos"):
                bonus[element+"_damage"]=25
            if element=="chaos":
                bonus["decay"]=25
    elif dagger:
        role = "physical_dagger"
        core = [{"pdps":200},{"attack_levels":2,"melee_levels":3},{"attack_speed_inc":12}]
        bonus = {"crit":12,"crit_bonus":12}
    elif kind in ("sceptre","sceptres","scepters"):
        role = "minions"
        core = [{"ally_damage":75},{"spirit":130},{"minion_levels":2}]
        bonus = {"ally_res":10,"ally_crit":20}
    elif kind in ("jewels","jewel","самоцветы"):
        if v["ignite"] or v["flammability"]:
            role,core,bonus = "ignite_build",[{"ignite":9},{"flammability":12}],{"fire_damage":8,"elemental":8}
        elif v["elemental"] or any(v[k+"_damage"] for k in ("cold","fire","lightning")):
            role,core,bonus = "elemental_build",[{"elemental":8},{"cold_damage":8,"fire_damage":8,"lightning_damage":8}],{"cast_speed_inc":3,"crit_bonus":15}
        elif v["attack_speed_inc"] or v["melee_damage"]:
            role,core,bonus = "melee_build",[{"attack_speed_inc":3},{"melee_damage":8}],{"crit_bonus":15}
        else:
            return None
    elif slot in ("Helmet","Body Armour","Gloves","Boots","Ring","Amulet","Belt"):
        res = {"chaos_res":20,"fire_res":30,"cold_res":30,"lightning_res":30}
        life = {"life_flat":130 if slot=="Body Armour" else 90}
        bonus = {"rarity":15,"str_flat":30,"int_flat":30,"dex_flat":30}
        if slot=="Boots":
            role,core="mapping_boots",[{"move_speed":30},life,res]
        elif slot=="Gloves" and (v["melee_levels"] or v["attack_speed_inc"]>=12):
            role,core="melee_build",[{"melee_levels":2},{"attack_speed_inc":12,"phys_avg":10},{**life,**res}]
        elif slot=="Ring" and v["phys_avg"]>=10:
            role,core="attack_ring",[{"phys_avg":10},life,res]
            bonus["attack_speed_inc"]=5
        elif slot in ("Body Armour","Amulet") and v["spirit"]>=35:
            role,core="spirit_gear",[{"spirit":35},{**life,"energy_shield":300,"evasion":1000},res]
            bonus["crit"]=25
        else:
            role,core="defence",[life,res]
            if slot in ("Body Armour","Helmet","Gloves"):
                core.append({"evasion":1200 if slot=="Body Armour" else 450,
                             "armour":1200 if slot=="Body Armour" else 500,
                             "energy_shield":350 if slot=="Body Armour" else 180})
            if slot=="Belt":
                bonus["charm_slots"]=2
        # A second good resistance matters, but cannot fill a missing role requirement.
        bonus.update(res)
    else:
        return None
    matched, missing = [], []
    for group in core:
        hit = next((k for k,n in group.items() if v[k]>=n),None)
        if hit:
            matched.append(hit)
        else:
            missing.append(group)
    extra = [k for k,n in bonus.items() if v[k]>=n and k not in matched]
    utility = [k for k in ("decay","mana_kill","life_kill","life_hit","cast_speed_inc","impale_limit","herald",
                            "flammability","mana_flat","attack_speed_inc","crit_bonus","ignite")
               if v[k] and k not in matched+extra and not any(k in g for g in core)]
    if not missing:
        fit = "strong" if extra else "solid"
    elif len(matched)>=2 or len(matched)==1 and extra:
        fit = "mixed"
    else:
        fit = "weak"
    return dict(role=role, fit=fit, core=matched, extra=extra, secondary=utility, missing=missing)


def iron(item, stats, space):
    """Only nominate standalone expendable suffixes on already viable daggers."""
    if (item["flags"] or re.search(r"fractured|forgemark|unmodifiable|mirrored|corrupted|desecrated",item["raw"],re.I)
            or not re.fullmatch("daggers?",item["class"] or "",re.I)):
        return {"status":"blocked"}
    if not space or item["rarity"].casefold()!="rare":
        return {"status":"hold"}
    v = Counter(stats)
    if v["pdps"]<250 or (v["attack_levels"]<2 and v["melee_levels"]<3):
        return {"status":"hold"}
    if space["suffix"]:
        return {"status":"open_suffix"}
    for chunk in re.split(r"(?m)(?=^\{)",item["raw"]):
        header,_,body = chunk.partition("\n")
        if not header.startswith('{ Suffix Modifier "'):
            continue
        lines = [s for s in body.splitlines() if s and not s.startswith("----")]
        if len(lines)!=1:
            continue
        rolled = re.sub(r"(?<=\d)\(\d+-\d+\)", "",lines[0])
        for key in ("mana_kill","life_kill"):
            if re.fullmatch(EXTRA[key],rolled,re.I):
                return {"status":"review","replace":key}
    return {"status":"hold"}


def signal(listings=None, sales=None, cost=None):
    """Compare similar items only. An old listing is competition, never a sale."""
    offers=[]
    sold=[]
    for group,target,allowed in ((listings,offers,{"chaos","hours"}),(sales,sold,{"chaos"})):
        if group is None:
            continue
        if not isinstance(group,list) or not 1<=len(group)<=1000:
            raise ValueError("Invalid sample size.")
        for row in group:
            if not isinstance(row,dict) or set(row)-allowed:
                raise ValueError("Invalid price fields.")
            amount = row.get("chaos")
            if type(amount) not in (int,float) or not .000001<=amount<=1e9:
                raise ValueError("Invalid Chaos price.")
            if "hours" in row and (type(row["hours"]) not in (int,float) or not 0<=row["hours"]<=1e6):
                raise ValueError("Invalid listing age.")
            target.append(row)
    if not offers and not sold:
        raise ValueError("Supply comparable listings or sales.")
    if cost is not None and (type(cost) not in (int,float) or not 0<=cost<=1e9):
        raise ValueError("Invalid cost.")
    offers.sort(key=lambda x:x["chaos"])
    asks = [r["chaos"] for r in offers]
    deals = sorted(r["chaos"] for r in sold)
    # A large step can separate cheap comparables from a different gear tier.
    split = next((i for i in range(1,len(asks)) if asks[i]>=2.5*asks[i-1]),len(asks))
    floor = asks[:split]
    low = floor[min(2,(len(floor)-1)//4)] if len(asks)>=3 else None
    aged = [r for r in offers[:3] if "hours" in r]
    stale = sum(r["hours"]>=48 for r in aged)
    demand = "sales" if len(deals)>=3 else "limited_sales" if deals else "stale" if stale>=2 else "unknown"
    reliable = len(floor)>=3
    target = median(floor[:5]) if reliable else None
    if stale>=2 and reliable:
        target = min(target, floor[0])
    if len(deals)>=3:
        # A few much cheaper current alternatives still cap a historical sale benchmark.
        ceiling = target if target is not None else (asks[0] if asks else median(deals))
        target = min(ceiling,median(deals))
    basis = min(low,target) if target is not None and low is not None else target
    if basis is None and low is not None and cost is not None and low<=cost:
        # A fragmented market can still warn against spending, never promise upside.
        basis = low
    margin = round(basis-cost,6) if cost is not None and basis is not None else None
    decision = ("skip" if margin is not None and margin<=0 else
                "review" if stale>=2 or len(deals)<3 or not reliable else "supported")
    return dict(samples=len(asks), median=median(asks) if len(asks)>=3 else None,
                cheap_count=split, gap=split<len(asks), low=low, stale=stale, dated=len(aged),
                sales=len(deals), sold_median=median(deals) if deals else None,
                demand=demand, target=target, basis=basis, margin=margin, decision=decision)
