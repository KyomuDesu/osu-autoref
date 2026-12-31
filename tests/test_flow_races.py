"""Offline regressions for interleaved Bancho messages and referee actions."""
import unittest
from tests import test_studio
from studio import Desk
from autoref.desk.room_state import observe


class Races(unittest.TestCase):
    def setUp(self):
        self.v = test_studio.Studio()
        self.v.setUp()
        self.r, self.s = self.v.r, self.v.s
        self.d = Desk.__new__(Desk)
        self.d.ref = self.r
        self.d.online = True

    def test_draft_permission_does_not_grant_timeout(self):
        self.r.opt.update(team_ban=True, team_pick=True, team_timeout=False)
        self.r.names["mate"] = 202
        self.r.teams["blue"].append(202)
        self.r.begin()
        self.r.player("mate", "!timeout")
        self.assertFalse(self.s.get("extra_time"))
        self.assertEqual(self.s["counts"].get("blue",0),0)
        self.r.player("mate","NM1")
        self.assertIn("NM1",self.s["used"])

    def test_old_map_after_new_selection(self):
        self.r.select("NM1")
        old = self.v.out[0]
        self.assertTrue(self.d._valid(old))
        self.r.select("HD1")
        self.assertFalse(self.d._valid(old))

    def test_delayed_commands_during_play(self):
        self.r.select("NM1")
        self.s["phase"]="playing"
        for command in self.v.out[:2]:
            with self.subTest(command=command):
                self.assertFalse(self.d._valid(command))

    def test_ref_during_confirmed_countdown(self):
        self.s.update(phase="starting",start_sent=True,key="NM1")
        observe(self.r,"Match starts in 5 seconds.")
        self.r.player("a","!ref")
        self.assertEqual(self.s["phase"],"starting")
        self.assertTrue(self.s["call"])
        self.assertNotEqual(observe(self.r,"The match has started!"),"external")
        self.r.system("The match has started!")
        self.assertEqual(self.s["phase"],"playing")

    def test_ref_before_countdown(self):
        self.s.update(phase="starting",key="NM1")
        self.r.player("a","!ref")
        self.assertFalse(self.d._valid("!mp start 5"))
        self.assertEqual(self.s["before"],"ready")

    def test_handoff_keeps_score_evidence(self):
        self.r.live=True
        self.s.update(phase="playing",key="NM1",started=1,deadline=0,incident=[],
                      lineup={"a":dict(uid=101,ez=False),"b":dict(uid=201,ez=False)},scores={})
        self.r.manual(True)
        self.r.system("A finished playing (Score: 500, PASSED).")
        self.v.now+=19
        self.r.manual(False)
        self.r.system("B finished playing (Score: 600, PASSED).")
        self.r.system("The match has finished!")
        self.v.now+=2
        self.r.tick()
        self.assertEqual(self.s["phase"],"review")
        self.assertFalse(self.s["results"])

    def test_duplicate_finish_while_waiting_for_other_score(self):
        self.s.update(phase="playing",key="NM1",started=1,deadline=0,incident=[],
                      lineup={"a":dict(uid=101,ez=False),"b":dict(uid=201,ez=False)},scores={})
        for _ in range(2):
            self.r.system("A finished playing (Score: 500, PASSED).")
            self.r.system("The match has finished!")
        self.assertEqual(self.s["phase"],"settle")
        self.assertFalse(self.s["results"])

    def test_qualifier_previous_receipt_during_next_countdown(self):
        from tests import test_live16
        v=test_live16.Live()
        v.setUp()
        v.short([1,2])
        v.play([1,2])
        v.verify([1,2])
        self.assertEqual(v.s["phase"],"starting")
        v.r.system("P1 finished playing (Score: 100, PASSED).")
        self.assertFalse(v.s.get("call"))
        self.assertFalse(v.s["scores"])
        v.r.system("P1 finished playing (Score: 777, PASSED).")
        self.assertTrue(v.s.get("call"))
        self.assertFalse(v.s["scores"])

    def test_all_scores_under_manual_control_still_need_audit(self):
        self.r.live=True
        self.s.update(phase="playing",key="NM1",started=1,deadline=0,incident=[],
                      lineup={"a":dict(uid=101,ez=False),"b":dict(uid=201,ez=False)},scores={})
        self.r.manual(True)
        self.r.system("A finished playing (Score: 500, PASSED).")
        self.v.now+=20
        self.r.system("B finished playing (Score: 600, PASSED).")
        self.r.system("The match has finished!")
        self.assertFalse(self.s["results"])
        self.assertFalse(self.v.out)
        self.r.manual(False)
        self.v.now+=2
        self.r.tick()
        self.assertEqual(self.s["phase"],"review")

    def test_late_score_after_finish_during_manual_control(self):
        self.r.live=True
        self.s.update(phase="playing",key="NM1",started=1,deadline=0,incident=[],
                      lineup={"a":dict(uid=101,ez=False),"b":dict(uid=201,ez=False)},scores={})
        self.r.manual(True)
        self.r.system("A finished playing (Score: 500, PASSED).")
        self.r.system("The match has finished!")
        self.v.now+=20
        self.r.system("B finished playing (Score: 600, PASSED).")
        self.assertFalse(self.s["results"])
        self.assertFalse(self.v.out)
        self.r.manual(False)
        self.v.now+=2
        self.r.tick()
        self.assertEqual(self.s["phase"],"review")

    def test_member_can_still_call_when_allowed(self):
        self.r.opt.update(team_ban=False,team_pick=False,team_timeout=True)
        self.r.names["mate"]=202
        self.r.teams["blue"].append(202)
        self.r.begin()
        self.r.player("mate","!timeout")
        self.assertEqual(self.s["counts"]["blue"],1)

    def resolve_unknown(self,uid):
        self.r.snapshot=None
        self.r.verify(dict(purpose="sync",rows={"newname":dict(uid=uid,ready=False)}))

    def test_timeout_lookup_cannot_cross_ban_turn(self):
        self.r.begin()
        self.r.player("newname","!timeout")
        self.r.player("b","NM1")
        self.assertEqual(self.s["phase"],"draft")
        self.assertIn("NM1",self.s["used"])
        self.resolve_unknown(101)
        self.assertFalse(self.s.get("extra_time"))
        self.assertFalse(self.s["counts"].get("red"))

    def test_timeout_lookup_current_turn(self):
        self.r.begin()
        self.r.player("newname","!timeout")
        self.resolve_unknown(101)
        self.assertEqual(self.s["counts"]["red"],1)

    def test_non_player_does_not_repeat_identity_query(self):
        self.r.begin()
        self.r.player("newname","!ref")
        self.resolve_unknown(999)
        self.assertFalse(self.r.pending_calls)
        self.assertFalse(self.s.get("call"))

    def test_ref_lookup_survives_turn_change(self):
        self.r.begin()
        self.r.player("newname","!ref")
        self.r.player("b","NM1")
        self.resolve_unknown(101)
        self.assertTrue(self.s.get("call"))

    def test_ref_between_network_write_and_local_echo(self):
        from tests.test_desk_queries import DeskQueries
        v=DeskQueries()
        v.setup_room()
        v.s.update(phase="starting",key="NM1")
        v.d._send("!mp start 5")
        v.session.pump(v.sent.append,v.now+1)
        self.assertTrue(v.d.link.start_sent)
        self.assertFalse(v.s.get("start_sent"))
        v.d._event("A","!ref")
        self.assertTrue(v.s.get("call"))
        self.assertEqual(v.s["phase"],"starting")
        v.pump()
        v.v.bot("The match has started!")
        self.assertEqual(v.s["phase"],"playing")
        self.assertEqual(v.sent.count("PRIVMSG #mp_123 :!mp start 5"),1)


