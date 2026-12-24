import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from poe2_atlas import optimizer, showcase


class ShowcaseTests(unittest.TestCase):
    def test_isolated_export(self):
        with patch.object(showcase.lab.builds, "read_build", side_effect=AssertionError):
            data = showcase.sample()
        stats = data["stats"]
        self.assertFalse(stats["personal"])
        self.assertEqual(stats["report"]["index"]["site_version"], "synthetic")
        self.assertEqual(stats["recent"], [])
        self.assertNotIn(".xml", json.dumps(data).lower())
        path = data["traces"]["Winter's Bite"]["Herald of Ice"]["paths"][0]
        self.assertEqual([edge["to"] for edge in path], ["Freeze", "Shatter", "Herald of Ice"])
        self.assertNotIn("Impale", data["traces"]["Polcirkeln"])
        self.assertTrue(all(e["source"] == "Synthetic example" for e in path))
        self.assertTrue(data["traces"]["Winter's Bite"]["*"]["conflicts"])

    def test_inert_payload(self):
        with tempfile.TemporaryDirectory() as tmp:
            assets = Path(tmp)
            for name in ("app.js", "app.css"):
                (assets / name).write_text("", encoding="utf8")
            payload = {"question": "</script><script>alert(1)</script>"}
            page = showcase.render(payload, assets)
        self.assertEqual(page.count("<script"), 2)
        self.assertEqual(json.loads(page.split('type="application/json">')[1].split("</script>")[0]), payload)

    def test_frontier_filter_matches_recomputation(self):
        demo = showcase.lab.demo_frontier()
        self.assertEqual(demo["combinations"] - demo["checked"], 4)
        for money in (0, 1, 2):
            for points in range(4):
                for gold in (0, 100, 200):
                    for life in range(1200, 1601, 100):
                        def feasible(p):
                            return (p["chaos"] <= money and p["points"] <= points
                                    and p["gold"] <= gold and p["life"] >= life)
                        self.assertEqual(list(filter(feasible, demo["frontier"])),
                                         optimizer.frontier(list(filter(feasible, demo["scenarios"]))))
