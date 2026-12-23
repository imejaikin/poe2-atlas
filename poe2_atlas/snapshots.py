"""Private, text-only index snapshots for comparing two local crawls."""
from collections import defaultdict
from contextlib import closing
from datetime import datetime, timezone
import difflib
import gzip
import json
from pathlib import Path

from . import knowledge, retrieval


def capture(destination, index=knowledge.INDEX):
    groups = defaultdict(list)
    with closing(knowledge.open_db(index)) as db:
        db.execute("BEGIN")
        meta = knowledge.metadata(db)
        dates = dict(db.execute("SELECT page,fetched FROM source WHERE lang='us'"))
        for row in db.execute("SELECT kind,slug,name,page,body FROM docs ORDER BY id"):
            groups[tuple(row[:4])].append(" ".join(row["body"].split()))
    header = dict(schema=1, site=meta["site_version"], indexed=meta["indexed"],
                  captured=datetime.now(timezone.utc).isoformat(), entries=len(groups))
    # No vectors, local paths, account info, timestamps in keys or raw HTML.
    with gzip.open(destination, "xt", encoding="utf8") as stream:
        stream.write(json.dumps(header)+"\n")
        for key,bodies in sorted(groups.items()):
            stream.write(json.dumps([*key,dates.get(key[3]),sorted(bodies)],ensure_ascii=False)+"\n")
    return header


def read(path):
    with gzip.open(path,"rt",encoding="utf8") as stream:
        header = json.loads(stream.readline())
        if not isinstance(header,dict) or header.get("schema") != 1:
            raise ValueError("Unsupported snapshot schema.")
        result = {}
        for line in stream:
            kind,slug,name,page,date,bodies = json.loads(line)
            key = kind,slug,name,page
            if key in result or not isinstance(bodies,list) or not all(isinstance(b,str) for b in bodies):
                raise ValueError("Invalid snapshot entry.")
            result[key] = date,bodies
        if not result or len(result)!=header.get("entries"):
            raise ValueError("Incomplete snapshot.")
        return header,result


def compare(before: Path, after: Path, query="", limit=30):
    if not 1 <= limit <= 100:
        raise ValueError("Use a limit of 1–100.")
    left,a = read(before)
    right,b = read(after)
    counts = dict(added=0,removed=0,changed=0)
    rows = []
    for key in sorted(a.keys() | b.keys()):
        if query.casefold() not in " ".join(key).casefold():
            continue
        old_date,old = a.get(key,(None,[]))
        new_date,new = b.get(key,(None,[]))
        if old == new:
            continue
        status = "added" if not old else "removed" if not new else "changed"
        counts[status] += 1
        if len(rows) < limit:
            kind,slug,name,page = key
            delta = [v for v in difflib.unified_diff(old,new,n=0,lineterm="") if v.startswith(("+","-"))][2:]
            rows.append(dict(kind=kind,slug=slug,name=name,page=page,status=status,
                             source=retrieval.url(slug),old_cache=old_date,new_cache=new_date,
                             lines=delta[:6],truncated=len(delta)>6))
    return dict(before=left,after=right,counts=counts,changes=rows,
                truncated=sum(counts.values())>len(rows),
                scope="Local text changes only. Coverage, wording and chunk boundaries can change without a game patch.")
