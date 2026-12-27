from unittest import TestCase
from pathlib import Path
from engine import Engine
from referee import load
import json

class QualifierTests(TestCase):
    def setUp(self):
        c=load(Path(__file__).with_name("qual.json"))
        c.update(maps={"NM1":"11","NM2":"12","NM3":"13","NM4":"14"},teams={"players":[1,2]},size=2,walkins=True,lang="zh")
        self.out=[]
        self.r=Engine(c,self.out.append,clock=lambda:100)
        self.s=self.r.s
        self.r.setup()
    def settings(self,ids,purpose="start",ready=True):
        self.r.snapshot=None
        rows={"p"+str(i):dict(uid=i,display="P"+str(i),ready=ready,ez=False) for i in ids}
        self.r.verify(dict(purpose=purpose,id=self.r.pool.get(self.s["key"]),mods={"NF"},mode="teammode:headtohead,wincondition:scorev2",rows=rows))
    def play(self,ids,join=None,remove=None):
        if self.s["phase"]!="starting":self.settings(ids)
        self.assertEqual(self.s["phase"],"starting")
        self.r.system("The match has started!")
        if join:
            self.r.system(f"P{join} joined in slot 3.")
            self.settings(ids+[join],"arrival")
        if remove:self.r.edit_roster("remove",str(remove))
        for i in ids:self.r.system(f"P{i} finished playing (Score: 100, PASSED).")
        self.r.system("The match has finished!")
    def test_walkin_before_third(self):
        self.assertIn("!mp set 0 3 16",self.out)
        self.r.begin()
        self.play([1,2])
        self.play([1,2])
        self.play([1,2,3])
        self.assertEqual(self.s["key"],"NM4")
        self.assertEqual([j["index"] for j in self.s["queue"]],[0,1])
        self.play([1,2,3])
        self.settings([1,2,3])
        self.assertNotEqual(self.s["phase"],"starting")
        self.play([3])
        self.play([3])
        self.assertEqual(self.s["phase"],"done")
        self.assertEqual([v["totals"]["players"] for v in self.s["results"]],[300]*4)
    def test_last_join(self):
        self.r.begin()
        for _ in range(3):self.play([1,2])
        self.play([1,2],join=3)
        self.assertEqual([j["index"] for j in self.s["queue"]],[0,1,2,3])
        for _ in range(4):self.play([3])
        self.assertEqual(self.s["phase"],"done")
    def test_remove_playing(self):
        self.r.begin()
        self.play([1,2],remove=2)
        self.assertEqual(len(self.s["results"][0]["players"]),2)
        self.play([1])
        self.assertEqual(self.r.active_players(),[1])
        self.assertFalse(self.s["queue"])
    def test_short_and_return(self):
        self.r.short_start()
        self.settings([1],"short",False)
        self.settings([1],"short",False)
        self.assertEqual(self.s["phase"],"starting")
        self.play([1])
        self.play([1])
        self.play([1,2])
        self.assertEqual([j["uid"] for j in self.s["queue"]],[2,2])
    def test_empty(self):
        self.r.short_start()
        self.settings([],"short")
        self.assertNotIn("!mp start 5",self.out)
        self.assertEqual(self.s["phase"],"lobby")
    def test_reconnect(self):
        self.r.begin()
        self.play([1,2])
        self.play([1,2])
        self.r=Engine(self.r.c,self.out.append,json.loads(json.dumps(self.s)))
        self.s=self.r.s
        self.r.manual(True)
        self.r.align_progress(3,[["2"]])
        self.r.manual(False)
        self.assertEqual(self.s["key"],"NM4")
        self.play([1,2])
        self.assertEqual(self.s["makeup"]["index"],2)
        self.play([2])
        self.assertEqual(len(self.s["results"]),4)
        self.assertEqual(self.s["phase"],"done")
    def test_second_pass(self):
        self.r.c["passes"]=2
        self.r.begin()
        for _ in range(5):self.play([1,2])
        self.play([1,2,3])
        self.assertEqual([v["index"] for v in self.s["queue"]],[0,1,2,3,4])


    def test_full_room(self):
        ids=list(range(1,17))
        self.settings(ids,"begin")
        self.play(ids)
        self.assertEqual(len(self.s["results"][0]["players"]),16)
    def test_closed_roster(self):
        self.s["walkins"]=False
        self.r.begin()
        self.settings([1,2,3])
        self.assertEqual(self.s["phase"],"ready")
        self.assertNotIn(3,self.r.active_players())
    def test_takeover_interrupts_force(self):
        self.r.short_start()
        self.r.manual(True)
        self.settings([1],"short")
        self.assertFalse(self.r.force_until)
        self.assertNotIn("!mp start 5",self.out)
    def test_alignment_no_fake_results(self):
        self.r.manual(True)
        self.r.align_progress(4,[[],[],["2"],[]])
        self.r.manual(False)
        self.assertEqual(self.s["makeup"]["index"],2)
        self.play([2])
        self.assertEqual(self.s["phase"],"done")
        self.assertIsNone(self.s["results"][2]["totals"]["players"])
        self.assertEqual(self.s["results"][2]["players"][0]["value"],100)
    def test_join_response_after_finish(self):
        self.r.begin()
        for _ in range(3):self.play([1,2])
        self.settings([1,2])
        self.r.system("The match has started!")
        self.r.system("P3 joined in slot 3.")
        for i in [1,2]:self.r.system(f"P{i} finished playing (Score: 100, PASSED).")
        self.r.system("The match has finished!")
        self.assertEqual(self.s["phase"],"settle")
        self.settings([1,2,3],"arrival")
        self.assertEqual(len(self.s["queue"]),4)
        self.assertEqual(self.s["makeup"]["uid"],3)
    def test_remove_queued(self):
        self.r.begin()
        self.play([1,2])
        self.play([1,2,3])
        self.assertEqual(len(self.s["queue"]),1)
        self.r.edit_roster("remove","3")
        self.assertEqual(self.s["queue"],[])
        self.assertEqual(self.s["results"][0]["pending"],[])
