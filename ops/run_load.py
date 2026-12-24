"""Run a disposable loopback demo and k6. Never target a personal process."""
import json
import os
from pathlib import Path
import subprocess
import sys
import time
from urllib.request import urlopen


def main():
    os.environ.pop("SSLKEYLOGFILE", None)
    Path("build").mkdir(exist_ok=True)
    env = {k:v for k,v in os.environ.items() if not k.startswith(("ATLAS_", "K6_", "OTEL_"))}
    env.update(NO_PROXY="127.0.0.1,localhost",K6_NO_USAGE_REPORT="true")
    args = []
    if len(sys.argv)>2:
        home=Path(sys.argv[2]).resolve()
        if not (home/"atlas_knowledge.sqlite").is_file() or (home/"build.xml").exists():
            raise ValueError("Provide an isolated index directory without build.xml")
        env.update(ATLAS_HOME=str(home),ATLAS_LOAD_INDEX="1")
        args=["--personal"]
    start = time.perf_counter()
    with subprocess.Popen([sys.executable,"-B","-m","poe2_atlas","lab","--port","8765",*args],
                          stderr=subprocess.PIPE,env=env,text=True) as server:
        try:
            for line in server.stderr:
                if "Uvicorn running on" in line:
                    break
            else:
                raise RuntimeError("Demo failed to bind. Check port 8765.")
            with urlopen("http://127.0.0.1:8765/api/v1/health",timeout=3) as r:
                if json.load(r)["mode"]!=("personal" if args else "demo"):
                    raise RuntimeError("Unexpected server mode")
            ready=round(1000*(time.perf_counter()-start),1)
            subprocess.run([sys.argv[1] if len(sys.argv)>1 else "k6","run","--quiet",
                            "--no-usage-report","ops/load.js"],env=env,check=True,timeout=90)
            print("Startup to health (ms)",ready)
            if sys.platform=="win32":
                output=subprocess.check_output(["powershell.exe","-NoProfile","-Command",
                    f"(Get-Process -Id {server.pid}).PeakWorkingSet64"],text=True)
                print("Server peak working set (MiB)",round(int(output)/2**20,2))
            elif sys.platform=="linux":
                print(next(s for s in Path(f"/proc/{server.pid}/status").read_text().splitlines() if s.startswith("VmHWM")))
        finally:
            server.terminate()


if __name__=="__main__":
    main()
