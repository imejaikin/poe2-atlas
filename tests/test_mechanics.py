from contextlib import closing
import sqlite3
import unittest

from poe2_atlas import evaluation, mechanics


class Mechanics(unittest.TestCase):
    def setUp(self):
        self.index = self.enterContext(evaluation.corpus("sample"))
        # Minimal synthetic conditions matching the parser's grammar.
        replacements = {
            "Winters_Bite": "Freezes targets with Opening Blows. Hits with this Weapon Impale Frozen Enemies 5 times",
            "Shatter": "Frozen enemies Shatter when killed.",
            "Polcirkeln": "Enemies Chilled by your Hits can be Shattered as though Frozen",
            "Herald_of_Ice": "Shattering an enemy with a non-Herald Attack Hit activates the buff",
            "Whisper_of_the_Brotherhood": "100% of Cold Damage Converted to Lightning Damage",
        }
        with closing(sqlite3.connect(self.index)) as db:
            db.executemany("UPDATE docs SET body=? WHERE slug=?", [(v,k) for k,v in replacements.items()])
            db.commit()

    def trace(self, a, b, depth=4):
        return mechanics.trace(a, b, depth, self.index)

    def test_requirements_remain_attached(self):
        chain = self.trace("Winter's Bite","Herald of Ice")["paths"][0]
        self.assertEqual([edge["to"] for edge in chain], ["Freeze", "Shatter", "Herald of Ice"])
        for edge in chain:
            self.assertTrue(edge["evidence"] and edge["condition"] and edge["source"])
        self.assertEqual(self.trace("Winter's Bite","Herald of Ice",2)["status"], "unknown")
        self.assertEqual(self.trace("Herald of Ice","Winter's Bite")["status"], "unknown")
        self.assertIn("weapon", self.trace("Winter's Bite","Impale")["paths"][0][-1]["condition"])

    def test_shatter_does_not_prove_freeze(self):
        self.assertEqual(self.trace("Polcirkeln","Herald of Ice")["status"], "conditional")
        for target in ("Impale", "Freeze", "Missing"):
            self.assertEqual(self.trace("Polcirkeln", target)["status"], "unknown")

    def test_conversions_are_directed(self):
        ring = "Whisper of the Brotherhood"
        self.assertEqual(self.trace(ring,"Lightning Damage")["status"], "conditional")
        self.assertEqual(self.trace(ring,"Cold Damage")["status"], "unknown")
        with self.assertRaises(ValueError):
            self.trace("Impale","Impale")
