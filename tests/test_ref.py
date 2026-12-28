from autoref.match.referee import Ref, load
from pathlib import Path
import unittest

class Tests(unittest.TestCase):
    def setUp(self):
        self.out=[]
        self.r=Ref(load(Path(__file__).parent/"fixtures"/"match.json"),self.out.append)
        self.r.c["multipliers"]={"103":"1.10"}
        self.r.names={"one":101,"two":201,"sub":102}
        self.r.begin()

    def test_roll(self):
        r=self.r
        for a,b in [(50,50),(98,32)]:
            for n,i in (("one",a),("two",b)):
                r.player(n,"!roll")
                r.system(f"{n} rolls {i} point(s)")
        r.player("one","pick second")
        r.player("two","ban first")
        self.assertEqual(r.s["first"],dict(pick="blue",ban="blue"))

    def test_strict(self):
        r=self.r
        r.s["first"]=dict(ban="red",pick="red")
        r.s["step"]=4
        r.advance()
        for n,m in [("two","pick NM1"),("sub","pick NM1"),("one","pick NM1 "),("one","pick  NM1"),
                    ("one","NM1"),("one","please pick NM1"),("one","ban NM1"),("one","pick TB")]:
            r.player(n,m)
        self.assertFalse(r.s["used"])
        r.player("one","PiCK nm1")
        self.assertEqual(r.s["key"],"NM1")

    def test_score(self):
        r=self.r
        r.s.update(phase="playing",key="FM1",step=12,lineup={"foo":dict(uid=103,ez=True),"bar":dict(uid=201,ez=False)},scores={})
        r.system("foo finished playing (Score: 101, PASSED).")
        r.system("bar finished playing (Score: 166, PASSED).")
        r.system("The match has finished!")
        r.system("The match has finished!")
        self.assertEqual(r.s["results"][0]["totals"],{"red":167,"blue":166})
        self.assertEqual(r.s["wins"]["red"],1)

    def test_missing(self):
        self.r.s.update(phase="playing",lineup={"foo":{}},scores={})
        self.r.system("The match has finished!")
        self.assertEqual(self.r.s["phase"],"review")

if __name__=="__main__":
    unittest.main()
