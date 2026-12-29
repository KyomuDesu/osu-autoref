"""Beta 17 live-flow regressions, using local clocks and sockets only."""
import json
import queue
import socket
import threading
import unittest
from unittest.mock import patch
import studio
from tests import test_live16
from autoref.match.competition import Qualifiers
from autoref.services.connection import Link,Notice
from autoref.match.players import invite,parse_list


class Qualifier17(unittest.TestCase):
    setUp=test_live16.Live.setUp
    verify=test_live16.Live.verify
    rows=test_live16.Live.rows
    tick=test_live16.Live.tick
    play=test_live16.Live.play
    short=test_live16.Live.short

    def desk(self):
        d=studio.Desk.__new__(studio.Desk)
        d.ref=self.r
        d.ref.c.update(labels={},bo=1)
        d.online=True
        d.key=""
        d.session="live"
        d.timer=None
        d.logs=[]
        d.oauth={}
        d.scan={}
        d.history=[]
        d._save=lambda:None
        d.link=link=Link.__new__(Link)
        link.manual,link.out,link.urgent,link.chat=(queue.Queue() for _ in range(4))
        link.gate=threading.Lock()
        link.hold=False
        link.nick="Ref"
        self.r.cancel=d.cancel_auto
        self.r.queue_notice=d.publish
        self.r.emit=d._send
        return d

    def test_opening_and_restore(self):
        r=self.r
        r.setup()
        self.verify([1],"begin")
        for _ in range(4):
            self.tick(95)
            self.verify([1],"begin")
        self.assertEqual(self.s["phase"],"lobby")
        self.assertEqual(r.presence(),[2])
        saved=json.loads(json.dumps(self.s))
        restored=Qualifiers(r.c,self.out.append,saved,clock=lambda:self.t)
        restored.setup()
        restored.reinvite()
        self.assertEqual(self.out.count("!mp invite #2"),1)
        self.assertFalse(saved.get("absent"))
        d=self.desk()
        d._do("reinvite",{})
        self.assertEqual(d.link.out.get_nowait(),"!mp invite #2")
        self.assertNotIn("!mp start 5",self.out)

    def test_short_does_not_trigger_opening_spam(self):
        self.r.setup()
        self.short([1])
        self.play([1])
        self.verify([1])
        self.tick(25)
        self.assertEqual(self.out.count("!mp invite #2"),1)
        self.assertEqual(self.s["phase"],"ready")

    def test_return_after_restart(self):
        self.verify([1,2],"begin")
        self.verify([1])
        saved=json.loads(json.dumps(self.s))
        r=Qualifiers(self.r.c,self.out.append,saved,clock=lambda:self.t)
        r.reinvite()
        r.reinvite()
        self.assertEqual(self.out.count("!mp invite #2"),1)
        r.edit_roster("remove","2")
        self.t+=120
        r.reinvite()
        self.assertEqual(self.out.count("!mp invite #2"),1)

    def test_numeric_roster(self):
        self.assertEqual(parse_list("@970,#970",explicit=True),["970",970])
        for text in ("970","123 970","alice，970","#1 970"):
            with self.assertRaises(ValueError):parse_list(text,explicit=True)
        self.assertEqual(invite("970"),"!mp invite 970")
        self.assertEqual(invite(970),"!mp invite #970")

    def test_numeric_join_and_score(self):
        d=self.desk()
        r=self.r
        r.c["teams"]["players"]=["970"]
        r.teams={"players":["970"]}
        d._event("BanchoBot","970 joined in slot 7.")
        self.assertEqual(r.presence(),[])
        self.assertTrue(r.roster_view()[0]["checking"])
        r.reinvite()
        self.assertTrue(d.link.out.empty())
        self.tick(1)
        self.assertEqual(d.link.out.get_nowait(),"!mp settings")
        for line in ("Room name: Test","Players: 1","Slot 7 Not Ready https://osu.ppy.sh/u/4075655 970"):
            d._event("BanchoBot",line)
        self.assertEqual(r.active_players(),[4075655])
        self.assertTrue(r.roster_view()[0]["here"])
        self.verify([],rows={"970":dict(uid=4075655,display="970",slot=7,ready=True,ez=False)})
        for line in ("The match has started!","970 finished playing (Score: 176, PASSED).","The match has finished!"):
            d._event("BanchoBot",line)
        self.tick(3)
        self.assertEqual(self.s["results"][0]["players"][0]["uid"],4075655)
        self.assertFalse(self.s["queue"])

    def test_old_numeric_uid_conflict(self):
        d=self.desk()
        self.r.c["teams"]["players"]=[970]
        self.r.teams={"players":[970]}
        d._event("BanchoBot","970 joined in slot 7.")
        self.assertFalse(d._state()["missing"])
        self.verify([],"begin",rows={"970":dict(uid=4075655,display="970",ready=False)})
        self.assertIn("#4075655",self.s["call"])
        self.assertEqual(d._state()["missing"],["#970"])
        self.assertFalse(self.r.roster_view()[0]["here"])
        self.assertEqual(self.r.active_players(),[970])
        self.assertFalse(self.s["queue"])

    def test_without_oauth(self):
        d=self.desk()
        self.s["channel"]="#mp_123"
        d._do("manual",{"on":True})
        d._do("rescan",{})
        self.assertEqual(d.scan["state"],"no_auth")
        d._event("BanchoBot","The match has started!")
        align={"from":0,"count":1,"missed":[[]]}
        with self.assertRaises(ValueError):d._do("align",align)
        d._event("BanchoBot","The match has finished!")
        with self.assertRaises(ValueError):d._do("manual",{"on":False})
        d._do("align",align)
        d._do("manual",{"on":False})
        self.assertEqual(self.s["key"],"HD1")
        self.assertEqual(len(self.s["results"]),1)
        self.assertFalse(self.s["queue"])
        self.assertIn("!mp settings",list(d.link.out.queue))

    def no_map(self):
        rows=self.rows([1,2],False)
        rows["p1"]["missing"]=True
        self.verify([],rows=rows)

    def test_30_seconds_then_fresh_settings(self):
        self.r.begin()
        self.r.inspect("start")
        self.no_map()
        self.tick(29)
        self.assertFalse(self.r.snapshot)
        self.assertFalse(any(n for n,m in self.pm))
        self.tick(1)
        self.assertEqual(self.r.snapshot["purpose"],"start")
        self.assertFalse(any(n for n,m in self.pm))
        self.no_map()
        self.no_map()
        self.assertEqual([n for n,m in self.pm if "下载" in m],["P1"])

    def test_map_downloaded_before_reply(self):
        self.r.begin()
        self.no_map()
        self.tick(31)
        self.verify([1,2],ready=False)
        self.assertFalse(any(n for n,m in self.pm))
        self.assertFalse(self.r.no_map_since)

    def test_no_map_cancel(self):
        for action in ("leave","select","manual","ready","start"):
            with self.subTest(action=action):
                self.setUp()
                r=self.r
                r.begin()
                self.no_map()
                if action=="leave":r.system("P1 left the game.")
                elif action=="manual":r.manual(True)
                elif action=="select":r.select("HD1")
                elif action=="ready":r.system("P1 is ready.")
                else:self.verify([1,2])
                self.assertFalse(r.no_map_since)
                self.assertFalse(any(n for n,m in self.pm))

    def test_delayed_pm_guard(self):
        d=self.desk()
        self.r.begin()
        self.no_map()
        self.tick(31)
        self.no_map()
        notice=next(m for m in d.link.manual.queue if m.target)
        self.assertTrue(notice.valid())
        d._event("BanchoBot","P1 is ready.")
        self.assertFalse(notice.valid())

    def test_chat_during_countdown(self):
        d=self.desk()
        self.r.begin()
        self.verify([1,2])
        before=json.dumps(self.s)
        d._do("send",{"m":"请继续比赛"})
        self.assertEqual(d.link.chat.get_nowait(),(None,"请继续比赛","manual"))
        self.assertEqual(before,json.dumps(self.s))
        for msg in ("!mp start","  !MP Close","/join","!ref","Hi\n!mp abort","\x01action"):
            with self.assertRaises(ValueError):d._do("send",{"m":msg})
        self.assertEqual(before,json.dumps(self.s))
        self.s["readonly"]=True
        with self.assertRaises(ValueError):d._do("send",{"m":"test"})
        self.assertTrue(d.link.chat.empty())

    def prepare_group(self):
        self.r.begin()
        self.play([1,2],dc=[2])
        self.play([1,2],dc=[1])
        self.play([1,2])
        self.assertEqual(self.r.targets(),[2])
        self.pm.clear()

    def test_delay_leave_and_distinguish(self):
        self.prepare_group()
        self.r.inspect("start")
        self.verify([1,2,3])
        self.tick(29)
        self.assertFalse(self.pm)
        self.tick(1)
        self.verify([1,2,3])
        self.verify([1,2,3])
        self.assertEqual([n for n,m in self.pm],["P1","P3"])
        self.assertIn("再次邀请",self.pm[0][1])
        self.assertNotIn("再次邀请",self.pm[1][1])
        self.assertTrue(self.s["call"])
        self.assertFalse(any("kick" in m for m in self.out))

    def test_expiry_ignores_inflight(self):
        self.prepare_group()
        self.r.inspect("start")
        self.t+=31
        self.r.expire()
        self.verify([1,2])
        self.assertFalse(self.pm)
        self.tick(1)
        self.assertEqual(self.r.snapshot["purpose"],"start")
        self.verify([2])
        self.assertEqual(self.s["phase"],"starting")
        self.assertFalse(self.pm)

    def test_queue_cancel_after_leave(self):
        self.prepare_group()
        d=self.desk()
        self.tick(31)
        self.verify([1,2])
        notice=d.link.manual.get_nowait()
        self.assertIsInstance(notice,Notice)
        self.assertTrue(notice.valid())
        d._event("BanchoBot","P1 left the game.")
        self.assertFalse(notice.valid())
        self.assertTrue(d.link.out.empty())

    def test_clear_early(self):
        self.prepare_group()
        self.verify([1,2])
        self.tick(2)
        self.verify([2])
        self.assertEqual(self.s["phase"],"starting")
        self.assertFalse(self.pm)

    def test_tip_interval(self):
        for interval,expected in ((0,0),(1,2),(2,1),(3,0)):
            self.setUp()
            self.r.opt["qual_reminder"]=interval
            self.r.begin()
            for _ in range(3):self.play([1,2])
            self.assertEqual(sum("!ref" in m for n,m in self.pm if not n),expected)

    def test_tip_and_replay(self):
        self.r.begin()
        self.play([1,2])
        self.play([1,2])
        self.verify([1,2],ready=False)
        self.r.select("HR1")
        self.verify([1,2],ready=False)
        self.play([1,2])
        self.tick(4)
        self.verify([1,2],"final")
        tips=[m for n,m in self.pm if not n and "!ref" in m]
        self.assertEqual(len(tips),1)
        self.assertIn("一次 !timeout 暂停 120 秒",tips[0])
        self.assertEqual(tips[0].count("[AutoRef]"),1)

    def test_pause_limits_are_per_player(self):
        self.r.begin()
        self.verify([1,2],ready=False)
        self.r.player("P1","!timeout")
        self.assertEqual(self.r.remaining(),120)
        self.r.resume()
        self.play([1,2])
        self.r.player("P1","!timeout")
        self.assertEqual(self.s["phase"],"ready")
        self.r.player("P2","!timeout")
        self.assertEqual(self.s["phase"],"paused")

    def test_unsent_leave_cancelled_on_takeover(self):
        self.prepare_group()
        d=self.desk()
        self.tick(31)
        self.verify([1,2])
        notice=d.link.manual.get_nowait()
        self.assertTrue(notice.valid())
        d._do("manual",{"on":True})
        self.assertFalse(notice.valid())

    def test_no_welcome_for_failed_opening_invite(self):
        d=self.desk()
        self.verify([1,2],"begin")
        d._event("•","P2 is offline")
        d._event("BanchoBot","P2 joined in slot 2.")
        self.assertNotIn("p2",self.s.get("pm_retry",{}))
        self.assertTrue(d.link.manual.empty())

    def test_tip_custom_and_disabled(self):
        for count in (0,3):
            self.setUp()
            self.r.opt.update(pause_count=count,pause_seconds=45)
            self.r.begin()
            for _ in range(3):self.play([1,2])
            tips=[m for n,m in self.pm if not n and "!ref" in m]
            self.assertEqual(len(tips),1)
            self.assertEqual("!timeout" in tips[0],bool(count))
            if count:self.assertIn("3 次 !timeout 暂停 45 秒",tips[0])

    def test_tip_multirun_no_final(self):
        self.r.c["passes"]=2
        self.r.begin()
        for _ in range(6):self.play([1,2])
        self.assertEqual(sum("!timeout" in m for n,m in self.pm),2)

    def test_irc_private_and_echo(self):
        client,server=socket.socketpair()
        server.settimeout(3)
        with server,server.makefile("rb") as stream,patch("autoref.services.connection.socket.create_connection",return_value=client):
            link=Link("Ref","fake","","#mp_123")
            try:
                for _ in range(3):stream.readline()
                server.sendall(b":cho 001 Ref :Welcome\r\n")
                self.assertEqual(stream.readline(),b"JOIN #mp_123\r\n")
                server.sendall(b":Ref!a@b JOIN :#mp_123\r\n")
                msg="[AutoRef] 私聊正文"
                link.manual.put(Notice("970",msg,lambda:True))
                self.assertEqual(stream.readline(),f"PRIVMSG 970 :{msg}\r\n".encode())
                link.chat.put((None,"hello","manual"))
                self.assertEqual(stream.readline(),b"PRIVMSG #mp_123 :hello\r\n")
                server.sendall(b":Ref!a@b PRIVMSG #mp_123 :hello\r\n:P1!a@b PRIVMSG #mp_123 :end\r\n")
                events=[]
                while len(events)<10:
                    event=link.events.get(timeout=3)
                    events.append(event)
                    if event==("P1","end"):break
                self.assertIn(("@private","PM → 970  "+msg),events)
                self.assertEqual([n for n,m in events if m=="hello"],["@manual"])
            finally:link.stop.set()
