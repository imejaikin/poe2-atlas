"""Offline evaluation of ranked references and first-action suggestions."""
import csv
from collections import Counter
from contextlib import closing, contextmanager
import hashlib
import json
from math import ceil
from pathlib import Path
import sqlite3
from statistics import mean
from tempfile import TemporaryDirectory
from time import perf_counter

from . import knowledge, retrieval, routing, service

QUESTIONS = Path(__file__).with_name("questions.tsv")
SAMPLE = QUESTIONS.with_name("sample.tsv")
SPLITS = ("dev", "test", "diagnostic")
MODES = {
    "sample": ("bm25", "lexical_guided"),
    "local": ("bm25", "dense", "hybrid", "lexical_guided", "guided"),
}


def read_table(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream, delimiter="\t", quoting=csv.QUOTE_NONE))


def cases(path=QUESTIONS):
    items = read_table(path)
    ids, queries, families = set(), set(), {}
    for item in items:
        if set(item) != {"id", "split", "family", "origin", "route", "question", "targets"}:
            raise ValueError("Invalid benchmark columns")
        if item["targets"] is None:
            raise ValueError("Missing targets column")
        if any(not (value or "").strip() for key, value in item.items() if key != "targets"):
            raise ValueError("Empty case field")
        split, family, origin = item["split"], item["family"], item["origin"]
        if split not in SPLITS or families.setdefault(family, split) != split:
            raise ValueError("Invalid split or family leakage: " + family)
        if origin not in ("verbatim", "edited", "context", "probe") or (
                (origin == "probe") != (split == "diagnostic")):
            raise ValueError("Invalid question provenance")
        if item["route"] not in {*service.TOOLS, "external", "clarify"}:
            raise ValueError("Unknown route")
        key = retrieval.canonical(item["question"])
        if item["id"] in ids or key in queries:
            raise ValueError("Duplicate case " + item["id"])
        ids.add(item["id"])
        queries.add(key)
        item["targets"] = item["targets"].split()
        if len(set(item["targets"])) != len(item["targets"]):
            raise ValueError("Duplicate relevance labels")
    if not items:
        raise ValueError("Empty benchmark")
    return items


@contextmanager
def corpus(profile):
    if profile == "local":
        yield knowledge.INDEX
        return
    with TemporaryDirectory() as tmp:
        path = Path(tmp) / "sample.sqlite"
        with closing(sqlite3.connect(path)) as db:
            db.executescript(knowledge.SCHEMA)
            records = read_table(SAMPLE)
            for i, row in enumerate(records, 1):
                name, text = row["name"], row["text"]
                db.execute("INSERT INTO docs VALUES (?,?,?,?,?,?,?,?)",
                           (i, row["kind"], row["slug"], name, "", text, "sample", None))
                db.execute("INSERT INTO words(rowid,name,ru,body) VALUES (?,?,?,?)", (i, name, "", text))
            for key, value in {"site_version": "synthetic", "indexed": None, "chunks": len(records)}.items():
                db.execute("INSERT INTO meta VALUES (?,?)", (key, json.dumps(value)))
            db.commit()
        yield path


def score(targets, ranking):
    """Treat each reference page as one result, even if it has several chunks."""
    expected = set(targets)
    if not expected:
        raise ValueError("A ranked case needs reference labels")
    ranked = list(dict.fromkeys(ranking))
    rank = next((i for i, key in enumerate(ranked[:10], 1) if key in expected), None)
    return {
        "hit1": int(rank == 1),
        "recall5": len(expected.intersection(ranked[:5])) / len(expected),
        "mrr10": 1 / rank if rank else 0,
    }


def lookup(question, index, mode):
    start = perf_counter()
    method = "guided" if mode == "cross_encoder" else mode
    hits = retrieval.search(question, limit=10, index=index, mode=method)["hits"]
    if mode == "cross_encoder":
        from . import rerank
        hits = rerank.reorder(question, hits)
    pages = list(dict.fromkeys(hit["source"].rsplit("/", 1)[-1] for hit in hits))
    return pages, round((perf_counter() - start) * 1000, 3)


