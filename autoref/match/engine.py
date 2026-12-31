from autoref.match import score_guard
from autoref.desk.room_state import START_INVALIDATED
import re
import secrets
from autoref.match import breaks
import time
from autoref.match.schedule import Scheduled,room_summary
from autoref.match.makeup import Makeups
from autoref.match.qualifier import Qualifier
from autoref.match.players import resolve
from autoref.match.referee import check, Ref, OTHER, norm, side, verb, side as team_name

DEFAULT = dict(roll_seconds=45, protect_seconds=90, protect_expire="ref", qual_reminder=2, reminder=300, per_game=1, personal=False, allow_skip=False, pick_limit=0, nm_limit=0, ban_limit=0, nm_ban=0, global_pick=False,
               protect_group=False, pick_expire="ref", ban_expire="ref", force=False, auto_team_timeout=False,
               allow_tb_show=False, pause_count=2, pause_seconds=120, tb_seconds=180, abort_seconds=30,
               auto_abort=False, abort_count=1, settle_seconds=10, rematch_count=1,
               auto_begin=True, fm_quota=False, allow_ez=True, tb_ez="", fm_ez="",
               grace=0, percentage=0, tb_pause=False, ban_seconds=90, tech_seconds=120)

# Parse the whole message. Never infer a call from a map mentioned in chat.
_DRAFT_MAP = re.compile(r"(?:nm|hd|hr|dt|fm)[1-9][0-9]*")
_DRAFT_SEPARATOR = re.compile(r"\s*[:：]\s*|\s+")
_DRAFT_WORDS = {"b":"ban", "ban":"ban", "pick":"pick", "protect":"protect", "prot":"protect"}

def _draft_spellings():
    # Limit typo tolerance to adjacent swaps, doubled keys and dropped letters
    # in longer words. Fuzzy substitutions would turn "can NM4" into a Ban.
    words = _DRAFT_WORDS.copy()
    for word, intent in _DRAFT_WORDS.items():
        if len(word)<3:continue
        for i in range(len(word)):
            words[word[:i]+word[i]+word[i:]]=intent
            if i+1<len(word):
                words[word[:i]+word[i+1]+word[i]+word[i+2:]]=intent
            if word in ("pick","protect") and i>0:
                words[word[:i]+word[i+1:]]=intent
    return words

_DRAFT_SPELLINGS = _draft_spellings()

def draft_call(msg, action):
    text=re.sub(r"\x03(?:[0-9]{1,2}(?:,[0-9]{1,2})?)?|[\x02\x0f\x16\x1d\x1f]", "", msg).strip().lower()
    if _DRAFT_MAP.fullmatch(text):
        return text.upper(),"implicit"
    parts=_DRAFT_SEPARATOR.split(text,maxsplit=2)
    if len(parts)!=2:return None,"ignore"
    word,code=parts
    if _DRAFT_MAP.fullmatch(word):
        word,code=code,word
    if not _DRAFT_MAP.fullmatch(code):return None,"ignore"
    if word=="p":
        matches=action in ("pick","protect")
    else:
        intent=_DRAFT_SPELLINGS.get(word)
        if not intent:return None,"ignore"
        matches=intent==action
    return code.upper(),"explicit" if matches else "conflict"

def fm_valid(members,opt):
    hd=hr=False
    modded=0
    for row in members:
        mods=set(re.findall(r"[a-z]+",row.get("metadata","").lower()))
        hidden=bool(mods & {"hidden","hd","hdhr","ezhd","hdez"})
        hard=bool(mods & {"hardrock","hr","hdhr"})
        easy=row.get("ez") or bool(mods & {"easy","ez","ezhd","hdez"})
        if easy and not opt.get("allow_ez",True): return False
        if hidden or hard or easy: modded+=2 if easy and hidden and opt.get("ezhd_two") else 1
        if hard:
            hr |= not hidden or opt.get("combo_as_hr",True)
        elif easy:
            hd |= opt.get("ez_as_hd",False) and not (hidden and opt.get("ezhd_two"))
        elif hidden: hd=True
    size=opt.get("fm_size",len(members))
    if len(members)!=size: return False
    if size==1: return modded==1
    return hd and hr and modded>=opt.get("fm_min",2)

