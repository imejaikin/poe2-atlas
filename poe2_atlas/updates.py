"""Atomic publication of a local PoE2DB index with one recoverable generation."""
from collections import Counter, defaultdict
from contextlib import closing, contextmanager
from datetime import datetime
import hashlib
import json
import os
from pathlib import Path
import shutil
import sqlite3
import tempfile
import time

from . import embeddings, knowledge, poedb


REVISION = 1  # Bump for changes to extraction, document splitting or record identity.
TABLES = {"source":"source", "mod":"mods", "link":"supports",
          "coverage":"coverage", "recommended":"recommended"}
EXTRA = """
CREATE TABLE parsed(lang TEXT, page TEXT, digest TEXT, detail INTEGER, facts TEXT,
                    PRIMARY KEY(lang,page));
CREATE TABLE fingerprints(id INTEGER PRIMARY KEY, digest BLOB);
"""


def encode(value):
    return json.dumps(value,ensure_ascii=False,separators=(",",":"))


def manifest():
    h = hashlib.sha256()
    for path in sorted(poedb.CACHE.glob("*.html.gz")):
        h.update(path.name.encode())
        h.update(hashlib.sha256(path.read_bytes()).digest())
    return h.hexdigest()


class PageCache:
    def __init__(self, db):
        self.db = db
        self.parsed = 0

    def __call__(self, lang, page, digest, detail):
        key = (lang,page,digest,detail)
        prior = self.db.execute("SELECT facts FROM parsed WHERE lang=? AND page=? AND digest=? AND detail=?",key).fetchone()
        if prior:
            return json.loads(prior[0])
        data = poedb.page_rows(lang,page,detail)
        self.db.execute("INSERT OR REPLACE INTO parsed VALUES (?,?,?,?,?)",(*key,encode(data)))
        self.parsed += 1
        return data


def write_docs(db, store, docs):
    """IDs reserve a contiguous range per source page for adjacent-text retrieval."""
    old = dict(db.execute("SELECT id,digest FROM fingerprints"))
    seen = set()
    offsets = Counter()
    bases = {}
    batch = []
    removed = []
    for row in docs:
        page = row[-1]
        if page not in bases:
            bases[page] = int(hashlib.sha256(page.encode()).hexdigest()[:8],16) << 20
        offsets[page] += 1
        key = bases[page]+offsets[page]
        if key in seen or offsets[page] >= 2**20:
            raise ValueError("Page ID collision or page too large")
        seen.add(key)
        digest = hashlib.sha256(encode(row).encode()).digest()
        previous = old.pop(key,None)
        if previous == digest:
            continue
        if previous:
            removed.append((key,))
        batch.append((key,row,digest))
    removed.extend((key,) for key in old)
    for table in ("words","docs","fingerprints"):
        db.executemany(f"DELETE FROM {table} WHERE rowid=?",removed)
    if batch:
        with closing(sqlite3.connect(store)) as cache:
            vectors = embeddings.vectors([f"{d[2]} {d[4]}" for _,d,_ in batch], cache)
        for (key,row,digest),vec in zip(batch,vectors,strict=True):
            if len(vec)!=384*4:
                raise ValueError("Invalid embedding size")
            db.execute("INSERT INTO docs VALUES (?,?,?,?,?,?,?,?)",(key,*row,vec))
            db.execute("INSERT INTO words(rowid,name,ru,body) VALUES (?,?,?,?)",(key,*row[2:5]))
            db.execute("INSERT INTO fingerprints VALUES (?,?)",(key,digest))
    return dict(written=len(batch), deleted=len(old), reused=len(docs)-len(batch))


def assemble(db, store, settings, previous):
    cache = PageCache(db)
    rows = defaultdict(list)
    for kind,row in knowledge.collect(poedb.extract(cache)):
        if kind=="version":
            settings["site_version"]=row
        elif kind=="catalogue":
            counts,docs=row
        else:
            rows[TABLES[kind]].append(row)
    checksums = {}
    for table in TABLES.values():
        values = rows[table]
        checksums[table] = hashlib.sha256(encode(values).encode()).hexdigest()
        if previous.get("tables",{}).get(table)==checksums[table]:
            continue
        db.execute(f"DELETE FROM {table}")
        if values:
            mode = "REPLACE" if table=="coverage" else "IGNORE"
            marks = ",".join("?"*len(values[0]))
            db.executemany(f"INSERT OR {mode} INTO {table} VALUES ({marks})",values)
    db.execute("DELETE FROM parsed WHERE (lang,page) NOT IN (SELECT lang,page FROM source)")
    settings["tables"] = checksums
    knowledge.check_catalogue(db,settings,counts,docs)
    stats = write_docs(db,store,docs)
    db.execute("DELETE FROM meta")
    db.executemany("INSERT INTO meta VALUES (?,?)",[(k,encode(v)) for k,v in settings.items()])
    db.commit()
    return dict(stats,parsed=cache.parsed)


