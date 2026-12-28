import threading,re,os,tempfile
from pathlib import Path
from copy import deepcopy
from autoref.services import history
from autoref.services.connection import Notice
from autoref.match.competition import Qualifiers
from autoref.match.referee import check
from autoref.match.players import invite,norm

class Lease:
    def __init__(self,room):
        self.file=None
        check(re.fullmatch(r"#mp_\d+",room),"Invalid channel")
        f=(Path(tempfile.gettempdir())/("AutoRef-"+room[1:]+".lock")).open("a+b")
        try:
            if os.name=="nt":
                import msvcrt
                f.seek(0)
                msvcrt.locking(f.fileno(),msvcrt.LK_NBLCK,1)
            else:
                import fcntl
                fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB)
            self.file=f
        except OSError:f.close()
    def close(self):
        if self.file:self.file.close()
        self.file=None

class QualDesk:
    def cancel_auto(self):
        self.timer=None
        if self.link:self.link.discard_pending()

    def publish(self,target,text,kind="notice"):
        r=self.ref
        revision=r.s["revision"]
        if not self.link:
            self.note("•" if target else "→",f"PM → {target}  {text}" if target else text)
            return
        link=self.link
        def valid():
            return (self.ref is r and self.link is link and self.online and
                    r.notice_valid(target,kind,revision))
        link.manual.put(Notice(target,text,valid))

    def guard_message(self,msg):
        r=self.ref
        if not isinstance(r,Qualifiers):return True
        s=r.s
        if s.get("readonly") or s.get("call") or not self.online:return False
        if msg.startswith("!mp invite "):
            return s["phase"] in ("lobby","ready") and any(
                msg==invite(uid) and r.invite_missing(uid) and (uid not in s["visited"] or not r.checking_slots())
                for uid in r.presence())
        if msg=="!mp close":return s.get("close_ok") and not s["queue"] and s["phase"]=="done"
        if msg=="!mp start 5" and (s.get("lineup_change") or s["phase"]!="starting"):return False
        return True

    def start_scan(self,auth=None):
        r=self.ref
        s=r.s
        if auth:self.oauth={k:auth.get(k) for k in ("client","secret")}
        if not s.get("channel"):return
        if getattr(self,"scan",{}).get("state")=="busy":return
        self.plan=None
        if not (self.oauth.get("client") and self.oauth.get("secret")):
            self.scan=dict(state="no_auth")
            return
        stamp=self.scan=dict(state="busy")
        channel=s["channel"]
        revision=s["revision"]
        version=s.get("play_version",0)
        credentials=self.oauth.copy()
        def work():
            try:
                data=history.fetch(channel[4:],credentials)
                with self.lock:
                    if self.ref is not r or self.scan is not stamp:return
                    check(revision==s["revision"] and version==s.get("play_version",0),"现场已变化，请重新扫描 / Room changed")
                    self.plan=history.proposal(r,data)
                    stamp.update(state="ready",count=len(self.plan["results"]),pending=len(self.plan["queue"]),
                                 detail=[r.run_code(i)+" · "+str(len(v["players"])) for i,v in enumerate(self.plan["results"])],
                                 at=r.clock(),revision=revision,version=version)
            except Exception as e:
                with self.lock:
                    if self.ref is r and self.scan is stamp:stamp.update(state="error",error=str(e)[:180])
        threading.Thread(target=work,daemon=True).start()

    def q_event(self,n,m):
        r=self.ref
        s=r.s
        if n=="•" and re.search(r"offline|not found|blocked",m,re.I):
            for v in r.roster_view():
                if norm(v["name"]) in norm(m):
                    if norm(v["name"]) in s.get("dc_notices",{}):
                        s.setdefault("pm_retry",{})[norm(v["name"])]=True
                    s["pm_failure"]=v["name"]
        if n=="@pmfail":
            if norm(m) in s.get("dc_notices",{}):
                s.setdefault("pm_retry",{})[norm(m)]=True
            s["pm_failure"]=m
            r.record(["private delivery failed",m])
            return True
        if n=="@joined":
            if getattr(self,"lease",None):self.lease.close()
            self.lease=Lease(m)
            if not self.lease.file:
                s.update(readonly=True,manual=True,channel=m,error="另一实例已接管此房间，只读 / Another instance controls this room")
                self.link.hold=True
                self.online=True
                return True
            s.pop("readonly",None)
            if self.restore or self.attach:
                s["needs_sync"]=True
                s["channel"]=m
                if not self.link.hold:self.start_scan()
        if n in ("@depart","@offline"):
            self.cancel_auto()
            self.link.hold=True
        if n=="BanchoBot":
            if m.rstrip(".!") in ("The match has started","The match has finished","Aborted the match","Match aborted","The match was aborted"):
                s["play_version"]=s.get("play_version",0)+1
                if s.get("manual"):
                    s["needs_sync"]=True
                    self.scan={}
                    self.plan=None
            if m.startswith("Room name:") and not r.snapshot:r.query_until=r.clock()+6
            if m.startswith("Players: ") and r.snapshot and r.snapshot.get("count") is not None:r.dirty=True
            if m.rstrip("!.")=="The match has started" and s["phase"]!="starting" and not s.get("manual") and s["phase"]!="playing":
                s["needs_sync"]=True
                r.call_ref("外部开局，请核对 MP / External start")
        if n=="→" and m=="!mp settings" and r.snapshot:r.query_until=r.clock()+5
        return False

    def q_action(self,op,d):
        r=self.ref
        s=r.s
        if s.get("storage"):raise ValueError("请先重试保存 / Retry save first")
        if op=="claim":
            check(s.get("readonly"),"Already controlled")
            self.lease=Lease(s["channel"])
            check(self.lease.file,"另一实例仍在执裁 / Room in use")
            self.await_join=False
            s.pop("readonly")
            s.pop("error",None)
            s["needs_sync"]=True
            self.link.manual.put("!mp settings")
            self.start_scan(d.get("auth"))
            return True
        check(not s.get("readonly"),"只读房间 / Read only")
        if op=="rescan":
            check(s.get("manual"),"请先人工接管 / Take over first")
            self.start_scan(d.get("auth"))
        elif op=="apply_scan":
            check(self.plan and self.scan.get("state")=="ready" and self.scan["revision"]==s["revision"] and
                  self.scan["version"]==s.get("play_version",0) and r.clock()-self.scan["at"]<60,"请重新扫描 / Rescan first")
            history.apply(r,self.plan)
            self.history=[]
            self.plan=None
            self.scan={}
            s.pop("needs_sync",None)
        elif op=="recheck":
            if s.get("manual") or s.get("call"):
                if self.link:self.link.manual.put("!mp settings")
            else:
                r.cancel_short()
                r.snapshot=r.deferred=None
                r.retries=0
                r.inspect("start" if s["phase"]=="ready" else "begin" if s["phase"]=="lobby" else "sync")
        elif op=="waive":
            check(not s.get("manual"),"Manual mode")
            r.waive()
        elif op=="resolve_score":
            check(s.get("conflict") and s.get("call") and not s.get("manual"),"No score conflict")
            name,first,second=s.pop("conflict")
            s["scores"][name]=second if d["second"] else first
            r.record(["score decision",name,first,second,s["scores"][name]])
        else:
            if op=="align":
                check(s["phase"] not in ("playing","starting"),"请等待比赛结束")
            if op=="close" or op=="send" and d.get("m","").strip().lower()=="!mp close":
                check(not s["queue"] and not s.get("finish_wait") and not s.get("call") and not s.get("conflict"),"仍有待处理事项 / Unresolved items")
                if op=="close":check(s.get("close_ok") or r.preview,"请先核对成绩")
            if op=="manual" and s.get("manual") and not d.get("on",False):
                check(not s.get("needs_sync") and not s.get("conflict"),"请先核对 MP 或校准进度 / Verify progress first")
            if op=="release":check(not s.get("needs_sync") and not s.get("conflict"),"请先核对 / Verify first")
            return False
        return True
