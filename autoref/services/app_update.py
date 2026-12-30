"""Automatic Windows release checks, independent of tournament sync."""
from pathlib import Path
import hashlib,json,os,re,shutil,subprocess,sys,tempfile,threading,urllib.request
from urllib.parse import urlsplit

REPO="KyomuDesu/osu-autoref"
API="https://api.github.com/repos/"+REPO+"/releases?per_page=30"
VERSION="2.1.3"
LIMIT=200*1024*1024

def version(s):
    return tuple(map(int,s.split(".")))+(0,)*(2-s.count("."))

def find_release(rows):
    candidates=[]
    for row in rows:
        match=re.fullmatch(r"(?:beta-)?v(\d+\.\d+(?:\.\d+)?)",row.get("tag_name",""))
        if not match or row.get("draft"):continue
        v=match[1]
        if version(v)<=version(VERSION):continue
        name=f"AutoRef-Beta-v{v}.exe"
        url=f"https://github.com/{REPO}/releases/download/{match[0]}/{name}"
        for a in row.get("assets",[]):
            if a.get("name")==name and a.get("state")=="uploaded" and a.get("browser_download_url")==url:
                candidates.append((version(v),v,url,a))
    if not candidates:return
    _,v,url,a=max(candidates,key=lambda item:item[0])
    digest=a.get("digest") or ""
    if not re.fullmatch("sha256:[0-9a-f]{64}",digest) or not 0<a["size"]<=LIMIT:raise ValueError("Invalid release")
    return dict(version=v,url=url,size=a["size"],sha=digest[7:])

def request(url):
    req=urllib.request.Request(url,headers={"User-Agent":"osu-autoref/"+VERSION,"Accept":"application/vnd.github+json" if url.startswith("https://api.github.com/") else "application/octet-stream"})
    response=urllib.request.urlopen(req,timeout=5 if "/tags/" in url else 20)
    target=urlsplit(response.geturl())
    if target.scheme!="https" or target.hostname not in ("github.com","api.github.com","release-assets.githubusercontent.com","objects.githubusercontent.com"):
        response.close()
        raise ValueError("Unexpected host")
    return response

def download(item,folder):
    with tempfile.NamedTemporaryFile(dir=folder,delete=False,suffix=".part",prefix=".autoref-") as out:
        path=Path(out.name)
        try:
            digest=hashlib.sha256()
            with request(item["url"]) as src:
                while data:=src.read(256*1024):
                    if out.tell()+len(data)>item["size"] or (not out.tell() and data[:2]!=b"MZ"):
                        raise ValueError("Invalid binary")
                    digest.update(data)
                    out.write(data)
            if out.tell()!=item["size"] or digest.hexdigest()!=item["sha"]:raise ValueError("Checksum mismatch")
        except Exception:
            out.close()
            path.unlink(missing_ok=True)
            raise
    return path

def release_notes(lang="zh"):
    try:
        with request(API.split("?")[0]+"/tags/beta-v"+VERSION) as response:
            row=json.load(response)
        if row.get("tag_name")=="beta-v"+VERSION and row.get("body"):
            body=row["body"][:24000]
            # Allow separate language sections in GitHub releases.
            sections=re.split(r"(?im)^## (English|中文)\s*$",body)
            if len(sections)>1:
                title="english" if lang=="en" else "中文"
                for heading,content in zip(sections[1::2],sections[2::2]):
                    if heading.lower()==title and content.strip():return content.strip()
            elif lang!="en" or not re.search(r"[\u3400-\u9fff]",body):
                return body
    except (OSError,ValueError,TypeError,AttributeError):pass
    return (Path(__file__).resolve().parents[2]/"docs"/("RELEASE.en.md" if lang=="en" else "RELEASE.md")).read_text("utf8")

def prune_backups(data):
    from autoref.services.data_store import linked
    root=data.parent/"AutoRef Backups"
    if not root.is_dir() or linked(root):return
    # Only completed AutoRef snapshots with an EXE and a data directory qualify.
    complete=[]
    for path in root.iterdir():
        if not re.fullmatch(r"v\d+\.\d+(?:\.\d+)?-[a-z0-9_]{8}",path.name) or linked(path) or not path.is_dir():continue
        files=list(path.iterdir())
        if len(files)!=2 or not any(p.name in ("RefData","RefData7") and p.is_dir() for p in files):continue
        if not any(p.suffix.lower()==".exe" and p.is_file() for p in files):continue
        if any(linked(p) for p in path.rglob("*")):continue
        complete.append(path)
    for stale in sorted(complete,key=lambda x:x.stat().st_mtime_ns,reverse=True)[1:]:
        shutil.rmtree(stale)

def backup(data):
    from autoref.services.data_store import linked
    root=data.parent/"AutoRef Backups"
    root.mkdir(exist_ok=True)
    if linked(root) or linked(data) or any(linked(p) for p in data.rglob("*")):
        raise ValueError("Unexpected backup path")
    target=Path(tempfile.mkdtemp(prefix="v"+VERSION+"-",dir=root))
    try:shutil.copytree(data,target/data.name)
    except Exception:
        shutil.rmtree(target,ignore_errors=True)
        raise
    return target

def release_path(exe,v):
    if not re.fullmatch(r"[0-9]+\.[0-9]+(?:\.[0-9]+)?",v):raise ValueError("Invalid version")
    return exe.with_name(f"AutoRef-Beta-v{v}.exe")

