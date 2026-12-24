from contextlib import closing
from pathlib import Path
import sqlite3
import tempfile
from unittest import TestCase
from unittest.mock import patch

from poe2_atlas import embeddings, impact, knowledge, mechanics, poedb, updates
from poe2_atlas.bench_updates import fingerprint


class Updating(TestCase):
    def setUp(self):
        tmp = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.index = tmp/"index.sqlite"
        self.store = tmp/"vectors.sqlite"
        self.source = tmp/"us.html.gz"
        self.source.write_bytes(b"old")
        self.enterContext(patch.multiple(poedb,CACHE=tmp,EN=[],RU=[],extra_pools=lambda:[]))
        self.enterContext(patch.object(embeddings,"vectors",side_effect=lambda texts,db:[bytes(1536)]*len(texts)))
        self.enterContext(patch.object(poedb,"extract",self.extract))
        self.enterContext(patch.object(knowledge,"check_catalogue",self.stats))

    @staticmethod
    def stats(db,settings,counts,docs):
        settings.update(chunks=len(docs),mod_rows=0,compatibility=1)

    def extract(self,cache):
        old = self.source.read_bytes()==b"old"
        tag = "old" if old else "new"
        yield "version",tag
        yield "source",("us","sample",tag,tag)
        yield "doc",("skill","Keep","Keep","","Same","sample")
        yield "doc",("mechanic",tag,tag,"",tag,tag)
        yield "doc",("support","Test","Test","","Unable to inflict Freeze" if old else "Plain","sample")
        yield "link",("Keep",tag,tag)

    def test_equivalence_noop_deletion_rollback_and_graph(self):
        knowledge.build(self.index,self.store)
        signature = fingerprint(self.index)
        before = self.index.stat().st_mtime_ns
        self.assertEqual(knowledge.build(self.index,self.store)["update"]["written"],0)
        self.assertEqual(before,self.index.stat().st_mtime_ns)
        self.source.write_bytes(b"changed")
        delta = knowledge.build(self.index,self.store)["update"]
        self.assertEqual((delta["written"],delta["deleted"],delta["reused"]),(2,1,1))
        second = fingerprint(self.index)
        self.assertNotEqual(signature["edges"],second["edges"])
        other = self.index.with_name("full.sqlite")
        knowledge.build(other,self.store,full=True)
        self.assertEqual(second,fingerprint(other))
        with closing(knowledge.open_db(self.index)) as db:
            self.assertFalse(db.execute("SELECT * FROM words WHERE words MATCH 'old'").fetchall())
        updates.rollback(self.index)
        self.assertEqual(fingerprint(self.index),signature)

    def test_broken_publish_and_corrupt_rollback_preserve_generation(self):
        knowledge.build(self.index,self.store)
        self.source.write_bytes(b"new")
        with patch.object(updates,"verify",side_effect=ValueError), self.assertRaises(ValueError):
            knowledge.build(self.index,self.store)
        Path(str(self.index)+".previous").write_bytes(b"corrupt")
        with self.assertRaises(sqlite3.DatabaseError):
            updates.rollback(self.index)
        self.assertEqual(updates.verify(self.index)["site_version"],"old")

    def test_source_race_and_exclusive_writer(self):
        with patch.object(updates,"manifest",side_effect=["a","b"]), self.assertRaises(ValueError):
            knowledge.build(self.index,self.store)
        self.assertFalse(self.index.exists())
        with updates.writer(self.index), self.assertRaises(sqlite3.OperationalError):
            knowledge.build(self.index,self.store)

    def test_alias_or_body_updates_invalidate_page_facts(self):
        with closing(sqlite3.connect(":memory:")) as db:
            db.executescript(updates.EXTRA)
            cache = updates.PageCache(db)
            with patch.object(poedb,"page_rows",return_value={"docs":[]}) as parse:
                for key in ["a","a","b"]:
                    cache("ru","Keywords",key,False)
                self.assertEqual(parse.call_count,2)

    def test_impact_requires_enabled_gems_and_equipped_items(self):
        knowledge.build(self.index,self.store)
        chain = {"freeze":[dict(relation="enables", **{"from":"Freeze","to":"Herald"})],
                 "absent":[dict(relation="enables", **{"from":"Absent","to":"Freeze"})]}
        build = dict(saved="now",gear={"Helmet":"Hat"},links={"Herald":[["1","gem",1,"Ice@1"]],
                                                             "Off":[["","gem",1]]})
        result = dict(after={"indexed":"different"})
        changes = [(kind,k,k,"p","changed",None) for kind,k in
                   [("mechanic","Freeze"),("skill","Off"),("support","Ice"),("unique","Absent"),("unique","Hat")]]
        with patch.object(mechanics,"graph",return_value=({"indexed":"now"},{},chain)):
            impact.attach(result,changes,build,self.index,10)
        self.assertFalse(result["impact"]["same_index"])
        self.assertEqual([(h["changed"],h["direction"]) for h in result["impact"]["hits"]],
                         [("Hat","direct"),("Ice","direct"),("Freeze","upstream")])
