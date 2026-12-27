"""Bounded build questions and independently checkable recommendations."""
import json
import os
from pathlib import Path
import re
import subprocess

from . import proofs

GOALS = ("clear", "boss", "defence")
TOPICS = {
    "spirit": (r"spirit|дух|резерв|герольд|хералд|herald", ("spirit", "duplicate")),
    "resistance": (r"resist|резист|сопротив", ("resistance",)),
    "supports": (r"support|сап[п]?орт|поддерж|гем|gem|камн", ("incompatible","category","duplicate")),
    "sets": (r"\b(?:weapon )?sets?\b|\bсет[аыу]?\b|комплект|набор|оружи", ("unused_set","buff_set","weapon_type","duplicate","unassigned","weapon")),
    "clear": (r"clear|map speed|зачист|пачк", ()),
    "boss": (r"boss|босс", ()),
    "defence": (r"defen[cs]e|surviv|защит|выжив", ()),
    "start": (r"upgrade|first|what next|improve|diagnos|улучш|сначала|перв|дальше|диагност", ()),
}
PRIORITY = ("spirit","requirement","incompatible","weapon","duplicate","category","unassigned","resistance")


def diagnose(audit, question=""):
    """Match a narrow question to actual findings. Never invent a cause."""
    text = question.strip().casefold()
    topics = [k for k,(pattern,_) in TOPICS.items() if re.search(pattern,text) and k!="start"]
    if len(topics)>1 and "resistance" in topics and "defence" in topics:
        topics.remove("defence")
    if not text or (not topics and re.search(TOPICS["start"][0],text)):
        topics = ["start"]
    if re.search(r"price|worth|how much|цен[ау]|сколько стоит|продать|сколько хаос",text):
        topics = []
    topic = topics[0] if len(topics)==1 else "unknown"
    result = dict(topic=topic, status="insufficient", evidence=[], next=None)
    if topic=="unknown":
        return result
    if topic in GOALS:
        return dict(result, status="needs_candidates", next="upgrade_plan")
    codes = TOPICS[topic][1]
    matches = [(i,f) for i,f in enumerate(audit["findings"]) if not codes or f["code"] in codes]
    def rank(row):
        code = row[1]["code"]
        return (PRIORITY.index(code) if code in PRIORITY else len(PRIORITY), row[0])
    if matches:
        result.update(status="review", evidence=[i for i,_ in sorted(matches,key=rank)[:5]], next="inspect")
    return result


def crosscheck(states, entries, choices, budget, gold, boss, defence):
    """Ask the optional Rust solver for the best path without sending our result."""
    program = os.environ.get("ATLAS_ROUTE_CHECKER")
    if not program:
        return "off"
    if not Path(program).is_absolute():
        raise ValueError("ATLAS_ROUTE_CHECKER must point to a trusted absolute executable.")
    scores = []
    for i in range(1 << len(entries)):
        s = states.get(str(i))
        if not s or i and s["blocked"]:
            scores.append(None)
            continue
        a,b = (s[k]["values"] for k in ("clear","boss"))
        scores.append([a["TotalDPS"], b[boss], min(a[defence],b[defence])])
    payload = dict(scores=scores, prices=[[x["cost"],x["gold"]] for x in entries],budget=budget,gold=gold)
    try:
        proc = subprocess.run([program],input=json.dumps(payload,allow_nan=False).encode(),
                              capture_output=True,timeout=4,check=True,
                              creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
        result = json.loads(proc.stdout)
    except (OSError,ValueError,subprocess.SubprocessError) as exc:
        raise ValueError("Rust route check unavailable. No recommendation issued.") from exc
    expected = []
    for c in choices:
        end = states[str(c["path"][-1])]
        expected.append([round(c["budget"]*100),c["path"],end["cost"],end["gold"]])
    if result != expected:
        raise ValueError("Route check disagreed. No recommendation issued.")
    return "matched"


def summarize(plan):
    """One budget per goal. Attach verifiable per-profile claims to actual edges."""
    answers = {}
    for route in plan["routes"]:
        if route["tier"] != "current":
            continue
        path, goal, metric = route["path"], route["goal"], route["metric"]
        states = [plan["states"][str(i)] for i in path]
        issues = sorted({issue for s in states for issue in s["review"]} | set(plan["warnings"]))
        status = "review" if issues else ("keep" if len(path)==1 else "candidate")
        steps, claims = [], []
        for i,(before,after) in enumerate(zip(states,states[1:])):
            index = (path[i]^path[i+1]).bit_length()-1
            steps.append(index)
            # Defence can switch its limiting profile. Verify both deltas independently.
            for lane in (("clear","boss") if goal=="defence" else (goal,)):
                a,b = before[lane],after[lane]
                claims.append(dict(before_id=a["call_id"],after_id=b["call_id"],lane=lane,
                                   metric=metric,kind="delta",value=b["values"][metric]-a["values"][metric]))
        if claims and not proofs.check_claims(plan,plan["snapshot"],claims)["passed"]:
            raise ValueError("Unverifiable step. No recommendation issued.")
        answers[goal] = dict(status=status, issues=issues, steps=steps, claims=claims,
                             remaining_chaos=round(route["budget"]-states[-1]["cost"]/100,2),
                             remaining_gold=route["gold"]-states[-1]["gold"])
    return answers