class QualifierHandoffs(unittest.TestCase):
    def setUp(self):
        from tests.test_live16 import Live
        v=self.v=Live()
        v.setUp()
        self.r,self.s=v.r,v.s
        self.r.begin()
        self.start()

    def start(self):
        self.v.verify([1,2])
        self.assertEqual(self.s["phase"],"starting")
        self.r.system("The match has started!")

    def score(self,n,value):
        self.r.system(f"P{n} finished playing (Score: {value}, PASSED).")

    def handoff(self):
        self.r.system("The match has finished!")
        self.assertFalse(self.s["results"])
        self.r.manual(False)
        self.v.tick(30)

    def test_manual_score_conflict(self):
        self.score(1,100)
        self.r.manual(True)
        self.score(1,101)
        self.score(2,200)
        self.handoff()
        self.assertFalse(self.s["results"])
        self.assertTrue(self.s.get("conflict"))

    def test_manual_score_repeat(self):
        self.r.manual(True)
        self.score(1,100)
        self.score(1,100)
        self.score(2,200)
        self.handoff()
        self.assertEqual(self.s["results"][0]["totals"]["players"],300)

    def test_conflict_approval_does_not_carry_to_replay(self):
        self.score(1,100)
        self.score(1,101)
        self.r.system("The match has finished!")
        self.r.release()
        self.v.tick(30)
        self.assertEqual(self.s["phase"],"review")
        self.r.release()
        self.r.enqueue_missing(True)
        self.r.release()
        self.r.replay("Replay")
        self.start()
        self.score(1,100)
        self.r.system("The match has finished!")
        self.v.tick(30)
        self.assertFalse(self.s["results"])
        self.assertEqual(self.s["phase"],"review")

    def test_manual_dc_counts_missing_only_after_finish(self):
        self.r.manual(True)
        self.r.system("P1 left the game.")
        self.score(2,100)
        self.handoff()
        self.assertEqual(self.s["results"][0]["pending"],[1])

    def test_unknown_score_survives_simple_release(self):
        self.score(1,100)
        self.score(2,200)
        self.score(3,300)
        self.assertTrue(self.s.get("call"))
        self.r.release()
        self.r.system("The match has finished!")
        self.v.tick(30)
        self.assertFalse(self.s["results"])
        self.assertEqual(self.s["phase"],"review")

    def test_manual_unknown_score_does_not_pass_verification(self):
        self.r.manual(True)
        self.score(1,100)
        self.score(2,200)
        self.score(3,300)
        self.handoff()
        self.assertFalse(self.s["results"])
        self.assertTrue(self.s.get("call"))


