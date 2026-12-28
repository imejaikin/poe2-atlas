import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET

from poe2_atlas import catalog, builds, service


@unittest.skipUnless(catalog.POB.is_dir(), "Local PoB catalogue required")
class TestCatalogue(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.db = Path(tmp.name) / "index.sqlite"
        cls.counts = catalog.build_index(dest=cls.db)

    def hits(self, q, kind=None, limit=3):
        return catalog.search(q, kind, limit, self.db)["hits"]

    def test_patch(self):
        item = self.hits("винтерс байт","unique",1)[0]
        self.assertEqual(item["name"],"Winter's Bite")
        self.assertIn("5 times",item["text"])
        self.assertNotIn("4 times",item["text"])
        self.assertIn("30 Spirit",self.hits("винд дансер","skill")[0]["text"])
        self.assertIn("Ire + Guilt + Guilt",self.hits("Stormkeeper","passive")[0]["text"])

    def test_aliases(self):
        self.assertEqual(self.hits("запас тьмы")[0]["name"],"Maximum Darkness")
        self.assertTrue(all("Charm" in i["name"] for i in self.hits("оберег","base")))
        self.assertIn("poe2db.tw",self.hits("стелс ливинг лайтнинг")[0]["source"])

    def test_guides(self):
        names = {hit["name"].split()[0] for hit in self.hits("эклипс инфильтратор","guide")}
        self.assertEqual(names,{"KingPinUwU","Waggle"})

    def test_bounds_and_read_only(self):
        before = builds.digest(self.db)
        self.assertEqual(self.hits("definitelynomatch82342"),[])
        for q, size in [("!",1),("abc",9),("a"*161,1)]:
            with self.assertRaises(ValueError):
                self.hits(q,limit=size)
        self.assertEqual(before,builds.digest(self.db))


class TestHistory(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.history = Path(tmp.name)/"history.sqlite"
        self.xml = Path(tmp.name)/"build.xml"
        self.fixture = builds.DEMO
        self.xml.write_bytes(self.fixture.read_bytes())

    def test_snapshot(self):
        self.assertTrue(service.call("brief",{},self.fixture)["demo"])
        self.assertIsNone(builds.changes(self.xml,self.history)["prior"])
        self.assertFalse(self.history.exists())

    def test_roundtrip(self):
        def record():
            return builds.record(self.xml,self.history)
        self.assertEqual(record()["status"],"baseline")
        self.xml.write_bytes(self.xml.read_bytes()+b"\n")
        self.assertEqual(record()["status"],"unchanged")
        doc=ET.parse(self.xml)
        doc.find("Build").set("level","73")
        doc.find(".//Gem[@nameSpec='Killing Palm']").set("quality","15")
        doc.find(".//PlayerStat[@stat='Life']").set("value","12345")
        doc.write(self.xml,encoding="utf-8")
        before = builds.digest(self.xml)
        changes=builds.changes(self.xml,self.history)["changes"]
        self.assertEqual(changes["level"],[72,73])
        self.assertIn("Killing Palm",changes["links"])
        self.assertEqual(changes["pob_stats"]["Life"][1],12345)
        self.assertEqual(record()["changes"],changes)
        self.assertEqual(builds.changes(self.xml,self.history)["changes"],changes)
        self.assertEqual(before,builds.digest(self.xml))

    def test_sets_and_same_name_reroll(self):
        a = builds.read_build(self.xml)
        b = builds.read_build(self.xml)
        a["nodes"]["2"]=[10]
        b["nodes"]["2"]=[20]
        a["gear"]["Ring 1"]=b["gear"]["Ring 1"]="Example Ring"
        a["items"]["Ring 1"]="original"
        b["items"]["Ring 1"]="rerolled"
        result = builds.diff(a,b)
        self.assertEqual(result["nodes"]["2"],{"added":[20],"removed":[10]})
        self.assertIn("Ring 1",result["gear"])

    def test_guide_match(self):
        s=dict(gear={"Weapon 1":"Winter's Bite"}, links={"Shroud":[]}, saved="test",
               ascendancy="Infiltrator",demo=True)
        guides=builds.match_guides(s)["guides"]
        self.assertFalse(guides[-1]["same_ascendancy"])
        king=next(g for g in guides if "KingPin" in g["name"])
        self.assertIn("Winter's Bite",king["found"])
        self.assertIn("Eclipse",king["missing"])

    def test_stdio(self):
        messages = [{"method":"initialize"},{"method":"tools/list"},
                    {"method":"tools/call","params":{"name":"record"}},
                    {"method":"tools/call","params":{"name":"brief","arguments":{"path":"any"}}}]
        request = "".join(json.dumps(dict(msg,jsonrpc="2.0",id=i))+"\n" for i,msg in enumerate(messages))
        proc=subprocess.run([sys.executable,"-B","-m","poe2_atlas","serve"],cwd=Path(__file__).resolve().parents[1],
                            input=request,encoding="utf8",capture_output=True,check=True,timeout=10)
        init,listing,denied,path=[json.loads(line)["result"] for line in proc.stdout.splitlines()]
        self.assertEqual(init["serverInfo"]["name"],"poe2-atlas")
        self.assertEqual({t["name"] for t in listing["tools"]},{"checked_answer","loot_history","price_signal","loot_batch","compare_drop","check_snapshot","upgrade_plan","verify_claims","compare_build","graph_rag","respec","trade_search","compare_offers","build_audit","optimize","advise","brief","guides","diff","search","simulate","paths","craft","market","connections","rag","knowledge_status","support_check","synergies","mod_tiers"})
        self.assertTrue(denied["isError"] and path["isError"])
