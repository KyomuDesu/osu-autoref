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
