import unittest
from unittest.mock import Mock,patch
from tests import test_studio
from autoref.match.score_guard import compare

class EndGame(unittest.TestCase):
    def setUp(self):
        v=self.v=test_studio.Studio()
        v.setUp()
        r=self.r=v.r
        r.live=True
        r.advance=Mock()
        self.s=s=r.s
        s.update(phase="playing",key="NM5",started=35,deadline=0,incident=[],
                 lineup={"a":dict(uid=101,ez=False),"b":dict(uid=201,ez=False)},scores={})
        r.pool["NM5"]="123"

    def receipts(self,gap=18):
        self.r.system("B finished playing (Score: 1526, PASSED).")
        self.v.now+=gap
        self.r.system("A finished playing (Score: 68227, PASSED).")
        self.r.system("The match has finished!")

    def tick(self):
        self.v.now+=2
        self.r.tick()

    def test_same_second_departure(self):
        self.receipts()
        self.assertFalse(self.s["results"])
        self.r.system("A left the game.")
        self.tick()
        self.assertEqual(self.s["phase"],"review")
        self.assertEqual(self.s["wins"],{"red":0,"blue":0})
        self.assertFalse(self.v.out)
        self.r.advance.assert_not_called()

    def test_normal(self):
        self.receipts(1)
        self.tick()
        self.assertEqual(self.s["wins"]["red"],1)
        self.r.advance.assert_called_once()

    def test_missing(self):
        self.r.system("B finished playing (Score: 1526, PASSED).")
        self.r.system("The match has finished!")
        self.v.now+=30
        self.r.tick()
        self.assertFalse(self.s["results"])
        self.r.advance.assert_not_called()

    def test_compare(self):
        g=dict(beatmap_id=123,start_time="1970-01-01T00:00:35Z",end_time="done",
               scores=[dict(user_id=101,score=68227),dict(user_id=201,score=1526)])
        for start,score,result in [(35,68227,"match"),(35,0,"conflict"),(500,68227,"unknown")]:
            self.assertEqual(compare([g],"123",start,{101:score,201:1526}),result)
        g["scores"].pop(0)
        self.assertEqual(compare([g],"123",35,{101:68227,201:1526}),"conflict")

    def test_verified_delay(self):
        self.receipts()
        with patch("autoref.match.score_guard.fetch_async",lambda r,box:box.update(result="match")):self.tick()
        self.r.advance.assert_called_once()

    def test_verified_departure(self):
        self.receipts()
        self.r.system("A left the game.")
        with patch("autoref.match.score_guard.fetch_async",lambda r,box:box.update(result="match")):self.tick()
        self.assertEqual(self.s["phase"],"review")
        self.r.advance.assert_not_called()

    def test_no_response(self):
        self.receipts()
        with patch("autoref.match.score_guard.fetch_async"):
            self.tick()
            self.assertEqual(self.s["phase"],"settle")
            self.v.now+=13
            self.tick()
        self.assertEqual(self.s["phase"],"review")
        self.r.advance.assert_not_called()
