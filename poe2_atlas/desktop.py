"""Private startup protocol for the Windows desktop launcher."""
import asyncio
import json
import secrets
import socket
import sys
import threading

from . import builds, lab


def validate_save(path):
    if path.suffix.lower() != ".xml" or not path.is_file() or path.stat().st_size > 8_000_000:
        raise ValueError("save")
    data = path.read_bytes()
    if b"<!DOCTYPE" in data.upper() or b"\0" in data or b"<PathOfBuilding2" not in data:
        raise ValueError("save")
    if not builds.read_build(path).get("level"):
        raise ValueError("save")


def desktop_app(personal, key):
    """Exchange a single-use startup ticket for a private WebView session."""
    from fastapi.responses import PlainTextResponse, RedirectResponse
    app = lab.app_factory(personal=personal)
    cookie = secrets.token_hex(32)
    used = False

    @app.middleware("http")
    async def session(request, call_next):
        nonlocal used
        if request.headers.get("host") != "127.0.0.1:" + str(request.scope["server"][1]):
            return PlainTextResponse("Invalid host",status_code=403)
        if not used and request.method=="GET" and request.url.path=="/start/"+key:
            used=True
            response = RedirectResponse("/#diagnose",status_code=303,
                                        headers={"Cache-Control":"no-store","Referrer-Policy":"no-referrer"})
            response.set_cookie("atlas_session_"+key[:16],cookie,httponly=True,samesite="strict")
            return response
        if request.cookies.get("atlas_session_"+key[:16]) != cookie:
            return PlainTextResponse("Start from Atlas Desktop",status_code=403)
        response = await call_next(request)
        response.headers["Referrer-Policy"]="no-referrer"
        return response

    return app


async def run(personal):
    import uvicorn
    if personal:
        try:
            validate_save(builds.PERSONAL)
        except Exception:
            print('{"error":"save"}',flush=True)
            return
    key=secrets.token_hex(32)
    app=desktop_app(personal,key)
    with socket.socket(socket.AF_INET,socket.SOCK_STREAM) as listener:
        listener.bind(("127.0.0.1",0))
        port=listener.getsockname()[1]
        server=uvicorn.Server(uvicorn.Config(app,access_log=False,log_level="error",log_config=None))
        def monitor_parent():
            # The Rust owner closes its pipe on a normal stop.
            sys.stdin.buffer.read(1)
            server.should_exit=True
        threading.Thread(target=monitor_parent,daemon=True).start()
        task=asyncio.create_task(server.serve(sockets=[listener]))
        while not server.started and not task.done():
            await asyncio.sleep(.025)
        if server.started:
            print(json.dumps(dict(port=port,key=key)),flush=True)
        await task


if __name__=="__main__":
    if sys.argv[1:] not in (["demo"],["personal"]):
        raise SystemExit("Select demo or personal.")
    asyncio.run(run(sys.argv[1]=="personal"))
