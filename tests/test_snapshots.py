from contextlib import closing
from pathlib import Path
import sqlite3
import tempfile
import unittest

from poe2_atlas import evaluation, snapshots


class Snapshots(unittest.TestCase):
    def test_compare_by_content_and_keep_the_original(self):
        with evaluation.corpus("sample") as index, tempfile.TemporaryDirectory() as tmp:
            a,b = Path(tmp)/"first.gz", Path(tmp)/"second.gz"
            snapshots.capture(a,index)
            with self.assertRaises(FileExistsError):
                snapshots.capture(a,index)
            with closing(sqlite3.connect(index)) as db:
                db.execute("UPDATE docs SET body='Synthetic new description' WHERE slug='Winters_Bite'")
                db.execute("DELETE FROM docs WHERE slug='Polcirkeln'")
                db.execute("INSERT INTO docs VALUES (999,'skill','Example','Example','','Example','sample',NULL)")
                db.commit()
            snapshots.capture(b,index)
            report = snapshots.compare(a,b,limit=1)
            self.assertTrue(report["truncated"])
            self.assertEqual(report["counts"],dict(changed=1,removed=1,added=1))
            self.assertEqual(snapshots.compare(a,a)["changes"],[])
            filtered = snapshots.compare(a,b,"winter's bite")
            self.assertIn("+Synthetic new description",filtered["changes"][0]["lines"])
            self.assertFalse(filtered["truncated"])
