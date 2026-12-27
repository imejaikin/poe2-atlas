import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from poe2_atlas import builds, drop, engine, service, targets

DUAL = Path(__file__).with_name("dual.xml")
RING = """Item Class: Rings
Rarity: Rare
Training Band
Iron Ring
--------
Requires: Level 40
--------
100% of Cold Damage Converted to Lightning Damage"""
KNIFE = RING.replace("Rings","Daggers").replace("Iron Ring","Glass Shank").replace(
    "100% of Cold Damage Converted to Lightning Damage","+3 to Level of all Melee Skills")
PROFILE = dict(clear_skill="Blade of Night",boss_skill="Blade of Night")


def fake(roots):
    rows = []
    for root in roots:
        n = int(root.find("Items").get("weaponSet"))
        items = engine.active(root,"Items","ItemSet")
        gear = {s.get("name").removesuffix(" Swap"):"Training Band" for s in items.findall("Slot")
                if s.get("itemId")=="4"}
        rows.append(dict(set=n,skill="Blade of Night",equipment=gear,TotalDPS=150 if gear else 100,
                         SpiritUnreserved=-10,FireResist=47 if gear else 75,ColdResist=75,
                         LightningResist=75,Life=1000,Str=50 if "Ring 1" in gear else 75,
                         ReqStr=70,Dex=80,ReqDex=50,Int=80,ReqInt=60,supports=[]))
    return rows


class DropTests(unittest.TestCase):
    @patch.object(engine,"calculate",side_effect=fake)
    def test_ring_both_sets_before_after_and_stale(self,calc):
        digest=builds.digest(DUAL)
        batch=service.call("loot_batch",dict(text=RING,history=False),DUAL,save_history=True)
        args=dict(PROFILE,item=batch["rows"][0]["candidate"],snapshot=batch["snapshot"])
        a,b = service.call("compare_drop",args,DUAL)["options"]
        self.assertEqual(len(calc.call_args.args[0]),12)
        self.assertEqual([x["set"] for x in a["runs"]],[1,2,1,2])
        self.assertEqual([a["status"],b["status"]],["blocked","review"])
        self.assertIn("Converted",a["added"][0])
        r=a["runs"][0]
        self.assertEqual(r["worsened"],["Str"])
        self.assertEqual(r["shortfalls"],{"Str":20})
        self.assertEqual(r["prior"],["SpiritUnreserved"])
        self.assertEqual(r["defence"]["FireResist"],[75,47])
        self.assertEqual(builds.digest(DUAL),digest)
        with self.assertRaises(ValueError):
            service.call("compare_drop",dict(args,snapshot="other"),DUAL)
        self.assertEqual(calc.call_count,1)

    @patch.object(engine,"calculate",side_effect=fake)
    def test_hands_are_distinct_per_set(self,calc):
        result=drop.compare(DUAL,KNIFE,**PROFILE)
        self.assertEqual([o["slot"] for o in result["options"]],
                         ["Weapon 1","Weapon 2","Weapon 1 Swap","Weapon 2 Swap"])
        self.assertEqual([len(o["runs"]) for o in result["options"]],[2]*4)
        self.assertEqual(result["skipped"],[])

    @patch.object(engine,"calculate",side_effect=fake)
    def test_missing_and_disabled_are_not_forced(self,calc):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"save.xml"
            for old,new,reason in [('itemId="2"','itemId="0"',"missing_weapon"),
                                   ('set2="true"','set2="false"',"disabled")]:
                p.write_text(DUAL.read_text("utf8").replace(old,new),"utf8")
                result=drop.compare(p,RING,**PROFILE)
                self.assertEqual([r["reason"] for r in result["skipped"]],[reason]*2)
                self.assertEqual(len(result["options"][0]["runs"]),2)

    def test_wrong_item_and_unconfirmed_swap_fail(self):
        for raw in (RING+"\n"+RING,KNIFE.replace("Daggers","Staves"),RING.replace("Rare","Magic")):
            with self.assertRaises(ValueError):
                drop.compare(DUAL,raw,**PROFILE)
        with patch.object(engine,"calculate",side_effect=lambda roots:[dict(r,equipment={}) for r in fake(roots)]):
            with self.assertRaisesRegex(ValueError,"confirm"):
                drop.compare(DUAL,RING,**PROFILE)


class TransitionTests(unittest.TestCase):
    def plan(self,rows,budget=2,patch="1.0",**extra):
        data=dict(name="Training",patch="1.0",ascendancy="Infiltrator",required=rows,**extra)
        return targets.compare(builds.DEMO,json.dumps(data),budget=budget,patch=patch)["transition"]

    def test_dependencies_and_prices(self):
        rows=[dict(kind="skill",name="A",price=0,after=["weapon"]),
              dict(id="weapon",kind="item",name="B",price=7,
                   alternative=dict(kind="item",name="C",price=2))]
        self.assertEqual(self.plan(rows)["first"]["choice"],"C")
        self.assertIsNone(self.plan(rows,1)["first"])
        self.assertEqual(self.plan(rows,None)["review"]["state"],"budget")
        self.assertIsNone(self.plan(rows,patch="1.1")["first"])
        rows[1]["alternative"]["name"]="Polcirkeln"
        self.assertEqual(self.plan(rows,0)["first"]["choice"],"A")

    def test_floor_and_unknown_price_are_not_free(self):
        r=dict(kind="item",name="A",price=0,minimum={"dex":101,"spirit":11})
        data=self.plan([r,dict(kind="skill",name="B")])
        self.assertEqual(data["unpriced"],1)
        self.assertIsNone(data["first"])
        self.assertEqual(data["review"]["deficits"]["spirit"],dict(have=10,need=11))
        self.assertEqual(self.plan([dict(r,minimum={"dex":100})],0)["first"]["price"],0)

    def test_optional_prerequisite_counts_only_when_needed(self):
        rows=[dict(kind="skill",name="A",after=["blade"],price=1)]
        opt=[dict(kind="item",name="B",id="blade",price=2),dict(kind="item",name="C",price=0)]
        result=self.plan(rows,optional=opt)
        self.assertEqual(result["known"],3)
        self.assertIn("cost",result["gates"])
        self.assertEqual(result["first"]["choice"],"B")

    def test_invalid_steps(self):
        a=dict(kind="skill",name="A",id="x")
        for rows in ([a,a],[dict(a,after=["y"])],[dict(a,after=["x"])],
                     [dict(a,minimum={"life":2})],[dict(a,minimum={"int":False})]):
            with self.assertRaises(ValueError):
                self.plan(rows)

    def test_passive_gate(self):
        s=targets.snapshot(builds.DEMO)
        s.update(tree="1_0",nodes={"common":[1,2]})
        with patch.object(targets,"snapshot",return_value=s):
            args=[dict(kind="skill",name="Blade of Night")]
            self.assertIn("passives",self.plan(args,nodes={"common":[2,3]})["gates"])
            self.assertIn("tree",self.plan(args,nodes={"common":[2,3]},patch=None)["gates"])
            self.assertEqual(self.plan(args,nodes={"common":[1,2]})["status"],"matched")
