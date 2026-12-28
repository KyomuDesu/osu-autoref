"""One IRC session per account. Each desk owns independent queues and state."""
import copy,time,threading,re,socket,select,queue
from collections import deque
from autoref.services.connection import Link,Notice,CLOSED,room_channel
from autoref.match.referee import check

class Session:
    def __init__(self):
        self.lock=threading.RLock()
        self.rooms=[]
        self.creating=None
        self.running=False
        self.sent=deque()
        self.due=0
        self.turn=0
        self.early={}

    def attach(self,nick,password,make,ch):
        with self.lock:
            check(not ch or all(x.channel!=ch or x.stop.is_set() for x in self.rooms),"房间已打开 / Already open")
            x=Link(nick,password,make,ch,start=False)
            x.requested=0
            x.trace=queue.Queue()
            x.probed=x.retried=False
            x.created_at=time.monotonic()
            x.new_room=not ch
            x.echoes=deque(maxlen=32)
            self.rooms.append(x)
            if not self.running:
                self.running=True
                self.nick=x.nick
                threading.Thread(target=self.run,args=(password,),daemon=True).start()
            return x

    def trace(self,x,event):
        x.trace.put(f"+{time.monotonic()-x.created_at:.2f}s {x.channel or '-'} {event}")

    def joined(self,x,event):
        if x.joined or x.stop.is_set():return
        self.trace(x,event)
        x.joined=True
        x.events.put(("@joined",x.channel))

    def fail(self,x,reason):
        if x.stop.is_set():return
        self.trace(x,"failed")
        x.stop.set()
        x.events.put(("@offline",reason))

    def route(self,line,write):
        match=re.match(r":([^! ]+)\S* (\S+) (.*)",line)
        if not match:return
        nick,cmd,body=match.groups()
        bot=nick.lower()=="banchobot"
        me=nick.lower()==self.nick.lower()
        if cmd in ("433","464","465"):raise ConnectionError("IRC "+cmd)
        target,_,text=body.partition(" :")
        channel=re.search(r"(?:^|[ :])(#mp_\d+)(?:\s|$)",target,re.I)
        dest=channel[1].lower() if channel else None
        active=[x for x in self.rooms if not x.stop.is_set()]
        if bot and cmd in ("PRIVMSG","NOTICE"):
            # A private list response has no channel. Bind it only to one recent request.
            private=target.lower()==self.nick.lower()
            now=time.monotonic()
            candidates=[x for x in active if x.joined and (private or dest==x.channel)
                        and 0<=now-getattr(x,"refs_sent",-10)<8]
            if len(candidates)==1:
                link=candidates[0]
                header=re.fullmatch(r"(?:The )?(?:match )?referees?(?: for (?:this|the) match)?(?: are)?\s*:\s*(.*)",text.strip(),re.I)
                if header:
                    link.refs_until=now+3 if not header[1] else 0
                    link.refs_private=private
                    link.refs_lines=[]
                    link.events.put(("@refs",text))
                    return
                if now<getattr(link,"refs_until",0) and private==link.refs_private:
                    from autoref.services.chat import names
                    entries=names(text)
                    if entries and re.fullmatch(r"[a-zA-Z0-9_\[\] -]{1,16}(?:,\s*[a-zA-Z0-9_\[\] -]{1,16})*",text.strip()) and not re.search(r"ready|countdown|aborted|started",text,re.I):
                        link.refs_lines.extend(entries)
                        link.events.put(("@refs","Referees: "+", ".join(link.refs_lines)))
                        return
                    link.refs_until=0
            elif private and len(candidates)>1:
                for link in candidates:link.refs_until=0
        if cmd in ("PRIVMSG","NOTICE") and bot and target.lower()==self.nick.lower():
            room=re.search(r"(?:https?://osu\.ppy\.sh/(?:mp|community/matches)/|#mp_)(\d+)",text,re.I)
            dest="#mp_"+room[1] if room else None
            if self.creating and room and re.match(r"created\b",text,re.I):
                x=self.creating
                if any(y.channel==dest for y in active):return
                # A response from an unrelated creation must never trigger setup.
                if text[room.end():].strip()!=x.make.split(" ",2)[-1].strip():
                    self.fail(x,"建房回执名称不符，请手动核对 "+dest)
                elif not x.stop.is_set():
                    x.channel=dest
                    x.requested=time.monotonic()
                    self.trace(x,"← Created")
                    early=self.early.get(dest)
                    if early and early[0]>=x.created_at and x.requested-early[0]<35:
                        self.joined(x,"← "+early[1]+" (before Created)")
                    else:
                        write("JOIN "+dest)
                        self.trace(x,"→ JOIN")
                self.early.clear()
                self.creating=None
                return
            if self.creating and not dest and re.search(r"limit|too many|maximum|cannot create|can't create|not allowed",text,re.I):
                self.fail(self.creating,text)
                self.creating=None
                return
            x=next((y for y in active if y.channel and y.channel==dest),None)
            if not x and not dest and len(active)==1:x=active[0]
            if x and x.joined:
                if CLOSED.fullmatch(text.strip()):x.events.put(("BanchoBot",text))
                elif "referee" in text.lower():x.events.put(("@refs",text))
                else:x.events.put(("•",text))
            return
        if not dest:
            if cmd in ("401","404") and len(active)==1 and len(body.split())>=2:active[0].events.put(("@pmfail",body.split()[1]))
            return
        x=next((y for y in active if y.channel==dest),None)
        confirmed=(cmd=="JOIN" and me) or cmd in ("332","353","366")
        if not x:
            if confirmed and self.creating:
                self.early[dest]=(time.monotonic(),cmd)
            elif cmd in ("PART","KICK","403","404","471","473","474","475"):
                self.early.pop(dest,None)
            return
        if cmd in ("403","404","471","473","474","475","482"):
            if cmd=="403" and x.joined:x.events.put(("@gone",dest));x.stop.set()
            else:self.fail(x,("房间不存在 " if cmd=="403" else "房间已满 " if cmd=="471" else "入房或发言被拒 ")+"IRC "+cmd+" "+dest)
            return
        if not x.joined:
            if confirmed:self.joined(x,"← "+cmd)
            elif bot and cmd in ("PRIVMSG","NOTICE"):
                info=re.match(r"Room name: (.*), History: https?://osu\.ppy\.sh/(?:mp|community/matches)/(\d+)",text,re.I)
                if not info:return
                if "#mp_"+info[2]!=dest or (x.new_room and info[1].strip()!=x.make.split(" ",2)[-1].strip()):
                    self.fail(x,"房号或房名不符，请核对 MP "+dest)
                    return
                x.confirmed_settings=True
                self.joined(x,"← settings")

        if cmd in ("PART","KICK") and (me if cmd=="PART" else body.split()[1].lower()==self.nick.lower()):
            x.events.put(("@depart",text))
            x.stop.set()
        if x.joined and cmd in ("PRIVMSG","NOTICE"):
            if me:
                for item in list(x.echoes):
                    if item[1]==text and time.monotonic()-item[0]<10:
                        x.echoes.remove(item)
                        return
            x.events.put(("BanchoBot" if bot else nick,text))

    def pump(self,write,now):
        while self.sent and now-self.sent[0]>=5.1:self.sent.popleft()
        if now<self.due or len(self.sent)>=8:return
        if self.creating and now-self.creating.requested>35:
            self.fail(self.creating,"建房未确认，请核对 MP / Unconfirmed creation")
            self.creating=None
            for x in self.rooms:
                if not x.channel and not x.stop.is_set():self.fail(x,"建房队列已暂停，请核对 MP")
        active=[x for x in self.rooms if not x.stop.is_set()]
        if not active:return
        for x in active:
            if x.joined:continue
            if not x.requested and (x.channel or not self.creating):
                if x.channel:
                    write("JOIN "+x.channel)
                    self.trace(x,"→ JOIN")
                else:
                    write("PRIVMSG BanchoBot :"+x.make)
                    self.early.clear()
                    self.creating=x
                    self.trace(x,"→ make")
                x.requested=now
                self.sent.append(now)
                self.due=now+.35
                return
            if x.channel and x.requested:
                elapsed=now-x.requested
                if elapsed>35:
                    self.fail(x,"未确认入房，请重试原房 "+x.channel)
                    continue
                if elapsed>=4 and not x.probed and not x.hold:
                    x.probed=True
                    write("PRIVMSG "+x.channel+" :!mp settings")
                    self.trace(x,"→ settings")
                elif elapsed>=12 and not x.retried:
                    x.retried=True
                    write("JOIN "+x.channel)
                    self.trace(x,"→ JOIN retry")
                else:continue
                self.sent.append(now)
                self.due=now+.35
                return
        for name in ("urgent","manual","chat","out"):
            for i in range(len(active)):
                idx=(self.turn+i)%len(active)
                x=active[idx]
                q=getattr(x,name)
                if not x.joined or q.empty():continue
                with x.gate:
                    try:m=q.get_nowait()
                    except queue.Empty:continue
                    if x.stop.is_set():continue
                    if name in ("out","urgent") and (x.hold or not x.valid(m)):continue
                    if isinstance(m,Notice):
                        m=m.outbound(x.hold)
                        if m is None:continue
                    origin="→"
                    target=x.channel
                    if isinstance(m,tuple):
                        if len(m)==3:origin="@manual"
                        to,m=m[:2]
                        if to:
                            if not re.fullmatch(r"[a-zA-Z0-9_\[\]-]{1,16}",to):continue
                            target=to
                    try:write(f"PRIVMSG {target} :{m}")
                    except ValueError as e:self.fail(x,str(e));continue
                    if m=="!mp abort":x.abort_sent=True
                    if re.fullmatch(r"!mp start(?: \d+)?",m,re.I):x.start_sent=True
                    if target==x.channel:
                        if m.strip().lower()=="!mp listrefs":
                            x.refs_sent=time.monotonic()
                            x.refs_until=0
                        x.echoes.append((now,m))
                        x.events.put((origin,m))
                    else:x.events.put(("@private","PM → "+target+"  "+m))
                    self.turn=idx+1
                    self.sent.append(now)
                    self.due=now+.31
                    return

    def run(self,password):
        try:
            with socket.create_connection(("irc.ppy.sh",6667),15) as sock:
                def write(line):
                    if any(c in line for c in "\r\n\x00") or len(line.encode())>510:raise ValueError("Invalid IRC line")
                    sock.sendall((line+"\r\n").encode())
                write("PASS "+password)
                password=None
                write("NICK "+self.nick)
                write(f"USER {self.nick} 0 * :{self.nick}")
                buf=b""
                welcomed=False
                last=time.monotonic()
                while True:
                    with self.lock:
                        for x in self.rooms[:]:
                            if x.stop.is_set():
                                if x.joined and not any(y.channel==x.channel and not y.stop.is_set() for y in self.rooms):write("PART "+x.channel)
                                self.rooms.remove(x)
                        if not self.rooms:
                            self.running=False
                            self.creating=None
                            return
                        now=time.monotonic()
                        if now-last>(240 if welcomed else 25):raise ConnectionError("IRC 连接超时")
                        if welcomed:self.pump(write,now)
                    if not select.select([sock],[],[],.05)[0]:continue
                    data=sock.recv(8192)
                    if not data:raise ConnectionError("IRC disconnected")
                    last=time.monotonic()
                    buf+=data
                    while b"\n" in buf:
                        raw,buf=buf.split(b"\n",1)
                        line=raw.rstrip(b"\r").decode(errors="replace")
                        if line.startswith("PING "):write("PONG "+line[5:]);continue
                        if not welcomed and re.match(r":\S+ 001 ",line):welcomed=True
                        with self.lock:self.route(line,write)
        except Exception as error:
            with self.lock:
                for x in self.rooms:self.fail(x,"IRC 连接中断 / "+str(error))
                self.rooms.clear()
                self.creating=None
                self.running=False
