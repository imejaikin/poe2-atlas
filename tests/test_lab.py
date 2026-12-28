import unittest
from importlib.util import find_spec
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

    def test_target_and_graph_api(self):
        self.assertTrue(self.send("compare_build",{"guide":"waggle"}).json()["demo"])
        self.send("connections",{"topic":"Freeze","goal":"Shatter"})
        r=self.send("graph_rag",{"question":"How does Winter's Bite enable Herald of Ice?"}).json()
        self.assertEqual(r["backend"],"lexical")
        self.assertEqual(len(r["paths"][0]),3)
        self.assertEqual(self.send("compare_build",{"path":"private.xml"}).status_code,422)

    def test_character_and_audit(self):
        d = self.send("character",{}).json()
        self.assertTrue(d["demo"])
        self.assertEqual(d["audit"], self.send("build_audit",{}).json())
        result = self.send("checked_answer", {"question":"free spirit"}).json()
        self.assertTrue(result["verified"])
        self.assertEqual(result["claims"][0]["value"],10)
        result = self.send("checked_answer", {"question":"free spirit","citations":result["claims"]}).json()
        self.assertEqual(result["checked_citations"],2)
        self.assertEqual(self.send("character",{"xml":"local"}).status_code,422)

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

    def test_graph_loading_and_simulation_have_separate_capacity(self):
        from concurrent.futures import ThreadPoolExecutor
        from threading import Event
        entered, finish = Event(), Event()

        def slow_graph(**kw):
            entered.set()
            finish.wait(5)
            return {}

        with patch.object(lab, "demo_trace", side_effect=slow_graph), ThreadPoolExecutor(1) as pool:
            request = pool.submit(self.send, "connections", {"topic":"Freeze", "discover":True})
            try:
                self.assertTrue(entered.wait(3))
                self.assertEqual(self.send("connections", {"topic":"Freeze"}).status_code, 429)
                self.assertEqual(self.send("route", {"question":"Price check"}).status_code, 200)
                self.assertEqual(self.send("optimize", {}).status_code, 422)
            finally:
                finish.set()
            self.assertEqual(request.result().status_code, 200)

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
        if not (lab.WEB / "app.js").exists():
            self.skipTest("Run npm run build in web")
        for path in ["/app.js","/app.css"]:
            self.assertEqual(self.client.get(path).status_code,200)
