import unittest
from importlib.util import find_spec
from pathlib import Path
from unittest.mock import patch

from poe2_atlas import lab


@unittest.skipUnless(find_spec("fastapi") and find_spec("httpx"), "Needs lab extra and httpx")
class Lab(unittest.TestCase):
    def setUp(self):
        from fastapi.testclient import TestClient
        self.client = self.enterContext(TestClient(lab.app_factory(), base_url="http://127.0.0.1"))
        self.marker = {"X-Atlas-Lab":"1"}

    def send(self, tool, args):
        return self.client.post("/api/run/"+tool, json=args, headers=self.marker)

    def test_isolated_demo_and_redacted_history(self):
        with patch.object(lab.service, "call", side_effect=AssertionError):
            text = "This private question must never appear in traces"
            self.assertEqual(self.send("advise", {"question":text}).json()["status"], "routing_only")
            self.assertEqual(self.send("advise", {"question":42}).status_code,422)
            self.assertEqual(self.send("advise", {"question":text,"skill":"Ice"}).status_code,422)
            for tool in ("simulate","optimize"):
                self.assertEqual(self.send(tool, {}).status_code,422)
        data = self.client.get("/api/stats").json()
        self.assertFalse(data["personal"])
        self.assertNotIn(text,str(data))
        self.assertEqual(len(data["recent"]),5)
        for row in data["recent"]:
            self.assertEqual(set(row), {"tool","status","ms"})

    def test_synthetic_path(self):
        r = self.send("connections", {"topic":"Winter's Bite","goal":"Herald of Ice"})
        self.assertEqual(r.json()["version"], "synthetic")
        path = r.json()["paths"][0]
        self.assertEqual([e["to"] for e in path], ["Freeze","Shatter","Herald of Ice"])
        self.assertTrue(all(e["source"]=="Synthetic example" for e in path))

    def test_host_origin_and_payload_limits(self):
        self.assertEqual(self.client.get("/",headers={"host":"untrusted.invalid"}).status_code,400)
        self.assertEqual(self.client.get("/",headers={"origin":"https://untrusted.invalid"}).status_code,403)
        self.assertEqual(self.client.post("/api/run/route",json={}).status_code,403)
        self.assertEqual(self.send("route", {"question":"a"*33000}).status_code,413)
        self.assertEqual(self.send("sync-db", {}).status_code,404)
        self.assertEqual(self.client.get("/").headers["cache-control"],"no-store")

    def test_web_assets_if_built(self):
        if not (Path(lab.__file__).resolve().parents[1]/"web/web-dist/app.js").exists():
            self.skipTest("Run npm run build in web")
        for path in ["/app.js","/app.css"]:
            self.assertEqual(self.client.get(path).status_code,200)
