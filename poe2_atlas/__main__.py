"""PoE2 build assistant. Run with python -m poe2_atlas or poe2-atlas."""
import argparse
import json
from pathlib import Path
import sys
from . import builds, catalog, service


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action",required=True)
    for action in ("brief","build_audit","guides","diff","record","init"):
        sub.add_parser(action).add_argument("--xml",type=Path,default=builds.PERSONAL)
    sub.add_parser("sync-icons", help="Cache equipped item images from PoE2DB CDN using existing catalogue pages").add_argument("--xml",type=Path,default=builds.PERSONAL)
    sub.add_parser("serve").add_argument(
        "--preview", action="store_true",
        help="Let brief show a labelled example until the default build.xml exists")
    sub.add_parser("demo")
    for action in ("journal-backup", "journal-restore"):
        sub.add_parser(action, help="Copy a private journal to a new file. Never overwrites.").add_argument("file",type=Path)
    lab = sub.add_parser("lab", help="Run the optional loopback-only browser lab from the source checkout")
    lab.add_argument("--personal", action="store_true", help="Use the local save instead of the synthetic build")
    lab.add_argument("--report", type=Path, help="Local evaluation report.json")
    lab.add_argument("--otlp", action="store_true", help="Opt in to metadata spans via configured OTLP HTTP exporter")
    lab.add_argument("--port", type=int, default=8765)
    lab.add_argument("--snapshots",type=Path,nargs=2,metavar=("BEFORE","AFTER"))
    snapshot = sub.add_parser("snapshot", help="Save a private reference snapshot without model vectors")
    snapshot.add_argument("destination",type=Path)
    compare = sub.add_parser("changes", help="Compare two reference snapshots")
    compare.add_argument("before",type=Path)
    compare.add_argument("after",type=Path)
    compare.add_argument("--xml",type=Path,help="Check impact on the supplied PoB save")
    compare.add_argument("--query",default="")
    compare.add_argument("--limit",type=int,default=30)
    bench = sub.add_parser("eval", help="Benchmark ranked references and first-action routing offline")
    audit = sub.add_parser("audit", help="Check extractive answers or a supplied JSON answer set on the local index")
    audit.add_argument("--predictions", type=Path)
    answers = sub.add_parser("answers", help="Export questions or grade cited model answers with optional review")
    answers.add_argument("--out", type=Path, required=True)
    answers.add_argument("--mode", choices=("guided","lexical_guided","bm25","hybrid"),default="lexical_guided")
    source = answers.add_mutually_exclusive_group()
    source.add_argument("--predictions", type=Path)
    source.add_argument("--extractive", action="store_true", help="Review the top excerpt with route guards")
    source.add_argument("--ollama", help="Explicitly run an installed local tag on public prompts")
    answers.add_argument("--focused", action="store_true", help="Single-source model experiment with local abstention rules")
    answers.add_argument("--reviews", type=Path)
    audit.add_argument("--mode",choices=("guided","lexical_guided","bm25","hybrid"),default="guided")
    bench.add_argument("--profile", choices=["sample", "local"], default="sample")
    bench.add_argument("--suite", choices=["original","field"], default="original")
    bench.add_argument("--index", type=Path, help="Read a specific local atlas_knowledge.sqlite")
    reference = bench.add_mutually_exclusive_group()
    reference.add_argument("--baseline", type=Path, help="Compare rankers on a fixed corpus")
    reference.add_argument("--previous-index", type=Path, help="Evaluate a second SQLite corpus with this ranker")
    bench.add_argument("--split", choices=["all", "dev", "test", "diagnostic", "chat", "reddit", "holdout", "fresh", "unseen", "bilingual"], default="all")
    bench.add_argument("--out", type=Path, help="Write report.json and a standalone index.html")
    bench.add_argument("--cross-encoder", action="store_true", help="Compare experimental CPU reranking on the local profile")
    sub.add_parser("fetch-reranker", help="Download and verify the optional 136 MB multilingual reranker")
    bench.add_argument("--export-passages", type=Path, help="Create a private JSON review packet without labels (new file)")
    bench.add_argument("--min-coverage", type=float, help="Require a complete review and minimum fraction with sufficient evidence")
    bench.add_argument("--passage-review", type=Path, action="append", help="Attach a TSV review of the primary method's first five excerpts")
    bench.add_argument("--min-recall5", type=float, help="Minimum mean top-five target recall in each selected cohort")
    bench.add_argument("--check", action="store_true", help="Fail on missing labels or quality regressions")
    sub.add_parser("route", help="Suggest a first tool without executing it").add_argument("question")
    trace = sub.add_parser("trace", help="Find directed conditional paths between mechanics")
    trace.add_argument("topic")
    trace.add_argument("goal")
    sub.add_parser("index")
    sub.add_parser("report")
    sub.add_parser("refresh")
    sync=sub.add_parser("sync-db",help="Fetch public PoE2DB catalogues and update the local index")
    sync.add_argument("--refresh",action="store_true",help="Refresh cached pages too")
    sync.add_argument("--expand",choices=["skill","support","unique"],help="Also cache extra detail pages")
    sync.add_argument("--limit",type=int,default=30)
    rebuild=sub.add_parser("reindex",help="Update from the offline cache")
    sub.add_parser("rollback-index",help="Restore the last verified index")
    for command in (sync,rebuild):
        command.add_argument("--full",action="store_true",help="Ignore prior page facts and rebuild all documents")
    ask=sub.add_parser("rag")
    ask.add_argument("query")
    ideas=sub.add_parser("synergies")
    for name,command in (("rag",ask),("synergies",ideas)):
        for key,rule in service.TOOLS[name]["inputSchema"]["properties"].items():
            if key!="query":
                if rule["type"]=="boolean":
                    command.add_argument("--"+key.replace("_","-"),action="store_true")
                    continue
                command.add_argument("--"+key.replace("_","-"),default=argparse.SUPPRESS,
                                    type=int if rule["type"]=="integer" else str,choices=rule.get("enum"))
    invoke=sub.add_parser("call",help="Read a JSON argument object from stdin")
    invoke.add_argument("tool",choices=service.TOOLS)
    sim=sub.add_parser("simulate")
    sim.add_argument("skill")
    for key in service.COMPARE.keys()-{"skill","item"}:
        rule=service.COMPARE[key]
        kwargs={"action":"store_true"} if rule["type"]=="boolean" else {"type":int if rule["type"]=="integer" else str}
        sim.add_argument("--"+key.replace("_","-"),default=argparse.SUPPRESS,**kwargs)
    sim.add_argument("--item-file",type=Path)
    search = sub.add_parser("search")
    search.add_argument("query")
    search.add_argument("--kind",choices=catalog.KINDS)
    search.add_argument("--limit",type=int,default=3)
    args = parser.parse_args()
    try:
        if args.action in ("journal-backup","journal-restore"):
            from .recovery import copy_journal
            print(service.encode(copy_journal(args.file,restore=args.action=="journal-restore")))
            return
        if args.action == "sync-icons":
            from . import item_art
            print(service.encode(item_art.sync(args.xml)))
            return
        if args.action=="rollback-index":
            from .updates import rollback
            print(service.encode(rollback()))
            return
        if args.action=="answers":
            from . import answers
            print(service.encode(answers.run(args)))
            return
        if args.action=="audit":
            from . import audit
            print(service.encode(audit.run(args.mode,args.predictions)))
            return
        if args.action in ("snapshot","changes"):
            from . import snapshots
            result = (snapshots.capture(args.destination) if args.action=="snapshot"
                      else snapshots.compare(args.before,args.after,args.query,args.limit,
                                             build=builds.read_build(args.xml) if args.xml else None))
            print(service.encode(result))
            return
        if args.action == "lab":
            from . import lab
            return lab.serve(args)
        if args.action == "fetch-reranker":
            from . import rerank
            rerank.install()
            print("Verified", rerank.REPO, rerank.REV)
            return
        if args.action == "eval":
            from . import evaluation
            return evaluation.run(args)
        if args.action == "route":
            from .routing import route
            print(json.dumps({"action": route(args.question)}))
            return
        if args.action == "trace":
            print(service.encode(service.call("connections", {"topic":args.topic,"goal":args.goal})))
            return
        if args.action == "demo":
            print(service.encode(service.call("brief",{},builds.DEMO)))
            return
        if args.action == "serve":
            return service.serve(preview=args.preview)
        if args.action in ("sync-db","reindex"):
            from . import embeddings,poedb,knowledge
            from importlib.util import find_spec
            if not all(find_spec(name) for name in ("lxml","requests","numpy","onnxruntime","tokenizers")):
                raise ValueError("Install the rag extra first: python -m pip install '.[rag]'")
            if args.action=="sync-db":
                embeddings.install()
                if args.limit<1:
                    raise ValueError("Enter a positive page count.")
                errors=poedb.refresh(args.refresh,args.expand,args.limit)
                if any(errors.values()):
                    raise ValueError("Some pages could not be fetched. The current index is unchanged.")
            print(service.encode(knowledge.build(full=args.full)))
            return
        if args.action in ("synergies","rag"):
            data=vars(args).copy()
            print(service.encode(service.call(data.pop("action"),data)))
            return
        if args.action in ("report","refresh"):
            from .report import report
            result = report()
            if args.action=="refresh":
                result["snapshot"]=builds.record()
            print(service.encode(result))
            return
        if args.action=="call":
            result=service.call(args.tool,json.load(sys.stdin))
        elif args.action == "init":
            result = dict(index=catalog.build_index(), snapshot=builds.record(args.xml))
        elif args.action == "record":
            result = builds.record(args.xml)
        elif args.action == "index":
            result = catalog.build_index()
        elif args.action=="simulate":
            params={k:v for k,v in vars(args).items() if k in service.COMPARE}
            if args.item_file:
                params["item"]=args.item_file.read_text(encoding="utf-8-sig")
            result=service.call("simulate",params)
        elif args.action == "search":
            result = catalog.search(args.query,args.kind,args.limit)
        else:
            result = service.call(args.action,{},args.xml)
        print(service.encode(result))
    except service.ERRORS as exc:
        sys.exit(str(exc))


if __name__ == "__main__":
    main()
