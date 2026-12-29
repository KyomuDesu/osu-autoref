import unittest
from unittest.mock import patch
from autoref.match.messages import public_text

from tests import test_studio
from autoref.match.engine import draft_call


class DraftCalls(unittest.TestCase):
    def match(self, action, private=False):
        v = test_studio.Studio()
        v.setUp()
        v.r.c["draft"] = f"{action}A {action}B pickA pickB"
        if private:
            v.r.c["protect_first"] = "private"
        v.r.begin()
        self.assertEqual(v.s["action"], action)
        v.out.clear()
        return v

    def test_expiry_and_extension(self):
        for action in ("ban","pick","protect"):
            v=self.match(action)
            v.r.expire()
            self.assertEqual(v.s["phase"],"review")
            for respond in (True,False):
                v=self.match(action)
                v.r.opt.update(per_game=2,pause_seconds=78)
                v.r.opt[action+"_expire"]="timeout"
                v.r.expire()
                self.assertEqual(v.s["counts"],{"blue":1,"blue:0":1})
                self.assertIn("!mp timer 78",v.out)
                if respond:
                    v.r.player("b","NM4")
                    self.assertEqual(v.s["log"][0],["blue",action,"NM4"])
                    self.assertNotIn("extra_active",v.s)
                else:
                    v.r.expire()
                    self.assertEqual(v.s["phase"],"review")
                    self.assertEqual(v.s["counts"]["blue"],1)
            for counts in ({"blue:0":1},{"blue":2}):
                v=self.match(action)
                v.r.opt.update(per_game=1,pause_count=2)
                v.r.opt[action+"_expire"]="timeout"
                v.s["counts"]=counts.copy()
                v.r.expire()
                self.assertEqual(v.s["counts"],counts)
                self.assertEqual(v.s["phase"],"review")

    def test_extension_live_receipt(self):
        for action in ("ban","pick","protect"):
            v=self.match(action)
            v.r.live=True
            v.r.opt[action+"_expire"]="timeout"
            v.now+=v.r.remaining()
            v.r.tick()
            self.assertEqual(v.s["break_pending"][:2],["blue",120])
            v.s["break_sent"]=True
            v.r.system("Countdown ends in 2 minutes")
            v.r.player("a","NM4")
            self.assertFalse(v.s["log"])
            v.r.player("b","NM4")
            self.assertEqual(v.s["log"][0],["blue",action,"NM4"])
            self.assertIn("!mp aborttimer",v.out)
            v.r.system("Countdown aborted")
            self.assertNotIn("break_issue",v.s)
            self.assertEqual(v.s["counts"]["blue"],1)

    def test_calls_in_both_orders(self):
        for action, words in (("pick", ("pick", "p")), ("protect", ("protect", "prot", "p")), ("ban", ("ban", "b"))):
            for word in words:
                for text in ("Nm4", f"{word} nm4", f"NM4   {word.upper()}", f" {word}： NM4 ", f"\x02{word}\x02 \x0304nm4\x0f"):
                    with self.subTest(action=action, text=text):
                        v = self.match(action)
                        v.r.player("b", text)
                        self.assertEqual(v.s["log"], [["blue", action, "NM4"]])
                        if action == "pick":
                            self.assertEqual(v.s["key"], "NM4")

    def test_map_token_without_exact_verb(self):
        for action, msg in [("pick", "pck nm4"), ("pick", "NM4 pcik"),
                            ("ban", "bna nm4"), ("protect", "nm4 prto")]:
            v = self.match(action)
            v.r.player("b", msg)
            self.assertEqual(v.s["log"], [["blue", action, "NM4"]])

    def test_discussion_is_silent(self):
        for action in ("pick","ban","protect"):
            v = self.match(action)
            for msg in ("nm4吧","选nm3吧","感觉可以nm1","那就nm4吧","how about nm4",
                        "pick nm4?", "nm4？", "nm4 吧", "we pick: NM4 please", "can nm4",
                        "nm4 or nm2", "nm4 nm4", "ban nm4 pick", "nm4 is good", "nm4 lol",
                        "nm4:", "nm4/prot", "not nm4", "pick nm4 吗", "https://test/nm4"):
                with self.subTest(action=action, msg=msg):
                    v.r.player("b", msg)
                    self.assertEqual(v.s["step"], 0)
                    self.assertFalse(v.out)

    def test_conflicting_intent(self):
        for action, wrong in (("ban", ["p", "pick", "prot", "protect"]), ("pick", ["b", "ban", "prot", "protect"]), ("protect", ["b", "ban", "pick"])):
            v = self.match(action)
            for word in wrong:
                v.r.player("b", word+" nm4")
                v.r.player("b", "nm4 "+word)
            for text in ["do not pick nm4", "别选nm4", "nm4 or tb", "nm4,hd2", "https://example.org/nm4", "xnm4", "nm4?", "p nm4 nm3", "nm4 pick ban", "nm4x", "pick TB", "play nm4", "!mp map nm4", "p nm04"]:
                v.r.player("b", text)
            self.assertFalse(v.s["log"])
            self.assertEqual(len(v.out), 1)
            self.assertIn(action+" nm4",v.out[0])

    def test_conflict_hint_does_not_commit(self):
        v = self.match("ban")
        v.r.c["lang"]="zh"
        for msg in ("pick nm4", "nm4 pick", "p nm4"):
            v.r.player("b", msg)
        self.assertEqual(len(v.out),1)
        self.assertIn("当前轮到 Ban", v.out[0])
        self.assertEqual(v.s["step"],0)
        v.r.player("b","ban nm4")
        self.assertEqual(v.s["used"],["NM4"])

    def test_private_and_wrong_side(self):
        for v in [self.match("protect", True), self.match("ban")]:
            v.r.player("a", "b nm4")
            v.r.player("b", "p nm4")
            v.r.player("b", "nm4 prot")
            self.assertFalse(v.s["log"])

    def test_manual_only_records(self):
        v = self.match("pick")
        v.s.update(manual=True, phase="paused", before="draft")
        v.r.player("b", "prot nm4")
        self.assertFalse(v.s["log"])
        v.r.player("b", "NM4 p")
        self.assertEqual(v.s["key"], "NM4")
        self.assertFalse(v.out)

    def test_protected_and_used_maps(self):
        v = self.match("ban")
        v.s["protected"].append("NM4")
        v.s["used"].append("NM3")
        v.r.player("b", "nm4 b")
        v.r.player("b", "ban nm3")
        self.assertFalse(v.s["log"])
        self.assertEqual(draft_call("hd10 Pick", "pick")[0], "HD10")

    def test_random_expiry_announced_once_before_advancing(self):
        for lang in ("zh", "en"):
            for action in ("pick", "ban", "protect"):
                with self.subTest(lang=lang, action=action):
                    v = self.match(action)
                    v.r.c["lang"] = lang
                    v.r.opt[action+"_expire"] = "random"
                    v.s["used"].append("NM1")
                    with patch("autoref.match.engine.secrets.choice", return_value="NM4") as choose:
                        v.r.expire()
                    self.assertNotIn("NM1", choose.call_args.args[0])
                    self.assertEqual(v.s["log"], [["blue", action, "NM4"]])
                    lines = [public_text(m,v.r) for m in v.out]
                    self.assertTrue(lines[0].startswith("[AutoRef] Harunari"))
                    self.assertIn(action.title(),lines[0])
                    self.assertIn("随机选择了 NM4" if lang=="zh" else "Random "+action.title()+": NM4",lines[0])
                    self.assertEqual(sum("NM4" in m and action.title() in m for m in lines),1)

    def test_expiry_without_a_draw_does_not_announce_random_map(self):
        for mode in ("skip","transfer","ref","random"):
            v = self.match("ban")
            v.r.opt["ban_expire"] = mode
            if mode=="random":
                v.r.names.clear()
            v.r.expire()
            self.assertNotIn("Random",str(v.out))
