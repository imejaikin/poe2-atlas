from importlib.util import find_spec
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase, skipUnless
from unittest.mock import patch

from poe2_atlas import builds, journal, lab, service, settings

GEM = """Item Class: Jewels
Rarity: Rare
Private Sample
Diamond
--------
Item Level: 75
{ Prefix Modifier "Clashing" (Tier: 1) — Damage, Attack }
12(8-12)% increased Melee Damage
Empowered Attacks deal 16(12-18)% increased Damage
3(2-4)% increased Attack Speed"""
ARGS=dict(league="Test League",text=GEM)
ASKS=[{"chaos":x} for x in (4,5,6)]


class Journal(TestCase):
    def setUp(self):
        self.home=Path(self.enterContext(TemporaryDirectory()))
        self.enterContext(patch.object(settings,"HOME",self.home))
        self.path=self.home/"mock.xml"
        self.path.write_bytes(builds.DEMO.read_bytes())

    def run_batch(self,write=False,**args):
        return service.call("loot_batch",{**ARGS,**args},self.path,save_history=write)["rows"][0]

    def test_isolation(self):
        self.assertNotIn("history",self.run_batch())
        self.run_batch(True,history=False)
        service.call("loot_batch",{"text":GEM},self.path,save_history=True)
        service.call("loot_batch",ARGS,builds.DEMO,save_history=True)
        self.assertEqual(list(self.home.glob("*.sqlite")),[])
        self.assertNotIn("loot_record",service.TOOLS)
        self.assertEqual(service.call("loot_history",dict(league="Test League"))["total"],0)

    def test_chat_batch_replay_and_overlapping_screenshots(self):
        league=ARGS["league"]
        rows=[dict(text=GEM,kind="estimate",note="Hold"),
              dict(text=GEM,kind="sale",amount=5,currency="divine")]
        first=journal.chat_batch(league,"one",rows)
        self.assertEqual([x["status"] for x in first],["saved","saved"])
        self.assertEqual([x["status"] for x in journal.chat_batch(league,"one",rows)],["existing"]*2)
        key=first[0]["id"]
        sale=dict(item_id=key,kind="sale",amount=5,currency="divine")
        self.assertEqual(journal.chat_batch(league,"two",[sale])[0]["status"],"possible_duplicate")
        other=dict(rows[1],text="Rarity: Rare\nPrivate Sample\nDiamond")
        self.assertEqual(journal.chat_batch(league,"three",[other])[0]["status"],"possible_duplicate")
        self.assertEqual(journal.browse(league)["total"],1)
        journal.chat_batch(league,"two",[dict(sale,distinct_sale=True)])
        self.assertEqual(len(journal.browse(league,item_id=key)["rows"][0]["events"]),3)
        self.assertEqual(journal.chat_batch("Another League","one",rows)[1]["status"],"saved")

    def test_chat_batch_rejects_conflict_and_rolls_back(self):
        league=ARGS["league"]
        entry=dict(text=GEM,kind="estimate",note="original")
        journal.chat_batch(league,"one",[entry])
        with self.assertRaises(ValueError):
            journal.chat_batch(league,"one",[dict(entry,text=GEM.replace("Sample","Other")),dict(entry,note="conflict")])
        self.assertEqual(journal.browse(league)["total"],1)

    def test_similarity_and_freshness(self):
        journal.ingest(**ARGS,kind="sale",amount=5,currency="divine",token="one",stamp=journal.now()-180000)
        history=self.run_batch(True,text=GEM+"\nNote: ~b/o 3 divine")["history"]
        self.assertTrue(history["exact"][0]["stale"])
        self.assertEqual(history["exact"][0]["amount"],5)
        self.assertEqual(self.run_batch(league="Other")["history"]["exact"],[])
        alt=GEM.replace("Private Sample","Another jewel").replace("16(","15(")
        altrow=self.run_batch(text=alt)
        self.assertEqual(altrow["history"]["similar"][0]["name"],"Private Sample")
        self.assertNotIn("market",altrow)
        for text in (alt.replace("Melee","Ranged"),alt.replace("3(","4("),alt+"\nCorrupted",
                     alt.replace("12(","25("),alt.replace("Diamond","Ruby")):
            self.assertFalse(self.run_batch(text=text)["history"]["similar"])
        self.assertEqual(journal.browse(ARGS["league"])["total"],1)

    def test_summary_handles_pages_notes_repeated_sales_and_currency(self):
        league=ARGS["league"]
        entries=[dict(text=GEM.replace("Sample",f"Gem {i}"),kind="sale",amount=0.1,currency="chaos")
                 for i in range(24)]
        entries.extend([dict(text=GEM,kind="sale",amount=2,currency="divine"),
                        dict(text=GEM,kind="estimate",amount=9,currency="chaos"),
                        dict(text=GEM,kind="market",sales=ASKS),
                        dict(text=GEM,kind="sale",amount=2,currency="divine",line=2,distinct_sale=True)])
        journal.chat_batch(league,"one",entries)
        journal.chat_batch(league,"one",entries)
        journal.chat_batch("Another League","one",entries[:1])
        page=journal.browse(league,query="DIAMOND Private",offset=20)
        self.assertEqual(len(page["rows"]),5)
        self.assertEqual(page["summary"],dict(sales=26,currencies={
            "chaos":dict(amount=2.4,count=24),"divine":dict(amount=4,count=2)}))
        self.assertEqual(journal.browse(league,query="Sample")["summary"]["sales"],2)
        self.assertEqual(journal.browse(league,query="Nothing")["summary"]["currencies"],{})

    def test_cross_channel_receipts(self):
        league=ARGS["league"]
        entry=dict(text=GEM,kind="sale",amount=3,currency="exalted")
        key=journal.chat_batch(league,"first",[entry])[0]["id"]
        args=dict(league=league,item_id=key,kind="sale",amount=3.0,currency="exalted",token="ui")
        pending=journal.save_event(**args)
        self.assertEqual(pending["status"],"possible_duplicate")
        self.assertTrue(pending["match"]["same_version"])
        self.assertEqual(journal.save_event(**args,distinct_sale=True)["status"],"saved")
        self.assertEqual(journal.save_event(**args)["status"],"existing")
        version=GEM.replace("Private Sample","PRIVATE SAMPLE").replace("16(","17(")
        partial=journal.ingest(league,version,"sale",amount=3,currency="exalted",token="another")
        self.assertFalse(partial["match"]["same_version"])
        self.assertEqual(journal.browse(league)["total"],1)
        self.assertEqual(journal.browse(league)["summary"]["sales"],2)
        with self.assertRaises(ValueError):
            journal.chat_batch(league,"bad",[dict(entry,note=False)])
        with self.assertRaises(ValueError):
            journal.chat_batch(league,"missing-unit",[dict(text=GEM,kind="sale",amount=6)])
        with self.assertRaises(ValueError):
            journal.browse(league,item_id="")
        with self.assertRaises(ValueError):
            journal.chat_batch(league,"bad",[dict(entry,text="Extra text\\n"+GEM)])
        self.assertEqual(journal.browse(league)["summary"]["sales"],2)

    def test_journal_failure_does_not_break_screening(self):
        with patch.object(journal,"database",side_effect=OSError):
            report=service.call("loot_batch",ARGS,self.path,save_history=True)
        self.assertTrue(report["history_unavailable"])
        self.assertNotIn("history",report["rows"][0])

    def test_magic_projection_and_rollback(self):
        text="""Item Class: Boots
Rarity: Magic
Fast Sample Boots
--------
Item Level: 80
{ Prefix Modifier "Fast" (Tier: 2) }
30% increased Movement Speed
{ Suffix Modifier "Warm" (Tier: 3) }
+35(31-35)% to Fire Resistance"""
        row=self.run_batch(True,text=text,listings=[dict(index=1,**r) for r in ASKS])
        self.assertEqual(row["history"]["exact"][0]["projection"],row["craft"]["essence"])
        with self.assertRaises(ValueError):
            journal.save_event(ARGS["league"],row["history"]["id"],"market",listings=ASKS)
        with self.assertRaises(ValueError):
            journal.ingest(**ARGS,kind="sale",amount=0,token="sale")
        self.assertEqual(journal.browse(ARGS["league"])["total"],1)

    def test_sales_and_asks(self):
        league=ARGS["league"]
        with patch.object(journal,"now",return_value=1800000000):
            for _ in range(2):
                info=self.run_batch(True,listings=[dict(index=1,**r) for r in ASKS],sales=[dict(index=1,chaos=8)])["history"]
            self.assertEqual(info["exact"][0]["signal"]["target"],5)
            self.assertEqual(journal.browse(league,sold=True)["total"],0)
            for _ in range(2):
                journal.save_event(league,info["id"],"sale",amount=5,currency="divine",hours=3,token="receipt")
            with self.assertRaises(ValueError):
                journal.save_event(league,info["id"],"sale",amount=7,token="receipt")
            with self.assertRaises(ValueError):
                journal.save_event("Other",info["id"],"sale",amount=5,token="receipt")
            self.assertEqual(journal.browse(league,query="sample",sold=True)["total"],1)
            events=journal.browse(league,item_id=info["id"])["rows"][0]["events"]
            self.assertEqual([x["kind"] for x in events],["sale","market"])
            self.assertEqual(events[0]["hours"],3)
            self.assertNotIn("listings",events[1])
            self.assertEqual(len(self.run_batch()["history"]["exact"]),2)

    @skipUnless(find_spec("fastapi") and find_spec("httpx"),"Needs lab dependencies")
    def test_http_restart_demo_and_headers(self):
        from fastapi.testclient import TestClient
        self.enterContext(patch.object(builds,"PERSONAL",self.path))
        def client(personal=True):
            return self.enterContext(TestClient(lab.app_factory(personal=personal),
                        base_url="http://127.0.0.1",headers={"X-Atlas-Lab":"1"}))
        c=client()
        prefix="/api/v1/run/"
        value=c.post(prefix+"loot_batch",json=ARGS).json()["rows"][0]["history"]
        data=dict(item_id=value["id"],league=ARGS["league"],kind="market",listings=ASKS)
        url=prefix+"loot_record"
        self.assertEqual(c.post(url,json=data,headers={"X-Atlas-Lab":"0"}).status_code,403)
        self.assertEqual(c.post(url,json=data).status_code,200)
        sale=dict(item_id=value["id"],league=ARGS["league"],kind="sale",token="id",amount=4,currency="exalted")
        self.assertEqual(c.post(url,json={**sale,"amount":0}).status_code,422)
        self.assertEqual(c.post(url,json=sale).json()["status"],"saved")
        duplicate=dict(sale,token="second")
        self.assertEqual(c.post(url,json=duplicate).json()["status"],"possible_duplicate")
        self.assertEqual(c.post(url,json=dict(duplicate,distinct_sale=True)).json()["status"],"saved")
        query=dict(league=ARGS["league"],sold=True)
        summary=c.post(prefix+"loot_history",json=query).json()["summary"]
        self.assertEqual(summary,dict(sales=2,currencies={"exalted":dict(amount=8,count=2)}))
        self.assertNotIn("Private Sample",c.get("/api/v1/stats").text)
        self.assertEqual(len(client().post(prefix+"loot_batch",json=ARGS).json()["rows"][0]["history"]["exact"]),2)
        demo=client(False)
        self.assertEqual(demo.post(url,json=sale).status_code,404)
        self.assertEqual(demo.post(prefix+"loot_history",json={"league":"Test League"}).status_code,404)
        self.assertNotIn("history",demo.post(prefix+"loot_batch",json=ARGS).json()["rows"][0])
