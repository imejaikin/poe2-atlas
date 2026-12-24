from contextlib import closing
from copy import deepcopy
from pathlib import Path
import sqlite3
import tempfile
import unittest

from poe2_atlas import evaluation as ev, retrieval, routing


class Field(unittest.TestCase):
    def test_cohorts_and_privacy(self):
        rows = ev.field_cases()
        self.assertEqual(len(rows),256)
        self.assertEqual(sum(r["split"]=="bilingual" for r in rows),24)
        self.assertEqual(sum(r["split"]=="holdout" for r in rows),20)
        self.assertEqual(sum(r["split"]=="reddit" for r in rows),100)
        self.assertEqual(sum(r["split"]=="fresh" for r in rows),36)
        new = [r for r in rows if r["split"]=="unseen"]
        self.assertEqual(len(new),40)
        self.assertTrue(all(r["targets"] for r in new))
        for row in rows:
            self.assertNotRegex(row["question"], r"https?://|@|[\\/]|#\d{4}|(?i:steam|account|password)")
        with self.assertRaisesRegex(ValueError,"profile local"):
            ev.evaluate(suite="field")

    def test_reject_untrusted_provenance(self):
        with tempfile.TemporaryDirectory() as t:
            p = Path(t)/"set.tsv"
            p.write_text(ev.FIELD.read_text("utf8").replace("www.reddit.com","example.org",1),"utf8")
            with self.assertRaisesRegex(ValueError,"discussion"):
                ev.field_cases(p)

    def test_unrounded_gate(self):
        report = {"profile":"local", "summary":{"unseen":{}}, "cases":[
            dict(split="unseen", targets=["t"], runs={"guided":{"recall5":0.94999}})]}
        for minimum in (0.95, float('nan'), 1.1, -0.01):
            with self.assertRaises(ValueError):
                ev.check_recall(report, minimum)
        ev.check_recall(report, 0.94)
        report["summary"]["empty"] = {}
        with self.assertRaisesRegex(ValueError, "No ranked"):
            ev.check_recall(report, 0.5)

    def test_passage_reviews_are_bound_to_actual_excerpts(self):
        row = dict(id="N001",split="unseen",passage_sha256=ev.passage_digest("ask",["a","b"]))
        report = {"summary":{"unseen":{}}, "cases":[row]}
        with tempfile.TemporaryDirectory() as tmp:
            tsv = Path(tmp)/"review.tsv"
            line = "N001\t" + row["passage_sha256"] + "\tAI\tpartial\tGap\tПробел\n"
            head = "id\tsha256\treviewer\tcoverage\ten\tru\n"
            tsv.write_text(head + line, "utf8")
            ev.attach_review(report, tsv)
            self.assertEqual(report["summary"]["unseen"],dict(reviewed=1,sufficient=0))
            row["passage_sha256"] = ev.passage_digest("ask",["b","a"])
            with self.assertRaisesRegex(ValueError,"stale"):
                ev.attach_review(report, tsv)
            tsv.write_text(head + line*2,"utf8")
            with self.assertRaisesRegex(ValueError,"duplicate"):
                ev.attach_review(report, tsv)

    def test_scoped_glossary(self):
        terms = ["enemy stun threshold","player stun threshold","energy shield recharge",
                 "socket bound augments","pierce"]
        names = {name:{"mechanic":i} for i,name in enumerate(terms)}
        for query, expected in (("enemy stun threshold",{0}),("my stun threshold",{1}),
                                ("stun threshold",{0,1}),("порог оглушения босса",{0}),
                                ("can i remove a rune",{3}),("why does es recharge stop",{2}),
                                ("arrows go through monsters",{4})):
            self.assertEqual(retrieval.scoped_terms(retrieval.reference_terms(query),names), expected)

    def test_paired_runs(self):
        a = ev.evaluate(split="diagnostic")
        b = deepcopy(a)
        b["cases"][0]["runs"]["lexical_guided"]["top"] = []
        diff = ev.paired(a,b)["groups"]["diagnostic"]
        self.assertEqual(diff["recall5"]["regressed"],[a["cases"][0]["id"]])
        self.assertEqual(diff["hit1"]["delta"], -0.25)
        for key in ("dataset_sha256","corpus_sha256","profile"):
            with self.assertRaisesRegex(ValueError,"baseline"):
                ev.paired(dict(a,**{key:"other"}),b)
        b["cases"][0]["question"] = "different"
        with self.assertRaisesRegex(ValueError,"labels"):
            ev.paired(a,b)

    def test_corpus_pair_holds_ranker_fixed(self):
        a = ev.evaluate(split="diagnostic")
        b = deepcopy(a)
        b["corpus_sha256"] = "new"
        pair = ev.paired(a,b,compare_indexes=True)
        self.assertEqual(pair["axis"],"corpus")
        self.assertEqual(pair["previous_corpus"],a["corpus_sha256"])
        b["ranker_sha256"] = "other"
        with self.assertRaisesRegex(ValueError,"ranker_sha256"):
            ev.paired(a,b,compare_indexes=True)
        with self.assertRaisesRegex(ValueError,"profile local"):
            ev.evaluate(index_path=Path("unused"))

    def test_mechanics_only_resolve_dictionary_titles(self):
        names = {"waystones":{"mechanic":1}, "sanctified items":{"mechanic":2},
                 "critical hits":{"mechanic":3}, "energy shield recharge":{"passive":4}}
        self.assertEqual(retrieval.mechanic_matches(names,"sanctifying a waystone", set()),{1,2})
        self.assertEqual(retrieval.mechanic_matches(names,"es recharge", {"Critical"}),{3})

    def test_entities_are_index_derived(self):
        with ev.corpus("sample") as path, closing(sqlite3.connect(path)) as db:
            for i, (name,kind) in enumerate([("Arc","skill"),("Flux Rune","augment"),
                                            ("Glint I","support"),("Glint II","support")],10001):
                db.execute("INSERT INTO docs VALUES (?,?,?,?,?,?,?,?)",(i,kind,name,name,"","test","test",None))
            db.commit()
            self.assertEqual(retrieval.mentions(path,"does arc chain",None),{10001})
            self.assertEqual(retrieval.mentions(path,"flux rune",None),{10002})
            self.assertEqual(retrieval.mentions(path,"glint 2","support"),{10004})
            self.assertEqual(retrieval.mentions(path,"glint",None),{10003,10004})
            self.assertFalse(retrieval.mentions(path,"arc glint","augment"))

    def test_socket_constraint_needs_gem_context(self):
        self.assertEqual(routing.socket_count("3 support gem sockets"),"3")
        self.assertEqual(routing.socket_count("сделать в камне 5 гнезд"),"5")
        self.assertIsNone(routing.socket_count("armour 3 sockets"))
        self.assertEqual(routing.route("Вместо чего вставить купленный?"),"clarify")
        self.assertEqual(routing.route("Какая price на кольцо?"),"external")

    @unittest.skipUnless(ev.knowledge.INDEX.is_file(),"Local reference corpus required")
    def test_specific_entities_precede_broader_terms(self):
        for question, slug in [("Why does my maul need strength with Giant's Blood?", "Giants_Blood"),
                               ("Does Arc chain to nearby targets?", "Arc"),
                               ("Что даёт Soul Core of Tacati в броне?", "Soul_Core_of_Tacati"),
                               ("What does Blasphemy do with curses?", "Blasphemy")]:
            result = retrieval.search(question,mode="lexical_guided")
            self.assertTrue(result["hits"][0]["source"].endswith("/"+slug))
