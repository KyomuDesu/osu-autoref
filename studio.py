import sys,time,json,threading,re,traceback,uuid
from pathlib import Path
from copy import deepcopy
from datetime import datetime
from autoref.match.referee import validate,check
from autoref.match.players import parse_list,invite,norm
from autoref.services.connection import Link,room_channel,authenticate,Notice
from autoref.match import breaks
from autoref.match.schedule import parse_start,ZONES,default_zone
from autoref.desk.guide import build_rooms,title
from autoref.match.engine import Engine,DEFAULT
from autoref.desk.simulation import Simulation
from autoref.services import vault
from autoref.services import osu_api
from autoref.services.chat import Badges,http_url
from autoref.desk.room_state import room_title,observe,CLOSED,RoomQuery,START_INVALIDATED
from autoref.match.messages import translate
from autoref.desk.rollback import checkpoints,choices,undo

ROOT=Path(__file__).resolve().parent
BASE=Path(sys.executable).parent if getattr(sys,"frozen",False) else ROOT.parent
DATA=BASE/"RefData"

def purge_records(profile,ids=None):
    # Only records carrying an exact profile and match reference are eligible.
    selected=[]
    for path in DATA.glob("match-*.json"):
        if not re.fullmatch("match-[0-9a-f]+",path.stem) or path.is_symlink():continue
        try:ref=read(path)["c"].get("game_ref") or {}
        except (OSError,ValueError,KeyError,TypeError):continue
        if ref.get("profile")==profile and (ids is None or ref.get("id") in ids):
            selected.append(path)
    for path in selected:
        path.with_suffix(".log").unlink(missing_ok=True)
        path.unlink(missing_ok=True)

def expand(actions,pattern,protect=None):
    seq=[]
    counts={}
    for a in actions:
        if not a: continue
        check(a in ("pick","ban","protect"),"Unknown action")
        i=counts.get(a,0)
        order="ABAB" if a=="pick" else (protect or pattern) if a=="protect" else pattern
        seq.extend(a+t for t in ("BA" if order=="ABBA" and i%2 else "AB"))
        counts[a]=i+1
    return " ".join(seq)

