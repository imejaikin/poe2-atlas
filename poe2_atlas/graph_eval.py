"""Paired, warm local retrieval measurements. No generated answers or user text."""
import csv
import json
from math import ceil
from pathlib import Path
import re
from statistics import median

from . import graph_search, knowledge

CASES = Path(__file__).with_name("graph_cases.tsv")


def norm(s):
    return re.sub(r"\s+", " ",s.casefold().replace("- ","-"))


def grade(case, response):
    expected = case["required"]
    refused = response["status"]=="abstain"
    if expected=="-":
        return dict(negative=True, refused=refused)
    pages = {}
    for hit in response["hits"][:5]:
        pages.setdefault(hit["source"].rsplit("/",1)[1],[]).append(norm(hit["evidence"]))
    labels = dict(e.split(":",1) for e in expected.split(";"))
    found = sum(key in pages for key in labels)
    missing = [k for k,phrases in labels.items()
               if not any(all(p in text for p in phrases.split("+")) for text in pages.get(k,[]))]
    return dict(negative=False, refused=refused, recall=found/len(labels), complete=found==len(labels),
                sufficient=not missing, missing=missing)


def summary(rows):
    pos = [r for r in rows if not r["negative"]]
    neg = [r for r in rows if r["negative"]]
    times = sorted(r["ms"] for r in pos)
    return dict(questions=len(pos),negatives=len(neg), recall_at_5=round(sum(r["recall"] for r in pos)/len(pos),4),
                complete=sum(r["complete"] for r in pos), evidence_pass=sum(r["sufficient"] for r in pos),
                correct_refusals=sum(r["refused"] for r in neg),false_refusals=sum(r["refused"] for r in pos),
                p50_ms=median(times),p95_ms=times[ceil(.95*len(times))-1])


def evaluate(index=knowledge.INDEX,cases=CASES):
    with cases.open(encoding="utf8") as f:
        questions=list(csv.DictReader(f,delimiter="\t"))
    modes = ("hybrid","guided","anchors","graph")
    stamp = index.stat().st_mtime_ns
    warm = [graph_search.search("What is Freeze?",mode=m,index=index) for m in modes]
    output = dict(indexed=warm[0]["indexed"],version=warm[0]["version"], results={})
    rows = {m:[] for m in modes}
    for i,case in enumerate(questions):
        offset = i%len(modes)
        for m in modes[offset:]+modes[:offset]:
            response = graph_search.search(case["question"],mode=m,index=index)
            rows[m].append(dict(id=i+1,lang=case["lang"],ms=response["elapsed_ms"],**grade(case,response)))
    if stamp!=index.stat().st_mtime_ns:
        raise ValueError("Keep the index fixed throughout the evaluation.")
    for m,results in rows.items():
        output["results"][m] = dict(all=summary(results), per_language={lang:summary(
            [r for r in results if r["lang"]==lang]) for lang in ("ru","en")}, cases=results)
    return output


if __name__=="__main__":
    print(json.dumps({key:evaluate(cases=CASES.with_name("graph_"+key+".tsv"))
                      for key in ("cases","holdout")},indent=2))
