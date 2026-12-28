import hashlib,io,os,subprocess,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
from autoref.services import app_update as a

class Updates(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)
        self.data=self.root/"RefData7"
        self.data.mkdir()
        (self.data/"profiles.json").write_text("[]")
        self.payload=b"MZtest"
        self.item=dict(url="example",size=len(self.payload),sha=hashlib.sha256(self.payload).hexdigest())

    def test_versions(self):
        self.assertGreater(a.version("1.10"),a.version("1.9.1"))
        self.assertEqual(a.version("1.2"),a.version("1.2.0"))
        self.assertIsNone(a.find_release([dict(tag_name="beta-v9.1",draft=True),dict(tag_name="v1.0")]))

    def test_bad_binary(self):
        for bad in (b"MZbad!",b"MZ",b"Not an executable"):
            with patch("autoref.services.app_update.request",return_value=io.BytesIO(bad)), self.assertRaises(ValueError):
                a.download(self.item,self.root)
        self.assertFalse(list(self.root.glob("*.part")))

    def test_active(self):
        u=a.Updater(self.data)
        u.enabled=True
        with patch("autoref.services.app_update.request",return_value=io.BytesIO(self.payload)):
            u.stage=a.download(self.item,self.root)
        u.on_exit(True)
        self.assertFalse(u.stage.exists())
        self.assertEqual((self.data/"profiles.json").read_text(),"[]")

    def test_filenames(self):
        with self.assertRaises(ValueError):a.release_path(self.root/"a.exe","1.4/other")
        old=self.root/"AutoRef-Beta-v1.3.exe"
        old.write_bytes(b"old")
        current=a.release_path(old,a.VERSION)
        current.write_bytes(b"other")
        self.assertEqual(a.normalize_installed_name(old),old)
        self.assertEqual(current.read_bytes(),b"other")
        current.unlink()
        self.assertEqual(a.normalize_installed_name(old),current)
        self.assertEqual(current.read_bytes(),b"old")

    def install(self,payload,corrupt=False):
        old=self.root/"old sample.exe"
        old.write_bytes(b"old")
        staged=self.root/"test.part"
        staged.write_bytes(payload)
        saved=a.backup(self.data)
        target=a.release_path(old,"1.3.1")
        env=dict(os.environ,AR_PID="2147483647",AR_TARGET=str(target),AR_EXE=str(old),
                 AR_HASH=hashlib.sha256(payload).hexdigest(),AR_STAGE=str(staged),
                 AR_OLD=str(saved/old.name),AR_ERROR=str(self.root/"error"))
        if corrupt:staged.write_bytes(b"changed")
        result=subprocess.run(["powershell.exe","-NoProfile","-NonInteractive","-Command",a.REPLACE],
            env=env,timeout=15,capture_output=True,creationflags=subprocess.CREATE_NO_WINDOW)
        return result,old,target,saved

    @unittest.skipUnless(os.name=="nt","Windows")
    def test_backup_and_restart(self):
        payload=(Path(os.environ["SystemRoot"])/"System32"/"whoami.exe").read_bytes()
        result,old,target,saved=self.install(payload)
        self.assertEqual(result.returncode,0,result.stderr)
        self.assertTrue(result.stdout.strip())
        self.assertEqual(target.read_bytes(),payload)
        self.assertFalse(old.exists())
        self.assertEqual((saved/old.name).read_bytes(),b"old")
        self.assertEqual((saved/"RefData7"/"profiles.json").read_text(),"[]")

    @unittest.skipUnless(os.name=="nt","Windows")
    def test_failed_launch_restores_old(self):
        for corrupt in (True,False):
            result,old,target,_=self.install(self.payload,corrupt)
            self.assertNotEqual(result.returncode,0)
            self.assertEqual(old.read_bytes(),b"old")
            self.assertFalse(target.exists())

    @unittest.skipUnless(os.name=="nt","Windows")
    def test_destination_conflict(self):
        a.release_path(self.root/"a.exe","1.3.1").write_bytes(b"other")
        result,old,target,_=self.install(self.payload)
        self.assertNotEqual(result.returncode,0)
        self.assertEqual(old.read_bytes(),b"old")
        self.assertEqual(target.read_bytes(),b"other")
