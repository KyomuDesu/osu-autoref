"""Offline desk and IRC tests. No connection to Bancho is made."""
import unittest
from itertools import permutations
from copy import deepcopy
from autoref.services.chat import Badges
from autoref.desk.rooms import Session
from tests import test_fourteen
from tests import test_beta17


class DeskQueries(unittest.TestCase):
    def setup_room(self,qual=False):
        v=test_beta17.Qualifier17() if qual else test_fourteen.Takeover()
        v.setUp()
        d=v.desk() if qual else v.d
        self.session=Session()
        self.session.running=True
        self.session.nick="Ref"
        d.link=self.session.attach("Ref","fake","","#mp_123")
        d.link.joined=True
        d.link.valid=d._valid
        d.badges=Badges("Ref")
        v.r.is_referee=d.badges.is_referee
        v.r.live=True
        self.v,self.d,self.r,self.s=v,d,v.r,v.s
        self.now=1000
        self.sent=[]

    def test_manual_before_join_is_passive(self):
        for qual in (False, True):
            self.setup_room(qual)
            self.d.online=False
            self.d.await_join=True
            self.d.attach=True
            self.d.restore=False
            self.d.link.joined=False
            self.d.link.requested=self.now-5
            self.d.link.out.put("!mp start 5")
            self.d._do("manual",dict(on=True))
            self.assertTrue(self.s["manual"] and self.d.link.hold)
            self.pump()
            self.assertEqual(self.sent,[])
            self.d.link.joined=True
            self.d._event("@joined","#mp_123")
            self.assertTrue(self.s["manual"] and self.d.link.hold)
            self.assertTrue(self.d.link.manual.empty())
            self.assertTrue(self.d.link.out.empty())
            self.d._event("BanchoBot","All players are ready")
            self.pump()
            self.assertEqual(self.sent,[])
            if qual and getattr(self.d,"lease",None):self.d.lease.close()

    def test_manual_stop_needs_no_privileges(self):
        for qual in (False, True):
            for flag in ("readonly","closing","storage"):
                self.setup_room(qual)
                self.s.update({flag:True,"resume_requested":True})
                self.d._do("manual",dict(on=True))
                self.assertTrue(self.s["manual"] and self.d.link.hold)
                self.assertFalse(self.s.get("resume_requested"))
                self.assertTrue(self.s[flag])

    def pump(self):
        self.now+=1
        self.session.pump(self.sent.append,self.now)
        while not self.d.link.events.empty():
            self.d._event(*self.d.link.events.get_nowait())

    def query(self,cmd="!mp settings"):
        self.d._do("send",dict(m=cmd))
        self.pump()

    def reply(self):
        for msg in ["Room name: Test, History: https://osu.ppy.sh/mp/123",
                    "Beatmap: https://osu.ppy.sh/b/100014 Example",
                    "Team mode: TeamVs, Win condition: ScoreV2",
                    "Active mods: Freemod","Players: 1",
                    "Slot 2  Not Ready https://osu.ppy.sh/u/999 Guest  [Team Blue / Relax]"]:
            self.d._event("BanchoBot",msg)

    def test_ref_list_split(self):
        for target in ("Ref","#mp_123"):
            self.setup_room()
            self.query("!mp listrefs")
            def line(sender,text):
                self.session.route(f":{sender}!x@host PRIVMSG {target} :{text}",self.sent.append)
                self.pump()
            line("BanchoBot","Match referees:")
            line("Player","Imposter")
            line("BanchoBot","Kyomu")
            line("BanchoBot","Ref Two")
            self.assertFalse(self.d.badges.is_referee("Imposter"))
            self.assertTrue(self.d.badges.is_referee("kyomu"))
            self.assertTrue(self.d.badges.is_referee("Ref_Two"))

    def test_isolated_settings(self):
        for qual in (True,False):
            for phase in ("lobby","roll","choice","draft","ready","starting","playing","settle","paused","review","done"):
                if qual and phase in ("draft","choice","roll"):continue
                with self.subTest(qual=qual,phase=phase):
                    self.setup_room(qual)
                    self.s.update(phase=phase,deadline=1500,key="NM1")
                    before=deepcopy(self.s)
                    self.query(" !MP   SeTTings ")
                    self.reply()
                    self.pump()
                    self.assertEqual(self.sent,["PRIVMSG #mp_123 :!mp settings"])
                    self.assertIsNone(self.r.snapshot)
                    for k in ("phase","deadline","key","scores","lineup","results","call","manual","wins","reason","queue","step","counts","check_error"):
                        self.assertEqual(self.s.get(k),before.get(k),k)
                    self.assertEqual(self.s["room_view"]["name"],"Test")

    def test_query_does_not_swallow_score(self):
        self.setup_room()
        self.v.start()
        self.v.bot("The match has started!")
        self.query()
        self.v.bot("Room name: Example, History: https://osu.ppy.sh/mp/123")
        self.v.bot("A finished playing (Score: 550, PASSED).")
        self.v.bot("B finished playing (Score: 400, PASSED).")
        self.v.bot("The match has finished!")
        self.assertEqual(self.s["scores"],{"a":550,"b":400})
        self.v.now+=2
        self.r.tick()
        self.assertEqual(self.s["wins"]["red"],1)
        self.assertIsNone(self.r.snapshot)

    def test_coalesce(self):
        self.setup_room()
        self.query()
        self.query("!MP SETTINGS")
        self.assertEqual(len(self.sent),1)
        self.v.now+=9
        self.query()
        self.assertEqual(len(self.sent),2)
        self.assertIsNone(self.r.snapshot)

    def test_automatic_query_priority(self):
        self.setup_room()
        self.d._do("send",dict(m="!mp settings"))
        self.r.inspect("start")
        self.pump()
        self.pump()
        self.assertEqual(self.sent,["PRIVMSG #mp_123 :!mp settings"])
        self.assertEqual(self.r.snapshot["purpose"],"start")

    def test_existing_room_observe_only(self):
        for qual in (False,True):
            for restore in (False,True):
                self.setup_room(qual)
                self.d.restore=restore
                self.d.attach=not restore
                self.s.update(phase="lobby")
                self.d._event("@joined","#mp_123")
                try:
                    self.pump()
                    self.pump()
                    self.reply()
                    if qual:self.v.t+=180
                    else:self.v.now+=180
                    self.r.tick()
                    self.pump()
                    self.assertTrue(self.s["manual"] and self.d.link.hold)
                    self.assertEqual(self.sent,["PRIVMSG #mp_123 :!mp settings","PRIVMSG #mp_123 :!mp listrefs"])
                    self.assertTrue(self.d.link.out.empty())
                finally:
                    if getattr(self.d,"lease",None):self.d.lease.close()

    def test_unsent_start_rechecks(self):
        for event in ("A changed to Blue.","A changed to team Blue","Changed A to Red.",
                      "A is not ready.","A left the game.","C joined in slot 3 for team Blue.",
                      "Changed match mods to HD","Changed beatmap to https://osu.ppy.sh/b/999999 foo"):
            with self.subTest(event=event):
                self.setup_room()
                self.s.update(phase="starting",key="NM1")
                self.d._send("!mp start 5")
                self.v.bot(event)
                self.pump()
                self.v.now+=3
                self.r.tick()
                self.pump()
                self.assertEqual(self.s["phase"],"ready")
                self.assertEqual(self.sent,["PRIVMSG #mp_123 :!mp settings"])

    def test_start_already_confirmed(self):
        self.setup_room()
        self.v.start()
        self.d.link.out.put("!mp start 5")
        self.v.bot("A is not ready.")
        self.pump()
        self.v.bot("The match has started!")
        self.assertFalse(self.sent)
        self.assertEqual(self.s["phase"],"playing")

    def test_stop_expired_in_queue(self):
        self.start_break()
        self.r.player("b","!timeout")
        self.v.now+=119
        self.d._do("send",dict(m="!unpause"))
        self.v.now+=.8
        self.pump()
        self.assertIsNone(self.r.stop_requested)
        self.v.now+=1
        self.r.tick()
        for _ in range(6):self.pump()
        self.assertEqual(self.sent.count("PRIVMSG #mp_123 :!mp timer 120"),1)
        self.assertFalse(any("aborttimer" in m for m in self.sent))
        self.v.bot("Countdown ends in 2 minutes")
        self.v.bot("Countdown finished")
        self.assertEqual(self.s["extra_active"],"blue")
        self.assertFalse(self.s.get("break_issue"))

    def test_result_event_orders(self):
        events={"F":"The match has finished!","D":"A left the game."}
        for key,name,score in [("A","A",500),("B","B",600),("C","A",800),("X","Guest",900)]:
            events[key]=f"{name} finished playing (Score: {score}, PASSED)."
        for pattern in ("ABF","AABFF","ABCF","AF","ABDF","ABXF"):
            for seq in sorted(set(permutations(pattern))):
                with self.subTest(order="".join(seq)):
                    self.setup_room()
                    self.v.start()
                    self.v.bot("The match has started!")
                    for k in seq:self.v.bot(events[k])
                    for _ in range(20):
                        self.v.now+=1
                        self.r.tick()
                    valid=pattern in ("ABF","AABFF")
                    self.assertEqual(self.s["wins"],dict(red=0,blue=int(valid)))
                    self.assertEqual(self.s["phase"],"draft" if valid else "review")

    def ready_reply(self,issue=""):
        count=9 if issue in ("extra","blue_in_red","guest","red_in_blue") else 7 if issue=="short" else 8
        for m in ["Room name: Test","Beatmap: https://osu.ppy.sh/b/100001 Example",
                  "Team mode: TeamVs, Win condition: ScoreV2",
                  "Active mods: "+("Hidden" if issue=="mods" else "NoFail"),f"Players: {count}"]:
            self.v.bot(m)
        for i in range(count):
            uid=101+i if i<4 else 197+i
            team="Red" if i<4 and not (i==0 and issue=="color") else "Blue"
            if issue=="blue_in_red" and i==8:team="Red"
            if issue=="red_in_blue" and i==8:uid=105
            if issue=="guest" and i==8:uid=999
            if issue=="swap" and i in (0,4):team="Blue" if i==0 else "Red"
            status="Not Ready" if i in {"ready":(0,), "blue":(4,5), "both":(0,4)}.get(issue,()) else "Ready"
            slot=9 if issue=="slot" and not i else i+1
            self.v.bot(f"Slot {slot} {status} https://osu.ppy.sh/u/{uid} P{i}  [Team {team}]")

    def ready_expiry(self,issue="ready",auto=True,counts=None):
        self.setup_room()
        if issue=="slot":
            self.r.c["teams"]={"red":[101,102,103,104],"blue":[201,202,203,204]}
            self.r.teams=self.r.c["teams"]
        self.r.opt.update(auto_team_timeout=auto,force=False)
        self.s.update(phase="ready",key="NM1",deadline=101,counts=counts or {})
        self.v.now+=1.1
        self.r.tick()
        self.pump()
        self.ready_reply(issue)

    def test_auto_charge_one_team(self):
        for issue,team in [("ready","red"),("blue","blue"),("blue_in_red","blue"),("red_in_blue","red"),("color","red"),("slot","red"),("extra","blue"),("short","blue")]:
            self.ready_expiry(issue)
            self.assertEqual(self.s["counts"],{team:1,team+":0":1})
            self.assertFalse(self.s.get("call"))
            self.pump()
            self.assertTrue(self.sent[-1].endswith("!mp timer 120"))
            self.v.bot("Countdown ends in 2 minutes")
            self.assertTrue(self.d._state()["canUnpause"])
            self.assertFalse(self.r.unpause("a"))
            self.v.now+=120
            self.v.bot("Countdown finished")
            self.ready_reply("blue" if team=="red" else "ready")
            self.assertTrue(self.s["ready_issue"])
            self.assertEqual(self.s["counts"],{team:1,team+":0":1})

    def test_repair_mods_before_charge(self):
        for retry in ("","mods"):
            self.ready_expiry("mods")
            self.pump()
            self.assertEqual(sum("!mp mods NF" in m for m in self.sent),1)
            self.assertFalse(self.s.get("ready_issue"))
            self.assertFalse(self.s["counts"])
            self.v.now+=3.1
            self.r.tick()
            self.pump()
            self.assertEqual(self.sent[-1],"PRIVMSG #mp_123 :!mp settings")
            self.ready_reply(retry)
            self.pump()
            self.assertEqual(sum("!mp mods NF" in m for m in self.sent),1)
            self.assertEqual(bool(self.s.get("ready_issue")),bool(retry))
            self.assertEqual(self.s["phase"],"ready" if retry else "starting")
            self.assertFalse(self.s["counts"])

    def test_auto_no_charge(self):
        for issue,counts in [("both",{}),("guest",{}),("swap",{}),("ready",{"red":2}),("blue",{"blue:0":1})]:
            self.ready_expiry(issue,counts=counts.copy())
            self.assertTrue(self.s.get("ready_issue"),issue)
            self.assertEqual(self.s["counts"],counts)
            self.assertFalse(self.s.get("break_pending"))

    def test_desk_charge(self):
        for manual in (False,True):
            self.ready_expiry("both",False)
            self.assertTrue(self.s.get("ready_issue"))
            if manual:self.d._do("manual",dict(on=True))
            data=dict(options=self.d._state()["teamTimeout"],room=self.d.key,team="blue",manual=manual)
            self.d._do("team_timeout",data)
            with self.assertRaises(ValueError):self.d._do("team_timeout",data)
            for _ in range(6):self.pump()
            self.assertEqual(self.sent.count("PRIVMSG #mp_123 :!mp timer 120"),1)
            self.v.bot("Countdown ends in 2 minutes")
            self.assertTrue(self.d._state()["canUnpause"])
            self.assertFalse(self.s.get("call"))
            self.assertEqual(self.s["counts"],{"blue":1,"blue:0":1})
            self.assertEqual(bool(self.s.get("manual")),manual)
            self.assertEqual(self.s["extra_active"],"blue")
            self.assertFalse(self.d._state()["teamTimeout"])
            self.query("!unpause")
            for _ in range(4):self.pump()
            self.assertEqual(self.sent.count("PRIVMSG #mp_123 :!mp aborttimer"),1)
            self.v.bot("Aborted the countdown.")
            self.assertFalse(self.s.get("extra_active"))
            self.assertEqual(self.s["phase"],"paused" if manual else "ready")
            self.assertEqual(bool(self.s.get("manual")),manual)
            self.assertEqual(self.s["counts"]["blue"],1)

    def test_desk_charge_limits(self):
        self.ready_expiry("both",False,{"blue":2,"red:0":1})
        options=self.d._state()["teamTimeout"]
        for t in ("red","blue"):
            self.assertFalse(options[t]["allowed"])
            with self.assertRaises(ValueError):
                self.d._do("team_timeout",dict(options=options,room=self.d.key,team=t,manual=False))
        self.assertTrue(self.s["ready_issue"])
        self.s["key"]="TB"
        self.r.opt["no_tb_timeout"]=True
        self.assertIsNone(self.r.team_timeout_options())

    def test_timeout_ready(self):
        for issue in ("","extra","mods","color","slot","ready","queued","en"):
            with self.subTest(issue=issue):
                self.start_break()
                if issue=="slot":
                    self.r.c["teams"]={"red":[101,102,103,104],"blue":[201,202,203,204]}
                    self.r.teams=self.r.c["teams"]
                if issue=="queued":self.r.player("b","!timeout")
                if issue=="en":self.r.c["lang"]="en"
                self.v.bot("All players are ready!")
                self.ready_reply(issue)
                self.v.bot("All players are ready")
                for _ in range(8):self.pump()
                notices=[m for m in self.sent if "!unpause" in m]
                self.assertEqual(len(notices),int(issue in ("","queued","en")))
                if issue=="queued":self.assertIn("排队",notices[0])
                if issue=="en":self.assertIn("All players are ready",notices[0])
                self.assertFalse(any("!mp start" in m or "!mp team" in m for m in self.sent))
                self.assertEqual(self.s["extra_active"],"red")
                self.assertFalse(self.s.get("call"))

    def test_ready_notice_cancelled_on_leave(self):
        self.start_break()
        self.v.bot("All players are ready")
        self.ready_reply()
        self.v.bot("P1 left the game.")
        for _ in range(5):self.pump()
        self.assertFalse(any("!unpause" in m for m in self.sent))

    def test_timeout_ready_expired_before_send(self):
        self.start_break()
        self.v.bot("All players are ready")
        self.ready_reply()
        self.v.now+=120
        self.v.bot("Countdown finished")
        for _ in range(6):self.pump()
        self.assertFalse(any("!unpause" in m for m in self.sent))

    def test_ready_deadline_lineup(self):
        for issue in ("","extra","color","slot"):
            self.setup_room()
            if issue=="slot":
                self.r.c["teams"]={"red":[101,102,103,104],"blue":[201,202,203,204]}
                self.r.teams=self.r.c["teams"]
            self.s.update(phase="ready",key="NM1",deadline=101)
            self.v.now+=1.1
            self.r.tick()
            self.ready_reply(issue)
            self.assertFalse(self.s.get("call"))
            self.assertEqual(bool(self.s.get("ready_issue")),bool(issue))
            self.assertEqual(self.s["phase"],"ready" if issue else "starting")

    def timed_map(self,seconds=120,fixed=False):
        self.setup_room()
        if fixed:
            self.r.c["teams"]={"red":[101,102,103,104],"blue":[201,202,203,204]}
            self.r.teams=self.r.c["teams"]
        self.r.c["ready_seconds"]=seconds
        self.r.select("NM1")
        for _ in range(12):self.pump()
        self.sent.clear()

    def test_no_early_lineup_poll(self):
        for seconds in (90,120,150):
            self.timed_map(seconds)
            for i in range(1,seconds):
                self.v.now+=1
                if i==seconds-30:self.v.bot("Countdown ends in 30 seconds")
                self.r.tick()
                self.pump()
            self.assertFalse(any("!mp settings" in m for m in self.sent))
            self.v.now+=1
            self.r.tick()
            self.pump()
            self.assertEqual(sum("!mp settings" in m for m in self.sent),1)
            self.ready_reply("color")
            self.assertTrue(self.s.get("ready_issue"))
            self.v.bot("Countdown finished")
            self.assertEqual(sum(x[1][0]=="ready expired" for x in self.s["audit"]),1)

    def test_silent_early_change_then_ready(self):
        for issue in ("color","extra","short","guest","ready"):
            self.timed_map()
            self.v.now+=90
            self.v.bot("All players are ready")
            self.pump()
            self.ready_reply(issue)
            self.pump()
            self.assertEqual(self.sent,["PRIVMSG #mp_123 :!mp settings"])
            self.assertFalse(self.s.get("call"))
            self.v.now+=5
            self.v.bot("All players are ready")
            self.pump()
            self.ready_reply()
            self.pump()
            self.assertEqual(self.sent[-1],"PRIVMSG #mp_123 :!mp start 5")

    def test_delayed_seating_receipt(self):
        self.timed_map(fixed=True)
        for _ in range(2):
            self.v.now+=6
            self.v.bot("All players are ready")
            self.pump()
            self.ready_reply("color")
            self.pump()
            self.assertFalse(self.s.get("call"))
        self.assertEqual(self.sent.count("PRIVMSG #mp_123 :!mp team #101 red"),1)
        self.v.now+=108
        self.r.tick()
        self.pump()
        self.ready_reply()
        self.assertEqual(self.s["phase"],"starting")

    def test_deadline_replaces_inflight_lineup(self):
        self.timed_map()
        self.v.now+=119
        self.v.bot("All players are ready")
        self.pump()
        self.v.now+=1
        self.r.tick()
        self.ready_reply("color")
        self.assertFalse(self.s.get("call"))
        self.v.now+=3
        self.r.tick()
        self.pump()
        self.ready_reply()
        self.assertEqual(self.s["phase"],"starting")

    def test_timeout_extends_lineup_deadline(self):
        self.timed_map()
        self.r.player("a","!timeout")
        self.v.now+=120
        self.r.tick()
        for _ in range(4):self.pump()
        self.v.bot("Countdown ends in 2 minutes")
        self.v.bot("All players are ready")
        self.pump()
        self.ready_reply("color")
        self.assertFalse(self.s.get("call"))
        self.v.now+=120
        self.v.bot("Countdown finished")
        self.pump()
        self.ready_reply("color")
        self.assertTrue(self.s.get("ready_issue"))

    def test_recheck_or_ready_after_expiry(self):
        for trigger in ("button","event"):
            self.ready_expiry("both",False)
            self.assertEqual(self.s["ready_issue"]["unready"],["P0","P4"])
            self.assertFalse(self.s.get("call"))
            self.assertEqual(self.s["phase"],"ready")
            self.v.now+=4
            self.d._do("recheck",{})
            self.assertTrue(self.d._state()["rechecking"])
            self.pump()
            self.ready_reply("ready")
            self.assertEqual(self.s["ready_issue"]["unready"],["P0"])
            self.assertFalse(self.d._state()["rechecking"])
            self.v.now+=4
            if trigger=="button":self.d._do("recheck",{})
            else:self.v.bot("All players are ready")
            self.pump()
            self.ready_reply()
            self.pump()
            self.assertFalse(self.s.get("ready_issue"))
            self.assertEqual(self.sent.count("PRIVMSG #mp_123 :!mp start 5"),1)

    def test_ready_during_inflight_settings(self):
        for during_expiry in (True,False):
            if during_expiry:
                self.timed_map()
                self.v.now+=120
                self.r.tick()
            else:
                self.ready_expiry("both",False)
                self.v.now+=4
                self.d._do("recheck",{})
            self.pump()
            self.v.bot("Room name: Test")
            self.v.bot("Players: 2")
            self.v.bot("Slot 1 Not Ready https://osu.ppy.sh/u/101 A [Team Red]")
            self.v.bot("All players are ready!")
            self.v.bot("Slot 2 Ready https://osu.ppy.sh/u/201 B [Team Blue]")
            self.assertFalse(self.s.get("call"))
            self.assertFalse(self.s.get("counts"))
            self.v.now+=3.1
            self.r.tick()
            self.pump()
            self.assertEqual(self.r.snapshot["purpose"],"start")
            self.ready_reply()
            self.v.bot("All players are ready!")
            self.pump()
            self.assertEqual(self.sent.count("PRIVMSG #mp_123 :!mp start 5"),1)
            self.assertFalse(self.s.get("ready_issue"))

    def test_ready_immediately_after_expiry(self):
        self.ready_expiry("both",False)
        self.v.bot("All players are ready")
        self.v.bot("All players are ready!")
        self.v.now+=3.1
        self.r.tick()
        self.pump()
        self.ready_reply()
        self.pump()
        self.assertEqual(self.sent.count("PRIVMSG #mp_123 :!mp start 5"),1)
        self.assertEqual(self.s["phase"],"starting")

    def test_recheck_colour_once(self):
        self.ready_expiry("color",False)
        self.assertEqual(self.s["ready_issue"]["colour"],["P0"])
        self.pump()
        self.v.now+=4
        self.r.tick()
        self.pump()
        self.ready_reply("color")
        self.pump()
        self.assertEqual(self.sent.count("PRIVMSG #mp_123 :!mp team #101 red"),1)
        self.assertFalse(self.s.get("call"))
        self.v.bot("P0 changed to Red.")
        self.v.now+=4
        self.r.tick()
        self.pump()
        self.ready_reply()
        self.pump()
        self.assertEqual(self.s["phase"],"starting")

    def test_ref_still_interrupts_ready_banner(self):
        self.ready_expiry("both",False)
        self.d._event("P0","!ref")
        self.assertTrue(self.s.get("call"))
        self.assertEqual(self.s["phase"],"paused")
        self.assertRaises(ValueError,self.d._do,"recheck",{})

    def test_commands(self):
        self.setup_room()
        self.query("!MP LISTREFS")
        self.query("!mp listrefs")
        self.assertEqual(self.sent,["PRIVMSG #mp_123 :!mp listrefs"])
        for command in ["!mp start","!mp timer 90","!mp aborttimer","!mp close","!mp settings foo","!mp listrefs !mp start","/join","!mp settings\n!mp start","!mp team #1 red","!mp map 123","!mp abort","!mp addref player"]:
            with self.assertRaises(ValueError):self.query(command)

    def start_break(self):
        self.setup_room()
        self.s.update(phase="ready",key="NM1",deadline=0)
        self.r.player("a","!timeout")
        self.pump()
        self.v.bot("Countdown ends in 2 minutes")
        self.assertTrue(self.d._state()["canUnpause"])
        self.sent.clear()

    def test_ref_stop_auto(self):
        self.start_break()
        self.r.player("b","!timeout")
        self.query("!UNPAUSE")
        self.assertEqual(self.sent,["PRIVMSG #mp_123 :!mp aborttimer"])
        self.assertFalse(self.d._state()["canUnpause"])
        self.v.bot("Aborted the countdown.")
        self.assertEqual(self.s["break_pending"][:2],["blue",120])
        self.assertFalse(self.s.get("manual"))

    def test_stale_timer(self):
        self.start_break()
        self.d._do("send",dict(m="!unpause"))
        self.s["room_view"].update(clock="start",status="starting")
        self.pump()
        self.assertFalse(any("!mp aborttimer" in m for m in self.sent))

    def test_no_timeout(self):
        self.setup_room()
        self.s.update(phase="ready",deadline=150)
        with self.assertRaises(ValueError):self.query("!unpause")
        self.assertFalse(self.sent)

    def test_ref_stop_qual(self):
        self.setup_room(True)
        self.r.begin()
        self.v.verify([1,2],ready=False)
        self.r.player("P1","!timeout")
        for _ in range(5):self.pump()
        self.d._event("BanchoBot","Countdown ends in 2 minutes")
        self.assertTrue(self.d._state()["canUnpause"])
        self.d._event("BanchoBot","All players are ready")
        self.v.verify([1,2])
        for _ in range(3):self.pump()
        self.assertTrue(any("!unpause" in text for text in self.sent))
        self.sent.clear()
        self.query("!unpause")
        self.assertEqual(self.sent,["PRIVMSG #mp_123 :!mp aborttimer"])
        self.d._event("BanchoBot","Aborted the countdown.")
        self.assertEqual(self.s["phase"],"ready")
