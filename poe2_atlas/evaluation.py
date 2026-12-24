"""Offline evaluation of ranked references and first-action suggestions."""
import csv
from collections import Counter
from contextlib import closing, contextmanager
import hashlib
import json
import re
from math import ceil
from pathlib import Path
import sqlite3
from statistics import mean
from tempfile import TemporaryDirectory
from time import perf_counter

from . import knowledge, retrieval, routing, service

QUESTIONS = Path(__file__).with_name("questions.tsv")
SAMPLE = QUESTIONS.with_name("sample.tsv")
FIELD = QUESTIONS.with_name("field.tsv")
FIELD_SPLITS = ("chat", "reddit", "holdout", "fresh", "unseen", "bilingual")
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


def field_cases(path=FIELD):
    """Source cohorts, not train/test splits. Never send provenance to retrieval."""
    rows = read_table(path)
    queries = {retrieval.canonical(row["question"]) for row in cases()}
    ids, links = set(), set()
    for row in rows:
        if set(row) != {"id","split","family","origin","route","targets","question","source"} or any(
                not (v or "").strip() for k,v in row.items() if k != "targets") or row["targets"] is None:
            raise ValueError("Invalid field case columns")
        key = retrieval.canonical(row["question"])
        if not key or key in queries or row["id"] in ids:
            raise ValueError("Repeated field case " + row["id"])
        ids.add(row["id"])
        queries.add(key)
        if row["route"] not in {*service.TOOLS, "external", "clarify"}:
            raise ValueError("Invalid field route")
        link = row["source"]
        if row["split"] in FIELD_SPLITS[1:]:
            if row["origin"] != "paraphrase" or link in links or not re.fullmatch(
                    r"https://www\.reddit\.com/r/(?:pathofexile2|pathofexile2builds)/comments/[a-z0-9]+", link, re.I):
                raise ValueError("Invalid or repeated discussion link")
            links.add(link)
        elif (row["split"], row["origin"], link) != ("chat", "context", "-"):
            raise ValueError("Invalid chat provenance")
        row["targets"] = row["targets"].split()
        if len(set(row["targets"])) != len(row["targets"]) or (
                row["route"] in ("external","clarify") and row["targets"]):
            raise ValueError("Invalid field labels")
    if not rows:
        raise ValueError("Empty field corpus")
    for split in FIELD_SPLITS[2:]:
        held = {r["family"] for r in rows if r["split"] == split}
        if any(r["family"] in held and r["split"] != split for r in rows):
            raise ValueError("Holdout family appears in another cohort")
    return rows


@contextmanager
def corpus(profile, index_path=None):
    if profile == "local":
        yield index_path or knowledge.INDEX
        return
    if index_path is not None:
        raise ValueError("Use --profile local for index comparisons")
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


