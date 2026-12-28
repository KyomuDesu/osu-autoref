import unittest
from pathlib import Path
from unittest.mock import Mock
from studio import Desk
from autoref.match.engine import Engine
from autoref.match.referee import load
from autoref.desk.room_state import room_title

class EventTests(unittest.TestCase):
    def setUp(self):
        d=self.d=Desk.__new__(Desk)
        d.key=""
        d.logs=[]
        d.online=True
        d.link=Mock()
        d.link.nick="Judge"
        d._save=Mock()
        d.session="live"
        c=load(Path(__file__).parent/"fixtures"/"match.json")
        c.update(labels={"red":"A","blue":"B"},lang="en")
        d.ref=Engine(c,lambda m:None,clock=lambda:100)
        self.s=d.ref.s
        self.bot=lambda m:d._event("BanchoBot",m)

    def test_title(self):
        self.assertEqual(room_title("ABC","Red","Blue"),"!mp make ABC: (Red) vs (Blue)")

    def test_close(self):
        self.d._event("guest","Closed the match")
        self.d._event("Judge","!mp close")
        self.assertFalse(self.s.get("closed"))
        self.bot("Closed the match.")
        self.assertTrue(self.s["closed"])
        self.assertFalse(self.d.online)
        self.d.link.discard_pending.assert_called_once()

    def test_offline(self):
        self.d._event("@offline","Disconnected")
        self.assertFalse(self.s.get("closed"))
        self.assertFalse(self.d.online)

    def test_server_only(self):
        self.bot("The match has been closed!")
        self.assertTrue(self.s["closed"])

    def test_panel(self):
        self.s.update(manual=True)
        self.bot("KYOMU joined in slot 1 for team Red.")
        self.bot("KYOMU changed to Blue.")
        self.bot("Moved KYOMU into slot 2.")
        self.bot("Countdown ends in 1 minute and 30 seconds.")
        self.assertEqual(self.d._state()["room_left"],90)
        self.assertEqual(self.s["slots"][0]["team"],"blue")
        self.assertEqual(self.s["slots"][0]["slot"],2)
        self.bot("The match has started!")
        self.assertEqual(self.s["room_view"]["status"],"playing")
        self.bot("Aborted the match")
        self.assertEqual(self.s["room_view"]["status"],"aborted")
        self.assertTrue(self.s["manual"])
        self.bot("KYOMU left the game.")
        self.assertFalse(self.s["slots"])

