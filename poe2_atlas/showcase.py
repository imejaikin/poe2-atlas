"""Export just the synthetic lab to a disconnected, single-file reader."""
from html import escape
import json
from pathlib import Path

from . import evaluation, lab, mechanics, character, agent


def sample():
    with evaluation.corpus("sample") as index:
        lab.example_graph(index)
        _, _, edges = mechanics.graph(index, index.stat().st_mtime_ns)
        nodes = sorted({e[key] for group in edges.values() for e in group for key in ("from", "to")})
        traces = {}
        for start in nodes:
            traces[start] = {"*": lab.demo_trace(start, discover=True, index=index)}
            for end in nodes:
                if start != end:
                    result = lab.demo_trace(start, end, index=index)
                    if result["paths"]:
                        traces[start][end] = result
        from . import targets, graph_search, builds
        plans = {k:targets.compare(builds.DEMO,k) for k in targets.KEYS}
        # A clearly marked what-if scenario. Only the missing step has a sample cost.
        trial = plans["kingpin"]["template"].copy()
        trial["required"] = [dict(r,price=1) if r["name"]=="Eclipse" else r for r in trial["required"]]
        for cap in (0,1):
            plans[f"sample{cap}"] = targets.compare(builds.DEMO,json.dumps(trial),budget=cap,patch=trial["patch"])
        questions = ["How does Winter's Bite enable Herald of Ice?", "Polcirkeln and Herald of Ice"]
        samples = {q:graph_search.search(q,index=index,path=builds.DEMO,lexical=True) for q in questions}
        for sample in samples.values():
            sample.pop("elapsed_ms",None)
    return dict(cases=agent.demo_cases(),plans=plans,questions=samples,character=character.example(), stats=dict(report=evaluation.evaluate(), personal=False,
                           recent=[], example=lab.demo_frontier()), traces=traces)


def notices():
    root = Path(__file__).resolve().parents[1]
    names = ("LICENSE", "NOTICE.md", "web/THIRD_PARTY_NOTICES.txt")
    if all((root / name).is_file() for name in names):
        return "\n".join((root / name).read_text("utf8") for name in names)
    from importlib.metadata import distribution
    package = distribution("poe2-atlas")
    return "\n".join(package.read_text("licenses/" + name) or "" for name in names)


def render(data, assets):
    # All data is inert, including quotes and potential closing tags in evidence.
    payload = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")
    css = (assets / "app.css").read_text("utf8")
    js = (assets / "app.js").read_text("utf8").replace("</script", r"<\/script")
    policy = ("default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; "
              "img-src data:; font-src data:; base-uri 'none'; form-action 'none'")
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta http-equiv="Content-Security-Policy" content="{escape(policy)}">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Atlas · PoE 2 Build Lab</title><link rel="icon" href="data:,">
<style>{css}</style></head><body><div id="app"></div>
<script id="atlas-example" type="application/json">{payload}</script>
<template id="licenses"><pre>{escape(notices())}</pre></template>
<script>{js}</script></body></html>"""


if __name__ == "__main__":
    target = Path("build/site/index.html")
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(render(sample(), lab.WEB), encoding="utf8", newline="\n")
    print(target)
