import unittest
from pathlib import Path
from referee import load
from engine import Engine
from messages import public_text, bp_intro

class NoticeTest(unittest.TestCase):
    def make(self,**options):
        c=load(Path(__file__).with_name("match.json"))
        c.update(lang="zh",rules=["Custom rule"],labels={"red":"Red","blue":"Blue"})
        c.update(options)
        self.out=[]
        r=Engine(c,lambda m:self.out.append(m if m.startswith("!mp ") else public_text(m,r)))
        r.names={"a":101,"b":201}
        return r

    def test_wait_for_players(self):
        for invitation,required in [("captains",[101,201]),("all",[101,201,102,103,104,202,203,204])]:
            r=self.make(invite=invitation)
            r.setup()
            def check(ids):
                r.verify(dict(purpose="begin",rows={str(uid):{"uid":uid} for uid in ids}))
            check([])
            check(required[:-1])
            self.assertTrue(all(m.startswith("!mp ") for m in self.out))
            check(required)
            check(required)
            notices=[m for m in self.out if m.startswith("[AutoRef]")]
            self.assertEqual(notices[0],"[AutoRef] Custom rule")
            self.assertIn("BP Rules | 高点先决定 Pick 顺序，低点再决定 Ban 顺序",notices[1])
            self.assertIn("Ban ABBA",notices[2])
            self.assertEqual(notices[-1],"[AutoRef] Captains, please use !roll.")
            self.assertEqual(len(notices),4)

    def test_choose(self):
        r=self.make(roll_policy="choose")
        r.begin()
        for n,v in [("a",90),("b",12)]:
            r.player(n,"!roll")
            r.rolled(n,v)
        self.assertIn("Pick order（Pick 顺序）/ Ban order（Ban 顺序）",self.out[-1])
        r.player("a","Ban order")
        self.assertIn("Ban order（Ban 顺序）: first / second",self.out[-1])
        r.player("a","second")
        self.assertIn("Blue | Pick order",self.out[-1])
        r.player("b","first")
        self.assertEqual(r.s["first"]["ban"],"blue")
        self.assertEqual(r.s["first"]["pick"],"blue")

    def test_configured_intro(self):
        for config,phrase in [
            (dict(reverse_roll=True),"低点先决定 Pick 顺序，高点再决定 Ban 顺序"),
            (dict(roll_policy="both"),"高点先决定 Pick 顺序，再决定 Ban 顺序"),
            (dict(roll_policy="choose"),"高点先选 Pick 顺序或 Ban 顺序"),
            (dict(order="high"),"高点先 Pick，低点先 Ban"),
            (dict(order="fixed",pick_first="blue"),"Blue 先 Pick，Red 先 Ban"),
            (dict(draft="protectA protectB pickA pickB"),"Protect 由先 Pick 的一方开始"),
            (dict(draft="pickA pickB",roll_policy="choose"),"高点决定 Pick 顺序")]:
            with self.subTest(config=config):self.assertIn(phrase,next(bp_intro(self.make(**config))))

    def test_scheduled_empty(self):
        r=self.make(schedule=dict(start=1,tz="UTC+9",rules=[[5,"warn"],[10,"ref"]],full=True))
        r.setup()
        r.last_query=r.clock()
        r.verify(dict(purpose="begin",rows={}))
        self.assertTrue(r.s["call"])
        self.assertTrue(all(m.startswith("!mp ") for m in self.out))

    def test_transfer_and_rejection(self):
        for action in ("ban","pick","protect"):
            with self.subTest(action=action):
                r=self.make(order="fixed",draft=action+"A "+action+"B pickA pickB")
                r.begin()
                r.s["used"].append("NM1")
                r.player("a","nm1")
                self.assertIn("当前无法 "+action.title()+" NM1。",self.out[-1])
                self.assertIn("可以 "+action.title()+" 的谱面：",self.out[-1])
                self.assertNotIn("NM1",self.out[-1].split("：")[1].split())
                r.opt[action+"_expire"]="transfer"
                r.expire()
                self.assertIn("[AutoRef] 由于 Red 超时，本次 "+action.title()+" 改由 Blue 完成。",self.out)
                self.assertEqual(r.s["turn"],"blue")
                self.assertTrue(any(m.startswith("[AutoRef] Current Mappool: ") for m in self.out))
    def test_bp_pattern(self):
        from studio import expand
        r=self.make(draft=expand(["protect","ban","pick","protect","ban","pick"],"ABAB","ABBA"))
        self.assertEqual(list(bp_intro(r))[1],"Protect ABBA · Ban ABAB")
        self.assertEqual(len(list(bp_intro(self.make(draft="pickA pickB")))),1)
    def test_transfer_in_english_room(self):
        r=self.make(lang="en",order="fixed")
        r.begin()
        r.opt["ban_expire"]="transfer"
        r.expire()
        self.assertIn("[AutoRef] 由于 Red 超时，本次 Ban 改由 Blue 完成。",self.out)
