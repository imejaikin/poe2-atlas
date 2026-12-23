"""Read-only parsing of manually provided items and PoB2 XML."""
from datetime import datetime
import os
import re
import xml.etree.ElementTree as ET

SLOT_LABELS = {
    "Gloves": r"gloves|gauntlets|mitts|bracers|перчатки|рукавицы",
    "Helmet": r"helmets?|helms?|hoods?|crowns?|circlets?|шлемы?|головные уборы",
    "Body Armour": r"body armou?r|robes?|vestments?|доспехи|нательные доспехи|броня",
    "Boots": r"boots|greaves|сапоги|ботинки",
    "Belt": r"belts?|пояса?",
    "Ring": r"rings?|кольца|кольцо",
    "Amulet": r"amulets?|амулеты?",
    "Charm": r"charms?|талисманы?",
    "Flask": r"flasks?|флаконы?",
    "Weapon": (r"wands?|sceptres?|scepters?|staves|staff|bows?|crossbows?|quarterstaves|"
               r"spears?|daggers?|кинжалы?|claws?|maces?|axes?|swords?|flails?|"
               r"(?:one|two) hand (?:maces|axes|swords)|(?:боевые )?посохи|жезлы|луки|арбалеты|копья"),
    "Offhand": r"shields?|bucklers?|quivers?|focus|foci|щиты|колчаны|фокусы",
}
ATTRS = {
    "str": r"strength|str|сил[аыу]|сил\.",
    "dex": r"dexterity|dex|ловкост[ьи]|ловк\.?",
    "int": r"intelligence|int|интеллект[ау]?|инт\.?",
}
DEFENCES = {
    "armour": r"armou?r|броня",
    "evasion": r"evasion(?: rating)?|уклонение|рейтинг уклонения",
    "energy_shield": r"energy shield|энергетический щит",
    "runic_ward": r"runic ward|руническ(?:ая защита|ий оберег)",
    "spirit": r"spirit|дух",
}
SECTION = re.compile(r"-{4,}")
RARITY = re.compile(r"(?:rarity|редкость):\s*(.+)", re.I)
ITEM_CLASS = re.compile(r"(?:item class|класс предмета|класс):\s*(.+)", re.I)
STATUS = re.compile(
    r"(?:unidentified|неопознано|неопознанный|corrupted|осквернено|twice corrupted|"
    r"mirrored|отражено|sanctified|split|повреждено)", re.I)
METADATA = re.compile(
    r"(?:quality(?: \(.+\))?|качество(?: \(.+\))?|sockets|гн[её]зда|разъ[её]мы|"
    r"item level|уровень предмета|charm slots|physical damage|elemental damage|chaos damage|"
    r"critical hit chance|critical strike chance|attacks per second|weapon range|block chance|"
    r"шанс блока|физический урон|урон от стихий|шанс критического удара|атак в секунду|"
    r"reload time|base type id|variant(?: .*)?|prefix|suffix|crafted|levelreq|unique id|"
    r"league|catalyst(?:quality)?|selected variant|has variant(?: .*)?|limited to|radius|"
    r"talisman tier|unreleased):", re.I)


def as_int(value):
    return int(value) if value and re.fullmatch(r"\d+", value) else None


def current_time(timestamp=None):
    stamp = datetime.now() if timestamp is None else datetime.fromtimestamp(timestamp)
    return stamp.astimezone().isoformat(timespec="seconds")


def slot_type(label, suffix=False):
    for slot, aliases in SLOT_LABELS.items():
        pattern = rf"(?:^| )(?:{aliases})$" if suffix else rf"^(?:{aliases})$"
        if re.search(pattern, label.strip(), re.I):
            return slot
    return None


def slot_family(slot):
    return re.sub(r" [123]$", "", slot) if not slot.startswith("Weapon ") else "Weapon"


def lines_of(raw):
    return [line.strip() for line in raw.splitlines() if line.strip()]


def base_stat(line):
    for stat, names in DEFENCES.items():
        match = re.fullmatch(rf"(?:{names}):\s*([\d, ]+)(?:\s+\([^)]*\))?", line, re.I)
        if match:
            return stat, int(re.sub(r"[ ,]", "", match[1]))
    return None


