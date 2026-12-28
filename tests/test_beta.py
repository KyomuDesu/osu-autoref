from unittest import TestCase
from pathlib import Path
from autoref.desk.guide import build_rooms,title
from autoref.match.referee import load
from autoref.match.engine import Engine

class Beta(TestCase):
    def test_manual_hold(self):
        self.r.begin()
        self.r.manual(True)
        self.now+=600
        self.r.tick()
        self.r.system("All players are ready")
        self.assertEqual(self.s["phase"],"paused")
        self.assertNotIn("!mp start 5",self.out)
        self.r.manual(False)
        self.assertEqual(self.s["phase"],"ready")
        self.assertEqual(self.r.remaining(),90)

    def test_existing_room(self):
        from autoref.services.connection import room_channel
        for entry in ("123","#mp_123","https://osu.ppy.sh/mp/123","https://osu.ppy.sh/community/matches/123"):
            self.assertEqual(room_channel(entry),"#mp_123")
        self.assertRaises(ValueError,room_channel,"A1")

    def test_join_before_create(self):
        import socket
        from autoref.services.connection import Link
        from unittest.mock import patch
        client,server=socket.socketpair()
        server.settimeout(3)
        with server,server.makefile("rb") as stream,patch("autoref.services.connection.socket.create_connection",return_value=client):
            link=Link("Ref","dummy","!mp make Test",None)
            try:
                for i in range(3):
                    stream.readline()
                server.sendall(b":cho 001 Ref :Welcome\r\n")
                self.assertIn(b"!mp make Test",stream.readline())
                server.sendall(b":Ref!r@b JOIN :#mp_42\r\n:BanchoBot!b@b PRIVMSG Ref :Created the tournament match https://osu.ppy.sh/mp/42 Test\r\n")
                events=[link.events.get(timeout=2) for _ in range(4)]
                self.assertEqual(events[-1],("@joined","#mp_42"))
                link.out.put("!mp invite #101")
                self.assertEqual(stream.readline(),b"PRIVMSG #mp_42 :!mp invite #101\r\n")
            finally:
                link.stop.set()

    def setUp(self):
        self.now=100
        self.out=[]
        self.c=load(Path(__file__).parent/"fixtures"/"qual.json")
        self.c.update(late="auto")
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
        c=load(Path(__file__).parent/"fixtures"/"match.json")
        r=Engine(c,self.out.append)
        r.names={"sub":108,"unlisted":456}
        r.player("unlisted","!ref")
        self.assertNotIn("call",r.s)
        r.player("sub","!REF")
        self.assertEqual(r.s["call"],"sub")

    def test_arrival(self):
        self.now+=60
        self.r.tick()
        self.assertEqual(self.s["phase"],"lobby")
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
