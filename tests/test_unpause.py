import unittest
from tests import test_studio
from tests import test_live16
from tests import test_room_sync
from autoref.services.chat import Badges

class Timeouts(unittest.TestCase):
    def match(self):
        v=test_studio.Studio()
        v.setUp()
        v.s.update(phase="ready",key="NM1",deadline=0)
        v.r.player("a","!timeout")
        return v

    def test_owner_and_queue(self):
        v=self.match()
        r=v.r
        r.names["mate"]=102
        r.teams["red"].append(102)
        r.player("b","!timeout")
        for name in ("mate","b","unknown"):r.player(name,"!unpause")
        self.assertNotIn("!mp aborttimer",v.out)
        r.player("A"," !UNPAUSE ")
        self.assertEqual(v.s["extra_active"],"blue")
        self.assertEqual(v.s["break_owner"],201)
        self.assertEqual(v.s["counts"]["red"],1)
        self.assertEqual(r.remaining(),120)
        self.assertEqual(v.out.count("!mp aborttimer"),1)

    def test_ref(self):
        for nick in ("owner","ref_two"):
            v=self.match()
            b=Badges("Owner")
            v.r.is_referee=b.is_referee
            b.signal("player","Added ref two as a match referee.")
            self.assertFalse(v.r.unpause("ref_two"))
            b.signal("BanchoBot","Added ref two as a match referee.")
            b.signal("BanchoBot","Removed ref two from match referees.")
            self.assertFalse(v.r.unpause("ref_two"))
            b.signal("BanchoBot","Added ref two as a match referee.")
            self.assertTrue(v.r.unpause(nick))

    def test_live(self):
        v=self.match()
        v.r.live=True
        v.r.player("b","!timeout")
        v.r.player("a","!unpause")
        self.assertFalse(v.r.unpause("a"))
        self.assertEqual(v.s["extra_active"],"red")
        v.r.system("Aborted the countdown.")
        self.assertEqual(v.s["break_pending"][:2],["blue",120])
        v.s["break_sent"]=True
        v.r.system("Countdown ends in 2 minutes")
        self.assertEqual(v.s["break_owner"],201)

    def test_no_receipt(self):
        v=self.match()
        v.r.live=True
        v.r.player("a","!unpause")
        v.now+=13
        v.r.tick()
        self.assertTrue(v.s["break_issue"])
        self.assertNotIn("!mp start 5",v.out)

    def test_qual(self):
        v=test_live16.Live()
        v.setUp()
        r=v.r
        r.begin()
        v.verify([1,2],ready=False)
        left=r.remaining()
        r.player("P1","!timeout")
        self.assertFalse(r.unpause("P2"))
        r.player("P1","!unpause")
        self.assertEqual(v.s["phase"],"ready")
        self.assertEqual(r.remaining(),left)
        r.pause("tech",0)
        r.is_referee=lambda n:True
        self.assertFalse(r.unpause("ref"))

    def test_manual(self):
        v=self.match()
        v.r.manual(True)
        self.assertFalse(v.r.unpause("a"))

    def takeover(self,v):
        import studio
        from autoref.services.connection import Link
        d=studio.Desk()
        d.ref=v.r
        d.online=True
        d._save=lambda:None
        d._state=lambda:None
        d.link=Link("owner","",False,"#mp_123",start=False)
        d.link.hold=True
        v.r.live=True
        v.s["room_view"]=dict(clock="timer",until=v.s["deadline"])
        v.r.manual(True)
        d._do("send",{"m":"!unpause"})
        self.assertEqual(d.link.manual.get_nowait(),(None,"!unpause","manual"))
        return d

    def test_irc_manual_command(self):
        from autoref.desk import rooms
        import time
        v=self.match()
        d=self.takeover(v)
        session=rooms.Session()
        session.running=True
        session.nick="owner"
        link=session.attach("owner","fake","","#mp_123")
        link.joined=link.hold=True
        command=d.link.manual.get_nowait()
        d.link=link
        link.manual.put((None,"!unpause","manual"))
        link.manual.put(command)
        out=[]
        now=time.monotonic()
        session.pump(out.append,now)
        session.pump(out.append,now+1)
        self.assertEqual(out,["PRIVMSG #mp_123 :!unpause","PRIVMSG #mp_123 :!mp aborttimer"])
        link.manual.put(command)
        v.s["room_view"]["clock"]="start"
        session.pump(out.append,now+2)
        self.assertEqual(len(out),2)

    def test_manual_command(self):
        v=self.match()
        v.r.player("b","!timeout")
        d=self.takeover(v)
        command=d.link.manual.get_nowait()
        self.assertEqual(command.text,"!mp aborttimer")
        self.assertTrue(command.valid())
        v.r.system("Aborted the countdown.")
        self.assertTrue(v.s["manual"])
        self.assertNotIn("extra_active",v.s)
        self.assertEqual(v.s["extra_time"][0][0],"blue")
        self.assertFalse(command.valid())

    def test_manual_system_timer(self):
        v=test_studio.Studio()
        v.setUp()
        v.s.update(phase="ready",key="NM1")
        v.r.arm(120)
        v.r.player("a","!timeout")
        d=self.takeover(v)
        self.assertTrue(d.link.manual.empty())
        self.assertTrue(v.s["extra_time"])

    def test_manual_replacement(self):
        v=self.match()
        d=self.takeover(v)
        cmd=d.link.manual.get_nowait()
        v.s["room_view"]["until"]+=30
        self.assertFalse(cmd.valid())

    def test_manual_qual(self):
        v=test_live16.Live()
        v.setUp()
        v.r.begin()
        v.verify([1,2],ready=False)
        v.r.player("P1","!timeout")
        v.s["timer_pending"]=False
        d=self.takeover(v)
        self.assertTrue(d.link.manual.get_nowait().valid())
        v.r.system("Aborted the countdown.")
        self.assertNotIn("break_owner",v.s)
        self.assertTrue(v.s["manual"])

    def test_hd_only(self):
        v=test_room_sync.RoomSync()
        v.setUp()
        for _ in range(2):v.settings(red="Hidden")
        self.assertEqual(v.out.count("One | 请开启 NF。"),1)
        self.assertNotIn("!mp start 5",v.out)
        v.settings()
        self.assertIn("!mp start 5",v.out)

    def test_score_announcement(self):
        from unittest.mock import Mock
        v=test_studio.Studio()
        v.setUp()
        v.r.c.update(ez="1.50",map_ez={},options={})
        v.s.update(key="FM1",lineup={"a":dict(uid=101,display="A",ez=True),
            "b":dict(uid=201,display="B",ez=False)},scores={"a":100001,"b":144000})
        v.r.advance=Mock()
        v.r.finish()
        self.assertEqual(v.out,["Map Won by murorachi | Scores - murorachi: 150002, Harunari: 144000","murorachi | A 100,001 × 1.5 = 150,002"])
        self.assertEqual(v.s["wins"]["red"],1)

    def test_no_multiplier(self):
        from unittest.mock import Mock
        v=test_studio.Studio()
        v.setUp()
        v.s.update(key="NM1",lineup={"a":dict(uid=101,ez=True),"b":dict(uid=201,ez=False)},scores={"a":1000,"b":2000})
        v.r.advance=Mock()
        v.r.finish()
        self.assertEqual(v.out,["Map Won by Harunari | Scores - murorachi: 1000, Harunari: 2000"])
