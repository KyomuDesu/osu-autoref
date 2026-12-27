from datetime import datetime, timedelta, timezone
import tkinter as tk
from tkinter import ttk
from referee import check, side, OTHER

ACTIONS={"warn":"提醒","ban":"扣一个禁图位","ff":"判负","absent":"记缺席","ref":"呼叫裁判","off":"关闭"}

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
    labels={"warn":"warning","ban":"loss of one ban","ff":"forfeit","absent":"mark absent","ref":"referee review"}
    steps=[f"Start: {show_time(plan)} {plan['tz']}"]
    steps.extend(f"{show_time(plan,m)} {labels[a]}" for m,a in plan["rules"])
    return " | ".join(steps)

class Fields:
    def __init__(self,q,plan=None):
        self.q=q
        self.tz=tk.StringVar(value=default_zone())
        self.date=tk.StringVar()
        self.hm=tk.StringVar()
        self.enabled=tk.BooleanVar()
        self.actions=[tk.StringVar(),tk.StringVar()]
        self.mins=[tk.StringVar(),tk.StringVar()]
        self.full=tk.BooleanVar()
        self.load(plan)

    def load(self,plan):
        self.enabled.set(bool(plan))
        if plan:
            self.tz.set(plan["tz"])
        dt=datetime.fromtimestamp(plan["start"],zone(self.tz.get())) if plan else datetime.now(zone(self.tz.get()))+timedelta(minutes=15)
        self.date.set(dt.strftime("%Y-%m-%d"))
        self.hm.set(dt.strftime("%H:%M"))
        rules=plan["rules"] if plan else [(5,"warn" if self.q else "ban"),(10,"ref" if self.q else "ff")]
        for i in range(2):
            m,a=rules[i] if len(rules)>i else ((i+1)*5,"off")
            self.actions[i].set(ACTIONS[a])
            self.mins[i].set(m)
        self.full.set(plan.get("full",True) if plan else True)

    def read(self):
        if not self.enabled.get():
            return None
        start=parse_start(self.date.get(),self.hm.get(),self.tz.get())
        rules=[]
        for i in range(2):
            a=next(key for key,val in ACTIONS.items() if val==self.actions[i].get())
            if a=="off":
                continue
            m=self.mins[i].get().strip()
            check(m.isdigit() and 1<=int(m)<=1440,"迟到分钟数请填 1 到 1440 的整数")
            check(not rules or rules[-1][0]<int(m),"第二次处罚时间应晚于第一次")
            check(not rules or rules[-1][1] not in ("ff","absent"),"判负或记缺席后，请关闭下一项处罚")
            rules.append([int(m),a])
        return dict(start=start,tz=self.tz.get(),rules=rules,full=self.full.get())

    def time_ui(self,parent):
        def line():
            f=tk.Frame(parent,bg="white")
            f.pack(fill="x",pady=4)
            return f
        def radio(text,v):
            tk.Radiobutton(line(),text=text,value=v,variable=self.enabled,anchor="w",bg="white",
                           fg="#162539",activebackground="white").pack(side="left")
        radio("按赛程开赛（可以提前建房和邀请）",True)
        f=line()
        def choose(evt=None):
            self.enabled.set(True)
        for name,v,width in [("日期",self.date,12),("时间",self.hm,7),("时区",self.tz,13)]:
            tk.Label(f,bg="white",text=name).pack(side="left",padx=(0,4))
            if v is self.tz:
                t=ttk.Combobox(f,textvariable=v,values=list(ZONES),width=width,state="readonly",height=10)
                t.bind("<<ComboboxSelected>>",choose)
            else:
                t=ttk.Entry(f,textvariable=v,width=width)
                t.bind("<KeyRelease>",choose)
            t.pack(side="left",padx=(0,13))
        radio("不定时，到齐即开始（不判迟到）",False)

    def penalty_ui(self,parent):
        options=["off","warn","ref"]+(["absent"] if self.q else ["ban","ff"])
        for i in range(2):
            f=tk.Frame(parent,bg="white")
            f.pack(fill="x",pady=5)
            tk.Label(f,text="开赛后",bg="white").pack(side="left")
            ttk.Entry(f,width=5,textvariable=self.mins[i]).pack(side="left",padx=6)
            tk.Label(f,text="分钟仍缺人",bg="white").pack(side="left")
            ttk.Combobox(f,width=14,textvariable=self.actions[i],values=[ACTIONS[k] for k in options],state="readonly").pack(side="left",padx=8)
        if not self.q:
            tk.Checkbutton(parent,text="检查每队上场人数和队长（取消勾选则只检查队长）",variable=self.full,
                           bg="white",activebackground="white").pack(anchor="w")
        else:
            tk.Label(parent,text="记缺席会排除未到场的选手，剩余选手仍须全部就绪。",bg="white").pack(anchor="w")

class Scheduled:
    """Apply penalties only to fresh room snapshots received in the lobby."""
    def init_schedule(self):
        self.plan=self.c.get("schedule")
        self.s.setdefault("checked",[])
        self.s.setdefault("lost_bans",{})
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
            self.schedule_poll=min([now+12]+[start+m*60 for m,_ in self.plan["rules"] if start+m*60>now])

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
            available=set(self.teams["players"])-set(s.get("absent",[]))
            missing=sorted(available-ids,key=str) if len(available & ids)<expected else []
            valid=len(ids)==expected and ids<=available
        else:
            missing=[t for t,team in self.teams.items() if team[0] not in ids or
                     (self.plan["full"] and len(ids.intersection(team))<expected)]
            valid=not missing
        if self.last_roster!=missing:
            self.last_roster=missing
            self.record(["到场核验",sorted(ids),missing])
            if missing:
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
                self.send(f"{who}: {mins} minutes late. Please join now.")
            elif action=="ref":
                self.call_ref("未按时到齐："+who)
                return
            elif action=="ban" and not self.q:
                for t in missing:
                    limit=self.c["draft"].split().count("banA")
                    limit=min(limit,self.c["draft"].split().count("banB"))
                    n=s["lost_bans"].get(t,0)
                    if n<limit:
                        s["lost_bans"][t]=n+1
                        self.send(f"{side(t)} loses one ban for being {mins} minutes late.")
                    else:
                        self.send(f"{side(t)} is {mins} minutes late. No bans remaining.")
            elif action=="ff" and not self.q:
                if len(missing)!=1:
                    self.call_ref("双方均未到齐，请裁判核实")
                    return
                loser=missing[0]
                winner=OTHER[loser]
                s.update(phase="done",forfeit=loser,winner=winner)
                s["wins"][winner]=self.c["bo"]//2+1
                self.send(f"{side(loser)} forfeits after {mins} minutes. {side(winner)} wins.")
                return
            elif action=="absent" and self.q:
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
        if s["action"]=="ban" and s["lost_bans"].get(t,0):
            s["lost_bans"][t]-=1
            s["log"].append([t,"ban",""])
            s["step"]+=1
            self.send(side(t)+" skips this ban due to late arrival.")
            self.advance()
            return True
        return False
