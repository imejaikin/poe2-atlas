from unittest import TestCase
from unittest.mock import patch
from xml.etree import ElementTree as ET

from poe2_atlas import optimizer as opt, service, builds
from poe2_atlas.lab import demo_frontier
from tests.test_optimizer import observed


def scan():
    paths = [dict(node=n, name=str(n), path=[7, n], dps=d, life=h)
             for n, d, h in [(10, 120, 1200), (9, 110, 1500), (8, 120, 1200)]]
    return dict(observed(100), tree=dict(candidates=paths, baseline=100))


class AutomaticPaths(TestCase):
    def test_round_robin_and_ties(self):
        row = scan()
        self.assertEqual([x["node"] for x in opt.shortlist(row, 2, 3)], [8, 9, 10])
        self.assertEqual([x["node"] for x in opt.shortlist(row, 2, 3, "dps", {8})], [10, 9])
        self.assertEqual(opt.shortlist(row, 1, 4), [])
        self.assertEqual(opt.shortlist(row, 2, 4, "es"), [])

    def run_search(self, rows, **kw):
        save, xml = opt.engine.load(builds.DEMO)
        save["demo"] = False
        ET.SubElement(ET.SubElement(xml, "Tree"), "Spec", nodes="1")
        args = dict(skill="Killing Palm", weapon_set=1, budget=0, gold=0,
                    points=3, auto_paths=2, changes=[])
        args.update(kw)
        with patch.object(opt.engine, "load", return_value=(save, xml)), \
             patch.object(opt.engine, "calculate", side_effect=[[scan()], rows]):
            return service.call("optimize", args, builds.DEMO)

    def test_shared_travel_is_paid_once_and_missing_nodes_are_rejected(self):
        rows = [observed(100), dict(observed(120), sharedNodes=[7, 8]), observed(110),
                dict(observed(160), sharedNodes=[7, 8, 9])]
        r = self.run_search(rows)
        self.assertEqual((r["scanned"], r["combinations"], r["feasible"]), (3, 4, 3))
        self.assertEqual(r["frontier"][0]["path"], [7, 8, 9])
        self.assertEqual(r["frontier"][0]["points"], 3)
        self.assertEqual(r["rejected"][0]["changes"], [2])
        self.assertEqual(r["labels"], ["8", "9"])

    def test_budget_is_checked_before_simulation(self):
        rows = [observed(100), dict(observed(120), sharedNodes=[7, 8]),
                dict(observed(110), sharedNodes=[7, 9])]
        r = self.run_search(rows, points=2)
        self.assertEqual(r["rejected"], [dict(changes=[1, 2], reason="point_budget")])
        self.assertEqual(r["checked"], 3)

    def test_limits_and_empty_search(self):
        for changes in (dict(points=0), dict(focus="es"), dict(auto_paths=5),
                        dict(auto_paths=4, changes=[{}]*3), dict(auto_paths=0)):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                self.run_search([], **changes)

    def test_evasion_and_demo_filter(self):
        data = demo_frontier()
        self.assertTrue(0 < len(data["frontier"]) < len(data["scenarios"]))
        row = data["scenarios"][0]
        self.assertFalse(opt.dominates(row, dict(row, evasion=row["evasion"]+1, dps=0)))

    def test_batch_cap_preserves_order(self):
        with patch.object(opt.engine, "calculate", side_effect=lambda rows: rows) as calc:
            self.assertEqual(opt.batches(list(range(64))), list(range(64)))
            self.assertEqual([len(c.args[0]) for c in calc.call_args_list], [12]*5+[4])
