"""Exercise NSIS and the actual WebView on a disposable GitHub Windows runner."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time


def rehearse():
    if sys.platform != "win32" or os.getenv("GITHUB_ACTIONS") != "true" or os.getenv("RUNNER_ENVIRONMENT") != "github-hosted":
        raise SystemExit("Use a disposable hosted Windows runner.")
    import winreg
    base = Path("build").resolve()
    app = Path(os.environ["LOCALAPPDATA"]) / "PoE2 Atlas"
    config = Path(os.environ["APPDATA"]) / "io.github.imejaikin.poe2atlas" / "desktop.json"
    home = base / "Fixture home"
    if app.exists() or config.exists() or home.exists():
        raise SystemExit("Refusing to overwrite an existing installation.")
    version = json.loads(Path("native/desktop/tauri.conf.json").read_text())["version"]
    current = base / f"PoE2-Atlas-{version}-windows-x64.exe"
    old = base / "previous.exe"
    env = dict(os.environ, WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS="--disable-gpu")
    results = {}
    files = [config, home / "build.xml", home / "loot-journal.sqlite"]

    def snapshot():
        return [hashlib.sha256(f.read_bytes()).digest() for f in files]

    def exercise(label, installer, expected):
        start = time.monotonic()
        subprocess.run([installer, "/S", *(["/UPDATE"] if label != "clean" else [])],
                       timeout=120, check=True)
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                            r"Software\Microsoft\Windows\CurrentVersion\Uninstall\PoE2 Atlas") as key:
            assert winreg.QueryValueEx(key, "DisplayVersion")[0] == expected
        source = (app / "runtime/poe2_atlas/lab.py").read_text("utf8")
        assert f'version="{expected}"' in source
        subprocess.run([app / "atlas-desktop.exe", "--smoke-demo"], env=env, timeout=85, check=True)
        results[label] = round(time.monotonic() - start, 2)
        print(label, expected, results[label], "seconds to rendered recommendation", flush=True)
        assert results[label] < 120
        time.sleep(2)

    exercise("clean", current, version)
    home.mkdir()
    config.parent.mkdir(parents=True, exist_ok=True)
    config.write_text(json.dumps({"home": str(home), "ru": True}), encoding="utf8")
    subprocess.run([app / "runtime/python.exe", "-I", "-B", "-X", "utf8", "-c", """
from poe2_atlas import builds, journal, settings
import shutil
shutil.copyfile(builds.DEMO, settings.BUILD)
journal.ingest('Test',chr(10).join(['Item Class: Rings','Rarity: Rare','private-rehearsal-canary','Iron Ring','--------','+20 to maximum Life']),'estimate',note='sample')
"""], env=dict(env, ATLAS_HOME=str(home)), check=True)
    original = snapshot()
    bad = base / "invalid.xml"
    bad.write_text("<invalid/>", encoding="utf8")
    rejected = subprocess.run([app / "atlas-desktop.exe", "--smoke-personal"],
                              env=dict(env, ATLAS_BUILD=str(bad)), timeout=85)
    assert rejected.returncode == 2, "Invalid XML must not count as a diagnosis"
    assert snapshot() == original
    time.sleep(2)
    for name, setup, target in [("fixture", old, "3.2.99"), ("upgrade", current, version),
                                ("rollback", old, "3.2.99")]:
        exercise(name, setup, target)
        assert snapshot() == original, f"{name} changed data"
    (base / "desktop-timing.json").write_text(json.dumps(results, indent=2), encoding="utf8")


if __name__ == "__main__":
    rehearse()
