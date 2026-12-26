"""Audit numeric PoB claims. A replay verifies measurements, never gameplay."""
import math
from . import builds, engine, optimizer

CORE = ("Life", "TotalDPS", "SpiritUnreserved", "FireResist", "ColdResist",
        "LightningResist", "ChaosResist", "Str", "Dex", "Int", "ReqStr", "ReqDex", "ReqInt")


def numeric(value):
    return type(value) in (float, int) and abs(value) < 1e100 and math.isfinite(value)


def receipt(row):
    if not row.get("call_id") or not row.get("version"):
        raise ValueError("Missing PoB evidence.")
    missing = [k for k in CORE if not numeric(row.get(k))]
    if missing:
        raise ValueError("Missing PoB metrics: " + ", ".join(missing))
    return {**{k: row.get(k) for k in ("call_id","version","set","group","skill","part",
                                      "partIndex","enemy","supports","unparsed")},
            "issues": optimizer.constraints(row, 1, -200, 0),
            "values": {k: row[k] for k in engine.METRICS if numeric(row.get(k))}}


def check_snapshot(path):
    snapshot, xml = engine.load(path)
    if snapshot["demo"]:
        raise ValueError("Use a personal save.")
    # Hold the labels out of the replay so the worker cannot just echo them.
    build = xml.find("Build")
    labels = {}
    for stat in build.findall("PlayerStat"):
        name = stat.get("stat")
        if name in engine.METRICS:
            if name in labels:
                raise ValueError("Ambiguous XML label: " + name)
            labels[name] = float(stat.get("value", "nan"))
            if not numeric(labels[name]):
                raise ValueError("Invalid XML label: " + name)
        build.remove(stat)
    missing = sorted(set(CORE) - labels.keys())
    if missing:
        raise ValueError("Incomplete XML labels: " + ", ".join(missing))
    row = engine.calculate([xml])[0]
    if builds.digest(path) != snapshot["signature"]:
        raise ValueError("Snapshot changed during replay.")
    if str(row.get("group")) != build.get("mainSocketGroup") or row.get("set") != snapshot["active_set"]:
        raise ValueError("PoB selected a different group or weapon set.")
    proof = receipt(row)
    mismatches = [k for k,v in labels.items() if k not in proof["values"]
                  or abs(proof["values"][k] - v) > 0.001]
    return dict(snapshot=snapshot["signature"], saved=snapshot["saved"], reference=labels,
                replay=proof, warnings=snapshot["warnings"], mismatches=mismatches,
                matched=len(labels)-len(mismatches), total=len(labels), passed=not mismatches,
                scope="PoB XML labels vs native replay, absolute tolerance 0.001. No gameplay validation.")


def edges(plan):
    """Only allow measurements on actual selected steps, with matching lanes."""
    pairs = {}
    for route in plan["routes"]:
        for prev, nxt in zip(route["path"], route["path"][1:]):
            for lane in ("clear","boss"):
                a, b = (plan["states"][str(i)][lane] for i in (prev, nxt))
                keys = ("version","group","skill","part","partIndex","set","enemy")
                if all(a[k] == b[k] for k in keys):
                    pairs[lane,a["call_id"],b["call_id"]] = (a["values"],b["values"])
    return pairs


def check_claims(plan, snapshot, claims):
    if plan.get("demo") or snapshot != plan["snapshot"]:
        raise ValueError("Stale or synthetic snapshot.")
    if not 1 <= len(claims) <= 24:
        raise ValueError("Supply 1–24 numeric claims.")
    pairs = edges(plan)
    results = []
    for c in claims:
        if not isinstance(c, dict) or set(c) != {"before_id","after_id","lane","metric","kind","value"}:
            raise ValueError("Expected a complete structured claim.")
        pair = pairs.get((c["lane"],c["before_id"],c["after_id"]))
        expected = None
        key = c["metric"]
        if pair and key in engine.METRICS and all(key in r for r in pair):
            a, b = (r[key] for r in pair)
            expected = {"before":a, "after":b, "delta":b-a,
                        "percent":100*(b-a)/a if a > 0 else None}.get(c["kind"])
        ok = numeric(expected) and numeric(c["value"]) and abs(c["value"]-expected) <= 0.0005
        results.append(dict(verified=ok, expected=expected if numeric(expected) else None, claim=c))
    return dict(snapshot=snapshot, saved=plan["saved"], status=plan["status"],
                passed=all(r["verified"] for r in results), results=results, scope=plan["scope"])