def verify(path):
    with closing(knowledge.open_db(path)) as db:
        meta = knowledge.metadata(db)
        if not meta.get("site_version") or not meta.get("chunks"):
            raise ValueError("Incomplete index metadata")
        if db.execute("PRAGMA quick_check").fetchone()[0]!="ok":
            raise ValueError("SQLite integrity check failed")
        for table,field in (("docs","chunks"),("words","chunks"),("supports","compatibility"),("mods","mod_rows")):
            if db.execute(f"SELECT count(*) FROM {table}").fetchone()[0]!=meta[field]:
                raise ValueError("Index counts disagree: "+table)
        if db.execute("SELECT id FROM docs EXCEPT SELECT rowid FROM words LIMIT 1").fetchone():
            raise ValueError("Missing full-text entry")
        if db.execute("SELECT 1 FROM docs WHERE vector IS NULL OR length(vector)!=1536 LIMIT 1").fetchone():
            raise ValueError("Invalid vector data")
    return meta


@contextmanager
def writer(dest):
    dest.parent.mkdir(parents=True,exist_ok=True)
    with closing(sqlite3.connect(str(dest)+".lock",timeout=0)) as guard:
        guard.execute("BEGIN EXCLUSIVE")
        with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
            yield Path(tmp)/"candidate.sqlite"


def install(candidate, dest, *, backup=True):
    # A separate copy avoids mutating either live generation on failed replacement.
    if dest.exists():
        if backup:
            previous = candidate.with_name("previous")
            shutil.copyfile(dest,previous)
            previous.replace(str(dest)+".previous")
        stamp = max(time.time_ns(),dest.stat().st_mtime_ns+1_000_000)
        os.utime(candidate,ns=(stamp,stamp))
    candidate.replace(dest)
    from . import mechanics, retrieval
    for func in (mechanics.graph, mechanics._skill_slugs, retrieval.matrix, retrieval.entity_index):
        func.cache_clear()


def rollback(dest=knowledge.INDEX):
    with writer(dest) as stage:
        previous = Path(str(dest)+".previous")
        if not previous.is_file():
            raise ValueError("No previous generation available")
        shutil.copyfile(previous,stage)
        meta = verify(stage)
        install(stage,dest,backup=False)
        return dict(restored=meta["indexed"],version=meta["site_version"])


def publish(dest, store, *, full=False):
    with writer(dest) as stage:
        settings = dict(revision=REVISION, model=embeddings.REV, manifest=manifest())
        previous = {}
        if dest.exists() and not full:
            with closing(knowledge.open_db(dest)) as db:
                previous = knowledge.metadata(db)
            if previous.get("revision")!=REVISION or previous.get("model")!=embeddings.REV:
                previous = {}
            elif previous.get("manifest")==settings["manifest"]:
                return dict(previous,update=dict(mode="unchanged",written=0,deleted=0,parsed=0,reused=previous["chunks"]))
        if any(not poedb.filename(lang,key).is_file()
               for lang,keys in (("us",poedb.EN+poedb.extra_pools()),("ru",poedb.RU)) for key in keys):
            raise ValueError("Missing required pages. Run sync-db first.")
        if previous:
            shutil.copyfile(dest,stage)
        with closing(sqlite3.connect(stage)) as db:
            if not previous:
                db.executescript(knowledge.SCHEMA+EXTRA)
            settings["indexed"]=datetime.now().astimezone().isoformat()
            stats=assemble(db,store,settings,previous)
        verify(stage)
        if manifest()!=settings["manifest"]:
            raise ValueError("Sources changed during indexing. Retry.")
        install(stage,dest)
        return dict(settings,update=dict(stats,mode="incremental" if previous else "full"))