def parse_requirements(lines):
    requirements = {}
    unknown = []
    fields = {"level": r"level|lvl|уров(?:ень|ня|\.)", **ATTRS}
    for line in lines:
        if match := re.match(r"(?:requires class\s+|требуется класс:\s*)(.+)", line, re.I):
            requirements["class"] = match[1].strip()
        elif match := re.fullmatch(r"LevelReq:\s*(\d+)", line, re.I):
            requirements["level"] = int(match[1])
        elif match := re.match(r"(?:requires|требования|требуется|требует)\b\s*:?\s*(.*)", line, re.I):
            body = match[1]
            for part in filter(None, (p.strip() for p in re.split(r"[,;]", body))):
                for key, names in fields.items():
                    field = re.fullmatch(rf"(?:({names})\s*:?\s*(\d+)|(\d+)\s+(?:{names}))", part, re.I)
                    if field:
                        requirements[key] = int(field[2] or field[3])
                        break
                else:
                    unknown.append(part)
    return requirements, unknown


MOD_TYPES = {
    "move_speed": r"({n})% (?:increased movement speed|(?:повышение|увеличение) скорости передвижения)",
    "phys_inc": r"({n})% (?:increased physical damage|увеличение физического урона)",
    "melee_levels": r"\+({n}) (?:to level of all melee skills|к уровню всех умений ближнего боя)",
    "life_flat": r"\+({n}) (?:to maximum life|к максимуму здоровья|к максимальному запасу здоровья)",
    "mana_flat": r"\+({n}) (?:to maximum mana|к максимуму маны)",
    "es_flat": r"\+({n}) (?:to maximum energy shield|к максимуму энергетического щита)",
    "attack_speed_inc": r"({n})% (?:increased attack speed|увеличение скорости атаки|увеличение скорости атак)",
    "cast_speed_inc": r"({n})% (?:increased cast speed|увеличение скорости сотворения чар)",
    "spell_damage_inc": r"({n})% (?:increased spell damage|увеличение урона от чар)",
    "reduced_requirements": r"({n})% (?:reduced attribute requirements|снижение требований к характеристикам)",
    "life_flask_recovery_inc": r"({n})% (?:increased life recovery from flasks|увеличение восстановления здоровья от флаконов)",
    "mana_flask_recovery_rate_inc": r"({n})% (?:increased mana recovery rate from flasks|повышение скорости восстановления маны от флакона)",
    "charm_charge_gain_inc": r"({n})% (?:increased charm charges gained|увеличение количества получаемых зарядов оберегов)",
    "charm_slots": r"(?:has ({n}) charm slots?|имеет ({n}) ячейк[уи] для оберегов)",
    **{f"{key}_flat": rf"\+({{n}}) (?:to|к) (?:{names})" for key, names in ATTRS.items()},
    **{f"{key}_res": rf"\+({{n}})% (?:to {key} resistance|к сопротивлению (?:{translation}))"
       for key, translation in {"fire": "огню", "cold": "холоду", "lightning": "молнии", "chaos": "хаосу"}.items()},
    "all_elem_res": r"\+({n})% (?:to all elemental resistances|ко всем сопротивлениям стихиям)",
}
MOD_PATTERNS = {key: re.compile(pattern.replace("{n}", r"\d+(?:[.,]\d+)?"), re.I)
                for key, pattern in MOD_TYPES.items()}
VARIANT_KEYS = ("variant", "variantAlt", "variantAlt2", "variantAlt3", "variantAlt4", "variantAlt5")


def parse_mod(line, kind, variants):
    tags = re.findall(r"\{([^{}]*)\}", line)
    chosen_variants = {variants[key] for key in VARIANT_KEYS if variants.get(key)}
    for tag in tags:
        key, sep, values = tag.partition(":")
        if sep and key == "variant" and chosen_variants and not chosen_variants.intersection(values.split(",")):
            return None
    # Roll ranges, variant-dependent values, and augmented properties stay visible.
    clean = re.sub(r"\{[^{}]*\}", "", line).strip()
    clean = re.sub(r"\s+\((?:implicit|enchant|rune|fractured|desecrated|"
                   r"implicit modifier|неявный|руна|зачарование|осквернённый|расколотый)\)$",
                   "", clean, flags=re.I)
    mod = {"text": clean, "raw": line, "kind": kind}
    uncertain = ("variant:", "version:", "group:", "base:", "range:", "corruptedRange:",
                 "valueScalar:", "mutated", "crafted")
    if any(tag.startswith(uncertain) for tag in tags):
        mod["needs_manual_review"] = True
    else:
        # Advanced clipboard text puts a roll range directly after the actual value.
        rolled = re.sub(r"(?<=\d)\(-?\d+(?:[.,]\d+)?--?\d+(?:[.,]\d+)?\)", "", clean)
        for key, pattern in MOD_PATTERNS.items():
            if match := pattern.fullmatch(rolled):
                value = next(group for group in match.groups() if group is not None)
                mod.update(stat=key, value=float(value.replace(",", ".")))
                break
    return mod


