"""Offline beta aggregation. Participant votes and independent labels stay separate."""
import argparse
import json
from pathlib import Path
import re
from statistics import median

from .agent import demo_cases


def require(condition):
    if not condition:
        raise ValueError("Invalid or conflicting beta record")


def integer(v, limit):
    return type(v) is int and 0 <= v <= limit


def aggregate(exports, reviews=()):
    cases = demo_cases()
    people, votes, labels = {}, {}, {}
    for packet in exports:
        require(type(packet) is dict and set(packet)=={"version","days","participant","votes","returned"})
        pid, days = packet["participant"], packet["days"]
        require(type(pid) is str and re.fullmatch("[0-9a-f]{32}",pid) and integer(days,3650))
        require(integer(packet["version"],1) and packet["version"]==1 and type(packet["returned"]) is bool)
        require(not packet["returned"] or days>=7)
        require(type(packet["votes"]) is list and 1 <= len(packet["votes"]) <= len(cases))
        age, returned = people.get(pid, (0,False))
        people[pid] = max(age,days), returned or packet["returned"]
        for row in packet["votes"]:
            require(type(row) is dict and set(row)=={"task","receipt","day","ms","useful"})
            task = row["task"]
            require(type(task) is str and task in cases and row["receipt"]==cases[task]["receipt"])
            require(type(row["useful"]) is bool and integer(row["ms"],86_400_000) and integer(row["day"],days))
            require(row["day"] != 7 or packet["returned"])
            key = pid, task
            old = votes.get(key)
            if old and old["day"] == row["day"]:
                require(old == row)
            if not old or old["day"] < row["day"]:
                votes[key] = row
    correct, total, refused, justified, valid = 0,0,0,0,0
    for label in reviews:
        require(type(label) is dict and set(label)=={"participant","task","receipt","reviewer","correct","numeric"})
        pid, task, reviewer = label["participant"], label["task"], label["reviewer"]
        require(all(type(s) is str for s in (pid,task,reviewer)))
        require(re.fullmatch("[0-9a-f]{32}",reviewer) and reviewer!=pid)
        key = pid,task
        require(key in votes and label["receipt"]==votes[key]["receipt"] and key not in labels)
        require(type(label["correct"]) is bool and type(label["numeric"]) is dict)
        expected = {c["ref"] for c in cases[task]["claims"] or [] if "value" in c}
        require(set(label["numeric"])==expected and all(type(v) is bool for v in label["numeric"].values()))
        require(not label["correct"] or all(label["numeric"].values()))
        correct += sum(label["numeric"].values())
        total += len(expected)
        valid += label["correct"]
        if cases[task]["status"] == "insufficient":
            refused += 1
            justified += label["correct"]
        labels[key] = label
    def rate(k,n):
        return dict(count=k, total=n, rate=k/n if n else None)
    observed = [r for age,r in people.values() if age>=8]
    return dict(participants=len(people), decisions=len(votes), reviewed=len(labels),
                unique_examples=len({task for _,task in labels}),
                correct=rate(valid,len(labels)), numeric=rate(correct,total),
                justified_refusals=rate(justified,refused),
                useful=rate(sum(v["useful"] for v in votes.values()),len(votes)),
                median_decision_ms=median(v["ms"] for v in votes.values()) if votes else None,
                day7_observed=rate(sum(observed),len(observed)))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("exports", type=Path, nargs="*")
    cli.add_argument("--reviews", type=Path, help="Adjudicated JSON array")
    cli.add_argument("--cases", action="store_true")
    args = cli.parse_args()
    def read(path):
        if path.stat().st_size>2_000_000:
            raise ValueError("File too large")
        return json.loads(path.read_text("utf8"))
    report = demo_cases() if args.cases else aggregate(map(read,args.exports),
                                                     read(args.reviews) if args.reviews else [])
    print(json.dumps(report,indent=2,ensure_ascii=False))
