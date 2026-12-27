"""Private journal snapshots. Writes are available only in the local CLI."""
from contextlib import closing
import os
from pathlib import Path
import sqlite3
import tempfile

from . import journal, settings


def validate(db):
    def schema(conn):
        return conn.execute("SELECT type,name,sql FROM sqlite_master "
                            "WHERE name NOT LIKE 'sqlite_%' ORDER BY type,name").fetchall()

    db.execute("PRAGMA trusted_schema=OFF")
    with closing(sqlite3.connect(":memory:")) as clean:
        clean.executescript(journal.SCHEMA)
        if schema(db) != schema(clean):
            raise ValueError("Unexpected Atlas journal schema.")
    if db.execute("PRAGMA integrity_check").fetchall() != [("ok",)] or db.execute("PRAGMA foreign_key_check").fetchone():
        raise ValueError("Damaged journal.")
    return {t: db.execute("SELECT COUNT(*) FROM " + t).fetchone()[0] for t in ("items","events")}


def copy_journal(file, *, restore=False):
    live = settings.HOME / "loot-journal.sqlite"
    src,dst = (file,live) if restore else (live,file)
    if not src.is_file():
        raise ValueError("Source journal not found.")
    dst.parent.mkdir(parents=True,exist_ok=True)
    if any(os.path.lexists(str(dst)+ext) for ext in ("","-wal","-shm","-journal")):
        raise ValueError("Destination exists. Choose a new file or an empty ATLAS_HOME.")
    # SQLite's backup API includes committed WAL records. Publish a checked copy
    # without replacing an existing file, even if another writer races this command.
    with tempfile.TemporaryDirectory(dir=dst.parent) as tmp:
        staged = Path(tmp)/"copy.sqlite"
        with closing(sqlite3.connect(src.resolve().as_uri()+"?mode=ro",uri=True)) as source, \
                closing(sqlite3.connect(staged)) as target:
            source.backup(target)
            counts = validate(target)
        staged.chmod(0o600)
        os.link(staged,dst)
    return dict(operation="restore" if restore else "backup", **counts)