def passage_digest(question, passages):
    payload = json.dumps([question, passages], sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(payload.encode()).hexdigest()


def attach_review(report, path):
    """Only attach judgements to the exact question and ordered excerpts reviewed."""
    paths = path if isinstance(path, list) else [path]
    records = [row for source in paths for row in read_table(source)]
    by_id = {r["id"]:r for r in report["cases"]}
    if not records or len({r.get("id") for r in records}) != len(records):
        raise ValueError("Empty or duplicate passage review")
    for record in records:
        if set(record) != {"id","sha256","reviewer","coverage","en","ru"} or not all(
                (v or "").strip() for v in record.values()) or record["coverage"] not in ("full","partial","none"):
            raise ValueError("Invalid passage review")
        row = by_id.get(record["id"])
        if not row or record["sha256"] != row.get("passage_sha256"):
            raise ValueError("Missing or stale passage review for " + record["id"])
        row["review"] = {k:record[k] for k in ("coverage","reviewer","en","ru")}
    for group, stats in report["summary"].items():
        reviewed = [r["review"] for r in report["cases"] if r["split"] == group and "review" in r]
        if reviewed:
            stats["reviewed"] = len(reviewed)
            stats["sufficient"] = sum(r["coverage"] == "full" for r in reviewed)


def lookup(question, index, mode):
    start = perf_counter()
    method = "guided" if mode == "cross_encoder" else mode
    hits = retrieval.search(question, limit=10, index=index, mode=method)["hits"]
    if mode == "cross_encoder":
        from . import rerank
        hits = rerank.reorder(question, hits)
    pages = list(dict.fromkeys(hit["source"].rsplit("/", 1)[-1] for hit in hits))
    ms = round((perf_counter() - start) * 1000, 3)
    visible = [dict(page=h["source"].rsplit("/",1)[-1],
                    text=h["evidence"] + " " + h.get("continuation","")) for h in hits[:5]]
    return pages, ms, visible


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


def evaluate(profile="sample", split="all", cross_encoder=False, suite="original", index_path=None, *, packet=None):
    if suite not in ("original", "field") or (suite == "field" and profile != "local"):
        raise ValueError("For field questions use --suite field --profile local.")
    field = suite == "field"
    modes = MODES[profile]
    revision = None
    if cross_encoder:
        if profile != "local":
            raise ValueError("The reranker experiment requires --profile local.")
        from . import rerank
        modes += ("cross_encoder",)
        revision = rerank.REV
    rows = [r for r in (field_cases() if field else cases()) if split in ("all", r["split"])]
    if not rows:
        raise ValueError("No matching cases")
    with corpus(profile, index_path) as index:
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
                    ranking, ms, visible = lookup(row["question"], index, mode)
                    if mode == MODES[profile][-1]:
                        row["passage_sha256"] = passage_digest(row["question"], visible)
                        if packet is not None:
                            packet[row["id"]] = dict(question=row["question"], passages=visible,
                                                     sha256=row["passage_sha256"])
                    row["runs"][mode] = dict(top=ranking, ms=ms, **score(row["targets"], ranking))
        with closing(knowledge.open_db(index)) as db:
            if knowledge.metadata(db) != meta:
                raise ValueError("The index changed during evaluation. Retry with a stable index.")
    groups = {}
    for label in (FIELD_SPLITS if field else SPLITS):
        subset = [r for r in rows if r["split"] == label]
        if subset:
            groups[label] = summary(subset, modes)
    return {
        "schema": 1,
        "profile": profile,
        "reranker": revision,
        "suite": suite,
        "dataset_sha256": hashlib.sha256((FIELD if field else QUESTIONS).read_bytes()).hexdigest(),
        "ranker_sha256": hashlib.sha256(b"\n".join(
            Path(m.__file__).read_bytes().replace(b"\r\n",b"\n") for m in (retrieval,routing))).hexdigest(),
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


def paired(before, after, *, compare_indexes=False):
    """Change one variable at a time. Never relax the same-corpus baseline check."""
    hold_fixed = "ranker_sha256" if compare_indexes else "corpus_sha256"
    if not isinstance(before,dict) or not isinstance(before.get("index"),dict):
        raise ValueError("Invalid baseline report")
    for key in ("profile", "dataset_sha256", hold_fixed):
        if not before.get(key) or before[key] != after[key]:
            raise ValueError("Incompatible baseline: " + key)
    if before["index"].get("model") != after["index"].get("model"):
        raise ValueError("Different embedding models")
    old = {r["id"]:r for r in before["cases"]}
    if len(old) != len(before["cases"]) or set(old) != {r["id"] for r in after["cases"]}:
        raise ValueError("Different cases")
    delta = {}
    method = "guided" if after["profile"] == "local" else "lexical_guided"
    for group in after["summary"]:
        rows = [r for r in after["cases"] if r["split"] == group]
        for r in rows:
            if any(r[k] != old[r["id"]][k] for k in ("split","question","targets","route")):
                raise ValueError("Different case labels")
        diff = {}
        for metric in ("hit1","recall5","mrr10","route_accuracy"):
            def value(r):
                if metric == "route_accuracy":
                    return int(r["predicted"] == r["route"])
                return score(r["targets"],r["runs"][method]["top"])[metric]
            changes = {r["id"]: value(r)-value(old[r["id"]]) for r in rows
                       if r["targets"] or metric=="route_accuracy"}
            if changes:
                diff[metric] = dict(delta=round(mean(changes.values()), 6),
                                    improved=[k for k,v in changes.items() if v>0],
                                    regressed=[k for k,v in changes.items() if v<0])
        delta[group] = diff
    return dict(method=method, baseline=before.get("ranker_sha256"), groups=delta,
                axis="corpus" if compare_indexes else "ranker",
                previous_index=before["index"], previous_corpus=before["corpus_sha256"],
                previous_missing=before["missing"], previous_summary=before["summary"])


def check_recall(report, minimum):
    """Gate every selected cohort separately using unrounded per-question scores."""
    from math import fsum
    if not 0 <= minimum <= 1:
        raise ValueError("--min-recall5 must be between 0 and 1.")
    method = MODES[report["profile"]][-1]
    for group in report["summary"]:
        scores = [row["runs"][method]["recall5"] for row in report["cases"]
                  if row["split"] == group and row["targets"]]
        if not scores:
            raise ValueError("No ranked questions in " + group)
        actual = fsum(scores) / len(scores)
        if actual < minimum:
            raise ValueError(f"{group} {method} Recall@5 {actual:.6f} below {minimum:g}")


def check_coverage(report, minimum):
    """Missing reviews cannot silently improve the denominator."""
    if not 0 <= minimum <= 1:
        raise ValueError("--min-coverage must be between 0 and 1.")
    for group in report["summary"]:
        ranked = [r for r in report["cases"] if r["split"] == group and r["targets"]]
        if not ranked or any("review" not in row for row in ranked):
            raise ValueError("A complete passage review is required for " + group)
        full = sum(r["review"]["coverage"] == "full" for r in ranked)
        if full / len(ranked) < minimum:
            raise ValueError(f"{group} coverage {full}/{len(ranked)} below {minimum:g}")


def run(args):
    params = (args.profile, args.split, args.cross_encoder, args.suite)
    previous = evaluate(*params, args.previous_index) if args.previous_index else None
    packet = {} if args.export_passages else None
    report = evaluate(*params, args.index, packet=packet)
    if packet is not None:
        with args.export_passages.open("x", encoding="utf8") as file:
            json.dump(packet, file, ensure_ascii=False, indent=2)
    if previous:
        report["comparison"] = paired(previous, report, compare_indexes=True)
    if args.baseline:
        report["comparison"] = paired(json.loads(args.baseline.read_text("utf8")), report)
    if args.passage_review:
        attach_review(report, args.passage_review)
    if args.out:
        if previous:
            save(previous, args.out / "previous")
        save(report, args.out)
    print(json.dumps({k: v for k, v in report.items() if k != "cases"}, indent=2, ensure_ascii=False))
    if args.min_coverage is not None:
        check_coverage(report, args.min_coverage)
    if args.min_recall5 is not None:
        check_recall(report, args.min_recall5)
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
