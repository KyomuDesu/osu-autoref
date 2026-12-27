from datetime import datetime, timedelta, timezone


from referee import check, side, OTHER

ACTIONS={"protect":"扣一次 Protect","both":"各扣一次 Ban 和 Protect","warn":"提醒","ban":"扣一个禁图位","ff":"判负","absent":"记缺席","ref":"呼叫裁判","off":"关闭"}

def offset_label(minutes):
    h,m=divmod(abs(minutes),60)
    return f"UTC{'+' if minutes>=0 else '-'}{h}"+(f":{m:02d}" if m else "")

ZONES={offset_label(m):m for m in range(-720,841,15)}

def zone(name):
    check(name in ZONES,"请选择 UTC 时区")
    return timezone(timedelta(minutes=ZONES[name]))

def parse_start(day,hm,tz):
    try:
        dt=datetime.strptime(day.strip()+" "+hm.strip(),"%Y-%m-%d %H:%M")
    except ValueError:
        raise ValueError("日期格式为年-月-日，时间请按 24 小时制填写，例如 17:00") from None
    return int(dt.replace(tzinfo=zone(tz)).timestamp())

def show_time(plan,mins=0):
    dt=datetime.fromtimestamp(plan["start"]+mins*60,zone(plan["tz"]))
    return dt.strftime("%Y-%m-%d %H:%M" if not mins else "%m-%d %H:%M")

def summary(plan):
    if not plan:
        return "到齐即开始，不执行迟到处罚"
    steps=[show_time(plan)+" 开赛"]
    for m,a in plan["rules"]:
        steps.append(show_time(plan,m)+" "+ACTIONS[a])
    return plan["tz"]+"   "+"，".join(steps)

def default_zone():
    return offset_label(int(datetime.now().astimezone().utcoffset().total_seconds()//60))

def room_summary(plan):
    labels={"protect":"loss of one protect","both":"loss of one ban and one protect","warn":"warning","ban":"loss of one ban","ff":"forfeit","absent":"mark absent","ref":"referee review"}
    steps=[f"Start: {show_time(plan)} {plan['tz']}"]
    steps.extend(f"{show_time(plan,m)} {labels[a]}" for m,a in plan["rules"])
    return " | ".join(steps)

class Scheduled:
    """Apply penalties only to fresh room snapshots received in the lobby."""
    def init_schedule(self):
        self.plan=self.c.get("schedule")
        self.s.setdefault("checked",[])
        self.s.setdefault("lost_bans",{})
        self.s.setdefault("lost_protects",{})
        self.schedule_poll=0
        self.last_roster=None

    def scheduled(self):
        return self.plan and not self.preview and self.s["phase"]=="lobby"

    def poll_schedule(self):
        now=self.clock()
        start=self.plan["start"]
        if now<start:
            return
        if self.snapshot and self.last_query<start:
            self.snapshot=None
        if now>=self.schedule_poll:
            self.inspect("begin")
            self.schedule_poll=min([now+90]+[start+m*60 for m,_ in self.plan["rules"] if start+m*60>now])

    def attendance(self,rows):
        s=self.s
        now=self.clock()
        start=self.plan["start"]
        if now<start or self.last_query<start or now-self.last_query>12:
            self.schedule_poll=0
            return
        ids={v["uid"] for v in rows.values()}
        if len(ids)!=len(rows):
            return
        expected=self.c["size"]
        if self.q:
            available=set(self.active_players())
            expected=s.get("qual_min",expected)
            missing=sorted(available-ids,key=str) if len(available & ids)<expected else []
            valid=expected<=len(ids)<=16 and ids<=available
            if hasattr(self,"eligible"):
                valid=self.eligible(rows,False)
                missing=sorted(available-ids,key=str)
        else:
            missing=[t for t,team in self.teams.items() if team[0] not in ids or
                     (self.plan["full"] and len(ids.intersection(team))<expected)]
            valid=not missing
        if self.last_roster!=missing:
            self.last_roster=missing
            self.record(["到场核验",sorted(ids),missing])
            if missing and ids:
                self.send("Scheduled start reached. Still waiting for: "+", ".join(side(t) for t in missing))
        if valid:
            self.begin()
            return
        if not missing:
            return
        for i,(mins,action) in enumerate(self.plan["rules"]):
            cutoff=start+mins*60
            if i in s["checked"] or now<cutoff:
                continue
            if self.last_query<cutoff:
                self.schedule_poll=0
                return
            s["checked"].append(i)
            self.record(["迟到",mins,action,missing])
            who=", ".join(side(t) for t in missing)
            if action=="warn":
                if ids:self.send(f"{who}: {mins} minutes late. Please join now.")
            elif action=="ref":
                self.call_ref("未按时到齐："+who)
                return
            elif action in ("ban","protect","both") and not self.q:
                for t in missing:
                    for kind in (("ban","protect") if action=="both" else (action,)):
                        limit=min(self.c["draft"].split().count(kind+k) for k in "AB")
                        lost=s["lost_"+kind+"s"]
                        if lost.get(t,0)>=limit: continue
                        lost[t]=lost.get(t,0)+1
                        if ids:self.send(self.label(t)+(f" 迟到 {mins} 分钟，扣一次 {kind.title()}。" if self.c.get("lang")=="zh" else f" loses one {kind} for being {mins} minutes late."))
            elif action=="ff" and not self.q:
                if len(missing)!=1:
                    self.call_ref("双方均未到齐，请裁判核实")
                    return
                loser=missing[0]
                winner=OTHER[loser]
                s.update(phase="done",forfeit=loser,winner=winner)
                s["wins"][winner]=self.c["bo"]//2+1
                self.victory(winner,True)
                return
            elif action=="absent" and self.q:
                if hasattr(self,"eligible"):
                    self.call_ref("签到超时，请裁判确认缺员开赛 / Check-in expired")
                    return
                if len(available)!=expected or not ids<=available:
                    self.call_ref("资格赛有替补或非名单成员，请确认缺席名单")
                    return
                s["absent"]=missing
                self.send(f"Marked absent after {mins} minutes: {who}.")
                if not ids:
                    s.update(phase="done",reason="全员缺席")
                else:
                    self.c["size"]=len(ids)
                    self.begin()
                return

    def skip_lost_bans(self):
        s=self.s
        t=s["turn"]
        kind=s["action"]
        lost=s.get("lost_"+kind+"s",{})
        if lost.get(t,0):
            lost[t]-=1
            s["log"].append([t,kind,""])
            s["step"]+=1
            self.send(self.label(t)+(f" 因迟到跳过本次 {kind.title()}。" if self.c.get("lang")=="zh" else f" skips this {kind} due to late arrival."))
            self.advance()
            return True
        return False
