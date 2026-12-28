"""Local tournament decisions only. Never undo IRC traffic or a live play."""
from copy import deepcopy
from uuid import uuid4
from autoref.match.referee import check

LIVE=("waivers","removed","walkins","qual_min","channel","slots","room_view","aliases","bindings","display_names","audit","visited","opening_sent","tip_at")
EXCLUDE=LIVE+("manual","call","deadline","closing","error","seat_cmd","timer_sent","timer_pending")

def before(r):
    s=r.s
    return deepcopy({k:v for k,v in s.items() if k not in EXCLUDE})

def checkpoints(desk,fn,*args):
    r=desk.ref
    s=r.s
    if s.get("manual") or s.get("closed") or s.get("call"):
        return fn(*args)
    old=before(r)
    result=fn(*args)
    history=getattr(desk,"history",[])
    if s.get("closed") or (s["phase"] in ("playing","aborting") and old["phase"]!=s["phase"]):
        desk.history=[]
        return result
    kind=detail=None
    if s["results"]!=old["results"] or s["wins"]!=old["wins"]:
        kind="score"
        detail=old.get("key") or ""
    elif len(s["log"])>len(old["log"]) and old["phase"]=="draft":
        team,kind,key=s["log"][len(old["log"])]
        detail=f"{r.label(team)} · {kind.title()} · {key or '—'}"
    elif old["phase"]=="draft" and old.get("turn")!=s.get("turn"):
        kind="transfer"
    elif old["phase"] in ("roll","choice") and any(old.get(k)!=s.get(k) for k in ("rolls","first","deciders","choose_right")):
        kind=old["phase"]
    elif old.get("checked")!=s.get("checked") and old["phase"]=="lobby":
        kind="late"
    elif s.get("counts")!=old.get("counts") and s["phase"]=="paused" and old["phase"] in ("draft","ready","lobby"):
        kind="timeout"
    if kind:
        if kind not in ("ban","pick","protect","transfer"): history=[]
        history.append(dict(id=uuid4().hex,kind=kind,detail=detail or "",state=old))
        desk.history=history[-24:]
    return result

def choices(desk):
    s=desk.ref.s
    if s.get("closed") or s["phase"] in ("starting","playing","aborting","settle") or s.get("room_view",{}).get("status") in ("starting","playing"):
        return []
    return [dict(id=x["id"],kind=x["kind"],detail=x["detail"]) for x in reversed(getattr(desk,"history",[]))]

def announcements(r,previous,entries):
    s=r.s
    zh=r.c.get("lang")=="zh"
    for team,action,key in reversed(s["log"][len(previous["log"]):]):
        name=r.label(team)
        if key:
            yield (f"裁判已撤销 {name} 的 {action.title()}（{key}）。" if zh else
                   f"The referee undid {name}’s {action} of {key}.")
        else:
            yield (f"裁判已撤销 {name} 跳过 {action.title()} 的操作。" if zh else
                   f"The referee undid {name}’s skipped {action}.")
    for entry in reversed(entries):
        kind=entry["kind"]
        old=entry["state"]
        if kind in ("pick","ban","protect"):continue
        if kind=="score":
            key=entry["detail"]
            w=old["wins"]
            board=f"{r.label('red')} | {w['red']} - {w['blue']} | {r.label('blue')}" if not r.q else ""
            yield (f"裁判已撤销 {key} 的成绩。" if zh else f"The referee voided the result of {key}.")
            if board:yield board
        elif kind=="choice":
            changes=[a.title()+" "+r.label(t) for a,t in s["first"].items()
                     if a in ("pick","ban") and old["first"].get(a)!=t]
            details=" / ".join(changes) or " / ".join(a.title()+" "+r.label(t) for a,t in s.get("deciders",{}).items())
            yield ("裁判已撤销先后手选择。" if zh else "The referee undid the order selection.")+(" | "+details if details else "")
        elif kind=="roll":
            points=", ".join(f"{r.label(t)}: {n}" for t,n in s["rolls"].items() if old["rolls"].get(t)!=n)
            yield ("裁判已撤销掷点结果。" if zh else "The referee undid the roll.")+(" | "+points if points else "")
        elif kind=="transfer":
            label=r.label(old["turn"])
            action=old["action"].title()
            yield (f"裁判已撤销超时转交，仍由 {label} {action}。" if zh else f"The referee reversed the timeout transfer. {label} retains the {action}.")
        elif kind=="late":
            yield "裁判已撤销迟到判罚。" if zh else "The referee reversed the late penalty."
        elif kind=="timeout":
            yield "裁判已撤销暂停申请。" if zh else "The referee undid the timeout request."

def undo(desk,token):
    r=desk.ref
    s=r.s
    check(s.get("manual") and any(x["id"]==token for x in choices(desk)),"当前无法撤销 / Undo unavailable")
    i=next(i for i,x in enumerate(desk.history) if x["id"]==token)
    entry=desk.history[i]
    previous=deepcopy(entry["state"])
    # Keep verified identities, live room events, audit log and executed late cutoffs.
    for k in LIVE+("checked",):
        if k in s: previous[k]=s[k]
    phase=previous["phase"]
    if phase in ("starting","playing","settle","aborting"):
        phase="ready"
        previous.update(scores={},lineup={},incident=[],started=0,reload_map=True)
    previous.update(manual=True,phase="paused",before=phase,paused_by="ref",deadline=0,
                    left=r.opt["roll_seconds"] if phase=="roll" else r.c["ready_seconds"] if phase=="ready" else 0,
                    rewound=True,forced=False,ready_check=False,reason="")
    posts=list(announcements(r,previous,desk.history[i:]))
    for key in ("resume_target","published_turn","pending_review_change"):
        previous.pop(key,None)
    s.clear()
    s.update(previous)
    r.pending_calls.clear()
    r.cancel_rolls()
    r.snapshot=r.deferred=None
    r.last_notice=None
    desk.timer=None
    r.record(["undo",[(a["kind"],a["detail"]) for a in desk.history[i:]]])
    desk.history=desk.history[:i]
    desk.note("↶",entry["detail"] or entry["kind"])
    return posts

