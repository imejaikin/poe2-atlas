"""Short-lived subprocess for the Windows LuaJIT shipped with Path of Building."""
import ctypes as C
import json
import os
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
POB = Path(os.environ["ATLAS_POB"]).resolve()
STUB = Path(os.environ["ATLAS_GRAPHICS"]).resolve()


def run(jobs):
    os.chdir(POB)
    lua = C.CDLL(str(POB / "lua51.dll"))
    lua.luaL_newstate.restype = C.c_void_p
    lua.lua_tolstring.restype = C.c_char_p
    L = C.c_void_p(lua.luaL_newstate())
    if not L:
        raise MemoryError()
    lua.luaL_openlibs(L)

    def execute(code, *values):
        err = lua.luaL_loadstring(L, code)
        if not err:
            for value in values:
                lua.lua_pushlstring(L, value, C.c_size_t(len(value)))
            err = lua.lua_pcall(L, len(values), 1, 0)
        output = lua.lua_tolstring(L, -1, None) or b""
        lua.lua_settop(L, 0)
        if err:
            raise RuntimeError(output.decode("utf8", "replace")[:700])
        return output

    try:
        execute(STUB.read_bytes())
        execute((HERE / "headless.lua").read_bytes())
        results=[]
        for job in jobs:
            xml, depth = (job["xml"], job["depth"]) if isinstance(job,dict) else (job,0)
            probes = job.get("probes") if isinstance(job, dict) else None
            extra = json.dumps(probes).encode() if probes is not None else b""
            results.append(json.loads(execute(b"return atlas(...)", xml.encode("utf8"), str(depth).encode(), extra)))
        return results
    finally:
        lua.lua_close(L)


if __name__ == "__main__":
    print(json.dumps(run(json.load(sys.stdin))))
