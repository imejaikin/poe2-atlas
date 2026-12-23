"""Small evidence graph. Never infer mechanical support from co-occurrence."""
from collections import deque
import json
from . import builds, catalog


def connections(path, topic, depth=1):
    s=builds.read_build(path)
    edges=[]
    def edge(a,relationship,b,source):
        edges.append((a,relationship,b,source))
    for slot,name in s["gear"].items():
        edge(slot,"equipped with",name,"XML")
    for skill,groups in s["links"].items():
        for sets,origin,level,*supports in groups:
            if origin in s["gear"]:
                edge(s["gear"][origin],"grants",skill,"XML")
            for support in supports:
                edge(skill,"linked in XML for sets "+sets,support.split("@")[0],"XML")
    for g in json.loads(catalog.GUIDES.read_text(encoding="utf-8")):
        for anchor in g["anchors"]:
            edge(g["name"],"mentions",anchor,g["url"])
    for _,title,body,url in json.loads(catalog.NOTES.read_text(encoding="utf-8")):
        names=title.split(" + ")
        for name in names[1:]:
            edge(names[0],body,name,url)
    edge("Winter's Bite","freezes on Opening Blow","Freeze","PoB Data/Uniques/dagger.lua")
    edge("Winter's Bite","impales frozen targets","Impale","PoB Data/Uniques/dagger.lua")
    edge("Eclipse","treats attacks as made from stealth","Stealth","https://poe2db.tw/us/Eclipse")
    edge("Winter's Bite","improved clear speed after the swap","Blade of Night","player observation")
    target=catalog.normalize(topic)
    queue=deque([(target,0)])
    result=[]
    seen=set()
    while queue and len(result)<16:
        key,n=queue.popleft()
        if key in seen or n>=depth:
            continue
        seen.add(key)
        for e in edges:
            a,b=catalog.normalize(e[0]),catalog.normalize(e[2])
            if key not in (a,b) or e in result:
                continue
            result.append(e)
            queue.append((b if key==a else a,n+1))
            if len(result)==16:
                break
    return dict(saved=s["saved"],demo=s["demo"],edges=result,
                scope="Links from the XML, reference data and three guides. Verify that PoB actually applies each linked support.")
