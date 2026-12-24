"""Private paired benchmark. Uses existing pages and cached vectors only."""
from collections import Counter
from contextlib import closing
import gzip
import hashlib
import json
from pathlib import Path
import shutil
import statistics
import tempfile
import time
from unittest.mock import patch

from . import knowledge, mechanics, poedb, embeddings, updates


def fingerprint(path):
    def hash_rows(rows):
        h = hashlib.sha256()
        for row in rows:
            h.update(json.dumps(tuple(row),ensure_ascii=False).encode())
            h.update(b"\n")
        return h.hexdigest()
    with closing(knowledge.open_db(path)) as db:
        docs = hash_rows(db.execute("SELECT id,kind,slug,name,ru,body,page,hex(vector) FROM docs ORDER BY id"))
        pairs = hash_rows(db.execute("SELECT * FROM supports ORDER BY skill,gem"))
    edges = mechanics.graph(path,path.stat().st_mtime_ns)[2]
    # Reference timestamps may differ across copies. Compare the labelled graph.
    links = sorted((e["from"],e["relation"],e["to"],e["condition"],e["evidence"],e["source"])
                   for group in edges.values() for e in group)
    return dict(docs=docs,pairs=pairs,edges=hash_rows(links))


def edit_aliases(index, n):
    """Change real cached HTML in a temporary directory, preserving the embedding input."""
    from lxml import html
    with closing(knowledge.open_db(index)) as db:
        counts = Counter(map(tuple,db.execute("SELECT kind,slug FROM docs WHERE ru!=''")))
    changed = set()
    for page in ("Keywords","Notable","Skill_Gems","Support_Gems"):
        file = poedb.filename("ru",page)
        tree = poedb.parse_file(file)
        for node in tree.xpath('//div[contains(@class,"flex-grow-1")]'):
            info = poedb.card(node)
            if not info:
                continue
            slug,_,_,css = info
            key = poedb.classify(page,css,""),slug
            if key not in changed and 0 < counts[key] <= n:
                a = node.xpath('(.//a[@href and normalize-space(.)!=""])[1]')[0]
                target = (a.xpath('.//span[@class="uniqueName"]') or [a])[0]
                target.text = "BENCH " + (target.text or "")
                n -= counts[key]
                changed.add(key)
            if not n:
                break
        file.write_bytes(gzip.compress(html.tostring(tree, encoding="utf-8"),mtime=0))
        if not n:
            return
    raise ValueError("Not enough localised entries")


def measure(tmp, rounds=5):
    root, store = tmp/"pages",tmp/"vectors.sqlite"
    shutil.copytree(poedb.CACHE,root)
    shutil.copyfile(knowledge.STORE,store)
    original, candidate = tmp/"baseline.sqlite",tmp/"trial.sqlite"
    with patch.object(poedb,"CACHE",root), patch.object(embeddings,"encode",side_effect=ValueError("Incomplete vector cache")):
        meta = knowledge.build(original,store,full=True)
        edit_aliases(original,round(meta["chunks"]*.05))
        report = dict(pages=meta["pages"],chunks=meta["chunks"],version=meta["site_version"],
                      baseline=meta["manifest"],input_bytes=sum(f.stat().st_size for f in root.glob("*.html.gz")),
                      target=updates.manifest(),full=[],incremental=[])
        reference = None
        for i in range(rounds):
            for full in (i%2==0,i%2!=0):
                shutil.copyfile(original,candidate)
                start = time.perf_counter()
                result = knowledge.build(candidate,store,full=full)["update"]
                elapsed = round(time.perf_counter()-start,4)
                report[result["mode"]].append(elapsed)
                if not full:
                    report["delta"] = result
                print(result,elapsed,flush=True)
                observed = fingerprint(candidate)
                if reference and reference != observed:
                    raise ValueError("Full and incremental content diverged")
                reference = observed
        report.update(checksums=reference, speedup=round(statistics.median(report["full"])/
                      statistics.median(report["incremental"]),2))
        report["unchanged"]=knowledge.build(candidate,store)["update"]
        return report


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp:
        print(json.dumps(measure(Path(tmp))))
