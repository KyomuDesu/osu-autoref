from pathlib import Path
import unittest
from autoref.match.engine import Engine
from autoref.match.referee import load
from autoref.match.messages import public_text
from autoref.desk.room_state import observe

class RoomSync(unittest.TestCase):
    def setUp(self):
        self.out=[]
        c=load(Path(__file__).parent/"fixtures"/("match.json"))
        c.update(size=1,ts=1,teams=dict(red=[101],blue=[201]),lang="zh",team_mode=2,draft="pickA pickB",bo=3)
        self.r=Engine(c,self.out.append)
        self.s=self.r.s
        self.s.update(step=1,first=dict(pick="red",ban="blue"),used=["FM1"])
        self.r.select("FM1")
        self.out.clear()

    def event(self,m):
        if observe(self.r,m)!="external":self.r.system(m)

    def settings(self,red="NoFail, Hidden",blue="NoFail, HardRock",mods="Freemod",score="ScoreV2",beat="100014"):
        r=self.r
        if not self.s.get("manual"):r.inspect("start")
        for line in ["Room name: Example, History: https://osu.ppy.sh/mp/12",
                     "Beatmap: https://osu.ppy.sh/b/"+beat+" Example",
                     "Team mode: TeamVs, Win condition: "+score,"Active mods: "+mods,"Players: 2",
                     "Slot 1  Ready   https://osu.ppy.sh/u/101 One  [Team Red / "+red+"]",
                     "Slot 2  Ready   https://osu.ppy.sh/u/201 Two  [Team Blue / "+blue+"]"]:
            self.event(line)

    def test_tb_show_free_mods(self):
        for mods in ("Autopilot","AP","Relax","RX, Hidden","Relax, Flashlight","Easy","SpunOut","SuddenDeath","FutureMod","None"):
            with self.subTest(mods=mods):
                self.setUp()
                self.s["tb_show"]=True
                self.r.opt["allow_ez"]=False
                self.r.select("TB")
                self.assertIn("!mp mods Freemod",self.out)
                self.settings(red=mods,blue="AP, HardRock",beat=self.r.pool["TB"])
                self.assertIn("!mp start 5",self.out)

    def test_tb_show_room_checks(self):
        for change in [dict(beat="100014"),dict(score="Score"),dict(mods="None")]:
            self.setUp()
            self.s["tb_show"]=True
            self.r.select("TB")
            self.settings(**{"beat":self.r.pool["TB"],"red":"AP",**change})
            self.assertNotIn("!mp start 5",self.out)

    def test_competitive_mod_checks(self):
        for key in ("TB","FM1"):
            for mod in ("Relax","Autopilot","AP","RX","Flashlight"):
                self.setUp()
                self.r.select(key)
                self.settings(red="NoFail, "+mod,beat=self.r.pool[key])
                self.assertNotIn("!mp start 5",self.out)

    def test_local_nf(self):
        self.settings()
        self.settings()
        self.assertEqual(self.out.count("!mp start 5"),1)

    def test_global_nf(self):
        self.settings("Hidden","HardRock","NoFail, Freemod")
        self.assertIn("!mp start 5",self.out)

    def test_optional_nf(self):
        self.r.c["no_fail"]=False
        self.settings("Hidden","HardRock")
        self.assertIn("!mp start 5",self.out)

    def test_fix(self):
        for kwargs in [dict(beat="100015"),dict(score="Score"),dict(blue="HardRock"),dict(red="Relax")]:
            self.s["ready_check"]=True
            self.settings(**kwargs)
            self.assertTrue(self.s.get("check_error"))
            self.assertFalse(self.s.get("call"))
            self.assertNotIn("!mp start 5",self.out)
        self.settings()
        self.assertFalse(self.s.get("check_error"))
        self.assertIn("!mp start 5",self.out)

    def test_incomplete(self):
        self.r.inspect("start")
        self.event("Room name: Example, History: https://osu.ppy.sh/mp/12")
        self.event("Players: 2")
        self.event("Slot 1 Ready https://osu.ppy.sh/u/101 One [Team Red / NoFail, Hidden]")
        self.r.last_query-=10
        self.r.tick()
        self.assertTrue(self.s.get("check_error"))
        self.assertNotIn("!mp start 5",self.out)

    def test_normal_nf_unchanged(self):
        self.r.select("NM1")
        self.settings(mods="None",beat="100001")
        self.assertNotIn("!mp start 5",self.out)

    def test_immediate_handoff(self):
        import studio
        from autoref.services.connection import Link
        from unittest.mock import patch
        with patch.object(studio.threading.Thread,"start"):
            desk=studio.Desk()
        desk.ref=self.r
        self.r.c["labels"]={"red":"A","blue":"B"}
        desk.link=Link("Ref","fake","", "#mp_123",start=False)
        desk.online=True
        desk.session="demo"
        desk.history=[]
        desk.scan={}
        desk.link.hold=True
        self.r.manual(True)
        desk._do("send",{"m":"!mp start 5"})
        self.assertEqual(list(desk.link.manual.queue),[(None,"!mp start 5","manual")])
        desk._do("manual",{"on":False})
        self.assertTrue(self.s["resume_requested"])
        for m in ("!mp start 5","!mp settings"):
            self.assertEqual(desk.link.manual.get_nowait()[1],m)
            desk._event("@manual",m)
        self.settings()
        desk._event("BanchoBot","Match starts in 5 seconds")
        desk.sync_handoff()
        self.assertFalse(self.s.get("manual"))
        self.assertFalse(desk.link.hold)
        self.assertEqual(self.s["phase"],"starting")
        desk._event("BanchoBot","The match has started!")
        self.assertEqual(self.s["phase"],"playing")
        self.assertFalse(self.out)
        for m in ["One finished playing (Score: 400, PASSED).","Two finished playing (Score: 300, PASSED).","The match has finished!"]:
            desk._event("BanchoBot",m)
        self.assertEqual(self.s["wins"]["red"],1)
        self.assertNotIn("!mp start 5",self.out)
        self.assertFalse(any("Check beatmap" in m for m in self.out))

    def test_resume_while_playing(self):
        self.r.manual(True)
        self.settings()
        self.event("The match has started!")
        self.event("One finished playing (Score: 400, PASSED).")
        self.r.manual(False)
        self.assertEqual(self.s["phase"],"playing")
        self.event("Two finished playing (Score: 300, PASSED).")
        self.event("The match has finished!")
        self.assertEqual(self.s["wins"]["red"],1)
        self.assertEqual(self.s["phase"],"draft")
        self.assertNotIn("!mp start 5",self.out)

    def test_resume_without_cached_settings(self):
        import studio
        from autoref.services.connection import Link
        from unittest.mock import patch
        with patch.object(studio.threading.Thread,"start"):
            desk=studio.Desk()
        desk.ref=self.r
        self.r.c["labels"]={"red":"A","blue":"B"}
        desk.link=Link("Ref","fake","", "#mp_123",start=False)
        desk.online=True
        desk.session="demo"
        desk.history=[]
        desk.scan={}
        desk.link.hold=True
        self.r.manual(True)
        desk._event("BanchoBot","The match has started!")
        desk._event("BanchoBot","Two finished playing (Score: 300, PASSED).")
        desk._do("manual",{"on":False})
        self.assertEqual(desk.link.manual.get_nowait()[1],"!mp settings")
        self.settings()
        desk.sync_handoff()
        self.assertFalse(self.s["manual"])
        self.assertEqual(self.s["phase"],"playing")
        desk._event("BanchoBot","One finished playing (Score: 400, PASSED).")
        desk._event("BanchoBot","The match has finished!")
        self.assertEqual(self.s["wins"]["red"],1)

    def test_manual_finish(self):
        self.r.manual(True)
        self.settings()
        self.event("The match has started!")
        self.assertEqual(self.s["phase"],"playing")
        for n,v in [("One",400),("Two",300)]:
            self.event(f"{n} finished playing (Score: {v}, PASSED).")
        self.event("The match has finished!")
        self.assertFalse(self.out)
        self.assertEqual(self.s["wins"]["red"],1)
        self.assertEqual(self.s["before"],"draft")
        self.r.manual(False)
        self.assertEqual(self.s["wins"]["red"],1)
        self.assertEqual(self.s["phase"],"draft")
        self.assertEqual(len(self.s["results"]),1)

    def test_silent_draft(self):
        self.s.update(phase="draft",action="ban",step=0,turn="red",used=[])
        self.r.c["draft"]="banA pickB"
        self.r.names={"one":101,"two":201}
        self.r.manual(True)
        self.r.player("One","Ban HD1")
        self.r.player("Two","Pick FM1")
        self.assertEqual(self.s["before"],"ready")
        self.assertEqual(self.s["step"],2)
        self.assertEqual(self.s["used"],["HD1","FM1"])
        self.assertFalse(self.out)

    def test_correct_passive_result_before_resume(self):
        from autoref.desk import reconcile
        self.s["log"]=[["red","pick","FM1"]]
        self.r.manual(True)
        self.settings()
        for m in ["The match has started!","One finished playing (Score: 400, PASSED).","Two finished playing (Score: 300, PASSED).","The match has finished!"]:
            self.event(m)
        self.assertEqual(self.s["wins"]["red"],1)
        reconcile.apply(self.r,dict(revision=reconcile.revision(self.r),rows=[("FM1","blue","red"),("","","blue"),("","","")]))
        self.assertEqual(self.s["wins"],{"red":0,"blue":1})
        self.assertFalse(self.out)
        self.r.manual(False)
        self.assertEqual(self.s["phase"],"draft")
        self.assertEqual(self.s["turn"],"blue")
        self.assertTrue(any("可 Pick 的图: " in m for m in self.out))

    def test_manual_disagreement(self):
        self.r.manual(True)
        self.settings(beat="100015")
        self.event("The match has started!")
        self.assertEqual(self.s["phase"],"review")
        self.assertFalse(self.s["results"])

    def test_pool(self):
        for action in ["ban","pick"]:
            self.s.update(action=action,turn="red",phase="draft",used=["HD1"],log=[["red",action,"HD1"]])
            self.r.opt[action+"_limit"]=1
            self.r.last_notice=None
            self.out.clear()
            self.r.prompt()
            pool=next(m.split(": ")[-1].split(",") for m in self.out if f"可 {action.title()} 的图: " in m)
            self.assertEqual(pool,[k.lower() for k in self.r.legal()])
            self.assertNotIn("hd1",pool)
            self.assertNotIn("HD2",self.r.legal())

    def test_help(self):
        text=public_text("Need a break? Type !timeout. Use !ref for referee help.",self.r)
        self.assertIn("申请暂停",text)
        self.assertIn("呼叫裁判",text)
