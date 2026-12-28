import unittest
from unittest.mock import patch
from tests import test_studio
from tests import test_live16

class PostGame(unittest.TestCase):
    def match(self,offer=True):
        v=test_studio.Studio()
        v.setUp()
        v.r.opt["allow_tb_show"]=offer
        v.s.update(wins={"red":7,"blue":4},key="HD1")
        v.r.advance()
        return v

    def test_show_copy(self):
        v=test_studio.Studio()
        v.setUp()
        v.r.c["lang"]="zh"
        v.s.update(phase="done",wins=dict(red=5,blue=0))
        v.r.opt["allow_tb_show"]=True
        v.r.victory("red")
        self.assertEqual(v.out,["murorachi | 5 - 0 | Harunari","恭喜 murorachi 赢得本场比赛！",
            "比赛结束，感谢双方参赛！","想加打一张 TB 吗？请双方在 60 秒内输入 !tb。","!mp timer 60"])

    def test_vote(self):
        v=self.match()
        r=v.r
        for name in ("unknown","b","b"):r.player(name," !Tb ")
        self.assertEqual(v.s["show_votes"],["blue"])
        self.assertEqual(v.out[-2:],["TB Show | murorachi · Waiting","TB Show | Harunari · Yes"])
        r.player("a","!tb")
        self.assertEqual(v.s["key"],"TB")
        self.assertEqual(v.s["phase"],"ready")
        self.assertTrue(any(m.startswith("!mp mods ") and "Freemod" in m for m in v.out))
        self.assertEqual(r.remaining(),r.opt["tb_seconds"])
        self.assertNotIn("close_at",v.s)
        v.s.update(phase="settle",lineup={"a":{},"b":{}},scores={"a":1,"b":2})
        with patch.object(r,"score_details",return_value=({"red":1,"blue":2},[])):
            r.finish()
        self.assertEqual(v.s["wins"],{"red":7,"blue":4})
        self.assertFalse(v.s["results"])
        self.assertEqual(v.s["phase"],"done")
        self.assertFalse(v.s["show_offer"])
        v.now+=60
        r.tick()
        self.assertEqual(v.out[-1],"!mp close")

    def test_timeout(self):
        for offer in (True,False):
            v=self.match(offer)
            v.r.player("a","!tb")
            v.now+=59
            v.r.tick()
            self.assertNotIn("!mp close",v.out)
            v.now+=1
            v.r.player("b","!tb")
            v.r.tick()
            v.r.tick()
            self.assertEqual(v.out.count("!mp close"),1)
            self.assertNotIn("tb_show",v.s)

    def test_manual(self):
        for q in (False,True):
            if q:
                v=test_live16.Live()
                v.setUp()
                v.s.update(phase="done",close_ok=True)
                v.r.start_close()
            else:v=self.match()
            self.assertEqual(v.r.remaining(),60)
            v.r.manual(True)
            v.r.manual(False)
            if q:v.t+=61
            else:v.now+=61
            v.r.tick()
            self.assertNotIn("!mp close",v.out)
            self.assertNotIn("close_at",v.s)

    def test_qualifier(self):
        v=test_live16.Live()
        v.setUp()
        v.s.update(phase="done",close_ok=True,queue=[{}])
        v.r.start_close()
        self.assertNotIn("close_at",v.s)
        v.s["queue"].clear()
        v.r.start_close()
        self.assertEqual(v.out[-1],"!mp timer 60")
        v.tick(60)
        self.assertEqual(v.out[-1],"!mp close")