def parse_item(raw, variants=None):
    lines = lines_of(raw)
    rarities = [i for i, line in enumerate(lines) if RARITY.fullmatch(line)]
    if len(rarities) > 1:
        raise ValueError("Вставляйте по одному предмету за раз.")
    if not rarities or rarities[0] + 1 == len(lines):
        raise ValueError("Ожидается текст предмета со строкой Rarity или Редкость.")
    rarity_index = rarities[0]
    item_class = next((match[1] for line in lines[:rarity_index]
                       if (match := ITEM_CLASS.fullmatch(line))), None)
    rarity = RARITY.fullmatch(lines[rarity_index])[1]
    name = lines[rarity_index + 1]
    rest = lines[rarity_index + 2:]
    two_names = re.fullmatch(r"rare|unique|редкий|редкая|редкое|уникальный|уникальная|уникальное",
                             rarity, re.I)
    base = name
    if two_names and rest and not (SECTION.fullmatch(rest[0]) or ":" in rest[0] or STATUS.fullmatch(rest[0])):
        base = rest.pop(0)
    requirements, unknown_requirements = parse_requirements(rest)
    properties, mods, flags = {}, [], []
    implicit_count = None
    clipboard_kind = None
    for line in rest:
        if match := re.fullmatch(r"Implicits:\s*(\d+)", line, re.I):
            implicit_count = int(match[1])
        elif SECTION.fullmatch(line):
            clipboard_kind = None
        elif re.fullmatch(r"\{\s*(?:implicit(?: modifier)?|собственное свойство)\b.*\}", line, re.I):
            clipboard_kind = "implicit"
        elif re.fullmatch(r"\{\s*(?:prefix|suffix|префикс|суффикс)\b.*\}", line, re.I):
            clipboard_kind = "explicit"
        elif stat := base_stat(line):
            properties[stat[0]] = stat[1]
        elif STATUS.fullmatch(line):
            flags.append(line)
        elif (METADATA.match(line)
              or re.match(r"(?:requires|требования|требуется|требует)\b", line, re.I)):
            continue
        else:
            kind = "implicit" if implicit_count else "explicit" if implicit_count is not None else (
                clipboard_kind or "visible")
            for label, pattern in {"rune": r"\{rune\}|\((?:rune|руна)\)$",
                                   "implicit": r"\((?:implicit|неявный)\)$",
                                   "enchant": r"\{enchant\}|\((?:enchant|зачарование)\)$"}.items():
                if re.search(pattern, line, re.I):
                    kind = label
                    break
            if implicit_count:
                implicit_count -= 1
            if mod := parse_mod(line, kind, variants or {}):
                mods.append(mod)
    return {"name": name, "base": base, "class": item_class, "rarity": rarity,
            "slot_type": slot_type(item_class) if item_class else slot_type(base, suffix=True),
            "properties": properties, "requirements": requirements,
            "unparsed_requirements": unknown_requirements, "flags": flags, "mods": mods, "raw": raw}


def selected(parent, tag, attr):
    children = parent.findall(tag)
    if not children:
        return parent
    value = parent.get(attr)
    if value is not None:
        return next((child for child in children if child.get("id") == value), None)
    return children[0] if len(children) == 1 else None


def node_list(value):
    return [int(node) for node in value.split(",") if node.strip().isdigit()] if value is not None else None


def weapon_setting(item_set, items):
    for node in (item_set, items):
        if node is not None:
            if "weaponSet" in node.attrib:
                return as_int(node.get("weaponSet"))
            if node.get("useSecondWeaponSet") in {"true", "false"}:
                return 2 if node.get("useSecondWeaponSet") == "true" else 1
    return None


def weapon_number(slot):
    if not re.match(r"^Weapon [12](?: |$)", slot):
        return None
    return 3 if " Set 3" in slot else 2 if " Swap" in slot else 1


