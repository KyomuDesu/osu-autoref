import base64, json, tempfile, time, unittest
from pathlib import Path
from unittest.mock import patch
from autoref.desk import rooms
import studio
from autoref.services import syncdata as sync
from autoref.match.referee import load
from autoref.match.messages import fm_notice

class Multiplex(unittest.TestCase):
    def setUp(self):
        self.s=rooms.Session()
        self.s.running=True
        self.s.nick="Ref"
        self.out=[]
        self.t=time.monotonic()

    def pump(self):
        self.s.pump(self.out.append,self.t)
        self.t+=1

    def route(self,line):
        self.s.route(line,self.out.append)

    def test_creation_and_isolation(self):
        a,b=[self.s.attach("Ref","fake","!mp make "+n,None) for n in ("A","B")]
        for i,x in enumerate([a,b],101):
            self.pump()
            self.assertTrue(self.out[-1].endswith(x.make))
            self.pump()
            self.assertEqual(self.out.count("PRIVMSG BanchoBot :"+x.make),1)
            self.route(f":BanchoBot!a@b PRIVMSG Ref :Created the tournament match https://osu.ppy.sh/mp/{i} "+x.make[-1])
            self.route(f":Ref!a@b JOIN :#mp_{i}")
            self.assertEqual(x.events.get_nowait(),("@joined",f"#mp_{i}"))
        self.route(":BanchoBot!a@b PRIVMSG Ref :Closed the match")
        self.route(":Alice!a@b PRIVMSG #mp_102 :!ref")
        self.assertTrue(a.events.empty())
        self.assertEqual(b.events.get_nowait(),("Alice","!ref"))
        a.hold=True
        a.out.put("!mp start")
        b.out.put("!mp settings")
        self.pump()
        self.assertEqual(self.out[-1],"PRIVMSG #mp_102 :!mp settings")
        self.route(":BanchoBot!a@b PRIVMSG #mp_101 :Closed the match")
        self.assertEqual(a.events.get_nowait()[1],"Closed the match")

    def test_wrong_receipt(self):
        a=self.s.attach("Ref","fake","!mp make A",None)
        self.pump()
        self.route(":BanchoBot!a@b PRIVMSG Ref :Created the tournament match https://osu.ppy.sh/mp/123 AB")
        self.assertTrue(a.stop.is_set())
        self.assertFalse(a.channel)

    def test_limits_and_alerts(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(studio,"DATA",Path(tmp)),patch.object(studio.threading.Thread,"start"):
            mgr=rooms.Manager(studio.Desk)
            for kind,n in (("qual",4),("match",5)):
                for i in range(n+1):
                    c=load(Path(__file__).parent/"fixtures"/(kind+".json"))
                    c.setdefault("bo",1)
                    c["labels"]={}
                    with patch.object(studio,"configure",return_value=c):
                        result=mgr.dispatch("demo",dict(p={},j=0))
                    self.assertEqual(result["ok"],i<n,result.get("error"))
                    if i==n:self.assertIn("Room limit",result["error"])
            a,b,*_=mgr.desks
            for key in (a,b):mgr.desks[key].ref.call_ref("Test")
            self.assertEqual([r["key"] for r in mgr.summaries() if r["error"]],[a,b])
            self.assertTrue(mgr.dispatch("manual",dict(_desk=a,on=True))["ok"])
            self.assertFalse(mgr.desks[b].ref.s.get("manual"))
            result=mgr.dispatch("manual_map",dict(_desk=a,code="NM1"))
            self.assertTrue(result["ok"],result.get("error"))
            self.assertIn("!mp timer 90",str(mgr.desks[a].logs))
            r=list(mgr.desks.values())[-1].ref
            r.pool["FM1"]=101
            r.c.update(map_ez={101:"1.73"},lang="zh")
            self.assertEqual(len(fm_notice(r,"FM1")),3)
            self.assertIn("1.73",fm_notice(r,"FM1")[1])
            r.opt["allow_ez"]=False
            self.assertNotIn("EZ","".join(fm_notice(r,"FM1")))

class Exchange(unittest.TestCase):
    def api(self,path,body=None,optional=False):
        if "contents" not in path:return {"private":True}
        if body:self.remote=json.loads(base64.b64decode(body["content"]))
        if self.remote:return dict(content=base64.b64encode(sync.encode(self.remote)),sha="abc",size=300)

    def test_sections(self):
        self.remote=None
        p=dict(id="X",name="Cup",stages=[dict(sid="1",pool="old",q=False)],common=dict(seconds=120),games=[])
        with patch.object(sync,"api",self.api):
            def exchange(base,up=False,parts=None):
                return sync.exchange("org/cup",[p],base,"X" if up else None,"X",parts)
            _,base=exchange({},True)
            p["stages"][0]["pool"]="new"
            self.remote["profiles"][0]["common"]["seconds"]=90
            (p,),base=exchange(base,parts=["rules"])
            self.assertEqual(p["common"]["seconds"],90)
            self.assertEqual(p["stages"][0]["pool"],"new")
            _,base=exchange(base,True,["games"])
            self.assertEqual(self.remote["profiles"][0]["stages"][0]["pool"],"old")
            _,base=exchange(base,True)
            self.assertEqual(self.remote["profiles"][0]["stages"][0]["pool"],"new")
            self.remote["profiles"][0]["common"]["seconds"]=50
            p["common"]["seconds"]=80
            with self.assertRaisesRegex(ValueError,"Conflict"):exchange(base,parts=["rules"])
            self.remote["version"]="1.1"
            with self.assertRaisesRegex(ValueError,"VERSION"):exchange(base)
