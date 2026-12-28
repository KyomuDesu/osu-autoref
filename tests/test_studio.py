from unittest import TestCase
from unittest.mock import patch
from pathlib import Path
from autoref.match.engine import Engine
from autoref.match.referee import load
from studio import expand

class Studio(TestCase):
    def setUp(self):
        self.out=[]
        self.now=100
        c=load(Path(__file__).parent/"fixtures"/"match.json")
        c.update(labels={"red":"murorachi","blue":"Harunari"},teams={"red":[101],"blue":[201]},size=1,ts=1,bo=13,
                 order="fixed",ban_first="blue",pick_first="blue",draft=expand(["ban","ban"]+["pick"]*6,"ABAB"),lang="en")
        self.r=r=Engine(c,self.out.append,clock=lambda:self.now)
        self.s=r.s
        r.names={"a":101,"b":201}

    def test_announcements(self):
        r=self.r
        r.begin()
        base="murorachi | 0 - 0 | Harunari // BO13"
        index=self.out.index(base)
        self.assertTrue(self.out[index+1].startswith("Available maps: nm1,"))
        r.player("a","nm1")
        r.player("b","play nm1")
        self.assertFalse(self.s["used"])
        r.player("b","Nm1")
        self.assertIn("Waiting for murorachi's Ban...",self.out)
        for t in "aba": r.player(t,r.legal()[0])
        self.assertIn("Waiting for Harunari's Pick...",self.out)
        self.s.update(wins={"red":6,"blue":6},step=16)
        r.advance()
        self.assertIn("murorachi | 6 - 6 | Harunari // BO13",self.out)
        self.assertIn("We're going to Tiebreaker!",self.out)
        self.s["wins"]["red"]=7
        r.advance()
        self.assertEqual(self.out[-5:-2],["murorachi | 7 - 6 | Harunari","murorachi IS THE WINNER!","The match has concluded. Thanks for playing!"])
        self.assertEqual(self.out[-1],"!mp timer 60")

    def test_protect(self):
        r=self.r
        r.c["draft"]=expand(["protect","ban","ban","pick"],"ABBA")
        self.assertEqual(r.c["draft"],"protectA protectB banA banB banB banA pickA pickB")
        r.begin()
        r.player("b","NM1")
        r.player("a","NM2")
        self.assertNotIn("NM1",r.legal())
        for t in "baab": r.player(t,r.legal()[0])
        self.assertIn("NM1",r.legal())

    def test_roll(self):
        r=self.r
        r.c["order"]="choice"
        r.begin()
        r.player("a","!roll")
        r.system("a rolls 80 point(s)")
        self.now+=45
        with patch("autoref.match.engine.secrets.randbelow",return_value=6): r.tick()
        self.assertEqual(self.s["rolls"],{"red":80,"blue":7})
        r.player("a","SeCond")
        r.player("b","first")
        self.assertEqual(self.s["turn"],"blue")

    def test_zero_roll(self):
        r=self.r
        r.c["order"]="high"
        r.begin()
        self.now+=45
        with patch("autoref.match.engine.secrets.randbelow",side_effect=[3,5]): r.tick()
        self.assertEqual(self.s["phase"],"draft")
        self.assertEqual(self.s["rolls"],{"red":4,"blue":6})

    def test_seat(self):
        r=self.r
        r.setup()
        self.assertIn("!mp set 2 3 16",self.out)
        rows={"b":dict(slot=1,uid=201,team="red"),"a":dict(slot=2,uid=101,team="blue")}
        r.verify(dict(purpose="begin",rows=rows))
        self.assertEqual(self.out[-5:],["!mp move #201 3","!mp move #101 1","!mp move #201 2","!mp team #201 blue","!mp team #101 red"])
        rows["a"].update(slot=1,team="red")
        rows["b"].update(slot=2,team="blue")
        r.verify(dict(purpose="begin",rows=rows))
        self.assertEqual(self.s["phase"],"draft")

    def test_fixed_and_subs(self):
        r=self.r
        r.c.update(size=4,ts=8)
        r.teams={"red":[1,2,3,4],"blue":[5,6,7,8]}
        rows={i:dict(slot=9-i,uid=i,team=None) for i in range(1,9)}
        self.assertFalse(r.seat(rows))
        r.c["ts"]=4
        self.assertTrue(r.seat(rows))
        self.assertEqual(len([m for m in self.out if m.startswith("!mp team")]),8)
        pos={i:9-i for i in rows}
        for cmd in self.out:
            if cmd.startswith("!mp move"):
                _,_,uid,k=cmd.split()
                self.assertNotIn(int(k),pos.values())
                pos[int(uid[1:])]=int(k)
        self.assertEqual({i for i,k in pos.items() if k<=4},{1,2,3,4})

    def test_timeout_ref(self):
        r=self.r
        r.begin()
        r.player("b","!timeout")
        r.player("b","!timeout")
        self.assertEqual(len(self.s["extra_time"]),1)
        r.player("a","!ref")
        self.now+=200
        r.system("Countdown finished")
        r.tick()
        self.assertEqual(self.s["phase"],"paused")
        self.assertTrue(self.s["call"])


    def test_ez_and_fresh_match(self):
        r=self.r
        r.c.update(ez="1.5",options={"fm_ez":"1.7"},map_ez={r.pool["FM1"]:"1.9"})
        self.s.update(key="FM1",lineup={"a":{"uid":101,"ez":True}},scores={"a":100})
        self.assertEqual(r.score_details()[0]["red"],190)
        r.c["map_ez"].clear()
        self.assertEqual(r.score_details()[0]["red"],170)
        self.s["lineup"]["a"]["ez"]=False
        self.assertEqual(r.score_details()[0]["red"],100)
        self.s["protected"].append("NM1")
        self.s["counts"]["red"]=2
        self.s["wins"]["blue"]=4
        b=Engine(r.c,self.out.append)
        self.assertEqual((b.s["counts"],b.s["protected"],b.s["wins"]["blue"]),({},[],0))

    def test_live_clock(self):
        r=self.r
        r.live=True
        r.begin()
        r.player("b","!timeout")
        r.system("Countdown finished")
        self.assertEqual(self.s["phase"],"draft")
        self.now+=r.remaining()
        r.tick()
        self.assertEqual(self.s["break_pending"][:2],["blue",120])
        self.s["break_sent"]=True
        r.system("Countdown ends in 2 minutes")
        self.assertEqual(self.s["extra_active"],"blue")
        r.player("a","!timeout")
        self.now+=120
        r.tick()
        self.s["break_sent"]=True
        r.system("Countdown ends in 2 minutes")
        self.assertEqual(self.s["extra_active"],"red")
        self.assertNotIn("!mp aborttimer",self.out)

    def test_quiet_room(self):
        r=self.r
        r.begin()
        for i in range(40):
            self.now+=1
            r.tick()
        self.assertNotIn("!mp settings",self.out)
        r.system("b joined in slot 2.")
        self.now+=1
        r.tick()
        r.inspect("sync")
        self.assertEqual(self.out.count("!mp settings"),1)
