"""Generate a standalone report. No server, extensions or network required."""
from pathlib import Path
import json
from . import builds,engine,catalog


def report(path=builds.PERSONAL):
    profile,root=engine.load(path)
    tasks=[]
    labels=[]
    for skill,ambush,enemy in (("Blade of Night",True,"None"),("Blade of Night",False,"None"),
                               ("Shadow Assault",False,"Boss"),("Ethereal Knives",False,"Boss")):
        if skill not in profile["links"]:
            continue
        for n,shared in [(1,False),(2,False),(2,True)]:
            if shared and ("Weapon 2" not in profile["gear"] or "Weapon 2 Swap" in profile["gear"]):
                continue
            _,g=engine.skill_group(root,skill)
            if g.get("set"+str(n))=="false":
                continue
            tasks.append(engine.scenario(root,skill,n,enemy=enemy,shared=shared,ambush=ambush))
            labels.append((skill,n,ambush,shared))
    data={}
    if tasks:
        for row,xml,(skill,n,ambush,shared) in zip(engine.calculate(tasks),tasks,labels):
            engine.validate(row,xml,skill,n,ambush)
            row.pop("equipment",None)
            row["shared"]=shared
            row["caption"]="II · Shared off-hand" if shared else ("I · XML" if n==1 else "II · XML")
            label=skill+(" · Ambushing" if ambush else "")
            data.setdefault(label,[]).append(row)
    info=dict(character=builds.brief(profile),scenarios=data,guides=builds.match_guides(profile)["guides"],
              diff=builds.changes(path))
    if builds.digest(path)!=profile["signature"]:
        raise ValueError("The XML changed while Atlas was generating the report.")
    template=Path(__file__).with_name("report.html").read_text(encoding="utf-8")
    payload=json.dumps(info,ensure_ascii=False,allow_nan=False).replace("<","\\u003c")
    out=catalog.HERE/"Atlas.html"
    out.parent.mkdir(parents=True,exist_ok=True)
    out.write_text(template.replace("/*DATA*/",payload),encoding="utf-8")
    return dict(file=str(out),saved=profile["saved"],scenarios=len(tasks))
