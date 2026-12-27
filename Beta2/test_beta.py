from unittest import TestCase
from pathlib import Path
from guide import build_rooms,title
from referee import load
from engine import Engine

class Beta(TestCase):
    def setUp(self):
        self.now=100
        self.out=[]
        self.c=load(Path(__file__).with_name("qual.json"))
        self.c.update(arrival=60,late="auto")
        self.r=Engine(self.c,self.out.append,clock=lambda:self.now)
        self.r.names={"p":101}
        self.r.setup()
        self.s=self.r.s

    def test_rooms(self):
        rooms=build_rooms("A4 B8 C12","EX EX1")
        self.assertEqual(len(rooms),26)
        self.assertEqual(title("LDC S2",rooms[23]),"!mp make LDC S2: (Qualifiers) vs (Lobby C12)")
        self.assertRaises(ValueError,build_rooms,"A4","A2")

    def test_ref(self):
        self.r.begin()
        self.r.player("p","!ref")
        self.assertEqual(self.s["phase"],"paused")
        self.assertIn("!mp aborttimer",self.out)
        self.now+=300
        self.r.tick()
        self.r.player("p","!resume")
        self.assertEqual(self.s["phase"],"paused")
        self.r.release()
        self.assertEqual(self.s["phase"],"ready")
        self.assertEqual(self.r.remaining(),90)

    def test_help_in_play(self):
        self.r.begin()
        self.s.update(phase="playing",lineup={"p":dict(uid=101,ez=False)})
        self.r.arm(0)
        self.r.player("p","!ref")
        self.r.system("p finished playing (Score: 4321, PASSED).")
        self.r.system("The match has finished!")
        self.assertEqual(self.s["phase"],"paused")
        self.r.release()
        self.now+=11
        self.r.tick()
        self.assertEqual(self.s["results"][0]["totals"]["players"],4321)

    def test_non_captain_help(self):
        c=load(Path(__file__).with_name("match.json"))
        r=Engine(c,self.out.append)
        r.names={"sub":108,"unlisted":456}
        r.player("unlisted","!ref")
        self.assertNotIn("call",r.s)
        r.player("sub","!REF")
        self.assertEqual(r.s["call"],"sub")

    def test_arrival(self):
        self.now+=60
        self.r.tick()
        self.assertEqual(self.s["phase"],"paused")
        self.now+=120
        self.r.tick()
        self.assertEqual(self.s["phase"],"lobby")
        self.assertFalse(self.s["counts"])
        self.assertNotIn("!mp start 5",self.out)

    def test_ask(self):
        self.c["late"]="ask"
        self.r.begin()
        self.r.opt["force"]=True
        self.now+=90
        self.r.tick()
        self.assertFalse(self.s["forced"])
        self.r.player("p","!timeout")
        self.assertEqual(self.s["phase"],"paused")
        self.assertEqual(self.s["counts"]["101"],1)

    def test_missing_roster(self):
        self.r.begin()
        self.r.opt["force"]=True
        self.r.verify(dict(purpose="start",rows={"p":dict(uid=101,ready=True)},id="100001",mods={"NF"},mode="teammode:headtohead,wincondition:scorev2"))
        self.assertEqual(self.s["phase"],"ready")
        self.assertNotIn("!mp start 5",self.out)

    def test_before_snapshot(self):
        self.r.player("b","!ref")
        self.r.verify(dict(purpose="sync",rows={"b":dict(uid=102)}))
        self.assertEqual(self.s["call"],"b")
