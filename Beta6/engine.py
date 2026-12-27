import re
import secrets
import time
from schedule import Scheduled,room_summary
from makeup import Makeups
from players import resolve
from referee import Ref, OTHER, norm, side, verb, side as team_name

DEFAULT = dict(pick_limit=0, nm_limit=0, ban_limit=0, nm_ban=0, global_pick=False,
               protect_group=False, pick_expire="random", ban_expire="skip", force=False,
               pause_count=1, pause_seconds=120, tb_seconds=180, abort_seconds=30,
               auto_abort=False, abort_count=1, settle_seconds=10, rematch_count=1,
               auto_begin=True, fm_quota=False, allow_ez=True, tb_ez="", fm_ez="",
               grace=15, percentage=0, tb_pause=False, ban_seconds=90, tech_seconds=120)

class Engine(Makeups,Scheduled,Ref):
    def __init__(self,config,send,state=None,clock=time.time):
        super().__init__(config,send,state)
        self.clock=clock
        self.opt={**DEFAULT,**config.get("options",{})}
        self.s.setdefault("audit",[])
        self.s.setdefault("counts",{})
        self.s.setdefault("aliases",{})
        self.names.update(self.s["aliases"])
        self.s.setdefault("next_check",0)
        self.waiting=False
        self.preview=False
        self.poll_at=self.clock()+9
        self.last_notice=None
        self.last_query=0
        self.pending_calls={}
        self.alert=lambda who:None
        self.init_schedule()
        self.init_makeups()

    def setup(self):
        super().setup()
        self.send("Need help? !ref calls the referee. Use !timeout before play for a break.")
        if self.plan:
            self.send(room_summary(self.plan))

    def begin(self):
        if self.scheduled() and self.clock()<self.plan["start"]:
            return
        super().begin()

    def call_ref(self,who):
        s=self.s
        if s.get("call") or s["phase"]=="done":
            return
        s["call"]=who
        self.record(["ref request",who,s["phase"]])
        if s["phase"]=="starting":
            s.update(phase="ready",forced=False)
            self.arm(0)
        if s["phase"] in ("ready","draft","paused","lobby"):
            self.send("!mp aborttimer")
        if s["phase"]=="paused":
            s["paused_by"]="ref"
            self.arm(0)
        else:
            self.pause("ref",0)
        self.send("Referee called. Automation on hold. Finish any active play.")
        self.alert(who)

    def release(self):
        self.s.pop("call",None)
        self.resume()

    def manual(self,on):
        s=self.s
        if bool(s.get("manual"))==on:
            return
        s["manual"]=on
        self.record(["manual",on,s["phase"]])
        if on:
            self.snapshot=None
            self.pending_calls.clear()
            if s["phase"]=="starting":
                s.update(phase="ready",forced=False)
                self.arm(0)
            if s["phase"] in ("ready","draft","paused","lobby"):
                self.send("!mp aborttimer")
            if s["phase"]=="paused":
                s.update(paused_by="ref")
                self.arm(0)
            else:
                self.pause("ref",0)
        else:
            self.release()
            self.poll_at=self.clock()+1

    def qual_expiry(self):
        s=self.s
        policy=self.c.get("late","ask")
        if policy=="auto" and not s.get("extended"):
            s["extended"]=True
            self.pause("extension",self.opt["pause_seconds"])
        elif policy=="ref":
            self.call_ref("资格赛超时")
        else:
            self.send("Waiting for full roster and Ready. Use !timeout for a break or !ref for help.")

    def inspect(self,purpose):
        if self.snapshot and self.clock()-self.last_query<8:
            return
        self.last_query=self.clock()
        super().inspect(purpose)

    def record(self,event):
        self.s["audit"].append([round(self.clock(),3),event])

    def legal(self):
        s=self.s
        action,t=s["action"],s["turn"]
        history=[k[:2] for side,act,k in s["log"] if act==action and k and
                 (side==t or (action=="pick" and self.opt["global_pick"]))]
        pool=[k for k in self.pool if k!="TB" and k not in s["used"]]
        out=[]
        for k in pool:
            g=k[:2]
            if action=="ban":
                n=self.opt["nm_ban" if g=="NM" else "ban_limit"]
                if n and history.count(g)>=n:
                    continue
                if self.opt["protect_group"] and sum(x.startswith(g) for x in pool)==1:
                    continue
            else:
                n=self.opt["nm_limit" if g=="NM" else "pick_limit"]
                if n and history[-n:]==[g]*n:
                    continue
            out.append(k)
        return out

    def arm(self,secs):
        self.s["deadline"]=self.clock()+secs if secs else 0

    def timer(self,key):
        s=self.s
        if key=="ready_seconds" and s.get("makeup"):
            self.clear_room()
            return
        secs=self.c.get(key,0)
        if key=="ready_seconds" and s["key"]=="TB":
            secs=self.opt["tb_seconds"]
        if key=="draft_seconds" and s["action"]=="ban":
            secs=self.opt["ban_seconds"]
        self.arm(secs)
        if secs:
            self.send(f"!mp timer {secs}")

    def prompt(self):
        s=self.s
        if self.skip_lost_bans():
            return
        options=self.legal()
        if not options:
            if s["action"]=="ban":
                self.skip()
            else:
                self.review("No legal pick")
            return
        self.send(f"{s['turn']} captain: {s['action']} <code> | "+" ".join(options)[:310])
        self.timer("draft_seconds")

    def advance(self):
        self.arm(0)
        self.s.update(transferred=False,warned=False,agree=[],tb_votes=[],previous=None,lineup={},scores={})
        if self.q and self.s["queue"] and len(self.s["results"])==len(self.pool)*self.c["passes"]:
            self.next_makeup()
        else:
            super().advance()

    def skip(self):
        s=self.s
        s["log"].append([s["turn"],"ban",""])
        s["step"]+=1
        self.send(s["turn"]+" skipped ban")
        self.advance()

    def select(self,k):
        self.last_notice=None
        self.s.update(warned=False,incident=[],started=0,forced=False,extended=False,attempt=self.s.get("attempt",0)+1)
        super().select(k)
        self.poll_at=self.clock()+(2 if self.s["makeup"] else 14)

    def remaining(self):
        return max(0,self.s.get("deadline",0)-self.clock())

    def pause(self,who,seconds):
        s=self.s
        if s["phase"] not in ("draft","ready","choice","roll","settle","lobby"):
            return
        s.update(before=s["phase"],phase="paused",paused_by=who,agree=[],left=self.remaining())
        self.snapshot=None
        self.arm(seconds)
        self.record("pause "+who)
        by=self.display.get(str(who),side(who)) if self.q else side(who)
        self.send(f"Paused by {by}"+(f" for {seconds}s." if seconds else ".")+(" All sides may type !resume to end early." if seconds and who!="tech" else ""))

    def resume(self):
        s=self.s
        if s["phase"]!="paused" or s.get("call"):
            return
        s.update(phase=s["before"],tb_votes=[])
        self.arm(s["left"])
        self.send("Resumed.")
        if s["left"]:
            self.send("!mp timer "+str(max(1,round(s["left"]))))
        self.poll_at=self.clock()+2

    def player(self,nick,msg):
        s=self.s
        if s.get("manual"):
            return
        msg=msg.lower()
        if msg in ("!ref","!timeout") and norm(nick) not in self.names:
            if len(self.pending_calls)<16:
                self.pending_calls[norm(nick)]=(msg,self.clock(),s["phase"])
                if not self.snapshot:
                    self.inspect("sync")
            return
        if msg=="!ref" and self.names.get(norm(nick)) in sum(self.teams.values(),[]):
            self.call_ref(nick)
            return
        if s.get("call"):
            return
        t=self.captain(nick)
        if self.q:
            uid=self.names.get(norm(nick))
            t=str(uid) if uid in self.teams["players"] else None
        if not t:
            return
        if s["makeup"] and str(s["makeup"]["uid"])!=t:
            return
        p=s["phase"]
        counts=s["counts"]
        if msg=="!timeout" and (p in ("draft","ready") or (p=="lobby" and self.q)):
            if self.scheduled():
                self.send("Timeouts do not extend check-in. Use !ref for assistance.")
                return
            if p=="ready" and s["key"]=="TB" and self.opt["tb_pause"]:
                if s.get("tb_used"):
                    return
                if t not in s["tb_votes"]:
                    s["tb_votes"].append(t)
                    if len(s["tb_votes"])==1:
                        self.send("Other captain: !timeout to agree")
                    else:
                        s["tb_used"]=True
                        self.pause("TB",self.opt["pause_seconds"])
                return
            token=f"{t}:{'entry' if p=='lobby' else len(s['results'])}"
            if counts.get(t,0)>=self.opt["pause_count"] or token in counts:
                self.send("Timeout unavailable.")
                return
            counts[t]=counts.get(t,0)+1
            counts[token]=1
            self.pause(t,self.opt["pause_seconds"])
            return
        if p=="paused":
            if msg=="!resume" and s["paused_by"] not in ("ref","tech") and t not in s["agree"]:
                s["agree"].append(t)
                if len(s["agree"])>=(1 if s["makeup"] else self.c["size"] if self.q else 2):
                    self.resume()
            return
        if msg=="!rematch" and p=="settle" and t in s["incident"]:
            if self.allow_makeups or s["makeup"]:
                return
            key="rematch:"+t
            if counts.get(key,0)<self.opt["rematch_count"]:
                counts[key]=counts.get(key,0)+1
                self.replay("Technical rematch "+t)
            return
        if p=="choice" and msg.startswith("ban ") and "pick" not in s["first"]:
            self.send("Wait for pick order first.")
            return
        if p=="draft" and t==s["turn"]:
            if msg=="ban skip" and s["action"]=="ban":
                self.skip()
                return
            m=re.fullmatch(s["action"]+r" ((?:nm|hd|hr|dt|fm)[1-9][0-9]*)",msg)
            if m and m[1].upper() not in self.legal():
                self.send("Unavailable by draft rules. Legal: "+" ".join(self.legal())[:300])
                return
        old=len(s["first"])
        super().player(nick,msg)
        if p=="choice" and s["phase"]=="choice" and len(s["first"])>old:
            if not any(x.startswith("ban") for x in self.c["draft"].split()):
                s["first"]["ban"]=s["deciders"]["ban"]
                self.advance()
            else:
                self.send(s["deciders"]["ban"]+": ban first / ban second")

    def replay(self,reason):
        self.record([reason,self.s["key"],self.s.get("scores",{}).copy()])
        self.send((reason if reason.isascii() else "Referee decision")+" | Replay "+self.s["key"])
        self.select(self.s["key"])

    def review(self,reason):
        if self.s["phase"]!="review":
            self.s["previous"]=self.s["phase"]
            self.s["left"]=self.remaining()
        self.arm(0)
        self.record(reason)
        super().review(reason)

    def expire(self):
        s=self.s
        p=s["phase"]
        self.arm(0)
        if self.q and p=="ready" and s["makeup"]:
            s["left"]=0
            self.send("Make-up time expired. Waiting for the referee. Nobody will be kicked.")
            self.call_ref("补图清场超时" if s["makeup_stage"]=="clear" else "补图选手未按时准备")
        elif self.q and p in ("ready","lobby"):
            self.qual_expiry()
        elif p=="paused":
            self.resume()
        elif p=="settle":
            self.finish()
        elif p=="aborting":
            self.review("Abort not confirmed")
        elif p=="starting":
            self.review("Start not confirmed")
        elif p in ("draft","ready"):
            if not s.get("warned") and self.opt["grace"]:
                s["warned"]=True
                self.arm(self.opt["grace"])
                self.send(f"Time! {self.opt['grace']}s grace.")
                return
            if p=="ready":
                s["forced"]=self.opt["force"]
                self.send("Time. Checking roster." if s["forced"] else "Time. Please ready up.")
                self.inspect("start")
                return
            action=s["action"]
            mode=self.opt[action+"_expire"]
            if mode=="skip" and action=="ban":
                self.skip()
            elif mode=="random" and self.legal():
                k=secrets.choice(self.legal())
                self.record(["random",s["turn"],self.legal(),k])
                name=next((n for n in self.names if self.captain(n)==s["turn"]),None)
                if name:
                    self.player(name,action+" "+k)
                else:
                    self.review("Captain unavailable")
            elif mode=="transfer" and not s.get("transferred"):
                s.update(turn=OTHER[s["turn"]],transferred=True,warned=False)
                self.send("Pick transferred.")
                self.prompt()
            else:
                self.review("Draft expired")

    def tick(self):
        s=self.s
        if s.get("manual"):
            return False
        now=self.clock()
        if s.get("deadline") and now>=s["deadline"] and (not self.waiting or s["phase"] in ("settle","paused","aborting")):
            self.expire()
            return True
        if self.preview or self.waiting:
            return False
        if self.scheduled():
            self.poll_schedule()
            return False
        if now>=self.poll_at:
            self.poll_at=now+(5 if s["makeup"] else 16)
            if s["phase"]=="lobby" and self.opt["auto_begin"]:
                self.inspect("begin")
            elif s["phase"]=="ready":
                self.inspect("start")
            elif s["phase"] in ("roll","choice","draft") and not self.names:
                self.inspect("sync")
        return False

    def verify(self,a):
        s=self.s
        rows=a["rows"]
        wanted={norm(x) for group in self.c["teams"].values() for x in group if isinstance(x,str)}
        bound=self.bound.copy()
        for n,row in rows.items():
            if n in wanted:
                if n in bound and bound[n]!=row["uid"]:
                    self.call_ref("游戏名对应的 UID 发生变化，请核对名单")
                    return
                bound[n]=row["uid"]
        try:
            self.teams=resolve(self.c["teams"],bound)
        except ValueError:
            self.call_ref("同一玩家同时以游戏名和 UID 报名，请核对名单")
            return
        self.bound.update(bound)
        known=set(sum(self.teams.values(),[]))
        aliases=s["aliases"]
        for n,v in rows.items():
            aliases.pop(n,None)
            if v["uid"] in known:
                aliases[n]=v["uid"]
                self.display[str(v["uid"])]=v.get("display") or n
        self.names=aliases.copy()
        pending,self.pending_calls=self.pending_calls,{}
        for name,(cmd,ts,phase) in pending.items():
            if name in rows and self.clock()-ts<=25 and (cmd=="!ref" or s["phase"]==phase):
                self.player(name,cmd)
        if s.get("manual") or s.get("call") or s["phase"]=="paused":
            return
        ids={v["uid"] for v in rows.values()}
        if a["purpose"]=="begin":
            if self.scheduled():
                self.attendance(rows)
                return
            if self.q:
                if len(ids)!=self.c["size"] or not ids<=known:
                    return
            elif any(team[0] not in ids for team in self.teams.values()):
                return
            self.begin()
            return
        if a["purpose"]!="start" or s["phase"]!="ready":
            return
        if s["makeup"] and not self.check_solo(rows):
            return
        if self.q and ids.intersection(s.get("absent",[])):
            self.send("An absent player is in the room. Please contact the referee.")
            return
        if not self.q:
            for n,v in rows.items():
                side=next((t for t,l in self.teams.items() if v["uid"] in l),None)
                if side and v["team"]!=side:
                    self.send(f"!mp team #{v['uid']} {side}")
                    return
        if s["key"][:2] in ("TB","FM"):
            for v in rows.values():
                if v["ez"] and not self.opt["allow_ez"]:
                    self.send("EZ not allowed. Please change mods.")
                    return
            if self.opt["fm_quota"] and s["key"].startswith("FM"):
                for side in self.teams:
                    meta=[v["metadata"].lower() for v in rows.values() if v["team"]==side]
                    if not any("hidden" in x and "hardrock" not in x for x in meta) or not any("hardrock" in x for x in meta):
                        self.send(side+" needs HD and HR/HDHR.")
                        return
        if s.get("forced"):
            for v in rows.values():
                if v.get("missing"):
                    return
                v["ready"]=True
        super().verify(a)
        self.names=aliases.copy()
        if s["phase"]=="starting":
            self.arm(25)

    def system(self,msg):
        s=self.s
        p=s["phase"]
        if self.makeup_event(msg):
            return
        if msg.startswith("Countdown finished"):
            return
        if p=="playing" and (m:=re.fullmatch(r"(.+) left the game\.?",msg)):
            n=norm(m[1])
            if n not in s["lineup"] or n in s["scores"]:
                return
            uid=s["lineup"][n]["uid"]
            t=str(uid) if self.q else next(t for t,l in self.teams.items() if uid in l)
            elapsed=self.clock()-s["started"]
            limit=self.opt["abort_seconds"]
            if self.opt["percentage"]:
                length=self.c.get("duration",{}).get(s["key"],0)
                if s["key"].startswith("DT"):
                    length/=1.5
                limit=min(limit,length*self.opt["percentage"]/100)
            self.record(["disconnect",uid,elapsed,limit])
            key="abort:"+t
            if not s.get("manual") and not s.get("call") and limit>0 and 0<=elapsed<=limit and self.opt["auto_abort"] and s["counts"].get(key,0)<self.opt["abort_count"]:
                s.update(phase="aborting",abort_key=key)
                self.send("!mp abort")
                self.arm(15)
            else:
                s["incident"].append(t)
                self.send("Disconnect recorded. Keep score evidence.")
            return
        if p=="aborting" and msg.rstrip(".!")=="Aborted the match":
            key=s["abort_key"]
            s["counts"][key]=s["counts"].get(key,0)+1
            if s.get("manual") or s.get("call"):
                self.review("Abort confirmed. Replay after review.")
            else:
                self.replay("Abort confirmed")
            return
        if p=="playing" and msg=="The match has finished!":
            s["phase"]="settle"
            self.arm(self.opt["settle_seconds"])
            if s.get("manual") or s.get("call"):
                self.pause("ref",0)
                s["left"]=max(s["left"],1)
            elif not self.opt["settle_seconds"]:
                self.finish()
            elif s["incident"] and not self.allow_makeups and not s["makeup"]:
                self.send(f"DC: !rematch within {self.opt['settle_seconds']}s")
            return
        if (p=="settle" or (p=="paused" and s.get("before")=="settle")) and (m:=re.fullmatch(r"(.+) finished playing \(Score: ([\d,]+), (?:PASSED|FAILED)\)\.",msg)):
            n=norm(m[1])
            if n in s["lineup"]:
                s["scores"].setdefault(n,int(m[2].replace(",","")))
            return
        if msg=="The match has started!" and p=="starting":
            self.arm(0)
            s["started"]=self.clock()
        elif msg=="The match has started!" and p not in ("playing","aborting"):
            self.review("Unexpected match start")
            return
        if p=="playing" and (m:=re.fullmatch(r"(.+) finished playing \(Score: ([\d,]+), (?:PASSED|FAILED)\)\.",msg)):
            if s["scores"].get(norm(m[1]))==int(m[2].replace(",","")):
                return
        super().system(msg)

    def finish(self):
        if self.s.get("makeup"):
            self.finish_makeup()
            return
        if self.enqueue_missing():
            return
        super().finish()
        if self.q and self.s["phase"]=="review" and self.s["reason"]=="Missing scores":
            self.call_ref("缺少成绩，需人工确认是否补图")
        if self.s["phase"]=="review" and self.s["reason"]=="Tie":
            self.replay("Tie")
