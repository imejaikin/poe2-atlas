import csv
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from poe2_atlas import builds, graph_eval, graph_search, lab, service, showcase, targets


def plan(*rules, **options):
    return json.dumps(dict(name="Test",patch="1.0",ascendancy="Infiltrator",required=rules,**options))


class TargetTests(unittest.TestCase):
    def compare(self, *rules, **options):
        return service.call("compare_build",dict(guide=plan(*rules),**options),builds.DEMO)

    def test_patch_and_ascendancy_do_not_follow_skill_counts(self):
        for key in targets.KEYS:
            self.assertTrue(targets.compare(builds.DEMO,key)["source"].startswith("https://mobalytics.gg/"))
        a = targets.compare(builds.DEMO, "assassin",patch="1.0.2")
        self.assertFalse(a["same_class"])
        self.assertTrue(a["patch_match"])
        self.assertIsNone(targets.compare(builds.DEMO)["patch_match"])
        self.assertFalse(targets.compare(builds.DEMO,patch="1.01")["patch_match"])

    def test_offhand_and_unassigned_gems(self):
        a = self.compare(dict(kind="base",name="Mail Breaker",sets="12"),
                         dict(kind="skill",name="Shadow Assault",sets="2"),
                         dict(kind="skill",name="Shroud",sets="12"))
        self.assertEqual(a["missing"],2)
        self.assertEqual(a["steps"][0]["missing"],{"2":["Mail Breaker"]})

    def test_never_join_supports_from_different_groups(self):
        s = targets.snapshot(builds.DEMO)
        s["groups"] = [dict(name="A",sets=["1"],supports=[g]) for g in ("B","C")]
        with patch.object(targets,"snapshot",return_value=s):
            self.assertEqual(self.compare(dict(kind="skill",name="A",supports=["B","C"]))["missing"],1)

    def test_budget_is_unknown_if_any_price_missing(self):
        rule = dict(kind="item",name="A",price=5,alternative=dict(kind="item",name="B",price=2))
        a = self.compare(rule,dict(kind="skill",name="C"),budget=6)
        self.assertIsNone(a["within_budget"])
        self.assertTrue(a["steps"][0]["alternative"]["cheaper"])
        self.assertEqual(a["alternative_chaos"],2)
        self.assertFalse(self.compare(rule,budget=4)["within_budget"])
        rule["alternative"]["name"] = "Polcirkeln"
        self.assertEqual(self.compare(rule,budget=0)["alternative_chaos"],0)

    def test_zero_is_a_price_and_optional_items_do_not_count(self):
        a = targets.compare(builds.DEMO,plan(dict(kind="item",name="A",price=0),
            optional=[dict(kind="base",name="Other",price=8)]),budget=0)
        self.assertTrue(a["within_budget"])

    def test_wrong_pool_and_bad_prices_rejected(self):
        for rule in [dict(kind="skill",name="A",price=x) for x in (-1,True,float("nan"))]+[
                dict(kind="item",name="A",sets="0"),dict(kind="skill",name="A",supports="B"),
                dict(kind="skill",name="A",alternative=dict(kind="skill",name="B",sets="2"))]:
            with self.assertRaises(ValueError):
                self.compare(rule)

    def test_no_path_or_url_inputs(self):
        for args in ({"guide":"https://example.com"}, {"guide":"file:///test.xml"}, {"path":"test.xml"},
                     {"guide":plan(dict(kind="item",name="A"),source="https://example.com")}):
            with self.assertRaises(ValueError):
                service.call("compare_build",args,builds.DEMO)

    def test_xml_conversion_omits_notes_and_does_not_modify_source(self):
        with tempfile.TemporaryDirectory() as t:
            path=Path(t)/"test.xml"
            path.write_text(builds.DEMO.read_text("utf8").replace("</PathOfBuilding2>",
                            "<Notes>private</Notes></PathOfBuilding2>"),"utf8")
            before=builds.digest(path)
            exported=json.dumps(targets.from_xml(path,"1.0","Target"))
            self.assertNotIn("private",exported)
            self.assertNotIn("Rarity:",exported)
            self.assertEqual(targets.compare(path,exported)["missing"],0)
            self.assertEqual(before,builds.digest(path))

    def test_passive_changes_deferred_if_patch_unconfirmed(self):
        guide=plan(dict(kind="item",name="A"),nodes={"common":[1,2]})
        s=targets.snapshot(builds.DEMO)
        s.update(tree="1_0",nodes={"common":[2,3]})
        with patch.object(targets,"snapshot",return_value=s):
            self.assertTrue(targets.compare(builds.DEMO,guide)["nodes_skipped"])
            self.assertEqual(targets.compare(builds.DEMO,guide,patch="1.0")["nodes"]["common"],
                             {"add":[1],"remove":[3]})


class GraphTests(unittest.TestCase):
    def test_paths_have_sources_in_context_and_complete_path_first(self):
        example=showcase.sample()
        result=next(iter(example["questions"].values()))
        self.assertEqual([e["to"] for e in result["paths"][0]],["Freeze","Shatter","Herald of Ice"])
        for path in result["paths"]:
            for edge in path:
                self.assertTrue(any(hit["source"]==edge["source"] and edge["evidence"] in hit["evidence"]
                                    for hit in result["hits"]))
                self.assertTrue(edge["condition"])
        self.assertEqual(next(h for h in result["hits"] if h["name"]=="Herald of Ice")["sets"],["1"])

    def test_restrictions_never_continue_into_a_trigger(self):
        with lab.evaluation.corpus("sample") as index:
            lab.example_graph(index)
            r=graph_search.search("Elemental Focus and Herald of Ice",index=index,lexical=True)
            self.assertFalse(any(e["relation"]=="prevents" for p in r["paths"] for e in p[:-1]))

    def test_trade_price_abstains_without_loading_model(self):
        with patch.object(graph_search.retrieval,"search",side_effect=AssertionError):
            for m in ("hybrid","guided","graph"):
                r=graph_search.search("What is the current trade price of a Storm Dagger?",mode=m)
                self.assertEqual((r["status"],r["hits"]),("abstain",[]))

    def test_stale_index_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"db"
            p.touch()
            def change(*a,**kw):
                import os
                os.utime(p,(1,1))
                return dict(hits=[],version="fixture",indexed=None)
            with patch.object(graph_search.retrieval,"search",side_effect=change):
                with self.assertRaisesRegex(ValueError,"Index changed"):
                    graph_search.search("Freeze",mode="hybrid",index=p)

    def test_link_does_not_equal_evidence(self):
        case={"required":"A:foo+bar;B:test"}
        hit=lambda k,v:dict(source="https://example.com/"+k,evidence=v)
        row=graph_eval.grade(case,dict(status="evidence",hits=[hit("A","foo"),hit("B","test")]))
        self.assertTrue(row["complete"])
        self.assertFalse(row["sufficient"])
        self.assertEqual(row["missing"],["A"])

    def test_cohorts_are_disjoint_and_bilingual(self):
        seen=set()
        for name in ("cases","holdout"):
            with graph_eval.CASES.with_name("graph_"+name+".tsv").open(encoding="utf8") as f:
                rows=list(csv.DictReader(f,delimiter="\t"))
            self.assertEqual({r["lang"] for r in rows},{"ru","en"})
            for r in rows:
                self.assertNotIn(r["question"],seen)
                seen.add(r["question"])
