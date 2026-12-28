import unittest,socket
from pathlib import Path
from unittest.mock import patch
from autoref.match.engine import fm_valid,Engine
from autoref.match.referee import load
from studio import expand
from autoref.services.connection import authenticate

class Rules(unittest.TestCase):
    def test_orders(self):
        for a,b in [("ABBA","ABAB"),("ABAB","ABBA")]:
            draft=expand(["ban","protect","pick"]*4,a,b).split()
            for action,pattern in (("ban",a),("protect",b),("pick","ABAB")):
                self.assertEqual("".join(x[-1] for x in draft if x[:-1]==action),pattern*2)

    def test_fm(self):
        rows=[dict(metadata="Easy",ez=True),dict(metadata="Hidden HardRock")]
        self.assertFalse(fm_valid(rows,{}))
        self.assertTrue(fm_valid(rows,dict(ez_as_hd=True)))
        self.assertFalse(fm_valid(rows,dict(ez_as_hd=True,combo_as_hr=False)))
        self.assertFalse(fm_valid(rows[1:],{"fm_size":2}))
        self.assertTrue(fm_valid([dict(metadata="Hidden"),dict(metadata="HardRock")],{}))

    def test_roll_rights(self):
        for policy in ["choose","both","split"]:
            c=load(Path(__file__).parent/"fixtures"/"match.json")
            c.update(roll_policy=policy)
            r=Engine(c,lambda m:None)
            r.names={"a":101,"b":201}
            r.begin()
            for name,v in [("a",80),("b",5)]:
                r.player(name,"!roll")
                r.rolled(name,v)
            if policy=="choose":
                r.player("b","ban")
                self.assertEqual(r.s["choose_right"],"red")
                r.player("a","ban")
            r.player("a","first")
            r.player("a" if policy=="both" else "b","first")
            self.assertEqual(r.s["phase"],"draft")
            self.assertEqual(r.s["first"]["ban"],"blue" if policy=="split" else "red")

    def test_account(self):
        for code in ["001","464"]:
            c,s=socket.socketpair()
            with c,s,patch("socket.create_connection",return_value=c):
                s.sendall(f":cho.ppy.sh {code} Test :Test\r\n".encode())
                if code=="001": authenticate("Test","fake")
                else: self.assertRaises(ValueError,authenticate,"Test","fake")
                self.assertNotIn(b"!mp",s.recv(512))

