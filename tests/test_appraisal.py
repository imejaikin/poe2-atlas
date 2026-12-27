import base64
import gzip
import json
from unittest import TestCase

from poe2_atlas import appraisal, builds, service


def row(raw, **options):
    return service.call("loot_batch", dict(text=raw,league="Example",**options), builds.DEMO)["rows"][0]


def observations(*values):
    return [dict(chaos=v) for v in values]


WAND = """Item Class: Wands
Rarity: Rare
Example
Siphoning Wand
Item Level: 71
{ Prefix Modifier "One" (Tier: 4) }
40(37-41)% more Spell Damage
{ Prefix Modifier "Two" (Tier: 2) }
23(22-24)% more Spell Damage
+39(38-41) to maximum Mana
{ Prefix Modifier "Three" (Tier: 2) }
+3 to Level of all Physical Spell Skills
{ Suffix Modifier "One" (Tier: 2) }
34(31-37)% increased Decay inflicted
{ Suffix Modifier "Two" (Tier: 2) }
Gain 32(28-35) Mana per enemy killed
{ Suffix Modifier "Three" (Tier: 3) }
22(22-24)% increased Cast Speed"""

DAGGER = """Item Class: Daggers
Rarity: Rare
Example
Midnight Dirk
Physical Damage: 100-200
Attacks per Second: 2.00
{ Prefix Modifier "Damage" }
140% increased Physical Damage
{ Suffix Modifier "Skills" }
+2 to Level of all Attack Skills
{ Suffix Modifier "Speed" }
16% increased Attack Speed
{ Suffix Modifier "Mana" }
Gain 32(28-35) Mana per enemy killed"""


class Appraisal(TestCase):
    def test_same_tiers_different_fit(self):
        item = row(WAND)
        fit = item["profile"]
        self.assertEqual(fit["fit"],"solid")
        self.assertEqual(fit["secondary"],["decay","mana_kill","mana_flat"])
        self.assertEqual(row(WAND.replace("Tier: 2","Tier: 1"))["profile"],fit)
        better = WAND.replace("34(31-37)% increased Decay inflicted","42% increased Critical Hit Chance for Spells")
        self.assertEqual(row(better)["profile"]["fit"],"strong")
        self.assertEqual(row(WAND.replace("Physical Spell","Chaos Spell"))["profile"]["extra"],["decay"])
        query = json.loads(gzip.decompress(base64.urlsafe_b64decode(item["trade"].split("/")[-1]+"===")))
        self.assertEqual(query["stats"][0]["filters"][0]["value"],dict(min=3,max=3))
        self.assertIsNone(row(WAND+"\nUnidentified")["profile"])

    def test_iron(self):
        self.assertEqual(row(DAGGER)["iron"],dict(status="review",replace="mana_kill"))
        self.assertEqual(row(DAGGER+"\nCorrupted")["iron"]["status"],"blocked")
        self.assertEqual(row(DAGGER+"\nFractured")["iron"]["status"],"blocked")
        for raw in (DAGGER+"\n+28 to Dexterity", DAGGER.replace("100-200","15-45"),DAGGER.replace("+2 to","+1 to")):
            self.assertEqual(row(raw)["iron"]["status"],"hold")
        self.assertEqual(row(DAGGER.split('{ Suffix Modifier "Mana"')[0])["iron"]["status"],"open_suffix")

    def test_jewels_and_boots(self):
        ruby = """Item Class: Jewels
Rarity: Magic
Sample Ruby
10(8-12)% increased Ignite Magnitude
18(12-18)% increased Flammability Magnitude"""
        self.assertEqual(row(ruby)["profile"]["fit"],"solid")
        self.assertEqual(row(ruby.replace("18(12-18)% increased Flammability Magnitude","4% increased Cast Speed"))["profile"]["fit"],"weak")
        boots = """Item Class: Boots
Rarity: Rare
Example
Boots
+120 to maximum Life
+35% to Cold Resistance
+40% to Fire Resistance"""
        self.assertEqual(row(boots)["profile"]["missing"],[{"move_speed":30}])
        self.assertEqual(row(boots+"\n30% increased Movement Speed")["profile"]["fit"],"strong")

    def test_age_is_not_a_sale(self):
        asks=[dict(chaos=n,hours=h) for n,h in [(25,24),(3,96),(3,96),(4,144),(5,48)]]
        direct = service.call("price_signal",{"listings":asks},builds.DEMO)
        self.assertEqual(row(WAND,listings=[dict(index=1,**a) for a in asks])["market"],direct)
        self.assertEqual((direct["median"],direct["target"],direct["stale"],direct["sales"]),(4,3,3,0))
        self.assertEqual(direct["decision"],"review")
        self.assertEqual(appraisal.signal(observations(3,3,4,5,25))["demand"],"unknown")

    def test_market_boundaries(self):
        for values in ((1,9,10,12),(1,2),(1,1,25,25,25)):
            result = appraisal.signal(observations(*values),cost=.1)
            self.assertIsNone(result["margin"])
            self.assertIsNone(result["target"])
        sold=observations(2,3,5)
        result=appraisal.signal(observations(6,7,8),sold,cost=4)
        self.assertEqual((result["target"],result["margin"],result["decision"]),(3,-1,"skip"))
        self.assertEqual(appraisal.signal(sales=sold)["sold_median"],3)
        self.assertEqual(appraisal.signal(observations(4,5,6),cost=1)["decision"],"review")
        for args in ({}, {"listings":[{"chaos":True}]},{"sales":[{"chaos":3,"hours":4}]},
                     {"listings":[{"chaos":1,"hours":-1}]},{"listings":observations(float("nan"))}):
            with self.assertRaises(ValueError):
                service.call("price_signal",args,builds.DEMO)