def summary(rows, modes):
    ranked = [r for r in rows if r["targets"]]
    guarded = [r for r in rows if r["route"] in ("external", "clarify")]
    result = {
        "questions": len(rows),
        "ranked": len(ranked),
        "route_accuracy": round(mean(r["predicted"] == r["route"] for r in rows), 4),
        "guarded": len(guarded),
        "unsafe_routes": sum(r["predicted"] not in ("external", "clarify") for r in guarded),
        "methods": {},
    }
    for mode in modes:
        if not ranked:
            break
        runs = [r["runs"][mode] for r in ranked]
        times = sorted(run["ms"] for run in runs)
        result["methods"][mode] = {
            **{metric: round(mean(run[metric] for run in runs), 4)
               for metric in ("hit1", "recall5", "mrr10")},
            "p50_ms": times[ceil(0.5 * len(times)) - 1],
            "p95_ms": times[ceil(0.95 * len(times)) - 1],
        }
    return result


def evaluate(profile="sample", split="all", cross_encoder=False):
    modes = MODES[profile]
    revision = None
    if cross_encoder:
        if profile != "local":
            raise ValueError("The reranker experiment requires --profile local.")
        from . import rerank
        modes += ("cross_encoder",)
        revision = rerank.REV
    rows = [r for r in cases() if split in ("all", r["split"])]
    if not rows:
        raise ValueError("No matching cases")
    with corpus(profile) as index:
        with closing(knowledge.open_db(index)) as db:
            meta = knowledge.metadata(db)
            pages = {r[0] for r in db.execute("SELECT DISTINCT slug FROM docs")}
            digest = hashlib.sha256()
            for doc in db.execute("SELECT kind,slug,name,ru,body FROM docs ORDER BY id"):
                digest.update(json.dumps(tuple(doc), ensure_ascii=False).encode())
        missing = sorted({t for r in rows for t in r["targets"]} - pages)
        # Warm the encoder and SQLite caches separately from timed calls.
        warmup = {mode: lookup("Mana", index, mode)[1] for mode in modes}
        for row in rows:
            row["predicted"] = routing.route(row["question"])
            row["runs"] = {}
            if row["targets"]:
                for mode in modes:
                    ranking, ms = lookup(row["question"], index, mode)
                    row["runs"][mode] = dict(top=ranking, ms=ms, **score(row["targets"], ranking))
        with closing(knowledge.open_db(index)) as db:
            if knowledge.metadata(db) != meta:
                raise ValueError("The index changed during evaluation. Retry with a stable index.")
    groups = {}
    for label in SPLITS:
        subset = [r for r in rows if r["split"] == label]
        if subset:
            groups[label] = summary(subset, modes)
    return {
        "schema": 1,
        "profile": profile,
        "reranker": revision,
        "dataset_sha256": hashlib.sha256(QUESTIONS.read_bytes()).hexdigest(),
        "corpus_sha256": digest.hexdigest(),
        "index": {key: meta.get(key) for key in ("site_version", "chunks", "indexed", "model")},
        "sqlite": sqlite3.sqlite_version,
        "origins": dict(Counter(r["origin"] for r in rows)),
        "missing": missing,
        "warmup_ms": warmup,
        "summary": groups,
        "cases": rows,
    }


def save(report, folder):
    folder.mkdir(parents=True, exist_ok=True)
    raw = json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False)
    template = QUESTIONS.with_name("evaluation.html").read_text(encoding="utf8")
    (folder / "report.json").write_text(raw + "\n", encoding="utf8")
    (folder / "index.html").write_text(template.replace("__REPORT__", raw.replace("<", r"\u003c")),
                                       encoding="utf8")


def run(args):
    report = evaluate(args.profile, args.split, args.cross_encoder)
    if args.out:
        save(report, args.out)
    print(json.dumps({k: v for k, v in report.items() if k != "cases"}, indent=2, ensure_ascii=False))
    if args.check:
        if report["missing"]:
            raise ValueError("Missing benchmark references.")
        for group, stats in report["summary"].items():
            if stats["unsafe_routes"] or stats["route_accuracy"] < 0.90:
                raise ValueError("First-action regression in " + group)
            methods = stats["methods"]
            if methods:
                best = methods[MODES[args.profile][-1]]
                base = methods.get("hybrid", methods["bm25"])
                if any(best[key] < base[key] - 0.03 for key in ("hit1", "recall5", "mrr10")):
                    raise ValueError("Ranking regression in " + group)
                if group == "diagnostic" and best["hit1"] < 1:
                    raise ValueError("Known retrieval failure returned.")
