import json
from unittest import TestCase
from unittest.mock import patch

from poe2_atlas import builds, exchange, service
from poe2_atlas.recrafting import estimate

COAT="""Item Class: Body Armours
Rarity: Rare
Brood Shell
Heroic Armour
--------
Armour: 766 (augmented)
Evasion Rating: 684 (augmented)
--------
Requires: Level 61, 58 Str, 58 Dex
--------
Sockets: S S
--------
Item Level: 74
--------
{ Implicit Modifier }
Banner Skills have 18(12-20)% increased Aura Magnitudes
{ Prefix Modifier "Fecund" (Tier: 4) — Life }
+178(160-179) to maximum Life
{ Prefix Modifier "Adaptable" (Tier: 2) — Armour, Evasion }
+142(128-149) to Armour
+122(120-141) to Evasion Rating
{ Prefix Modifier "Legend's" (Tier: 2) — Armour, Evasion }
92(92-100)% increased Armour and Evasion
{ Suffix Modifier "of the Ice" (Tier: 2) — Elemental, Cold, Resistance }
+37(36-40)% to Cold Resistance
{ Suffix Modifier "of the Lizard" (Tier: 10) — Life }
2.3(2.1-3) Life Regeneration per second
{ Suffix Modifier "of Quelling" (Tier: 3) — Elemental, Fire, Ailment }
48(46-50)% reduced Ignite Duration on you"""
KNIFE="""Item Class: Daggers
Rarity: Rare
Test Dagger
Midnight Dirk
Physical Damage: 100-200
Attacks per Second: 2.00
Item Level: 78
{ Prefix Modifier "Damage" }
140% increased Physical Damage
{ Suffix Modifier "Speed" }
16% increased Attack Speed
{ Suffix Modifier "Mana" }
Gain 32(28-35) Mana per enemy killed
{ Suffix Modifier "Critical" }
30% increased Critical Hit Chance"""


def routes(text=COAT, **args):
    row = service.call("loot_batch",dict(text=text,**args),builds.DEMO)["rows"][0]
    return {entry["id"]:entry for entry in row["routes"]}


