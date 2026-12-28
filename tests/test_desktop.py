import tempfile
import unittest
from importlib.util import find_spec
from pathlib import Path

from poe2_atlas import builds, desktop


class Saves(unittest.TestCase):
    def test_validate_save(self):
        desktop.validate_save(builds.DEMO)
        with tempfile.TemporaryDirectory() as d:
            xml = Path(d) / "build.xml"
            for value in (b"<not-a-build/>", b"<!DOCTYPE x><PathOfBuilding2/>",
                          b"<PathOfBuilding2>\0", b" " * 8_000_001):
                xml.write_bytes(value)
                with self.assertRaises(ValueError):
                    desktop.validate_save(xml)


@unittest.skipUnless(find_spec("fastapi") and find_spec("httpx"), "Needs lab extra and httpx")
class Session(unittest.TestCase):
    def test_ticket_and_session(self):
        from fastapi.testclient import TestClient
        client = self.enterContext(TestClient(desktop.desktop_app(False, "ticket"),
                                              base_url="http://127.0.0.1:48923"))
        health = "/api/v1/health"
        start = "/start/ticket"
        self.assertEqual(client.get(health).status_code, 403)
        self.assertEqual(client.get("/start/bogus").status_code, 403)
        self.assertEqual(client.get(start, headers={"Host": "localhost:48923"}).status_code, 403)
        response = client.get(start, follow_redirects=False)
        self.assertEqual(response.status_code, 303)
        self.assertIn("HttpOnly", response.headers["set-cookie"])
        self.assertEqual(client.get(health).json()["mode"], "demo")
        self.assertEqual(client.get(health, headers={"Origin": "https://example.com"}).status_code, 403)
        client.cookies.clear()
        self.assertEqual(client.get(start).status_code, 403)
        self.assertEqual(client.get(health).status_code, 403)
