import json,tempfile,unittest,os
from pathlib import Path
from unittest.mock import patch
from autoref.services import app_update
from autoref.services import data_store

class Migration(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base=Path(tmp.name)
        self.old=self.base/"RefData7"
        self.new=self.base/"RefData"
        self.old.mkdir()
        (self.old/"profiles.json").write_text("[]")
        (self.old/"preferences.json").write_text('{"links":{"cup":"repo"}}')
        (self.old/"match-ff.log").write_text("log")

    @patch("autoref.services.data_store.recycle",return_value=True)
    def test_two_launches(self,recycle):
        self.assertEqual(data_store.choose_data(self.base),self.new)
        recycle.assert_not_called()
        self.assertEqual(data_store.manifest(self.old),data_store.manifest(self.new))
        (self.new/"profiles.json").write_text("[{}]")
        self.assertEqual(data_store.choose_data(self.base),self.new)
        recycle.assert_called_once_with(self.old)

    @patch("autoref.services.data_store.recycle")
    def test_changed_source(self,recycle):
        data_store.choose_data(self.base)
        (self.old/"match-ff.log").write_text("changed")
        self.assertEqual(data_store.choose_data(self.base),self.new)
        recycle.assert_not_called()

    @patch("autoref.services.data_store.recycle")
    def test_conflict(self,recycle):
        self.new.mkdir()
        (self.new/"profiles.json").write_text("[{}]")
        self.assertEqual(data_store.choose_data(self.base),self.new)
        recycle.assert_not_called()
        self.assertEqual((self.old/"profiles.json").read_text(),"[]")

    def test_failed_copy(self):
        with patch("autoref.services.data_store.shutil.copytree",side_effect=PermissionError):
            self.assertEqual(data_store.choose_data(self.base),self.old)
            self.assertFalse(self.new.exists())

    def test_backup_rotation(self):
        saved=[]
        for i in range(3):
            folder=app_update.backup(self.old)
            (folder/"AutoRef.exe").write_text(str(i))
            os.utime(folder,(100+i,100+i))
            saved.append(folder)
        other=folder.parent/"personal"
        other.mkdir()
        app_update.prune_backups(self.old)
        self.assertTrue(other.exists())
        self.assertEqual([x.exists() for x in saved],[False,False,True])

    def test_release_fallback(self):
        with patch("autoref.services.app_update.request",side_effect=OSError):
            self.assertIn(app_update.VERSION,app_update.release_notes())

    @patch("autoref.services.data_store.recycle",side_effect=OSError)
    def test_recycle_unavailable(self,recycle):
        for _ in range(2):self.assertEqual(data_store.choose_data(self.base),self.new)
        self.assertTrue(self.old.exists())
        self.assertTrue((self.new/data_store.MARK).exists())

    @patch("autoref.services.data_store.recycle")
    def test_incomplete_destination(self,recycle):
        data_store.choose_data(self.base)
        (self.new/"preferences.json").unlink()
        data_store.choose_data(self.base)
        recycle.assert_not_called()

    def test_release_notes_for_running_version(self):
        import io
        tag="beta-v"+app_update.VERSION
        body=io.StringIO(json.dumps({"tag_name":tag,"body":"notes"}))
        with patch("autoref.services.app_update.request",return_value=body) as fetch:
            self.assertEqual(app_update.release_notes(),"notes")
            fetch.assert_called_once_with("https://api.github.com/repos/"+app_update.REPO+"/releases/tags/"+tag)

    def test_english_notes(self):
        import io
        for body in ["中文说明", "## 中文\n中文说明\n## English\nNew features"]:
            data=io.StringIO(json.dumps({"tag_name":"beta-v"+app_update.VERSION,"body":body}))
            with patch("autoref.services.app_update.request",return_value=data):
                notes=app_update.release_notes("en")
                self.assertTrue(notes)
                self.assertNotIn("中文",notes)
                if "## English" in body:self.assertEqual(notes,"New features")
