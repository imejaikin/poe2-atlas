from contextlib import closing
from pathlib import Path
import sqlite3
import tempfile
import unittest

from poe2_atlas import evaluation, snapshots, poedb


class Snapshots(unittest.TestCase):
    def test_versions_follow_news_not_countdown(self):
        self.assertEqual(poedb.latest_version(["Version_1.0.0", "/us/Version_1.0.1"]), "Version_1.0.1")
        self.assertEqual(poedb.latest_version(["Version_1.0.9c","Version_1.0.10","Version_1.0.10a"]),
                         "Version_1.0.10a")
        self.assertEqual(poedb.latest_version(["/us/Other"]), "unknown")

    def test_patch_requires_exact_transition_and_source(self):
        key = ("unique","Winters_Bite","Winter's Bite","Unique_item")
        a = ["Freezes targets with Opening Blows"]
        b = [a[0]+", no more than once per enemy"]
        self.assertEqual(snapshots.patch_match(key,a,b)["patch"],"1.0.1")
        for old,new in ((b,a),(b,b),(a,a),([],b),(a,["Only wording changed"])):
            self.assertIsNone(snapshots.patch_match(key,old,new))
        self.assertIsNone(snapshots.patch_match((*key[:3],"Daggers"),a,b))

    def test_matched_change_is_visible_even_with_small_limit(self):
        with evaluation.corpus("sample") as index, tempfile.TemporaryDirectory() as tmp:
            a,b = Path(tmp)/"first.gz", Path(tmp)/"second.gz"
            with closing(sqlite3.connect(index)) as db:
                db.execute("INSERT INTO docs VALUES (999,'mechanic','Traps','Traps','','Your Trap Limit is 5 Traps','Keywords',NULL)")
                db.commit()
                snapshots.capture(a,index)
                db.execute("UPDATE docs SET body='Your Trap Limit is 7 Traps' WHERE id=999")
                db.execute("UPDATE docs SET body='unrelated change' WHERE id=1")
                db.commit()
            snapshots.capture(b,index)
            result=snapshots.compare(a,b,limit=1)
            self.assertEqual(result["patch_matches"],1)
            self.assertTrue(result["truncated"])
            self.assertEqual(result["changes"][0]["slug"],"Traps")
            self.assertEqual(snapshots.compare(b,a)["patch_matches"],0)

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
