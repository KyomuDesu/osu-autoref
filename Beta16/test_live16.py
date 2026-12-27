import unittest,json,queue,threading,tempfile
from pathlib import Path
from unittest.mock import patch,Mock
from competition import Qualifiers
from referee import load
import history,studio
from desk_qual import Lease

class Live(unittest.TestCase):
    def setUp(self):
        self.t=1000
        self.out=[]
        self.pm=[]
        c=load(Path(__file__).with_name("qual.json"))
        c.update(size=1,teams={"players":[1,2]},maps={"NM1":"111","HD1":"222","HR1":"333"},lang="zh",walkins=False,solo_seconds=40,clear_seconds=30)
        self.r=r=Qualifiers(c,self.out.append,clock=lambda:self.t)
        r.outbox=lambda target,msg:self.pm.append((target,msg))
        self.s=r.s

    def rows(self,ids,ready=True):
        return {f"p{i}":dict(uid=i,display=f"P{i}",slot=k+1,ready=ready,missing=False,ez=False) for k,i in enumerate(ids)}
    def verify(self,ids,purpose="start",ready=True,**kw):
        r=self.r
        r.snapshot=None
        a=dict(rows=self.rows(ids,ready),purpose=purpose,mode="teammode:headtohead,wincondition:scorev2")
        if self.s.get("key"):a.update(id=r.pool[self.s["key"]],mods=set(r.mods()))
        r.verify({**a,**kw})
    def tick(self,n):
        self.t+=n
        self.r.tick()
    def short(self,ids):
        self.r.short_start()
        if self.s["phase"]=="lobby":self.verify(ids,"short")
        self.verify(ids,"short")
    def play(self,ids,dc=(),join=None):
        if self.s["phase"]!="starting":self.verify(ids)
        self.assertEqual(self.s["phase"],"starting",self.s.get("call"))
        r=self.r
        r.system("The match has started!")
        if join:
            r.system("P3 joined in slot 3.")
            self.verify(ids+[join],"arrival")
        for i in ids:
            r.system(f"P{i} left the game." if i in dc else f"P{i} finished playing (Score: 100, PASSED).")
        r.system("The match has finished!")
        self.tick(12)
    def test_threshold_not_authorization(self):
        self.verify([1],"begin")
        self.assertEqual(self.s["phase"],"lobby")
        self.r.begin()
        self.verify([1])
        self.tick(91)
        self.assertTrue(self.s["call"])
        self.assertNotIn("!mp start 5",self.out)
        self.r.release()
        self.short([1])
        self.play([1])
        self.verify([1])
        self.assertEqual(self.out.count("!mp start 5"),1)
    def test_group_timeout_second_member(self):
        self.s["walkins"]=True
        self.short([1])
        self.play([1])
        self.play([1,2,3])
        self.play([1,2,3])
        self.r.opt.update(pause_count=2,per_game=1,pause_seconds=120)
        self.r.player("P3","!timeout")
        self.assertEqual(self.s["phase"],"paused")
        self.assertEqual(self.out[-1],"!mp timer 120")

    def test_full_room_desk_only(self):
        self.s["slots"]=[dict(uid=i,name=f"P{i}") for i in range(2,18)]
        self.r.display["1"]="P1"
        self.r.cancel=self.pm.clear
        self.r.reinvite()
        self.assertFalse(self.pm)
        self.assertTrue(self.s["call"])

    def test_group_and_full_summary(self):
        self.s["walkins"]=True
        self.short([1])
        self.play([1])
        self.play([1,2,3])
        self.play([1,2,3])
        self.assertEqual(self.r.targets(),[2,3])
        self.verify([1,2,3])
        self.assertEqual(self.s["phase"],"ready")
        self.play([2,3])
        self.tick(4)
        self.verify([2,3],"final")
        self.assertEqual(self.s["phase"],"done")
        self.assertEqual([len(v["players"]) for v in self.s["results"]],[3]*3)
        self.assertTrue(all(m.startswith("[AutoRef] ") for n,m in self.pm))
    def test_defer_once(self):
        self.s["walkins"]=True
        self.short([1])
        self.play([1])
        self.play([1,2,3])
        self.play([1,2,3])
        self.verify([2])
        self.tick(41)
        self.verify([2])
        self.play([2])
        self.assertEqual(self.r.targets(),[3])
        self.verify([])
        self.tick(41)
        self.verify([])
        self.assertTrue(self.s["call"])
        self.assertEqual(len(self.s["queue"]),1)
    def test_last_map_join(self):
        self.s["walkins"]=True
        self.r.begin()
        for _ in range(2):self.play([1,2])
        self.play([1,2],join=3)
        self.assertEqual(len(self.s["queue"]),3)
        for _ in range(3):self.play([3])
        self.assertEqual(len(self.s["queue"]),0)
    def test_zero_failed(self):
        self.r.begin()
        self.verify([1,2])
        self.r.system("The match has started!")
        for raw in [0,0]:self.r.system(f"P1 finished playing (Score: {raw}, FAILED).")
        self.r.system("P2 finished playing (Score: 3, PASSED).")
        self.r.system("The match has finished!")
        self.tick(4)
        self.assertEqual(len(self.s["results"][0]["players"]),2)
        self.assertFalse(self.s["queue"])
    def test_partial_dc_late(self):
        self.r.begin()
        self.play([1,2],dc=[2])
        self.assertEqual(len(self.s["queue"]),1)
        self.assertTrue(any(n=="P2" for n,m in self.pm))
        self.r.system("P2 finished playing (Score: 210, PASSED).")
        self.assertFalse(self.s["queue"])
        self.assertEqual(self.s["results"][0]["totals"]["players"],310)
    def test_all_dc(self):
        self.r.begin()
        self.play([1,2],dc=[1,2])
        self.assertTrue(self.s["call"])
        self.assertFalse(self.s["results"])
    def test_missed_settings(self):
        self.r.begin()
        self.r.inspect("start")
        self.r.system("All players are ready")
        for _ in range(3):self.tick(8)
        self.assertEqual(self.out.count("!mp settings"),3)
        self.assertTrue(self.s["call"])
    def test_reinvite_stops(self):
        self.r.begin()
        self.verify([1])
        self.r.poll_at=2000
        for n in [0,9,1,6]:self.tick(n)
        self.assertEqual(self.out.count("!mp invite #2"),3)
        self.verify([1,2],ready=False)
        self.tick(30)
        self.assertEqual(self.out.count("!mp invite #2"),3)
    def test_ref(self):
        self.r.begin()
        self.verify([1,2])
        self.out.clear()
        for n in ("p1","p1","third"):self.r.player(n,"  !REF ")
        self.r.system("The match has started!")
        self.tick(60)
        self.assertEqual(len(self.s["requests"]),2)
        self.assertEqual(len(self.pm),2)
        self.assertTrue(all(n for n,m in self.pm))
        self.assertFalse(self.out)
    def test_no_map(self):
        self.r.begin()
        self.r.short_start()
        rows=self.rows([1])
        rows["p1"]["missing"]=True
        self.verify([],"short",rows=rows)
        self.assertNotIn("!mp start 5",self.out)
        self.assertEqual(len(self.pm),1)
    def test_empty(self):
        self.r.short_start()
        self.verify([],"short")
        self.assertFalse(self.r.force_until)
        self.assertNotIn("!mp start 5",self.out)
    def test_map_changed(self):
        self.r.begin()
        self.verify([1,2],id="444")
        self.assertTrue(self.s["call"])
        self.assertNotIn("!mp start 5",self.out)
    def test_start_unconfirmed(self):
        self.r.begin()
        self.verify([1,2])
        self.tick(26)
        self.assertTrue(self.s["call"])
        self.assertEqual(self.out.count("!mp start 5"),1)
    def test_late_exit(self):
        self.r.begin()
        self.verify([1,2])
        self.r.system("P2 left the game.")
        self.assertTrue(self.s["call"])
    def test_full(self):
        self.r.begin()
        self.verify(range(3,19))
        self.tick(1)
        self.assertTrue(self.s["call"])
        self.assertFalse(any(cmd.startswith("!mp kick") for cmd in self.out))
    def test_conflict(self):
        self.r.begin()
        self.verify([1,2])
        self.r.system("The match has started!")
        for x in [123,567]:self.r.system(f"P1 finished playing (Score: {x}, PASSED).")
        self.assertEqual(self.s["conflict"],["p1",123,567])
        self.assertTrue(self.s["call"])
    def test_abort_not_result(self):
        self.r.begin()
        self.verify([1,2])
        self.r.system("The match has started!")
        self.r.system("Aborted the match")
        with self.assertRaises(ValueError):self.r.enqueue_missing(True)
        self.assertFalse(self.s["results"])
    def test_history(self):
        games=[dict(id=i,beatmap_id=id,mods=[mod],scores=[dict(user_id=u,score=99) for u in ids],end_time="done") for i,(id,mod,ids) in enumerate([(111,"NF",[1]),(222,"HD",[1,2]),(333,"HR",[1,2])])]
        self.r.manual(True)
        plan=history.proposal(self.r,({},games))
        history.apply(self.r,plan)
        self.assertEqual(len(self.s["queue"]),1)
        games.append({**games[0],"id":4,"scores":[dict(user_id=2,score=44)]})
        for _ in range(2):history.apply(self.r,history.proposal(self.r,({},games)))
        self.assertFalse(self.s["queue"])
        self.assertEqual(len(self.s["results"]),3)
        with self.assertRaises(ValueError):history.proposal(self.r,({},games[:2]))
    def test_partial_api(self):
        page=dict(match={"id":1},events=[{"id":2}],first_event_id=1,latest_event_id=2,users=[])
        with self.assertRaises(ValueError):history.pages(1,lambda cursor:page)
    def test_lock(self):
        a=Lease("#mp_10000000001")
        try:
            b=Lease("#mp_10000000001")
            self.assertFalse(b.file)
        finally:a.close()
    def test_save_error(self):
        d=studio.Desk.__new__(studio.Desk)
        d.ref=self.r
        d.key="test"
        d.session="live"
        d.link=Mock()
        d.last=None
        with patch("studio.dump",side_effect=OSError("full")):d._save()
        self.assertTrue(self.s["storage"] and self.s["manual"])

    def test_solo_dc_again(self):
        self.short([1])
        self.play([1])
        self.play([1,2])
        self.play([1,2])
        self.play([2],dc=[2])
        self.assertEqual(self.s["queue"][0]["retry"],1)
        self.play([2],dc=[2])
        self.assertTrue(self.s.get("call"))
        self.assertEqual(len(self.s["queue"]),1)
    def test_pm_wire(self):
        import socket
        from connection import Link
        client,server=socket.socketpair()
        server.settimeout(3)
        with server,server.makefile("rb") as stream,patch("connection.socket.create_connection",return_value=client):
            link=Link("Ref","fake","", "#mp_123")
            try:
                for _ in range(3):stream.readline()
                server.sendall(b":cho.ppy.sh 001 Ref :Welcome\r\n")
                self.assertEqual(stream.readline(),b"JOIN #mp_123\r\n")
                server.sendall(b":Ref!a@b JOIN :#mp_123\r\n")
                link.manual.put(("Player_A","[AutoRef] Referee requested."))
                self.assertEqual(stream.readline(),b"PRIVMSG Player_A :[AutoRef] Referee requested.\r\n")
                server.sendall(b":cho.ppy.sh 401 Ref Player_A :No such nick\r\n")
                for _ in range(6):
                    if link.events.get(timeout=2)==("@pmfail","Player_A"):break
                else:self.fail("Missing PM failure")
            finally:link.stop.set()
    def test_ready_once_after_arrival(self):
        self.r.setup()
        self.assertFalse(self.pm)
        self.r.begin()
        self.verify([1],ready=False)
        self.assertFalse(self.pm)
        self.verify([1,2],ready=False)
        self.verify([1,2],ready=False)
        self.assertEqual(self.pm,[(None,"[AutoRef] NM1 | Ready up")])
        self.play([1,2])
        self.verify([1,2],ready=False)
        self.assertEqual(self.pm[-1],(None,"[AutoRef] HD1 | Ready up"))

    def test_ready_no_repeat_during_makeup(self):
        self.short([1])
        self.play([1])
        self.play([1,2])
        self.play([1,2])
        self.verify([2],ready=False)
        self.assertEqual([(n,m) for n,m in self.pm if "Ready up" in m],[("P2","[AutoRef] NM1 | Ready up")])

    def test_silent(self):
        self.r.setup()
        self.r.begin()
        self.play([1,2])
        self.assertFalse(self.pm)
        self.assertTrue(all(v.startswith("!mp ") for v in self.out))
    def test_inflight(self):
        self.r.begin()
        self.r.inspect("start")
        self.r.system("P2 left the game.")
        self.verify([1,2])
        self.assertNotIn("!mp start 5",self.out)
        self.tick(1)
        self.assertEqual(self.r.snapshot["purpose"],"start")
    def test_manual_stops_retries(self):
        self.r.begin()
        self.r.inspect("start")
        self.r.manual(True)
        self.out.clear()
        self.tick(100)
        self.r.player("p1","!ref")
        self.assertFalse(self.pm or self.out)
    def test_rename_duplicate(self):
        self.r.c["teams"]["players"]=[1,"P1"]
        self.verify([1],"begin")
        self.assertEqual(self.r.active_players(),[1])
        self.assertEqual(self.s["phase"],"ready")
    def test_duplicate_conflict(self):
        self.r.c["teams"]["players"]=[1,"P1"]
        self.r.c["multipliers"]={"1":"2"}
        self.verify([1],"begin")
        self.assertTrue(self.s["call"])
    def test_missed_response_then_ok(self):
        self.r.begin()
        self.r.inspect("start")
        self.r.system("All players are ready")
        self.tick(8)
        self.verify([1,2])
        self.r.system("All players are ready")
        self.assertEqual(self.out.count("!mp start 5"),1)
    def test_last_join_cancels_close(self):
        self.r.begin()
        for i in range(3):self.play([1,2])
        self.tick(4)
        self.verify([1,2],"final")
        self.assertTrue(self.s["close_ok"])
        self.r.system("P3 joined in slot 3.")
        self.assertFalse(self.s["close_ok"])
        self.tick(4)
        self.verify([1,2,3],"final")
        self.assertTrue(self.s["call"])
    def test_multirun(self):
        self.r.c["passes"]=2
        self.short([1])
        self.play([1])
        for i in range(2):self.play([1,2])
        self.short([1])
        self.play([1])
        for i in range(2):self.play([1,2])
        self.assertEqual([j["index"] for j in self.s["queue"]],[0,3])
        self.play([2])
        self.assertEqual(self.s["makeup"]["index"],3)
    def test_outsider_timeout(self):
        self.short([1])
        self.play([1])
        self.play([1,2])
        self.play([1,2])
        self.tick(31)
        self.verify([1,2])
        self.assertTrue(self.s["call"])
        self.assertFalse(any(v.startswith("!mp kick") for v in self.out))
    def test_private_notice_once(self):
        self.r.begin()
        self.verify([1,2])
        self.r.system("The match has started!")
        for i in range(3):self.r.system("P1 left the game.")
        self.assertEqual(len(self.pm),1)
        self.assertEqual(self.pm[0][0],"P1")
    def test_public_text(self):
        from messages import public_text
        self.assertEqual(public_text("HD3 | Ready up!",self.r),"[AutoRef] HD3 | Ready up")
        self.assertEqual(public_text("Auto Roll · Red · 20",self.r),"[AutoRef] Auto Roll · Red · 20")
    def test_zh_regular(self):
        from messages import public_text
        from engine import Engine
        c=load(Path(__file__).with_name("match.json"))
        c.update(lang="zh",order="fixed")
        out=[]
        r=Engine(c,lambda m:out.append(public_text(m,r)))
        r.begin()
        self.assertTrue(any(m.startswith("[AutoRef] BP Rules |") for m in out))
        index=next(i for i,v in enumerate(out) if "Best of 9 - First Ban" in v)
        self.assertIn("Current Mappool:",out[index+1])
    def test_advance_after_abort(self):
        self.r.begin()
        self.verify([1,2])
        self.r.system("The match has started!")
        self.r.system("Aborted the match")
        self.r.release()
        self.r.replay("Referee decision")
        self.play([1,2])
        self.assertEqual(len(self.s["results"]),1)
        self.assertFalse(self.s["queue"])
