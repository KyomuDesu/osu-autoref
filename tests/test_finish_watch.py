import unittest
from tests import test_studio
from tests import test_live16

class FinishTests(unittest.TestCase):
    def setUp(self):
        v=test_studio.Studio()
        v.setUp()
        self.v=v
        self.r=r=v.r
        r.c["total_length"]={"NM1":120,"DT1":120}
        self.s=s=r.s
        s.update(phase="playing",key="NM1",started=100,lineup={"a":{"uid":101},"b":{"uid":201}},scores={},deadline=0)
        r.tick()

    def rows(self,status=None):
        r=self.r
        for line in ["Room name: Test","Beatmap: https://osu.ppy.sh/b/"+r.pool[self.s["key"]]+" Song",
                     "Players: "+("2" if status else "1"),"Slot 1 Finished https://osu.ppy.sh/u/101 A"]:
            r.system(line)
        if status:r.system("Slot 2 "+status+" https://osu.ppy.sh/u/201 B")

    def test_absent(self):
        self.s["scores"]["a"]=100
        for t in (240,255):
            self.v.now=t
            self.r.tick()
            self.rows()
        self.assertIn("Absent twice",self.r.finish_watch.alert[-1])
        self.assertEqual(self.s["phase"],"playing")
        self.v.now+=600
        self.r.tick()
        self.assertEqual(self.v.out,["!mp settings"]*2)

    def test_dt(self):
        self.s["key"]="DT1"
        self.v.now=199
        self.r.tick()
        self.assertFalse(self.v.out)
        self.v.now=200
        self.r.tick()
        self.assertEqual(self.v.out,["!mp settings"])

    def test_server_timeout(self):
        for t in (240,252,264,300):
            self.v.now=t
            self.r.tick()
        self.assertIn("IRC",self.r.finish_watch.alert[-1])
        self.assertEqual(len(self.v.out),2)

    def test_still_playing(self):
        for t in (240,255):
            self.v.now=t
            self.r.tick()
            self.rows("Playing")
        self.assertIn("Still playing",self.r.finish_watch.alert[-1])
        self.assertNotIn("DC",self.r.finish_watch.alert[-1])

    def test_early_scores(self):
        self.s["scores"]={"a":42,"b":12}
        for t in (150,165,180):
            self.v.now=t
            self.r.tick()
            if self.r.snapshot:self.rows("Finished")
        self.assertIn("All scores",self.r.finish_watch.alert[-1])
        self.assertFalse(self.s["results"])

    def test_manual(self):
        self.r.manual(True)
        self.v.now=600
        self.r.tick()
        self.assertNotIn("!mp settings",self.v.out)

    def test_no_oauth(self):
        self.r.c.pop("total_length")
        self.r.finish_watch.clear(self.r)
        self.s["scores"]["a"]=12
        self.r.tick()
        self.v.now+=45
        self.r.tick()
        self.assertEqual(self.v.out,["!mp settings"])

    def test_qualifier_late_finish(self):
        q=test_live16.Live()
        q.setUp()
        q.r.begin()
        q.verify([1,2])
        q.r.c["total_length"]={"NM1":60}
        q.r.system("The match has started!")
        q.tick(80)
        self.assertEqual(q.r.snapshot["purpose"],"finish_watch")
        q.r.system("The match has finished!")
        self.assertIsNone(q.r.snapshot)
        self.assertEqual(q.s["phase"],"settle")
        self.assertIsNone(q.r.finish_watch.alert)
