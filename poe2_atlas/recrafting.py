"""Conservative resale alternatives for standard rare items with advanced English mods."""
import re

# Basic Forgemarks cap the ITEM level. Greater/Perfect filter the MODIFIER level.
# https://exalted.gg/poe2/Scarlet_Hide, https://poe2db.tw/us/Forgemarks
HIDE = ("Scarlet Hide", "Incurable Hide", "Undying Hide")
IRON = ("Crimson Iron", "Sanguine Iron", "Sovereign Iron")
GOLD = ("Vermilion Gold", "Auric Gold", "Eternal Gold")
GRADES = ((1, 64), (35, None), (50, None))
HEADER = re.compile(r'^\{\s*(Prefix|Suffix) Modifier "([^"]+)"[^}\n]*\}$', re.I)
LOCKED = re.compile(r'fractured|forgemark|bloodmark|unmodifiable|mirrored|corrupted|desecrated|'
                    r'sanctified|unidentified|modifier[s]? allowed|split item', re.I)


def weak_mods(raw, role):
    """Only mark whole, standalone, known low-impact mods. Never split hybrids."""
    candidates = []
    for block in re.split(r"(?m)(?=^\{)", raw):
        header, _, body = block.partition("\n")
        match = HEADER.fullmatch(header)
        if not match:
            continue
        lines = body.split("----", 1)[0].strip().splitlines()
        if len(lines) != 1:
            continue
        line = re.sub(r"(?<=\d)\([\d.]+-[\d.]+\)", "", lines[0].strip())
        side = match[1].lower()
        if side == "suffix":
            regen = re.fullmatch(r"(\d{1,3}(?:\.\d+)?) Life Regeneration per second", line, re.I)
            bad = ((regen and float(regen[1]) < 5)
                   or re.fullmatch(r"\d+% reduced (?:Ignite|Chill|Freeze|Shock) Duration on you", line, re.I)
                   or re.fullmatch(r"\d+% increased Light Radius", line, re.I)
                   or role in ("physical_dagger", "caster") and
                   re.fullmatch(r"Gain \d+ (?:Mana|Life) per enemy killed", line, re.I))
        else:
            bad = (role in ("defence", "mapping_boots", "melee_build", "attack_ring")
                   and re.fullmatch(r"\+(?:[1-9]|[1-3]\d) to maximum Mana", line, re.I))
        if bad:
            candidates.append(dict(side=side, name=match[2], text=line))
    return candidates


def options(item, fit, space, ilvl, stats):
    if (not fit or not space or item["flags"] or not 1 <= ilvl <= 100
            or item["rarity"].casefold() != "rare" or LOCKED.search(item["raw"])):
        return []
    raw = item["raw"]
    # Require ordinary advanced affixes, including when a modifier has a special origin.
    headers = [s for s in raw.splitlines() if s.startswith("{") and not re.match(
        r"^\{\s*(?:Implicit|Rune|Enchant) Modifier\b", s, re.I)]
    if len(headers) != 6-sum(space.values()) or not all(HEADER.fullmatch(h) for h in headers):
        return []
    slot, role = item["slot_type"], fit["role"]
    if slot in ("Helmet", "Body Armour", "Gloves", "Boots", "Belt"):
        materials = HIDE
        bone = "Preserved Collarbone" if slot == "Belt" else "Preserved Rib"
    elif slot in ("Ring", "Amulet"):
        materials, bone = GOLD, "Preserved Collarbone"
    elif slot == "Weapon" and role in ("physical_dagger", "caster", "minions"):
        materials, bone = IRON, "Preserved Jawbone"
    else:
        return []
    battle = (role == "physical_dagger" and stats.get("pdps", 0) >= 250
              and not stats.get("attack_levels") and not stats.get("melee_levels")
              and not re.search("level of .*skills", raw, re.I))
    if len(fit["core"]) < 2 and not battle:
        return []
    routes = []
    def add(key, kind, parts, **info):
        routes.append(dict(id=key, kind=kind, materials=parts, **info))

    weak = weak_mods(raw, role)
    if weak:
        for name, (minimum, maximum) in zip(materials, GRADES):
            if ilvl < minimum or maximum and ilvl > maximum:
                continue
            add(name.lower().replace(" ", "_"), "forgemark", {name:len(weak)}, replace=weak,
                min_mod_level=minimum, max_ilvl=maximum, excluded_basic=materials[0] if ilvl>64 else None,
                steps=["mark_all_before_reforge", "reforge_once", "random_fractured"])
    # Never present full-item Desecration as targeted removal.
    if sum(space.values()) and len(fit["core"]) >= 2:
        add("well", "well", {bone:1}, removal="none")
        if all(space.values()):
            add("well_suffix", "well_suffix", {bone:1, "Omen of Dextral Necromancy":1}, removal="none")
        add("well_echo", "well_echo", {bone:1, "Omen of Abyssal Echoes":1}, removal="none")
    elif weak and not sum(space.values()):
        add("well_risk", "well_risk", {bone:1}, removal="random_modifier")
    if battle and ilvl >= 72 and any(m["side"]=="suffix" for m in weak):
        add("battle", "battle", {"Perfect Essence of Battle":1, "Omen of Dextral Crystallisation":1},
            removal="random_suffix", target="+2 to Level of all Attack Skills")
    return routes


