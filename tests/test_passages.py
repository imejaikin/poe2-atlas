import sqlite3
import unittest
from unittest.mock import patch

from poe2_atlas import citations, evaluation, rag, retrieval, routing


class Evidence(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(":memory:")
        self.addCleanup(self.db.close)
        self.db.row_factory = sqlite3.Row
        self.db.execute("CREATE TABLE docs(id INTEGER PRIMARY KEY, name, kind, page, slug, body)")
        self.db.execute("CREATE VIRTUAL TABLE words USING fts5(body)")

    def insert(self, body, kind="skill", page="Skill", name="Skill"):
        index = self.db.execute("INSERT INTO docs VALUES (NULL,?,?,?,?,?)",
                                (name, kind, page, "Skill", body)).lastrowid
        self.db.execute("INSERT INTO words VALUES (?)", (body,))
        return self.db.execute("SELECT * FROM docs WHERE id=?", (index,)).fetchone()

    def test_overlap_stops_at_other_effect(self):
        shared = "the same extract from a fairly long description"
        row = self.insert("Beginning " + shared)
        self.insert(shared + " next paragraph")
        self.insert(shared + " next paragraph unrelated", name="Other")
        self.assertEqual(retrieval.adjacent_text(self.db, row), "next paragraph")

    def test_separate_description(self):
        row = self.insert("A")
        self.insert("Unrelated", page="Other")
        self.assertFalse(retrieval.adjacent_text(self.db, row))

    def test_detail_identity_and_property(self):
        row = self.insert("Costs Mana")
        self.insert("100% more chance to shock", "detail", name="Other")
        self.insert("40% more chance to shock", "detail", page="Other")
        self.insert("Mana cost 32", "detail")
        self.insert("10% more chance to shock", "detail")
        self.assertEqual(retrieval.detail_excerpt(self.db, row, "chance to shock"), "10% more chance to shock")

    def test_cap_and_resource(self):
        self.insert("Maximum Life is 1", "keystone")
        self.insert("Gain 3 Darkness", "skill")
        self.insert("Gain 3 Mana", "skill")
        self.assertEqual(retrieval.recovery_sources(self.db, "one life", {"Life"}), {1})
        self.assertEqual(retrieval.recovery_sources(self.db, "gain darkness", {"Darkness"}), {2})
        self.assertFalse(retrieval.recovery_sources(self.db, "gain darkness", {"x*"}))

    def test_gate_requires_every_ranked_case(self):
        row = dict(split="a", targets=["t"])
        report = dict(summary={"a":{}}, cases=[row,dict(split="a", targets=[])])
        with self.assertRaisesRegex(ValueError, "complete"):
            evaluation.check_coverage(report, 0)
        row["review"] = dict(coverage="full")
        evaluation.check_coverage(report, 1)
        report["cases"].append(dict(row, review={"coverage":"partial"}))
        with self.assertRaisesRegex(ValueError, "below"):
            evaluation.check_coverage(report, .50001)
        evaluation.check_coverage(report, .5)

    def test_claim_range(self):
        src = "Adds 1 to 4 Physical Damage to Attacks (3 — 6)"
        check = citations.inspect
        self.assertIn("check_physical_range", check("От 3 до 6 физического урона", "Ring", src))
        self.assertEqual(check("Adds 1 to 4 physical damage", "Ring", src), [])
        self.assertIn("number_missing", check("Adds 9", "Ring", src))
        self.assertIn("check_roll_endpoints", check("4 to 10", "Ring", "Adds (4 — 6) to (8 — 10)"))

    def test_claim_conditions(self):
        check = citations.inspect
        self.assertIn("check_socketed", check("All curses", "A", "Socketed curses"))
        self.assertFalse(check("Вставленные проклятия", "A", "Socketed curses"))
        self.assertIsNone(citations.named_subject("Stone Charm or Test Charm", ["Test_Charm","Stone_Charm"]))

    def test_match_does_not_certify_attribution(self):
        with patch.object(rag, "search", return_value={"hits":[dict(source=rag.url("A"), evidence="Adds 2")]}):
            with self.assertRaises(ValueError):
                rag.checked_search("A", claim="claim only")
            result = rag.checked_search("A", page="A", quote="Adds 2", claim="B adds 2", subject="B")
            self.assertEqual(result["citation"]["status"], "matched")
            self.assertIn("check_subject", result["citation"]["warnings"])

    def test_alias_and_guard(self):
        self.assertEqual(routing.expand("лич хп"), "life leech")
        self.assertEqual(routing.route("How much is a dagger worth?"), "external")
        self.assertEqual(routing.route("Which one?"), "clarify")
