import unittest
from unittest.mock import patch

from poe2_atlas import builds, service


class Advice(unittest.TestCase):
    def setUp(self):
        self.params = dict(question="Compare these supports", skill="Example",
                           weapon_set=1, replace_support="Old", support="New")
        self.profile = {"links":{"Example":[["1","gem",1,"Old@1"]]},
                        "demo":False, "saved":"synthetic", "warnings":[]}

    def call(self, **args):
        return service.call("advise", {**self.params, **args}, builds.DEMO)

    def test_external_and_demo(self):
        self.assertEqual(self.call(question="Цена на трейде")["trace"], [])
        self.assertEqual(self.call(question="а сюда?")["status"], "needs_context")
        self.assertEqual(self.call()["status"], "demo_only")

    def test_fail_closed(self):
        with patch.object(builds,"brief",return_value=self.profile), \
             patch.object(service.rag,"support_check") as check, \
             patch.object(service.engine,"simulate") as simulate:
            self.assertEqual(self.call(weapon_set=2)["status"], "disabled_or_ambiguous")
            self.assertEqual(self.call(max_steps=1)["status"], "step_limit")
            check.assert_not_called()
            for compatible, expected in [(None, "unknown_compatibility"), (False, "incompatible")]:
                check.return_value = {"compatible":compatible}
                self.assertEqual(self.call()["status"], expected)
            simulate.assert_not_called()
            check.side_effect = ValueError("untrusted data")
            self.assertEqual(self.call()["status"], "unavailable")

    def test_snapshot_and_warning_propagation(self):
        with patch.object(builds,"brief",return_value=self.profile), \
             patch.object(service.rag,"support_check",return_value={"compatible":True}), \
             patch.object(service.engine,"simulate",return_value={"warnings":["mismatch"]}):
            response = self.call()
            self.assertEqual(response["status"], "review_warnings")
            self.assertEqual([x["tool"] for x in response["trace"]], ["brief","support_check","simulate"])
            with patch.object(builds,"digest",side_effect=["a","b","b","c"]):
                self.assertEqual(self.call()["status"], "snapshot_changed")
