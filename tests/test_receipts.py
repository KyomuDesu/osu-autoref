"""Replay IRC sequences with deterministic clocks and no live room."""
import unittest
from unittest.mock import patch
from tests import test_live16
from tests import test_room_sync
from tests import test_studio
from autoref.desk.room_state import observe


class Rolls(unittest.TestCase):
    def setUp(self):
        self.v=test_studio.Studio()
        self.v.setUp()
        self.r=self.v.r
        self.s=self.r.s
        self.r.c["order"]="choice"
        self.r.begin()

    def roll(self,name,num,command="!roll"):
        self.r.player(name,command)
        self.r.system(f"{name} rolls {num} point(s).")

    def test_explicit_range_and_repeat(self):
        self.roll("a",71,"!ROLL 100 ")
        self.roll("a",95)
        self.roll("b",47,"!roll   100")
        self.assertEqual(self.s["rolls"],{"red":71,"blue":47})
        self.assertEqual(self.s["phase"],"choice")

    def test_foreign_roll_cannot_extend_time(self):
        self.v.now+=40
        for name in ("spectator","a"):
            self.r.system(name+" rolls 50 point(s).")
        self.roll("b",77,"!roll 1000")
        self.roll("a",30,"!roll 50")
        self.assertFalse(self.s["rolls"])
        self.assertEqual(self.r.remaining(),5)

    def test_invalid_receipt_consumes_request(self):
        self.roll("a",123)
        self.r.system("a rolls 72 point(s).")
        self.assertFalse(self.s["rolls"])

    def test_mixed_requests_in_either_order(self):
        for before,after in [("!roll","!roll 1000"),("!roll 50","!roll")]:
            self.r.player("a",before)
            self.r.player("a",after)
            for num in (49,37):
                self.r.system(f"a rolls {num} point(s).")
            self.assertFalse(self.s["rolls"])
        self.roll("a",1)
        self.assertEqual(self.s["rolls"],{"red":1})

    def test_old_echo_after_ref(self):
        self.r.player("a","!roll")
        self.r.player("b","!ref")
        self.r.release()
        self.r.system("a rolls 97 point(s).")
        self.assertFalse(self.s["rolls"])
        self.roll("a",24)
        self.assertEqual(self.s["rolls"],{"red":24})

    def test_old_echo_after_manual(self):
        self.r.player("a","!roll")
        self.r.manual(True)
        self.r.manual(False)
        self.r.system("a rolls 91 point(s).")
        self.assertFalse(self.s["rolls"])

    def test_expired_echo(self):
        self.r.player("a","!roll")
        self.v.now+=11
        self.r.system("a rolls 70 point(s).")
        self.assertFalse(self.s["rolls"])
        self.assertEqual(self.r.remaining(),34)

    def test_auto_tie_gives_both_new_turn(self):
        self.roll("b",50)
        self.v.now+=45
        with patch("autoref.match.engine.secrets.randbelow",return_value=49) as rand:
            self.r.tick()
            rand.assert_called_once()
        self.assertFalse(self.s["rolls"])
        self.assertEqual(self.r.remaining(),45)
        self.roll("a",41)
        self.roll("b",88)
        self.assertEqual(self.s["deciders"]["pick"],"blue")

    def test_private_protect_when_second_team_lost_its_turn(self):
        r,s=self.r,self.s
        r.c.update(protect_first="private",draft="protectA protectB banA banB pickA pickB")
        s.update(first=dict(pick="red",ban="red"),lost_protects={"blue":1})
        r.advance()
        s["log"].append(["red","protect","NM1"])
        s["protected"].append("NM1")
        self.assertIsNone(r.protect_pair(s["log"]))
        s["step"]+=1
        r.advance()
        self.assertEqual(sum(m.startswith("Protect |") and "NM1" in m and "Skip" in m for m in self.v.out),1)
        self.assertEqual(s["action"],"ban")

    def test_no_ban_needs_only_pick_order(self):
        self.r.c.update(roll_policy="paired",draft="pickA pickB")
        self.roll("a",100)
        self.roll("b",10)
        self.r.player("a","first")
        self.assertEqual(self.s["phase"],"draft")
        self.assertEqual(self.s["turn"],"red")


class RoomReceipts(unittest.TestCase):
    def test_correct_settings_then_change(self):
        for change in ("One is not ready.","Changed match mods to Hidden",
                       "Changed beatmap to https://osu.ppy.sh/b/888 Test",
                       "Changed match settings to TeamVs"):
            with self.subTest(change=change):
                v=test_room_sync.RoomSync()
                v.setUp()
                event=v.event
                def inject(msg):
                    if msg.startswith("Slot 2"):event(change)
                    event(msg)
                v.event=inject
                v.settings()
                self.assertNotIn("!mp start 5",v.out)
                self.assertIsNone(v.r.last_check)
                v.event=event
                v.settings()
                self.assertEqual(v.out.count("!mp start 5"),1)

    def test_makeup_echo_cannot_fill_last_regular_map(self):
        v=test_live16.Live()
        v.setUp()
        v.r.begin()
        for _ in range(3):v.play([1,2],dc=[2])
        v.play([2])
        v.r.system("P2 finished playing (Score: 100, PASSED).")
        self.assertFalse(v.s.get("call"))
        self.assertEqual([j["index"] for j in v.s["queue"]],[1,2])
        self.assertEqual(v.s["results"][2]["pending"],[2])
        v.r.system("P2 finished playing (Score: 101, PASSED).")
        self.assertTrue(v.s.get("call"))
        self.assertEqual(v.s["results"][2]["pending"],[2])

    def test_last_timeout_same_with_server_or_local_expiry(self):
        for receipt in (True,False):
            v=test_studio.Studio()
            v.setUp()
            r,s=v.r,v.s
            s.update(phase="ready",key="NM1",deadline=0)
            r.player("a","!timeout")
            v.now+=120
            if receipt:r.system("Countdown finished")
            else:r.tick()
            self.assertTrue(s.get("ready_check"))
            self.assertEqual(v.out.count("!mp settings"),1)
            self.assertEqual(r.remaining(),15)

    def test_old_timer_receipt_does_not_cancel_current(self):
        v=test_studio.Studio()
        v.setUp()
        r,s=v.r,v.s
        s.update(phase="ready",key="NM1",deadline=0)
        r.player("a","!timeout")
        observe(r,"Countdown ends in 2 minutes")
        r.system("Countdown ends in 2 minutes")
        v.now+=1
        observe(r,"Countdown finished")
        r.system("Countdown finished")
        self.assertEqual(s["room_view"]["until"]-v.now,119)
        self.assertEqual(s["extra_active"],"red")
