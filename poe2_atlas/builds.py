"""Versioned, local snapshots of a manually saved PoB XML."""
from contextlib import closing
from hashlib import sha256
import json
import sqlite3
import xml.etree.ElementTree as ET

from .parser import parse_build
from .catalog import GUIDES, HERE, POB

HISTORY = HERE / "atlas_history.sqlite"
from .settings import BUILD as PERSONAL, DEMO
STATS = {"Life", "Mana", "Spirit", "SpiritUnreserved", "EnergyShield", "Evasion", "Armour",
         "FireResist", "ColdResist", "LightningResist", "ChaosResist"}


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def read_build(path):
    if not path.is_file():
        raise ValueError("Set ATLAS_BUILD to a saved PoB2 XML or use the demo command.")
    signature = digest(path)
    c = parse_build(path, is_demo=path.resolve() == DEMO.resolve())
    stats = {x.get("stat"): float(x.get("value")) for x in ET.parse(path).findall("Build/PlayerStat")
             if x.get("stat") in STATS and x.get("value") is not None}
    if signature != digest(path):
        raise ValueError("The PoB file changed while Atlas was reading it. Retry after saving.")
    equipment = {**c["equipment"], **c["other_weapons"]}
    links = {}
    for row in c["skills"] or []:
        if not row["enabled"] or not row["gems"] or not row["gems"][0]["enabled"]:
            continue
        gem, *supports = row["gems"]
        sets = "".join(k for k, v in row["weapon_sets"].items() if v and k in ("1", "2"))
        origin = row["slot"] or row["source"] or "gem"
        def display(g):
            return f"{g['name']}@{g['level']}" + (f"+{g['quality']}%" if g["quality"] else "")
        links.setdefault(gem["name"], []).append(
            [sets, origin, display(gem).split("@")[-1], *[display(g) for g in supports if g["enabled"]]])
    tree = c["passives"] or {}
    separate = tree.get("weapon_sets") or {}
    shared = set(tree.get("nodes") or [])
    for ids in separate.values():
        shared.difference_update(ids or [])
    warnings = []
    if stats.get("SpiritUnreserved", 0) < 0:
        warnings.append("PoB reports negative unreserved Spirit. Check which skills are active in game.")
    duplicates = [k for k, v in links.items() if len(v)>1 and k != "Dagger Stab"]
    if duplicates:
        warnings.append("Check the sources of duplicate XML groups for " + ", ".join(duplicates))
    if "Weapon 1 Swap" in equipment and "Weapon 2 Swap" not in equipment:
        warnings.append("Set II has no off-hand item in the XML. Check whether it shares one in game.")
    return dict(saved=c["source_saved_at"], demo=c["demo"], level=c["level"], ascendancy=c["ascendancy"],
                tree=tree.get("tree_version"), active_set=c["active_weapon_set"], attributes=c["attributes"],
                pob_stats=stats, gear={k:v["name"] for k,v in equipment.items()}, links=links, warnings=warnings,
                nodes={"common":sorted(shared), **{k:sorted(v or []) for k,v in separate.items()}},
                items={k:v["raw"] for k,v in equipment.items()}, signature=signature)


def brief(s):
    return {k:v for k,v in s.items() if k not in ("nodes","items","signature")}


def diff(old, new):
    changes = {}
    for field in ("level","ascendancy","tree","active_set"):
        if old[field] != new[field]:
            changes[field] = [old[field], new[field]]
    for field in ("attributes","pob_stats","gear","links","nodes"):
        a, b = old[field], new[field]
        result = {}
        for key in sorted(a.keys() | b.keys()):
            if field == "gear" and old["items"].get(key) != new["items"].get(key) and a.get(key)==b.get(key):
                result[key] = [b[key], "item text changed"]
            if a.get(key) == b.get(key):
                continue
            if field == "nodes":
                before, after = set(a.get(key, [])), set(b.get(key, []))
                result[key] = dict(added=sorted(after-before), removed=sorted(before-after))
            else:
                result[key] = [a.get(key), b.get(key)]
        if result:
            changes[field] = result
    return changes


def record(path=PERSONAL, history=HISTORY):
    snapshot = read_build(path)
    history.parent.mkdir(parents=True,exist_ok=True)
    with closing(sqlite3.connect(history)) as db, db:
        db.execute("BEGIN IMMEDIATE")
        db.execute("""CREATE TABLE IF NOT EXISTS snapshots(
            id INTEGER PRIMARY KEY, profile TEXT, data TEXT NOT NULL)""")
        key = str(path.resolve())
        last = db.execute("SELECT id,data FROM snapshots WHERE profile=? ORDER BY id DESC LIMIT 1", (key,)).fetchone()
        if last and not diff(json.loads(last[1]), snapshot):
            return dict(saved=snapshot["saved"], id=last[0], status="unchanged")
        row = db.execute("INSERT INTO snapshots(profile,data) VALUES (?,?)", (key,json.dumps(snapshot,ensure_ascii=False)))
        return dict(saved=snapshot["saved"], id=row.lastrowid, status="recorded" if last else "baseline",
                    changes=diff(json.loads(last[1]),snapshot) if last else None, warnings=snapshot["warnings"])


def changes(path=PERSONAL, history=HISTORY):
    current = read_build(path)
    previous = None
    if history.exists():
        with closing(sqlite3.connect(history.resolve().as_uri()+"?mode=ro", uri=True)) as db:
            rows = db.execute("SELECT data FROM snapshots WHERE profile=? ORDER BY id DESC LIMIT 2",
                              (str(path.resolve()),))
            for (data,) in rows:
                candidate = json.loads(data)
                if diff(candidate, current):
                    previous = candidate
                    break
    return dict(saved=current["saved"], demo=current["demo"], prior=previous and previous["saved"],
                changes=diff(previous,current) if previous else None, warnings=current["warnings"])


def match_guides(s):
    have = set(s["gear"].values()) | set(s["links"])
    results = []
    for g in json.loads(GUIDES.read_text(encoding="utf-8")):
        anchors = set(g["anchors"])
        results.append(dict(name=g["name"], patch=g["patch"], ascendancy=g["ascendancy"],
                            same_ascendancy=g["ascendancy"] == s["ascendancy"],
                            found=sorted(anchors & have), missing=sorted(anchors-have), source=g["url"]))
    results.sort(key=lambda r:(not r["same_ascendancy"],len(r["missing"]),-len(r["found"])))
    return dict(saved=s["saved"], demo=s["demo"], guides=results)