class Recraft(TestCase):
    def test_full_and_basic_cap(self):
        full = routes()
        self.assertNotIn("scarlet_hide",full)
        mark = full["incurable_hide"]
        self.assertEqual(mark["materials"], {"Incurable Hide":2})
        self.assertEqual([x["name"] for x in mark["replace"]],["of the Lizard","of Quelling"])
        self.assertEqual(mark["steps"][0],"mark_all_before_reforge")
        self.assertEqual(full["well_risk"]["removal"],"random_modifier")
        self.assertNotIn("well",full)
        for level in (34,35,49,50,64,65,74):
            choices = routes(COAT.replace("Level: 74",f"Level: {level}"))
            self.assertEqual("scarlet_hide" in choices,level<=64)
            self.assertEqual("incurable_hide" in choices,level>=35)
            self.assertEqual("undying_hide" in choices,level>=50)
        self.assertFalse(routes(COAT.replace("Item Level: 74","")))

    def test_restrictions_and_hybrids(self):
        for flag in ("Corrupted","Fractured","Mirrored","Unidentified","Forgemark","Desecrated"):
            self.assertFalse(routes(COAT+"\n"+flag))
        self.assertFalse(routes(COAT.replace('{ Prefix','{ Desecrated Prefix',1)))
        self.assertFalse(routes(COAT.replace("Rarity: Rare","Rarity: Unique")))
        self.assertFalse(routes(COAT.replace("178(160-179)", "20")))
        hybrid = COAT.replace("per second","per second\n+31 to Strength")
        self.assertEqual(routes(hybrid)["incurable_hide"]["materials"],{"Incurable Hide":1})
        self.assertFalse(routes(hybrid+"\n+34 to Dexterity"))

    def test_open_and_families(self):
        open_item = COAT.split('{ Suffix Modifier "of the Lizard')[0]
        self.assertEqual(routes(open_item)["well"]["removal"],"none")
        self.assertIn("Omen of Abyssal Echoes",routes(open_item)["well_echo"]["materials"])
        self.assertNotIn("well_suffix",routes(open_item))
        sparse = open_item.split('{ Prefix Modifier "Adaptable"')[0] + open_item[open_item.index('{ Suffix Modifier "of the Ice"'):]
        self.assertIn("well_suffix",routes(sparse))
        for kind,mid,low,bone in (("Rings","auric_gold","vermilion_gold","Preserved Collarbone"),
                                  ("Belts","incurable_hide","scarlet_hide","Preserved Collarbone"),
                                  ("Daggers","sanguine_iron","crimson_iron","Preserved Jawbone")):
            item = KNIFE if kind=="Daggers" else COAT.replace("Body Armours",kind)
            data = routes(item)
            self.assertIn(mid,data)
            self.assertNotIn(low,data)
            self.assertIn(low,routes(item.replace("Level: 78","Level: 64").replace("Level: 74","Level: 64")))
            self.assertIn(bone,data.get("well",data.get("well_risk"))["materials"])
        self.assertEqual(routes(KNIFE)["battle"]["removal"],"random_suffix")
        self.assertNotIn("battle",routes(KNIFE.replace("30% increased Critical Hit Chance","+2 to Level of all Attack Skills")))

    def test_spend_ceiling_and_downside(self):
        for cost,chance,risk in [(15,50,50),(15,70,30),(30,99,100),(27,80,20),(0,100,0)]:
            result=estimate(cost,3,30,0,chance)
            self.assertEqual(result["loss_chance_pct"],risk)
            self.assertEqual(result["failure_delta"],-3-cost)
            self.assertAlmostEqual(result["max_spend"],30*chance/100-3)
            self.assertAlmostEqual(result["expected_delta"],result["max_spend"]-cost)
        self.assertEqual(estimate(None,3,30,0,50)["max_spend"],12)
        self.assertEqual(estimate(1,10,8,2,100)["max_spend"],-2)
        self.assertEqual(estimate(2,3,5,5,70)["loss_chance_pct"],0)
        self.assertEqual(estimate(2,3,6,5,0)["threshold_pct"],0)
        self.assertIsNone(estimate(2,3,6,5)["loss_chance_pct"])

    def test_economics(self):
        result = estimate(cost=15, as_is=3, success=30, failure=0)
        self.assertEqual(result["threshold_pct"],60)
        self.assertIsNone(result["expected_delta"])
        self.assertEqual(estimate(15,3,30,0,50)["decision"],"skip")
        self.assertEqual(estimate(15,3,30,0,60)["decision"],"skip")
        self.assertEqual(estimate(15,3,30,0,70)["expected_delta"],3)
        self.assertEqual(estimate(15,3,15)["decision"],"skip")
        self.assertEqual(estimate(15,3,40,20,0)["threshold_pct"],0)
        self.assertIsNone(estimate(None,3,30,0,50)["break_even"])
        for bad in (dict(cost=-1),dict(chance_pct=101),dict(as_is=True),dict(success=2,failure=4)):
            with self.assertRaises(ValueError):
                estimate(**bad)

    def test_batch_isolation_and_missing_quotes(self):
        trial = dict(index=1,route="incurable_hide",success=30,failure=0,chance_pct=50)
        offers = [dict(index=1,chaos=3)]*3
        def feed(league,category="Essences"):
            if category=="Forgemarks":
                return dict(status="ok",materials={"Incurable Hide":7.5})
            return dict(status="unavailable")
        with patch.object(exchange,"snapshot",side_effect=feed) as fetch:
            data = service.call("loot_batch",dict(text=COAT+"\n"+COAT,league="Example",exchange=True,
                scenarios=[trial],listings=offers),builds.DEMO)
            self.assertEqual(fetch.call_count,4)
        one,two = data["rows"]
        self.assertEqual(one["routes"][0]["economics"]["expected_delta"],-3)
        self.assertIsNone(one["routes"][1]["economics"]["cost"])
        self.assertIsNone(two["routes"][0]["economics"]["as_is"])
        manual = routes(scenarios=[dict(trial,as_is=3,cost=0)])["incurable_hide"]
        self.assertEqual(manual["economics"]["expected_delta"],12)
        for invalid in ([trial,trial],[dict(trial,index=2)],[dict(trial,route="scarlet_hide")],
                        [dict(trial,cost=-5)],[dict(trial,chance_pct=101)],[dict(trial,x=5)],[]):
            with self.assertRaises(ValueError):
                routes(scenarios=invalid)

    def test_market_categories(self):
        response = dict(core=dict(primary="divine",rates=dict(chaos=25)),
                        items=[dict(id="hide",category="Forgemarks",name="Incurable Hide")],
                        lines=[dict(id="hide",volumePrimaryValue=500,primaryValue=.3)])
        with patch.object(exchange,"_cache",{}),patch.object(exchange,"_retry",0),patch.object(
                exchange,"_fetch",return_value=(200,{},json.dumps(response))) as fetch:
            for _ in range(2):
                self.assertEqual(exchange.snapshot("Test","Forgemarks")["materials"]["Incurable Hide"],7.5)
            self.assertEqual(fetch.call_count,1)
            self.assertEqual(exchange.snapshot("Test","Ritual")["status"],"unavailable")
