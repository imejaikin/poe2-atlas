import json
from unittest import TestCase
from unittest.mock import patch

from poe2_atlas import exchange

ESSENCE = "Greater Essence of the Body"
FEED = dict(core=dict(primary="divine", rates=dict(chaos=25, exalted=250)),
            items=[dict(id="body", category="Essences", name=ESSENCE)],
            lines=[dict(id="body", primaryValue=.02, volumePrimaryValue=500)])


class Exchange(TestCase):
    def setUp(self):
        for name, value in [("_cache", {}), ("_retry", 0)]:
            p = patch.object(exchange, name, value)
            p.start()
            self.addCleanup(p.stop)

    def test_rates_cache_and_league(self):
        with patch.object(exchange, "_fetch", return_value=(200, {}, json.dumps(FEED))) as fetch:
            first = exchange.snapshot("A")
            self.assertEqual(first["chaos_per_unit"], dict(divine=25, chaos=1, exalted=.1))
            self.assertEqual(first["essences"][ESSENCE], .5)
            self.assertEqual(first, exchange.snapshot("A"))
            self.assertEqual(exchange.snapshot("B")["league"], "B")
            self.assertEqual(fetch.call_count, 2)
            with self.assertRaises(ValueError):
                exchange.snapshot("A&league=B")

    def test_revalidate(self):
        with patch.object(exchange, "_fetch", side_effect=[
                (200, {"ETag":"test"}, json.dumps(FEED)), (304, {}, b""), OSError()
        ]) as fetch, patch.object(exchange.time, "time", side_effect=[100, 2000, 4000]):
            exchange.snapshot("A")
            self.assertEqual(exchange.snapshot("A")["status"],"ok")
            fetch.assert_called_with("A","test")
            self.assertEqual(exchange.snapshot("A")["status"],"unavailable")

    def test_reject_stale_or_missing(self):
        for response in [(200, {"Age":"4000"}, json.dumps(FEED)), (429, {}, b""),
                         (200, {}, b"{}"), (200, {}, json.dumps(dict(FEED, lines=[])))]:
            with patch.object(exchange, "_fetch", return_value=response), patch.object(exchange, "_cache", {}), patch.object(exchange, "_retry", 0):
                self.assertNotIn("essences", exchange.snapshot("A"))