def configure(p,j,auth=None,preview=False,progress=None):
    stage=p["stages"][j]
    shared=p.get("common",{})
    match=next((m for m in p.get("games",[]) if m["id"]==p.get("current") and m["sid"]==stage.get("sid")),None)
    if "games" in p: check(match,"请先选一场比赛 / Select a match")
    g={**stage,**shared,**(match or {})}
    q=stage["q"]
    n=g["size"] if q else p["size"]
    o={**DEFAULT,**g["opt"]}
    o["roll_seconds"]=45
    solo=not q and n==1
    if solo:
        o.update(team_pick=False,team_ban=False,team_timeout=False,lock_replay=False,ezhd_two=False)
    o.update(notify_dc=True,personal=False,global_pick=False,grace=0,tb_pause=False,allow_skip=False,fm_quota=not q)
    o["fm_min"]=min(n,2) if n<4 else min(n,max(2,o.get("fm_min",2)))
    if q:
        g.update(makeups=True,late="ref")
        o["pause_count"]=o.get("qual_pause_count",g["opt"].get("pause_count",1))
        o["pause_seconds"]=o.get("qual_pause_seconds",o["pause_seconds"])
    for k,v in DEFAULT.items():
        if type(v)==int: check(type(o[k])==int and 0<=o[k]<=86400,k+" out of range")
    check(0<o["pause_seconds"]<=3600 and o["per_game"]>0 and o["percentage"]<=100,"检查暂停秒数、次数和掉线比例")
    ab=p["short"].strip() or p["name"].strip()
    check(bool(ab),"请填写赛事名称 / Tournament name required")
    if q:
        check(g["room"] in build_rooms(g["groups"],g["extra"]),"请选择房间 / Select lobby")
        teams={"players":parse_list(g["rosters"].get(g["room"],""),explicit=True)}
        n=max(1,len(teams["players"]))
        room=title(ab,g["room"])
        labels={}
    else:
        teams={t:parse_list(g[t]) for t in ("red","blue")}
        if solo:check(all(len(v)==1 for v in teams.values()),"1v1 每方只能填写一位选手 / Enter one player per side for 1v1")
        check(type(p["ts"]) is int and n<=p["ts"]<=16 and all(n<=len(v)<=p["ts"] for v in teams.values()),"检查上场人数和名单容量 / Check roster size")
        labels={t:str(v[0]) if n==1 else g[t+"Name"].strip() for t,v in teams.items()}
        check(all(labels.values()),"请填双方队名 / Both team names required")
        room="!mp make "+ab
    pairs={}
    for line in g["mult"].splitlines():
        if line.strip():
            a,sep,b=line.partition("=")
            check(sep and a.strip() not in pairs,"Player = 1.1")
            pairs[a.strip()]=b.strip()
    check(p["score"] in (0,3),"Only Score / ScoreV2")
    c=dict(room=room,teams=teams,labels=labels,ts=1 if solo else p["ts"],size=n,invite="all" if q or solo else p["invite"],
           lang=p["lang"],mode=0,score=p["score"],team_mode=0 if q or (n==1 and p["h2h"]) else 2,
           rules=[],no_fail=p["nf"],options=o,
           ez=g["ez"] or p["ez"],map_ez=g["factors"],multipliers=pairs,stage=g.get("abbr","").strip() or g["name"],
           passes=g["passes"],clear_seconds=g["clear"],solo_seconds=g["solo"],late=g["late"],makeups=g["makeups"],
           draft=expand(g["actions"],g["pattern"],g.get("protectPattern")),bo=1+2*g["actions"].count("pick"),order=g["order"],
           roll_policy=g.get("roll_policy","split"),protect_first=g["protect"],pick_first=g["pick"],ban_first=g["ban"],reverse_roll=g["reverse"],
           ready_seconds=g["ready"],draft_seconds=g["draft"])
    c.update(tb_weight=bool(g.get("tbWeight")),qual_fm=bool(stage.get("qualFM")))
    if o.get("ezhd_two") and not o.get("allow_ez"):o["ezhd_two"]=False
    if q: c["walkins"]=bool(g.get("walkins"))
    check(not q or (g["passes"]>=1 and min(g["clear"],g["solo"])>0),"检查补图时限 / Check make-up times")
    for f in [*(v for v in g["factors"].values() if v),o["fm_ez"] or "1",o["tb_ez"] or "1"]:
        check(re.fullmatch(r"\d{1,4}(\.\d{1,6})?",str(f)) and float(f)>0,"Invalid EZ multiplier")
    c["map_ez"]={k:v for k,v in c["map_ez"].items() if v and g.get("perMap",True)}
    if not g.get("sameEZ",True):
        c["ezhd"]=g.get("ezhd") or c["ez"]
        c["map_ezhd"]={k:v for k,v in g.get("hdFactors",{}).items() if v and g.get("perMap")}
        for value in [c["ezhd"],*c["map_ezhd"].values()]:
            check(re.fullmatch(r"\d{1,4}(\.\d{1,6})?",str(value)) and float(value)>0,"Invalid EZHD multiplier")
    validate(c,g["pool"])
    if not q:
        check(2*(g["actions"].count("protect")+g["actions"].count("ban"))<len(c["maps"]),"保图与禁图数量过多 / Too few maps")
    if match: c["game_ref"]=dict(profile=p["id"],id=match["id"])
    if g.get("kind") in ("swiss","group"):
        for m in g.get("fixtures",[]):
            if m["id"]==g.get("active") and (m["red"],m["blue"],m["a"],m["b"])==(g["red"],g["blue"],g["redName"],g["blueName"]):
                c["fixture"]=dict(profile=p["id"],stage=g["sid"],id=m["id"])
    if g["scheduled"]:
        steps=[]
        for m,a in g["penalties"]:
            check(a in (["warn","ref","absent"] if q else ["warn","ref","ff","ban","protect","both"]) and m>(steps[-1][0] if steps else -1),"迟到分钟数须递增 / Use increasing minutes")
            steps.append([m,a])
        c["schedule"]=dict(tz=g.get("tz",p["tz"]),start=parse_start(g["date"],g["time"],g.get("tz",p["tz"])),rules=steps,full=g["full"])
        if not preview and not g.get("channel"):check(c["schedule"]["start"]//60>=time.time()//60,"开赛时间不能早于当前时间 / Start time is in the past")
    if auth and auth.get("client") and auth.get("secret"):
        c["duration"]=osu_api.verify(auth["client"],auth["secret"],c,progress or (lambda x:None))
    if not preview and o["percentage"] and not (q and c["makeups"]): check(c.get("duration") and all(c["duration"].values()),"请在设置中填写 OAuth 并核对谱面掉血时长 / Check OAuth and map hit length")
    if not q:
        if n==1:
            for t,v in teams.items():
                if not preview and isinstance(v[0],int): check(c.get("resolved"),"1v1 数字 UID 请配置 OAuth 或改填游戏名 / Enter names or use OAuth")
                labels[t]=c.get("resolved",{}).get(str(v[0]),labels[t])
        c["room"]=room_title(ab,labels["red"],labels["blue"])
        check(len(c["room"].encode())<300 and not re.search(r"[\r\n\x00]",c["room"]),"Invalid room title")
    return c

def dump(name,value):
    path=DATA/name
    temp=path.with_suffix(".tmp")
    temp.write_text(json.dumps(value,ensure_ascii=False,indent=2),encoding="utf8")
    temp.replace(path)

def read(path):
    return json.loads(path.read_text("utf8"))

from autoref.desk.desk_qual import QualDesk,Qualifiers

class Desk(QualDesk,Simulation):
    def __init__(self):
        DATA.mkdir(exist_ok=True)
        self.lock=threading.RLock()
        self.sync_lock=threading.Lock()
        from autoref.services.app_update import Updater
        self.updater=Updater(DATA)
        self.login=None
        self.link=self.ref=self.pending=None
        self.online=False
        self.logs=[]
        self.session=""
        self.key=""
        self.last=None
        self.timer=None
        threading.Thread(target=self._loop,daemon=True).start()

    def note(self,nick,msg):
        self.logs.append([time.strftime("%H:%M:%S"),nick,msg])
        if self.key and not (self.ref and self.ref.s.get("readonly")):
            try:
                with (DATA/(self.key+".log")).open("a",encoding="utf8") as f:
                    f.write(json.dumps(self.logs[-1],ensure_ascii=False)+"\n")
            except OSError as e:self.storage_error(e)

    def _save(self):
        if self.ref and self.session=="live" and not self.ref.s.get("readonly") and not (self.ref.q and getattr(self,"await_join",False)):
            state=dict(c=self.ref.c,s=self.ref.s,history=getattr(self,"history",[]))
            if state!=self.last:
                try:dump(self.key+".json",state)
                except OSError as e:
                    self.storage_error(e)
                    return
                self.last=deepcopy(state)

    def storage_error(self,e):
        if self.ref:
            self.ref.s.update(error="存档失败，请导出记录 / Save failed: "+str(e),manual=True,storage=True)
            if self.link:
                self.link.hold=True
                self.link.discard_pending()

    def _send(self,m):
        r=self.ref
        if r.s.get("manual"): return
        if m==getattr(r,"paused_ready_text",None) and self.session!="demo":
            token=breaks.player_timer(r)
            self.link.chat.put(Notice(None,"[AutoRef] "+m,lambda: self.ref is r and
                r.pause_ready_valid and r.stop_requested is None and breaks.auto_timer_valid(r,token)))
            return
        if not m.startswith("!mp "):
            from autoref.match.messages import public_text
            m=public_text(m,r)
            if not m:return
            if len(m.encode())>440:
                part=m[:400]
                while len(part.encode())>420:part=part[:-1]
                cut=part.rfind(" ")
                if cut<40:cut=len(part)
                self._send(m[:cut])
                self._send("[AutoRef] "+m[cut:].strip())
                return
        if self.session=="demo":
            self.note("→",m)
            return
        if m.startswith("!mp timer "):
            # Two timers may have identical text and phase. Only send the latest.
            ticket=self.timer=(m,r.s["phase"],r.s["step"],r.s.get("attempt"))
            q=self.link.urgent if r.s["phase"]=="paused" else self.link.out
            q.put(Notice(None,m,lambda:self.timer is ticket and self.ref is r))
            return
        if m=="!mp aborttimer" and r.stop_requested is not None:
            link=self.link
            token=breaks.player_timer(r)
            requested=r.stop_requested
            def valid_stop():
                if self.ref is not r or self.link is not link or r.stop_requested!=requested:return False
                if breaks.auto_timer_valid(r,token):return True
                # The command never left the queue. Do not wait for an abort receipt.
                r.stop_requested=None
                return False
            link.manual.put(Notice(None,m,valid_stop))
            return
        if m in ("!mp aborttimer","!mp abort"):
            self.link.urgent.put(m)
        elif r.s.get("call") or r.s.get("manual"):
            if not m.startswith("!"): self.link.manual.put(m)
        else:
            self.link.out.put(m)

    def publish_decisions(self,posts):
        for text in posts:
            if self.link:self.link.manual.put((None,"[AutoRef] "+text,"manual"))
            else:self.note("↗","[AutoRef] "+text)

    def _valid(self,m):
        if isinstance(m,Notice):m=m.text
        s=self.ref.s
        if s.get("closed") or s.get("manual") or not self.guard_message(m): return False
        if m.startswith("!mp invite ") and not self.ref.q:
            return any(invite(uid)==m and self.ref.invite_missing(uid) for team in self.ref.teams.values() for uid in team)
        if m=="!mp close":return s["phase"]=="done" and bool(s.get("closing")) and not s.get("call")
        if m=="!mp aborttimer": return True
        if m=="!mp abort": return s["phase"]=="aborting"
        if s.get("call") or s.get("manual"): return False
        if m.startswith(("!mp map ","!mp mods ")):
            if (s["phase"]!="ready" or s.get("readonly") or s.get("closing")
                    or s.get("room_view",{}).get("status") in ("starting","playing","closed")):
                return False
            if m.startswith("!mp map "):
                beatmap=self.ref.pool.get(s.get("key"))
                return beatmap is not None and m==f"!mp map {beatmap} {self.ref.c.get('mode',0)}"
            return m=="!mp mods "+(" ".join(self.ref.mods()) or "None")
        if m=="!mp start 5": return (s["phase"]=="starting" and not s.get("start_sent")
            and s.get("room_view",{}).get("status") not in ("starting","playing"))
        if m.startswith("!mp timer "): return self.timer==(m,s["phase"],s["step"],s.get("attempt")) and bool(s.get("deadline"))
        return True

    def _closed(self):
        r=self.ref
        s=r.s
        s.update(closed=True,manual=False,deadline=0)
        for key in ("call","closing","error","manual_start"):
            s.pop(key,None)
        s.setdefault("room_view",{}).update(status="closed",until=0)
        r.snapshot=None
        r.record(["closed",s.get("channel")])
        self.online=False
        if self.link:
            self.link.hold=True
            self.link.discard_pending()
            self.link.stop.set()
        if getattr(self,"lease",None):self.lease.close()

    def _event(self,n,m):
        r=self.ref
        s=r.s
        if n=="@private":
            self.note("•",m)
            return
        if n=="@refs":
            self.note("BanchoBot",m)
            if hasattr(self,"badges"):self.badges.signal("BanchoBot",m)
            return
        if s.get("manual") and (n=="@manual" or getattr(self,"badges",None) and self.badges.is_referee(n)):
            if re.match(r"^!mp (?:timer|start|map)(?:\s|$)",m.strip(),re.I):r.manual_timer=None
        if n=="@manual":
            self.note("↗",m)
            n="→"
        else:self.note(n,m)
        if hasattr(self,"badges"):
            self.badges.signal(n,m)
            if (re.match(r"^!mp (addref|removeref)\s+",m,re.I) and self.link and
                not (self.link.hold or s.get("manual") or s.get("call") or s.get("readonly") or s.get("closed")) and
                self.badges.clock()>self.badges.requested):
                self.badges.requested=self.badges.clock()+8
                self.link.out.put("!mp listrefs")
        if s.get("closed"): return
        if isinstance(r,Qualifiers) and self.q_event(n,m):return
        if n=="@joined":
            self.await_join=False
            s.pop("closing",None)
            s["room_view"]={}
            self.online=True
            s.pop("error",None)
            s["channel"]=m
            if s.get("manual") and self.link.hold:
                # The operator already took over before JOIN was confirmed.
                return
            if self.restore or getattr(self,"attach",False):
                if s["phase"] in ("starting","playing","aborting"): s.update(phase="review",reason="请核对断线期间的比赛进度 / Check progress after reconnect",deadline=0)
                s["manual"]=False
                r.manual(True)
                self.link.hold=True
                if not getattr(self.link,"confirmed_settings",False):self.link.manual.put("!mp settings")
            else: r.setup()
            if self.link and not s.get("readonly") and hasattr(self,"badges"):
                (self.link.manual if self.link.hold else self.link.out).put("!mp listrefs")
        elif n=="@gone" or n=="@depart" and (s.get("closing",0)>r.clock() or CLOSED.fullmatch(m) or "match closed" in m.lower()):
            self._closed()
        elif n in ("@offline","@depart"):
            s.pop("closing",None)
            if n=="@depart": m=m or "已离开房间 / Left room"
            self.online=False
            s.pop("resume_requested",None)
            s.pop("manual_start_until",None)
            self.pending=None
            if getattr(self.link,"channel",None):
                s["channel"]=self.link.channel
                if not getattr(self,"attach",False):self.await_join=False
            s["error"]=("已与房间断开，无法接收 !ref。请重连或用其他客户端接管。 / Disconnected · "+m) if r.q else m
        elif n=="•" and m=="登录成功" and self.pending:
            try: vault.save(*self.pending)
            except Exception as e: self.note("!",str(e))
            self.pending=None
        elif n=="→":
            if re.fullmatch(r"!mp start(?: \d+)?",m,re.I):
                s["start_sent"]=True
            if m.startswith("!mp timer ") and s.get("break_pending") and m==f"!mp timer {s['break_pending'][1]}":
                s["break_sent"]=True
            if m.startswith("!mp timer ") and self._valid(m) and not s.get("manual"):
                r.arm(int(m.split()[-1]))
                if s.get("close_at"):s["close_at"]=s["deadline"]
                if s["phase"]=="paused": s["timer_sent"]=True
            if m.strip().lower()=="!mp close": s["closing"]=r.clock()+12
            if m=="!mp settings" and getattr(r,"desk_query_pending",False):
                r.desk_query_pending=False
                r.desk_query=RoomQuery(r)
            elif m.strip().lower()=="!mp settings" and not r.snapshot:
                r.snapshot=dict(purpose="observe",rows={},mods=set())
        elif n=="BanchoBot":
            query=getattr(r,"desk_query",None)
            if query:
                consumed=query.receive(r,m)
                if r.clock()>=query.until or (not consumed and m.startswith("Room name:")):
                    r.desk_query=None
                if consumed:return
            if m.rstrip("!.") in ("The match has started","Aborted the match start timer","Aborted the match","The match has finished"):
                s.pop("start_sent",None)
                if self.link:
                    self.link.start_sent=False
                    self.link.abort_sent=False
                if m.rstrip("!.")=="The match has started": self.history=[]
            if (self.link and s["phase"]=="starting" and not s.get("manual")
                    and not s.get("start_sent") and s.get("room_view",{}).get("status")!="starting"
                    and START_INVALIDATED.search(m)):
                # Serialize with the IRC writer. Only withdraw an unsent automatic start.
                with self.link.gate:
                    if not self.link.start_sent:
                        s.update(phase="ready",forced=False,ready_check=False)
                        r.arm(0)
                        r.last_check=None
                        r.poll_at=r.clock()+1
            observed=observe(r,m)
            if m=="Aborted the match" and s.get("manual") and s.get("pending_review_change") and s["phase"]=="paused" and not s.get("scores"):
                s.pop("pending_review_change",None)
            if not r.q and m.rstrip(".!") in ("Aborted the match start timer","Aborted the match","The match has started","The match has finished"):
                s.pop("manual_start_until",None)
                s.pop("handoff_error",None)
            if observed=="external" and s.get("manual") and not r.q:
                s["pending_review_change"]=True
                if s.get("previous")=="paused" and s.get("before") in ("ready","draft"):
                    s["unbound_play"]=dict(scores=[],started=r.clock(),map=s["room_view"].get("map"))
                    if s.get("resume_requested"):self.request_live_snapshot()
            elif s.get("unbound_play") and s.get("manual"):
                if " finished playing (Score:" in m:s["unbound_play"]["scores"].append(m)
                if m.rstrip(".!") in ("The match has finished","The match was aborted","Aborted the match","Match aborted"):
                    s.pop("unbound_play",None)
                    s.pop("resume_requested",None)
            if observed=="external":return
            if observed=="closed":
                self._closed()
                return
            if m.startswith("Room name:") and r.snapshot and r.snapshot["purpose"]=="observe":
                r.snapshot=dict(purpose="observe",rows={},mods=set())
            if m.rstrip("!.")=="The match has started": m="The match has started!"
            if m.rstrip("!.")=="The match has finished": m="The match has finished!"
            if m.rstrip("!.") in ("Aborted the match","The match was aborted","Match aborted"): m="Aborted the match"
            checkpoints(self,r.system,m)
            if s.get("resume_requested") and s.get("unbound_play") and m.startswith("Slot ") and not r.snapshot:self.sync_handoff()
        elif n!="•" and self.link and norm(n)==norm(self.link.nick) and m.strip().lower()=="!mp close":
            s["closing"]=r.clock()+12
        elif n!="•":
            r.listen(n,m,self.badges.refs if hasattr(self,"badges") else set())
            if self.link and not r.q and s["phase"]=="starting" and m.strip().lower()=="!ref":
                # The IRC writer can be one event ahead of the desk's local echo.
                with self.link.gate:
                    if getattr(self.link,"start_sent",False):s["start_sent"]=True
                    checkpoints(self,r.player,n,m)
            else:
                checkpoints(self,r.player,n,m)

    def request_live_snapshot(self):
        r=self.ref
        s=r.s
        pending=s["unbound_play"]
        if pending.get("requested") or not self.link:return
        pending["requested"]=r.clock()
        s["resume_requested"]=True
        r.last_check=None
        if not r.snapshot and self.link.manual.empty():self.link.manual.put((None,"!mp settings","manual"))

    def sync_handoff(self):
        r=self.ref
        s=r.s
        if r.q or not s.get("manual") or not self.online:return
        view=s.get("room_view",{})
        if view.get("status")=="starting" and s["phase"]=="paused" and not r.snapshot:
            r.follow_start()
        if not s.get("resume_requested"):return
        pending=s.get("unbound_play")
        if pending and view.get("status")=="playing":
            if not pending.get("requested"):
                self.request_live_snapshot()
                return
            if not getattr(r,"last_check",None) and r.clock()-pending["requested"]<10:return
            if pending["map"] and pending["map"]!=view.get("map"):
                s.pop("resume_requested",None)
                return
            s.update(phase="paused",pending_review_change=False)
            if not r.follow_start():
                s.update(phase="review",pending_review_change=True,reason="无法确认当前谱面或上场阵容 / Map or lineup unverified")
                s.pop("resume_requested",None)
                return
            s.update(phase="playing",started=pending["started"])
            s.pop("unbound_play",None)
            view["unverified"]=False
            for event in pending["scores"]:r.system(event)
        if s.get("pending_review_change") or view.get("failure"):
            s.pop("resume_requested",None)
            return
        if s["phase"] in ("starting","playing") or (s["phase"]=="paused" and (s.get("before")=="settle" or (s.get("resume_target") and view.get("status")=="finished"))):
            if self.link and not self.link.manual.empty():return
            s.pop("resume_requested",None)
            s.pop("manual_start_until",None)
            if self.link:self.link.hold=False
            r.manual(False)
            if s["phase"]=="starting":r.arm(max(15,view.get("until",0)-r.clock()+10))
        elif r.clock()>=s.get("manual_start_until",0):
            s.pop("resume_requested",None)
            s["handoff_error"]="未收到开赛确认，请检查房间倒计时。 / No start confirmation."

    def _loop(self):
        while not getattr(self,"retired",False):
            time.sleep(.06)
            with self.lock:
                if not self.link: continue
                try:
                    trace=getattr(self.link,"trace",None)
                    while trace and not trace.empty():self.note("IRC",trace.get_nowait())
                    while not self.link.events.empty(): self._event(*self.link.events.get_nowait())
                    if self.online:
                        self.sync_handoff()
                        r=self.ref
                        r.waiting=not self.link.out.empty() or not self.link.urgent.empty()
                        if r.s.get("closing") and r.clock()>=r.s["closing"]:
                            r.s.pop("closing")
                            r.s.setdefault("room_view",{})["failure"]="关房未确认 / Close not confirmed"
                            if r.q:r.call_ref("关房未确认，请核对 MP / Close unconfirmed")
                        if not any(r.s.get(k) for k in ("manual","call","closing")):
                            if r.s.get("deadline") and r.remaining()<=0: checkpoints(self,r.tick)
                            else: r.tick()
                    self._save()
                except Exception as e:
                    self.link.hold=True
                    self.online=False
                    self.ref.s["error"]=str(e)
                    self.note("!",traceback.format_exc())

    def _start(self,d,op):
        check(not self.ref,"Disconnect first")
        check(op!="live" or not d["p"].get("sample"),"Offline sample only")
        auth=d.get("auth",{})
        if op!="demo": check(self.login,"请先登录 / Sign in first")
        self.restore=op=="restore"
        state=None
        ch=None
        if self.restore:
            check(re.fullmatch("match-[0-9a-f]+",d["key"]),"Bad key")
            old=read(DATA/(d["key"]+".json"))
            c,state=old["c"],old["s"]
            ch=room_channel(state["channel"])
        else:
            c=configure(d["p"],d["j"],auth if op=="live" else None,op=="demo")
            if d.get("channel"): ch=room_channel(d["channel"])
        if op!="demo":
            nick,pw=self.login
            if not pw:
                pair=vault.read()
                if pair and pair[0]==nick: pw=pair[1]
            check(re.fullmatch(r"[A-Za-z0-9_\[\] -]{1,16}",nick) and pw and not re.search(r"[\r\n]",pw),"请填写 IRC 登录信息 / IRC login required")
            self.pending=None
        self.await_join=bool(ch)
        self.attach=bool(ch) and not self.restore
        if self.attach and "players" in c["teams"]:
            for path in sorted(DATA.glob("match-*.json"),key=lambda v:-v.stat().st_mtime):
                prev=read(path)
                if prev["s"].get("channel")==ch and prev["c"].get("game_ref")==c.get("game_ref") and c.get("game_ref") and not prev["s"].get("closed"):
                    old=prev
                    c,state=old["c"],old["s"]
                    self.restore=True
                    d["key"]=path.stem
                    break
        if hasattr(self,"admit"):self.admit(c,ch)
        self.logs=[]
        self.last=self.timer=None
        self.session="demo" if op=="demo" else "live"
        self.key=d["key"] if self.restore else "match-"+uuid.uuid4().hex
        self.history=old.get("history",[]) if self.restore else []
        self.scan={}
        self.plan=None
        self.oauth={k:auth.get(k) for k in ("client","secret")}
        self.ref=r=(Qualifiers if "players" in c["teams"] else Engine)(c,self._send,state)
        if r.q:
            r.queue_notice=self.publish
            r.cancel=self.cancel_auto
            self.sound=True
        self.badges=Badges(nick if op!="demo" else "Referee")
        r.is_referee=self.badges.is_referee
        if not r.q:r.match_auth=self.oauth
        self.online=r.preview=op=="demo"
        r.live=not r.preview
        if r.preview: r.setup()
        else:
            self.link=getattr(self,"connect",Link)(nick,pw,c["room"],ch)
            self.link.valid=self._valid
        if not (r.q and ch): self._save()

    def _state(self):
        if not self.ref: return {}
        r=self.ref
        s=r.s
        view=s.get("room_view",{})
        roster=r.roster_view()
        names={v["uid"]:v["name"] for v in roster}
        from autoref.desk.reconcile import revision
        token=r.manual_timer if s.get("manual") and hasattr(r,"manual_timer") else breaks.player_timer(r)
        can_stop=breaks.manual_timer_valid(r,token) if s.get("manual") else breaks.auto_timer_valid(r,token)
        return dict(rechecking=bool(r.snapshot or r.deferred=="start"),teamTimeout=r.team_timeout_options(),canUnpause=can_stop and r.stop_requested is None,protectForm=r.protect_form(),finishAlert=r.finish_watch.alert if s["phase"]=="playing" and not s.get("manual") and not s.get("call") else None,abortRequests=r.local_alerts,limits={k:r.opt.get(k) for k in ("ban_limit","pick_limit","nm_limit","nm_ban","protect_group")},clockNow=r.clock(),reviewVersion=revision(r) if not r.q and s.get("manual") else None,draft=r.c.get("draft","").split(),pool=list(r.pool),privateProtect=r.c.get("protect_first")=="private",refs=sorted(self.badges.refs) if hasattr(self,"badges") else [],refname=self.badges.nick if hasattr(self,"badges") else "",scan=getattr(self,"scan",{}),missing=[names.get(uid,str(uid)) for uid in r.presence()] if isinstance(r,Qualifiers) else [],order=list(r.pool) if r.q else [],passes=r.c.get("passes",1),roster=roster,checking=bool(r.force_until),minimum=len(roster) if r.q else r.c["size"],capacity=16,undo=choices(self),game_ref=r.c.get("game_ref"),room_left=max(0,round(view.get("until",0)-r.clock())),s=s,logs=self.logs[-120:],online=self.online,demo=r.preview,room=r.c["room"],labels=r.c["labels"],
                    left=round(r.remaining()),legal=r.legal() if s["phase"]=="draft" or (s.get("manual") and s["phase"]=="paused" and s.get("before")=="draft") else [],q=r.q,bo=r.c["bo"],key=self.key)

    def detach_finished(self):
        if self.ref and (self.ref.s.get("closed") or (not self.online and self.ref.s.get("error"))):
            self._do("disconnect",{})

    def sync(self,d):
        from autoref.services.syncdata import exchange
        def load_file(name,default):
            return read(DATA/name) if (DATA/name).exists() else default
        key=d.get("profile")
        repo=d["repo"].strip().lower()
        with self.sync_lock:
            with self.lock:
                self.detach_finished()
                check(not self.ref,"比赛期间不可同步 / Sync after the match")
                links=load_file("preferences.json",{}).get("links",{})
                if key:
                    check(links.get(key,{}).get("repo")==repo,"请先绑定此赛事仓库 / Bind repository first")
                else:check(not d.get("upload"),"Select a tournament")
                old=load_file("profiles.json",[])
                meta=load_file("sync-state.json",{})
            if key:check(any(v["id"]==key for v in old),"请先保存赛事 / Save first")
            items,meta[repo]=exchange(repo,old,meta.get(repo,{}),key if d.get("upload") else None,key,d.get("parts"),d.get("accept"))
            if not key:
                key=next(iter(set(i["id"] for i in items)-set(i["id"] for i in old)),None)
                check(key,"该赛事已经存在，请在赛事内更新 / Already imported")
            with self.lock:
                check(not self.ref and old==load_file("profiles.json",[]),"本地有更新，请重试 / Local data changed")
                prefs=load_file("preferences.json",{})
                check(prefs.get("links",{})==links,"配置已变化 / Settings changed")
                if key not in links:
                    prefs.setdefault("links",{})[key]={"repo":repo,"auto":False}
                    dump("preferences.json",prefs)
                if d.get("parts"):
                    prefs["links"][key]["parts"]=d["parts"]
                    dump("preferences.json",prefs)
                if items!=old:
                    dump("profiles-before-sync.json",old)
                    dump("profiles.json",items)
                dump("sync-state.json",meta)
                return items

    def dispatch(self,op,d):
        if op=="sync" and "repo" in d:
            try:return dict(ok=True,data=self.sync(d))
            except Exception as e:return dict(ok=False,error=str(e))
        with self.lock:
            try: return dict(ok=True,data=self._do(op,d))
            except Exception as e:
                self.note("!",str(e))
                return dict(ok=False,error=str(e))

    def _take_over(self):
        # Local stop, independent of the IRC join and of Bancho referee status.
        r=self.ref
        s=r.s
        s.pop("resume_requested",None)
        self.timer=None
        if self.link:
            self.link.hold=True
            if not s.get("manual"):
                dropped=self.link.discard_pending()
                if s["phase"]=="ready" and isinstance(dropped,list) and any(isinstance(m,str) and m.startswith(("!mp map ","!mp mods ")) for m in dropped):
                    s["reload_map"]=True
        if s.get("manual"):return
        if s["phase"]=="aborting" and not getattr(self.link,"abort_sent",False):
            s.update(phase="playing")
            s.pop("abort_info",None)
            s.pop("abort_key",None)
        if s["phase"]=="starting" and not s.get("start_sent") and not getattr(self.link,"start_sent",False) and s.get("room_view",{}).get("status")!="starting" and not r.preview:
            s.update(phase="ready",forced=False)
            r.arm(0)
        r.manual(True)

    def _do(self,op,d):
        if op=="app_update":return self.updater.action(d.get("mode","status"))
        if op=="updates":
            import webbrowser
            from autoref.services.app_update import VERSION
            suffix="/tag/beta-v"+VERSION if d.get("current") else ""
            return webbrowser.open("https://github.com/KyomuDesu/osu-autoref/releases"+suffix)
        if op=="link":
            import webbrowser
            url=http_url(d["url"])
            check(self.ref and any(url in msg for _,_,msg in self.logs),"链接不在本场记录中 / Unknown link")
            return webbrowser.open(url,new=2)
        if op=="api_credentials":
            target="AutoRef/osu/OAuth"
            if d:
                client,secret=d.get("client","").strip(),d.get("secret","").strip()
                check((not client and not secret) or (client.isdigit() and secret),"Client ID / Client secret")
                if client and d.get("rememberApi",True):vault.save(client,secret,target)
                else:vault.forget(target)
                self.oauth={"client":client,"secret":secret}
                return
            try:pair=vault.read(target)
            except Exception:pair=None
            return dict(client=pair[0],secret=pair[1]) if pair else {}
        if op=="bind_repo":
            key=d["profile"]
            repo=d["repo"].strip().lower()
            check(not repo or re.fullmatch(r"[a-z0-9-]+/[a-z0-9_][a-z0-9_.-]*",repo),"owner/repo")
            path=DATA/"preferences.json"
            prefs=read(path) if path.exists() else {}
            links=prefs.setdefault("links",{})
            check(not any(k!=key and v["repo"]==repo for k,v in links.items()),"仓库已绑定其他赛事 / Repository already linked")
            if repo:links[key]=dict(repo=repo,auto=bool(d.get("auto")),parts=links.get(key,{}).get("parts",["games","pools","rules"]))
            else:links.pop(key,None)
            dump(path.name,prefs)
            return links
        if op=="preferences":
            path=DATA/"preferences.json"
            prefs=read(path) if path.exists() else {}
            if d:
                prefs.update({k:d[k] for k in ("notesSeen","autoUpdate","autoLogin","sound","volume","lang","hideApi","rememberApi","repo","autoSync","appearance","accent","textSize") if k in d})
                dump(path.name,prefs)
            return prefs
        if op=="ring":
            if sys.platform=="win32":
                import winsound
                import io,wave,math,struct
                level=max(0,min(100,int(d.get("volume",50))))/100
                def ding():
                    buf=io.BytesIO()
                    with wave.open(buf,"wb") as wav:
                        wav.setparams((1,2,22050,0,"NONE",""))
                        wav.writeframes(b"".join(struct.pack("<h",int(30000*level**0.75*math.sin(i*2*math.pi*880/22050)*min(1,i/100)*math.exp(-i/2800))) for i in range(7800)))
                    winsound.PlaySound(buf.getvalue(),winsound.SND_MEMORY)
                if level:threading.Thread(target=ding,daemon=True).start()
            return
        if op=="login":
            check(not self.ref,"Disconnect first")
            nick=d["nick"].strip()
            pw=d.get("pw","")
            if not pw:
                pair=vault.read()
                if pair and nick==pair[0]: pw=pair[1]
            authenticate(nick,pw)
            if d.get("remember"): vault.save(nick,pw)
            else: vault.forget()
            self._do("preferences",dict(autoLogin=bool(d.get("remember") and d.get("autoLogin"))))
            self.login=(nick,pw)
            return nick
        if op=="logout":
            check(not self.ref,"Disconnect first")
            vault.forget()
            self._do("preferences",dict(autoLogin=False))
            self.login=None
            return
        if op=="archive":
            key=d["key"]
            check(re.fullmatch(r"match-[0-9a-f]+",key) and key!=self.key,"Active room")
            record=read(DATA/(key+".json"))
            record["s"]["archived"]=True
            dump(key+".json",record)
            return
        if op=="boot":
            profiles=DATA/"profiles.json"
            try: pair=vault.read()
            except Exception: pair=None
            games=[]
            results=[]
            played=[]
            for f in sorted(DATA.glob("match-*.json"),key=lambda f:-f.stat().st_mtime):
                old=read(f)
                if old["s"].get("archived"):continue
                if old["s"]["phase"]=="done" and old["c"].get("game_ref"):
                    played.append(dict(**old["c"]["game_ref"],wins=old["s"]["wins"]))
                if old["s"]["phase"]=="done" and old["c"].get("fixture"):
                    results.append(dict(**old["c"]["fixture"],score=[old["s"]["wins"][t] for t in ("red","blue")]))
                if old["s"].get("channel") and not old["s"].get("closed") and old["s"]["phase"]!="done":
                    games.append([f.stem,old["s"]["channel"],old["c"]["room"]])
            return dict(existingData=getattr(self,"existing_data",False),startup=bool(getattr(self,"startup",False)),account=self.login[0] if self.login else "",played=played,results=results,profiles=read(profiles) if profiles.exists() else [],nick=pair[0] if pair else "",games=games,
                        zones=list(ZONES),tz=default_zone(),opt=DEFAULT,state=self._state())
        if op in ("delete_profile","live","restore","demo","login","logout"):
            self.detach_finished()
        if op=="delete_profile":
            key=d["id"]
            if self.ref and self.ref.c.get("game_ref",{}).get("profile")==key:
                raise ValueError("请先断开该赛事的比赛 / Disconnect this match first")
            path=DATA/"profiles.json"
            profiles=read(path) if path.exists() else []
            remaining=[item for item in profiles if item.get("id")!=key]
            check(key and len(profiles)-len(remaining)==1,"赛事不存在或 ID 重复 / Profile missing or ambiguous")
            original=next(item for item in profiles if item.get("id")==key)
            check(d.get("name") and d["name"]==original.get("name"),"赛事名称不匹配 / Tournament name mismatch")
            dump("profiles.json",remaining)
            self._do("bind_repo",dict(profile=key,repo=""))
            if d.get("purge") is True:purge_records(key)
            return remaining
        if op=="save":
            purge=d.get("purge")
            if purge:
                key=purge["profile"]
                ids=set(purge["ids"])
                def matches(rows):return {m["id"] for p in rows if p["id"]==key for m in p.get("games",[])}
                check(ids<=matches(read(DATA/"profiles.json"))-matches(d["profiles"]),"Invalid removal")
            if (DATA/"profiles.json").exists() and not (DATA/"profiles-before-beta8.json").exists():
                dump("profiles-before-beta8.json",read(DATA/"profiles.json"))
            dump("profiles.json",d["profiles"])
            if purge:purge_records(key,ids)
            return
        if op=="forget": vault.forget(); return
        if op=="retry_save":
            self.ref.s.pop("storage",None)
            self.ref.s.pop("error",None)
            self.last=None
            self._save()
            return self._state()
        if op=="export":
            f="report-"+uuid.uuid4().hex[:8]+".json"
            snapshot=deepcopy(self._state())
            if self.ref and self.ref.q:
                safe=[row for row in self.logs if row[1] in ("BanchoBot","!","→","↶") and not re.search(r"password|secret|token|!mp pass",row[2],re.I)]
                snapshot["logs"]=safe[-120:]
            else:safe=self.logs
            dump(f,dict(state=snapshot,log=safe,config=self.ref.c if self.ref else None))
            return str(DATA/f)
        if op=="verify":
            info=[]
            c=configure(d["p"],d["j"],d.get("auth"),True,info.append)
            return [c["room"],*info]
        if op in ("demo","live","restore"): self._start(d,op)
        if op=="disconnect":
            if not self.ref:return
            self._save()
            check(not self.ref.s.get("storage"),"请先保存记录 / Retry saving before disconnect")
            if self.link:
                self.link.stop.set()
                self.link.discard_pending()
            if getattr(self,"lease",None):self.lease.close()
            self.oauth={}
            self.scan={}
            self.plan=None
            self.link=self.ref=self.pending=None
            self.online=False
            self.key=""
            return
        if op in ("state","demo","live","restore"): return self._state()
        r=self.ref
        s=r.s
        if op=="manual" and not s.get("closed") and d.get("on",not s.get("manual")) is True:
            self._take_over()
            self._save()
            return self._state()
        check(self.online and not s.get("closed"),"Offline")
        check(not s.get("closing"),"等待关房确认 / Waiting for close confirmation")
        if op=="team_timeout":
            options=r.team_timeout_options()
            check(options and d.get("options")==options and d.get("room")==self.key and bool(s.get("manual"))==d.get("manual"),
                  "比赛状态已变化，请重新选择 / Match state changed. Select again.")
            def send_timer(msg):
                if self.link:self.link.manual.put((None,msg,"manual"))
                else:self.note("↗",msg)
            r.team_timeout(d.get("team"),"ref",send_timer if s.get("manual") else None)
            self._save()
            return self._state()
        if op=="break_resolve":
            check(not r.q and s.get("break_issue") and d["decision"] in ("served","retry"),"No pending timeout issue")
            active=s.pop("extra_active",None)
            if d["decision"]=="served":
                if not active and s.get("extra_time"):s["extra_time"].pop(0)
            elif active:s.setdefault("extra_time",[]).insert(0,[active,r.opt["pause_seconds"],s.get("break_owner")])
            s.pop("break_owner",None)
            s.pop("break_issue",None)
            s.pop("break_pending",None)
            s["break_finished"]=True
            r.record(["timeout decision",d["decision"]])
            breaks.restore(r)
            self._save()
            return self._state()
        if op=="recheck":
            check(not s.get("manual") and s["phase"]=="ready" and not s.get("call"),"Not ready")
            if not r.snapshot:
                r.poll_at=float("inf")
                r.inspect("start")
            return self._state()
        if op=="manual_map":
            code=d["code"]
            check(s.get("manual") and not s.get("readonly") and code in r.pool and s["phase"] not in ("starting","playing","aborting") and s.get("room_view",{}).get("status") not in ("playing","starting"),"请在局间人工接管后切图 / Only between maps")
            mods=r.mods(code)
            seconds=r.opt["tb_seconds"] if code=="TB" else r.c["ready_seconds"]
            cmds=["!mp map "+str(r.pool[code])+" 0","!mp mods "+(" ".join(mods) or "None")]
            if seconds:cmds.append(f"!mp timer {seconds}")
            if self.link:check(self.link.manual.empty(),"请等待上一组指令发送完成 / Pending commands")
            for m in cmds:
                if self.link:self.link.manual.put((None,m,"manual"))
                else:self.note("↗",m)
            from autoref.match.messages import fm_notice
            for text in fm_notice(r,code):
                if self.link:self.link.manual.put((None,text,"manual"))
                else:self.note("↗",text)
            r.record(["manual map",code,seconds])
            self._save()
            return self._state()
        if op=="send":
            m=d["m"].strip()
            check(not s.get("readonly") and m and len(d["m"].encode())<=380 and not re.search(r"[\x00-\x1f\x7f]",d["m"]),
                  "消息无效或过长 / Invalid or oversized message")
            query=" ".join(m.lower().split())
            if not s.get("manual") and query in ("!mp settings","!mp listrefs"):
                now=r.clock()
                cooldown=getattr(r,"desk_queries",{})
                if now<cooldown.get(query,0):return self._state()
                if query=="!mp settings" and (r.snapshot or getattr(getattr(r,"desk_query",None),"until",0)>now):
                    return self._state()
                cooldown[query]=now+3
                r.desk_queries=cooldown
                link=self.link
                if link:
                    def valid():
                        if self.ref is not r or self.link is not link or not self.online:return False
                        if any(s.get(k) for k in ("manual","closed","closing","readonly")):return False
                        if query=="!mp settings":
                            if r.snapshot or getattr(getattr(r,"desk_query",None),"until",0)>r.clock():return False
                            r.desk_query_pending=True
                        return True
                    link.chat.put(Notice(None,query,valid))
                else:self.note("↗",query)
                return self._state()
            if m.lower()=="!unpause":
                if s.get("manual"):
                    token=r.manual_timer
                    if self.link:self.link.manual.put((None,m,"manual"))
                    else:self.note("↗",m)
                    if r.stop_requested is None and breaks.manual_timer_valid(r,token):
                        r.stop_requested=r.clock()
                        r.record(["manual unpause",token[0]])
                        if self.link:
                            self.link.manual.put(Notice(None,"!mp aborttimer",lambda:breaks.manual_timer_valid(r,token),manual=True))
                        else:
                            self.note("↗","!mp aborttimer")
                            breaks.finish_stop(r)
                else:
                    check(r.unpause(self.badges.nick),"当前没有可提前结束的选手暂停，或正在等待计时确认。 / No active player timeout or waiting for timer confirmation.")
                self._save()
                return self._state()
            if not m.startswith(("!","/")):
                m=d["m"]
                if self.link:self.link.chat.put((None,m,"manual"))
                else:self.note("↗",m)
                return self._state()
            check(s.get("manual"),"控房指令请先人工接管 / Take over before sending commands")
            d={**d,"m":m}
        if isinstance(r,Qualifiers) and self.q_action(op,d):
            self._save()
            return self._state()
        if op in ("review_preview","review_apply"):
            from autoref.desk import reconcile
            if op=="review_preview":return reconcile.plan(r,d)[1]
            summary,review=reconcile.plan(r,d)
            posts=[]
            if d.get("publish"):
                from autoref.match.messages import corrected_action,corrected_winner
                for i,(team,action,code) in enumerate(summary["log"]):
                    entry=[team,action,code]
                    if action=="protect" and r.c.get("protect_first")=="private":
                        pair=r.protect_pair(summary["log"][:i+1])
                        if pair and s["log"][i-1:i+1]!=summary["log"][i-1:i+1]:posts.append(pair)
                        continue
                    if i<len(s["log"]) and list(s["log"][i])==entry:continue
                    posts.append(corrected_action(r,action,team,code))
                for i,row in enumerate(summary["results"]):
                    old=s["results"][i] if i<len(s["results"]) else {}
                    totals=old.get("totals",{})
                    previous=old.get("winner")
                    if not previous and totals.get("red")!=totals.get("blue"):
                        previous=max(("red","blue"),key=totals.get)
                    if row.get("winner") and (old.get("key"),previous)!=(row["key"],row["winner"]):
                        posts.append(corrected_winner(r,row["key"],row["winner"]))
                for team,action,code in reversed(s["log"][len(summary["log"]):]):
                    detail=corrected_action(r,action,team,code)
                    posts.append(("裁判已撤销" if r.c.get("lang")=="zh" else "The referee undid")+" | "+detail)
            reconcile.apply(r,d)
            for field in ("published_turn","published_final","published_tb"):s.pop(field,None)
            if d.get("publish"):
                target=review["target"]
                posts.append(r.board() if target[0]=="done" else r.board()+f" // BO{r.c['bo']}")
                if target[0]=="draft":
                    if target[1]=="protect" and r.c.get("protect_first")=="private":
                        posts.append("请等待裁判录入双方的 Protect。" if r.c.get("lang")=="zh" else "Waiting for the referee to enter both teams’ Protects.")
                    else:
                        posts.extend(r.turn_lines(r.legal()))
                    if s.get("resume_target"):s["published_turn"]=r.turn_id()
                elif target[0]=="done":
                    s["published_final"]=r.board()
                elif target[0]=="ready" and target[1]=="TB":
                    posts.append("进入 TB！" if r.c.get("lang")=="zh" else "We're going to Tiebreaker!")
                    if s.get("resume_target"):s["published_tb"]=r.board()
                elif target[0]=="ready":
                    posts.append(("当前谱面 | " if r.c.get("lang")=="zh" else "Current map | ")+target[1])
                self.publish_decisions(posts)
            s.pop("pending_review_change",None)
            self.history=[]
            self._save()
            return self._state()
        if op=="order_entry":
            check(not s.get("manual") and not s.get("call"),"Automation paused")
            check(s.get("ref_order") and s["phase"]=="choice" and all(d[k] in ("red","blue") for k in ("pick","ban")),"Invalid order")
            def confirm_order():
                s.pop("ref_order")
                s["first"]={k:d[k] for k in ("pick","ban")}
                pick,ban=r.label(d["pick"]),r.label(d["ban"])
                r.send(f"{pick} 先 Pick | {ban} 先 Ban" if r.c.get("lang")=="zh" else f"{pick} picks first | {ban} bans first")
                r.advance()
            checkpoints(self,confirm_order)
            self._save()
            return self._state()
        if op=="protect_entry":
            checkpoints(self,r.enter_protects,d["step"],d["entries"])
            self._save()
            return self._state()
        if op=="force_close":
            check(r.q and s.get("manual") and d["key"]==self.key,"Check room")
            r.record(["force close",len(s["queue"])])
            if self.link:
                s["closing"]=r.clock()+20
                self.link.manual.put((None,"!mp close","manual"))
            else:self._closed()
            self._save()
            return self._state()
        if op=="absence":
            check(isinstance(r,Qualifiers),"Qualifiers only")
            r.authorize_absences(d["choices"])
            self._save()
            return self._state()
        if op=="reschedule":
            check(s["phase"]=="lobby" or s["phase"]=="paused" and s.get("before")=="lobby","比赛已开始 / Already started")
            stamp=parse_start(d["date"],d["time"],d["tz"])
            check(stamp//60>=time.time()//60,"时间已过 / Start time is in the past")
            r.plan=r.c["schedule"]={**(r.plan or dict(full=True,rules=[])), "tz":d["tz"],"start":stamp}
            s.update(checked=[],lost_bans={},lost_protects={})
            r.last_roster=None
            r.schedule_poll=0
            r.snapshot=None
            r.record(["rescheduled",stamp])
            self._save()
            return self._state()
        if r.q and s.get("call") and not s.get("manual"):
            check(op in ("manual","release","short_start","roster","walkins","replay","makeup"),"请先处理裁判请求")
        if s.get("manual"):
            check(op in ("manual","send","adjust","undo","close","roster","walkins","align"),"当前为人工接管 / Manual control")
        if op=="undo":
            self.publish_decisions(undo(self,d["id"]))
        elif op=="adjust":
            check(s.get("manual") and not r.q and s["phase"]=="paused" and s["before"] in ("draft","ready","roll","choice"),"Pause between maps first")
            vals=[d["red"],d["blue"]]
            check(all(type(i)==int and 0<=i<=r.c["bo"]//2 for i in vals),"Invalid score")
            r.record(["manual score",s["wins"].copy(),vals])
            s["wins"]=dict(zip(("red","blue"),vals))
            self.history=[]
        elif op=="step": checkpoints(self,self.demo)
        elif op=="dc" and r.preview: r.mock_dc=True; self.demo()
        elif op=="manual":
            on=d.get("on",not s.get("manual"))
            check(type(on)==bool,"Invalid mode")
            if bool(s.get("manual"))==on: return self._state()
            if not on and not r.q and s.get("resume_requested"):
                s.pop("resume_requested",None)
                return self._state()
            if not on and not r.q and s.get("unbound_play") and s.get("room_view",{}).get("status")=="playing" and self.link:
                s["unbound_play"].pop("requested",None)
                self.request_live_snapshot()
                return self._state()
            if not on and not r.q and not s.get("pending_review_change") and (s.get("manual_start_until",0)>r.clock() or s.get("room_view",{}).get("status")=="starting"):
                s["resume_requested"]=True
                cached=getattr(r,"last_check",None)
                if self.link and s["phase"]=="paused" and not r.snapshot and (not cached or r.clock()-cached["time"]>90 or cached.get("id")!=s.get("room_view",{}).get("map")):
                    self.link.manual.put((None,"!mp settings","manual"))
                s.setdefault("manual_start_until",max(r.clock()+15,s["room_view"].get("until",0)+10) if "room_view" in s else r.clock()+15)
                self.sync_handoff()
                self._save()
                return self._state()
            if not on:
                check(not s.get("pending_review_change"),"请重新校对 / Verify progress")
                check(s.get("room_view",{}).get("status") not in ("playing","starting") or s["phase"] in ("playing","starting"),"请等待当前比赛结束 / Wait for the current game")
            if self.link:
                check(self.link.manual.empty(),"请等待指令发出 / Wait for pending commands")
                self.link.hold=False
            r.manual(False)
            if not on and self.link and not s.get("extra_active") and not s.get("extra_time") and not s.get("closed") and s["phase"] in ("ready","lobby") and not r.snapshot:
                r.inspect("begin" if s["phase"]=="lobby" else "start")
        elif op=="send":
            m=d["m"]
            s.setdefault("room_view",{}).pop("failure",None)
            if m.lower()=="!mp close": s["closing"]=r.clock()+20
            if self.link:
                if not r.q and (start:=re.fullmatch(r"!mp start(?: (\d+))?",m,re.I)):
                    s.pop("handoff_error",None)
                    s["manual_start_until"]=r.clock()+int(start[1] or 0)+20
                    r.record(["manual start requested",m])
                self.link.manual.put((None,m,"manual"))
            else: self.note("↗",m)
        elif op=="close" and s["phase"]=="done" and not s.get("closed"):
            if self.link:
                s["closing"]=r.clock()+20
                (self.link.manual if s.get("manual") else self.link.out).put("!mp close")
            else: s["closed"]=True
        elif op=="release" and not s.get("manual"): r.release()
        elif op=="tech": r.tech()
        elif op=="align":
            check(d.get("from")==len(s["results"]),"进度已更新，请重新核对 / Progress changed")
            r.align_progress(d["count"],d["missed"])
            for k in ("finish_wait","conflict","lineup_change","pending_arrival"):s.pop(k,None)
            s.pop("needs_sync",None)
            s.pop("aborted",None)
            self.scan={}
            self.plan=None
            self.history=[]
        elif op=="roster":
            check(d["action"] in ("add","remove"),"Unknown roster action")
            if d["action"]=="add" and d["value"].strip().isdigit():
                raise ValueError("数字游戏名请用 @970，UID 请用 #970 / Use @970 for a name or #970 for a UID")
            cmd=r.edit_roster(d["action"],d["value"])
            self.history=[]
            if cmd:
                if self.link:self.link.manual.put(cmd)
                else:self.note("→",cmd)
        elif op=="walkins":
            check(r.q and s["phase"] in ("lobby","ready","playing","settle","paused") and not s.get("makeup"),"仅限资格赛 / Qualifiers only")
            s["walkins"]=bool(d["on"])
            r.record(["walkins",s["walkins"]])
            if s["phase"] in ("lobby","ready"):r.poll_at=r.clock()+0.5
        elif op=="short_start":
            if s["phase"]=="paused" and s.get("before") in ("lobby","ready") and s.get("call") and r.q and not s.get("makeup"):
                check(s["before"]!="lobby" or not r.plan or r.clock()>=r.plan["start"],"尚未到开赛时间 / Before scheduled start")
                s.pop("call",None)
                s.update(phase=s["before"],ready_check=False,forced=False)
                r.arm(0)
            if s.get("call") and s["phase"] in ("lobby","ready"):
                check(not s.get("needs_sync") and not s.get("conflict"),"请核对进度")
                r.release()
            r.short_start()
        elif op=="begin": r.inspect("begin")
        elif op=="sync": r.inspect("start" if s["phase"]=="ready" else "sync")
        elif op=="reinvite":
            for v in (r.presence() if r.q else sum(r.teams.values(),[])):
                if r.invite_missing(v):self._send(invite(v))
        elif op=="replay" and s.get("key") and s["phase"] in ("review","settle","ready"):
            if r.q:
                check(not s.get("needs_sync"),"请先同步进度")
                r.release()
            r.replay("Referee decision")
        elif op=="makeup" and s["phase"]=="review":
            check(not s.get("aborted") and s["scores"],"无有效成绩，请重赛")
            r.release()
            r.enqueue_missing(True)
        else: raise ValueError("请检查当前阶段 / Check current phase")
        self._save()
        return self._state()

def system_week_start():
    # Windows numbers Monday as 0, JavaScript numbers Sunday as 0.
    if sys.platform == "win32":
        try:
            import winreg
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Control Panel\International") as key:
                day = int(winreg.QueryValueEx(key, "iFirstDayOfWeek")[0])
            if 0 <= day <= 6:
                return (day + 1) % 7
        except (OSError, ValueError, TypeError):
            pass
    return None


def page():
    import base64
    bonk=base64.b64encode((ROOT/"assets"/"sounds"/"bonk.mp3").read_bytes()).decode("ascii")
    notes={lang:(ROOT/"docs"/file).read_text("utf8") for lang,file in (("zh","RELEASE.md"),("en","RELEASE.en.md"))}
    styles = (ROOT/"web"/"style.css").read_text("utf8")
    for font in ("Inter", "SC"):
        data = (ROOT/"assets"/"fonts"/(font+".woff2")).read_bytes()
        styles = styles.replace("/*"+font+"*/",base64.b64encode(data).decode("ascii"))
    return (ROOT/"web"/"index.html").read_text("utf8").replace("/*STYLE*/",styles).replace("/*SCRIPT*/","const systemWeekStart="+json.dumps(system_week_start())+";const localBonk="+json.dumps(bonk)+";const releaseText="+json.dumps(notes).replace("<",r"\u003c")+";\n"+"\n".join((ROOT/"web"/f).read_text("utf8") for f in ("appearance.js","desk_text.js","ui.js","rounds.js","pool.js","editor.js","workspace.js","qual_ui.js","motion.js","pickers.js")))

if __name__=="__main__":
    import webview
    testing="--self-test" in sys.argv
    if testing:
        import tempfile
        DATA=Path(tempfile.mkdtemp())
        vault.read=lambda:None
    else:
        from autoref.services.data_store import choose_data
        DATA=choose_data(BASE)
    from autoref.desk.rooms import Manager
    desk=Desk() if testing else Manager(Desk)
    class Bridge:
        def dispatch(self,op,d): return desk.dispatch(op,d)
    window=webview.create_window("AutoRef   /   Tournament Studio     •     Beta v2.1.4",html=page(),js_api=Bridge(),width=1220,height=860,min_size=(940,660),background_color="#F6F7FB",hidden=testing)
    def smoke():
        report=[]
        try:
            for i in range(80):
                time.sleep(.25)
                if window.evaluate_js('document.querySelector("main button")!==null'): break
            report.append(window.evaluate_js('document.body.innerText.slice(0,500)'))
            report.append(window.evaluate_js("sample();newGame();Array.from({length:10},(_,i)=>{step=i;draw();return document.querySelector('h1').innerText})"))
            for j in [1,0]:
                p=window.evaluate_js("j="+str(j)+";g=p.stages[j];newGame();JSON.stringify(p)")
                desk._start(dict(p=json.loads(p),j=j),"demo")
                for i in range(100):
                    if desk.ref.s["phase"]=="done": break
                    desk.demo()
                report.append([j,i,desk.ref.s["phase"],desk.ref.s["wins"]])
                desk._do("disconnect",{})
        except Exception: report.append(traceback.format_exc())
        finally:
            (DATA.parent/"studio-seven-report.json" if not getattr(sys,"frozen",False) else Path(sys.executable).with_suffix(".smoke.txt")).write_text(json.dumps(report,ensure_ascii=False),"utf8")
            window.destroy()
    if not testing:
        from autoref.services.app_update import normalize_installed_name,prune_backups
        desk.root.startup=True
        desk.root.existing_data=any((DATA/name).exists() for name in ("profiles.json","preferences.json"))
        if desk.root.updater.enabled:
            desk.root.updater.exe=normalize_installed_name(desk.root.updater.exe)
        try:
            if desk.root.updater.enabled:prune_backups(DATA)
        except OSError:pass
        try:
            if desk.root._do("preferences",{}).get("autoUpdate") is True:desk.root.updater.action("auto")
        except (ValueError,OSError,AttributeError):pass
    webview.start(smoke if testing else None,gui="edgechromium",icon=str(ROOT/"assets"/"AutoRef.ico"))
    if not testing:
        desk.root.updater.on_exit(any(d.ref and not d.ref.s.get("closed") and d.session=="live" for d in desk.desks.values()))
