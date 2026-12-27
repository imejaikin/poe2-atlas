"""Run a local wheel rehearsal with no credentials, game files or Codex writes."""
from pathlib import Path
import argparse
import hashlib
import json
import os
import subprocess
import sys
import tempfile
import zipfile


def audit(wheel):
    with zipfile.ZipFile(wheel) as z:
        files=set(z.namelist())
        assert {"poe2_atlas/web-dist/app.js","poe2_atlas/web-dist/app.css"} <= files
        for f in files:
            assert f.endswith((".py",".lua",".tsv",".html",".json",".js",".css")) or \
                f=="poe2_atlas/demo.xml" or ".dist-info/" in f, f
            assert not f.endswith((".sqlite",".sqlite3",".db",".env",".exe",".dll",".pem")), f
            assert b"private-rehearsal-canary" not in z.read(f)


def run(home,wheels):
    runtime=home/"venv"
    subprocess.run([sys.executable,"-I","-m","venv",runtime],check=True)
    python=runtime/("Scripts/python.exe" if os.name=="nt" else "bin/python")
    env={k:v for k,v in os.environ.items() if not k.startswith("ATLAS_")}
    env["ATLAS_HOME"]=str(home)
    def cli(*args,code=False):
        result=subprocess.run([python,"-I","-B","-X","utf8",*(["-c"] if code else ["-m","poe2_atlas"]),*args],
                              env=env,cwd=home,capture_output=True,timeout=45)
        if result.returncode:
            raise RuntimeError(result.stderr.decode("utf8","replace")[-500:])
        return result.stdout

    for i,w in enumerate(wheels):
        subprocess.run([python,"-I","-m","pip","--isolated","--disable-pip-version-check","install",
                        "--no-index","--no-deps",w],check=True,cwd=home,env=env)
        assert cli("from importlib.metadata import version;print(version('poe2-atlas'))",code=True).decode().strip()==w.name.split("-")[1]
        if i==0:
            cli("""from poe2_atlas import journal, builds, settings
import shutil
shutil.copyfile(builds.DEMO,settings.BUILD)
journal.ingest('Test',chr(10).join(['Item Class: Rings','Rarity: Rare','private-rehearsal-canary','Iron Ring','--------','+20 to maximum Life']),'estimate',note='sample')
""",code=True)
            saved=hashlib.sha256((home/"build.xml").read_bytes()).digest()
    assert hashlib.sha256((home/"build.xml").read_bytes()).digest()==saved
    assert b"private-rehearsal-canary" not in cli("demo")
    backup=home/"snapshot.sqlite"
    assert json.loads(cli("journal-backup",backup))["items"]==1
    env["ATLAS_HOME"]=str(home/"fresh")
    assert json.loads(cli("journal-restore",backup))["items"]==1
    cli("""from poe2_atlas import journal
with journal.database() as db:
    assert db.execute('select name from items').fetchone()[0]=='private-rehearsal-canary'
""",code=True)
    print("Verified", " -> ".join(w.name.split("-")[1] for w in wheels), "and restored private journal")


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("wheel",type=Path)
    parser.add_argument("--previous",type=Path)
    args=parser.parse_args()
    wheel=args.wheel.resolve()
    audit(wheel)
    with tempfile.TemporaryDirectory() as tmp:
        run(Path(tmp)/"clean",[wheel])
        if args.previous:
            run(Path(tmp)/"upgrade",[args.previous.resolve(),wheel])
