import unittest
from tests import test_studio
from tests import test_engine
import studio
from autoref.desk.room_state import observe

class Release(unittest.TestCase):
    def setUp(self):
        self.v=test_studio.Studio()
        self.v.setUp()

    def test_hints(self):
        v=self.v
        r=v.r
        for msg in ["timeout"]*30+["Kyomu"]:
            r.listen("a",msg,{"kyomu"})
        self.assertEqual(len(v.out),1)
        self.assertIn("!timeout",v.out[0])
        v.now+=3
        for msg in ("Skyblue","!timeout","foo!timeout","sky_b"):
            r.listen("a",msg,{"sky"})
        self.assertEqual(len(v.out),1)
        r.listen("a","@sKY B?",{"kyomu","sky_b"})
        self.assertIn("!ref",v.out[-1])
        for i in range(20):
            v.now+=1
            r.listen("a","ABORT pls",set())
        self.assertEqual(len(r.local_alerts),1)
        self.assertEqual(len(v.out),2)
        v.s["started"]=v.now
        r.listen("a","abort",set())
        self.assertEqual(len(r.local_alerts),2)

    def test_cap(self):
        for cap in (1,2):
            v=test_engine.Match()
            v.setUp()
            v.r.c["lang"]="zh"
            for i in range(cap+1):
                v.start_game()
                v.r.opt.update(abort_count=cap)
                v.now+=1
                v.r.system("a left the game.")
                if i<cap:v.r.system("Aborted the match")
            self.assertIn("次数已用尽",v.s["call"])
            self.assertEqual(v.out.count("!mp abort"),cap)
            v.r.release()
            v.r.system("b left the game.")
            self.assertEqual(v.out.count("!mp abort"),cap+1)

    def test_timer_handoff(self):
        v=self.v
        r,s=v.r,v.s
        r.live=True
        s.update(phase="ready",key="NM1",deadline=0)
        r.player("a","!timeout")
        self.assertNotIn("queued"," ".join(v.out))
        s["break_sent"]=True
        def event(m):
            observe(r,m)
            r.system(m)
        event("Countdown ends in 2 minutes")
        r.player("b","!timeout")
        v.now+=90
        r.player("a","!ref")
        v.now+=30
        event("Countdown finished")
        self.assertEqual(v.out.count("!mp timer 120"),1)
        r.release()
        self.assertEqual(v.out.count("!mp timer 120"),2)
        s["break_sent"]=True
        event("Countdown ends in 2 minutes")
        event("Countdown finished")
        self.assertEqual(s["extra_active"],"blue")
        self.assertEqual(s["extra_time"],[])

    def test_protect(self):
        v=self.v
        r,s=v.r,v.s
        r.c.update(protect_first="private",draft="protectA protectB protectB protectA banA banB pickA pickB")
        s["first"]=dict(ban="red",pick="red")
        r.advance()
        d=studio.Desk.__new__(studio.Desk)
        d.ref=r
        d.online=True
        d._save=lambda:None
        d._state=lambda:{}
        d.link=None
        d._do("protect_entry",dict(step=0,entries={"blue":["NM2","NM3"],"red":["NM1","NM4"]}))
        self.assertEqual(sum(m.startswith("Protect |") for m in v.out),2)
        self.assertEqual(s["protected"],["NM1","NM2","NM3","NM4"])

    def test_protect_before_order(self):
        r,s=self.v.r,self.v.s
        r.c.update(protect_first="private",draft="protectA protectB banA banB pickA pickB")
        s.update(phase="roll",step=0,first={})
        r.enter_protects(0,{"blue":["HD1"],"red":["NM1"]})
        self.assertFalse(s["protected"])
        self.assertFalse(self.v.out)
        s["first"]=dict(ban="red",pick="blue")
        r.advance()
        self.assertEqual(s["protected"],["NM1","HD1"])
        self.assertEqual(s["action"],"ban")
        self.assertEqual(sum(m.startswith("Protect |") for m in self.v.out),1)

    def test_protect_wait_once(self):
        r,s=self.v.r,self.v.s
        r.live=True
        r.c.update(protect_first="private",draft="protectA protectB banA banB pickA pickB")
        s["first"]=dict(ban="red",pick="blue")
        r.advance()
        r.prompt()
        self.assertEqual(sum("!ref" in m for m in self.v.out),1)
        with self.assertRaises(ValueError):r.enter_protects(0,{"blue":["NM1"],"red":["NM1"]})
        self.assertFalse(s["protected"])

    def test_delegated_ban(self):
        r=self.v.r
        r.teams["blue"].append(202)
        r.names["sub"]=202
        r.begin()
        r.player("sub","NM1")
        self.assertFalse(r.s["used"])
        r.opt["team_ban"]=True
        r.player("sub","BAN NM1")
        self.assertEqual(r.s["used"],["NM1"])
        r.player("sub","NM2")
        self.assertEqual(r.s["used"],["NM1"])
