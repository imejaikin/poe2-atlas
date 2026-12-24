import sqlite3
import unittest
from contextlib import closing
from poe2_atlas import evaluation, lab, mechanics, service


class Discovery(unittest.TestCase):
    def test_follow_effects_without_a_goal(self):
        result = lab.demo_trace("Winter's Bite", discover=True)
        self.assertEqual([e["to"] for e in result["paths"][0]],
                         ["Freeze", "Shatter", "Herald of Ice", "Area Damage"])
        self.assertEqual([e["reference"] for e in result["conflicts"]], ["Elemental Focus"])
        self.assertTrue(all(e["source"] == "Synthetic example" for e in result["conflicts"]))
        self.assertEqual(lab.demo_trace("Polcirkeln", discover=True)["conflicts"], [])

    def test_conflict_does_not_create_causation(self):
        result = lab.demo_trace("Elemental Focus", discover=True)
        self.assertEqual(len(result["conflicts"]), 5)
        self.assertFalse(result["paths"])
        self.assertFalse(lab.demo_trace("Elemental Focus", "Freeze")["paths"])
        self.assertFalse(lab.demo_trace("Whisper of the Brotherhood", "Cold Damage")["paths"])

    def test_modifiers_and_catalogue_have_separate_semantics(self):
        index = self.enterContext(evaluation.corpus("sample"))
        with closing(sqlite3.connect(index)) as db:
            db.execute("INSERT INTO docs(kind,slug,name,ru,body,page) VALUES "
                       "('passive','Spark','Spark','Искра','20% increased Lightning Damage with Hits','sample')")
            db.execute("INSERT INTO supports VALUES ('Herald_of_Ice','Scale','Scale')")
            db.commit()
        result = mechanics.discover("Искра", index=index)
        self.assertIn("with Hits", result["modifiers"][0]["condition"])
        self.assertFalse(mechanics.trace("Spark", "Lightning Damage", index=index)["paths"])
        self.assertEqual(mechanics.discover("Herald of Ice",index=index)["compatible"][0]["support"],"Scale")
        self.assertEqual(result["counts"]["support_pairs"],1)

    def test_reject_ambiguous_request(self):
        with self.assertRaises(ValueError):
            service.call("connections", {"topic":"A","goal":"B","discover":True})

    def test_bounded_depth_and_unknown(self):
        self.assertTrue(all(len(p)==1 for p in lab.demo_trace("Winter's Bite", depth=1, discover=True)["paths"]))
        self.assertEqual(lab.demo_trace("Missing ability", discover=True)["status"], "unknown")
