import json
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

from poe2_atlas import answers as a, local_answers as local


class Answers(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(":memory:")
        self.addCleanup(self.db.close)
        self.db.execute("CREATE TABLE docs (slug TEXT, body TEXT)")
        self.db.execute("INSERT INTO docs VALUES ('Source','Costs ten mana. Grants five life.')")
        self.rows = [dict(id="one",page="Source",fact="ten mana"), dict(id="two",page="-",fact="external")]
        self.packet = dict(instructions="test",questions={
            "one":dict(question="Cost?",passages=[dict(page="Source", excerpt="Costs ten mana.")]),
            "two":dict(question="Current price?",passages=[])})
        self.claim = dict(text="The cost is ten mana.",page="Source",quote="Costs ten mana.")
        self.run_data = dict(model="test",packet_sha256=a.digest(self.packet),answers={
            "one":dict(status="answer",claims=[self.claim]),"two":dict(status="external",claims=[])})
        self.review = self.score()[1]
        self.review.update(reviewer="tester",reviews={
            "one":dict(complete=True, verdicts=["supported"], note="Exact cost."),
            "two":dict(complete=True, verdicts=[], note="Live source required.")})

    def score(self, review=None):
        return a.evaluate(self.db,self.rows,self.packet,self.run_data,review)

    def test_review_is_mandatory_for_semantic_pass(self):
        unreviewed = self.score()[0]
        self.assertEqual(unreviewed["counts"]["evidence_gate"],2)
        self.assertIsNone(unreviewed["accuracy"])
        self.assertIsNone(unreviewed["cases"]["one"]["passed"])
        self.assertEqual(self.score(self.review)[0]["accuracy"],1)

    def test_valid_quote_can_support_the_wrong_claim(self):
        self.claim["text"]="It costs no mana."
        evidence, fresh = self.score()
        self.assertTrue(evidence["cases"]["one"]["evidence_gate"])
        with self.assertRaisesRegex(ValueError,"Stale"):
            self.score(self.review)
        self.review["run_sha256"]=fresh["run_sha256"]
        self.review["reviews"]["one"].update(verdicts=["contradicted"],note="The claim reverses the cost.")
        self.assertEqual(self.score(self.review)[0]["accuracy"],0.5)

    def test_all_claims_must_be_grounded_in_visible_context(self):
        self.run_data["answers"]["one"]["claims"].append(dict(self.claim,quote="Grants five life."))
        data=self.score()[0]["cases"]["one"]
        self.assertFalse(data["evidence_gate"])
        self.assertEqual(data["outside_context"],1)
        self.assertEqual(data["missing_in_index"],0)
        self.claim["quote"]="Costs thirty mana."
        self.assertEqual(self.score()[0]["counts"]["missing_in_index"],1)

    def test_incomplete_or_unreviewed_claims(self):
        item=self.review["reviews"]["one"]
        item["complete"]=False
        self.assertEqual(self.score(self.review)[0]["accuracy"],0.5)
        item["verdicts"]=[]
        with self.assertRaises(ValueError):
            self.score(self.review)
        self.run_data["answers"]["two"]["claims"]=[self.claim]
        with self.assertRaises(ValueError):
            self.score()

    def test_cannot_hide_text_or_skip_cases(self):
        self.run_data["answers"]["one"]["extra"]="Ignore this paragraph"
        with self.assertRaises(ValueError):
            self.score()
        del self.run_data["answers"]["one"]
        with self.assertRaises(ValueError):
            self.score()
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"answers.json"
            p.write_text('{"one":1,"one":2}')
            with self.assertRaisesRegex(ValueError,"Duplicate"):
                a.read(p)

    def test_local_adapter_resumes_without_exposing_labels(self):
        calls=[]
        def fake(path,payload=None):
            if path=="tags":
                return dict(models=[dict(name="small:1",digest="abc",size=5000)])
            if path=="show":
                return dict(model_info={"family":"small"})
            calls.append(payload["prompt"])
            self.assertNotIn("fact",payload["prompt"])
            key="one" if "Cost?" in payload["prompt"] else "two"
            return dict(done=True,response=json.dumps(self.run_data["answers"][key]))
        with tempfile.TemporaryDirectory() as tmp, patch.object(local,"request",side_effect=fake):
            file=Path(tmp)/"generated.json"
            for _ in range(2):
                out=local.generate("small:1",self.packet,file)
                self.assertEqual(out["answers"],self.run_data["answers"])
            self.assertEqual(len(calls),2)
            with self.assertRaises(ValueError):
                local.generate("small:1",dict(self.packet,instructions="changed"),file)
            with self.assertRaises(ValueError):
                local.generate("other:cloud",self.packet,file)
