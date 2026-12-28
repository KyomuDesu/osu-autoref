import unittest,threading,queue
from pathlib import Path
from autoref.match.engine import Engine
from studio import Desk
from autoref.match.referee import load
from autoref.services.connection import Link
from autoref.match.messages import translate

class Takeover(unittest.TestCase):
    def setUp(self):
        d=self.d=Desk.__new__(Desk)
        d.logs=[]
        d.session="live"
        d.key=""
        d.timer=None
        d._save=lambda:None
        d.online=True
        link=d.link=Link.__new__(Link)
        link.out,link.manual,link.urgent=queue.Queue(),queue.Queue(),queue.Queue()
        link.gate=threading.Lock()
        link.nick="Ref"
        link.hold=False
        c=load(Path(__file__).parent/"fixtures"/"match.json")
        c.update(labels=dict(red="R",blue="B"),lang="zh",draft="protectA banB pickA pickB")
        self.now=100
        r=self.r=d.ref=Engine(c,d._send,clock=lambda:self.now)
        self.s=s=r.s
        r.names={"a":101,"b":201}
        s["first"]=dict(ban="red",pick="red")
        r.advance()
        self.bot=lambda m:d._event("BanchoBot",m)
        self.mode=lambda on:d._do("manual",dict(on=on))
    def quiet(self):
        for q in [self.d.link.out,self.d.link.manual,self.d.link.urgent]:
            self.assertTrue(q.empty(),list(q.queue))
    def test_undo(self):
        d=self.d
        d._event("a","NM1")
        d._event("b","HD1")
        d._event("a","NM2")
        steps=self.mode(True)["undo"]
        self.assertEqual([m["kind"] for m in steps],["pick","ban","protect"])
        self.bot("KYOMU joined in slot 3.")
        d._do("undo",steps[1])
        self.assertEqual(self.s["protected"],["NM1"])
        self.assertEqual(self.s["used"],[])
        self.assertEqual(self.s["step"],1)
        self.assertEqual(self.s["slots"][0]["name"],"KYOMU")
        self.assertTrue(self.s["manual"])
        self.assertIn("R 的 Pick（NM2）",d.link.manual.get_nowait()[1])
        self.assertIn("B 的 Ban（HD1）",d.link.manual.get_nowait()[1])
        self.quiet()
        with self.assertRaises(ValueError):d._do("undo",steps[1])
        d._do("undo",steps[2])
        self.assertEqual(self.s["protected"],[])
        self.assertIn("R 的 Protect（NM1）",d.link.manual.get_nowait()[1])
        self.mode(False)
        self.assertIn("等待 R 的 Protect",str(d.link.out.queue))
        self.assertEqual(self.s["action"],"protect")
        self.assertIn("NM1",self.r.legal())
    def test_freeze(self):
        self.d.link.urgent.put("!mp abort")
        self.d.link.manual.put("stale")
        self.mode(True)
        self.now+=5000
        self.r.tick()
        self.d._event("a","NM1")
        self.bot("Countdown finished")
        self.bot("All players are ready")
        self.bot("Room name: Test")
        self.bot("Players: 0")
        self.assertFalse(self.s["log"])
        self.quiet()
        self.d._do("send",dict(m="!mp settings"))
        self.assertEqual(self.d.link.manual.get_nowait(),(None,"!mp settings","manual"))
    def start(self):
        self.s.update(phase="starting",key="NM1",lineup={"a":dict(uid=101,ez=False),"b":dict(uid=201,ez=False)},incident=[],start_sent=True)
        self.bot("Match starts in 5 seconds.")
    def test_continue_play(self):
        self.start()
        self.mode(True)
        self.bot("The match has started!")
        self.assertEqual(self.s["phase"],"playing")
        self.bot("A left the game.")
        for n,v in [("A",500),("B",200)]:self.bot(f"{n} finished playing (Score: {v}, PASSED).")
        self.bot("The match has finished!")
        self.now+=500
        self.r.tick()
        self.assertEqual(self.s["scores"],{"a":500,"b":200})
        self.assertEqual(self.s["results"],[])
        self.quiet()
    def test_score_undo(self):
        self.start()
        self.bot("The match has started!")
        for n,v in [("A",500),("B",200)]:self.bot(f"{n} finished playing (Score: {v}, PASSED).")
        self.bot("The match has finished!")
        self.assertEqual(self.s["wins"]["red"],1)
        self.d._do("undo",self.mode(True)["undo"][0])
        self.assertEqual(self.s["wins"]["red"],0)
        self.assertEqual(self.s["results"],[])
        self.assertIn("撤销 NM1 的成绩",self.d.link.manual.get_nowait()[1])
        self.assertIn("0 - 0",self.d.link.manual.get_nowait()[1])
        self.quiet()
    def test_reinvite_filter(self):
        d=self.d
        self.mode(True)
        self.mode(False)
        self.s["slots"]=[dict(name="A",uid=101,ready=False,slot=1)]
        d._do("reinvite",{})
        self.assertNotIn("!mp invite #101",d.link.out.queue)
        self.assertIn("!mp invite #201",d.link.out.queue)
        self.bot("B joined in slot 2.")
        self.assertFalse(d._valid("!mp invite #201"))
        self.s["slots"]=[dict(name="KyOMu_X",uid=None),dict(name="970",uid=None)]
        self.assertFalse(self.r.invite_missing("kyomu x"))
        self.assertFalse(self.r.invite_missing("970"))
    def test_publish_turn_once(self):
        from autoref.desk import reconcile
        self.mode(True)
        d=self.d
        rows=[("NM1","","red"),("","","blue"),("","","red"),("","","blue"),("","","red")]
        for _ in range(2):
            d._do("review_apply",dict(revision=reconcile.revision(self.r),rows=rows,publish=True))
            posts=[]
            while not d.link.manual.empty():posts.append(d.link.manual.get_nowait()[1])
            self.assertEqual(sum("等待 B 的 Ban" in m for m in posts),1)
            self.assertTrue(any("可 Ban 的图" in m for m in posts))
        self.mode(False)
        self.assertNotIn("等待 B 的 Ban",str(d.link.out.queue))
    def test_messages(self):
        self.assertEqual(translate("Paused by referee.",self.r),"裁判已暂停比赛。")
        self.assertEqual(translate("HD3 | Ready up!",self.r),"HD3｜请各位选手准备。")
        self.start()
        self.bot("The match has started!")
        self.r.opt.update(auto_abort=True,abort_seconds=40)
        self.now+=32
        self.bot("A left the game.")
        self.assertNotIn("40 秒内掉线",str(self.d.link.out.queue))
        self.bot("Aborted the match")
        self.assertIn("选手 A 在开局 40 秒内掉线",str(self.d.link.out.queue))

