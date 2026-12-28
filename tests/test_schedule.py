import unittest
from pathlib import Path
from autoref.match.engine import Engine
from autoref.match.referee import load
from autoref.match.schedule import parse_start, summary, show_time, ZONES

class Schedule(unittest.TestCase):
    def setUp(self):
        self.start=parse_start("2026-12-15","17:00","UTC+9")
        self.now=self.start-600
        self.out=[]
        self.red=[101,102,103,104]
        self.blue=[201,202,203,204]
        self.plan=dict(start=self.start,tz="UTC+9",rules=[[5,"ban"],[10,"ff"]],full=True)
        self.config=load(Path(__file__).parent/"fixtures"/"match.json")
        self.config.update(schedule=self.plan,order="fixed")
        self.r=Engine(self.config,self.out.append,clock=lambda:self.now)
        self.r.setup()
        self.s=self.r.s

    def attend(self,delta,ids,stale=0):
        self.now=self.start+delta
        self.r.last_query=self.now-stale
        self.r.verify(dict(purpose="begin",rows={str(i):{"uid":i} for i in ids}))

    def test_zone(self):
        self.assertEqual(self.start,parse_start("2026-12-15","13:45","UTC+5:45"))
        self.assertEqual(self.start,parse_start("2026-12-14","22:00","UTC-10"))
        self.assertEqual(self.start,parse_start("2026-12-15","04:30","UTC-3:30"))
        self.assertEqual(show_time({**self.plan,"tz":"UTC+14"},130),"12-16 00:10")
        self.assertIn("17:10 判负",summary(self.plan))
        self.assertIn("UTC+8:45",ZONES)

    def test_early(self):
        self.attend(-1,self.red+self.blue)
        self.assertEqual(self.s["phase"],"lobby")
        self.attend(0,self.red+self.blue)
        self.assertEqual(self.s["phase"],"draft")

    def test_ban_and_arrival(self):
        self.attend(299,self.blue)
        self.assertEqual(self.s["lost_bans"],{})
        self.attend(300,self.blue)
        self.attend(301,self.blue)
        self.assertEqual(self.s["lost_bans"],{"red":1})
        self.attend(400,self.blue+self.red)
        self.assertEqual(self.s["phase"],"draft")
        self.assertEqual(self.s["turn"],"blue")
        self.assertEqual(self.s["step"],1)
        self.assertEqual(self.s["log"],[["red","ban",""]])

    def test_forfeit(self):
        self.attend(599,self.red+[201])
        self.assertEqual(self.s["phase"],"lobby")
        self.attend(600,self.red+[201])
        self.assertEqual(self.s["forfeit"],"blue")
        self.assertEqual(self.s["wins"]["red"],5)

    def test_single_step(self):
        self.plan["rules"]=[[5,"ff"]]
        self.attend(300,self.red)
        self.assertEqual(self.s["forfeit"],"blue")

    def test_no_show_both(self):
        self.attend(600,[])
        self.assertEqual(self.s["phase"],"paused")
        self.assertNotIn("forfeit",self.s)

    def test_need_fresh_evidence(self):
        self.attend(600,self.blue,3)
        self.assertNotIn("forfeit",self.s)
        self.attend(601,self.blue+self.red)
        self.assertEqual(self.s["phase"],"draft")

    def test_captains(self):
        self.plan["full"]=False
        self.attend(0,[101,201])
        self.assertEqual(self.s["phase"],"draft")

    def test_recheck_at_cutoff(self):
        self.now=self.start
        self.r.tick()
        self.assertEqual(self.out[-1],"!mp settings")
        self.r.snapshot=None
        self.now+=295
        self.r.tick()
        self.assertEqual(self.r.schedule_poll,self.start+300)
        self.r.snapshot=None
        self.now+=5
        self.r.tick()
        self.assertEqual(self.r.last_query,self.start+300)

    def test_qual_absence(self):
        c=load(Path(__file__).parent/"fixtures"/"qual.json")
        c["schedule"]={**self.plan,"rules":[[5,"absent"]]}
        self.r=Engine(c,self.out.append,clock=lambda:self.now)
        self.attend(300,self.red[:3])
        self.assertEqual(self.r.s["absent"],[104])
        self.assertEqual(self.r.s["phase"],"ready")
        self.assertNotIn("!mp start 5",self.out)

    def test_no_prior_penalty_on_early_room(self):
        self.now=self.start-1
        self.r.tick()
        self.assertNotIn("!mp settings",self.out)
        self.assertEqual(self.s["phase"],"lobby")
