import io,json,unittest
from pathlib import Path
from unittest.mock import patch
from autoref.match.engine import Engine
from autoref.match.players import parse_list,invite,parse_one
from autoref.match.referee import load,validate
from autoref.services import osu_api

class Names(unittest.TestCase):
    def setUp(self):
        self.c=load(Path(__file__).parent/"fixtures"/"qual.json")
        self.c.update(teams={"players":["kyomu",123]},size=2,multipliers={"KYOMU":"1.5"})
        validate(self.c,"[NM]\n456")
        self.out=[]
        self.r=Engine(self.c,self.out.append)
        self.r.setup()

    def slots(self,purpose):
        self.r.snapshot=None
        self.r.inspect(purpose)
        for msg in ("Room name: Test, History: https://osu.ppy.sh/mp/123",
                    "Beatmap: https://osu.ppy.sh/b/456 Song",
                    "Team mode: HeadToHead, Win condition: ScoreV2",
                    "Active mods: NoFail","Players: 2",
                    "Slot 1  Ready https://osu.ppy.sh/u/42 KYOMU       ",
                    "Slot 2  Ready https://osu.ppy.sh/u/123 [SHK]Player  "):
            self.r.system(msg)

    def test_parse(self):
        self.assertEqual(parse_list("Kyomu，123\nPlayer One, #45, @234"),["Kyomu",123,"Player One",45,"234"])
        self.assertEqual(parse_list("123 234 345"),[123,234,345])
        self.assertEqual(invite(parse_one("Player One")),"!mp invite Player_One")
        self.assertEqual(invite(parse_one("@234")),"!mp invite 234")
        self.assertRaises(ValueError,parse_list,"Player One,player_one")
        self.assertRaises(ValueError,parse_list,"kyomu,KYOMU")
        self.assertRaises(ValueError,parse_one,"Bad\r\n!mp close")

    def test_message_and_makeup(self):
        self.assertIn("!mp invite kyomu",self.out)
        self.assertIn("!mp invite #123",self.out)
        self.slots("begin")
        self.assertEqual(self.r.teams["players"],[42,123])
        self.r.player("KyOmU","!timeout")
        self.assertIn("Paused by KYOMU",self.out[-1])
        self.r.resume()
        self.slots("start")
        self.r.system("The match has started!")
        self.r.system("kyomu left the game.")
        self.r.system("[shk]player finished playing (Score: 98, PASSED).")
        self.r.system("The match has finished!")
        self.r.expire()
        self.assertEqual(self.r.s["makeup"]["name"],"KYOMU")
        self.assertTrue(any("Make-up: KYOMU (#42)" in text for text in self.out))
        self.assertEqual(self.r.s["results"][0]["players"][0]["name"],"[SHK]Player")
        r=Engine(self.c,self.out.append,json.loads(json.dumps(self.r.s)))
        self.assertEqual(r.teams["players"],[42,123])
        r.verify(dict(purpose="start",rows={"kyomu":dict(uid=42,display="KYOMU",ready=True,ez=False)},id="456",
                      mode="teammode:headtohead,wincondition:scorev2",mods={"NF"}))
        r.system("The match has started!")
        r.system("Kyomu finished playing (Score: 102, PASSED).")
        r.system("The match has finished!")
        r.expire()
        self.assertEqual(r.s["phase"],"done")
        self.assertEqual(r.s["results"][0]["players"][1]["name"],"KYOMU")
        self.assertEqual(r.s["results"][0]["totals"]["players"],251)

    def test_duplicate_account(self):
        self.r.verify(dict(purpose="begin",rows={"kyomu":dict(uid=123,display="KYOMU")}))
        self.assertTrue(self.r.s["call"])
        self.assertEqual(self.r.s["phase"],"paused")

    def test_api(self):
        def mock(req,timeout):
            if req.data:
                data=dict(access_token="mock")
            elif "users/@" in req.full_url:
                self.assertIn("/users/@kyomu/osu",req.full_url)
                data=dict(id=42,username="KYOMU")
            elif "users?" in req.full_url:
                data=dict(users=[dict(id=123,username="[SHK]Player")])
            else:
                data=dict(beatmaps=[dict(id=456,mode="osu",version="Hard",hit_length=80)])
            return io.BytesIO(json.dumps(data).encode())
        with patch("urllib.request.urlopen",mock):
            self.assertEqual(osu_api.verify(1,"dummy",self.c,self.out.append),{"NM1":80})

    def test_sub(self):
        c=load(Path(__file__).parent/"fixtures"/"match.json")
        c.update(size=1,teams={"red":["Red Cap","New Sub"],"blue":[222]},invite="captains")
        r=Engine(c,self.out.append)
        r.setup()
        self.assertIn("!mp invite Red_Cap",self.out)
        self.assertNotIn("!mp invite New_Sub",self.out)
        r.verify(dict(purpose="begin",rows={"red_cap":dict(uid=321,display="Red Cap"),"opponent":dict(uid=222,display="Opponent")}))
        self.assertEqual(r.captain("RED_CAP"),"red")
        r.select("NM1")
        r.verify(dict(purpose="start",rows={"new_sub":dict(uid=456,display="New Sub",ready=True,team="red",ez=False),
                  "opponent":dict(uid=222,display="Opponent",ready=True,team="blue",ez=False)},
                  id=r.pool["NM1"],mode="teammode:teamvs,wincondition:scorev2",mods={"NF"}))
        self.assertEqual(r.s["phase"],"starting")
        self.assertEqual(r.s["lineup"]["new_sub"]["display"],"New Sub")
        self.assertIsNone(r.captain("New_Sub"))
