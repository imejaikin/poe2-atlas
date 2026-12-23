"""Rebuild a versioned lexical, vector and relationship index from local sources."""
from collections import Counter
from contextlib import closing
from datetime import datetime
from pathlib import Path
import json
import re
import sqlite3
import tempfile

from . import catalog, embeddings, poedb

INDEX=catalog.HERE/"atlas_knowledge.sqlite"
STORE=poedb.WORK/"atlas_vectors.sqlite"
SCHEMA="""
CREATE TABLE meta (name TEXT PRIMARY KEY, value TEXT);
CREATE TABLE source(lang TEXT, page TEXT, fetched TEXT, digest TEXT, PRIMARY KEY(lang,page));
CREATE TABLE docs(id INTEGER PRIMARY KEY,kind TEXT,slug TEXT,name TEXT,ru TEXT,body TEXT,page TEXT,vector BLOB);
CREATE VIRTUAL TABLE words USING fts5(name,ru,body, tokenize='unicode61 remove_diacritics 2');
CREATE TABLE mods(page TEXT,pool TEXT,family TEXT,side TEXT,affix TEXT,level TEXT,weight TEXT,effect TEXT);
CREATE TABLE supports(skill TEXT,gem TEXT,name TEXT,PRIMARY KEY(skill,gem));
CREATE TABLE coverage(kind TEXT,slug TEXT,n INTEGER,PRIMARY KEY(kind,slug));
CREATE TABLE recommended(skill TEXT,gem TEXT,PRIMARY KEY(skill,gem));
CREATE INDEX by_kind ON docs(kind);
CREATE INDEX by_slug ON docs(slug);
CREATE INDEX by_title ON docs(name COLLATE NOCASE);
CREATE INDEX by_ru ON docs(ru COLLATE NOCASE);
CREATE INDEX by_mod ON mods(page,pool);
"""


def passages(body,maxlen=490):
    """Split at word boundaries, preserving a short overlap for item conditions."""
    while len(body)>maxlen:
        end=body.rfind(" ",maxlen//2,maxlen)
        if end<0:
            end=maxlen
        yield body[:end]
        start=body.rfind(" ",end-70,end-35)
        body=body[(start+1 if start>0 else end):].lstrip()
    if body:
        yield body


def collect(source):
    docs=[]
    counts=Counter()
    for kind,row in source:
        if kind=="doc":
            group,slug,title,ru,body,page=row
            counts[group]+=1
            for passage in passages(body):
                docs.append((group,slug,title,ru,passage,page))
        else:
            yield kind,row
    yield "catalogue",(counts,docs)


def build(dest=INDEX,store=STORE):
    missing=[k for k in poedb.EN+poedb.extra_pools() if not poedb.filename("us",k).exists()]
    missing.extend(k for k in poedb.RU if not poedb.filename("ru",k).exists())
    if missing:
        raise ValueError(f"Missing {len(missing)} pages. Run sync-db first.")
    with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
        filename=Path(tmp)/"knowledge.sqlite"
        with closing(sqlite3.connect(filename)) as db,closing(sqlite3.connect(store)) as cache:
            db.executescript(SCHEMA)
            settings={"model":embeddings.REV,"indexed":datetime.now().astimezone().isoformat(timespec="seconds")}
            for kind,row in collect(poedb.extract()):
                if kind=="source":
                    db.execute("INSERT INTO source VALUES (?,?,?,?)",row)
                elif kind=="link":
                    db.execute("INSERT OR IGNORE INTO supports VALUES (?,?,?)",row)
                elif kind=="coverage":
                    db.execute("INSERT OR REPLACE INTO coverage VALUES (?,?,?)",row)
                elif kind=="recommended":
                    db.execute("INSERT OR IGNORE INTO recommended VALUES (?,?)",row)
                elif kind=="mod":
                    db.execute("INSERT INTO mods VALUES (?,?,?,?,?,?,?,?)",row)
                elif kind=="version":
                    settings["site_version"]=row
                elif kind=="catalogue":
                    counts,docs=row
            if any(counts[k]<200 for k in ("unique","support","skill","mechanic","passive","modifier")):
                raise ValueError("PoE2DB markup changed. Atlas kept the previous index.")
            if not all(any(d[1]==s for d in docs) for s in ("Eclipse","Winters_Bite","Blade_of_Night")):
                raise ValueError("Missing core skills or items.")
            for k,table in (("compatibility","supports"),("mod_rows","mods"),("pages","source")):
                settings[k]=db.execute("SELECT COUNT(*) FROM "+table).fetchone()[0]
            settings["lists"]=dict(db.execute("SELECT kind,COUNT(*) FROM coverage GROUP BY kind"))
            settings["pools"]=db.execute("SELECT COUNT(DISTINCT page) FROM mods").fetchone()[0]
            settings["recommended"]=db.execute("SELECT COUNT(*) FROM recommended").fetchone()[0]
            if settings.get("compatibility",0)<15000 or settings["mod_rows"]<22000 or settings["lists"].get("skill",0)<15:
                raise ValueError("Compatibility or modifier tables are incomplete. Atlas kept the previous index.")
            settings.update(counts=dict(counts),entities=sum(counts.values()),chunks=len(docs),
                            localized=sum(bool(r[3]) for r in docs))
            print(settings,flush=True)
            texts=[f"{title} {body}" for kind,slug,title,ru,body,page in docs]
            vecs=embeddings.vectors(texts,cache)
            for i,((kind,slug,title,ru,body,page),v) in enumerate(zip(docs,vecs),1):
                db.execute("INSERT INTO docs VALUES (?,?,?,?,?,?,?,?)",(i,kind,slug,title,ru,body,page,v))
                db.execute("INSERT INTO words(rowid,name,ru,body) VALUES (?,?,?,?)",(i,title,ru,body))
            db.executemany("INSERT INTO meta VALUES (?,?)",[(k,json.dumps(v)) for k,v in settings.items()])
            db.commit()
            if db.execute("PRAGMA quick_check").fetchone()[0]!="ok":
                raise ValueError("SQLite integrity check failed.")
        filename.replace(dest)
    return settings


def open_db(index=INDEX):
    if not index.is_file():
        raise ValueError("No reference index. Install the rag extra and run poe2-atlas sync-db.")
    db=sqlite3.connect(index.resolve().as_uri()+"?mode=ro",uri=True)
    db.row_factory=sqlite3.Row
    return db


def metadata(db):
    return {k:json.loads(v) for k,v in db.execute("SELECT name,value FROM meta")}