def normalize_installed_name(exe):
    # Older updaters kept the previous release's filename.
    m=re.fullmatch(r"AutoRef-Beta-v(\d+\.\d+(?:\.\d+)?)\.exe",exe.name,re.I)
    if m and version(m[1])<version(VERSION):
        target=release_path(exe,VERSION)
        try:
            if not target.exists():return exe.rename(target)
        except OSError:pass
    return exe

# The frozen application exits before its independent installer launches the new build.
REPLACE=r"""
$ErrorActionPreference='Stop'
$old=$env:AR_EXE
$backup=$env:AR_OLD
$target=$env:AR_TARGET
$file=$env:AR_STAGE
$moved=$false
$installed=$false
function Confirm-AutoRefDigest($path) {
    $sha=[System.Security.Cryptography.SHA256]::Create()
    $stream=[System.IO.File]::OpenRead($path)
    try { $hash=[BitConverter]::ToString($sha.ComputeHash($stream)).Replace('-','') }
    finally { $stream.Dispose();$sha.Dispose() }
    if ($hash -ne $env:AR_HASH) {throw 'Checksum mismatch'}
}
try {
    $owner=Get-Process -Id ([int]$env:AR_PID) -ErrorAction SilentlyContinue
    if ($owner -and !$owner.WaitForExit(30000)) {throw 'Still running'}
    Confirm-AutoRefDigest $file
    $existing=($target -ne $old -and [IO.File]::Exists($target))
    if ($existing) {Confirm-AutoRefDigest $target}
    for ($i=0; $i -lt 80; $i++) {
        try { [IO.File]::Move($old,$backup);$moved=$true;break }
        catch [System.IO.IOException] {[System.Threading.Thread]::Sleep(250)}
    }
    if (!$moved) {throw 'File in use'}
    if (!$existing) {
        [IO.File]::Move($file,$target)
        $installed=$true
    }
    Confirm-AutoRefDigest $target
    $start=New-Object System.Diagnostics.ProcessStartInfo
    $start.FileName=$target
    $start.WorkingDirectory=[IO.Path]::GetDirectoryName($target)
    $start.UseShellExecute=$false
    foreach ($name in 'AR_PID','AR_EXE','AR_STAGE','AR_TARGET','AR_HASH','AR_OLD','AR_ERROR') {
        $start.EnvironmentVariables.Remove($name)
    }
    $process=[Diagnostics.Process]::Start($start)
    if (!$process) {throw 'Launch failed'}
    if ($existing) {[IO.File]::Delete($file)}
    exit 0
} catch {
    [IO.File]::WriteAllText($env:AR_ERROR,'failed')
    if ($installed) {[IO.File]::Move($target,$file)}
    if ($moved) {[IO.File]::Move($backup,$old)}
    exit 1
}
"""

class Updater:
    def __init__(self,data):
        self.data=data
        self.exe=Path(sys.executable)
        self.enabled=bool(getattr(sys,"frozen",False) and sys.platform=="win32" and "--self-test" not in sys.argv)
        self.status={"state":"idle"}
        self.lock=threading.RLock()
        self.stage=None
        self.item=None
        self.automatic=False
        self.error=data.parent/".autoref-update-error"
        self.closed=False

    def action(self,mode):
        with self.lock:
            if self.closed:return self.status
            if mode=="disable":
                self.automatic=False
                if self.stage:
                    self.stage.unlink(missing_ok=True)
                    self.stage=None
                    self.status=dict(state="available",version=self.item["version"])
            if mode=="status" or (not self.enabled and mode!="check"):return self.status
            if mode=="auto" and self.error.exists():
                self.status=dict(state="failed")
                return self.status
            if mode in ("check","auto","download") and not self.stage and self.status["state"] not in ("checking","downloading"):
                self.error.unlink(missing_ok=True)
                self.automatic=mode=="auto"
                self.status=dict(state="checking")
                threading.Thread(target=self.work,args=(mode,),daemon=True).start()
            return self.status

    def work(self,mode):
        try:
            with request(API) as response:item=find_release(json.load(response))
            with self.lock:
                if self.closed:return
                self.item=item
                if not item:
                    self.status=dict(state="current")
                    return
                if not self.enabled:
                    self.status=dict(state="source",version=item["version"])
                    return
                if not self.automatic and mode!="download":
                    self.status=dict(state="available",version=item["version"])
                    return
                self.status=dict(state="downloading",version=item["version"])
            path=download(item,self.exe.parent)
            with self.lock:
                if self.closed or (mode=="auto" and not self.automatic):
                    path.unlink(missing_ok=True)
                    self.status=dict(state="available",version=item["version"])
                    return
                self.stage=path
                self.status=dict(state="ready",version=item["version"])
        except Exception:
            self.status=dict(state="failed")

    def on_exit(self,active):
        with self.lock:
            self.closed=True
            if not self.enabled or not self.stage:return
            try:
                if active:
                    self.stage.unlink(missing_ok=True)
                    return
                saved=backup(self.data)
                ps=Path(os.environ["SystemRoot"])/"System32/WindowsPowerShell/v1.0/powershell.exe"
                target=release_path(self.exe,self.item["version"])
                env=dict(os.environ,AR_PID=str(os.getpid()),AR_TARGET=str(target),
                         PYINSTALLER_RESET_ENVIRONMENT="1",AR_OLD=str(saved/self.exe.name),AR_EXE=str(self.exe),AR_STAGE=str(self.stage),AR_HASH=self.item["sha"],AR_ERROR=str(self.error))
                subprocess.Popen([str(ps),"-NoProfile","-NonInteractive","-Command",REPLACE],env=env,creationflags=subprocess.CREATE_NO_WINDOW)
            except Exception:
                self.error.write_text("failed")

