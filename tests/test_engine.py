import unittest
from copy import deepcopy
from poe2_atlas import builds,engine,service


DIRK="""Item Class: Daggers
Rarity: Magic
Arcing Charged Dirk of the Pugilist
--------
Item Level: 66
{ Prefix Modifier "Arcing" (Tier: 5) }
Adds 1(1-4) to 70(63-82) Lightning Damage
{ Suffix Modifier "of the Pugilist" (Tier: 6) }
Causes 29(21-30)% increased Stun Buildup"""

RING="""Item Class: Rings
Rarity: Rare
Test Ring
Iron Ring
--------
Item Level: 58
--------
Adds 1 to 4 Physical Damage to Attacks
--------
+86(80-99) to maximum Life
+17(16-20)% to Lightning Resistance"""


class TestInput(unittest.TestCase):
    def test_bad_arguments(self):
        for name,args in [("simulate",{"skill":"x","weapon_set":True}),
                          ("paths",{"skill":"x","weapon_set":0,"points":2}),
                          ("simulate",{"skill":"x","xml":"other"}),
                          ("craft",{"item":"x","target":"x"}),
                          ("market",{"offers":[]})]:
            with self.assertRaises(ValueError):
                service.call(name,args)

    @unittest.skipUnless((builds.POB/"Data/ModItem.lua").is_file(),"Needs local PoB")
    def test_affixes(self):
        r=service.call("craft",dict(item=DIRK,target="Level of all Melee Skills"))
        self.assertEqual(r["occupied"],{"Prefix":1,"Suffix":1})
        self.assertEqual(r["unresolved"],[])
        self.assertEqual(r["tiers"][0]["affix"],"of Battle")
        self.assertIn("ilvl",r["tiers"][-1]["blocked"])
        q=service.call("craft",dict(item=DIRK,target="Arcing"))
        self.assertIn("occupied_group",q["tiers"][0]["blocked"])


@unittest.skipUnless((builds.POB/"lua51.dll").is_file() and builds.PERSONAL.is_file(),"Local Windows PoB")
class TestEngine(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.path=builds.PERSONAL
        cls.s,cls.r=engine.load(cls.path)
        if not {"Blade of Night","Shadow Assault"}<=cls.s["links"].keys():
            raise unittest.SkipTest("Needs the Infinite Eclipse reference build")

    def test_saved_and_variants(self):
        base=engine.scenario(self.r,"вешка",1,ambush=True,enemy="None")
        second=engine.scenario(self.r,"вешка",2,ambush=True,enemy="None",shared=True)
        alt=deepcopy(base)
        _, group = engine.skill_group(base, "вешка")
        enabled = {gem.get("nameSpec") for gem in group.findall("Gem")[1:] if gem.get("enabled") != "false"}
        old = next((name for name in ("Lightning Attunement", "Momentum") if name in enabled), None)
        if not old or "Elemental Armament II" in enabled:
            self.skipTest("Different links")
        engine.swap_support(alt,"вешка",old,"Elemental Armament II")
        data=engine.calculate([self.r,base,second,alt,self.r])
        self.assertEqual(data[0],data[-1])
        saved={x.get("stat"):float(x.get("value")) for x in self.r.findall("Build/PlayerStat")
               if x.get("stat") in engine.METRICS}
        for key in ("TotalDPS","AverageDamage","ManaCost","Life","Mana","Spirit","SpiritUnreserved","FireResist","ChaosResist"):
            self.assertAlmostEqual(data[0][key],saved[key],places=5)
        self.assertEqual(data[1]["part"],"Ambushing")
        self.assertEqual(data[2]["set"],2)
        self.assertEqual(data[1]["weapons"][1],data[2]["weapons"][1])
        self.assertIn("Elemental Armament II",data[3]["supports"])
        self.assertNotEqual(data[1]["TotalDPS"],data[3]["TotalDPS"])
        self.assertEqual(self.s["signature"],builds.digest(self.path))

    def test_path_against_reloaded_xml(self):
        result=service.call("paths",dict(skill="вешка",weapon_set=1,points=2,ambush=True,enemy="None"),self.path)
        best=result["best"][0]
        self.assertTrue(1<=len(best["path"])<=2)
        self.assertEqual(best["path"][-1],best["node"])
        root=engine.scenario(self.r,"Blade of Night",1,ambush=True,enemy="None")
        tree=root.find("Tree")
        spec=tree.findall("Spec")[int(tree.get("activeSpec","1"))-1]
        spec.set("nodes",spec.get("nodes")+","+ ",".join(map(str,best["path"])))
        self.assertAlmostEqual(engine.calculate([root])[0]["TotalDPS"],best["dps"],delta=0.01)

    def test_offers(self):
        offer=dict(item=RING,chaos=1,gold=10)
        data=service.call("market",dict(skill="Shadow Assault",weapon_set=1,slot="Ring 1",budget=2,gold=10,
                          league="test",observed="test",offers=[offer,dict(offer,gold=11),dict(offer,chaos=3)]),self.path)
        self.assertEqual(data["over_budget"],[2,3])
        self.assertEqual(data["offers"][0]["item"],"Test Ring")
        with self.assertRaises(ValueError):
            engine.swap_item(deepcopy(self.r),1,"Boots",RING)

    def test_sources(self):
        data=service.call("connections",dict(topic="вешка"),self.path)
        self.assertTrue(any("XML"==edge[-1] for edge in data["edges"]))
        self.assertTrue(any("mobalytics" in edge[-1] for edge in data["edges"]))
