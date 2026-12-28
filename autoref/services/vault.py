"""One per-user, non-roaming Windows generic credential, used for Bancho IRC only."""
import ctypes as ct
from ctypes import wintypes as wt

TARGET="AutoRef/irc.ppy.sh/IRC"
GENERIC=1
LOCAL=2
NOT_FOUND=1168

class Credential(ct.Structure):
    _fields_=[
        ("Flags",wt.DWORD),("Type",wt.DWORD),("TargetName",wt.LPWSTR),("Comment",wt.LPWSTR),
        ("LastWritten",wt.FILETIME),("CredentialBlobSize",wt.DWORD),("CredentialBlob",ct.c_void_p),
        ("Persist",wt.DWORD),("AttributeCount",wt.DWORD),("Attributes",ct.c_void_p),
        ("TargetAlias",wt.LPWSTR),("UserName",wt.LPWSTR)]

def function(name,args,result=wt.BOOL):
    lib=ct.WinDLL("Advapi32",use_last_error=True)
    fn=getattr(lib,name)
    fn.argtypes=args
    fn.restype=result
    return fn

def read(target=TARGET):
    p=ct.POINTER(Credential)()
    if not function("CredReadW",[wt.LPCWSTR,wt.DWORD,wt.DWORD,ct.POINTER(type(p))])(target,GENERIC,0,ct.byref(p)):
        if ct.get_last_error()==NOT_FOUND:
            return None
        raise ct.WinError(ct.get_last_error())
    try:
        item=p.contents
        return item.UserName,ct.string_at(item.CredentialBlob,item.CredentialBlobSize).decode("utf-16-le")
    finally:
        function("CredFree",[ct.c_void_p],None)(p)

def save(nick,password,target=TARGET):
    blob=ct.create_string_buffer(password.encode("utf-16-le"))
    try:
        item=Credential(Type=GENERIC,TargetName=target,UserName=nick,Persist=LOCAL,
                        CredentialBlobSize=ct.sizeof(blob)-1,CredentialBlob=ct.addressof(blob))
        if not function("CredWriteW",[ct.POINTER(Credential),wt.DWORD])(ct.byref(item),0):
            raise ct.WinError(ct.get_last_error())
    finally:
        ct.memset(blob,0,ct.sizeof(blob))

def forget(target=TARGET):
    if not function("CredDeleteW",[wt.LPCWSTR,wt.DWORD,wt.DWORD])(target,GENERIC,0):
        if ct.get_last_error()!=NOT_FOUND:
            raise ct.WinError(ct.get_last_error())
