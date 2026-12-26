"""Paired, reproducible PoB runs. Never infer a missing set from the other one."""
from copy import deepcopy
import math

from . import engine, optimizer

METRICS = {"dps":"TotalDPS", "combined":"CombinedDPS", "poison":"TotalPoisonDPS", "life":"Life", "es":"EnergyShield", "evasion":"Evasion"}


def prepare(path, skill, *, share_weapons=False, force=False, enemy="saved", disable_blind=False):
    snapshot, xml = engine.load(path)
    if snapshot["demo"]:
        raise ValueError("A personal save is required.")
    assumptions = []
    if disable_blind:
        engine.config(xml, "conditionEnemyBlinded","boolean","false")
        assumptions.append("Enemy blinded flag disabled for comparison.")
    conditions = [v.get("name") for v in engine.active(xml,"Config","ConfigSet").findall("Input")
                  if v.get("boolean")=="true" and v.get("name","").startswith("condition")]
    if share_weapons:
        for slot in ("Weapon 1","Weapon 2"):
            engine.get_slot(xml, slot, 2).set("itemId", engine.get_slot(xml, slot, 1).get("itemId","0"))
        assumptions.append("Set II uses both weapon slots from set I.")
    _, group = engine.skill_group(xml, skill)
    roots = []
    for n in (1,2):
        if engine.get_slot(xml, "Weapon 1", n).get("itemId") in (None,"","0"):
            raise ValueError("Missing weapons. Confirm shared equipment before comparing the sets.")
        if force and group.get(f"set{n}") == "false":
            assumptions.append(f"Skill enabled for this simulation on set {n}.")
        roots.append(engine.scenario(xml, skill, n, force=force, enemy=enemy))
    return snapshot, roots, dict(snapshot=snapshot["signature"],saved=snapshot["saved"], skill=skill, enemy=enemy,
        assumptions=assumptions, conditions=conditions, warnings=snapshot["warnings"],
        scope="One skill only. TotalDPS and CombinedDPS can differ. Check other skills, triggers and unsupported modifiers.")


def run(roots, skill, probes=None):
    rows = engine.calculate(roots, probes=probes)
    for i, (row, root) in enumerate(zip(rows, roots, strict=True)):
        engine.validate(row, root, skill, i%2+1, False)
    return rows


def summary(row):
    values = {k:round(row[k], 3) for k in engine.METRICS if k in row}
    return dict(call_id=row.get("call_id"),set=row["set"], values=values, weapons=row["weapons"],
                issues=optimizer.constraints(row,1,-200,0), unparsed=row.get("unparsed",{}))


def compare(before, after):
    """Report inherited problems separately, even if a swap does not worsen them."""
    result = []
    for base, row in zip(before, after, strict=True):
        changes = engine.delta(base,row)
        for optional in ("TotalPoisonDPS","TotalDotDPS","ImpaleDPS"):
            if optional in base and optional not in row:
                changes[optional] = -round(base[optional],3)
        issues = optimizer.constraints(row,1,-200,0)
        worse = []
        for key in issues:
            def deficit(r):
                if key in ("Str","Dex","Int"):
                    return r.get("Req"+key,math.inf)-r.get(key,-math.inf)
                return (1 if key=="Life" else 0)-r.get(key,-math.inf)
            if not math.isfinite(deficit(row)) or deficit(row)>max(0,deficit(base)):
                worse.append(key)
        result.append(dict(before_id=base.get("call_id"),after_id=row.get("call_id"),set=row["set"], delta=changes, dps=round(row["TotalDPS"],3),
                           issues=issues, worsened=worse))
    return result


def status(sets):
    if any(s["worsened"] for s in sets):
        return "blocked"
    return "review" if any(s["issues"] or s["delta"].get("TotalPoisonDPS",0)<0
                           or s["delta"].get("TotalDPS",0)<0 for s in sets) else "checked"


def copies(roots):
    return [deepcopy(r) for r in roots]
