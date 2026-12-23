import unittest
from contextlib import closing
from unittest.mock import patch
from poe2_atlas import rag, knowledge, service, builds


class Boundaries(unittest.TestCase):
    def test_local_only(self):
        for name,args in [("rag",dict(query="test",path="file.xml")),
                          ("synergies",dict(limit=50)),("sync-db",{}),
                          ("mod_tiers",dict(base="Daggers",query="x",ilvl=-1)),
                          ("synergies",dict(points=4,replace_support="X"))]:
            with self.assertRaises(ValueError):
                service.call(name,args)

    def test_long_text_has_overlap(self):
        text=" ".join(str(i) for i in range(330))
        parts=list(knowledge.passages(text))
        self.assertTrue(all(len(p)<=490 for p in parts))
        self.assertTrue(set(parts[0].split()) & set(parts[1].split()))
        self.assertEqual(set(text.split()),set(" ".join(parts).split()))


@unittest.skipUnless(knowledge.INDEX.exists(),"run sync-db first")
class Retrieval(unittest.TestCase):
    def test_index_integrity(self):
        with closing(knowledge.open_db()) as db:
            m=knowledge.metadata(db)
            self.assertEqual(m["chunks"],db.execute("select count(*) from words").fetchone()[0])
            self.assertEqual(m["chunks"],db.execute("select count(*) from docs where length(vector)=1536").fetchone()[0])
            self.assertGreater(m["compatibility"],15000)
            self.assertGreater(m["mod_rows"],22000)
            self.assertGreaterEqual(m["pools"],70)
            with self.assertRaises(knowledge.sqlite3.OperationalError):
                db.execute("DELETE FROM meta WHERE 0")

    def test_ru_en_top3(self):
        cases=[("Укус зимы","Winter's Bite"),("Клинок ночи","Blade of Night"),("Затмение","Eclipse"),
               ("Stormkeeper","Stormkeeper"),("извлечение дополнительных проколов","Impale"),
               ("как восстановить тьму","Darkness"),("какие навыки дают славу за убийства","Glorious Carnage"),
               ("кто вытаскивает дополнительные проколы","Excision"),
               ("почему сбивает стелс ливинг лайтнинг","Stealth"),
               ("как дольше оставаться невидимым после удара","Stealth"),
               ("The Coming Calamity","The Coming Calamity"),("Glory","Glory")]
        with patch("socket.socket.connect",side_effect=AssertionError("network")):
            for query,match in cases:
                with self.subTest(query=query):
                    rows=service.call("rag",dict(query=query,limit=3))["hits"]
                    self.assertIn(match,[r["name"] for r in rows])
                    self.assertTrue(all(r["source"].startswith("https://poe2db.tw/us/") for r in rows))

    def test_skill_support_lists(self):
        self.assertTrue(rag.support_check("Клинок ночи","Living Lightning II")["compatible"])
        self.assertFalse(rag.support_check("Eclipse","Excision")["compatible"])
        with closing(knowledge.open_db()) as db:
            # Missing coverage must not be interpreted as a prohibition.
            if not db.execute("select 1 from coverage where slug in ('Leap_Slam','Pin')").fetchone():
                self.assertIsNone(rag.support_check("Leap Slam","Pin")["compatible"])
        self.assertTrue(rag.support_check("Eclipse","Rapid Casting II")["compatible"])

    def test_anoint_tier(self):
        hits=rag.search("Thrill of the Fight",kind="passive",limit=1)["hits"]
        self.assertIn("Liquid Despair, Liquid Envy, Concentrated Liquid Suffering",hits[0]["evidence"])

    def test_ilvl(self):
        self.assertEqual(rag.mod_tiers("Daggers","Maximum Darkness",49)["matches"],0)
        self.assertEqual(service.call("mod_tiers",dict(base="Daggers",query="Maximum Darkness",ilvl=61))["tiers"][0]["level"],"50")
        self.assertEqual(rag.mod_tiers("Daggers","Maximum Darkness",75)["tiers"][0]["level"],"75")
        self.assertTrue(rag.mod_tiers("Emerald","проколы")["matches"])

    @unittest.skipUnless(builds.PERSONAL.exists(),"requires personal PoB")
    def test_character(self):
        s=builds.read_build(builds.PERSONAL)
        if not {"Shadow Assault","Blade of Night","Eclipse"}<=s["links"].keys():
            self.skipTest("build has changed")
        before=s["signature"]
        report=service.call("synergies",dict(topic="Eclipse",goal="слава на боссе"))
        self.assertFalse(any("LifeGainedFromEnemyDeath" in x["name"] for x in report["ideas"]))
        self.assertTrue(any(x["source"].endswith("/Glory") for x in report["checks"]))
        owned=set(rag.equipped(s,0))|set(rag.allocated(s))
        for skill,goal in [("Blade of Night","из засады"),("Eclipse","тьма"),("Shadow Assault","проколы")]:
            ideas=service.call("synergies",dict(topic=skill,goal=goal))["ideas"]
            self.assertFalse(owned & {i["name"] for i in ideas if i["kind"]!="support"})
        for idea in rag.candidates(builds.PERSONAL,"Blade of Night","холод",kind="support")["ideas"]:
            self.assertTrue(rag.support_check("Blade of Night",idea["name"])["compatible"])
        self.assertEqual(before,builds.read_build(builds.PERSONAL)["signature"])


if __name__=="__main__":
    unittest.main()
