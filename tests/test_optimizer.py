from unittest import TestCase
from unittest.mock import patch
from xml.etree import ElementTree as ET
from poe2_atlas import optimizer as opt, service, builds
from tests.test_engine import RING


def observed(dps):
    return dict(TotalDPS=dps,Life=1200,EnergyShield=100,ManaCost=10,SpiritUnreserved=1,
                ColdResist=75,FireResist=75,LightningResist=65,Str=75,Dex=80,Int=80,
                ReqStr=50,ReqDex=70,ReqInt=60,skill="Killing Palm",set=1,
                equipment={"Ring 1":"Test Ring","Ring 2":"Test Ring"})


class Optimizer(TestCase):
    def test_exact_search_can_keep_a_pair_that_breaks_individual_constraints(self):
        rows = [dict(dps=10,changes=[1,2],chaos=1,gold=10)]
        self.assertIsNone(opt.replay(rows, 1)["best"])
        self.assertEqual(opt.replay(rows, None)["best"], [1,2])

    def test_strategies_and_defences(self):
        rows = [dict(dps=d,changes=ids,chaos=1,gold=10) for d,ids in
                [(100,[1]), (90,[2]), (70,[3]), (150,[2,3])]]
        self.assertEqual(opt.replay(rows, 1)["dps"], 100)
        self.assertEqual(opt.replay(rows, 2)["dps"], 150)
        self.assertFalse(opt.constraints(observed(1),1000,60,0))
        self.assertEqual(opt.constraints(observed(1),1201,75,2), ["Life","SpiritUnreserved","LightningResist"])
        self.assertEqual(opt.constraints(dict(observed(1),ReqStr=100),1,0,0), ["Str"])

    def test_combinations_over_budget_and_snapshot_safety(self):
        save, xml = opt.engine.load(builds.DEMO)
        ET.SubElement(xml.find("Items/ItemSet"),"Slot",name="Ring 2",itemId="0")
        save["demo"] = False
        changes = [dict(slot="Ring 1",item=RING,gold=8,chaos=1),dict(slot="Ring 2",item=RING,gold=3,chaos=1)]
        args = dict(changes=changes,skill="Killing Palm",weapon_set=1,budget=2,gold=10)
        before = builds.digest(builds.DEMO)
        with patch.object(opt.engine,"load",return_value=(save,xml)), \
             patch.object(opt.engine,"calculate",return_value=[observed(100),observed(80),observed(140)]):
            report=service.call("optimize",args,builds.DEMO)
            self.assertEqual(report["rejected"],[{"changes":[1,2],"reason":"budget"}])
            self.assertEqual([x["changes"] for x in report["frontier"]],[[2],[]])
            with self.assertRaises(ValueError):
                service.call("optimize",dict(args,changes=[dict(changes[0],chaos=-1)]),builds.DEMO)
        self.assertEqual(before,builds.digest(builds.DEMO))
