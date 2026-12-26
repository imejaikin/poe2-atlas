"""Hand-labelled counterexamples. No personal XML, game install or network."""
from copy import deepcopy
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch
from xml.etree import ElementTree as ET

from poe2_atlas import engine, proofs, service, upgrades

SAVE = Path(__file__).with_name("dual.xml")
ITEM = """Item Class: Rings
Rarity: Rare
Trial Ring
Iron Ring
--------
Requires: Level 45
--------
+50 to maximum Life"""
REQUEST = dict(clear_skill="Blade of Night", boss_skill="Blade of Night", gold=150, budget=0.3,
               changes=[dict(slot="Ring 1", item=ITEM, chaos=0.3, gold=150)])
LABELS = dict(Life=1000, TotalDPS=200, SpiritUnreserved=0, FireResist=75, ColdResist=75,
              LightningResist=75, ChaosResist=30, Str=80, Dex=90, Int=100,
              ReqStr=80, ReqDex=85, ReqInt=90)


def worker(jobs):
    result = []
    for job in jobs:
        extra = any("Trial Ring" in (e.text or "") for e in job.findall("Items/Item"))
        enemy = engine.active(job,"Config","ConfigSet").find("Input[@name='enemyIsBoss']")
        e = enemy.get("string") if enemy is not None else "None"
        row = dict(LABELS, version="fixture", group=1, set=1, skill="Blade of Night", part="Strike",
                   call_id=f"{e}-{extra}", enemy=e, supports=[], equipment={"Ring 1":"Trial Ring"})
        if extra:
            row.update(Life=1050, TotalDPS=240)
        result.append(row)
    return result


class Verification(TestCase):
    def reference(self, labels):
        s,xml = engine.load(SAVE)
        build = xml.find("Build")
        for stat in build.findall("PlayerStat"):
            build.remove(stat)
        for k,v in labels.items():
            ET.SubElement(build,"PlayerStat",stat=k,value=str(v))
        def replay(roots):
            self.assertFalse(roots[0].findall("Build/PlayerStat"))
            return worker(roots)
        with patch.object(engine,"load",return_value=(s,xml)), patch.object(engine,"calculate",replay):
            return service.call("check_snapshot",{},SAVE)

    def test_external_labels(self):
        self.assertTrue(self.reference(LABELS)["passed"])
        self.assertEqual(self.reference(dict(LABELS,Life=1049))["mismatches"],["Life"])
        with self.assertRaisesRegex(ValueError,"Incomplete"):
            self.reference({"Life":1000})
        with self.assertRaisesRegex(ValueError,"Invalid XML"):
            self.reference(dict(LABELS,Life="nan"))

    @patch.object(engine,"calculate",worker)
    def test_replay_claims(self):
        p = service.call("upgrade_plan",REQUEST,SAVE)
        good = dict(lane="clear",before_id="None-False",after_id="None-True",
                    kind="percent",metric="TotalDPS",value=20)
        cases = [good,dict(good,kind="delta",value=40),dict(good,lane="boss"),
                 dict(good,metric="SpiritUnreserved",value=0),dict(good,metric="TotalPoisonDPS"),
                 dict(good,value=21),dict(good,after_id="fake"),dict(good,kind="after",value=240)]
        args = dict(REQUEST,snapshot=p["snapshot"],claims=cases)
        verified = service.call("verify_claims",args,SAVE)
        self.assertFalse(verified["passed"])
        self.assertEqual([r["verified"] for r in verified["results"]],
                         [True,True,False,False,False,False,False,True])
        for bad in (dict(snapshot="stale"),dict(claims=[]),dict(claims=[dict(good,value=True)]),
                    dict(claims=[dict(good,value=float("nan"))]),dict(claims=[dict(good,text="Buy")])):
            with self.assertRaises(ValueError):
                service.call("verify_claims",dict(args,**bad),SAVE)

    def test_incomplete_measurement(self):
        for key in ("Life","Dex","version","call_id","SpiritUnreserved"):
            row = dict(LABELS,version="fixture",call_id="fake")
            del row[key]
            with self.assertRaises(ValueError):
                proofs.receipt(row)

    @patch.object(engine,"calculate",worker)
    def test_source_changed(self):
        with patch("poe2_atlas.builds.digest",return_value="changed"):
            with self.assertRaises(ValueError):
                service.call("upgrade_plan",REQUEST,SAVE)


class Planning(TestCase):
    def test_every_prefix(self):
        p = upgrades.example()
        self.assertEqual([r["path"] for r in p["routes"]],[
            [0,2],[0,1,5],[0,2,3,7], [0,2],[0,2],[0,2,3,7], [0,1],[0,1,3],[0,1,3]])
        states = deepcopy(p["states"])
        for i in [1,2,4]:
            states[str(i)]["blocked"] = ["Dex"]
        routes, count = upgrades.routes(states,3,600,500,"TotalDPS","Life")
        self.assertEqual(count,1)
        self.assertTrue(all(r["path"]==[0] for r in routes))
        with self.assertRaises(ValueError):
            proofs.check_claims(p,"example",[])

    @patch.object(engine,"calculate",worker)
    def test_limits_and_conflicts(self):
        p = service.call("upgrade_plan",REQUEST,SAVE)
        self.assertEqual(p["routes"][1]["path"],[0,1])
        self.assertEqual(p["status"],"review")
        for options in (dict(strict=True),dict(gold=149),dict(min_life=1051),dict(budget=0.29)):
            q = service.call("upgrade_plan",dict(REQUEST,**options),SAVE)
            self.assertEqual(q["routes"][1]["path"],[0])
        q = service.call("upgrade_plan",dict(REQUEST,changes=REQUEST["changes"]*2),SAVE)
        self.assertEqual(q["rejected"][0]["mask"],3)
        self.assertEqual(q["calls"],6)
        for change in (dict(chaos=0.001),dict(gold=-1),dict(slot="Boots"),
                       dict(item=ITEM.replace("45","85")),dict(extra="false")):
            with self.assertRaises(ValueError):
                service.call("upgrade_plan",dict(REQUEST,changes=[dict(REQUEST["changes"][0],**change)]),SAVE)

    def test_worse_import_or_wrong_skill(self):
        def replay(roots):
            rows = worker(roots)
            rows[3]["Str"] = 65
            return rows
        with patch.object(engine,"calculate",replay):
            p = service.call("upgrade_plan",REQUEST,SAVE)
            self.assertEqual(p["states"]["1"]["blocked"],["Str"])
        def mismatch(roots):
            rows = worker(roots)
            rows[1]["group"] = 2
            return rows
        with patch.object(engine,"calculate",mismatch),self.assertRaises(ValueError):
            service.call("upgrade_plan",REQUEST,SAVE)
