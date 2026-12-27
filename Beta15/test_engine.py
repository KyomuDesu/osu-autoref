import unittest
import json
import io
from unittest.mock import patch
from pathlib import Path
from engine import Engine
from referee import load
import osu_api

class Match(unittest.TestCase):
    def test_mock_bancho(self):
        import socket
        from connection import Link
        client,server=socket.socketpair()
        server.settimeout(4)
        with server,server.makefile("rb") as stream,patch("connection.socket.create_connection",return_value=client):
            link=Link("Test Ref","fake","!mp make Test",None)
            try:
                self.assertEqual(stream.readline(),b"PASS fake\r\n")
                self.assertEqual(stream.readline(),b"NICK Test_Ref\r\n")
                self.assertTrue(stream.readline().startswith(b"USER Test_Ref "))
                server.sendall(b":cho.ppy.sh 001 Test_Ref :Welcome\r\n")
                self.assertEqual(stream.readline(),b"PRIVMSG BanchoBot :!mp make Test\r\n")
                server.sendall(b":BanchoBot!a@b PRIVMSG Test_Ref :Created the tournament match https://osu.ppy.sh/mp/123 Test\r\n")
                self.assertEqual(stream.readline(),b"JOIN #mp_123\r\n")
                server.sendall(b":Test_Ref!a@b JOIN :#mp_123\r\nPING :42\r\n")
                self.assertEqual(stream.readline(),b"PONG :42\r\n")
                link.out.put("!mp settings")
                self.assertEqual(stream.readline(),b"PRIVMSG #mp_123 :!mp settings\r\n")
                server.sendall(b":Bad!a@b PRIVMSG #mp_2 :pick NM1\r\n:Good!a@b PRIVMSG #mp_123 :pick NM2\r\n")
                for name in ["•","•","•","•","@joined","→","Good"]:
                    self.assertEqual(link.events.get(timeout=2)[0],name)
            finally:
                link.stop.set()

    def setUp(self):
        self.now=100
        self.out=[]
        self.c=load(Path(__file__).with_name("match.json"))
        self.c["multipliers"]={"103":"1.10"}
        self.r=r=Engine(self.c,self.out.append,clock=lambda:self.now)
        self.s=s=r.s
        r.names={"a":101,"b":201}
        s.update(first={"pick":"red","ban":"blue"},step=4)
        r.advance()

    def test_double(self):
        self.r.opt.update(pick_limit=1,nm_limit=2)
        self.s["log"]=[["red","pick","HD1"],["blue","pick","DT1"]]
        self.r.player("a","pick HD2")
        self.assertEqual(self.s["phase"],"draft")
        self.r.player("a","pick NM1")
        self.assertEqual(self.s["key"],"NM1")

    def test_double_ban(self):
        self.r.opt.update(ban_limit=1)
        self.s.update(step=3,log=[["blue","ban","HD1"],["red","ban","HR1"]])
        self.r.advance()
        self.assertNotIn("HD2",self.r.legal())
        self.assertIn("HR2",self.r.legal())

    def test_agree(self):
        self.now+=20
        self.r.player("a","!timeout")
        self.now+=70
        self.r.player("a","!resume")
        self.assertEqual(self.s["phase"],"paused")
        self.r.player("b","!resume")
        self.assertEqual(self.s["phase"],"paused")
        self.assertIn("!mp timer 120",self.out)
        self.now+=50
        self.r.tick()
        self.assertEqual(self.r.remaining(),100)
        self.r.player("a","!timeout")
        self.assertEqual(self.s["phase"],"draft")

    def test_transfer(self):
        self.r.opt.update(grace=0,pick_expire="transfer")
        self.now+=120
        self.r.tick()
        self.assertEqual(self.s["turn"],"blue")
        self.r.player("b","pick HD2")
        self.r.advance()
        self.assertEqual(self.s["turn"],"blue")

    def test_double_expire(self):
        self.r.opt.update(grace=0,pick_expire="transfer")
        self.r.expire()
        self.r.expire()
        self.assertEqual(self.s["phase"],"review")
        self.assertFalse(self.s["counts"])

    def start_game(self):
        self.r.select("FM1")
        self.s.update(phase="starting",lineup={"a":dict(uid=103,ez=True),"b":dict(uid=201,ez=False)})
        self.r.system("The match has started!")
        self.r.opt.update(auto_abort=True,abort_seconds=40)

    def test_abort(self):
        self.start_game()
        self.now+=40
        self.r.system("a left the game.")
        self.assertEqual(self.out[-1],"!mp abort")
        self.r.system("Aborted the match")
        self.assertEqual(self.s["phase"],"ready")
        self.assertEqual(self.s["counts"]["abort:red"],1)

    def test_late(self):
        self.start_game()
        self.now+=40.001
        self.r.system("a left the game.")
        self.assertEqual(self.s["phase"],"playing")
        self.r.system("The match has finished!")
        self.r.player("a","!rematch")
        self.assertEqual(self.s["phase"],"ready")

    def test_percentage(self):
        self.start_game()
        self.c["duration"]={"FM1":80}
        self.r.opt["percentage"]=25
        self.now+=21
        self.r.system("a left the game.")
        self.assertEqual(self.s["phase"],"playing")

    def test_score_once(self):
        self.start_game()
        self.c["options"]={"fm_ez":"1.9"}
        for msg in ["a finished playing (Score: 100001, PASSED)."]*2+["b finished playing (Score: 209001, PASSED)."]+["The match has finished!"]*2:
            self.r.system(msg)
        self.assertEqual(self.s["phase"],"draft")
        self.assertEqual(len(self.s["results"]),1)
        self.now+=10
        self.r.tick()
        self.assertEqual(self.s["results"][0]["totals"]["red"],209002)
        self.assertEqual(self.s["wins"]["red"],1)

    def test_tie(self):
        self.start_game()
        self.s["scores"]={"a":100,"b":165}
        self.r.finish()
        self.assertFalse(self.s["results"])
        self.assertEqual(self.s["phase"],"ready")

    def test_mock_api(self):
        config={"teams":{"players":[123]},"maps":{"NM1":"456"}}
        def req(r,timeout):
            if r.data:
                self.assertIn(b"client_credentials",r.data)
                data={"access_token":"test"}
            elif "/users?" in r.full_url:
                self.assertEqual(r.get_header("Authorization"),"Bearer test")
                data={"users":[dict(id=123,username="Sample")]}
            else:
                data={"beatmaps":[dict(id=456,mode="osu",version="Hard",hit_length=83)]}
            return io.BytesIO(json.dumps(data).encode())
        with patch("urllib.request.urlopen",req):
            self.assertEqual(osu_api.verify("123","fake",config,self.out.append),{"NM1":83})

if __name__=="__main__":
    unittest.main()
