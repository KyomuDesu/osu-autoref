"""Live qualifier controller. All automatic starts pass through a fresh slot check."""
import re
from autoref.match.engine import Engine
from autoref.match.referee import check,Ref
from autoref.match.players import norm,invite
from autoref.match.groups import Groups

class Qualifiers(Groups,Engine):
    def __init__(self,c,send,state=None,clock=None):
        super().__init__(c,self.output,state,**({"clock":clock} if clock else {}))
        self.emit=send
        self.opt.update(reminder=0,force=False)
        if "pause_count" not in c.get("options",{}):self.opt["pause_count"]=1
        if not state or not state.get("removed"):self.s.pop("qual_min",None)
        self.next_invite={}
        self.sent=set()
        self.retries=0
        self.dirty=False
        self.outbox=lambda target,msg:self.emit(msg)
        self.cancel=lambda:None
        self.s.setdefault("revision",0)
        self.query_until=0
        self.no_map_since={}
        self.queue_notice=None
        self.s.setdefault("visited",[])
        self.remember_visits(self.s.get("slots",[]))
        for result in self.s["results"]:
            self.remember_visits(result["players"])

    def remember_visits(self,rows):
        visited=self.s["visited"]
        for row in rows:
            uid=row.get("uid")
            if isinstance(uid,int) and uid not in visited:visited.append(uid)

    def output(self,m):
        if m.startswith("!mp ") and not self.s.get("manual") and not self.s.get("call"):
            self.emit(m)

    def tell(self,target,text,kind="notice"):
        if self.s.get("manual"):return
        while text:
            part=text[:320]
            while len(part.encode())>380:part=part[:-1]
            if len(part)<len(text):
                cut=max(part.rfind("；"),part.rfind(" / "),part.rfind(" "))
                if cut>0:part=part[:cut+1]
            message="[AutoRef] "+part
            if self.queue_notice:self.queue_notice(target,message,kind)
            else:self.outbox(target,message)
            text=text[len(part):].lstrip()

    def say(self,zh,en,kind="notice"):
        self.tell(None,zh if self.c.get("lang")=="zh" else en,kind)

    def notice_valid(self,target,kind,revision):
        s=self.s
        if revision!=s["revision"] or any(s.get(k) for k in ("closed","closing","manual","readonly")):return False
        if kind=="paused_ready":
            from autoref.match import breaks
            return self.pause_ready_valid and self.stop_requested is None and breaks.auto_timer_valid(self,breaks.player_timer(self))
        if kind=="ack":return bool(s.get("call"))
        if kind not in ("wait","leave") and s.get("call"):return False
        slots=s.get("slots",[])
        name=norm(target) if target else ""
        slot=next((v for v in slots if norm(v["name"])==name),None)
        uid=slot.get("uid") if slot else None
        targets=self.targets()
        if kind=="leave":
            return bool(s.get("call") and s["makeup"] and uid is not None and uid not in targets)
        if kind=="wait":return bool(slot and uid in targets and not slot.get("ready"))
        if kind=="map":
            return bool(s["phase"]=="ready" and slot and uid in targets and slot.get("missing")
                        and not slot.get("ready") and s.get("key"))
        if kind=="ready":
            return (s["phase"]=="ready" and not s["makeup"] and not self.presence()
                    and any(not v.get("ready") for v in slots) and all(v.get("uid") in targets for v in slots))
        if kind=="tip":
            return s["phase"] in ("ready","starting") and not s["makeup"] and any(v.get("uid") in targets for v in slots)
        if kind=="clear":
            return bool(s["makeup"] and s["phase"]=="ready" and s["makeup_stage"]=="clear"
                        and any(v.get("uid") not in targets for v in slots))
        if kind=="current":return bool(s["makeup"] and s["phase"]=="ready" and any(norm(j["name"])==name for j in self.group()))
        if kind=="list":return any(norm(j["name"])==name for j in s["queue"])
        if kind=="roster":return bool(slot and uid not in self.active_players())
        if kind=="dc":return s["phase"] in ("playing","settle") and name not in s["scores"] and not slot
        if kind=="back":return bool(slot and uid in targets and not s["makeup"])
        return True

    def check_no_map(self,rows):
        now=self.clock()
        targets=set(self.targets())
        pending={}
        for n,v in rows.items():
            uid=v["uid"]
            if uid not in targets or not v.get("missing") or v.get("ready") or (n,"map") in self.sent:continue
            since=self.no_map_since.get(uid,now)
            if now-since<30:
                pending[uid]=since
            else:
                self.whisper(n,f"请下载 {self.s['key']} 并准备。如需帮助，请在比赛房间的聊天框中输入 !ref。",
                             f"Please download {self.s['key']} and ready up. For help, type !ref in the match lobby chat.","map")
        self.no_map_since=pending

    def periodic_tip(self):
        s=self.s
        count=len(s["results"])
        interval=self.opt.get("qual_reminder",2)
        if (not interval or not count or count%interval or s.get("tip_at",0)>=count or s["makeup"]
                or s.get("manual") or s.get("call") or s["phase"] not in ("ready","starting")
                or not any(v.get("uid") in self.targets() for v in s.get("slots",[]))):return
        n,seconds=self.opt["pause_count"],self.opt["pause_seconds"]
        zh=en=""
        if n:
            times="一次" if n==1 else f" {n} 次"
            zh=f"每人每场可使用{times} !timeout 暂停 {seconds} 秒。申请人或裁判可用 !unpause 提前结束暂停。"
            en=f"Each player can use !timeout {n} time{'s' if n!=1 else ''} per match for {seconds} seconds each. The requester or a referee can end it early with !unpause. "
        self.say(zh+"AutoRef 目前处于 Beta 测试阶段，如遇问题或需要联系裁判，请输入 !ref 呼叫人工裁判。",
                 en+"AutoRef is in beta. If you encounter a problem or need a referee, please type !ref.","tip")
        s["tip_at"]=count

    def whisper(self,name,zh,en,kind):
        key=(norm(name),kind)
        if key in self.sent or self.s.get("manual") or (self.s.get("call") and kind not in ("wait","leave")):return
        if not re.fullmatch(r"[A-Za-z0-9_\[\] -]{1,16}",name):return
        # The room may include people with no roster alias (e.g. during clearance).
        slot=next((v for v in self.s.get("slots",[]) if norm(v["name"])==key[0]),None)
        uid=self.names.get(key[0])
        name=slot["name"] if slot else self.display.get(str(uid),name)
        if kind=="dc":self.s.setdefault("dc_notices",{})[key[0]]=True
        self.sent.add(key)
        self.tell(name.replace(" ","_"),zh if self.c.get("lang")=="zh" else en,kind)

    def setup(self):
        if not self.s.get("opening_sent"):
            self.s["opening_sent"]=True
            Ref.setup(self)
        self.poll_at=self.clock()+2

    def invalidate(self):
        self.cancel_short()
        self.snapshot=self.deferred=None
        self.next_invite.clear()
        self.no_map_since.clear()
        self.s.pop("scheduled_query",None)
        self.query_until=self.retries=0
        self.dirty=False
        self.s["revision"]+=1
        self.s.pop("group_due",None)

    def manual(self,on):
        self.invalidate()
        if on and self.s.get("call"):self.arm(self.s.get("held",0))
        if not on:
            self.s.pop("requests",None)
            self.s.pop("call_time",None)
        super().manual(on)
        if not on and self.s["phase"] in ("lobby","ready"):
            self.poll_at=self.clock()+0.2

    def call_ref(self,who):
        s=self.s
        if s.get("closed"):return
        requests=s.setdefault("requests",[])
        if who not in requests:requests.append(who)
        if s.get("call") or s.get("manual"):return
        self.invalidate()
        self.cancel()
        self.stop_requested=None
        s.update(call=who,call_time=self.clock(),held=self.remaining())
        self.arm(0)
        self.record(["ref request",who,s["phase"]])
        self.alert(who)

    def acknowledge(self,name):
        live=self.s["phase"] in ("playing","starting")
        message="已收到裁判请求，请继续完成本局。" if self.c.get("lang")=="zh" else "A referee has been notified. Please finish the current map."
        if not live:message="已呼叫人工裁判。" if self.c.get("lang")=="zh" else "Referee requested."
        self.tell(name.replace(" ","_"),message,"ack")

    def release(self):
        s=self.s
        if not s.get("call"):return super().release()
        self.invalidate()
        called=s.get("call_time",self.clock())
        for key in ("call","requests","call_time"):s.pop(key,None)
        if s.get("makeup") and any(j.get("exhausted") for j in self.group()):
            for j in self.group():j.pop("exhausted",None)
            self.select(s["makeup"]["key"])
            return
        if s["phase"]=="settle":
            if s.get("finish_wait") or not s.get("lineup") and len(s["results"])==len(self.pool)*self.c["passes"] and not s["queue"]:
                s["finish_wait"]=self.clock()+1
                self.arm(0)
            elif s["queue"] and not s.get("lineup"):self.next_makeup()
            else:self.arm(max(2,s.get("held",0)))
        elif s["phase"]=="starting":self.arm(15)
        elif s["phase"]=="ready":
            until=s.get("room_view",{}).get("until",0)
            left=(until-self.clock()) if until else s.get("held",0)-(self.clock()-called)
            self.arm(max(0,left))
            s["ready_notice"]=s.get("attempt")
            self.poll_at=self.clock()
        elif s["phase"]=="paused":
            s.update(phase=s.get("before","ready"))
            self.arm(s.get("left",0))
        self.poll_at=self.schedule_poll=self.clock()

    def player(self,nick,msg):
        if msg.strip().lower()=="!ref":
            known=self.names.get(norm(nick)) in self.active_players()
            first=nick if known else nick+" · 待核实 / Unverified"
            already=first in self.s.get("requests",[])
            self.call_ref(first)
            if not already and not self.s.get("manual"):self.acknowledge(nick)
            return
        if not self.s.get("call"):super().player(nick,msg)

    def review(self,reason):
        super().review(reason)
        self.call_ref(reason)

    def select(self,key):
        pending=(self.force_until,self.force_ids)
        self.invalidate()
        if pending[1] is not None:self.force_until,self.force_ids=pending
        self.sent.clear()
        s=self.s
        for k in ("approved","group_due","missing_map","finish_wait","conflict","lineup_change","reason","block","pending_arrival"):
            s.pop(k,None)
        super().select(key)
        self.poll_at=self.clock()+1.5

    def edit_roster(self,op,value):
        s=self.s
        if s["makeup"]:check(op=="add","补图期间请使用延时或弃补 / Use make-up controls")
        cmd=super().edit_roster(op,value)
        self.invalidate()
        if cmd and s["phase"]=="playing":
            s["pending_arrival"]=True
        if s["phase"]=="starting":self.call_ref("倒计时内名单变化 / Lineup changed")
        return cmd

    def inspect(self,purpose):
        if self.s.get("manual") or self.s.get("call"):return
        if self.defer_query(purpose):return
        if self.snapshot:
            if purpose=="short" or self.deferred!="short":self.deferred=purpose
            return
        self.deferred=None
        self.dirty=False
        self.last_query=self.clock()
        self.query_until=self.clock()+7
        if purpose in ("start","begin"):self.poll_at=self.clock()+90
        Ref.inspect(self,purpose)

    def retry_query(self):
        purpose=self.snapshot["purpose"]
        self.snapshot=None
        self.retries+=1
        if self.retries>2:
            self.call_ref("未收到完整房间名单，请重新核对 / Room check failed")
            return
        self.inspect(self.deferred or purpose)

    def presence(self):
        waived=self.excused()
        return [uid for uid in self.targets() if uid not in waived and self.attendance_state(uid)=="away"]

    def checking_slots(self):
        return any(v.get("uid") is None for v in self.s.get("slots",[]))

    def reinvite(self):
        s=self.s
        if "slots" not in s or s["phase"] not in ("ready","lobby") or self.preview:return
        if self.checking_slots():return
        missing=self.presence()
        if len(s["slots"])>=16 and missing:
            self.call_ref("房间已满，请核对占位 / Room full")
            return
        now=self.clock()
        for uid in list(self.next_invite):
            if uid not in missing:self.next_invite.pop(uid)
        for uid in missing:
            if not self.invite_missing(uid):continue
            if not s["makeup"] and uid not in s["visited"]:continue
            due,n=self.next_invite.get(uid,(0,0))
            if now<max(due,s.get("invited_at",{}).get(str(uid),-1000)+30):continue
            self.send(invite(uid))
            s.setdefault("invited_at",{})[str(uid)]=now
            self.next_invite[uid]=(now+30,n+1)
            break

    def tick(self):
        s=self.s
        if s.get("manual") or s.get("call") or s.get("closed"):return False
        now=self.clock()
        if s.get("scheduled_query") and now>=s["scheduled_query"]:
            s.pop("scheduled_query",None)
            self.inspect("arrival" if s["phase"] in ("playing","settle") else "sync")
        if s.get("finish_wait") and now>=s["finish_wait"]:
            s.pop("finish_wait")
            self.inspect("final")
        if self.snapshot and not self.waiting and self.query_until and now>=self.query_until:
            self.retry_query()
            return False
        if self.force_until and self.clock()>=self.force_until:
            self.cancel_short("核对超时，请重新确认 / Check timed out")
            self.snapshot=None
            return False
        if self.snapshot and self.snapshot["purpose"]=="observe" and not self.query_until:self.query_until=now+6
        if not self.snapshot and self.deferred and not self.waiting:
            self.inspect(self.deferred)
            return False
        if (s["phase"]=="ready" and not self.waiting and not self.snapshot and not self.force_until
                and any(now-since>=30 for since in self.no_map_since.values())):
            self.inspect("start")
        if (not self.waiting and not self.snapshot and self.checking_slots()
                and s["phase"] in ("lobby","ready") and self.poll_at<=now):
            self.inspect("start" if s["phase"]=="ready" else "begin")
            return False
        if not self.waiting and not self.snapshot and (not s["makeup"] or s.get("makeup_stage")!="clear"):
            self.reinvite()
        if s.get("call"):return False
        return super().tick()

    def expire(self):
        s=self.s
        if s["phase"]=="ready" and s["makeup"]:
            # A query already in flight predates the expiry. Require a new snapshot.
            if self.snapshot:self.dirty=True
            s["group_due"]=True
            self.arm(0)
            self.inspect("start")
        elif s["phase"]=="ready":
            self.arm(0)
            self.call_ref("准备时间已到，请核对到场人员 / Ready time expired")
        elif s["phase"]=="starting":
            self.review("开赛结果未确认，请核对房间 / Start unconfirmed")
        else:super().expire()

    def verify(self,a):
        s=self.s
        rows=a["rows"]
        self.retries=self.query_until=0
        if self.dirty and not s.get("manual") and not s.get("call"):
            self.deferred="final" if a["purpose"]=="final" else self.deferred or a["purpose"]
            return
        s["slots"]=[dict(uid=v["uid"],name=v.get("display",n),team=None,slot=v.get("slot"),ready=v.get("ready"),missing=v.get("missing",False)) for n,v in rows.items()]
        if not self.dirty and s.get("waivers"):
            for v in self.roster_view():
                if v["here"]:s["waivers"].pop(v["key"],None)
        if s.get("manual") or s.get("call"):
            self.remember_visits(rows.values())
            return
        if a["purpose"]=="arrival":s.pop("scheduled_query",None)
        if len({v["uid"] for v in rows.values()})!=len(rows):
            self.call_ref("房间 UID 重复 / Duplicate UID")
            return
        self.remember_visits(rows.values())
        if not s["makeup"] and s["phase"] in ("lobby","ready"):
            from autoref.match.players import factor_key,roster_key
            roster=self.c["teams"]["players"]
            for n,v in rows.items():
                uid=v["uid"]
                duplicate=next((q for q in roster if isinstance(q,str) and norm(q)==n),None)
                if duplicate is not None and uid in roster and self.bound.get(n,uid)==uid:
                    weights=self.c["multipliers"]
                    if weights.get(factor_key(duplicate),"1")!=weights.get(str(uid),"1") or any(roster_key(q) in s.get("removed",[]) for q in (uid,duplicate)):
                        self.call_ref("重复 UID 的倍率或参赛资格冲突 / Conflicting roster entries")
                        return
                    roster.remove(duplicate)
                    self.bound[n]=uid
                    self.record(["merged",uid,duplicate])
            approved={norm(v) for v in self.c["teams"]["players"] if isinstance(v,str)}
            for n,v in rows.items():
                if (n.isdigit() and int(n) in self.active_players() and n not in approved
                        and v["uid"] not in self.active_players()):
                    self.call_ref(f"游戏名 @{n} 的 UID 是 #{v['uid']}，与名单 #{n} 不符，请核对名单 / Check numeric name")
                    return
                if v["uid"] not in self.active_players() and n not in approved and not s.get("walkins"):
                    self.whisper(n,"当前账号不在本场名单内。请在比赛房间的聊天框中输入 !ref 联系裁判。","Your name isn't on the roster. Please type !ref in the match lobby chat to contact a referee.","roster")
        if a["purpose"]=="final":
            active=set(self.active_players())
            if any(v["uid"] not in active for v in rows.values()):
                self.call_ref("结束前有未核对选手入房 / Check late arrivals")
                return
            s["arrivals"]={str(v["uid"]):v.get("display",n) for n,v in rows.items()}
            self.queue_arrivals()
            if s["queue"]:self.next_makeup()
            else:
                s.update(phase="done",close_ok=True)
                self.start_close()
            return
        if a["purpose"]=="short" and self.force_until and s["phase"]=="lobby":
            if self.scheduled() and self.clock()<self.plan["start"]:
                self.cancel_short()
                return
        if a["purpose"]=="start" and s["phase"]=="ready":
            if self.warn_missing_nf(a):return
            if not self.correct(a):
                s["block"]="谱面、Mod 或计分方式不符 / Map, mods or score mismatch"
                self.call_ref(s["block"])
                return
            if (not s["makeup"] and self.eligible(rows,False)
                    and s.get("ready_notice")!=s.get("attempt")
                    and any(not v.get("ready") for v in rows.values())):
                from autoref.match.messages import ready_text
                self.tell(None,ready_text(s["key"],self),"ready")
                s["ready_notice"]=s["attempt"]
        minimum=max(1,len(self.active_players()))
        super().verify(a)
        s["qual_min"]=minimum
        if s["phase"]=="ready" and not s.get("call"):
            if self.correct(a):self.check_no_map(rows)
            else:self.no_map_since.clear()
        if s["phase"] in ("ready","starting") and self.correct(a):
            self.periodic_tip()
        if s["phase"]=="ready" and self.presence():s["block"]="等待名单到齐 / Waiting for roster"
        elif not s.get("call"):s.pop("block",None)
        if s["phase"]=="starting":
            self.no_map_since.clear()
            self.next_invite.clear()
            self.deferred=None

    def correct(self,a):
        return not self.differences(a)

    def eligible(self,rows,short):
        ids={v["uid"] for v in rows.values()}
        required=set(self.targets())
        if not ids or len(rows)>16 or not ids<=required:return False
        if self.s["makeup"]:return ids==required
        covered=ids|(self.excused()&required)
        return short or covered==required

    def advance(self):
        super().advance()
        s=self.s
        if s["phase"]=="done" and not self.preview:
            s.update(phase="settle",close_ok=False,finish_wait=self.clock()+3)
            self.arm(0)

    def collect_score(self,name,raw):
        s=self.s
        if name not in s["lineup"]:
            s["lineup_change"]=True
            if not s.get("manual"):self.call_ref("收到未匹配的成绩 / Unmatched score")
            return
        original=s["scores"].setdefault(name,raw)
        if original!=raw:
            s["conflict"]=[name,original,raw]
            if not s.get("manual"):self.call_ref("同一选手成绩冲突 / Conflicting scores")

    def system(self,msg):
        s=self.s
        p=s["phase"]
        score=re.fullmatch(r"(.+) finished playing \(Score: ([\d,]+), (?:PASSED|FAILED)\)\.",msg)
        if s.get("manual"):
            # Record evidence without sending, advancing or alerting during takeover.
            if p=="starting" and msg=="The match has started!":
                s.pop("last_played_index",None)
            if p=="playing" and (left:=re.fullmatch(r"(.+) left the game\.?",msg)):
                name=norm(left[1])
                if name in s["lineup"] and name not in s["scores"]:
                    uid=str(s["lineup"][name]["uid"])
                    if uid not in s["incident"]:s["incident"].append(uid)
            if score and (p=="playing" or p=="paused" and s.get("before")=="settle") and not s.get("finish_wait"):
                self.collect_score(norm(score[1]),int(score[2].replace(",","")))
                return
            return super().system(msg)
        if msg.startswith(("Changed beatmap","Beatmap changed")) or msg.rstrip(".!")=="All players are ready":
            self.no_map_since.clear()
            for slot in s.get("slots",[]):slot.pop("missing",None)
        if m:=re.fullmatch(r"(.+) (?:left the game|is (?:not )?ready)[.!]?",msg,re.I):
            self.no_map_since.pop(self.names.get(norm(m[1])),None)
        if msg.startswith("Room name:") and self.snapshot and self.snapshot.get("open"):
            self.snapshot=dict(purpose=self.snapshot["purpose"],rows={},mods=set())
        if self.snapshot and (msg.rstrip(".!")=="All players are ready" or
                              msg.startswith(("Changed beatmap","Beatmap changed","Changed match mods","Changed mods")) or
                              re.fullmatch(r".+ is (?:not )?ready[.!]?",msg,re.I)):
            self.dirty=True
        if msg.rstrip(".!")=="All players are ready" and p=="ready" and not self.preview and not s.get("call"):
            self.poll_at=self.clock()+0.25
            return
        if " joined in slot " in msg or " left the game" in msg:
            if self.snapshot:self.dirty=True
            if p=="settle" and s.get("finish_wait"):
                s["finish_wait"]=self.clock()+3
                self.dirty=bool(self.snapshot)
                return
            if p=="starting":
                s["lineup_change"]=True
                self.call_ref("开赛时名单发生变化 / Check the starting lineup")
            if p=="done" and not s.get("closed") and " joined in slot " in msg:
                s.pop("close_at",None)
                self.arm(0)
                s.update(phase="settle",close_ok=False,finish_wait=self.clock()+2)
                s.pop("closing",None)
                self.cancel()
            if p=="playing" and " left the game" in msg:
                n=norm(msg.split(" left the game")[0])
                if n in s["lineup"] and n not in s["scores"]:
                    self.whisper(n,"本局结束后会重新邀请。若未记录成绩，常规图打完后安排补图。","You'll receive a new invite after this map. If your score is missing, you can replay the map after the pool.","dc")
        if " joined in slot " in msg and p in ("starting","playing","settle") and not s.get("makeup") and not s.get("call"):
            s["scheduled_query"]=self.clock()+1.5 if getattr(self,"live",False) else self.clock()+0.35
        if " joined in slot " in msg:
            who=norm(msg.split(" joined in slot ")[0])
            s.get("dc_notices",{}).pop(who,None)
            if self.s.get("pm_retry",{}).pop(who,None) and not s.get("call") and not s["makeup"]:
                self.whisper(who,"已重新入场。若有漏打，常规图结束后安排补图。","Welcome back. If any scores are missing, you can replay those maps after the pool.","back")
        if p=="ready" and msg.startswith(("Changed beatmap","Beatmap changed","Changed match mods","Changed mods","Changed match settings")):
            self.poll_at=self.clock()+1
        if msg.startswith("Countdown ends in") and p=="paused" and s.get("timer_sent"):s["timer_pending"]=False
        if msg=="The match has started!" and p=="starting":
            self.arm(0)
            s.pop("last_played_index",None)
            s.update(phase="playing",started=self.clock())
            return
        if msg=="Aborted the match" and p in ("starting","playing","settle"):
            s.update(aborted=True,scores={},lineup={})
            self.review("本局已中止，请重赛 / Aborted, replay required")
            return
        if msg.startswith(("Changed beatmap","Beatmap changed","Changed match mods","Changed mods","Changed match settings")) and p in ("playing","starting"):
            s["lineup_change"]=True
            self.call_ref("比赛中房间设置变化 / Room changed during play")
        if msg.startswith(("Invalid ","Failed to","You do not","Cannot ","Could not ")) and not s.get("call"):
            self.call_ref(msg[:120])
        if score:
            name=norm(score[1])
            raw=int(score[2].replace(",",""))
            if p in ("playing","settle") and not s.get("finish_wait"):
                self.collect_score(name,raw)
                return
            if p in ("ready","done","settle","starting") and self.late_result(name,raw):return
            self.call_ref("收到未匹配的成绩 / Unmatched score")
            return
        if p=="starting" and msg.rstrip("!.") in ("Aborted the match start timer","Match start timer aborted"):
            self.review("开赛已取消 / Start cancelled")
            return
        if msg=="The match has finished!" and p=="playing":
            self.finish_watch.clear(self)
            s["phase"]="settle"
            if not s.get("call"):self.arm(max(2,self.opt["settle_seconds"] if self.missing_players() else 2))
            return
        if s.get("call"):
            self.settings(msg)
            return
        if " joined in slot " in msg and s.get("scheduled_query"):return
        if p=="settle" and self.snapshot and self.snapshot["purpose"]=="arrival" and msg.startswith("Slot "):
            self.snapshot["purpose"]="sync"
        super().system(msg)

    def late_result(self,name,raw):
        s=self.s
        uid=self.names.get(name)
        if uid is None or not s["results"]:return False
        # A replay may target an earlier run. Never infer the played map from
        # the tail of the regular pool, or credit someone who was not playing.
        i=s.get("last_played_index")
        if not isinstance(i,int) or not 0<=i<len(s["results"]):return False
        if s.get("last_lineup",{}).get(name,{}).get("uid")!=uid:return False
        result=s["results"][i]
        old=next((v for v in result["players"] if v["uid"]==uid),None)
        if old:return old["raw"]==raw
        # During countdown only a known duplicate is safe to discard.
        if s["phase"]=="starting":return False
        job=next((j for j in s["queue"] if j["uid"]==uid and j["index"]==i),None)
        if not job or uid not in result.get("pending",[]) or s.get("call"):return False
        if s.get("makeup") and s["makeup"]["index"]==i and s["phase"]!="ready":return False
        if result["key"].startswith("FM"):
            self.call_ref("FM 补报缺少 Mod 记录，请核实 MP / Check late FM score")
            return True
        from decimal import Decimal,ROUND_HALF_UP
        from autoref.match.players import factor_key
        original=self.c["teams"]["players"][self.teams["players"].index(uid)]
        factor=str(self.c["multipliers"].get(factor_key(original),1))
        value=int((Decimal(factor)*raw).to_integral_value(rounding=ROUND_HALF_UP))
        result["players"].append(dict(uid=uid,name=job["name"],team="players",ez=False,factor=factor,raw=raw,value=value))
        if result["totals"]["players"] is not None:result["totals"]["players"]+=value
        result["pending"].remove(uid)
        s["queue"].remove(job)
        self.record(["late result",i,uid])
        if s["makeup"] and s["makeup"]["index"]==i:
            if self.group():
                s["makeup"]=self.group()[0].copy()
            else:
                self.cancel()
                s.update(makeup=None,makeup_stage=None)
                self.advance()
        return True

    def finish(self):
        s=self.s
        if s.get("manual") or s.get("call") or s.get("aborted"):return
        if s.get("conflict") or s.get("lineup_change") or not s.get("lineup"):
            self.review("请核对本局名单和成绩 / Review this result")
            return
        if s.get("scheduled_query") or self.snapshot and self.snapshot["purpose"] in ("arrival","sync"):
            self.arm(1)
            return
        if s["makeup"] and not s["scores"] and s["lineup"] and all(str(v["uid"]) in s["incident"] for v in s["lineup"].values()):
            if self.defer_jobs(self.group()):
                self.next_makeup()
            else:
                s.update(phase="ready",lineup={},scores={})
            return
        if not s["scores"] or not s["scores"].keys()<=s["lineup"].keys():
            self.review("没有可核实的完整记录，请核对 MP / Check match history")
            return
        missing=[(v["uid"],v.get("display",n)) for n,v in s["lineup"].items() if n not in s["scores"] and v["uid"] in self.active_players()]
        approved=s.pop("approved",False)
        if not s["makeup"] and any(str(uid) not in s["incident"] for uid,_ in missing) and not approved:
            self.review("未收到部分选手的成绩 / Incomplete results")
            return
        totals,details=self.score_details()
        s["last_lineup"]=s["lineup"].copy()
        s["last_played_index"]=s["makeup"]["index"] if s["makeup"] else len(s["results"])
        if s["makeup"]:
            self.commit_group(details)
            return
        idx=len(s["results"])
        s["results"].append(dict(key=s["key"],id=self.pool[s["key"]],players=details,totals=totals,pending=[]))
        self.add_jobs(idx,missing)
        self.advance()

    def enqueue_missing(self,approved=False):
        check(approved and not self.s.get("aborted") and self.s["scores"] and not self.s["makeup"],"无有效成绩，请重赛 / Replay required")
        self.s.update(approved=True,phase="settle")
        self.finish()
        return True

    def replay(self,reason):
        self.s.pop("aborted",None)
        super().replay(reason)
