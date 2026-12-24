import base64
import gzip
from itertools import combinations
import json
from pathlib import Path
import random
from unittest import TestCase, skipUnless
from unittest.mock import patch
from xml.etree import ElementTree as ET

from poe2_atlas import builds, dual, engine, respec, service, trade
from tests.test_engine import RING

FIXTURE = Path(__file__).with_name("dual.xml")
QUERY = dict(league="Conquerors of Wraeclast", slot="Boots", budget=2)
OFFER = dict(league="Standard",slot="Ring 1",budget=2,gold=1000,skill="Blade of Night",
             observed="2026-01-01T10:00:00+03:00")
REQUEST = dict(skill="Blade of Night",mode="common",count=1,refund_gold=500,gold=500)


def brute(graph, groups, mode, count):
    """Independent oracle. Try every combination and flood by expanding a whole layer."""
    def all_connected(after):
        for lane in groups:
            want = after["common"] | after[lane]
            reached = {0}
            for _ in range(len(want)):
                reached |= set.union(*(graph[n] for n in reached)) & want
            if reached != want:
                return False
        return True
    spare = set(graph)-set.union(*groups.values())
    for drops in combinations(groups[mode]-{0},count):
        after = dict(groups)
        after[mode] = groups[mode]-set(drops)
        if not all_connected(after):
            continue
        for adds in combinations(spare,count):
            final = {**after,mode:after[mode]|set(adds)}
            if all_connected(final):
                yield frozenset(drops),frozenset(adds)


class TreeSearch(TestCase):
    def test_exact_agreement_against_all_subsets(self):
        groups = {"common":{0,1,2},"1":{3,4},"2":{5,6}}
        randomizer = random.Random(23)
        for _ in range(24):
            graph = {i:set() for i in range(11)}
            for a,b in combinations(graph,2):
                if (a,b) in {(0,1),(1,2),(1,3),(3,4),(2,5),(5,6)} or randomizer.random()<.2:
                    graph[a].add(b)
                    graph[b].add(a)
            for mode in groups:
                for count in (1,2):
                    rows = list(respec.exchanges(graph,0,groups,mode,set(graph)-{0},set(graph),count))
                    expected = set(brute(graph,groups,mode,count))
                    self.assertEqual(len(expected),len(rows))
                    self.assertEqual(expected,{(frozenset(d),frozenset(a)) for d,a in rows})

    def test_locks_and_legal_order(self):
        graph = {0:{1,3},1:{0,2},2:{1},3:{0,4},4:{3}}
        groups = {"common":{0},"1":{1,2},"2":set()}
        self.assertEqual(list(respec.exchanges(graph,0,groups,"1",{1,2},{3,4},2)), [((2,1),(3,4))])
        self.assertEqual(list(respec.exchanges(graph,0,groups,"1",{1},{3,4},1)), [])
        groups["1"] = {2}
        with self.assertRaises(ValueError):
            list(respec.exchanges(graph,0,groups,"1",{2},{3},1))

    def test_patch_preserves_counts_and_other_trees(self):
        root = ET.fromstring('<A><Tree activeSpec="2"><Spec nodes="9"/><Spec nodes="1,2,3">'
                             '<WeaponSet1 nodes="2"/><WeaponSet2 nodes="3"/></Spec></Tree></A>')
        groups = dict(common={1}, **{"1":{2},"2":{3}})
        after = respec.patch(root,groups,"1",(2,),(4,))
        self.assertEqual(root.find("Tree/Spec").get("nodes"),"9")
        self.assertEqual(respec.spec(root).get("nodes"),"1,3,4")
        self.assertEqual(respec.spec(root).find("WeaponSet1").get("nodes"),"4")
        self.assertEqual(groups["1"],{2})
        self.assertTrue(respec.confirmed({"allocations":{"1":0,"3":2,"4":1}},after))
        self.assertFalse(respec.confirmed({"allocations":{"1":0,"3":2,"4":0}},after))

    def test_budget_and_unsupported_skill(self):
        with patch.object(engine,"calculate",side_effect=AssertionError):
            result = service.call("respec",dict(REQUEST,gold=499),FIXTURE)
            self.assertEqual(result["reason"],"budget")
            for bad in [dict(count=3),dict(mode="3"),dict(gold=-1),dict(skill="Herald of Thunder")]:
                with self.assertRaises(ValueError):
                    service.call("respec",dict(REQUEST,**bad),FIXTURE)

    def test_explicit_assumptions_do_not_modify_save(self):
        before = builds.digest(FIXTURE)
        _,roots,report = dual.prepare(FIXTURE,"Herald of Thunder",force=True,share_weapons=True)
        self.assertEqual(len(report["assumptions"]),2)
        self.assertEqual(engine.get_slot(roots[1],"Weapon 1",2).get("itemId"),"1")
        self.assertEqual(before,builds.digest(FIXTURE))

    def test_exact_replay_rejects_lost_allocation(self):
        groups = dict(common={1,2},**{"1":set(),"2":set()})
        nodes = {i:dict(name=str(i),stats=[str(i)]) for i in (1,2,3)}
        graph = {1:{2,3},2:{1},3:{1}}
        info = (nodes,groups,(graph,1,groups),{2},{3})
        base = dict(TotalDPS=100,weapons=[],probeBase=100,allocations={"1":0,"2":0},probes=[{"dps":120},{"dps":95}])
        rows = [dict(base,set=i) for i in (1,2)]
        with patch.object(respec,"topology",return_value=info),patch.object(dual,"run",side_effect=[rows,rows]):
            result = service.call("respec",REQUEST,FIXTURE)
            self.assertEqual(result["rejected"],1)
            self.assertEqual(result["results"],[])

    def test_inherited_and_new_shortfall(self):
        row = dict(set=1,Life=500,Str=60,Dex=60,Int=60,ReqStr=70,ReqDex=10,ReqInt=25,
                   TotalDPS=30,FireResist=1,ColdResist=2,LightningResist=3,SpiritUnreserved=-10)
        self.assertEqual(dual.status(dual.compare([row],[row])),"review")
        self.assertEqual(dual.status(dual.compare([row],[dict(row,Int=20)])),"blocked")
        self.assertEqual(dual.status(dual.compare([row],[dict(row,Str=50)])),"blocked")