def parse_build(path, is_demo=False):
    with path.open("rb") as source:
        timestamp = os.fstat(source.fileno()).st_mtime
        root = ET.parse(source).getroot()
    build = root.find("Build")
    if root.tag != "PathOfBuilding2" or build is None:
        raise ValueError("Ожидается сохранённый XML с корнем PathOfBuilding2 и секцией Build.")
    tree = root.find("Tree")
    spec = None
    if tree is not None:
        specs = tree.findall("Spec")
        index = as_int(tree.get("activeSpec"))
        if index is None and len(specs) == 1:
            index = 1
        if index and index <= len(specs):
            spec = specs[index - 1]
    items = root.find("Items")
    item_set = selected(items, "ItemSet", "activeItemSet") if items is not None else None
    weapon_set = weapon_setting(item_set, items) if item_set is not None else None
    equipped, other_weapons, unknown = {}, {}, []
    if item_set is not None:
        by_id = {node.get("id"): node for node in items.findall("Item")}
        slots = [(slot.get("name"), slot.get("itemId"), slot.get("active"))
                 for slot in item_set.findall("Slot")]
        if spec is not None:
            slots += [(f"Jewel Socket {slot.get('nodeId')}", slot.get("itemId"), None)
                      for slot in spec.findall("Sockets/Socket")]
        for slot, item_id, active in slots:
            if not slot or not item_id or item_id == "0":
                continue
            if item_id not in by_id:
                unknown.append(f"{slot}: отсутствует Item id={item_id}")
                continue
            node = by_id[item_id]
            raw = (node.text or "").strip()
            try:
                item = parse_item(raw, node.attrib)
            except ValueError:
                item = {"name": f"Item #{item_id}", "base": None, "raw": raw, "mods": [],
                        "requirements": {}, "properties": {}, "slot_type": None}
                unknown.append(f"{slot}: не распознан текст Item id={item_id}")
            if slot.startswith(("Charm ", "Flask ")):
                item["effect_enabled_in_pob"] = active == "true"
            number = weapon_number(slot)
            target = equipped if number is None or number == weapon_set else other_weapons
            target[slot] = item
    skills = root.find("Skills")
    skill_set = selected(skills, "SkillSet", "activeSkillSet") if skills is not None else None
    groups = []
    main_group = as_int(build.get("mainSkillIndex") or build.get("mainSocketGroup"))
    if skill_set is not None:
        for index, group in enumerate(skill_set.findall("Skill"), start=1):
            if group.get("removed") == "true":
                continue
            gems = []
            for gem in group.findall("Gem"):
                name = gem.get("nameSpec") or gem.get("gemId") or gem.get("skillId")
                identity = "/".join(filter(None, (gem.get("gemId"), gem.get("skillId"))))
                role = ("support" if re.search(r"(?:/SupportGem|(?:^|/)Support)", identity, re.I)
                        else "skill" if re.search(r"/SkillGem", gem.get("gemId", ""), re.I)
                        else "unknown")
                gems.append({"name": name, "role": role, "level": as_int(gem.get("level")),
                             "quality": as_int(gem.get("quality")), "enabled": gem.get("enabled") != "false"})
            groups.append({"main": index == main_group, "enabled": group.get("enabled") != "false",
                           "slot": group.get("slot"), "source": group.get("source"), "label": group.get("label"),
                           "weapon_sets": {str(n): group.get(f"set{n}") != "false" for n in (1, 2, 3)},
                           "gems": gems})
    stats = {node.get("stat"): node.get("value") for node in build.findall("PlayerStat")}
    attrs = {key: as_int(stats.get(key.title())) for key in ATTRS}
    char = {"source": str(path.resolve()), "demo": is_demo,
            "source_saved_at": current_time(timestamp), "imported_at": current_time(),
            "name": build.get("characterName"),
            "level": as_int(build.get("level")), "class": build.get("className"),
            "level_auto": build.get("characterLevelAutoMode") == "true",
            "ascendancy": build.get("ascendClassName") or None, "active_weapon_set": weapon_set,
            "item_set": item_set.get("title") if item_set is not None else None,
            "skill_set": skill_set.get("title") if skill_set is not None else None,
            "attributes": attrs, "equipment": equipped, "other_weapons": other_weapons,
            "skills": groups if skill_set is not None else None,
            "passives": None if spec is None else {
                "tree_version": spec.get("treeVersion"), "nodes": node_list(spec.get("nodes")),
                "weapon_sets": {child.tag[-1]: node_list(child.get("nodes"))
                                for child in spec if re.fullmatch(r"WeaponSet[123]", child.tag)},
                "masteries_ids": spec.get("masteryEffects"),
            }}
    missing = {"name": "имя персонажа", "level": "уровень", "class": "класс",
               "ascendancy": "восхождение", "active_weapon_set": "активный набор оружия",
               "skills": "активный набор умений"}
    char["missing"] = [label for key, label in missing.items() if char[key] is None]
    char["missing"] += ["характеристика " + key for key, value in attrs.items() if value is None]
    if item_set is None:
        char["missing"].append("активный набор экипировки")
    if spec is None or char["passives"]["nodes"] is None:
        char["missing"].append("список выделенных пассивок")
    elif char["passives"]["nodes"]:
        char["missing"].append("названия пассивок (XML содержит ID)")
    char["missing"] += unknown
    return char
