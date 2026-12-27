import unittest
from unittest.mock import patch
from chat import Badges,http_url
from studio import Desk

class ChatTests(unittest.TestCase):
    def test_confirmation(self):
        b=Badges("Test Ref")
        b.signal("Player","!mp addref SKY")
        b.signal("Player","Added SKY to the match referees.")
        self.assertEqual(b.refs,{"test_ref"})
        b.signal("BanchoBot","Added SKY to the match referees.")
        self.assertIn("sky",b.refs)
        b.signal("BanchoBot","Removed SKY from the match referees.")
        self.assertNotIn("sky",b.refs)
        b.signal("BanchoBot","Sky User has been added as a referee.")
        self.assertIn("sky_user",b.refs)
    def test_refresh(self):
        b=Badges("Host")
        b.signal("BanchoBot","Match referees: Alice, Bob B")
        self.assertEqual(b.refs,{"host","alice","bob_b"})
        b.signal("BanchoBot","Match referees:")
        b.signal("BanchoBot","Alice")
        self.assertEqual(b.refs,{"host","alice"})
    def test_link(self):
        desk=Desk.__new__(Desk)
        desk.ref=True
        url="https://osu.ppy.sh/mp/123456"
        desk.logs=[("12","user","["+url+" test]")]
        with patch("webbrowser.open",return_value=True) as launch:
            self.assertTrue(desk._do("link",{"url":url}))
            launch.assert_called_once_with(url,new=2)
        for url in ("javascript:alert(1)","file:///C:/Windows","https://user@example.org","https://test\n","http:///"):
            with self.assertRaises(ValueError):http_url(url)
