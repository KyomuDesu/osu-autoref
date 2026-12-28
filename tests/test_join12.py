import unittest, tempfile, time
from unittest.mock import patch
from pathlib import Path
from autoref.desk.rooms import Session
import studio

class Admission(unittest.TestCase):
    def setUp(self):
        self.s=Session()
        self.s.running=True
        self.s.nick="Ref"
        self.out=[]
        self.t=time.monotonic()
    def attach(self,ch=None):
        return self.s.attach("Ref","fake","!mp make Test",ch)
    def route(self,line):
        self.s.route(line,self.out.append)
    def pump(self,t=0):
        self.s.pump(self.out.append,self.t+t)

    def test_early_join(self):
        x=self.attach()
        self.pump()
        self.route(":Ref!a@b JOIN :#mp_42")
        self.route(":Ref!a@b JOIN :#mp_45")
        self.assertFalse(x.joined)
        self.route(":BanchoBot!a@b PRIVMSG Ref :Created the tournament match https://osu.ppy.sh/mp/42 Test")
        self.route(":Ref!a@b JOIN #mp_42")
        self.route(":server 366 Ref #mp_42 :End")
        self.assertEqual(list(x.events.queue),[("@joined","#mp_42")])
        self.assertEqual(len(self.out),1)

    def test_numeric_before_creation(self):
        for cmd in ("332","353","366"):
            self.setUp()
            x=self.attach()
            self.pump()
            self.route(f":server {cmd} Ref = #mp_55 :topic")
            self.route(":BanchoBot!a@b PRIVMSG Ref :Created the tournament match https://osu.ppy.sh/mp/55 Test")
            self.assertTrue(x.joined)

    def test_silent_join(self):
        x=self.attach("#mp_45")
        for t in [0,2,4,6,8,10,13,20]:self.pump(t)
        self.assertEqual(self.out,["JOIN #mp_45","PRIVMSG #mp_45 :!mp settings","JOIN #mp_45"])
        self.route(":BanchoBot!a@b PRIVMSG #mp_45 :Room name: Test, History: https://osu.ppy.sh/mp/45")
        self.pump(37)
        self.assertTrue(x.joined)
        self.assertFalse(x.stop.is_set())

    def test_wrong_history(self):
        x=self.attach("#mp_45")
        self.pump()
        self.pump(5)
        self.route(":BanchoBot!a@b PRIVMSG #mp_45 :Room name: Test, History: https://osu.ppy.sh/mp/44")
        self.assertFalse(x.joined)
        self.assertTrue(x.stop.is_set())

    def test_timeout_and_retry(self):
        x=self.attach("#mp_45")
        y=self.attach("#mp_46")
        self.pump()
        self.pump(1)
        self.route(":Ref!a@b JOIN :#mp_46")
        self.pump(36)
        self.assertTrue(x.stop.is_set())
        self.assertTrue(y.joined)
        z=self.attach("#mp_45")
        self.pump(38)
        self.route(":Ref!a@b JOIN :#mp_45")
        self.assertTrue(z.joined)
        self.assertFalse(any("make" in m for m in self.out))

    def test_manager_retry_original(self):
        with tempfile.TemporaryDirectory() as tmp,patch.object(studio,"DATA",Path(tmp)),patch.object(studio.threading.Thread,"start"):
            from autoref.desk.rooms import Manager
            from autoref.match.referee import load
            mgr=Manager(studio.Desk)
            mgr.session=self.s
            mgr.root.login=("Ref","fake")
            c=load(Path(__file__).parent/"fixtures"/("qual.json"))
            c.update(labels={},bo=1)
            with patch.object(studio,"configure",return_value=c):
                result=mgr.dispatch("live",dict(p={},j=0))
            self.assertTrue(result["ok"],result.get("error"))
            key=result["data"]["key"]
            desk=mgr.desks[key]
            self.pump()
            self.route(":BanchoBot!a@b PRIVMSG Ref :Created the tournament match https://osu.ppy.sh/mp/45 "+c["room"].split(" ",2)[2])
            self.pump(37)
            desk._event(*desk.link.events.get_nowait())
            self.assertEqual(desk.ref.s["channel"],"#mp_45")
            retry=mgr.dispatch("rejoin",dict(_desk=key))
            self.assertTrue(retry["ok"],retry.get("error"))
            self.pump(39)
            self.route(":Ref!a@b JOIN :#mp_45")
            with patch.object(desk,"start_scan"):
                desk._event(*desk.link.events.get_nowait())
            self.assertTrue(desk.online and desk.link.hold and desk.ref.s["manual"])
            self.assertTrue(desk.link.out.empty())
            self.assertEqual(sum("!mp make" in m for m in self.out),1)
            desk.lease.close()

    def test_denial(self):
        x=self.attach("#mp_45")
        self.pump()
        self.route(":server 473 Ref #mp_45 :Invite only")
        self.assertIn("473",x.events.get_nowait()[1])
        self.assertFalse(x.joined)

class LocalData(unittest.TestCase):
    def test_scoped_deletion(self):
        with tempfile.TemporaryDirectory() as tmp,patch.object(studio,"DATA",Path(tmp)),patch.object(studio.threading.Thread,"start"):
            d=studio.Desk()
            for key,profile,game in [("a","P","1"),("b","P","2"),("c","Q","1")]:
                studio.dump("match-"+key+".json",dict(c=dict(game_ref=dict(profile=profile,id=game))))
                (Path(tmp)/("match-"+key+".log")).touch()
            p=dict(id="P",name="Cup",games=[dict(id="1"),dict(id="2")])
            studio.dump("profiles.json",[p])
            p["games"].pop(0)
            d._do("save",dict(profiles=[p],purge=dict(profile="P",ids=["1"])))
            self.assertEqual(len(list(Path(tmp).glob("match-*"))),4)
            d._do("delete_profile",dict(id="P",name="Cup",purge=True))
            self.assertEqual(len(list(Path(tmp).glob("match-c.*"))),2)
            self.assertEqual(len(list(Path(tmp).glob("match-*"))),2)

    def test_login_preference(self):
        with tempfile.TemporaryDirectory() as tmp,patch.object(studio,"DATA",Path(tmp)),patch.object(studio.threading.Thread,"start"),patch.object(studio,"authenticate"),patch.object(studio.vault,"save"),patch.object(studio.vault,"forget"):
            d=studio.Desk()
            d._do("login",dict(nick="Ref",pw="fake",remember=True,autoLogin=True))
            self.assertTrue(d._do("preferences",{})["autoLogin"])
            d._do("logout",{})
            self.assertFalse(d._do("preferences",{})["autoLogin"])
