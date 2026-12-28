import json
from pathlib import Path
from unittest import TestCase
from autoref.match.engine import Engine
from autoref.match.referee import load

class MakeUpTests(TestCase):
    def setUp(self):
        self.now=1000
        self.out=[]
        c=load(Path(__file__).parent/"fixtures"/"qual.json")
        c.update(size=2,teams={"players":[101,102]},maps={"NM1":"123"},clear_seconds=20,solo_seconds=40)
        c["options"]={"auto_abort":True}
        self.c=c
        self.r=Engine(c,self.out.append,clock=lambda:self.now)
        self.s=self.r.s
        self.r.begin()
        self.ready([101,102])
        self.r.system("The match has started!")

    def ready(self,ids,ready=True):
        rows={"p"+str(uid):dict(uid=uid,ez=False,ready=ready) for uid in ids}
        a=dict(rows=rows,purpose="start",id="123",mode="teammode:headtohead,wincondition:scorev2",mods={"NF"})
        self.r.verify(a)

    def score(self,uid,value):
        self.r.system(f"p{uid} finished playing (Score: {value}, PASSED).")

    def settle(self):
        self.r.system("The match has finished!")
        self.now+=11
        self.r.tick()

    def disconnect(self):
        self.r.system("p101 left the game.")
        self.r.system("p101 left the game.")
        self.score(102,99)
        self.settle()
        self.assertEqual(len(self.s["queue"]),1)
        self.assertNotIn("!mp abort",self.out)

    def test_restore_and_merge(self):
        self.disconnect()
        self.s=json.loads(json.dumps(self.s))
        self.r=Engine(self.c,self.out.append,self.s,lambda:self.now)
        self.ready([101,102])
        self.assertEqual(self.s["phase"],"ready")
        self.ready([102])
        self.assertEqual(self.s["phase"],"ready")
        self.ready([])
        self.assertIn("!mp invite #101",self.out)
        self.ready([101])
        self.assertEqual(self.s["phase"],"starting")
        self.r.system("The match has started!")
        self.score(101,78)
        self.settle()
        self.r.system("The match has finished!")
        self.assertEqual(self.s["phase"],"done")
        self.assertEqual(len(self.s["results"]),1)
        a=self.s["results"][0]
        self.assertEqual(a["totals"]["players"],177)
        self.assertEqual([(v["uid"],v["raw"]) for v in a["players"]],[(102,99),(101,78)])
        self.assertFalse(self.s["queue"])
        self.assertTrue(all(msg.isascii() for msg in self.out),self.out)

    def test_clear_timeout(self):
        self.disconnect()
        self.now+=20
        self.r.tick()
        self.assertEqual(self.s["phase"],"paused")
        self.assertTrue(self.s["call"])
        self.assertFalse(any("kick" in x and x.startswith("!") for x in self.out))

    def test_solo_timeout(self):
        self.disconnect()
        self.ready([101],False)
        self.assertEqual(self.r.remaining(),40)
        self.now+=41
        self.r.tick()
        self.assertEqual(self.s["phase"],"paused")
        self.assertEqual(len(self.s["queue"]),1)

    def test_2_players_disconnect(self):
        for i in (101,102):
            self.r.system(f"p{i} left the game.")
        self.settle()
        self.assertEqual(len(self.s["queue"]),2)
        for i in (101,102):
            self.ready([i])
            self.r.system("The match has started!")
            self.score(i,100)
            self.settle()
        self.assertEqual(self.s["results"][0]["totals"]["players"],200)
        self.assertEqual(self.s["phase"],"done")

    def test_late_score(self):
        self.r.system("p101 left the game.")
        self.score(102,98)
        self.r.system("The match has finished!")
        self.score(101,0)
        self.now+=11
        self.r.tick()
        self.assertEqual(self.s["phase"],"done")
        self.assertFalse(self.s["queue"])

    def test_late_disconnect(self):
        self.score(102,9)
        self.r.system("The match has finished!")
        self.r.system("p101 left the game.")
        self.now+=11
        self.r.tick()
        self.assertEqual(self.s["makeup"]["uid"],101)

    def test_failed_zero_without_disconnect(self):
        self.r.system("p101 finished playing (Score: 0, FAILED).")
        self.score(102,90)
        self.settle()
        self.assertEqual(self.s["phase"],"done")
        self.assertFalse(self.s["queue"])

    def test_failed_zero_after_disconnect(self):
        self.r.system("p101 left the game.")
        self.r.system("p101 finished playing (Score: 0, FAILED).")
        self.score(102,90)
        self.settle()
        self.assertEqual(self.s["makeup"]["uid"],101)

    def test_missing_only(self):
        self.score(101,95)
        self.settle()
        self.assertTrue(self.s["call"])
        self.assertFalse(self.s["queue"])
        self.r.release()
        self.assertTrue(self.r.enqueue_missing(True))
        self.assertEqual(self.s["makeup"]["uid"],102)

    def test_no_whole_room_rematch(self):
        self.r.system("p101 left the game.")
        self.score(102,98)
        self.r.system("The match has finished!")
        self.r.player("p101","!rematch")
        self.assertEqual(self.s["phase"],"settle")

    def test_joins_after_ready(self):
        self.disconnect()
        self.ready([101])
        self.r.system("other joined in slot 2.")
        self.assertEqual(self.s["phase"],"paused")
        self.assertIn("!mp aborttimer",self.out)

    def test_drop_again(self):
        self.disconnect()
        self.ready([101])
        self.r.system("The match has started!")
        self.r.system("p101 left the game.")
        self.settle()
        self.assertEqual(self.s["phase"],"review")
        self.assertTrue(self.s["call"])
        self.assertEqual(len(self.s["queue"]),1)
