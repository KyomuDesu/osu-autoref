"""Portable data migration. Only recycle a verified, unchanged legacy copy."""
import ctypes,hashlib,json,os,shutil,tempfile
from pathlib import Path

MARK=".from-refdata7"

def linked(p):
    return p.is_symlink() or bool(getattr(p.lstat(),"st_file_attributes",0)&0x400)

def recycle(path):
    if os.name!="nt" or linked(path):return False
    # Request recycling explicitly. Never fall back to a filesystem delete.
    if not path.is_absolute() or ctypes.windll.kernel32.GetDriveTypeW(path.anchor)!=3:return False
    from uuid import UUID
    def guid(value):return ctypes.create_string_buffer(UUID(value).bytes_le)
    ole=ctypes.OleDLL("ole32")
    shell=ctypes.OleDLL("shell32")
    ptr=ctypes.c_void_p
    def call(obj,index,*types):
        table=ctypes.cast(obj,ctypes.POINTER(ctypes.POINTER(ptr))).contents
        return ctypes.WINFUNCTYPE(ctypes.c_long,ptr,*types)(table[index])
    op,item=ptr(),ptr()
    ole.CoInitialize(None)
    try:
        ole.CoCreateInstance(guid("3AD05575-8857-4850-9277-11B85BDB8E09"),None,1,
            guid("947AAB5F-0A5C-4C13-B4D6-4BF7836FC9F8"),ctypes.byref(op))
        shell.SHCreateItemFromParsingName(str(path),None,guid("43826D1E-E718-42EE-BC55-A1E261C37BFE"),ctypes.byref(item))
        # IFileOperation: RECYCLEONDELETE, EARLYFAILURE, silent, no error UI.
        if call(op,5,ctypes.c_uint)(op,0x80000|0x100000|0x400|4|16)<0:return False
        if call(op,18,ptr,ptr)(op,item,None)<0:return False
        return call(op,21)(op)>=0 and not path.exists()
    finally:
        if item:call(item,2)(item)
        if op:call(op,2)(op)
        ctypes.windll.ole32.CoUninitialize()

def validate(path):
    if linked(path):raise ValueError("Linked data folder")
    for f in path.rglob("*"):
        if linked(f):raise ValueError("Linked data file")
        if f.suffix==".json":
            v=json.loads(f.read_text("utf8"))
            if (f.name=="profiles.json" and not isinstance(v,list)) or (f.name=="preferences.json" and not isinstance(v,dict)):
                raise ValueError("Invalid data")
    with tempfile.TemporaryFile(dir=path):pass

def manifest(folder):
    out={}
    for p in folder.rglob("*"):
        if linked(p):raise ValueError("Linked file")
        if p.is_file() and p.name!=MARK:
            with p.open("rb") as stream:out[p.relative_to(folder).as_posix()]=hashlib.file_digest(stream,"sha256").hexdigest()
    return out

def choose_data(base):
    old,new=base/"RefData7",base/"RefData"
    if not old.is_dir() or linked(old):return new
    marker=new/MARK
    if new.exists():
        if not new.is_dir() or linked(new):return old
        try:
            if not marker.exists():
                if any(new.iterdir()):
                    if (old/"profiles.json").exists() and not (new/"profiles.json").exists():return old
                    validate(new)
                    return new
                new.rmdir()
            else:
                validate(new)
                before=json.loads(marker.read_text("utf8"))
                if before==manifest(old) and all((new/name).is_file() for name in before):
                    try:
                        if recycle(old):marker.unlink(missing_ok=True)
                    except OSError:pass
                return new
        except (ValueError,OSError):return old
    try:
        with tempfile.TemporaryDirectory(dir=base,prefix=".autoref-copy-") as temp:
            stage=Path(temp)/"data"
            files=manifest(old)
            shutil.copytree(old,stage,symlinks=True)
            validate(stage)
            if files!=manifest(stage) or files!=manifest(old):return old
            (stage/MARK).write_text(json.dumps(files),"utf8")
            stage.rename(new)
        return new
    except (OSError,ValueError):return old