def estimate(cost=None, as_is=None, success=None, failure=None, chance_pct=None):
    """Net sale proceeds in chaos. Probability is supplied for the whole outcome."""
    for n in (cost, as_is, success, failure, chance_pct):
        if n is not None and (type(n) not in (int,float) or not 0 <= n <= 1e9):
            raise ValueError("Check scenario values.")
    if chance_pct is not None and chance_pct > 100:
        raise ValueError("Use probability from 0 to 100.")
    if success is not None and failure is not None and failure > success:
        raise ValueError("Failure proceeds cannot exceed success proceeds.")
    result = dict(cost=cost, as_is=as_is, success=success, failure=failure, chance_pct=chance_pct,
                  break_even=None, upside=None, threshold_pct=None, expected_delta=None, decision="unknown",
                  failure_delta=None, max_spend=None, loss_chance_pct=None)
    if None not in (as_is,success,failure,chance_pct):
        expected = failure + (success-failure)*chance_pct/100
        # A negative ceiling means the gamble loses even with free materials.
        result["max_spend"] = round(expected-as_is,8)
    if cost is None or as_is is None:
        return result
    total = as_is + cost
    result.update(break_even=round(total,8))
    if failure is not None:
        result["failure_delta"] = round(failure-total,8)
    if success is None:
        return result
    upside = round(success-total,8)
    result.update(upside=upside, decision="skip" if upside <= 0 else "review")
    if failure is None:
        return result
    if result["failure_delta"] >= 0:
        result["threshold_pct"] = 0
    elif upside >= 0 and success > failure:
        result["threshold_pct"] = round(100*max(0,total-failure)/(success-failure),6)
    if chance_pct is not None:
        delta = round(expected-total,8)
        result["loss_chance_pct"] = (100 if upside < 0 else
                                     round(100-chance_pct,6) if result["failure_delta"] < 0 else 0)
        result.update(expected_delta=delta, decision="skip" if delta<=0 else "positive_scenario")
    return result


def price_routes(row, quotes, scenarios):
    basis = (row.get("market") or {}).get("target")
    choices = row["routes"]
    if scenarios.keys() - {route["id"] for route in choices}:
        raise ValueError("Unavailable craft route for this item.")
    for route in choices:
        prices = {k:quotes.get(k) for k in route["materials"]}
        total = None if None in prices.values() else round(sum(
            n*prices[k] for k,n in route["materials"].items()),8)
        fields = {"as_is":basis, "cost":total, **scenarios.get(route["id"], {})}
        route.update(unit_chaos=prices, cost_source="manual" if "cost" in scenarios.get(route["id"], {})
                     else "poe.ninja" if total is not None else "unknown", economics=estimate(**fields))
