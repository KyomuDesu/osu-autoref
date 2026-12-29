from unittest import TestCase
from pathlib import Path
from autoref.match.engine import Engine, fm_valid
from autoref.match.referee import load
from autoref.desk.guide import build_rooms

class BetaNine(TestCase):
    def setUp(self):
        self.out=[]
        self.now=200
        self.c=load(Path(__file__).parent/"fixtures"/'match.json')
        self.c.update(order="fixed",draft="protectA protectB banA banB pickA pickB")
        self.r=Engine(self.c,self.out.append,clock=lambda:self.now)
        self.s=self.r.s
        self.r.names={"a":101,"b":201}

    def test_rooms(self):
        rooms=build_rooms("A4 C12","EX4")
        self.assertEqual(rooms[:4],["A1","A2","A3","A4"])
        self.assertEqual(rooms[-5:],["C12","EX1","EX2","EX3","EX4"])

    def test_tech(self):
        self.r.begin()
        self.now+=8
        left=self.r.remaining()
        self.r.tech()
        self.now+=1200
        self.r.tick()
        self.r.system("Countdown finished")
        self.assertEqual(self.s["phase"],"paused")
        self.assertEqual(self.s["counts"],{})
        self.r.tech()
        self.assertEqual(self.r.remaining(),left)
        self.assertEqual(self.s["phase"],"draft")

    def test_both_late(self):
        self.r.plan=dict(start=200,tz="UTC+9",rules=[[5,"both"]],full=True)
        self.now=self.r.last_query=500
        self.r.attendance({k:dict(uid=k) for k in self.r.teams["blue"]})
        self.r.begin()
        self.assertEqual(self.s["turn"],"blue")
        self.r.player("b","HD1")
        self.assertEqual(self.s["turn"],"blue")
        self.assertEqual(self.s["log"],[["red","protect",""],["blue","protect","HD1"],["red","ban",""]])

    def test_skip_rejected(self):
        self.r.opt["protect_expire"]="skip"
        self.r.begin()
        self.r.player("a","skip")
        self.assertEqual(self.s["step"],0)
        self.now+=90
        self.r.tick()
        self.assertEqual(self.s["step"],1)

    def test_quota(self):
        def ok(*mods,n=2,ez=True):
            return fm_valid([dict(metadata=m) for m in mods],dict(fm_min=n,ez_as_hd=ez))
        self.assertFalse(ok("NF"))
        self.assertTrue(ok("HD"))
        self.assertTrue(ok("EZ"))
        self.assertTrue(ok("EZ HD","HR"))
        self.assertFalse(ok("Easy Hidden","HR",ez=False))
        self.assertTrue(ok("Hidden","HDHR","NoFail"))
        self.assertFalse(ok("HDHR","NM","NM"))
        self.assertTrue(ok("HD","HR","NF","NM"))
        self.assertFalse(ok("HD","HR","NF","NM",n=3))
        self.assertTrue(ok("HD","HR","EZ","NM",n=3))

    def test_ready_ref(self):
        self.r.select("NM1")
        self.r.expire()
        self.r.verify(dict(purpose="start",rows={},mods=set()))
        self.assertFalse(self.s.get("call"))
        self.assertTrue(self.s["ready_issue"])
        self.assertEqual(self.s["phase"],"ready")
        self.assertNotIn("!mp start 5",self.out)

    def test_default_pause_and_own_history(self):
        self.r.begin()
        self.assertEqual(self.r.opt["pause_count"],2)
        self.assertEqual(self.r.opt["pause_seconds"],120)
        self.s.update(action="pick",log=[["blue","pick","HD1"]])
        self.r.opt.update(global_pick=True,pick_limit=1)
        self.assertIn("HD2",self.r.legal())
        self.s["log"].append(["red","pick","HD2"])
        self.assertNotIn("HD3",self.r.legal())