class Offers(TestCase):
    def test_link_round_trip_and_privacy(self):
        q = service.call("trade_search",dict(QUERY,movement=30,life=80,chaos_res=15,lightning=24),FIXTURE)
        self.assertTrue(q["url"].startswith("https://pathofexile2.com/trade/search/poe2/Conquerors%20of%20Wraeclast/"))
        data = json.loads(gzip.decompress(base64.urlsafe_b64decode(q["url"].split("/")[-1]+"==")))
        self.assertEqual(data,q["query"])
        self.assertNotIn("First Knife",str(data))
        self.assertEqual(data["filters"]["req_filters"]["filters"]["lvl"]["max"],70)
        self.assertEqual(data["filters"]["trade_filters"]["filters"]["price"],{"option":"chaos","max":2})
        self.assertEqual(data["stats"][0]["filters"][0]["id"],"explicit.stat_2250533757")

    def test_invalid_league_and_slot(self):
        for bad in [dict(league="../Standard"),dict(slot="Belt",movement=30),dict(budget=0)]:
            with self.assertRaises(ValueError):
                service.call("trade_search",dict(QUERY,**bad),FIXTURE)

    def test_cost_and_class_filters_before_pob(self):
        inputs = [dict(item=RING,price=3,gold=0),dict(item=RING,price=1,gold=1001),
                  dict(item=RING.replace("Rings","Gloves"),price=1,gold=1),
                  dict(item=RING.replace("Item Level:", "Requires: Level 81\nItem Level:"),price=1,gold=0)]
        with patch.object(engine,"calculate",side_effect=AssertionError):
            result = service.call("compare_offers",dict(OFFER,offers=inputs),FIXTURE)
        self.assertEqual([x["reason"] for x in result["skipped"]],["currency","gold","class","level"])

    def test_bad_cost_or_time(self):
        for bad in [dict(price=-1),dict(price=True),dict(gold="0"),dict(price=float("nan"))]:
            with self.assertRaises(ValueError):
                service.call("compare_offers",dict(OFFER,offers=[dict(dict(item=RING,price=0,gold=0),**bad)]),FIXTURE)
        for observed in ("tomorrow","2026-01-01","2900-01-01T01:00Z"):
            with self.assertRaises(ValueError):
                service.call("compare_offers",dict(OFFER,offers=[dict(item=RING,price=1,gold=0)],observed=observed),FIXTURE)

    @skipUnless((builds.POB/"lua51.dll").is_file(),"Native PoB2")
    def test_native_both_sets(self):
        before = builds.digest(FIXTURE)
        result = service.call("compare_offers",dict(OFFER,offers=[dict(item=RING,price=2,gold=1000)]),FIXTURE)
        sides = result["results"][0]["sets"]
        self.assertEqual([s["set"] for s in sides],[1,2])
        self.assertTrue(all(s["delta"]["Life"]>0 for s in sides))
        self.assertEqual(builds.digest(FIXTURE),before)
