"""Bounded evidence collection for an MCP client. The client owns generation."""
from time import perf_counter

from . import builds, routing


def advise(path, question, *, skill=None, weapon_set=None, support=None,
           replace_support=None, points=None, since=None, ambush=False, max_steps=5):
    from .service import call, ERRORS

    action = routing.route(question)
    report = {"action": action, "status": "needs_context", "trace": [], "evidence": {},
              "scope": "Conditional evidence only. A compatible support does not guarantee a benefit."}
    if action in ("external", "clarify"):
        report["status"] = "external_required" if action == "external" else "needs_context"
        return report

    def step(tool, **params):
        if len(report["trace"]) >= max_steps:
            report["status"] = "step_limit"
            return None
        entry = {"tool": tool}
        report["trace"].append(entry)
        start = perf_counter()
        try:
            result = call(tool, params, path)
        except ERRORS:
            report["status"] = "unavailable"
            entry["status"] = "failed"
            return None
        finally:
            entry["ms"] = round((perf_counter() - start) * 1000, 2)
        report["evidence"][tool] = result
        entry["status"] = "ok"
        return result

    # No hard-coded advice, compatibility or simulation across a patch boundary.
    if since:
        hits = step("rag", query=question, since=since, limit=3)
        if hits is not None:
            report["status"] = hits["freshness"]["status"]
        return report
    if not skill and not points and not support and action == "rag":
        hits = step("rag", query=question, limit=3)
        if hits is not None:
            report["status"] = "references" if hits["hits"] else "insufficient_evidence"
        return report
    if not path.is_file():
        report["requires"] = ["saved XML"]
        return report
    initial = builds.digest(path)
    brief = step("brief")
    if brief is None:
        return report
    if brief["demo"]:
        report["status"] = "demo_only"
        return report
    report["saved"] = brief["saved"]
    report["warnings"] = brief["warnings"]
    if not skill and action in ("brief", "guides") and not (points or support or replace_support):
        if action == "brief" or step("guides") is not None:
            report["status"] = "snapshot"
        return report
    if not skill or not weapon_set:
        report["requires"] = ["skill", "weapon_set"]
        return report
    groups = brief["links"].get(skill, [])
    active = [g for g in groups if str(weapon_set) in g[0]]
    if len(active) != 1:
        report["status"] = "disabled_or_ambiguous"
        return report
    if points and (support or replace_support):
        raise ValueError("Choose either passive paths or a support swap.")
    if replace_support and not support:
        raise ValueError("Supply the candidate support to check first.")
    params = dict(skill=skill, weapon_set=weapon_set, ambush=ambush)
    if support:
        check = step("support_check", skill=skill, support=support)
        if check is None:
            return report
        if check["compatible"] is not True:
            report["status"] = "incompatible" if check["compatible"] is False else "unknown_compatibility"
            return report
        if not replace_support:
            report["status"] = "compatible_only"
            return report
        params.update(replace_support=replace_support, with_support=support)
    elif not points and action == "synergies":
        if step("synergies", topic=skill, goal=question, weapon_set=weapon_set, limit=4) is not None:
            report["status"] = "candidates_only"
        return report
    elif not points and action not in ("simulate", "brief"):
        report["requires"] = {
            "paths": ["points"], "support_check": ["support"], "craft": ["item", "target"],
        }.get(action, ["specific scenario"])
        return report
    if builds.digest(path) != initial:
        return {"status": "snapshot_changed", "trace": report["trace"]}
    result = step("paths", points=points, **params) if points else step("simulate", **params)
    if builds.digest(path) != initial:
        return {"status": "snapshot_changed", "trace": report["trace"]}
    if result is not None:
        report["status"] = "review_warnings" if report["warnings"] or result.get("warnings") or result.get("unparsed") or any(
            row["base"].get("unparsed") for row in result.get("results", [])) else "simulated"
    return report
