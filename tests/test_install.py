import io
from pathlib import Path
import tempfile
import tomllib
import unittest
from unittest.mock import patch

import install
from poe2_atlas import service


class Installer(unittest.TestCase):
    def test_release_metadata(self):
        project = Path(install.__file__).with_name("pyproject.toml")
        version = tomllib.loads(project.read_text("utf8"))["project"]["version"]
        hello = service.rpc(dict(id=1, jsonrpc="2.0", method="initialize"))
        self.assertEqual(hello["result"]["serverInfo"]["version"], version)
        self.assertEqual(install.VERSION, version)
        self.assertRegex(install.SHA256, r"^[0-9a-f]{64}$")
        # Windows PowerShell may pipe scripts using ASCII.
        Path(install.__file__).read_text("ascii")

    def test_corrupt_download_leaves_no_runtime_or_registration(self):
        with tempfile.TemporaryDirectory() as work, patch("install.codex_json", return_value=[]), \
                patch("urllib.request.urlopen", return_value=io.BytesIO(b"bad release")), \
                patch("subprocess.run") as run:
            home = Path(work) / "atlas"
            with self.assertRaisesRegex(RuntimeError, "checksum"):
                install.install("codex", "atlas", home)
            self.assertFalse(home.exists())
            run.assert_not_called()

    def test_conflict_keeps_the_existing_server(self):
        other = {"name": "atlas", "enabled": True, "transport": {"type": "http"}}
        with tempfile.TemporaryDirectory() as work, patch("install.codex_json", return_value=[other]), \
                patch("install.fetch") as fetch, patch("subprocess.run") as run:
            with self.assertRaisesRegex(RuntimeError, "--name"):
                install.install("codex", "atlas", Path(work))
            fetch.assert_not_called()
            run.assert_not_called()

    def test_no_path_traversal_or_missing_explicit_build(self):
        with tempfile.TemporaryDirectory() as work, patch("subprocess.run") as run:
            home = Path(work)
            with self.assertRaises(ValueError):
                install.install("codex", "../outside", home)
            with self.assertRaises(ValueError):
                install.install("codex", "atlas", home, home / "missing.xml")
            run.assert_not_called()
