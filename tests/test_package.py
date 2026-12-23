import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from poe2_atlas import builds, engine, service


class PortablePackage(unittest.TestCase):
    def run_clean(self, *args, data=""):
        with tempfile.TemporaryDirectory() as work:
            home = Path(work) / "atlas data"
            env = {k: v for k, v in os.environ.items() if not k.startswith("ATLAS_")}
            env["ATLAS_HOME"] = str(home)
            proc = subprocess.run(
                [sys.executable, "-B", "-X", "utf8", "-m", "poe2_atlas", *args],
                cwd=Path(__file__).resolve().parents[1], env=env, input=data,
                capture_output=True, encoding="utf-8", check=True, timeout=15,
            )
            self.assertFalse(home.exists(), "read-only operation wrote local state")
            return [json.loads(line) for line in proc.stdout.splitlines()]

    def test_synthetic_profile(self):
        profile, = self.run_clean("demo")
        self.assertTrue(profile["demo"])
        self.assertEqual(profile["gear"], {"Ring 1": "Example Band"})
        self.assertEqual(profile["links"]["Killing Palm"][0][0], "1")

    def test_missing_files_do_not_break_protocol(self):
        def request(i, name):
            return json.dumps(dict(id=i, jsonrpc="2.0", method="tools/call",
                                   params=dict(name=name, arguments={}))) + "\n"
        result = self.run_clean("serve", data=request(1, "brief") + request(2, "knowledge_status"))
        for i, hint in enumerate(["ATLAS_BUILD", "sync-db"]):
            self.assertTrue(result[i]["result"]["isError"])
            self.assertIn(hint, result[i]["result"]["content"][0]["text"])

    def test_installer_preview_is_explicit_and_never_used_for_calculations(self):
        requests = "".join(json.dumps(dict(id=i, jsonrpc="2.0", method="tools/call",
                                          params=dict(name=name, arguments=args))) + "\n"
                           for i, (name, args) in enumerate([
                               ("brief", {}), ("brief", {"path": "x"}),
                               ("simulate", {"skill": "Killing Palm"})], 1))
        preview, invalid, simulation = self.run_clean("serve", "--preview", data=requests)
        summary = json.loads(preview["result"]["content"][0]["text"])
        self.assertTrue(summary["demo"])
        self.assertIn("build.xml", summary["warnings"][0])
        self.assertTrue(invalid["result"]["isError"])
        self.assertTrue(simulation["result"]["isError"])

    def test_tools_have_no_write_or_path_input(self):
        for tool in service.TOOLS.values():
            self.assertTrue(tool["annotations"]["readOnlyHint"])
            self.assertFalse(tool["inputSchema"]["additionalProperties"])
            self.assertFalse({"path", "file", "xml", "url"} & tool["inputSchema"]["properties"].keys())

    def test_disabled_set_is_rejected(self):
        _, root = engine.load(builds.DEMO)
        with self.assertRaisesRegex(ValueError, "disabled"):
            engine.scenario(root, "Killing Palm", 2)

    def test_english_report_and_mcp_help(self):
        requests = "".join(json.dumps(dict(id=i, jsonrpc="2.0", method=method)) + "\n"
                           for i, method in enumerate(("initialize", "tools/list"), 1))
        init, listing = self.run_clean("serve", data=requests)
        self.assertIn("brief", init["result"]["instructions"])
        self.assertNotRegex(json.dumps([init, listing], ensure_ascii=False), "[А-Яа-яЁё]")
        with tempfile.TemporaryDirectory() as work:
            env = dict(os.environ, ATLAS_HOME=work, ATLAS_BUILD=str(builds.DEMO))
            subprocess.run([sys.executable, "-B", "-X", "utf8", "-m", "poe2_atlas", "report"],
                           env=env, check=True, capture_output=True, timeout=15)
            html = (Path(work) / "Atlas.html").read_text(encoding="utf-8")
            self.assertIn('lang="en"', html)
            self.assertIn("Weapon comparison", html)
            self.assertNotRegex(html, "[А-Яа-яЁё]")