class Engine(Qualifier,Makeups,Scheduled,Ref):
    def __init__(self,config,send,state=None,clock=time.time):
        super().__init__(config,send,state)
        self.clock=clock
        self.opt={**DEFAULT,**config.get("options",{})}
        self.s.setdefault("audit",[])
        self.s.setdefault("counts",{})
        self.s.setdefault("aliases",{})
        self.names.update(self.s["aliases"])
        self.s.setdefault("next_check",0)
        self.manual_timer=None
        self.waiting=False
        self.preview=False
        self.poll_at=self.clock()+9
        self.notice=self.clock()
        self.deferred=None
        self.s.setdefault("protected",[])
        self.last_notice=None
        self.last_query=0
        self.pending_calls={}
        self.alert=lambda who:None
        self.next_hint=0
        self.stop_requested=None
        self.last_stop={}
        self.is_referee=lambda nick:False
        self.abort_requests=set()
        from autoref.match.finish_watch import FinishWatch
        self.finish_watch=FinishWatch()
        self.local_alerts=[]
        self.init_schedule()
        self.init_makeups()
        self.force_until=0
        self.force_ids=None
        if self.q:self.s.setdefault("walkins",bool(config.get("walkins")))

    def begin(self):
        if self.s["phase"]!="lobby": return
        if self.scheduled() and self.clock()<self.plan["start"]:
            return
        if not self.q and not self.s.get("bp_sent"):
            from autoref.match.messages import bp_intro
            self.s["bp_sent"]=True
            if self.plan:self.send(room_summary(self.plan))
            for line in self.c.get("rules",[]):self.send(line)
            for line in bp_intro(self):self.send(line)
        self.poll_at=self.clock()+90
        super().begin()
        if self.s["phase"]=="roll": self.arm(self.opt["roll_seconds"])

    def commit_roll(self,t,number):
        if self.s["phase"]!="roll" or t in self.s["rolls"]:return
        super().commit_roll(t,number)
        if self.s["phase"]=="choice": self.arm(0)
        elif self.s["phase"]=="roll" and not self.s["rolls"]: self.arm(self.opt["roll_seconds"])

    def auto_roll(self):
        s=self.s
        for t in OTHER:
            if t in s["rolls"]: continue
            nick=next((n for n in self.names if self.captain(n)==t),None)
            if not nick:
                self.call_ref("Captain unavailable")
                return
            score=1+secrets.randbelow(100)
            self.record(["auto_roll",t,score])
            self.send("Auto Roll"+f" · {self.label(t)} · {score}")
            self.pending.discard(t)
            self.commit_roll(t,score)
            if s["phase"]!="roll" or not s["rolls"]:break


    def call_ref(self,who):
        s=self.s
        if s.get("call") or s["phase"]=="done":
            return
        if s["phase"]=="roll":self.cancel_rolls()
        self.stop_requested=None
        s["call"]=who
        self.record(["ref request",who,s["phase"]])
        if s["phase"]=="starting":
            # A queued start can still be withdrawn. A sent one needs its receipt.
            if not (s.get("start_sent") or s.get("room_view",{}).get("status")=="starting"):
                s.update(phase="ready",forced=False)
            self.arm(0)
        if self.q:self.send("!mp aborttimer")
        s["ref_at"]=self.clock()
        if s["phase"]=="paused":
            s["paused_by"]="ref"
            self.arm(0)
        else:
            self.pause("ref",0)
        if s.get("slots")!=[]:self.send("Referee called. Automation on hold. Finish any active play.")
        self.alert(who)

    def release(self):
        s=self.s
        s.pop("call",None)
        if s["phase"]=="starting" and not s.get("deadline"):
            self.arm(15)
        if not self.q and s.get("paused_by")=="ref" and s["phase"]=="paused":
            s["phase"]=s["before"]
            self.arm(max(0.1,s.get("left",0)-(self.clock()-s.pop("ref_at",self.clock()))) if s.get("left") else 0)
            self.poll_at=self.clock()
            breaks.restore(self)
            return
        self.resume()

    def manual(self,on):
        s=self.s
        if bool(s.get("manual"))==on:
            return
        self.stop_requested=None
        self.manual_timer=breaks.player_timer(self) if on else None
        if on:self.finish_watch.clear(self)
        s["manual"]=on
        self.record(["manual",on,s["phase"]])
        self.snapshot=self.deferred=None
        self.cancel_short()
        self.pending_calls.clear()
        self.cancel_rolls()
        if on:
            if s["phase"]=="done":
                s.pop("close_at",None)
                s.pop("show_offer",None)
            s["manual_at"]=self.clock()
            # Leave the server timer alone, including a queued match start.
            s.pop("timer_pending",None)
            s.pop("timer_sent",None)
            if s["phase"] in ("ready","draft","lobby","roll","choice","settle"):
                s.update(before=s["phase"],phase="paused",paused_by="ref",left=self.remaining())
            elif s["phase"]=="paused":
                s["paused_by"]="ref"
            self.arm(0)
        else:
            s.pop("call",None)
            if not self.q and (target:=s.pop("resume_target",None)):
                s.update(phase=target[0],transferred=False,warned=False)
                if target[0]=="done":
                    self.victory(target[1])
                elif target[0]=="draft":
                    self.last_notice=None
                    self.prompt()
                elif s.get("room_view",{}).get("code")==target[1] and s["room_view"].get("status") not in ("finished","aborted"):
                    self.arm(max(0,s["room_view"].get("until",0)-self.clock()))
                    self.poll_at=self.clock()
                else:self.select(target[1])
                return
            if self.q and s.pop("aligned",False):
                index=len(s["results"])
                code=list(self.pool)[index%len(self.pool)]
                current=s.get("room_view",{})
                if index<len(self.pool)*self.c["passes"] and current.get("code")==code and current.get("status") not in ("finished","playing","starting","aborted"):
                    s.update(phase="ready",key=code,ready_notice=s.get("attempt"),forced=False)
                    self.arm(max(0,current.get("until",0)-self.clock()))
                    self.poll_at=self.clock()
                    return
                s["phase"]="lobby"
                self.advance()
                return
            if s["phase"]=="paused":
                s.update(phase=s["before"],tb_votes=[])
                rewound=s.pop("rewound",False)
                if rewound and s["phase"]=="draft":
                    s.pop("private_wait",None)
                    self.prompt()
                elif rewound and s["phase"]=="roll":
                    self.send("Captains, use !roll once each (default 100).")
                    self.arm(self.opt["roll_seconds"])
                elif rewound and s["phase"]=="choice":
                    self.prompt_choice()
                elif s["phase"]=="ready" and s.get("reload_map") and not self.q:
                    s.pop("reload_map")
                    self.select(s["key"])
                else:
                    left=s.get("left",0)
                    if s["phase"]=="settle":
                        if not self.q and s["lineup"] and s["scores"].keys()==s["lineup"].keys() and not s["incident"]:
                            self.finish()
                            return
                        left=max(1,left)
                    if s["phase"] in ("draft","ready"):
                        remaining=s.get("room_view",{}).get("until",0)-self.clock()
                        if remaining>0: left=remaining
                        elif s.get("room_view",{}).get("clock")=="timer":left=0
                        if s["phase"]=="ready":
                            s.pop("reload_map",None)
                            s["ready_notice"]=s.get("attempt")
                            self.poll_at=self.clock()
                    self.arm(left)
            elif s["phase"] in ("starting","aborting"):
                self.arm(15)
            self.poll_at=self.clock()+1
            breaks.restore(self)

    def short_start(self):
        s=self.s
        check(self.q and not s.get("manual") and not s.get("makeup") and not s.get("closed"),"仅限资格赛常规图 / Qualifiers only")
        check(not s.get("call") and s["phase"] in ("lobby","ready"),"请先恢复比赛 / Resume the match first")
        check(not self.scheduled() or self.clock()>=self.plan["start"],"尚未到开赛时间 / Before scheduled start")
        check(self.force_until<=self.clock(),"正在核对到场选手 / Checking players")
        self.force_until=self.clock()+20
        self.force_ids=None
        self.record(["short start requested",s["phase"]])
        s.setdefault("room_view",{}).pop("failure",None)
        self.inspect("short")

    def cancel_short(self,reason=""):
        self.force_until=0
        self.force_ids=None
        if self.deferred=="short":self.deferred=None
        if reason:
            self.s.setdefault("room_view",{})["failure"]=reason
            self.record(["short start cancelled",reason])

    def admit_walkins(self,rows):
        s=self.s
        if not self.q or not s.get("walkins") or s.get("makeup") or s.get("manual") or s.get("call") or s["phase"] not in ("lobby","ready","playing","settle","starting"):
            return
        known=set(self.teams["players"])
        if len(rows)>16 or len({v["uid"] for v in rows.values()})!=len(rows):return
        for name,v in rows.items():
            uid=v["uid"]
            if uid not in known and uid not in s.get("absent",[]):
                self.c["teams"]["players"].append(uid)
                self.teams["players"].append(uid)
                self.record(["walkin",uid,v.get("display",name),len(s["results"])])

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

    def defer_query(self,purpose):
        if not getattr(self,"live",False) or self.preview or purpose not in ("begin","sync","start","arrival"):return False
        if self.snapshot and self.snapshot.get("purpose")==purpose and self.clock()-self.last_query<8:return True
        if self.last_query and self.clock()-self.last_query<3:
            if purpose!="sync" or not self.deferred:self.deferred=purpose
            return True
        return False

    def inspect(self,purpose):
        if self.defer_query(purpose):return
        if not self.preview and (self.snapshot and self.clock()-self.last_query<25 or purpose=='sync' and self.last_query and self.clock()-self.last_query<6):
            if not self.snapshot or self.snapshot["purpose"]!=purpose or purpose=="begin" and self.scheduled(): self.deferred=purpose
            return
        self.last_query=self.clock()
        self.deferred=None
        super().inspect(purpose)

    def record(self,event):
        self.s["audit"].append([round(self.clock(),3),event])

    def legal(self):
        s=self.s
        action,t=s["action"],s["turn"]
        history=[k[:2] for side,act,k in s["log"] if act==action and k and
                 side==t]
        pool=[k for k in self.pool if k!="TB" and k not in s["used"]]
        out=[]
        for k in pool:
            g=k[:2]
            if action!="pick" and k in s["protected"]:
                continue
            if action=="ban":
                n=self.opt["nm_ban" if g=="NM" else "ban_limit"]
                if n and history.count(g)>=n:
                    continue
                if self.opt["protect_group"] and sum(x.startswith(g) for x in pool)==1:
                    continue
            elif action=="pick":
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
        if key=="draft_seconds" and s["action"]=="protect": secs=self.opt["protect_seconds"]
        self.arm(secs)
        if secs:
            self.send(f"!mp timer {secs}")

    def protect_form(self):
        s=self.s
        if self.q or self.c.get("protect_first")!="private" or any(s.get(k) for k in ("manual","call","closed","readonly")):return
        ready=s["phase"]=="draft" and s.get("action")=="protect"
        if not ready and s["phase"] not in ("roll","choice"):return
        tokens=[]
        losses=dict(s.get("lost_protects",{}))
        for token in self.c["draft"].split()[s["step"]:]:
            if not token.startswith("protect"):break
            team="red" if token.endswith("A") else "blue"
            skip=losses.get(team,0)>0
            if skip:losses[team]-=1
            tokens.append([team,skip])
        if not tokens:return
        pool=[k for k in self.pool if k!="TB" and k not in s["used"] and k not in s["protected"]]
        return dict(step=s["step"],tokens=tokens,legal=pool,ready=ready,entries=s.get("private_entries",{}))

    def enter_protects(self,step,entries):
        form=self.protect_form()
        if not form or step!=form["step"]:raise ValueError("Protect 已过期 / Protect expired")
        counts={t:form["tokens"].count([t,False]) for t in ("red","blue")}
        if not isinstance(entries,dict) or any(not isinstance(entries.get(t),list) or len(entries[t])!=n for t,n in counts.items()):
            raise ValueError("请核对双方 Protect / Check both teams")
        picks=entries["red"]+entries["blue"]
        if any(k not in form["legal"] for k in picks) or len(set(picks))!=len(picks):
            raise ValueError("Protect 重复或不可用 / Duplicate or unavailable map")
        self.s["private_entries"]=entries
        if form["ready"]:self.publish_protects(form)

    def publish_protects(self,form):
        s=self.s
        entries=s.pop("private_entries",{"red":[],"blue":[]})
        offsets={"red":0,"blue":0}
        for team,skip in form["tokens"]:
            code=""
            if skip:s["lost_protects"][team]-=1
            else:
                code=entries[team][offsets[team]]
                offsets[team]+=1
                s["protected"].append(code)
            s["log"].append([team,"protect",code])
            s["step"]+=1
            pair=self.protect_pair(s["log"])
            if pair:self.send(pair)
        s.pop("private_wait",None)
        self.advance()

    def turn_id(self):
        s=self.s
        return [s["step"],s["action"],s["turn"],self.legal()]

    def prompt(self):
        s=self.s
        published=s.pop("published_turn",None)
        if published and published==self.turn_id():
            if s["action"]=="protect" and self.c.get("protect_first")=="private":
                s["private_wait"]=s["step"]
            else:
                self.timer("draft_seconds")
                return
        form=self.protect_form()
        if form:
            if form["entries"] or all(skip for _,skip in form["tokens"]):
                self.publish_protects(form)
            elif s.get("private_wait")!=s["step"]:
                s["private_wait"]=s["step"]
                if getattr(self,"live",False) or self.preview:
                    self.send("请等待裁判录入双方的 Protect。若长时间没有进展，请输入 !ref 提醒裁判。" if self.c.get("lang")=="zh" else "Waiting for the referee to enter both teams’ Protects. If there’s a delay, please type !ref.")
            return
        if self.skip_lost_bans():
            return
        if s["action"]=="protect" and self.c.get("protect_first")=="private":return
        options=self.legal()
        if not options:
            if s["action"]!="pick":
                self.skip()
            else:
                self.review("No legal pick")
            return
        if s["step"]==0 and self.opt["pause_count"] and self.opt["reminder"]:
            self.send("Need a break? Type !timeout. Use !ref for referee help.")
            self.notice=self.clock()
        self.announce(options=options)
        self.timer("draft_seconds")

    def advance(self):
        self.s.pop("extra_active",None)
        self.queue_arrivals()
        self.arm(0)
        first=self.s["first"]
        if "pick" in first:
            order=self.c.get("protect_first","pick")
            first["protect"]="red" if order=="private" else first.get(order,order)
        self.s.update(transferred=False,warned=False,tb_votes=[],previous=None,lineup={},scores={})
        if self.q and self.s["queue"] and len(self.s["results"])==len(self.pool)*self.c["passes"]:
            self.next_makeup()
        else:
            super().advance()

    def protect_pair(self,log):
        if self.c.get("protect_first")!="private" or not log or log[-1][1]!="protect":return
        if sum(a=="protect" for _,a,_ in log)%2:return
        pair=log[-2:]
        if len(pair)==2 and all(a=="protect" for _,a,_ in pair):
            if self.c.get("lang")=="zh":
                return "Protect | "+" | ".join(self.label(t)+": "+(k or "跳过") for t,_,k in pair)
            return "Protect | "+" | ".join(self.label(t)+": "+(k or "Skip") for t,_,k in pair)

    def skip(self):
        s=self.s
        s["log"].append([s["turn"],s["action"],""])
        s["step"]+=1
        self.send(self.protect_pair(s["log"]) or self.label(s["turn"])+" · Skip "+s["action"])
        self.advance()

    def select(self,k):
        for key in ("score_times","score_left","score_grace"):self.s.pop(key,None)
        self.s.pop("check_error",None)
        self.s.pop("ready_issue",None)
        self.s.pop("colour_fix",None)
        self.check_backoff=0
        self.last_check=None
        if not self.q and self.opt.get("lock_replay") and self.s.get("key")==k and self.s.get("lineup"):
            self.s["replay_ids"]=sorted(v["uid"] for v in self.s["lineup"].values())
        elif self.s.get("key")!=k:self.s.pop("replay_ids",None)
        self.s.pop("extra_active",None)
        self.last_notice=None
        self.s.update(ready_check=False,warned=False,incident=[],started=0,forced=False,extended=False,attempt=self.s.get("attempt",0)+1)
        if k=="TB" and not self.s.get("tb_show") and self.s.pop("published_tb",None)!=self.board(): self.announce(True)
        super().select(k)
        from autoref.match.messages import fm_notice
        for notice in fm_notice(self,k):
            if self.q and hasattr(self,"tell"):self.tell(None,notice.removeprefix("[AutoRef] "),"notice")
            else:self.send(notice)
        self.poll_at=self.clock()+(2 if self.s["makeup"] else 90)
        if not self.q and self.remaining():self.poll_at=float("inf")

    def remaining(self):
        return max(0,self.s.get("deadline",0)-self.clock())

    def tech(self):
        s=self.s
        if s["phase"]=="paused" and s["paused_by"]=="tech" and not s.get("call"):
            self.resume()
            return
        if s.get("manual") or s.get("call") or s["phase"] not in ("lobby","roll","choice","draft","ready","settle"):
            raise ValueError("当前无法暂停 / Pause unavailable")
        s["tech_timeout"]=bool(breaks.suspend_timeout(self))
        self.send("!mp aborttimer")
        self.pause("tech",0)

    def pause(self,who,seconds):
        s=self.s
        if s["phase"] not in ("draft","ready","choice","roll","settle","lobby"):
            return
        self.cancel_short()
        self.pause_notified=self.pause_ready_pending=False
        s.update(before=s["phase"],phase="paused",paused_by=who,left=self.remaining())
        self.snapshot=None
        self.arm(seconds)
        self.record("pause "+who)
        by=self.display.get(str(who),side(who)) if self.q else side(who)
        if who in ("red","blue"): by=self.label(who)
        if seconds:
            s["timer_pending"]=True
            self.send("!mp aborttimer")
            self.send(f"!mp timer {seconds}")
        if who=="ref":return
        self.send(f"Paused by {by}"+(f" for {seconds}s." if seconds else "."))

    def resume(self):
        s=self.s
        if s["phase"]!="paused" or s.get("call"):
            return
        s.pop("timer_sent",None)
        s.pop("break_owner",None)
        s.pop("timer_pending",None)
        self.stop_requested=None
        s.update(phase=s["before"],tb_votes=[])
        if s["deadline"]: self.send("!mp aborttimer")
        self.arm(s["left"])
        self.send("Resumed.")
        if s["left"]:
            self.send("!mp timer "+str(max(1,round(s["left"]))))
        elif s.get("paused_by")=="tech" and s.pop("tech_timeout",False):
            # An expired player timer must still run its final check or next queued break.
            if not breaks.due(self):self.expire()
        self.poll_at=self.clock()+2

    def passive_next(self):
        # Move only the local cursor. No timers, chat, map changes or penalties.
        s=self.s
        draft=self.c["draft"].split()
        if max(s["wins"].values())>self.c["bo"]//2:
            target=["done",max(s["wins"],key=s["wins"].get)]
        elif s["step"]>=len(draft):
            target=["ready","TB"]
            s["key"]="TB"
        else:
            token=draft[s["step"]]
            action=token[:-1]
            first=s["first"][action]
            turn=first if token[-1]=="A" else OTHER[first]
            target=["draft",action,turn]
            s.update(action=action,turn=turn)
        s.update(phase="paused",before=target[0],resume_target=target,left=0,paused_by="ref",lineup={},scores={},incident=[])
        for k in ("reload_map","extra_active","replay_ids","check_error"):s.pop(k,None)
        self.last_check=None

    def passive_result(self):
        s=self.s
        if self.q or s.get("pending_review_change") or s.get("before")!="settle":return
        if not s["lineup"] or s["lineup"].keys()!=s["scores"].keys() or s["incident"]:return
        # Preserve suspect results for the normal audit on handoff.
        if score_guard.needs_audit(s):return
        totals,players=self.score_details()
        if s.get("tb_show"):
            self.end_show(totals,players)
            return
        if totals["red"]==totals["blue"]:return
        winner=max(totals,key=totals.get)
        s["wins"][winner]+=1
        s["results"].append(dict(key=s["key"],id=self.pool[s["key"]],totals=totals,players=players))
        self.record(["manual result",s["key"],winner])
        self.passive_next()

    def hint(self,text):
        now=self.clock()
        if self.s.get("manual") or self.s.get("call") or now<self.next_hint:return
        self.next_hint=now+3
        if self.q and "!unpause" in text and hasattr(self,"tell"):self.tell(None,text)
        else:self.send(text)

    def listen(self,nick,msg,refs):
        s=self.s
        text=msg.strip().lower()
        name=norm(nick)
        if (s.get("closed") or s.get("readonly") or s["phase"]=="done" or not text
                or text.startswith(("!","[autoref]")) or name in refs):return
        if not (name in self.names or name in s.get("lineup",{}) or
                any(norm(v.get("name",""))==name for v in s.get("slots",[]))):return
        if re.search(r"(?<![a-z0-9_])abort(?![a-z0-9_])",text):
            key=(s.get("started"),s.get("key"),len(s["results"]),name)
            if key not in self.abort_requests:
                self.abort_requests.add(key)
                self.local_alerts.append([self.clock(),nick,s.get("key")])
                self.local_alerts=self.local_alerts[-16:]
                self.record(["abort request",nick,s.get("key")])
            return
        zh=self.c.get("lang")=="zh"
        if re.search(r"(?<![!a-z0-9_])timeout(?![a-z0-9_])",text):
            self.hint("输入 !timeout 申请暂停，申请人或裁判可用 !unpause 提前结束。" if zh else "Use !timeout for a break. The requester or a referee can end it with !unpause.")
        elif any(re.search(r"(?<![a-z0-9_-])"+re.escape(n).replace("_","[ _]")+r"(?![a-z0-9_-])",text)
                 for n in refs if n):
            self.hint("输入 !ref 呼叫裁判。" if zh else "Type !ref to call a referee.")

    def unpause(self,nick):
        s=self.s
        name=norm(nick)
        now=self.clock()
        if any(s.get(k) for k in ("manual","call","closed","readonly","break_issue","break_pending")):return False
        if self.stop_requested is not None or now-self.last_stop.get(name,float("-inf"))<3 or not self.remaining():return False
        if not breaks.auto_timer_valid(self,breaks.player_timer(self)):return False
        owner=s.get("break_owner")
        if self.q:
            if s["phase"]!="paused" or owner is None or str(owner)!=s.get("paused_by"):return False
            if getattr(self,"live",False) and s.get("timer_pending"):return False
        elif s["phase"] not in ("ready","draft") or not s.get("extra_active"):return False
        if not self.is_referee(nick) and (owner is None or self.names.get(name)!=owner):return False
        self.last_stop[name]=self.stop_requested=now
        self.record(["unpause",nick,owner])
        self.send("!mp aborttimer")
        if not getattr(self,"live",False):breaks.finish_stop(self)
        return True

    def timeout_context(self):
        # Two consecutive Ban turns share a phase, as do two map attempts.
        s=self.s
        return (s["phase"],s["step"],s.get("action"),s.get("turn"),
                s.get("key"),s.get("attempt"),len(s["results"]))

    def player(self,nick,msg):
        s=self.s
        if s["phase"]=="done":
            if msg.strip().lower()=="!tb":self.vote_show(nick)
            return
        if s.get("manual"):
            if self.q or s["phase"]!="paused" or s.get("before")!="draft" or s.get("pending_review_change"):return
            action=s["action"]
            if action=="protect" and self.c.get("protect_first")=="private":return
            t=self.captain(nick)
            if not t and action in ("pick","ban") and self.opt.get("team_"+action):
                t=next((side for side,ids in self.teams.items() if self.names.get(norm(nick)) in ids),None)
            code,intent=draft_call(msg,action)
            if intent!="explicit":return
            if t!=s["turn"] or code not in self.legal():return
            s["log"].append([t,action,code])
            s["protected" if action=="protect" else "used"].append(code)
            s["step"]+=1
            self.record(["manual draft",t,action,code])
            if action=="pick":
                s.update(before="ready",key=code,resume_target=["ready",code],lineup={},scores={},incident=[])
            else:self.passive_next()
            return
        msg=msg.strip().lower()
        if msg=="!unpause":
            self.unpause(nick)
            return
        if msg in ("!ref","!timeout") and norm(nick) not in self.names:
            prior=self.pending_calls.get(norm(nick))
            context=self.timeout_context()
            if prior and prior[0]==msg and prior[2]==context and self.clock()-prior[1]<3:return
            if prior or len(self.pending_calls)<16:
                self.pending_calls[norm(nick)]=(msg,self.clock(),context)
                if not self.snapshot:
                    self.inspect("sync")
            return
        if msg=="!ref" and self.names.get(norm(nick)) in (self.active_players() if self.q else sum(self.teams.values(),[])):
            self.call_ref(nick)
            return
        if s.get("call"):
            return
        t=self.captain(nick)
        if not t and not self.q and (
            self.opt.get("team_timeout") if msg=="!timeout" else
            s["phase"]=="draft" and s.get("action") in ("pick","ban") and self.opt.get("team_"+s["action"])
        ):
            t=next((side for side,ids in self.teams.items() if self.names.get(norm(nick)) in ids),None)
        if self.q:
            uid=self.names.get(norm(nick))
            t=str(uid) if uid in self.active_players() else None
        if not t:
            return
        if s["makeup"] and t not in {str(uid) for uid in (self.targets() if hasattr(self,"targets") else [s["makeup"]["uid"]])}:
            return
        p=s["phase"]
        counts=s["counts"]
        if msg=="!timeout" and (p in ("draft","ready") or (p=="lobby" and self.q)):
            if not self.q and p=="ready" and s.get("key")=="TB" and self.opt.get("no_tb_timeout"):
                self.hint("TB | Timeouts disabled.")
                return
            if self.scheduled():
                self.hint("Timeouts do not extend check-in. Use !ref for assistance.")
                return
            if not self.q and p=="draft" and s["action"]=="protect" and self.c.get("protect_first")=="private":return
            if not self.q and s.get("deadline") and not self.remaining():
                self.call_ref("Timeout request at deadline · check IRC")
                return
            team=next((k for k,v in self.teams.items() if self.names.get(norm(nick)) in v),t) if not self.q else t
            token=f"{team}:{'entry' if p=='lobby' else len(s['results'])}"
            if s["makeup"]:token+=":makeup:"+str(s["makeup"]["index"])
            if counts.get(t,0)>=self.opt["pause_count"] or counts.get(token,0)>=self.opt["per_game"]:
                self.hint("Timeout unavailable.")
                return
            counts[t]=counts.get(t,0)+1
            counts[token]=counts.get(token,0)+1
            if self.q:
                s["break_owner"]=self.names[norm(nick)]
                self.pause(t,self.opt["pause_seconds"])
            else:
                queue=s.setdefault("extra_time",[])
                immediate=not (self.remaining() or queue or s.get("extra_active") or s.get("break_pending"))
                queue.append([t,self.opt["pause_seconds"],self.names[norm(nick)]])
                if immediate:
                    breaks.due(self)
                    return
                self.send(self.label(t)+(f" 的暂停已排队，当前计时结束后依次追加 {queue[-1][1]} 秒。" if self.c.get("lang")=="zh" else f" | Timeout queued. {queue[-1][1]}s will be added after the current timer."))
                if not s.get("deadline") and not s.get("break_issue"):self.expire()
            return
        if p=="paused":
            return
        if msg=="!rematch" and p=="settle" and t in s["incident"]:
            if self.allow_makeups or s["makeup"]:
                return
            key="rematch:"+t
            if counts.get(key,0)<self.opt["rematch_count"]:
                counts[key]=counts.get(key,0)+1
                self.replay("Technical rematch "+t)
            return
        if p=="choice":
            from autoref.match.messages import order_prompt
            if s.get("paired_order"):
                if t!=s["paired_order"] or msg not in ("pick first","ban second","ban first","pick second"):return
                pick=t if msg in ("pick first","ban second") else OTHER[t]
                s.pop("paired_order")
                s["first"]=dict(pick=pick,ban=OTHER[pick])
                self.advance()
                return
            if s.get("choose_right"):
                msg={"pick order":"pick","ban order":"ban","pick顺序":"pick","ban顺序":"ban","pick 顺序":"pick","ban 顺序":"ban"}.get(msg,msg)
                if t!=s["choose_right"] or msg not in ("pick","ban"): return
                s.pop("choose_right")
                s["deciders"]={msg:t,("ban" if msg=="pick" else "pick"):OTHER[t]}
                self.send(order_prompt(self.label(t),msg,self.c.get("lang")))
                return
            action=next((key for key in s["deciders"] if key not in s["first"]),None)
            if not action or s["deciders"][action]!=t: return
            if msg in ("first","second"): msg=action+" "+msg
            if msg not in (action+" first",action+" second"): return
            super().player(nick,msg)
            if s["phase"]=="choice":
                if not any(x.startswith("ban") for x in self.c["draft"].split()):
                    s["first"]["ban"]=s["deciders"]["ban"]
                    self.advance()
                else:
                    nxt=next(k for k in s["deciders"] if k not in s["first"])
                    self.send(order_prompt(self.label(s["deciders"][nxt]),nxt,self.c.get("lang")))
            return
        if p=="draft":
            if s.get("extra_time") or s.get("break_issue") or s.get("break_pending"):return
            if s.get("extra_active") and not self.in_draft_extension():return
        if p=="draft" and s["action"]=="protect" and self.c.get("protect_first")=="private":return
        if p=="draft" and t==s["turn"]:
            k,intent=draft_call(msg,s["action"])
            if not k:return
            options=self.legal()
            if k not in options:
                from autoref.match.messages import draft_rejection
                self.hint(draft_rejection(self,k,options))
                return
            if intent=="conflict":
                from autoref.match.messages import draft_conflict
                self.hint(draft_conflict(self,k))
                return
            if self.in_draft_extension():
                self.send("!mp aborttimer")
                for key in ("draft_extension","extra_active","break_end","break_owner"):
                    s.pop(key,None)
            self.commit_draft(k)
            return
        super().player(nick,msg)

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

    def team_timeout_options(self):
        s=self.s
        view=s.get("room_view",{})
        if self.q or not s.get("key") or s.get("tb_show"):return
        if s["phase"]=="paused":
            if s.get("before")!="ready" or not (s.get("call") or s.get("manual")):return
        elif s["phase"]!="ready" or s.get("ready_check") or self.remaining():return
        if any(s.get(k) for k in ("readonly","closed","closing","extra_active","extra_time","break_pending","break_issue","resume_requested","pending_review_change")):return
        if s.get("manual_start_until",0)>self.clock():return
        if view.get("status") in ("playing","starting","closed") or view.get("until",0)>self.clock():return
        if s["key"]=="TB" and self.opt["no_tb_timeout"]:return
        if not self.opt["pause_count"]:return
        counts=s["counts"]
        result=dict(key=s["key"],attempt=s.get("attempt",0),seconds=self.opt["pause_seconds"])
        for t in ("red","blue"):
            remaining=max(0,self.opt["pause_count"]-counts.get(t,0))
            used=counts.get(f"{t}:{len(s['results'])}",0)
            result[t]=dict(remaining=remaining,allowed=bool(remaining and used<self.opt["per_game"]))
        return result

    def team_timeout(self,t,source,manual_send=None):
        s=self.s
        options=self.team_timeout_options()
        check(t in ("red","blue") and options and options[t]["allowed"],"本队当前无法使用暂停 / Team timeout unavailable")
        check(not s.get("manual") or manual_send is not None,"Manual control")
        if s.get("manual"):
            s.pop("call",None)
            s.pop("ref_at",None)
            s["left"]=0
        elif s.get("call"):self.release()
        s.update(forced=False,ready_check=False)
        self.snapshot=self.deferred=None
        token=f"{t}:{len(s['results'])}"
        for k in (t,token):s["counts"][k]=s["counts"].get(k,0)+1
        s.setdefault("extra_time",[]).append([t,options["seconds"],"referee"])
        self.record(["team timeout",source,t,s["key"]])
        breaks.due(self,manual_send)

    def unready_teams(self,a):
        """Attribute faults by roster UID. None means no reliable ruling."""
        s=self.s
        rows=a["rows"]
        size=self.c["size"]
        key=s["key"]
        if self.differences(a) or len(rows)!=a.get("count",len(rows)):return None
        ids={v["uid"] for v in rows.values()}
        if len(ids)!=len(rows) or set(self.teams["red"]) & set(self.teams["blue"]):return None
        if s.get("replay_ids") and sorted(ids)!=s["replay_ids"]:return None
        fixed=self.c.get("ts",size)==size and all(len(t)==size for t in self.teams.values())
        owners={uid:t for t,team in self.teams.items() for uid in team}
        if not ids<=owners.keys():return None
        slots=[v.get("slot") for v in rows.values()]
        if len(set(slots))!=len(slots) or any(not isinstance(k,int) or not 1<=k<=16 for k in slots):return None
        faults=set()
        for t in ("red","blue"):
            group=[v for v in rows.values() if owners[v["uid"]]==t]
            if len(group)!=size:faults.add(t)
            lo=1 if t=="red" else size+1
            for v in group:
                if not v.get("ready") or v.get("missing"):faults.add(t)
                if self.c.get("team_mode")!=0:
                    if v.get("team") not in ("red","blue"):return None
                    if v["team"]!=t:faults.add(t)
                if fixed and not lo<=v["slot"]<lo+size:faults.add(t)
                if key.startswith(("FM","TB")) and self.invalid_mod(v,key):return None
            if key.startswith("FM") and self.opt["fm_quota"] and len(group)==size and not fm_valid(group,{**self.opt,"fm_size":size}):return None
        return faults

    def ready_expired(self,a,first):
        s=self.s
        if first and self.opt["auto_team_timeout"] and not self.opt["force"]:
            teams=self.unready_teams(a)
            if teams and len(teams)==1:
                team=teams.pop()
                options=self.team_timeout_options()
                if options and options[team]["allowed"] and s.get("timeout_attempt")!=s.get("attempt",0):
                    self.team_timeout(team,"auto")
                    return
        # This is a live check, not a referee hold. Keep listening for Ready.
        if not s.get("ready_issue"):self.record(["ready expired",s["key"]])
        rows=a["rows"]
        owners={uid:t for t,ids in self.teams.items() for uid in ids}
        size=self.c["size"]
        fixed=self.c.get("ts",size)==size and all(len(t)==size for t in self.teams.values())
        issues={}
        for t in ("red","blue"):
            count=sum(owners.get(v["uid"])==t for v in rows.values())
            if count!=size:issues[t]=f"{count}/{size}"
        for n,v in rows.items():
            t=owners.get(v["uid"])
            lo=1 if t=="red" else size+1
            if not t:kind="unknown"
            elif self.c.get("team_mode")!=0 and v.get("team")!=t:kind="colour"
            elif fixed and not lo<=(v.get("slot") or 0)<lo+size:kind="slot"
            elif v.get("missing"):kind="missing"
            elif not v.get("ready"):kind="unready"
            else:continue
            issues.setdefault(kind,[]).append(v.get("display",n))
        s["ready_issue"]=issues or {"check":True}
        if not s.get("check_error") and (diff:=self.differences(a)):
            s["check_error"]=" · ".join(diff)

    def in_draft_extension(self):
        s=self.s
        return (s.get("extra_active")==s.get("turn") and s.get("break_owner")=="referee"
                and s.get("draft_extension")==[s["step"],s["turn"],s["action"]])

    def extend_draft(self):
        s=self.s
        team=s["turn"]
        if team not in ("red","blue") or any(s.get(k) for k in
                ("manual","call","closed","closing","readonly","break_issue","break_pending","extra_time")):return
        if s["action"]=="protect" and self.c.get("protect_first")=="private":return
        mark=[s["step"],team,s["action"]]
        token=f"{team}:{len(s['results'])}"
        counts=s["counts"]
        if (s.get("draft_extension")==mark or counts.get(team,0)>=self.opt["pause_count"]
                or counts.get(token,0)>=self.opt["per_game"]):
            self.review("Draft expired")
            return
        s["draft_extension"]=mark
        for key in (team,token):counts[key]=counts.get(key,0)+1
        s.setdefault("extra_time",[]).append([team,self.opt["pause_seconds"],"referee"])
        self.record(["team timeout",s["action"],team,s["step"]])
        breaks.due(self)

    def expire(self):
        s=self.s
        p=s["phase"]
        self.arm(0)
        if p in ("draft","ready") and not self.q:
            s.pop("extra_active",None)
            s.pop("break_owner",None)
            s.pop("break_end",None)
            if breaks.due(self):return
        if p=="roll": self.auto_roll()
        elif self.q and p=="ready" and s["makeup"]:
            s["left"]=0
            self.send("Make-up time expired. Waiting for the referee. Nobody will be kicked.")
            self.call_ref("补图清场超时" if s["makeup_stage"]=="clear" else "补图选手未按时准备")
        elif self.q and p in ("ready","lobby"):
            self.qual_expiry()
        elif p=="paused":
            if getattr(self,"live",False) and s.get("timer_pending"):
                self.call_ref("Bancho timer unconfirmed")
            else: self.resume()
        elif p=="settle":
            self.finish()
        elif p=="aborting":
            self.review("Abort not confirmed")
        elif p=="starting":
            self.review("Start not confirmed")
        elif p=="ready" and s.get("ready_check"):
            s.pop("ready_check",None)
            self.snapshot=self.deferred=None
            s.update(ready_issue={"incomplete":True},forced=False)
        elif p in ("draft","ready"):
            if p=="ready":
                s["forced"]=self.opt["force"]
                s["ready_check"]=True
                # An in-flight query may describe the lineup before the deadline.
                if self.snapshot:self.snapshot["stale"]=True
                self.inspect("start")
                self.arm(15)
                return
            action=s["action"]
            mode=self.opt[action+"_expire"]
            if mode=="timeout":
                self.extend_draft()
            elif mode=="skip" and action!="pick":
                self.skip()
            elif mode=="random" and (options:=self.legal()):
                if any(s.get(flag) for flag in ("manual","call","closed","readonly","extra_time","break_issue")):return
                if action=="protect" and self.c.get("protect_first")=="private":return
                if not any(self.captain(n)==s["turn"] for n in self.names):
                    self.review("Captain unavailable")
                    return
                k=secrets.choice(options)
                self.record(["random",s["turn"],options,k])
                self.commit_draft(k,random_timeout=True)
            elif mode=="transfer" and not s.get("transferred"):
                from autoref.match.messages import draft_transfer
                previous=s["turn"]
                s.update(turn=OTHER[previous],transferred=True,warned=False)
                self.send(draft_transfer(self,previous))
                self.prompt()
            else:
                self.review("Draft expired")

    def tick(self):
        s=self.s
        if s.get("manual"):
            return False
        now=self.clock()
        if s["phase"]=="done":
            if not s.get("close_at") or now<s["close_at"]:return False
            if any(s.get(k) for k in ("closed","closing","call","readonly","queue")):return False
            if self.q and not s.get("close_ok"):return False
            if s.get("room_view",{}).get("status") in ("playing","starting"):return False
            s.pop("close_at")
            s.pop("show_offer",None)
            self.arm(0)
            s["closing"]=now+20
            self.send("!mp close")
            return True
        self.check_paused_ready()
        self.finish_watch.tick(self)
        if self.stop_requested is not None:
            if now-self.stop_requested>=12:
                self.stop_requested=None
                if self.q:self.call_ref("暂停结束未确认 / Unpause unconfirmed")
                else:breaks.fail(self)
            return False
        if not self.q and s.get("break_pending"):
            if now-s["break_pending"][2]>15 and not self.waiting:breaks.fail(self)
            return False
        if not self.q and s.get("break_issue"):return False
        if not self.q and s["phase"]=="ready" and self.snapshot and self.snapshot.get("purpose")=="start" and now-self.last_query>=8 and not self.waiting:
            s["check_error"]="未收到完整的房间信息，正在重试 / Incomplete room data, retrying"
            self.snapshot=None
            if s.get("ready_check") and not self.remaining():
                self.expire()
                return True
            self.inspect("start")
            return False
        if self.force_until:
            if now>=self.force_until:
                self.cancel_short("核对超时，请重新确认 / Check timed out")
            else:
                if self.deferred=="short" and not self.snapshot:self.inspect("short")
                return False
        if s.get("deadline") and now>=s["deadline"] and (not self.waiting or s["phase"] in ("settle","paused","aborting")):
            self.expire()
            return True
        if self.preview or self.waiting:
            return False
        if not self.q and s.get("extra_active"):return False
        if s["phase"] in ("lobby","ready","draft","choice","roll") and self.deferred:
            if (self.deferred=="start" and s["phase"]!="ready") or (self.deferred=="begin" and s["phase"]!="lobby"): self.deferred=None
            else: self.inspect(self.deferred)
            return False
        if self.opt["reminder"] and now-self.notice>=self.opt["reminder"] and s["phase"] in ("ready","draft"):
            self.notice=now
            self.send(("Need a break? Type !timeout. " if self.opt["pause_count"] and s["phase"]!="lobby" else "")+"Use !ref for referee help.")
        if self.scheduled():
            if self.s.get("seat_cmd") and now<self.plan["start"] and now>=self.poll_at:
                self.inspect("sync")
                self.poll_at=now+90
            self.poll_schedule()
            return False
        if now>=self.poll_at:
            self.poll_at=float("inf") if self.preparing() or s.get("ready_issue") else now+90
            if s["phase"]=="lobby" and self.opt["auto_begin"]:
                self.inspect("begin")
            elif s["phase"]=="ready":
                self.inspect("start")
            elif s["phase"] in ("roll","choice","draft","lobby"):
                self.inspect("sync")
        return False

    def match_lineup(self,a,key):
        s=self.s
        rows={n:dict(v) for n,v in a["rows"].items()}
        if len(rows)!=2*self.c["size"] or len({v["uid"] for v in rows.values()})!=len(rows):return None
        for v in rows.values():
            side=next((t for t,ids in self.teams.items() if v["uid"] in ids),None)
            if self.c.get("team_mode")==0:v["team"]=side
            if not side or v["team"]!=side or v.get("missing"):return None
            if key.startswith(("FM","TB")) and self.invalid_mod(v,key):return None
        for team in self.teams:
            group=[v for v in rows.values() if v["team"]==team]
            if len(group)!=self.c["size"]:return None
            if key.startswith("FM") and self.opt["fm_quota"] and not fm_valid(group,{**self.opt,"fm_size":self.c["size"]}):return None
        if s.get("replay_ids") and sorted(v["uid"] for v in rows.values())!=s["replay_ids"]:return None
        return rows

    def check_paused_ready(self):
        s=self.s
        if not getattr(self,"pause_ready_pending",False):return
        if s.get("manual") or s.get("call") or self.stop_requested is not None:return
        if not breaks.auto_timer_valid(self,breaks.player_timer(self)):return
        if self.snapshot or (self.last_query and self.clock()-self.last_query<3):return
        self.pause_ready_pending=False
        self.inspect("start")

    def paused_ready_notice(self,a):
        s=self.s
        key=s.get("key")
        if getattr(self,"pause_notified",False) or not key or self.stop_requested is not None:return
        if not breaks.auto_timer_valid(self,breaks.player_timer(self)):return
        rows=a["rows"]
        if not rows or any(not v.get("ready") or v.get("missing") for v in rows.values()):return
        if self.differences(a,key):return
        if self.q:
            if s.get("before")!="ready" or not self.eligible(rows,False):return
            if s.get("makeup") and s.get("makeup_stage")=="clear":return
            if key.startswith(("FM","TB")) and any(self.invalid_mod(v,key) for v in rows.values()):return
        else:
            if not self.match_lineup(a,key):return
            size=self.c["size"]
            if self.c.get("ts",size)==size and all(len(t)==size for t in self.teams.values()):
                for v in rows.values():
                    lo=1 if v["uid"] in self.teams["red"] else size+1
                    if not lo<=(v.get("slot") or 0)<lo+size:return
        self.pause_ready_pending=False
        self.pause_notified=True
        self.pause_ready_valid=True
        queued=bool(s.get("extra_time"))
        ref_only=s.get("break_owner")=="referee"
        if self.c.get("lang")=="zh":
            msg="全员已准备，当前仍在暂停中。暂停发起者或裁判可输入 !unpause 提前结束本次暂停。"
            msg+="还有暂停在排队，全部结束后将自动开赛。" if queued else "否则将在倒计时结束后自动开赛。"
        else:
            msg="All players are ready. The player who called the timeout or a referee can type !unpause to end it early. "
            msg+="Play will start after all queued timeouts end." if queued else "Otherwise, play will start when the timer ends."
        if ref_only:
            msg=msg.replace("暂停发起者或裁判","裁判").replace("The player who called the timeout or a referee","A referee")
        if self.q:self.tell(None,msg,"paused_ready")
        else:
            self.paused_ready_text=msg
            self.send(msg)

    def follow_start(self):
        """Bind a server-confirmed start only to a complete, current room snapshot."""
        s=self.s
        a=getattr(self,"last_check",None)
        if self.q or not a or self.snapshot or self.clock()-a["time"]>90:return False
        phase=s.get("before") if s["phase"]=="paused" else s["phase"]
        if phase not in ("draft","ready") or s.get("pending_review_change"):return False
        key=s.get("room_view",{}).get("code")
        if not key or key not in self.pool or self.differences(a,key):return False
        if phase=="ready" and key!=s.get("key"):return False
        if phase=="draft" and (s.get("action")!="pick" or key not in self.legal()):return False
        rows=self.match_lineup(a,key)
        if not rows:return False
        if phase=="draft":
            s["log"].append([s["turn"],"pick",key])
            s["used"].append(key)
            s["step"]+=1
        for name in ("resume_target","reload_map","check_error","score_times","score_left","score_grace"):s.pop(name,None)
        s.update(phase="starting",key=key,lineup=rows,scores={},incident=[],started=self.clock(),reason="",ready_check=False)
        self.last_check=None
        self.record(["confirmed room start",key])
        self.arm(0)
        return True

    def warn_missing_nf(self,a):
        s=self.s
        if not (s.get("key","").startswith("FM") and self.c["no_fail"] and
                a.get("mods")=={"Freemod"} and a.get("id")==self.pool[s["key"]]):return False
        missing=[v.get("display",name) for name,v in a["rows"].items()
                 if not re.search(r"\b(?:nofail|nf)\b",v.get("metadata",""),re.I)]
        if not missing:
            self.nf_notice=None
            return False
        who=", ".join(sorted(missing))
        nf="请开启 NF。" if self.c.get("lang")=="zh" else "Please enable NF."
        problem=f"{who} | {nf}"
        s["block" if self.q else "check_error"]=problem
        notice=(s.get("attempt"),s["key"],who)
        if getattr(self,"nf_notice",None)!=notice:
            self.nf_notice=notice
            if self.q and hasattr(self,"tell"):
                for name in missing:self.tell(name.replace(" ","_"),"FM | "+nf,"notice")
            else:self.send(problem)
        return True

    def invalid_mod(self,v,key=None):
        if self.is_tb_show(key or self.s.get("key")):return None
        meta=re.sub(r"\b(sudden\s+death|double\s+time|half\s+time|spun\s+out|touch\s+device|target\s+practice|fade\s+in)\b",
                    lambda m:"".join(m[0].split()),v.get("metadata","").lower())
        tokens=set(re.findall(r"[a-z]+[0-9]*",meta))
        invalid=tokens-set("team blue red host nofail nf hidden hd hardrock hr easy ez ezhd hdez hdhr none".split())
        if invalid:return "/".join(sorted(invalid))
        if v.get("ez") and (not self.opt["allow_ez"] or tokens & {"hr","hardrock","hdhr"}):return "EZ"

    def repair_room_mods(self,a):
        s=self.s
        key=s.get("key")
        if (a.get("purpose")!="start" or s["phase"]!="ready" or key not in self.pool
                or a.get("stale") or a.get("id")!=self.pool[key] or not a.get("mode")
                or len(a["rows"])!=a.get("count") or not a["rows"]
                or s.get("room_view",{}).get("status") in ("starting","playing")
                or any(s.get(k) for k in ("manual","call","closed","closing","readonly",
                                          "extra_active","break_pending","break_issue","start_sent"))):
            return False
        # Only room-level differences are repairable. Never reset individual FM choices.
        errors=self.differences(a,key)
        if not errors or not all(e.startswith("Mods · ") for e in errors):return False
        attempt=(key,s.get("attempt",0))
        if getattr(self,"mod_repair",None)==attempt:return False
        self.mod_repair=attempt
        self.last_check=None
        s["forced"]=False
        self.send("!mp mods "+(" ".join(self.mods(key)) or "None"))
        self.poll_at=max(self.clock()+1.5,self.last_query+3)
        self.record(["room mods corrected",key,sorted(a.get("mods",())),self.mods(key)])
        return True

    def verify(self,a):
        if not self.q and a.get("stale"):
            self.poll_at=self.clock()+1.5
            self.last_check=None
            return
        if not self.q:self.last_check={**a,"time":self.clock()}
        if self.s.get("manual"):
            if not self.q:
                for name,v in a["rows"].items():self.names[name]=v["uid"]
            self.s["slots"]=[dict(uid=v["uid"],name=v.get("display",name),team=v.get("team"),slot=v.get("slot"),ready=v.get("ready")) for name,v in a["rows"].items()]
            return
        s=self.s
        if a["purpose"]=="start" and ((self.q and s["phase"]=="paused") or
                (not self.q and s["phase"]=="ready" and s.get("extra_active"))):
            s["slots"]=[dict(uid=v["uid"],name=v.get("display",n),slot=v.get("slot"),team=v.get("team"),ready=v.get("ready"),missing=v.get("missing",False)) for n,v in a["rows"].items()]
            self.paused_ready_notice(a)
            return
        if self.repair_room_mods(a):return
        checking=not self.q and s["phase"]=="ready" and a["purpose"]=="start"
        if checking:s.pop("check_error",None)
        self._verify(a)
        if not checking:return
        if s["phase"]=="starting":
            s.pop("ready_issue",None)
            s.pop("ready_check",None)
            self.check_backoff=0
            return
        if s["phase"]!="ready" or s.get("call"):return
        first=s.pop("ready_check",False)
        if first or s.get("ready_issue"):
            if first:self.arm(0)
            s["forced"]=False
            self.ready_expired(a,first)
        if s.get("check_error"):
            s["forced"]=False
            self.check_backoff=min(3,getattr(self,"check_backoff",0)+1)
            self.poll_at=self.clock()+[0,12,30,90][self.check_backoff]
        else:self.check_backoff=0

    def _verify(self,a):
        s=self.s
        rows=a["rows"]
        s["slots"]=[dict(uid=v["uid"],name=v.get("display",name),team=v.get("team"),slot=v.get("slot"),ready=v.get("ready"),missing=v.get("missing",False)) for name,v in rows.items()]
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
        if self.q:
            for job in s["queue"]:
                old=job["uid"]
                if isinstance(old,str) and norm(old) in bound:
                    uid=bound[norm(old)]
                    job["uid"]=uid
                    pending=s["results"][job["index"]]["pending"]
                    if old in pending:pending[pending.index(old)]=uid
                    if s["makeup"] and s["makeup"]["uid"]==old:s["makeup"]["uid"]=uid
        self.admit_walkins(rows)
        self.register_arrivals(rows)
        known=set(self.active_players()) if self.q else set(sum(self.teams.values(),[]))
        aliases=s["aliases"]
        for n,v in rows.items():
            aliases.pop(n,None)
            if v["uid"] in known:
                aliases[n]=v["uid"]
                self.display[str(v["uid"])]=v.get("display") or n
        self.names=aliases.copy()
        pending,self.pending_calls=self.pending_calls,{}
        for name,(cmd,ts,context) in pending.items():
            if name in rows and name in aliases and self.clock()-ts<=25 and (cmd=="!ref" or self.timeout_context()==context):
                self.player(name,cmd)
        if s.get("manual") or s.get("call") or s["phase"]=="paused":
            return
        ids={v["uid"] for v in rows.values()}
        if self.q and a["purpose"]=="arrival" and s["phase"]=="settle" and s["scores"].keys()==s["lineup"].keys() and not s["incident"]:
            self.finish()
            return
        if self.force_until and a["purpose"]!="short":return
        if a["purpose"]=="short":
            if not self.force_until or self.clock()>self.force_until or s["phase"] not in ("lobby","ready") or s.get("makeup"):
                self.cancel_short("请重新确认开赛 / Confirm start again")
                return
            if not ids or len(ids)!=len(rows) or len(ids)>16:
                self.cancel_short("房间无人或人数异常 / Empty or invalid lineup")
                return
            if not ids<=known or ids.intersection(s.get("absent",[])):
                self.cancel_short("请核对名单外或已记缺席的选手 / Check unlisted or absent players")
                return
            if s["phase"]=="lobby":
                self.force_ids=ids
                self.begin()
                self.inspect("short")
                return
            if self.force_ids is not None and ids!=self.force_ids:
                self.cancel_short("上场人员已变化，请重新确认 / Lineup changed")
                return
            self.cancel_short()
            if any(v.get("missing") for v in rows.values()):
                self.cancel_short("有选手缺图 / A player is missing the map")
                return
            a={**a,"purpose":"start","short_start":True}
            self.record(["short start",sorted(ids),s["key"]])
        # Judge the original deadline snapshot before moving anyone or changing colours.
        if (not self.q and s["phase"]=="ready" and s.get("ready_check") and a["purpose"]=="start"
                and self.opt["auto_team_timeout"] and not self.opt["force"] and self.unready_teams(a)!=set()):
            return
        if not self.q and not self.preview and s["phase"] in ("lobby","draft","roll","choice","ready") and self.seat(rows):
            return
        if a["purpose"]=="begin":
            if hasattr(self,"eligible") and not self.eligible(rows,False) and not self.scheduled():return
            if self.scheduled():
                self.attendance(rows)
                return
            if self.q:
                if not hasattr(self,"eligible") and (not s.get("qual_min",self.c["size"])<=len(ids)<=16 or not ids<=known):
                    return
            elif any(team[0] not in ids or (self.c.get("invite")!="captains" and len(ids.intersection(team))<self.c["size"]) for team in self.teams.values()):
                return
            self.begin()
            return
        if not self.q and (s.get("extra_time") or s.get("extra_active") or s.get("break_issue")):return
        if a["purpose"]!="start" or s["phase"]!="ready":
            return
        if s["makeup"] and not self.check_solo(rows):
            return
        if self.q and not ids<=known:
            self.send("An absent player is in the room. Please contact the referee.")
            return
        if self.preparing():
            size=self.c["size"]
            if len(ids)!=2*size or len(rows)!=len(ids):return
            for t,roster in self.teams.items():
                members=[v for v in rows.values() if v["uid"] in roster]
                if len(members)!=size:return
                if self.c.get("team_mode")!=0 and any(v["team"]!=t for v in members):return
            if s.get("replay_ids") and sorted(ids)!=s["replay_ids"]:return
        if not self.q:
            fixes=[]
            for v in rows.values():
                side=next((t for t,l in self.teams.items() if v["uid"] in l),None)
                if self.c.get("team_mode")==0:v["team"]=side
                if side and v["team"]!=side:fixes.append(f"!mp team #{v['uid']} {side}")
            if fixes:
                if fixes!=s.get("colour_fix"):
                    s["colour_fix"]=fixes
                    for cmd in fixes:self.send(cmd)
                    self.poll_at=self.clock()+1
                return
            s.pop("colour_fix",None)
            if len(ids)!=len(rows) or not ids<=known or any(len(ids.intersection(t))!=self.c["size"] for t in self.teams.values()):return
        if s.get("replay_ids") and len(ids)==len(s["replay_ids"]) and sorted(ids)!=s["replay_ids"]:
            self.call_ref("重赛阵容变化，请核对 / Replay roster changed")
            return
        if self.warn_missing_nf(a):return
        if s["key"][:2] in ("TB","FM"):
            for name,v in rows.items():
                reason=self.invalid_mod(v)
                if reason:
                    who=v.get("display",name)
                    if not self.q:s["check_error"]=f"{who} · {reason} "+("不允许使用" if self.c.get("lang")=="zh" else "not allowed")
                    notice=(s.get("attempt"),name,reason)
                    if getattr(self,"mod_notice",None)!=notice:
                        self.mod_notice=notice
                        from autoref.match.messages import mod_warning
                        warning=mod_warning(who,reason,self.c.get("lang"))
                        if self.q and hasattr(self,"tell"):self.tell(name,warning,"notice")
                        else:self.send(warning)
                    return
            if self.opt["fm_quota"] and s["key"].startswith("FM"):
                for side in self.teams:
                    members=[v for v in rows.values() if v["team"]==side]
                    if not fm_valid(members,{**self.opt,"fm_size":self.c["size"]}):
                        need="HD/EZ" if self.opt.get("ez_as_hd") and self.opt["allow_ez"] else "HD"
                        hr="HR/HDHR" if self.opt.get("combo_as_hr",True) else "HR"
                        count=self.opt.get("fm_min",2)
                        requirement=(f"{count} Mod · "+need+" + "+hr) if self.c["size"]>1 else "1 Mod"
                        problem=self.label(side)+" needs "+requirement+". Please change mods."
                        if self.c.get("lang")=="zh":
                            quota=f"至少需要 {count} 个 Mod 位，其中须有 {need} 和 {hr}" if self.c["size"]>1 else "至少需要开启一种 Mod"
                            problem=f"{self.label(side)} | {quota}，请更换 Mod。"
                        if not self.q:s["check_error"]=problem
                        if getattr(self,"mod_notice",None)!=problem:self.send(problem)
                        self.mod_notice=problem
                        return
        self.mod_notice=None
        if not self.q and not s.get("forced") and any(not v.get("ready") for v in rows.values()):return
        if s.get("forced") or a.get("short_start"):
            for v in rows.values():
                if v.get("missing"):
                    return
                v["ready"]=True
        super().verify(a)
        self.names=aliases.copy()
        if a.get("short_start") and s["phase"]!="starting":
            self.cancel_short("开赛检查未通过，请核对谱面、Mod 和计分模式 / Check map, mods and score mode")
        if s["phase"]=="starting":
            self.queue_arrivals()
            self.arm(25)

    def system(self,msg):
        s=self.s
        p=s["phase"]
        if msg.rstrip("!.") in ("The match has finished","Aborted the match"):self.finish_watch.clear(self)
        score_guard.observe(self,msg)
        if breaks.observe_break(self,msg):return
        changed=re.search(r"joined in slot|left the game|changed to|moved to slot|Changed (?:match )?mods|Changed beatmap|Beatmap changed|Changed match settings| is (?:not )?ready[.!]?$",msg,re.I)
        invalidated=START_INVALIDATED.search(msg)
        if invalidated:self.pause_ready_valid=False
        if changed or invalidated:
            self.last_check=None
            if not self.q and self.snapshot and self.snapshot.get("open"):
                self.snapshot["stale"]=True
        if not self.q and msg.startswith("Room name:") and self.snapshot and self.snapshot.get("open"):
            # A new settings response must not reuse partial slots or mods.
            self.snapshot=dict(purpose=self.snapshot["purpose"],rows={},mods=set())
        if s.get("manual"):
            self.settings(msg)
            if p=="aborting" and msg.rstrip(".!")=="Aborted the match" and s.get("abort_key"):
                key=s.pop("abort_key")
                s["counts"][key]=s["counts"].get(key,0)+1
            if not self.q and p=="playing" and (left:=re.fullmatch(r"(.+) left the game\.?",msg)):
                name=norm(left[1])
                if name in s["lineup"] and name not in s["scores"]:
                    uid=s["lineup"][name]["uid"]
                    side=next((team for team,ids in self.teams.items() if uid in ids),None)
                    if side and side not in s["incident"]:s["incident"].append(side)
                    self.record(["manual disconnect",uid])
            if msg=="The match has started!" and p=="starting":
                s.update(phase="playing",started=self.clock())
            elif p in ("playing","aborting") or (p=="paused" and s.get("before")=="settle"):
                m=re.fullmatch(r"(.+) finished playing \(Score: ([\d,]+), (?:PASSED|FAILED)\)\.",msg)
                if m and norm(m[1]) in s.get("lineup",{}):
                    score=int(m[2].replace(",",""))
                    if s["scores"].setdefault(norm(m[1]),score)!=score and not self.q:
                        s.update(pending_review_change=True,reason="成绩冲突，请核对 / Conflicting scores")
                    elif p=="paused":self.passive_result()
                elif m and not self.q:
                    s.update(pending_review_change=True,reason="收到阵容外选手的成绩，请核对 / Unexpected player score")
                elif msg=="The match has finished!":
                    s.update(phase="paused",before="settle",left=max(1,self.opt["settle_seconds"]),paused_by="ref")
                    self.passive_result()
                elif msg=="Aborted the match":
                    s.update(phase="paused",before="ready",left=0,paused_by="ref")
            elif p=="starting" and msg in ("Aborted the match","Aborted the match start timer"):
                s.update(phase="paused",before="ready",left=0,paused_by="ref")
            return
        if (not self.q and p=="ready" and not s.get("call")
                and msg.rstrip(".!")=="All players are ready" and self.snapshot and self.snapshot.get("open")):
            # The in-flight slot list predates Ready. Consume it, then query again.
            self.snapshot["stale"]=True
            self.deferred="start"
            self.last_check=None
            return
        if msg.rstrip("!.")=="All players are ready" and (
                (self.q and p=="paused" and s.get("before")=="ready" and s.get("break_owner") is not None)
                or (not self.q and p=="ready" and s.get("extra_active"))):
            if not getattr(self,"pause_notified",False):
                self.pause_ready_pending=True
                self.check_paused_ready()
            return
        if p=="paused" and s.get("timer_pending") and msg.startswith(("Invalid timer","Invalid syntax","The timer could not","Failed to start the timer")):
            self.call_ref("Bancho timer failed")
            return
        if self.q and not s["makeup"] and p in ("starting","playing","settle") and " joined in slot " in msg and not s.get("call"):
            if not self.snapshot:self.inspect("arrival")
            return
        if self.makeup_event(msg):
            return
        if p in ("lobby","ready","roll","choice","draft") and re.search(r"joined in slot|left the game|changed to|moved to slot",msg,re.I):
            if self.snapshot:self.snapshot["stale"]=True
            slots=s.get("slots",[])
            unknown=any(not v.get("uid") for v in slots)
            fixed=not self.q and self.c.get("ts",self.c["size"])==self.c["size"]
            # A known substitute leaving is not evidence that a start is possible.
            if p=="lobby" or s.get("makeup") or unknown or fixed or self.q and "joined in slot" in msg:
                self.poll_at=self.clock()+(0.75 if self.q and "joined in slot" in msg else 2)
                self.schedule_poll=self.poll_at
            elif p=="ready" and len(slots)==2*self.c["size"] and all(v.get("ready") for v in slots):
                self.poll_at=self.clock()+1.5
        if p=="paused" and s.get("deadline") and msg.startswith(("Countdown ends in","Countdown started")) and s.get("timer_sent"):
            s["timer_pending"]=False
        if msg.startswith("Countdown finished"):
            if p=="paused" and s.get("deadline") and self.remaining()<=2 and (not getattr(self,"live",False) or s.get("timer_sent")): self.resume()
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
                limit=min(limit,length*self.opt["percentage"]/100) if limit else length*self.opt["percentage"]/100
            self.record(["disconnect",uid,elapsed,limit])
            key="abort:"+t
            if not self.q and not s.get("manual") and not s.get("call") and limit>0 and 0<=elapsed<=limit and self.opt["auto_abort"] and s["counts"].get(key,0)<self.opt["abort_count"]:
                s.update(phase="aborting",abort_key=key,abort_info=[s["lineup"][n].get("display") or m[1],limit])
                self.send("!mp abort")
                self.arm(15)
            else:
                if t not in s["incident"]:s["incident"].append(t)
                if not self.q and not s.get("call"):
                    zh=self.c.get("lang")=="zh"
                    window=[]
                    if self.opt["abort_seconds"]:
                        window.append(f"前 {self.opt['abort_seconds']} 秒" if zh else f"first {self.opt['abort_seconds']}s")
                    if self.opt["percentage"]:
                        window.append(f"掉血时长的前 {self.opt['percentage']}%" if zh else f"first {self.opt['percentage']}% of hit length")
                    rule=(" 或 ".join(window)+"（取较早者）" if zh else " or ".join(window)+" (whichever comes first)") if len(window)>1 else "".join(window)
                    used=s["counts"].get(key,0)
                    cap=self.opt["abort_count"]
                    reason=""
                    if self.opt["auto_abort"] and used>=cap:
                        reason=f"{rule}自动 abort 次数已用尽（{used}/{cap}）。" if zh else f"Auto-abort limit reached ({used}/{cap}, {rule}). "
                    elif self.opt["auto_abort"]:
                        reason=(f"已超过{rule}。" if zh else f"Outside the {rule}. ") if limit>0 and elapsed>limit else ("无法核实掉线时间。" if zh else "Timing unverified. ")
                    who=s["lineup"][n].get("display") or m[1]
                    detail=f"{self.label(t)} · {who} · {s['key']} · {elapsed:.1f}s · "+reason+("未自动 abort，请裁判决定是否中止本局。" if zh else "No automatic abort. Please decide whether to abort.")
                    s["dc_detail"]=detail
                    if self.opt.get("notify_dc") or used>=cap:self.call_ref(detail)
            return
        if p=="aborting" and msg.rstrip(".!")=="Aborted the match":
            key=s["abort_key"]
            s["counts"][key]=s["counts"].get(key,0)+1
            if s.get("manual") or s.get("call"):
                self.review("Abort confirmed. Replay after review.")
            else:
                info=s.pop("abort_info",None)
                if info:
                    who,limit=info
                    k=s["key"]
                    self.record(["abort confirmed",who,limit,k])
                    self.send(f"选手 {who} 在开局 {limit:g} 秒内掉线，本局已中止，将重新进行 {k}。" if self.c.get("lang")=="zh" else f"{who} disconnected within {limit:g}s. Aborted. Replay: {k}.")
                    self.select(k)
                else:
                    self.replay("Abort confirmed")
            return
        if p=="playing" and msg=="The match has finished!":
            s["phase"]="settle"
            self.arm(self.opt["settle_seconds"])
            if s.get("manual") or s.get("call"):
                self.pause("ref",0)
                s["left"]=max(s["left"],1)
            elif self.q and self.snapshot and self.snapshot["purpose"]=="arrival":
                self.arm(max(5,self.opt["settle_seconds"]))
            elif not self.opt["settle_seconds"] or (s["lineup"] and s["lineup"].keys()==s["scores"].keys() and not s["incident"]):
                self.finish()
            elif s["incident"] and not self.allow_makeups and not s["makeup"]:
                self.send(f"DC: !rematch within {self.opt['settle_seconds']}s")
            return
        if (p=="settle" or (p=="paused" and s.get("before")=="settle")) and (m:=re.fullmatch(r"(.+) finished playing \(Score: ([\d,]+), (?:PASSED|FAILED)\)\.",msg)):
            n=norm(m[1])
            if n not in s["lineup"] and not self.q:
                self.review("收到阵容外选手的成绩，请核对 / Unexpected player score")
                return
            if n in s["lineup"]:
                raw=int(m[2].replace(",",""))
                if s["scores"].get(n,raw)!=raw:
                    self.arm(0)
                    self.review("Conflicting scores · verify MP")
                    return
                s["scores"].setdefault(n,raw)
                if p=="settle" and s["scores"].keys()==s["lineup"].keys() and not s["incident"]: self.finish()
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
        if self.s.get("tb_show") and self.s["phase"]=="done":return
        if score_guard.hold(self):return
        if self.s.get("makeup"):
            self.finish_makeup()
            return
        if self.q and self.s.get("removed"):
            s=self.s
            active=set(self.active_players())
            for name,v in list(s["lineup"].items()):
                if v["uid"] not in active and name not in s["scores"]:
                    del s["lineup"][name]
        if self.enqueue_missing():
            return
        super().finish()
        if not self.q and self.s["phase"]=="review":
            self.arm(0)
            self.alert(self.s["reason"])
        if self.q and self.s["phase"]=="review" and self.s["reason"]=="Missing scores":
            self.call_ref("缺少成绩，需人工确认是否补图")
        if self.s["phase"]=="review" and self.s["reason"]=="Tie":
            self.replay("Tie")

    def label(self,t):
        return self.c.get("labels",{}).get(t,side(t))

    def announce_scores(self,totals,details):
        from decimal import Decimal
        zh=self.c.get("lang")=="zh"
        winner=self.label(max(("red","blue"),key=totals.get))
        if totals["red"]==totals["blue"]:
            result="本图平局" if zh else "Map tied"
        else:
            result=f"本图 {winner} 获胜" if zh else f"Map Won by {winner}"
        scores=", ".join(f"{self.label(t)}: {totals[t]}" for t in ("red","blue"))
        heading="得分" if zh else "Scores"
        self.send(f"{result} | {heading} - {scores}")
        for side in ("red","blue"):
            items=[]
            for row in details:
                factor=Decimal(row["factor"])
                if row["team"]!=side or factor==1:continue
                items.append(f"{row['name']} {row['raw']:,} × {factor.normalize():f} = {row['value']:,}")
            if items:self.send(self.label(side)+" | "+" · ".join(items))

    def board(self):
        r,b=self.label("red"),self.label("blue")
        w=self.s["wins"]
        return f"{r} | {w['red']} - {w['blue']} | {b}"

    def victory(self,w,ff=False):
        zh=self.c.get("lang")=="zh"
        winner=self.label(w)
        if self.s.pop("published_final",None)!=self.board():self.send(self.board())
        if ff:
            self.send(f"{winner} 默认获胜。" if zh else f"{winner} wins by default.")
        else:
            self.send(f"恭喜 {winner} 赢得本场比赛！" if zh else f"{winner} IS THE WINNER!")
        self.send("比赛结束，感谢双方参赛！" if zh else "The match has concluded. Thanks for playing!")
        self.start_close(not ff and self.opt.get("allow_tb_show") is True and "TB" in self.pool)

    def start_close(self,offer=False):
        s=self.s
        if s["phase"]!="done" or any(s.get(k) for k in ("closed","closing","manual","readonly","call","close_at")):return
        if self.q and (s.get("queue") or not s.get("close_ok")):return
        zh=self.c.get("lang")=="zh"
        s.update(show_offer=offer,show_votes=[],close_at=self.clock()+60)
        if offer:
            self.send("想加打一张 TB 吗？请双方在 60 秒内输入 !tb。" if zh else "Want to play the Tie Breaker map for fun? Both teams have 60s to type !tb.")
        else:
            text="房间将在 60 秒后关闭。" if zh else "Room closes in 60s."
            if self.q:self.tell(None,("资格赛结束，感谢各位参赛！" if zh else "Qualifiers complete. Thanks for playing! ")+text)
            else:self.send(text)
        self.arm(60)
        self.send("!mp timer 60")

    def vote_show(self,nick):
        s=self.s
        if not s.get("show_offer") or self.clock()>=s.get("close_at",0):return
        if any(s.get(k) for k in ("manual","closed","closing","call","readonly")):return
        if s.get("room_view",{}).get("status") in ("starting","playing"):return
        uid=self.names.get(norm(nick))
        side=next((t for t in ("red","blue") if uid in self.teams[t]),None)
        if not side or side in s["show_votes"]:return
        s["show_votes"].append(side)
        for team in ("red","blue"):
            status="Yes" if team in s["show_votes"] else "Waiting"
            if self.c.get("lang")=="zh":
                status="已同意" if team in s["show_votes"] else "等待确认"
                self.send(f"TB 表演赛 | {self.label(team)} · {status}")
            else:
                self.send(f"TB Show | {self.label(team)} · {status}")
        if len(s["show_votes"])==2:
            s.pop("close_at")
            s.update(show_offer=False,tb_show=True)
            self.send("!mp aborttimer")
            self.select("TB")

    def end_show(self,totals,players):
        s=self.s
        s.update(show_result=dict(totals=totals,players=players),phase="done",lineup={},scores={})
        self.arm(0)
        if not s.get("manual"):
            self.announce_scores(totals,players)
            self.start_close()

    def announce(self,tb=False,options=None):
        s=self.s
        zh=self.c.get("lang")=="zh"
        rolls=s.get("rolls",{})
        if not tb and not s["log"] and s["action"]=="ban" and all(t in rolls for t in ("red","blue")):
            self.send(("，" if zh else ", ").join(
                f"{self.label(t)} 掷出 {rolls[t]} 点" if zh else f"{self.label(t)}'s roll: {rolls[t]}"
                for t in ("red","blue")))
        else:
            self.send(self.board()+f" // BO{self.c['bo']}")
        if tb:
            self.send("进入 TB！" if zh else "We're going to Tiebreaker!")
            return
        for line in self.turn_lines(self.legal() if options is None else options):
            self.send(line)

    def turn_lines(self,options):
        from autoref.match.messages import available_maps
        yield from available_maps(self,options)
        name,action=self.label(self.s["turn"]),self.s["action"].title()
        yield f"等待 {name} 的 {action}…" if self.c.get("lang")=="zh" else f"Waiting for {name}'s {action}..."

    def preparing(self):
        s=self.s
        return not self.q and s["phase"]=="ready" and not s.get("ready_check") and self.remaining()>0

    def seat(self,rows):
        n=self.c["size"]
        if self.c.get("ts",n)!=n or not all(len(v)==n for v in self.teams.values()): return False
        if not rows or not all("slot" in v for v in rows.values()): return False
        owners={uid:t for t,team in self.teams.items() for uid in team}
        pos={v["uid"]:v["slot"] for v in rows.values()}
        targets={"red":range(1,n+1),"blue":range(n+1,2*n+1)}
        moves=[]
        capacity=16
        while True:
            bad=[uid for uid,slot in pos.items() if uid in owners and slot not in targets[owners[uid]]]
            if not bad: break
            move=next(((u,k) for u in bad for k in targets[owners[u]] if k not in pos.values()),None)
            if move is None:
                if any(uid not in owners for uid in pos) or n==8 or len(moves)>n*4:
                    if self.s["phase"]!="ready":self.call_ref("需要空位换位")
                    return True
                free=next(k for k in range(1,capacity+1) if k not in pos.values())
                move=(bad[0],free)
            uid,k=move
            pos[uid]=k
            moves.append(f"!mp move #{uid} {k}")
        if self.c.get("team_mode",2)==2:
            for v in rows.values():
                uid=v["uid"]
                if uid in owners and v.get("team")!=owners[uid]:
                    moves.append(f"!mp team #{uid} {owners[uid]}")
        if not moves:
            self.s.pop("seat_cmd",None)
            return False
        if moves==self.s.get("seat_cmd"):
            if self.s["phase"]!="ready":self.call_ref("换位未生效，请检查房间")
            return True
        self.s["seat_cmd"]=moves
        for m in moves: self.send(m)
        self.poll_at=self.schedule_poll=self.clock()+1
        return True
