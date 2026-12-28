"""Review an entire main-stage draft without sending IRC commands."""
import hashlib,json
from copy import copy,deepcopy
from autoref.match.referee import check,OTHER

def revision(r):
    s=r.s
    view=s.get("room_view",{})
    data=[s.get(k) for k in ("channel","step","phase","first","log","results","wins","manual","key","extra_time","extra_active","counts","before","left","started","review_seq")]
    data.extend(view.get(k) for k in ("map","status","until","started","mods"))
    return hashlib.sha256(json.dumps(data,sort_keys=True).encode()).hexdigest()

def plan(r,d):
    s=r.s
    view=s.get("room_view",{})
    check(not r.q and s.get("manual") and not s.get("closed") and not s.get("readonly"),"请先接管 / Take over first")
    check(s["phase"] not in ("starting","playing","aborting") and view.get("status") not in ("playing","starting"),"比赛进行中 / Match active")
    check(d["revision"]==revision(r),"房间进度已变化，请重新打开 / Room changed")
    rows=d["rows"]
    draft=r.c["draft"].split()
    check(len(rows)==len(draft)+1,"Draft length mismatch")
    shadow=copy(r)
    shadow.s=p=deepcopy(s)
    p.update(log=[],used=[],protected=[],results=[],wins=dict(red=0,blue=0),step=0)
    first=p["first"]=dict(p.get("first") or {})
    missing={k for k in ("pick","ban") if first.get(k) not in OTHER}
    if missing:
        supplied=d.get("first")
        check(isinstance(supplied,dict),"请补录先手 / Enter the missing order")
        for k in missing:
            check(supplied.get(k) in ("red","blue"),"请选择先手队伍 / Select the first team")
            first[k]=supplied[k]
        rule=r.c.get("protect_first","pick")
        if first.get("protect") not in OTHER:
            first["protect"]="red" if rule=="private" else first.get(rule,rule)
    check(all(first.get(k) in OTHER for k in ("pick","ban")),"请先确认先手 / Choose order first")
    old={x["key"]:x for x in s["results"]}
    goal=r.c["bo"]//2+1
    target=None
    for i,(key,winner,team) in enumerate(rows):
        tb=i==len(draft)
        act="pick" if tb else draft[i][:-1]
        if target:
            check(not key and not winner,"后续记录与进度冲突，请先清空 / Clear later rows")
            continue
        if tb:
            check(min(p["wins"].values())==goal-1,"未到 TB / Not tied at match point")
            team=first["pick"]
        else:
            check(team in OTHER,"请选择队伍 / Select team")
            lead=team if draft[i][-1]=="A" else OTHER[team]
            if act in missing or any(a==act for _,a,_ in p["log"]):
                check(lead==first[act],"先后顺序冲突 / Order conflict")
            first[act]=lead
        if not key and not winner:
            target=("ready","TB") if tb else ("draft",act,team)
            continue
        check(act=="pick" or not winner,"Ban / Protect 不计分")
        p.update(action=act,turn=team)
        if key=="-" and act!="pick":key=""
        else:
            check(key=="TB" if tb else key in shadow.legal(),"第 "+str(i+1)+" 行谱面重复或不符合规则 / Invalid map")
            if not tb:p["protected" if act=="protect" else "used"].append(key)
        if not tb:
            p["log"].append([team,act,key])
            p["step"]+=1
        if act!="pick":continue
        if not winner:
            target=("ready",key)
            continue
        check(winner in OTHER,"Invalid winner")
        result=deepcopy(old.get(key,dict(key=key,id=r.pool[key],players=[],totals={},external=True)))
        result["winner"]=winner
        p["results"].append(result)
        p["wins"][winner]+=1
        if p["wins"][winner]>=goal:target=("done",winner)
    check(target,"Incomplete progress")
    same=(not missing and s["step"]==p["step"] and s["log"]==p["log"] and len(s["results"])==len(p["results"]) and s.get("before")==target[0] and
          (target[0]!="ready" or (s["key"]==target[1] and view.get("status") not in ("finished","aborted"))))
    if (s.get("extra_active") or s.get("extra_time")) and not same:
        check(d.get("cancelTime") is True,"进度改变将取消待用暂停，请确认 / Confirm cancellation of pending timeouts")
        p.pop("extra_active",None)
        p.pop("extra_time",None)
        for k in list(p):
            if k.startswith("break_"):p.pop(k,None)
    if not same:p.pop("replay_ids",None)
    if target[0]=="draft":
        check(not p.get("lost_"+target[1]+"s",{}).get(target[2]),"迟到判罚未处理，请先核对 / Pending late penalty")
        p.update(action=target[1],turn=target[2])
        check(shadow.legal(),"无合法图 / No legal options")
    if target[0]=="ready":p["key"]=target[1]
    p.update(phase="paused",before=target[0],left=s.get("left",0) if same else 0,deadline=0,manual=True,review_seq=s.get("review_seq",0)+1,
             resume_target=None if same and not s.get("resume_target") and not s.get("rewound") else list(target),scores={},lineup={},incident=[],forced=False,reason="",ready_check=False)
    for k in ("call","reload_map","ref_order","rewound","forfeit","winner","start_sent","needs_sync"):p.pop(k,None)
    return p,dict(wins=p["wins"],target=target,same=same,queued=p.get("extra_time",[]),active=p.get("extra_active"),left=p["left"])

def apply(r,d):
    p,summary=plan(r,d)
    s=r.s
    r.record(["before correction",deepcopy({k:s.get(k) for k in ("log","results","wins","first","extra_time","extra_active")})])
    p["audit"]=s["audit"]
    for k in ("aliases","bindings","display_names","room_view"):
        if k in s:p[k]=s[k]
    s.update(p)
    for k in ("call","reload_map","ref_order","rewound","forfeit","winner","start_sent","needs_sync","extra_time","extra_active","break_owner","break_issue","break_pending","break_end","break_sent","break_finished","replay_ids"):
        if k not in p:s.pop(k,None)
    r.snapshot=r.deferred=None
    r.record(["corrected",summary])

