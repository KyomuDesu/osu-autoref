import unittest
from pathlib import Path
from autoref.match.referee import load
from autoref.match.engine import Engine
from autoref.match.messages import public_text, bp_intro

class NoticeTest(unittest.TestCase):
    def make(self,**options):
        c=load(Path(__file__).parent/"fixtures"/"match.json")
        c.update(lang="zh",rules=["Custom rule"],labels={"red":"Red","blue":"Blue"})
        c.update(options)
        self.out=[]
        r=Engine(c,lambda m:self.out.append(m if m.startswith("!mp ") else public_text(m,r)))
        r.names={"a":101,"b":201}
        return r

    def test_zh_lobby_copy(self):
        from autoref.match.messages import order_prompt
        r=self.make()
        self.assertEqual(order_prompt("Red","pick","zh"),"Red | 请选择 Pick 顺序 | first / second")
        for raw,expected in [
            ("Check lineup and colour: red","Red | 请查看队列和队伍颜色。"),
            ("Paused by referee.","裁判实施技术暂停。"),
            ("Paused by system.","比赛暂停。"),
            ("Time expired. Referee, please check.","倒计时结束。"),
            ("Tie | Replay HD3","重新打 HD3")]:
            self.assertEqual(public_text(raw,r),"[AutoRef] "+expected)

    def test_zh_score_copy(self):
        r=self.make()
        r.announce_scores(dict(red=1135851,blue=175537),[])
        self.assertEqual(self.out,["[AutoRef] 本图 Red 获胜 | 得分 - Red: 1135851, Blue: 175537"])
        r.announce_scores(dict(red=42,blue=42),[])
        self.assertIn("本图平局",self.out[-1])

    def test_opening_ban_copy(self):
        r=self.make()
        r.s.update(action="ban",turn="blue",rolls={"red":50,"blue":35})
        r.announce(options=["NM1","HD2"])
        self.assertEqual(self.out,["[AutoRef] Red 掷出 50 点，Blue 掷出 35 点",
            "[AutoRef] 可 Ban 的图: nm1,hd2","[AutoRef] 等待 Blue 的 Ban…"])

    def test_language_variants(self):
        from autoref.match.messages import corrected_action,corrected_winner,invalid_roll,draft_transfer
        r=self.make()
        self.assertEqual(invalid_roll("Red","zh"),"Red | 请输入 !roll 或 !roll 100")
        for raw,expected in [("Timeout unavailable.","暂停次数用尽。"),
                             ("TB | Timeouts disabled.","TB | 不允许暂停。"),
                             ("Start: 17:00 | 17:05 mark absent","开赛时间：17:00 | 17:05 标注为缺席")]:
            self.assertEqual(public_text(raw,r),"[AutoRef] "+expected)
        self.assertEqual(corrected_winner(r,"HD3","red"),"HD3 | 本图 Red 获胜")
        for a in ("ban","protect"):
            self.assertEqual(corrected_action(r,a,"red",""),f"{a.title()} | Red: 跳过")
        r.c["lang"]="en"
        self.assertEqual(corrected_winner(r,"HD3","red"),"HD3 | Map Won by Red")
        for a in ("ban","protect","pick"):
            r.s.update(action=a,turn="blue")
            self.assertEqual(draft_transfer(r,"red"),f"Red ran out of time. It's now Blue's turn to {a.title()}.")

    def test_list_punctuation(self):
        from autoref.match.messages import fm_notice,mod_warning
        r=self.make()
        r.pool["FM1"]="101"
        r.opt.update(fm_min=2,combo_as_hr=False,ez_as_hd=False)
        lines=fm_notice(r,"FM1")
        self.assertIn("HD, HR, HDHR",lines[1])
        self.assertIn("每队至少 2 个 Mod，须有 1 个 HR 和 1 个 HD。",lines[2])
        self.assertIn("Flashlight, Relax，请更换 Mod。",mod_warning("A","fl/rx","zh"))

    def test_mod_names(self):
        from autoref.match.messages import mod_warning
        r=self.make()
        r.s["key"]="FM1"
        r.opt["allow_ez"]=False
        for raw,name in [("Flashlight","Flashlight"),("relax","Relax"),("SuddenDeath","Sudden Death"),
                         ("Sudden Death","Sudden Death"),("EZ","Easy"),("rx","Relax"),("AP","Autopilot")]:
            reason=r.invalid_mod(dict(metadata=raw,ez=raw=="EZ"))
            self.assertEqual(mod_warning("Red",reason,"en"),f"Red | {name} is not allowed. Please change mods.")
            self.assertEqual(mod_warning("Red",reason,"zh"),f"Red | 不允许开启 {name}，请更换 Mod。")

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
            self.assertIn("BP 规则 | 高点先决定 Pick 顺序，低点再决定 Ban 顺序",notices[1])
            self.assertIn("Ban ABBA",notices[2])
            self.assertEqual(notices[-1],"[AutoRef] 请双方队长输入 !roll。")
            self.assertEqual(len(notices),4)

    def test_choose(self):
        r=self.make(roll_policy="choose")
        r.begin()
        for n,v in [("a",90),("b",12)]:
            r.player(n,"!roll")
            r.rolled(n,v)
        self.assertIn("选择决定 Pick 顺序或 Ban 顺序 | pick / ban",self.out[-1])
        r.player("a","Ban order")
        self.assertIn("请选择 Ban 顺序 | first / second",self.out[-1])
        r.player("a","second")
        self.assertIn("Blue | 请选择 Pick 顺序",self.out[-1])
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
                self.assertIn("可 "+action.title()+" 的图: ",self.out[-1])
                self.assertNotIn("nm1",self.out[-1].split(": ")[-1].split(","))
                r.opt[action+"_expire"]="transfer"
                r.expire()
                self.assertIn("[AutoRef] 由于 Red 超时，本次 "+action.title()+" 改由 Blue 完成。",self.out)
                self.assertEqual(r.s["turn"],"blue")
                self.assertTrue(any(m.startswith(f"[AutoRef] 可 {action.title()} 的图: ") for m in self.out))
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
        self.assertIn("[AutoRef] Red ran out of time. It's now Blue's turn to Ban.",self.out)
