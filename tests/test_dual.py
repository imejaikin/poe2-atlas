from pathlib import Path
import unittest

from poe2_atlas import builds, engine, knowledge, optimizer, service
from tests.test_engine import RING

FIXTURE = Path(__file__).with_name("dual.xml")


class DualSets(unittest.TestCase):
    def test_support_families(self):
        names = ["Rapid Attacks I", "Rapid Attacks II"]
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            optimizer.check_categories(names,dict.fromkeys(names,"Rapid Attacks"))
        self.assertEqual(optimizer.check_categories(names,{names[0]:"Rapid Attacks"}),names[1:])

    @unittest.skipUnless((builds.POB/"lua51.dll").is_file(), "Local PoB 2")
    def test_two_weapons_and_reservations(self):
        before = builds.digest(FIXTURE)
        result = engine.simulate(FIXTURE,"Blade of Night")
        first, second = [x["base"] for x in result["results"]]
        self.assertEqual([first["set"],second["set"]],[1,2])
        self.assertEqual([first["weapons"][0],second["weapons"][0]],["First Knife","Second Knife"])
        self.assertEqual([first["SpiritUnreserved"],second["SpiritUnreserved"]],[10,40])
        self.assertGreater(second["TotalDPS"],first["TotalDPS"])
        for row in (first,second):
            self.assertFalse(optimizer.constraints(row,1,-60,0))
        self.assertEqual(before,builds.digest(FIXTURE))

    @unittest.skipUnless((builds.POB/"lua51.dll").is_file() and knowledge.INDEX.is_file(), "PoB + local index")
    def test_combined_path_item_and_support(self):
        before = builds.digest(FIXTURE)
        result = service.call("optimize",dict(skill="Blade of Night",weapon_set=1,
            points=2, budget=1,gold=0,min_resist=-60,changes=[
                dict(slot="Ring 1",item=RING,chaos=1,gold=0),
                dict(passive_node=630,chaos=0,gold=0),
                dict(replace_support="Momentum",with_support="Rapid Attacks II",chaos=0,gold=0)
            ]), FIXTURE)
        self.assertEqual(result["feasible"],8)
        best = result["frontier"][0]
        self.assertEqual(best["changes"],[1,2,3])
        self.assertEqual(best["path"],[13419,630])
        self.assertEqual(best["unknown_categories"],[])
        self.assertEqual(before,builds.digest(FIXTURE))
