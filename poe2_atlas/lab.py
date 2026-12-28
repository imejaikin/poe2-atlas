"""Local-only lab. Saved builds require explicit opt-in."""
from collections import deque
from contextlib import asynccontextmanager, closing
from pathlib import Path
from threading import Lock
import asyncio
from time import perf_counter
import json
import sqlite3

from . import builds, evaluation, service

WEB = Path(__file__).resolve().parent / "web-dist"


def example_graph(index):
    examples = {
        "Winters_Bite": "Freezes targets with Opening Blows. Hits with this Weapon Impale Frozen Enemies 5 times",
        "Shatter": "Frozen enemies Shatter when killed.",
        "Polcirkeln": "Enemies Chilled by your Hits can be Shattered as though Frozen",
        "Herald_of_Ice": "Shattering an enemy with a non-Herald Attack Hit will cause an icy explosion that deals Attack damage to surrounding enemies",
        "Whisper_of_the_Brotherhood": "100% of Cold Damage Converted to Lightning Damage",
    }
    with closing(sqlite3.connect(index)) as db:
        db.executemany("UPDATE docs SET body=? WHERE slug=?", [(v,k) for k,v in examples.items()])
        db.execute("INSERT INTO docs(kind,slug,name,ru,body,page) VALUES ('support','Elemental_Focus','Elemental Focus','','Supported skills are unable to inflict Elemental Ailments','sample')")
        db.commit()


def demo_trace(topic, goal=None, depth=4, discover=False, index=None):
    """Run the graph extractor on a disposable synthetic corpus."""
    from . import mechanics
    if index is None:
        with evaluation.corpus("sample") as fixture:
            example_graph(fixture)
            return demo_trace(topic,goal,depth,discover,fixture)
    if discover == (goal is not None):
        raise ValueError("Choose a goal or discovery.")
    result = mechanics.discover(topic, depth, index) if discover else mechanics.trace(topic, goal, depth, index)
    from copy import deepcopy
    result = deepcopy(result)  # Keep the shared graph cache intact for subsequent lookups.
    result["scope"] = "Synthetic demonstration only. These conditions illustrate how to inspect a path."
    for path in result["paths"]:
        for edge in path:
            edge["source"] = "Synthetic example"
    for key in ("conflicts","incoming","modifiers"):
        for edge in result.get(key, []):
            edge["source"] = "Synthetic example"
    return result


def demo_frontier():
    """Illustrative trade-offs, computed without a real build or PoB."""
    from .optimizer import frontier
    # id mask, damage, life, energy shield, evasion
    samples = [(0,3200,1340,245,1020), (1,3620,1240,210,980), (2,3150,1290,240,1000),
               (3,3890,1220,205,970), (4,3980,1340,245,1020), (5,4470,1240,210,980),
               (6,3900,1290,240,1000), (8,3240,1510,245,1020), (9,3660,1410,210,980),
               (10,3500,1460,240,1000), (11,3910,1390,205,970), (7,4710,1220,205,970)]
    rows = []
    for mask,dps,life,es,evasion in samples:
        rows.append(dict(changes=[i+1 for i in range(4) if mask & (1<<i)],
                         dps=dps,life=life,es=es,evasion=evasion,mana=10,
                         points=3 if mask & 12 else 0, path=[],
                         chaos=2 if mask & 1 else 0, gold=200 if mask & 1 else 0))
    return dict(demo=True,base_dps=3200,scenarios=rows,frontier=frontier(rows),
                scanned=0,checked=len(rows),combinations=16,feasible=len(rows),
                labels=["Ring","Support","Damage path","Life path"],auto=[])


