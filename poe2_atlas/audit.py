"""Audit extractive answers against frozen, human-readable source and fact labels."""
from collections import Counter
from contextlib import closing
import json
from pathlib import Path

from . import evaluation, knowledge, retrieval, routing

DATA = Path(__file__).with_name("audit.tsv")


def answer(question, index, mode):
    action = routing.route(question)
    if action in ("external", "clarify"):
        return dict(status=action, claims=[])
    hits = retrieval.search(question, limit=1, mode=mode, index=index)["hits"]
    if not hits:
        return dict(status="unknown", claims=[])
    hit = hits[0]
    return dict(status="answer",claims=[dict(page=hit["source"].rsplit("/",1)[-1],
                                            quote=hit["evidence"])])


def normal(text):
    return " ".join(text.split()).casefold()


def grade(db, case, response):
    if not isinstance(response,dict) or set(response)!={"status","claims"}:
        raise ValueError("Answer needs status and claims.")
    claims = response["claims"]
    if not isinstance(claims,list) or len(claims)>10:
        raise ValueError("Provide up to ten quoted claims.")
    matched = False
    unsupported = 0
    for claim in claims:
        if not isinstance(claim,dict) or set(claim)!={"page","quote"} or not all(
                isinstance(v,str) and v.strip() and len(v)<=500 for v in claim.values()):
            raise ValueError("Each claim needs a reference slug and a non-empty quote.")
        quote = normal(claim["quote"])
        evidence = db.execute("SELECT body FROM docs WHERE slug=?", (claim["page"],))
        supported = any(quote in normal(row[0]) for row in evidence)
        unsupported += int(not supported)
        if supported and case["page"] == claim["page"] and normal(case["fact"]) in quote:
            matched = True
    if case["page"] == "-":
        passed = response["status"]==case["fact"] and not claims
    else:
        passed = response["status"]=="answer" and matched and not unsupported
    return dict(passed=passed,claims=len(claims),unsupported=unsupported,matched=matched)


def run(mode="guided", predictions=None, index=knowledge.INDEX):
    cases = evaluation.read_table(DATA)
    supplied = None
    if predictions is not None:
        supplied = json.loads(predictions.read_text("utf8"))
        if not isinstance(supplied,dict) or set(supplied)!={c["id"] for c in cases}:
            raise ValueError("Supply exactly one answer per audit ID.")
    stats = {}
    results = []
    stamp = index.stat().st_mtime_ns
    with closing(knowledge.open_db(index)) as db:
        meta = knowledge.metadata(db)
        for case in cases:
            response = supplied[case["id"]] if supplied is not None else answer(case["question"],index,mode)
            score = grade(db,case,response)
            bucket = stats.setdefault(case["origin"],Counter())
            bucket.update(total=1,passed=int(score["passed"]),claims=score["claims"],
                          unsupported=score["unsupported"])
            results.append(dict(id=case["id"],status=response["status"],**score))
    if stamp!=index.stat().st_mtime_ns:
        raise ValueError("Reference index changed during audit.")
    return dict(method="supplied" if supplied is not None else mode,site=meta["site_version"],
                indexed=meta["indexed"],summary=stats,cases=results,
                scope="Checks quoted facts, source identity and abstentions. Does not grade free-form reasoning.")
