"""Install the public Atlas wheel and register its stdio server with Codex."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.request

VERSION = "3.0.0"
WHEEL = f"poe2_atlas-{VERSION}-py3-none-any.whl"
URL = f"https://github.com/imejaikin/poe2-atlas/releases/download/v{VERSION}/{WHEEL}"
SHA256 = "e8536f48c2a7950623d0659b2952414bab5b758eaccd81b8cf013826561b000c"
SERVER = ["-I", "-B", "-X", "utf8", "-m", "poe2_atlas", "serve"]


def fetch(destination):
    # Avoid inheriting application-specific TLS debugging in this installer.
    os.environ.pop("SSLKEYLOGFILE", None)
    with urllib.request.urlopen(URL, timeout=60) as response:
        payload = response.read(2_000_000)
    if hashlib.sha256(payload).hexdigest() != SHA256:
        raise RuntimeError("Wheel checksum mismatch. No package was installed.")
    destination.write_bytes(payload)


def codex_json(cli, *args):
    result = subprocess.run([cli, "mcp", *args, "--json"], capture_output=True, timeout=45)
    if result.returncode:
        raise RuntimeError("Cannot read Codex settings. Check 'codex mcp list' and your CLI version.")
    return json.loads(result.stdout)


def matches(entry, python, args, settings):
    transport = entry["transport"]
    return (entry.get("enabled") and transport["type"] == "stdio"
            and transport["command"] == str(python) and transport["args"] == args
            and (transport.get("env") or {}) == settings)


def check_server(python, args, settings):
    # Probe the exact stdio command locally. Do not send an XML or a prompt to Codex.
    messages = [
        {"id": 1, "method": "initialize", "params": {"protocolVersion": "2025-06-18",
         "capabilities": {}, "clientInfo": {"name": "atlas-install", "version": VERSION}}},
        {"method": "notifications/initialized"},
        {"id": 2, "method": "tools/list"},
        {"id": 3, "method": "tools/call", "params": {"name": "brief", "arguments": {}}},
    ]
    lines = "".join(json.dumps(dict(jsonrpc="2.0", **msg)) + "\n" for msg in messages)
    result = subprocess.run([str(python), *args], input=lines.encode(), capture_output=True,
                            timeout=45, env={**os.environ, **settings})
    if result.returncode:
        raise RuntimeError("Atlas failed to start. Check the Python installation and Atlas paths.")
    hello, listing, brief = [json.loads(line)["result"] for line in result.stdout.splitlines()]
    if hello["serverInfo"] != {"name": "poe2-atlas", "version": VERSION} or len(listing["tools"]) != 28:
        raise RuntimeError("Unexpected Atlas version or tool list.")
    if brief["isError"]:
        raise RuntimeError("Cannot read your build. Check the selected PoB2 XML and try again.")
    return json.loads(brief["content"][0]["text"])["demo"]


def install(cli, name, home, build=None):
    if not re.fullmatch(r"[a-zA-Z0-9_-]+", name):
        raise ValueError("Use letters, digits, underscores or hyphens for --name.")
    runtime = home / "runtime" / name
    python = runtime / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    marker = runtime / ".atlas-managed"
    settings = {"ATLAS_HOME": str(home)}
    for key in ("ATLAS_POB", "ATLAS_GRAPHICS", "ATLAS_MODEL", "ATLAS_ROUTE_CHECKER"):
        if os.environ.get(key):
            settings[key] = str(Path(os.environ[key]).expanduser().resolve())
    args = list(SERVER)
    if build:
        if not build.is_file():
            raise ValueError("Choose an existing PoB2 XML for --build or ATLAS_BUILD.")
        settings["ATLAS_BUILD"] = str(build)
    else:
        settings["ATLAS_BUILD"] = str(home / "build.xml")
        args.append("--preview")

    existing = next((e for e in codex_json(cli, "list") if e["name"] == name), None)
    if existing and not matches(existing, python, args, settings):
        raise RuntimeError(f"Codex already has a different '{name}' entry. Use --name with another name.")
    if runtime.exists() and not marker.is_file():
        raise RuntimeError("The target directory is not managed by Atlas. Use another --name.")

    if not (python.is_file() and marker.is_file() and marker.read_text("ascii") == VERSION):
        print(f"Downloading PoE2 Atlas {VERSION} and verifying SHA-256...", flush=True)
        with tempfile.TemporaryDirectory() as work:
            wheel = Path(work) / WHEEL
            fetch(wheel)
            runtime.mkdir(parents=True, exist_ok=True)
            marker.write_text("installing", encoding="ascii")
            subprocess.run([sys.executable, "-I", "-m", "venv", str(runtime)], check=True)
            subprocess.run([str(python), "-I", "-m", "pip", "--isolated", "--disable-pip-version-check",
                            "install", "--no-index", "--no-deps", "--force-reinstall", str(wheel)], check=True)
            marker.write_text(VERSION, encoding="ascii")

    demo = check_server(python, args, settings)
    if not existing:
        env_args = [arg for key, value in settings.items() for arg in ("--env", f"{key}={value}")]
        subprocess.run([cli, "mcp", "add", name, *env_args, "--", str(python), *args],
                       check=True, timeout=45)
    if not matches(codex_json(cli, "get", name), python, args, settings):
        raise RuntimeError("Codex did not confirm the requested configuration.")
    print(f"Ready: {name} v{VERSION}, 28 MCP tools. Open a new Codex chat and ask Atlas to run brief.")
    if demo:
        print("Demo only. Save your PoB2 XML here to switch to your character:", settings["ATLAS_BUILD"])
    print("Atlas Python:", python)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--name", default="poe2-atlas", help="Codex MCP server name")
    parser.add_argument("--build", default=os.environ.get("ATLAS_BUILD"), help="Existing PoB2 XML")
    options = parser.parse_args()
    if sys.version_info < (3, 11):
        parser.error("Use Python 3.11 or newer with venv and pip.")
    cli = shutil.which("codex")
    if not cli:
        parser.error("Install Codex CLI first and make sure 'codex --version' works in this terminal.")
    home = Path(os.environ.get("ATLAS_HOME") or Path.home() / ".poe2-atlas").expanduser().resolve()
    build = Path(options.build).expanduser().resolve() if options.build else None
    try:
        install(cli, options.name, home, build)
    except (OSError, ValueError, KeyError, RuntimeError, subprocess.SubprocessError) as exc:
        parser.exit(1, f"Atlas setup failed: {exc}\n")


if __name__ == "__main__":
    main()
