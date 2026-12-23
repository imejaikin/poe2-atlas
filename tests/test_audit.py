from contextlib import closing
import unittest

from poe2_atlas import knowledge, audit, evaluation


class Audit(unittest.TestCase):
    def test_provenance(self):
        rows = evaluation.read_table(audit.DATA)
        self.assertEqual(len(rows),len({r["id"] for r in rows}))
        original = {r["question"] for r in evaluation.cases()}
        for row in rows:
            self.assertNotIn(row["question"],original)
            self.assertIn(row["origin"],{"item_probe","synthetic","context"})
            self.assertNotRegex(row["question"],r"https?://|@|[\\/]|#\d{4}|(?i:steam|account|password)")

    def test_quotes_require_the_right_source_and_all_must_exist(self):
        with evaluation.corpus("sample") as index, closing(knowledge.open_db(index)) as db:
            page, text = db.execute("SELECT slug,body FROM docs LIMIT 1").fetchone()
            expected = dict(page=page,fact=text[:12])
            quote = dict(page=page,quote=text)
            answer = dict(status="answer",claims=[quote])
            self.assertTrue(audit.grade(db,expected,answer)["passed"])
            self.assertFalse(audit.grade(db,dict(expected,page="other"),answer)["passed"])
            self.assertFalse(audit.grade(db,dict(expected,fact="impossible"),answer)["passed"])
            answer["claims"].append(dict(quote,quote="fabricated"))
            result = audit.grade(db,expected,answer)
            self.assertFalse(result["passed"])
            self.assertEqual(result["unsupported"],1)
            refusal = dict(page="-",fact="external")
            self.assertFalse(audit.grade(db,refusal,answer)["passed"])
            self.assertTrue(audit.grade(db,refusal,dict(status="external",claims=[]))["passed"])

    @unittest.skipUnless(knowledge.INDEX.is_file(),"Needs local index")
    def test_local_baseline(self):
        report = audit.run("lexical_guided")
        self.assertEqual(len(report["cases"]),26)
        self.assertEqual(sum(r["unsupported"] for r in report["cases"]),0)
