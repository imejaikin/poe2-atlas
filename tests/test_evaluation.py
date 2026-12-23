import json
import sqlite3
from contextlib import closing
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from poe2_atlas import evaluation as ev, retrieval, routing


class Evaluation(unittest.TestCase):
    def test_fast_search_is_available_over_mcp(self):
        ev.service.validate(ev.service.TOOLS["rag"]["inputSchema"],
                            {"query": "mana", "mode": "lexical_guided"})
        with self.assertRaises(ValueError):
            ev.service.call("rag", {"query": "mana", "mode": "debug"})

    def test_metrics_deduplicate_pages_and_keep_partial_recall(self):
        metrics = ev.score(["B", "C"], ["A", "A", "B"])
        self.assertEqual(metrics, {"hit1": 0, "recall5": .5, "mrr10": .5})
        self.assertEqual(ev.score(["B"], [])["recall5"], 0)
        self.assertEqual(ev.score(["A"], list("1234567890A"))["mrr10"], 0)
        self.assertEqual(ev.score(["A"], list("123456789A"))["mrr10"], .1)

    def test_benchmark_hygiene(self):
        items = ev.cases()
        self.assertGreaterEqual(len(items), 80)
        for case in items:
            self.assertNotRegex(case["question"], r"https?://|@|[\\/]|#\d{4}|(?i:steam|account|password)")
        with tempfile.TemporaryDirectory() as tmp:
            file = Path(tmp)/"bad.tsv"
            data = ev.QUESTIONS.read_text("utf8")
            file.write_text(data.replace("dev\tbrotherhood", "test\tbrotherhood", 1), "utf8")
            with self.assertRaisesRegex(ValueError, "family"):
                ev.cases(file)
            file.write_text(data + data.splitlines()[1] + "\n", "utf8")
            with self.assertRaisesRegex(ValueError, "Duplicate"):
                ev.cases(file)

    def test_sample_is_offline_and_does_not_load_model(self):
        with patch("socket.socket.connect", side_effect=AssertionError("network")), \
                patch.object(retrieval, "scores", side_effect=AssertionError("vectors")):
            report = ev.evaluate()
        self.assertEqual(report["missing"], [])
        self.assertEqual(report["summary"]["diagnostic"]["questions"], 4)
        self.assertEqual(report["summary"]["diagnostic"]["methods"]["lexical_guided"]["hit1"], 1)
        self.assertNotIn("dense", report["warmup_ms"])
        self.assertFalse(any(c["runs"] for c in report["cases"] if not c["targets"]))
        self.assertTrue(all(not s["unsafe_routes"] for s in report["summary"].values()))

    def test_fixture_explicit_filter_and_direction(self):
        with ev.corpus("sample") as db:
            for question, expected in [
                ("кольцо которое конвертирует молнию в холод", "Call of the Brotherhood"),
                ("ring converting cold to lightning", "Whisper of the Brotherhood"),
            ]:
                first = retrieval.search(question, index=db, mode="lexical_guided")["hits"][0]
                self.assertEqual(first["name"], expected)
            result = retrieval.search("кинжал вытаскивает прокол", kind="mechanic",
                                      index=db, mode="lexical_guided")
            self.assertEqual(result["hits"][0]["kind"], "mechanic")
            with self.assertRaises(ValueError):
                retrieval.search("x", index=db, mode="invalid")

    def test_query_context_is_not_a_slot_request(self):
        self.assertIsNone(routing.hints("С этим кольцом что по Whirling Blades?")[0])
        self.assertIsNone(routing.conversion("Cold and lightning damage"))
        self.assertIsNone(routing.conversion("convert to lightning from cold"))
        self.assertEqual(routing.route("сколько стоят перчатки на трейде?"), "external")
        self.assertEqual(routing.route("а сюда?"), "clarify")

    def test_patch_cutoff_uses_the_underlying_page(self):
        with ev.corpus("sample") as db:
            def search(date):
                return retrieval.search("Eclipse", index=db, mode="lexical_guided", since=date)
            with self.assertRaises(ValueError):
                search("2026-12-24")
            self.assertFalse(search("2026-12-23T21:00:00Z")["hits"])
            with closing(sqlite3.connect(db)) as conn:
                conn.execute("INSERT INTO source VALUES ('us','sample','2026-12-24T00:00:00+03:00','x')")
                conn.commit()
            self.assertTrue(search("2026-12-23T21:00:00Z")["hits"])
            stale = search("2026-12-23T21:00:01Z")
            self.assertFalse(stale["hits"])
            self.assertFalse(stale["checks"])
            self.assertEqual(stale["freshness"]["status"], "insufficient_evidence")

    def test_no_silent_download_or_fallback(self):
        from poe2_atlas import rerank
        with self.assertRaisesRegex(ValueError, "profile local"):
            ev.evaluate(cross_encoder=True)
        with tempfile.TemporaryDirectory() as work:
            candidate = Path(work)/"model.onnx"
            self.assertFalse(rerank.verified(candidate, "invalid"))
            candidate.write_bytes(b"fake")
            self.assertFalse(rerank.verified(candidate, "invalid"))
        with patch.object(rerank, "runtime", side_effect=AssertionError("model")):
            self.assertEqual(rerank.reorder("empty", []), [])

    def test_longest_mentions_and_explicit_kind(self):
        with ev.corpus("sample") as db:
            hits = retrieval.search("Liquid Envy или Diluted Liquid Guilt?", index=db,
                                    mode="lexical_guided", limit=2)["hits"]
            self.assertEqual({h["name"] for h in hits}, {"Liquid Envy", "Diluted Liquid Guilt"})
            filtered = retrieval.search("Liquid Envy и Spirit", kind="mechanic", index=db,
                                        mode="lexical_guided")["hits"]
            self.assertTrue(filtered)
            self.assertTrue(all(h["kind"] == "mechanic" for h in filtered))

    def test_export_is_safe_and_diagnostics_are_separate(self):
        report = ev.evaluate(split="diagnostic")
        self.assertEqual(list(report["summary"]), ["diagnostic"])
        attack = "</script><script>alert(1)</script>"
        report["cases"][0]["question"] = attack
        with tempfile.TemporaryDirectory() as tmp:
            ev.save(report, Path(tmp))
            html = (Path(tmp)/"index.html").read_text("utf8")
            self.assertNotIn(attack, html)
            self.assertEqual(json.loads((Path(tmp)/"report.json").read_text("utf8")), report)
            self.assertNotIn("__REPORT__", html)
