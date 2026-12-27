"""Offline release gates for diagnosis, independent route checks and recovery."""
import os
from pathlib import Path
import random
import sqlite3
import tempfile
from unittest import TestCase, skipUnless
from unittest.mock import patch

from poe2_atlas import builds, decisions, engine, recovery, service, settings, upgrades
from tests.test_upgrades import REQUEST, SAVE, worker
from tests.test_journal import ARGS


class Decisions(TestCase):
    def test_questions(self):
        for question,topic in [("Почему не хватает духа?", "spirit"), ("Boss damage?", "boss"),
                               ("Что с гемами?", "supports"), ("weapon sets", "sets"),
                               ("Какая цена на рынке?", "unknown"), ("boss or clear?", "unknown")]:
            result=service.call("build_audit",dict(question=question),builds.DEMO)
            d=result["diagnosis"]
            self.assertEqual(d["topic"],topic)
            self.assertEqual(d["evidence"],result["topics"].get(topic,[]))
            if topic in ("unknown","spirit"):
                self.assertEqual(d["status"],"insufficient")
        findings=[dict(code=k) for k in ("category","duplicate","spirit","weapon")]
        self.assertEqual(decisions.diagnose(dict(findings=findings),"spirit")["evidence"],[2,1])
        self.assertEqual(decisions.diagnose(dict(findings=findings),"sets")["evidence"],[3,1])

    @patch.object(engine,"calculate",worker)
    def test_actual_steps_and_replay(self):
        p=service.call("upgrade_plan",REQUEST,SAVE)
        for goal,d in p["answers"].items():
            self.assertEqual(d["steps"],[0])
            self.assertEqual(d["remaining_chaos"],0)
            self.assertEqual(d["remaining_gold"],0)
            self.assertEqual(len(d["claims"]),2 if goal=="defence" else 1)
            request=dict(REQUEST,snapshot=p["snapshot"],claims=d["claims"])
            self.assertTrue(service.call("verify_claims",request,SAVE)["passed"])
        self.assertRaises(ValueError,service.call,"upgrade_plan",dict(REQUEST,snapshot="other"),SAVE)
        p=service.call("upgrade_plan",dict(REQUEST,budget=0),SAVE)
        self.assertFalse(p["answers"]["boss"]["claims"])

    @patch.dict(os.environ,ATLAS_ROUTE_CHECKER=str(Path("not-a-solver").resolve()))
    def test_unavailable_or_disagreeing_solver(self):
        states={"0":dict(cost=0,gold=0,blocked=[],clear=dict(values=dict(Life=1,TotalDPS=1)),boss=dict(values=dict(Life=1,TotalDPS=1)))}
        args=(states,[dict(cost=1,gold=1)],[dict(path=[0],budget=1)],100,0,"TotalDPS","Life")
        self.assertRaisesRegex(ValueError,"unavailable",decisions.crosscheck,*args)
        with patch("subprocess.run") as run:
            run.return_value.stdout=b"[]"
            self.assertRaisesRegex(ValueError,"disagreed",decisions.crosscheck,*args)

    @skipUnless(os.environ.get("ATLAS_ROUTE_CHECKER"),"opt in to the Rust solver")
    def test_python_vs_rust(self):
        rng=random.Random(310)
        for n in range(1,5):
            for _ in range(12):
                entries=[dict(cost=rng.randrange(5),gold=rng.randrange(3)) for _ in range(n)]
                states={}
                for mask in range(1<<n):
                    picked=[c for i,c in enumerate(entries) if mask & (1<<i)]
                    def lane():
                        return dict(values=dict(TotalDPS=rng.randrange(4),Life=rng.randrange(3)))
                    states[str(mask)]=dict(cost=sum(c["cost"] for c in picked),gold=sum(c["gold"] for c in picked),
                                           blocked=rng.randrange(4)==0,clear=lane(),boss=lane())
                cap,gold=rng.randrange(9),rng.randrange(6)
                paths,_=upgrades.routes(states,n,cap,gold,"TotalDPS","Life")
                self.assertEqual(decisions.crosscheck(states,entries,paths,cap,gold,"TotalDPS","Life"),"matched")


class Recovery(TestCase):
    def test_private_copy(self):
        home=Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch.object(settings,"HOME",home))
        save=home/"save.xml"
        save.write_bytes(builds.DEMO.read_bytes())
        service.call("loot_batch",ARGS,save,save_history=True)
        backup=home/"private.sqlite"
        counts=recovery.copy_journal(backup)
        self.assertEqual(counts["items"],1)
        self.assertRaises(ValueError,recovery.copy_journal,backup)
        self.assertRaises(ValueError,recovery.copy_journal,backup,restore=True)
        with patch.object(settings,"HOME",home/"isolated"):
            self.assertEqual(recovery.copy_journal(backup,restore=True)["events"],counts["events"])
            self.assertEqual(service.call("loot_history",dict(league=ARGS["league"]))["total"],1)
        db=sqlite3.connect(backup)
        db.execute("CREATE TRIGGER unexpected AFTER INSERT ON items BEGIN SELECT 1; END")
        db.close()
        with patch.object(settings,"HOME",home/"invalid"):
            self.assertRaises(ValueError,recovery.copy_journal,backup,restore=True)
            self.assertFalse((settings.HOME/"loot-journal.sqlite").exists())
