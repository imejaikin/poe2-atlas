"""PoE2 build assistant. Run with python -m poe2_atlas or poe2-atlas."""
import argparse
import json
from pathlib import Path
import sys
from . import builds, catalog, service


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action",required=True)
    for action in ("brief","guides","diff","record","init"):
        sub.add_parser(action).add_argument("--xml",type=Path,default=builds.PERSONAL)
    sub.add_parser("serve").add_argument(
        "--preview", action="store_true",
        help="Let brief show a labelled example until the default build.xml exists")
    sub.add_parser("demo")
    sub.add_parser("index")
    sub.add_parser("report")
    sub.add_parser("refresh")
    sync=sub.add_parser("sync-db",help="Fetch public PoE2DB catalogues and update the local index")
    sync.add_argument("--refresh",action="store_true",help="Refresh cached pages too")
    sync.add_argument("--expand",choices=["skill","support","unique"],help="Also cache extra detail pages")
    sync.add_argument("--limit",type=int,default=30)
    sub.add_parser("reindex",help="Rebuild from the offline cache")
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
            knowledge.build()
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