class InterruptedTimers(unittest.TestCase):
    def setUp(self):
        self.v=test_studio.Studio()
        self.v.setUp()
        self.r,self.s=self.v.r,self.v.s
        self.s.update(phase="ready",key="NM1",deadline=0)
        self.r.live=True
        self.r.player("a","!timeout")
        self.s["break_sent"]=True
        self.receipt("Countdown ends in 2 minutes")
        self.v.now+=30

    def receipt(self,msg):
        observe(self.r,msg)
        self.r.system(msg)

    def test_tech_inside_player_timeout(self):
        self.r.player("b","!timeout")
        self.r.tech()
        self.receipt("Countdown aborted")
        self.assertFalse(self.s.get("break_issue"))
        self.v.now+=200
        self.r.tick()
        self.assertEqual(self.s["phase"],"paused")
        self.r.tech()
        self.assertEqual(self.v.out.count("!mp timer 90"),1)
        self.s["break_sent"]=True
        self.receipt("Countdown ends in 1 minute and 30 seconds.")
        self.assertEqual(self.s["break_owner"],101)
        self.assertEqual(self.s["counts"]["red"],1)
        self.assertTrue(self.r.unpause("a"))
        self.receipt("Countdown aborted")
        self.assertEqual(self.s["break_pending"][:2],["blue",120])

    def test_shorter_timer_replaces_timeout(self):
        self.receipt("Countdown ends in 5 seconds.")
        self.v.now+=6
        self.r.tick()
        self.assertTrue(self.s.get("break_issue"))
        self.assertFalse(self.s.get("ready_check"))

    def test_tech_exactly_at_expiry(self):
        self.v.now+=90
        self.r.tech()
        self.v.now+=20
        self.r.tech()
        self.v.now+=2
        self.r.tick()
        self.assertFalse(self.s.get("extra_active"))
        self.assertTrue(self.s.get("ready_check"))

    def test_normal_time_warning(self):
        self.v.now+=60
        self.receipt("Countdown ends in 30 seconds.")
        self.assertFalse(self.s.get("break_issue"))
        self.assertEqual(self.r.remaining(),30)


class QueuedTimers(unittest.TestCase):
    def setUp(self):
        from tests.test_desk_queries import DeskQueries
        v=self.v=DeskQueries()
        v.setup_room()
        self.s,self.r=v.s,v.r
        self.s.update(phase="ready",key="NM1",deadline=0)
        while not v.d.link.out.empty():v.d.link.out.get_nowait()
        self.r.player("a","!timeout")

    def test_replaced_pending_timer_not_sent_twice(self):
        self.r.tech()
        self.r.tech()
        for _ in range(10):self.v.pump()
        self.assertEqual(self.v.sent.count("PRIVMSG #mp_123 :!mp timer 120"),1)

    def test_abort_receipt_before_new_timer_sent(self):
        self.v.pump()
        self.v.v.bot("Countdown ends in 2 minutes")
        self.v.v.now+=30
        self.r.tech()
        self.r.tech()
        self.v.pump()
        self.v.v.bot("Countdown aborted")
        for _ in range(10):self.v.pump()
        self.assertEqual(self.v.sent.count("PRIVMSG #mp_123 :!mp timer 90"),1)
