import unittest
import test_studio, test_live16, test_room_sync
from chat import Badges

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

    def test_hd_only(self):
        v=test_room_sync.RoomSync()
        v.setUp()
        for _ in range(2):v.settings(red="Hidden")
        self.assertEqual(v.out.count("One | Please enable NF."),1)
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
        self.assertEqual(v.out,["FM1 | murorachi 150,002 - 144,000 Harunari","murorachi | A 100,001 × 1.5 = 150,002"])
        self.assertEqual(v.s["wins"]["red"],1)

    def test_no_multiplier(self):
        from unittest.mock import Mock
        v=test_studio.Studio()
        v.setUp()
        v.s.update(key="NM1",lineup={"a":dict(uid=101,ez=True),"b":dict(uid=201,ez=False)},scores={"a":1000,"b":2000})
        v.r.advance=Mock()
        v.r.finish()
        self.assertEqual(v.out,["NM1 | murorachi 1,000 - 2,000 Harunari"])
