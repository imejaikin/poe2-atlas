from concurrent.futures import ThreadPoolExecutor
from importlib.util import find_spec
import json
import os
import subprocess
import sys
import threading
import time
from unittest import TestCase,skipUnless
from unittest.mock import patch

from poe2_atlas import builds, lab, service


@skipUnless(find_spec("fastapi") and find_spec("httpx"),"Needs lab dependencies")
class Contract(TestCase):
    def test_loot_bulk_limit_and_privacy(self):
        client=self.client()
        text="Rarity: Rare\nPrivate test\nIron Ring\n+50 to maximum Life\n"*500
        url="/api/v1/run/loot_batch"
        result=client.post(url,json={"text":text+"\n"*33000})
        self.assertEqual(result.status_code,200)
        self.assertEqual(result.json()["total"],500)
        self.assertTrue(result.json()["demo"])
        self.assertEqual(client.post(url,json={"saved":True}).status_code,422)
        self.assertNotIn("Private test",client.get("/api/v1/stats").text)
        self.assertEqual(client.post("/api/v1/run/brief",json={"text":text*2}).status_code,413)

    def client(self, personal=False):
        from fastapi.testclient import TestClient
        return self.enterContext(TestClient(lab.app_factory(personal=personal),
                      base_url="http://127.0.0.1",headers={"X-Atlas-Lab":"1"}))

    def test_brief_across_transports(self):
        client=self.client()
        env=dict(os.environ, ATLAS_BUILD=str(builds.DEMO))
        def invoke(*args,body):
            r=subprocess.run([sys.executable,"-B","-X","utf8","-m","poe2_atlas",*args],
                             env=env,input=json.dumps(body)+"\n",capture_output=True,encoding="utf8",
                             check=True,timeout=12)
            return json.loads(r.stdout)
        cli=invoke("call","brief",body={})
        self.assertTrue(cli["demo"])
        mcp=invoke("serve",body=dict(jsonrpc="2.0",method="tools/call",id=1,
                                     params=dict(name="brief",arguments={})))
        self.assertEqual(cli,json.loads(mcp["result"]["content"][0]["text"]))
        for url in ("/api/run/brief","/api/v1/run/brief"):
            self.assertEqual(cli,client.post(url,json={}).json())

    def test_openapi_and_redaction(self):
        client=self.client()
        spec=client.get("/api/v1/openapi.json").json()
        self.assertEqual(spec["info"]["version"],"3.5.0")
        for tool in ("checked_answer","connections","optimize","simulate","rag","brief","trade_search","compare_offers","respec","compare_drop","check_snapshot","upgrade_plan","verify_claims","compare_build","graph_rag"):
            route=spec["paths"]["/api/v1/run/"+tool]["post"]
            ref=route["requestBody"]["content"]["application/json"]["schema"]["$ref"]
            model=spec["components"]["schemas"][ref.split("/")[-1]]
            self.assertEqual(set(model["properties"]),set(service.TOOLS[tool]["inputSchema"]["properties"]))
            self.assertEqual(route["responses"]["422"]["content"]["application/json"]["schema"]["$ref"],
                             "#/components/schemas/Failure")
        for args in ({"topic":"private-name","depth":"3"},{"topic":"private-name","depth":9},
                     {"topic":"private-name","unknown":1},{"topic":"private-name","discover":False}):
            res=client.post("/api/v1/run/connections",json=args)
            self.assertEqual(res.status_code,422)
            self.assertNotIn("private-name",res.text)
        self.assertNotIn("private-name",client.get("/api/v1/stats").text)

    def test_lexical_demo_never_touches_personal_data(self):
        client=self.client()
        with patch.object(service,"call",side_effect=AssertionError):
            data=client.post("/api/v1/run/rag",json={"query":"Freeze"}).json()
            self.assertEqual(data["version"],"synthetic")
            self.assertTrue(data["hits"])
            res=client.post("/api/v1/run/rag",json={"query":"Freeze","mode":"guided"})
            self.assertEqual(res.status_code,422)

    def test_bounded_queue_and_timings(self):
        client=self.client(True)
        release=threading.Event()
        def slow(*args):
            release.wait(5)
            return {}
        def submit():
            return client.post("/api/v1/run/simulate",json={"skill":"private-skill","weapon_set":1})
        with patch.object(service,"call",side_effect=slow),ThreadPoolExecutor(3) as pool:
            jobs=[pool.submit(submit) for _ in range(3)]
            try:
                for _ in range(100):
                    if client.get("/api/v1/health").json()["pending"]==3:
                        break
                    time.sleep(.01)
                self.assertEqual(submit().status_code,429)
            finally:
                release.set()
            self.assertTrue(all(job.result().status_code==200 for job in jobs))
        recent=client.get("/api/v1/stats").json()["recent"]
        self.assertEqual(len(recent),4)
        self.assertGreater(max(row["queue_ms"] for row in recent),0)
        self.assertGreater(max(row["run_ms"] for row in recent),0)
        self.assertNotIn("private-skill",str(recent))
        self.assertEqual(client.get("/api/v1/health").json()["pending"],0)
