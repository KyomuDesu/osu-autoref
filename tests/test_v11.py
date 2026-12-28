import unittest
from pathlib import Path
from autoref.match.engine import Engine
from autoref.match.referee import load
from autoref.desk.simulation import Simulation
from studio import expand
from tests import test_live16

class StageReplay(unittest.TestCase):
    def test_match_matrix(self):
        for rule in ("OWC","5WC","3WC","4WC"):
            for stage,bo in zip(("Groups","Round of 16","Quarterfinals","Semifinals","Finals","Grand Finals","Reset"),(9,11,11,11,13,13,13)):
                if rule=="3WC":
                    if stage=="Groups":continue
                    if stage=="Semifinals":bo=13
                with self.subTest(rule=rule,stage=stage):
                    c=load(Path(__file__).parent/"fixtures"/"match.json")
                    five=rule=="5WC"
                    bans=1 if (rule=="3WC" and bo==11) or (rule=="OWC" and bo==9) else 2
                    actions=["protect"]*int(five)+["ban"]*bans+["pick"]*(bo//2)
                    secs=90 if five else 120
                    c.update(bo=bo,stage=stage,labels={"red":"A","blue":"B"},draft=expand(actions,"ABBA"),ready_seconds=secs,draft_seconds=secs,
                             options=dict(fm_quota=True,fm_min=4 if five else 2,ezhd_two=five,allow_ez=five,ez_as_hd=five,combo_as_hr=True,
                                          pause_count=1,pause_seconds=180 if five else 120,ban_seconds=secs,protect_seconds=secs))
                    if rule=="3WC":c.update(size=3,roll_policy="choose")
                    if rule=="4WC":c.update(roll_policy="paired")
                    c["maps"].update(NM5="90001",NM6="90002",FM3="90003",FM4="90004")
                    sim=Simulation()
                    sim.ref=r=Engine(c,lambda m:None)
                    sim.online=r.preview=True
                    sim.note=lambda *a:None
                    sim.session="demo"
                    for i in range(110):
                        if r.s["phase"]=="done":break
                        sim.demo()
                    self.assertEqual(r.s["phase"],"done",r.s.get("reason"))
                    self.assertEqual(len(r.s["results"]),bo)
                    self.assertEqual(r.s["results"][-1]["key"],"TB")
                    self.assertEqual(max(r.s["wins"].values()),bo//2+1)

    def test_no_reselect(self):
        v=test_live16.Live()
        v.setUp()
        v.r.c.update(size=4,teams={"players":[1]})
        v.r.teams={"players":[1]}
        v.verify([1],"begin")
        self.assertEqual(v.s["key"],"NM1")
        v.verify([1],ready=False)
        v.r.call_ref("P1")
        v.out.clear()
        v.r.release()
        v.r.manual(True)
        v.r.align_progress(0,[])
        v.r.manual(False)
        v.verify([1])
        self.assertFalse(any(m.startswith(("!mp timer","!mp map","!mp mods")) for m in v.out))
        self.assertEqual(v.out.count("!mp start 5"),1)
    def test_fm_rules(self):
        from autoref.match.engine import fm_valid
        options=dict(fm_size=4,fm_min=4,ez_as_hd=True,ezhd_two=True)
        def valid(*mods):return fm_valid([dict(metadata=m) for m in mods],options)
        self.assertTrue(valid("Easy Hidden","HardRock","Hidden",""))
        self.assertFalse(valid("Easy Hidden","HardRock","HardRock",""))
        self.assertFalse(valid("Easy Hidden","DoubleTime","Hidden",""))

    def test_conflicting_scores(self):
        from tests import test_engine
        v=test_engine.Match()
        v.setUp()
        v.start_game()
        v.r.system("a finished playing (Score: 10, PASSED).")
        v.r.system("The match has finished!")
        v.r.system("a finished playing (Score: 11, PASSED).")
        self.assertEqual(v.s["phase"],"review")
        self.assertFalse(v.s["results"])

    def test_weights(self):
        from tests import test_engine
        v=test_engine.Match()
        v.setUp()
        v.r.c.update(ez="1.8",ezhd="2.1")
        v.s.update(lineup={"a":dict(uid=101,ez=True,metadata="Easy, Hidden")},scores={"a":100})
        for key in ["NM1","HD1","HR1","DT1","TB","FM1"]:
            v.s.update(key=key)
            self.assertEqual(v.r.score_details()[0]["red"],210 if key=="FM1" else 100)
        v.s.update(key="TB")
        v.r.c["tb_weight"]=True
        self.assertEqual(v.r.score_details()[0]["red"],210)
class Correction(unittest.TestCase):
    def setUp(self):
        from tests import test_engine
        from autoref.desk import reconcile
        v=test_engine.Match()
        v.setUp()
        self.v=v
        self.r=v.r
        self.r.manual(True)
        self.s=v.s
        self.rows=[["","","red" if k[-1]=="A" else "blue"] for k in self.r.c["draft"].split()]+[["","","red"]]
        self.payload=dict(rows=self.rows,revision=reconcile.revision(v.r))
        self.plan=lambda:reconcile.plan(v.r,self.payload)
        self.apply=lambda:reconcile.apply(v.r,self.payload)

    def test_early(self):
        for i in range(9):
            self.rows[i][0]=list(self.r.pool)[i]
            if i>=4:self.rows[i][1]="blue"
        self.assertEqual(self.plan()[1]["target"],("done","blue"))
        self.rows[9][0]="FM1"
        with self.assertRaises(ValueError):self.apply()
        self.rows[9][0]=""
        self.apply()
        self.assertTrue(self.s["manual"])
        self.r.manual(False)
        self.assertEqual(self.s["phase"],"done")
        self.assertEqual(self.s["wins"]["blue"],5)

    def test_tb(self):
        for i in range(12):
            self.rows[i][0]=list(self.r.pool)[i]
            if i>=4:self.rows[i][1]="blue" if i%2 else "red"
        self.assertEqual(self.plan()[1]["target"],("ready","TB"))
        self.rows[-1][:2]=["TB","red"]
        self.apply()
        self.assertEqual(self.s["wins"],dict(red=5,blue=4))
        with self.assertRaises(ValueError):self.apply()

    def test_draft(self):
        self.rows[0][0]="NM1"
        self.rows[1][0]="NM1"
        with self.assertRaises(ValueError):self.plan()
        self.rows[1][0]=""
        self.assertEqual(self.plan()[1]["target"],("draft","ban","blue"))
        self.apply()
        self.r.manual(False)
        self.assertEqual(self.s["turn"],"blue")
        self.assertNotIn("NM1",self.r.legal())

    def test_external_start(self):
        self.s["room_view"]=dict(status="playing")
        with self.assertRaises(ValueError):self.apply()

    def test_conflict_timeout(self):
        from autoref.desk import reconcile
        self.rows[0][0]="NM1"
        self.s["extra_time"]=[["red",120]]
        self.payload["revision"]=reconcile.revision(self.r)
        with self.assertRaises(ValueError):self.apply()
        self.payload["cancelTime"]=True
        self.apply()
        self.assertNotIn("extra_time",self.s)

    def test_member_pick_only(self):
        self.r.manual(False)
        self.r.opt["team_pick"]=True
        self.r.names["sub"]=102
        self.r.player("sub","NM1")
        self.assertEqual(self.s["key"],"NM1")
class DeskRegression(unittest.TestCase):
    def test_stale_profile(self):
        import tempfile,studio
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as temp,patch.object(studio,"DATA",Path(temp)),patch.object(studio.threading.Thread,"start"):
            for status in ("online","offline","closed"):
                d=studio.Desk()
                v=test_live16.Live()
                v.setUp()
                d.ref=v.r
                d.ref.c["game_ref"]={"profile":"T"}
                d.online=status=="online"
                d.ref.s.update(closed=status=="closed",error="Offline" if status=="offline" else "")
                studio.dump("profiles.json",[dict(id="T",name="Example")])
                result=d.dispatch("delete_profile",dict(id="T",name="Example"))
                self.assertEqual(result["ok"],status!="online",result)
                self.assertEqual(bool(studio.read(studio.DATA/"profiles.json")),status=="online")

    def test_private_link_isolation(self):
        import tempfile,studio
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as temp,patch.object(studio,"DATA",Path(temp)),patch.object(studio.threading.Thread,"start"):
            d=studio.Desk()
            d._do("bind_repo",dict(profile="A",repo="sample/event1"))
            with self.assertRaises(ValueError):d._do("bind_repo",dict(profile="B",repo="sample/Event1"))
            self.assertFalse(d.dispatch("sync",dict(profile="B",repo="sample/event1",upload=True))["ok"])

    def test_no_tb_timeout(self):
        from tests import test_engine
        v=test_engine.Match()
        v.setUp()
        v.r.opt["no_tb_timeout"]=True
        v.r.select("TB")
        v.r.player("a","!timeout")
        self.assertNotIn("extra_time",v.s)

    def test_wrong_mod(self):
        v=test_live16.Live()
        v.setUp()
        v.r.pool={"FM1":"111"}
        v.r.begin()
        data=v.rows([1,2])
        data["p2"]["metadata"]="DoubleTime"
        v.r.verify(dict(rows=data,id="111",purpose="start",mode="teammode:headtohead,wincondition:scorev2",mods=set(v.r.mods())))
        self.assertNotIn("!mp start 5",v.out)
        self.assertTrue(any("不允许开启 Double Time，请更换 Mod。" in msg for _,msg in v.pm))




