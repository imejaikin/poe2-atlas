import copy
import json
from pathlib import Path
import unittest
from unittest.mock import patch
from subprocess import CompletedProcess, TimeoutExpired
from poe2_atlas import agent, beta, builds, character, decisions, planner, service


def evaluate():
    rows = [s.split("\t") for s in Path(__file__).with_name("agent_holdout.tsv").read_text("utf8").splitlines()]
    result = {}
    audit = character.example()["audit"]
    for mode in ("original", "rules", "nearest"):
        hits = rejections = rejected = 0
        for expected,q in rows:
            topic = decisions.diagnose(audit,q)["topic"] if mode=="original" else agent.route(
                q, agent.NEAREST if mode=="nearest" else None)[0]
            hits += topic==expected
            rejected += topic=="unknown"
            rejections += topic==expected=="unknown"
        result[mode] = dict(correct=hits,total=len(rows),abstained=rejected,justified=rejections)
    return result


class Agent(unittest.TestCase):
    def test_comparison(self):
        report = evaluate()
        self.assertGreaterEqual(report["nearest"]["correct"],report["rules"]["correct"])
        self.assertEqual(report["nearest"]["abstained"],report["nearest"]["justified"])

    def test_evidence(self):
        audit = character.example()["audit"]
        result = service.call("checked_answer", {"question":"resistances"},builds.DEMO)
        self.assertEqual([s["action"] for s in result["trace"]],["plan","inspect","verify"])
        self.assertEqual([s["value"] for s in result["claims"] if "value" in s],[75,75,61,28])
        self.assertTrue(agent.verify(audit,"resistance", result["claims"]))
        for key,bad in [("value",29),("quote","29%"),("ref","readings.Spirit"),("note","forged")]:
            altered = copy.deepcopy(result["claims"])
            altered[-1][key] = bad
            self.assertFalse(agent.verify(audit,"resistance",altered))
        args = {"question":"resistances","citations":[result["claims"][-1]]}
        self.assertEqual(service.call("checked_answer",args,builds.DEMO)["checked_citations"],1)
        args["citations"][0]["value"] = 29
        failed = service.call("checked_answer",args,builds.DEMO)
        self.assertEqual(failed["status"],"unverified")
        self.assertNotIn("claims",failed)
        audit["readings"]["LightningResist"] = 65
        self.assertFalse(agent.verify(audit,"resistance",list(agent.source_rows(audit,"resistance"))))

    def test_providers_and_limits(self):
        def run(q="what thing",**kwargs):
            return agent.answer(q,builds.DEMO,**kwargs)
        self.assertEqual(run(planner=lambda q:{"topic":"sets","url":"unsafe"})["status"],"planner_error")
        self.assertEqual(run("Boss damage?")["next"],"upgrade_plan")
        for market in ("buy my spirit ring", "сколько стоят боты", "сколько стоит дух", "сколько яблок"):
            self.assertEqual(run(market)["status"],"insufficient")
        self.assertEqual(run("boss or clear")["status"],"insufficient")
        self.assertEqual(run("как не умирать в пачках?")["topic"],"defence")
        self.assertEqual(run("I keep dying to bosses")["topic"],"defence")
        self.assertEqual(run("мне нужна помощь с поддержкой аккаунта")["status"],"insufficient")
        for b in (agent.Budget(steps=2),agent.Budget(units=6)):
            self.assertEqual(run("spirit",budget=b)["status"],"budget")
        self.assertEqual(run("spirit",clock=iter([0,0,9,10]).__next__)["status"],"budget")
        with self.assertRaises(ValueError):
            service.call("checked_answer",{"question":"spirit","url":"remote"},builds.DEMO)
        with patch.object(character,"inspect",return_value=dict(character.example()["audit"],signature="old")), \
                patch.object(builds,"digest",return_value="new"):
            self.assertEqual(agent.answer("spirit", Path("test.xml"))["status"],"stale")

    def test_local_adapter(self):
        provider = planner.Ollama("local:1")
        with patch("subprocess.run",return_value=CompletedProcess([],0,json.dumps(
                dict(done=True,eval_count=6,response=json.dumps({"topic":"spirit"}))))) as call:
            row = agent.answer("where is my aura",builds.DEMO,planner=provider)
            self.assertEqual(row["topic"],"spirit")
            self.assertNotIn("SpiritUnreserved",call.call_args.kwargs["input"].decode())
        with patch("subprocess.run",side_effect=TimeoutExpired("test", 1)):
            self.assertEqual(agent.answer("why",builds.DEMO,planner=provider)["status"],"planner_error")

    def test_beta(self):
        cases = agent.demo_cases()
        for case in cases.values():
            self.assertEqual(agent.route(case["questions"][1],agent.NEAREST)[0],case["topic"])
        self.assertIsNone(beta.aggregate([])["numeric"]["rate"])
        packet = dict(participant="a"*32,version=1,days=9,returned=True,votes=[
            dict(task=k,receipt=cases[k]["receipt"],useful=True,day=7,ms=1200) for k in ("market","spirit")])
        reviews = [dict(participant="a"*32,reviewer="b"*32,task=v["task"],receipt=v["receipt"],correct=True,
                        numeric={} if i==0 else {"readings.Spirit":True,"readings.SpiritUnreserved":True})
                   for i,v in enumerate(packet["votes"])]
        r = beta.aggregate([packet,packet],reviews)
        self.assertEqual((r["decisions"],r["reviewed"],r["day7_observed"]["count"]),(2,2,1))
        self.assertEqual(r["justified_refusals"]["total"],1)
        self.assertEqual(r["numeric"]["count"],2)
        for changes in (dict(reviewer="a"*32),dict(receipt="wrong"),dict(numeric={})):
            with self.assertRaises(ValueError):
                beta.aggregate([packet],[dict(reviews[1],**changes)])
        with self.assertRaises(ValueError):
            beta.aggregate([dict(packet,xml="private")])
        self.assertIsNone(beta.aggregate([packet])["numeric"]["rate"])


if __name__=="__main__":
    print(json.dumps(evaluate(),indent=2))