class Manager:
    def __init__(self,factory):
        self.factory=factory
        self.root=factory()
        self.desks={}
        self.session=Session()
        self.lock=threading.RLock()

    def summaries(self):
        rows=[]
        for key,desk in self.desks.items():
            with desk.lock:
                r=desk.ref
                if not r:continue
                s=r.s
                error=s.get("call") or s.get("error") or (s.get("check_error") if s["phase"]=="ready" else "") or (s.get("reason") if s["phase"]=="review" else "")
                requests=getattr(r,"local_alerts",[])
                if not error and requests and r.clock()-requests[-1][0]<45:
                    error=requests[-1][1]+" · !mp abort ?"
                rows.append(dict(key=key,name=r.c["room"].split(" ",2)[-1],channel=s.get("channel"),phase=s["phase"],
                                 closed=bool(s.get("closed")),manual=bool(s.get("manual")),error=error,ref=r.c.get("game_ref"),q=r.q))
        return rows

    def dispatch(self,op,d):
        try:
            if op=="release_notes":
                from autoref.services.app_update import release_notes
                return dict(ok=True,data=release_notes(d.get("lang","zh")))
            with self.lock:
                key=d.pop("_desk",None)
                desk=self.desks.get(key)
                items=self.summaries()
                active=[a for a in items if not a["closed"] and (self.desks[a["key"]].online or not a["error"])]
                if op=="rooms":return dict(ok=True,data=items)
                if op=="rejoin":
                    check(desk and not desk.online and desk.ref.s.get("error") and not desk.ref.s.get("closed"),"Room not offline")
                    with desk.lock:
                        ch=room_channel(desk.ref.s["channel"])
                        check(self.root.login and desk.link.stop.is_set(),"Disconnect first")
                        check(not any(a["key"]!=key and not a["closed"] and a["channel"]==ch for a in items),"Room already open")
                        desk.link=self.session.attach(*self.root.login,desk.ref.c["room"],ch)
                        desk.link.hold=bool(desk.ref.s.get("manual"))
                        desk.link.valid=desk._valid
                        desk.restore=desk.await_join=True
                        desk.ref.s.pop("error",None)
                        return desk.dispatch("state",{})
                if op in ("live","restore","demo"):
                    if op=="restore":check(d["key"] not in self.desks,"该房间已有标签页 / Already open")
                    child=self.factory()
                    child.login=self.root.login
                    def admit(c,ch):
                        q="players" in c["teams"]
                        check(sum(a["q"]==q for a in active)<(4 if q else 5),"资格赛最多 4 间，正赛最多 5 间 / Room limit")
                        if not ch and op!="demo":
                            check(sum(self.desks[a["key"]].created for a in active)<4,"已达建房上限，请接入已有房间 / Join an existing room")
                        for a in items:
                            other=self.desks[a["key"]]
                            if a["closed"]:continue
                            check(not ch or ch not in (a["channel"],getattr(other.link,"channel",None)),"房间已打开 / Room already open")
                            check(not c.get("game_ref") or a["ref"]!=c["game_ref"],"场次已打开 / Match already open")
                        child.created=not ch and op!="demo"
                    child.admit=admit
                    child.connect=self.session.attach
                    result=child.dispatch(op,d)
                    if result["ok"]:self.desks[child.key]=child
                    else:child.retired=True
                    return result
                if op in ("login","logout","sync"):check(not active,"请先结束当前执裁 / Active rooms")
                if op=="save" and d.get("purge"):
                    p=d["purge"]
                    check(not any((a["ref"] or {}).get("profile")==p["profile"] and a["ref"].get("id") in p["ids"] for a in items),"请先断开房间 / Disconnect first")
                if op=="delete_profile" and d.get("purge"):
                    check(not any((a["ref"] or {}).get("profile")==d["id"] for a in items),"请先断开房间 / Disconnect first")
                if op=="delete_profile":
                    check(not any((a["ref"] or {}).get("profile")==d["id"] for a in active),"该赛事正在执裁 / Active tournament")
                if op in ("boot","login","logout","sync","delete_profile","preferences","api_credentials","ring","updates","app_update","verify","save","bind_repo","archive","forget"):
                    if op=="archive":check(d["key"] not in self.desks,"比赛已打开 / Match active")
                    result=self.root.dispatch(op,d)
                    if op=="boot" and result["ok"]:
                        data=result["data"]
                        data["games"]=[a for a in data["games"] if a[0] not in self.desks]
                        data["state"]=desk.dispatch("state",{})["data"] if desk else {}
                    return result
                if op=="export" and not desk:return self.root.dispatch(op,d)
                check(desk is not None,"请重新选择房间 / Select room")
                with desk.lock:result=copy.deepcopy(desk.dispatch(op,d))
                if op=="disconnect" and result["ok"]:
                    self.desks.pop(key,None)
                    desk.retired=True
                return result
        except Exception as e:return dict(ok=False,error=str(e))