def app_factory(*, personal=False, report=None, telemetry=False, snapshots=None):
    from fastapi import FastAPI
    from fastapi.exceptions import RequestValidationError
    from fastapi.responses import JSONResponse
    from . import api
    from fastapi.responses import FileResponse, HTMLResponse
    from starlette.middleware.trustedhost import TrustedHostMiddleware
    from starlette.concurrency import run_in_threadpool
    from . import routing

    build = builds.PERSONAL if personal else builds.DEMO
    data = json.loads(report.read_text("utf8")) if report else evaluation.evaluate()
    changes = None
    if snapshots:
        from .snapshots import compare
        changes = compare(*snapshots,limit=100,build=builds.read_build(build) if personal else None)
    if data.get("schema") != 1 or not data.get("summary"):
        raise ValueError("Provide report.json from the eval command.")
    recent = deque(maxlen=50)
    graph_gate = Lock()
    pob = asyncio.Lock()
    pending = 0
    provider = None
    if telemetry:
        from opentelemetry.sdk.trace import TracerProvider
        from opentelemetry.sdk.trace.export import BatchSpanProcessor
        from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
        from opentelemetry.sdk.resources import Resource
        provider = TracerProvider(resource=Resource({"service.name":"poe2-atlas"}))
        provider.add_span_processor(BatchSpanProcessor(OTLPSpanExporter()))

    @asynccontextmanager
    async def lifespan(app):
        try:
            if personal:
                yield
            else:
                with evaluation.corpus("sample") as index:
                    app.state.sample = index
                    with evaluation.corpus("sample") as graph_index:
                        example_graph(graph_index)
                        app.state.graph = graph_index
                        yield
        finally:
            if provider:
                provider.shutdown()

    app = FastAPI(docs_url=None, redoc_url=None, openapi_url="/api/v1/openapi.json", lifespan=lifespan,
                  title="PoE2 Atlas Lab",version="3.5.0")
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost"])

    def failure(status, code, message):
        return JSONResponse(status_code=status,content={"code":code,"detail":message})

    @app.exception_handler(RequestValidationError)
    async def invalid(request, exc):
        tool=request.url.path.split("/")[-1]
        if tool in service.TOOLS or tool=="route":
            recent.appendleft(dict(tool=tool,status="failed",ms=0))
        return failure(422,"invalid","Check argument names, types and bounds.")

    @app.get("/api/v1/health")
    def health():
        return dict(version=app.version,mode="personal" if personal else "demo",pending=pending)

    @app.middleware("http")
    async def local_only(request, call_next):
        if request.headers.get("origin") not in (None, "http://" + request.headers.get("host", "")):
            return failure(403,"origin","Check origin and X-Atlas-Lab header.")
        if request.method == "POST":
            if request.headers.get("x-atlas-lab") != "1":
                return failure(403,"origin","Check origin and X-Atlas-Lab header.")
            length = request.headers.get("content-length", "")
            limit = 4000000 if request.url.path in ("/api/v1/run/loot_batch","/api/run/loot_batch") else (
                150000 if request.url.path in ("/api/v1/run/compare_build","/api/run/compare_build","/api/v1/run/loot_record","/api/v1/run/price_signal") else 32000)
            if not length.isdecimal() or len(length) > len(str(limit)) or int(length) > limit:
                return failure(413,"oversize",f"Provide a content length up to {limit} bytes.")
        response = await call_next(request)
        response.headers.update({
            "Cache-Control":"no-store", "X-Content-Type-Options":"nosniff",
            "Content-Security-Policy":"default-src 'self'; img-src 'self' data:; font-src 'self' data:; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'; base-uri 'none'",
        })
        return response

    @app.get("/")
    def root():
        return HTMLResponse("""<!doctype html><html lang="en"><head><meta charset="utf-8">
        <meta name="viewport" content="width=device-width,initial-scale=1"><title>Atlas · Build lab</title>
        <link rel="stylesheet" href="/app.css"></head><body style="margin:0"><div id="app"></div>
        <script src="/app.js" defer></script></body></html>""")

    @app.get("/app.js")
    def js():
        return FileResponse(WEB / "app.js", media_type="text/javascript")

    @app.get("/app.css")
    def css():
        return FileResponse(WEB / "app.css", media_type="text/css")

    @app.get("/api/v1/stats")
    @app.get("/api/stats",include_in_schema=False)
    def stats():
        return {"personal":personal,"report":data,"recent":list(recent),"changes":changes,
                "example":None if personal else demo_frontier()}

    def dispatch(tool, args):
        if personal and tool=="loot_record":
            from .journal import save_event
            return save_event(**args)
        if personal and tool=="loot_batch":
            return service.call(tool,args,build,save_history=True)
        if not personal and tool=="loot_batch" and args.get("exchange"):
            raise ValueError("Exchange requires personal mode.")
        if tool == "character":
            from . import character
            if personal:
                return character.inspect(build, full=True)
            from .agent import demo_cases
            return dict(character.example(), cases=demo_cases())
        if tool == "route" or (not personal and tool == "advise"):
            service.validate(service.TOOLS["advise"]["inputSchema"], args)
            if set(args) != {"question"}:
                raise ValueError("Expected a question only.")
            return {"action":routing.route(args["question"]),"status":"routing_only"}
        if not personal and tool in ("compare_build","graph_rag"):
            service.validate(service.TOOLS[tool]["inputSchema"], args)
            if tool=="graph_rag":
                from .graph_search import search
                if args.get("mode","graph")!="graph":
                    raise ValueError("The demo supports lexical graph search only.")
                return search(**args,index=app.state.graph,path=builds.DEMO,lexical=True)
            return service.call(tool,args,builds.DEMO)
        if not personal and tool == "connections":
            service.validate(service.TOOLS[tool]["inputSchema"], args)
            return demo_trace(**args,index=app.state.graph)
        if not personal and tool == "rag":
            from . import rag
            service.validate(service.TOOLS[tool]["inputSchema"], args)
            if args.get("mode","lexical_guided")!="lexical_guided":
                raise ValueError("The demo supports lexical_guided search only.")
            return rag.checked_search(**dict(args,mode="lexical_guided"),index=app.state.sample)
        if not personal and tool in ("compare_drop","check_snapshot","upgrade_plan","verify_claims","optimize","simulate","respec","trade_search","compare_offers"):
            raise ValueError("Start the lab with --personal to use a local save.")
        return service.call(tool, args, build)

    async def run(tool, args):
        nonlocal pending
        start = perf_counter()
        status = "failed"
        span = None
        queued = personal and tool in ("compare_drop","check_snapshot","upgrade_plan","verify_claims","simulate","optimize","advise","respec","compare_offers")
        graph = tool in ("connections","graph_rag")
        acquired = False
        admitted = False
        entered = None
        try:
            if queued:
                if pending>=3:
                    return failure(429,"busy","PoB queue is full.")
                pending += 1
                admitted = True
                try:
                    await asyncio.wait_for(pob.acquire(),timeout=30)
                except asyncio.TimeoutError:
                    return failure(429,"busy","PoB queue wait exceeded 30 seconds.")
                acquired = True
            if graph:
                acquired = graph_gate.acquire(blocking=False)
                if not acquired:
                    return failure(429,"busy","Another graph request is running.")
            entered = perf_counter()
            if provider:
                span = provider.get_tracer("atlas").start_span("atlas." + tool)
            result = await run_in_threadpool(dispatch, tool, args)
            status = "ok"
            return result
        except (ValueError, KeyError, TypeError):
            return failure(422,"invalid","Check the requested scenario, local data and skill settings.")
        except service.ERRORS:
            return failure(503,"unavailable","Verify the index, XML and PoB paths.")
        finally:
            end = perf_counter()
            row = dict(tool=tool,status=status,ms=round((end-start)*1000,2))
            if queued:
                row.update(queue_ms=round(((entered or end)-start)*1000,2),
                           run_ms=round((end-(entered or end))*1000,2))
                if admitted:
                    pending -= 1
                if acquired:
                    pob.release()
            if graph and acquired:
                graph_gate.release()
            recent.appendleft(row)
            if span:
                span.set_attribute("atlas.status",status)
                if queued:
                    for key in ("queue_ms","run_ms"):
                        span.set_attribute("atlas."+key,row[key])
                span.end()

    api.bind(app,run,personal)
    return app


def serve(args):
    import uvicorn
    if not all((WEB / asset).is_file() for asset in ("app.js", "app.css")):
        raise ValueError("Run npm ci and npm run build in web/ from the source checkout first.")
    uvicorn.run(app_factory(personal=args.personal, report=args.report, telemetry=args.otlp, snapshots=args.snapshots),
                host="127.0.0.1", port=args.port, access_log=False)
