import unittest,base64,json
from unittest.mock import patch
from tests import test_live16
from autoref.services import syncdata

class Absence(unittest.TestCase):
    def setUp(self):
        self.v=v=test_live16.Live()
        v.setUp()
        v.r.c["size"]=2
        v.verify([1],"begin")

    def test_persistent(self):
        v=self.v
        v.r.authorize_absences({"2":-1})
        self.assertEqual(v.r.presence(),[])
        v.verify([1],"begin")
        v.verify([1],ready=False)
        self.assertNotIn("!mp start 5",v.out)
        v.play([1])
        v.play([1])
        self.assertEqual(v.out.count("!mp start 5"),2)
        v.verify([1,2],ready=False)
        self.assertFalse(v.r.excused())
        v.verify([1])
        self.assertEqual(v.s["phase"],"ready")

    def test_expiry(self):
        v=self.v
        v.r.authorize_absences({"2":1})
        v.verify([1],"begin")
        v.play([1])
        v.verify([1])
        self.assertEqual(v.r.presence(),[2])
        self.assertEqual(v.out.count("!mp start 5"),1)

    def test_no_empty_or_stranger(self):
        v=self.v
        v.r.authorize_absences({"2":-1})
        for ids in ([],[2],[3],[1,3]):
            self.assertFalse(v.r.eligible(v.rows(ids),False))

    def test_call(self):
        v=self.v
        v.r.begin()
        v.r.call_ref("Ready timeout")
        v.r.authorize_absences({"2":2})
        v.play([1])
        self.assertFalse(v.s.get("call"))

class Share(unittest.TestCase):
    @patch("autoref.services.syncdata.api")
    def test_exchange(self,api):
        profile=dict(id="event",name="比赛",stages=[dict(pool="NM1",secret="hidden",score=[1,2])],channel="hidden",pw="hidden")
        api.side_effect=[dict(private=True),None,{}]
        _,rev=syncdata.exchange("test/repo",[profile,dict(id="other")],{},"event")
        payload=api.call_args.args[1]["content"]
        raw=base64.b64decode(payload)
        self.assertNotIn(b"hidden",raw)
        self.assertNotIn(b"other",raw)
        api.side_effect=[dict(private=True),dict(content=payload,size=len(raw),sha="a")]*2
        items,state=syncdata.exchange("test/repo",[],{})
        self.assertEqual(items[0]["name"],profile["name"])
        self.assertEqual(rev,state)
        with self.assertRaises(ValueError):syncdata.exchange("test/repo",[dict(profile,name="changed")],{})

    @patch("autoref.services.syncdata.api",return_value={"private":False})
    def test_public(self,api):
        with self.assertRaises(ValueError):syncdata.exchange("test/repo",[],{})
        self.assertEqual(api.call_count,1)
class Draft(unittest.TestCase):
    def setUp(self):
        from tests import test_engine
        self.v=v=test_engine.Match()
        v.setUp()

    def test_private_protect(self):
        v=self.v
        v.r.c.update(protect_first="private",draft="protectA protectB banA banB pickA pickB")
        v.s.update(step=0)
        v.out.clear()
        v.r.advance()
        v.r.player("a","protect NM1")
        self.assertFalse(v.out)
        self.assertEqual(v.s["protected"],[])
        self.assertEqual(v.s["deadline"],0)

    def test_ref_order(self):
        v=self.v
        v.s.update(phase="roll",first={},rolls={})
        v.r.c["roll_policy"]="ref"
        v.r.pending={"red","blue"}
        v.r.rolled("a",80)
        self.assertFalse(v.s.get("ref_order"))
        v.r.rolled("b",20)
        self.assertTrue(v.s["ref_order"])
        v.r.player("a","first")
        self.assertEqual(v.s["first"],{})

    def test_ezhd(self):
        v=self.v
        v.s.update(key="FM1",lineup={"a":dict(uid=101,ez=True,metadata="Easy, Hidden")},scores={"a":100})
        v.r.c.update(ezhd="1.7",map_ezhd={v.r.pool["FM1"]:"1.95"})
        self.assertEqual(v.r.score_details()[0]["red"],195)


