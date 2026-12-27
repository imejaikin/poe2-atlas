import base64
import gzip
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from poe2_atlas import builds, loot_batch, service, settings

BOOTS = """Item Class: Boots
Rarity: Magic
Fast Sample Boots
--------
Item Level: 80
{ Prefix Modifier "Fast" (Tier: 2) }
30% increased Movement Speed
{ Suffix Modifier "Warm" (Tier: 3) }
+35(31-35)% to Fire Resistance"""
COAT = """Item Class: Body Armours
Rarity: Rare
Sample Coat
Example Jacket
--------
Evasion Rating: 298 (augmented)
Energy Shield: 92
Item Level: 75
{ Prefix Modifier "Defence" }
14(14-20)% increased Evasion and Energy Shield
{ Suffix Modifier "A" }
+40(36-40)% to Lightning Resistance
{ Suffix Modifier "B" }
+11(11-15)% to Cold Resistance
{ Suffix Modifier "C" }
+39(36-40)% to Fire Resistance"""
KNIFE = """Item Class: Daggers
Rarity: Magic
Fast Knife
Physical Damage: 30-90 (augmented)
Attacks per Second: 2.00 (augmented)
Item Level: 76
{ Prefix Modifier "Strong" }
100(85-109)% increased Physical Damage
{ Suffix Modifier "Fast" }
15(14-16)% increased Attack Speed"""


def check(text, **extra):
    return service.call("loot_batch",dict(text=text,**extra),builds.DEMO)


class Batch(TestCase):
    def test_wand(self):
        wand = """Item Class: Wands
Rarity: Rare
Sample
Siphoning Wand
Item Level: 71
40(37-41)% more Spell Damage
23(22-24)% more Spell Damage
+39(38-41) to maximum Mana
+3 to Level of all Physical Spell Skills
22(22-24)% increased Cast Speed"""
        row = check(wand, league="Example")["rows"][0]
        self.assertEqual(row["reason"], "caster")
        self.assertEqual(row["stats"]["more_spell"], 63)
        self.assertFalse(row["equipped"])
        for key, mins in (("trade",[3,20,60,60]), ("broad_trade",[3,20])):
            body = json.loads(gzip.decompress(base64.urlsafe_b64decode(row[key].split("/")[-1]+"===")))
            self.assertEqual([x["value"]["min"] for group in body["stats"] for x in group["filters"]], mins)
            self.assertEqual(body["filters"]["type_filters"]["filters"]["category"]["option"], "weapon.wand")

    def test_exchange(self):
        args = dict(league="Example",exchange=True,base_costs=[dict(index=1,chaos=2)],
                    listings=[dict(index=1,chaos=p) for p in (3,3,4,5,*[25]*20)])
        with patch("poe2_atlas.exchange.snapshot") as snapshot:
            snapshot.return_value = {"status":"ok","essences":{"Greater Essence of the Body":.25}}
            row, repeat = check(BOOTS+"\n"+BOOTS,**args)["rows"]
            snapshot.assert_called_once_with("Example")
            self.assertEqual(row["item_key"],repeat["item_key"])
            self.assertTrue(row["market"]["gap"])
            self.assertEqual(row["market"]["cheap_count"],4)
            self.assertEqual(row["craft"]["margin_chaos"],.75)
            self.assertNotIn("margin_chaos",repeat["craft"])
            self.assertNotEqual(row["base_trade"], row["trade"])
            snapshot.return_value = {"status":"unavailable"}
            self.assertNotIn("margin_chaos",check(BOOTS,**args)["rows"][0]["craft"])
            with self.assertRaises(ValueError):
                check(BOOTS,**args,costs=args["base_costs"])

    def test_batch(self):
        report = check("\r\n".join([BOOTS, COAT, BOOTS, "Rarity:", KNIFE]),league="Example")
        boots, coat, repeat, invalid, knife = report["rows"]
        self.assertEqual(report["total"],5)
        self.assertEqual(report["counts"]["craft"],3)
        self.assertEqual(invalid["action"],"invalid")
        self.assertEqual(repeat["same_as"],1)
        self.assertEqual(coat["space"],{"prefix":2,"suffix":0})
        self.assertEqual(coat["action"],"skip")
        self.assertEqual(boots["craft"]["projected"]["life_flat"],100)
        self.assertEqual(knife["craft"]["projected"]["pdps"],208)
        payload = boots["trade"].split("/")[-1]
        q = json.loads(gzip.decompress(base64.urlsafe_b64decode(payload+"===")))
        self.assertEqual({x["value"]["min"] for x in q["stats"][0]["filters"]},{90,30,31})
        self.assertNotIn("raw",boots)

    def test_limit_and_mixed(self):
        self.assertEqual(check("\n".join([BOOTS]*576))["total"],576)
        for text in ("", "x"*1000001, "\n".join([BOOTS]*577)):
            with self.assertRaises(ValueError):
                check(text)
        ru = "Класс предмета: Кольца\nРедкость: Редкое\nОбразец\nКольцо\n+90 к максимуму здоровья"
        rows=check("unrecognized\n"+ru+"\nRarity: UNIQUE\nExample\nIron Ring")["rows"]
        self.assertEqual(rows[0]["action"],"invalid")
        self.assertEqual(rows[1]["stats"]["life_flat"],90)
        self.assertEqual(rows[1]["equipped"]["Ring 1"]["name"],"Example Band")
        self.assertEqual(rows[2]["reason"],"unique")

    def test_no_blind_spending(self):
        for text in (BOOTS+"\nCorrupted", BOOTS.replace("30%","20%"),BOOTS.replace("80","64"),
                     BOOTS.replace("Magic","Rare"), BOOTS.replace("Boots","Rings"),
                     BOOTS.replace("Prefix Modifier","Unknown"),KNIFE+"\nAdds 4 to 7 Physical Damage"):
            self.assertIsNone(check(text)["rows"][0]["craft"])
        helmet=BOOTS.replace("Boots","Helmets").replace("30% increased Movement Speed","+130 to maximum Life")
        self.assertEqual(check(helmet)["rows"][0]["craft"]["essence"],"Greater Essence of Thawing")

    def test_manual_prices(self):
        inputs=[dict(index=1,chaos=p) for p in (1,9,100)]
        self.assertEqual(check(BOOTS,listings=inputs)["rows"][0]["ask_chaos"],9)
        cost = dict(index=1,chaos=2)
        plan = check(BOOTS,listings=inputs,costs=[cost])["rows"][0]["craft"]
        self.assertTrue(plan["skip_spend"])
        self.assertEqual(plan["margin_chaos"],-1)
        with self.assertRaises(ValueError):
            check(BOOTS,costs=[cost,cost])
        self.assertIsNone(check(BOOTS,listings=inputs[:2])["rows"][0]["ask_chaos"])
        for x in (dict(index=0,chaos=4),dict(index=1,chaos=True),None):
            with self.assertRaises(ValueError):
                check(BOOTS,listings=[x])

    def test_no_demo_leak(self):
        with TemporaryDirectory() as d,patch.object(settings,"HOME",Path(d)):
            src=Path(d)/"poe2.json"
            src.write_text(json.dumps({"saved_items":[dict(raw=KNIFE,demo=True),dict(raw=BOOTS,tab="X")]}))
            with self.assertRaises(ValueError):
                loot_batch.batch(builds.DEMO,saved=True)
            data=loot_batch.sources(None,True,False)
            self.assertEqual(data,[(BOOTS,"X","")])
            with self.assertRaises(ValueError):
                loot_batch.sources(BOOTS,True,False)
