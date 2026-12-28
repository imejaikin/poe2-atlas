"""Assemble a Windows x64 runtime from a pinned embedded CPython and wheel allowlist."""
from pathlib import Path
import argparse
import hashlib
import shutil
import subprocess
import sys
import tempfile
import urllib.request
import zipfile

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "build" / "desktop"
DESK = ROOT / "native" / "desktop"
URL = "https://www.python.org/ftp/python/3.13.14/python-3.13.14-embed-amd64.zip"
DIGEST = "90b4e5b9898b72d744650524bff92377c367f44bd5fbd09e3148656c080ad907"


def prepare(offline=False):
    if sys.platform != "win32" or sys.version_info[:2] != (3, 13) or sys.maxsize < 2**32:
        raise SystemExit("Build on Windows with x64 Python 3.13.")
    OUT.mkdir(parents=True, exist_ok=True)
    archive = OUT / "python.zip"
    if not archive.is_file() and not offline:
        with urllib.request.urlopen(URL, timeout=90) as response:
            archive.write_bytes(response.read(32_000_000))
    if hashlib.sha256(archive.read_bytes()).hexdigest() != DIGEST:
        raise SystemExit("Embedded Python checksum mismatch.")
    with tempfile.TemporaryDirectory(dir=OUT) as tmp:
        stage = Path(tmp) / "runtime"
        with zipfile.ZipFile(archive) as source:
            source.extractall(stage)
        # Keep the distribution's isolated ._pth. No site packages or system Python.
        subprocess.run([sys.executable, "-m", "pip", "install", "--disable-pip-version-check",
                        "--target", stage, "--require-hashes", "--only-binary=:all:", "--no-compile",
                        "--no-deps", "-r", DESK / "requirements.txt",
                        *(["--no-index", "--find-links", OUT / "wheels"] if offline else [])], check=True)
        for folder in ("bin","Scripts"):
            if (stage/folder).is_dir():
                shutil.rmtree(stage/folder)
        pkg = stage / "poe2_atlas"
        pkg.mkdir()
        # Copy package data only. Never copy a home directory, installed venv or save.
        for pattern in ("*.py", "headless.lua", "demo.xml", "cards.json", "guides.json",
                        "questions.tsv", "field.tsv", "audit.tsv", "sample.tsv", "graph_cases.tsv",
                        "graph_holdout.tsv", "evaluation.html", "report.html","web-dist/app.js","web-dist/app.css"):
            sources = list((ROOT / "poe2_atlas").glob(pattern))
            if not sources:
                raise RuntimeError(f"Missing package input {pattern}")
            for src in sources:
                dest = pkg / src.relative_to(ROOT / "poe2_atlas")
                dest.parent.mkdir(exist_ok=True)
                shutil.copyfile(src,dest)
        for name in ("NOTICE.md","LICENSE","web/THIRD_PARTY_NOTICES.txt"):
            shutil.copyfile(ROOT/name,pkg/Path(name).name)
        subprocess.run([stage/"python.exe","-I","-B","-X","utf8","-c",
                        "import uvicorn,requests,zstandard,sqlite3,PIL.Image; from poe2_atlas.lab import app_factory; app_factory()"],
                       cwd=stage,check=True)
        final = OUT / "runtime"
        if final.exists():
            if final.resolve().parent != OUT.resolve():
                raise RuntimeError("Unexpected runtime directory")
            shutil.rmtree(final)
        stage.rename(final)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--offline",action="store_true")
    prepare(cli.parse_args().offline)
